# RDB, AOF, and the Trade-off Between Recovery Time and Durability

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to use four NoSQL storage models: document with MongoDB, key-value with Redis, wide-column with Cassandra, and graph with Neo4j. Redis is attractive because operations on keys, hashes, lists, sets, sorted sets, and streams usually have low latency; however, **a successful command reply from Redis does not automatically mean data has been durably saved against every failure**.

In the **Redis Storage** chapter, a practical design question must be answered: *If the JVM just wrote a cart or reservation command to Redis and Redis loses power, what data survives? If tens of gigabytes must be restored, how long will reads/writes be unavailable?* The two main persistence mechanisms—**RDB (Redis Database snapshot)** and **AOF (Append Only File)**—take different approaches: one captures point-in-time state, while the other logs state-mutating commands. You can configure one, both, or neither, depending on the data type and acceptable loss.

This lesson explains **write-acknowledgment semantics, RPO/RTO, RDB/AOF mechanics, fsync, AOF rewrite, and restore procedures**, then connects them to Redis replication/failover and Java Lettuce. Configuration examples use standard Redis terminology; file layouts, exact fsync timing, commands, and limits should be checked against the **running Redis/Redis-compatible server version or managed service**.

## 1. Four Questions Before Choosing a Persistence Mechanism

Suppose Java handles `POST /cart/items`:

~~~text
Java Service                    Redis primary
     |   HSET cart:91 sku-A 2        |
     | ----------------------------> |
     |                               | modifies data in memory
     |        integer reply          |
     | <---------------------------- |
     |                               |
     |                 ... process crash / host power loss ...
     v
HTTP reports cart update succeeded; when Redis returns, is sku-A still there?
~~~

Before choosing a configuration, clarify:

1. **What is this data?** Reconstructible cache, temporary cart, login session, processing queue, or the origin of a payment decision? Redis can fit data categories with different loss consequences, yet durability requirements must come from **the business domain**.
2. **Which failures must it survive?** Controlled Redis restart, process crash, power/disk loss, host loss, availability zone loss, accidental `FLUSHALL`, or full cluster loss? Protection against one failure does not necessarily protect against another.
3. **How many writes can be lost?** Can the system tolerate losing recently acknowledged commands near a crash, or must every confirmed decision be recoverable? That is the **RPO** question.
4. **How soon must service resume?** Backup files can be huge, requiring state reload or command replay; do infrastructure and time budgets allow for restart/restore? That is the **RTO** question.

Without answers, picking `appendfsync always` or `save 60 1000` just because it sounds "stronger" can raise costs while still failing actual needs.

### 1.1. No Persistence Is a Conditional Choice

Redis can run purely as a **reconstructible cache** with no need to retain state across restarts. This is acceptable only if:

- There is an external **authoritative data source** to rebuild the cache, and the reload process has been tested.
- Cold starts, cache stampedes, and elevated load on MongoDB/Cassandra/Neo4j or upstream services stay within SLOs.
- Lost data holds no unique business decisions, such as balances or completed transaction confirmations.

If Redis holds **unique** data, disabling persistence without another recovery mechanism is not a mere performance optimization; it is a **decision to accept data loss**.

## 2. RDB and AOF Differ in What Unit Is Persisted

**Conceptual comparison table:**

| Aspect | RDB snapshot | AOF append-only log |
| --- | --- | --- |
| **Stored content** | Point-in-time data snapshot consistent per snapshot mechanics | Sequence of write operations sufficient to reconstruct state, optionally paired with a base snapshot after rewrite |
| **When changes occur** | Does not write a new snapshot per command; depends on snapshot rules/triggers | Write commands are recorded to AOF via buffering and flush mechanics |
| **Data-loss window after crash** | Can lose changes between the last completed snapshot and the failure | Depends on `appendfsync`, I/O state, failure type, and replication; no absolute bound across all failures |
| **Recovery after restart** | Loads snapshot into memory | Replays AOF operations and/or loads base part; duration depends on log/data size and AOF layout |
| **Files / footprint** | Typically more compact than long command histories; handy for point-in-time backups | Can grow large; requires rewrite to prune operations superseded in current state |
| **Operational cost** | `BGSAVE`/fork, copy-on-write, I/O during snapshot | fsync, continuous writes, rewrite, disk/I/O, and file load time |
| **Typical fit** | Checkpoint backups/recovery, caches tolerating a loss window | Reducing write-loss window compared to infrequent snapshots; still requires analyzing durability/latency |

The two mechanisms are not two "consistency levels" of Redis. They govern **durability across failures and recovery**. `GET` seeing fresh data on the primary does not prove the AOF was fsynced; a replica receiving data does not prove an independent backup exists.

### 2.1. Example of a Key Updated Multiple Times

~~~text
10:00 RDB snapshot: counter = 10
10:01 INCR counter -> 11
10:02 INCR counter -> 12
10:03 SET counter 20
10:04 INCR counter -> 21
10:05 process crash
~~~

With only **RDB at 10:00** and no newer checkpoint, restoring yields `counter=10`. If AOF logged and durably persisted the operations after 10:00, replay can bring counter back to `21`. If the AOF had not durably persisted some trailing commands, state may land between checkpoints.

**Never mechanically apply "AOF never loses data"**: the ACK for `INCR` can return before the corresponding write becomes durable, depending on fsync policy and the failure. Conversely, an AOF may replay huge numbers of commands to reach final state, making recovery slower than a compact snapshot.

## 3. RDB: Point-in-Time Snapshots and File Generation

RDB (typically named like `dump.rdb`, depending on `dbfilename`/`dir`) is a reloadable Redis state image. It suits **periodic checkpoints, backups for data migration, and restarting from a saved state**.

Redis offers snapshot paths such as:

- `BGSAVE`: requests a background snapshot so the server continues serving most traffic while a child process writes the image.
- `SAVE`: runs a synchronous snapshot blocking command processing while running; usually **unsuitable to run arbitrarily on traffic-serving production**.
- **Save rules** in configuration: time and change-count conditions prompting Redis to request a snapshot, per version/config.
- Shutdown snapshots under certain stop methods and configs; **never** assume crashes/power outages perform a clean shutdown.

Illustrative configuration example:

~~~conf
# Verify exact syntax and defaults for your Redis version.
save 900 1
save 300 10
save 60 10000

dbfilename dump.rdb
dir /var/lib/redis
~~~

`save <seconds> <changes>` rules mean: once the time interval elapses and enough changes have occurred per the rule, Redis can trigger a snapshot. **This is not a guaranteed schedule producing a fresh checkpoint every 60/300/900 seconds**, as it still depends on write volume, active snapshot state, configuration, and I/O.

Never copy these values into production without assessing data size, CPU/RAM/disk, persistent volume paths, and RPO needs.

### 3.1. Why Can BGSAVE Cause RAM Pressure?

On OSes supporting `fork`, Redis typically spawns a child process for snapshots; the OS initially shares memory pages and uses **copy-on-write (CoW)** while the parent keeps mutating data:

~~~text
                    BGSAVE
Redis parent --------------------> child snapshot writer
     |                                  |
     | keeps processing commands        | writes state image at fork time
     | updates pages                    |
     v                                  v
copy-on-write pages                  temporary dump.rdb
     |                                  |
     +------- RAM/I/O pressure ---------+
                                        |
                                  rename/publish on success
~~~

Under heavy write workloads during a snapshot, old pages must be retained for the child, increasing **memory overhead**. Simultaneously, forking large datasets can introduce latency and require substantial disk throughput for the snapshot. Never look solely at `used_memory` to conclude a host has enough RAM for `BGSAVE`.

Monitor snapshot duration, `latest_fork_usec` (if your version exposes this metric), CPU, RSS/CoW, free memory, disk usage, and I/O latency.

### 3.2. What Happens When BGSAVE Fails?

Scenarios:

- Out of disk space or volume mounted read-only.
- Insufficient RAM/headroom for fork and CoW pages.
- OS rejects fork due to overcommit/resource policies.
- Child writer process fails or is killed.
- New snapshot fails to finish; only the previous successful snapshot remains usable.

Some Redis configurations set `stop-writes-on-bgsave-error yes`: under the relevant conditions, Redis can **stop accepting mutating commands** when background snapshot persistence fails, avoiding continued write ACKs while snapshot protection is broken. This protects against certain data-loss scenarios at the cost of availability.

**Never blindly turn off this write-blocking safeguard just to "get the system running again"** without understanding why the snapshot failed and the data-loss risk.

### 3.3. RPO Limits of RDB

Suppose a snapshot succeeded at 10:00 and a crash occurs at 10:04, with no other mechanism. Writes ACKed after 10:00 **risk being absent after restore**. If the last snapshot failed without alerting, the data-loss window can stretch far wider than expected.

Therefore RDB's RPO is not just "configured interval," but depends on:

- When the last snapshot **succeeded**.
- How much data changed since then.
- Whether the new snapshot finished/published safely.
- Which volume holds the snapshot file and whether it survives host failure.
- Whether off-host backups exist and whether newer recovery points exist.

If the application must retain every confirmed order, RDB-only with sparse checkpoints generally cannot meet that goal **without additional source/replica/log guarantees**.

## 4. AOF: Logging Mutations and Recovering via Replay

When **AOF** is enabled, Redis records information about mutating operations so state can be rebuilt on restart. Instead of a full state image after every command, AOF writes operations and uses an **`fsync` policy** to govern how often content is requested to sync to storage.

Illustrative configuration:

~~~conf
appendonly yes
appendfsync everysec

# Exact filenames and directories may depend on Redis version.
# In Redis 7+, AOF typically uses multiple files and a manifest.
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
~~~

**Note:** a command executed by Redis is not necessarily durable in AOF immediately. Appending, buffering, OS page cache, and fsync all have distinct boundaries; to know "what is lost on power failure," you must understand the fsync policy and I/O state.

### 4.1. Three Common `appendfsync` Levels

| Setting | Practical Meaning | Trade-offs |
| --- | --- | --- |
| `appendfsync always` | Requests fsync closely tied to each write batch per Redis mechanics | Shrinks crash data-loss window at higher latency/I/O cost; does not eliminate all risks |
| `appendfsync everysec` | Requests fsync roughly every second when conditions allow | Balances performance and durability; **can lose more than one second under adverse conditions** |
| `appendfsync no` | Does not proactively fsync on a Redis cadence; leaves syncing to the OS | Usually lighter, yet data-loss window is harder to predict |

**`everysec` is not an SLA of "lose at most 1 second."** When I/O stalls, fsync is delayed, or hosts/storage fail outside assumptions, lost data can span beyond the nominal interval. **`always` also does not protect against accidental deletion, hardware/firmware bugs, full-zone loss, or failover to a lagging replica**.

Choices must be benchmarked on **real hardware and real workloads**; 100,000 writes/sec to small keys behaves differently from updating large hashes/lists or running during an AOF rewrite.

### 4.2. ACK, Page Cache, and fsync Timeline

~~~text
Client               Redis primary       OS / storage
   |    SET k v            |                   |
   | ------------------->  |                   |
   |                       | append/buffer      |
   |                       | ---------------->  | page cache
   |      OK               |                   |
   | <-------------------  |                   |
   |                       | ... fsync policy   |
   |                       | ---------------->  | persistent media*
   |
   +-- if crash happens before the relevant durability boundary,
       the ACK may be missing from recovered data
~~~

The `*` notes that final outcomes also depend on the OS, filesystem, device, controller caching, and failure model. The diagram illustrates **an ambiguity window that can exist**; exact sync execution and ordering vary by Redis version and configuration.

### 4.3. AOF and Time-Dependent Commands

Redis has save/restore mechanisms to preserve data semantics, including expiration information. An expired or deleted key does not necessarily "live forever just because its SET sits in the log"; on replay, **expiration records, rewrites, and state at recovery time** apply.

If you need to prove a user's login session survives a restart, tests must check **remaining TTL**, not just whether `GET` returns a value. If the session expired in real time, accurate recovery may mean the key is **gone**.

## 5. AOF Rewrite: Compacting Operation History to Current State

If a key is updated millions of times, an AOF recording every operation grows far larger than the final state. Redis offers **AOF rewrite** to produce a shorter representation of current data, cutting disk usage and replay work.

~~~text
Without rewrite:
  SET counter 1
  SET counter 2
  SET counter 3
  ...
  SET counter 999999

After rewrite (conceptual):
  state counter = 999999
  + new writes arriving during rewrite
~~~

Common operational command:

~~~redis
BGREWRITEAOF
~~~

**Do not think of rewrite as "deleting recent writes and saving later."** Redis builds a new base/file set while tracking writes arriving during the rewrite, then switches to the new AOF file set per its version's workflow. **New writes** must not be missed during the switch; if rewrite fails, inspect persistence status and never manually delete the old files.

### 5.1. Redis 7 and Multi-Part AOF

In Redis 7+ servers, AOF is typically **multi-part AOF** instead of assuming a single `appendonly.aof`:

~~~text
appendonlydir/
  appendonly.aof.manifest       # lists active components
  appendonly.aof.<n>.base.rdb   # base can be in RDB format
  appendonly.aof.<m>.incr.aof   # incremental commands
  ...                           # additional files may exist depending on rewrite state
~~~

File indices `<n>`/`<m>` are illustrative; never hard-code specific filenames in backup scripts. **The manifest identifies which files belong to the active AOF set.** A base file may use RDB format (*RDB preamble/base*) for faster loading, while incremental AOF holds writes after the base point.

Operational consequence: **never copy only `.aof` files and assume your backup is complete**. With multi-part AOF, you must capture **a consistent file set** matching the manifest and rewrite/rotation state. Use backup tools/procedures supported by your server version; for offline copies, shut down Redis cleanly and verify the file set before starting recovery.

### 5.2. Rewrite Overhead

Rewrites can consume:

- **Fork/CoW memory overhead** while the child writes the base.
- **Disk I/O and CPU** to build the new representation while the main process still serves commands.
- **Temporary disk space** because old AOF files, in-progress rewrite data, and new files can coexist.
- **Latency spikes** from I/O contention, fork, or competing fsyncs.

If memory or disk sits near capacity, rewrites can fail or severely slow the application. Capacity-plan for **steady state + snapshot/rewrite headroom**, not merely Redis dataset size.

## 6. RPO and RTO: Two Goals to Measure Separately

**RPO (Recovery Point Objective)** is acceptable data loss, typically expressed as the time gap between the recoverable point and the failure. **RTO (Recovery Time Objective)** is the target time to restore service availability.

~~~text
09:00       09:08          09:10                09:13
Snapshot    AOF fsync?     Redis crash          service ready
   |            |              |                      |
   +------- loss window -------+                      |
                               +------ downtime ------+

RPO depends on the actual durable data point.
RTO depends on detection, provisioning, load/replay,
data verification, client reconnects, and cache warming.
~~~

Never infer RPO/RTO from the mechanism name **RDB/AOF**. With the same `everysec` mode, a 50 MB dataset and a 50 GB dataset have different recovery times; on the same dataset, a fast SSD and a congested disk behave differently.

### 6.1. RDB and AOF RPOs Are Not Fixed Numbers

Illustrative examples (**not Redis guarantees**):

| Assumed Config | Possible RPO on Host Crash | What to Measure |
| --- | --- | --- |
| No persistence, no recovery source | Can lose entire dataset | Can it be rebuilt from another source? |
| RDB whenever rule triggers successfully | Loses writes after last snapshot | `lastsave` timestamp, subsequent write count, snapshot success |
| AOF `everysec` | Aims to shrink recent write loss near crash | Real fsync lag, pending writes, and I/O conditions |
| AOF `always` | More frequent fsyncs | Latency, durability against tested crash types, remaining infra risks |
| RDB + AOF | Both checkpoint and log per config | Which files are loaded at startup, consistent backup, load duration |

One mechanism can improve RPO while **worsening RTO** if files grow large and replay takes long. Conversely, a compact snapshot loads quickly yet loses more writes if taken infrequently.

### 6.2. Recovery Time Has Multiple Components

\[
RTO_{observed} =
T_{detect} + T_{provision} + T_{load} + T_{reconcile} + T_{warmup}
\]

This is a **decomposition model**, not a time reported by any single Redis metric. Practice may also include failover, network setup, DNS/routing, authentication, health checks, and application recovery.

- `T_detect`: detecting the failed process/host.
- `T_provision`: obtaining machine, volume, config, and access permissions.
- `T_load`: reading RDB, replaying AOF/base+incr, initializing data structures.
- `T_reconcile`: resolving commands with uncertain outcomes, rebuilding related projections.
- `T_warmup`: healthy connection pools, hot keys loaded (if needed), healthy caches and dependencies.

**Returning `PING` does not mean business RTO is met**: you must verify endpoints actually serve requests with valid data and acceptable latency.

## 7. Which Data Does Redis Load on Restart?

A common misconception is "with both RDB and AOF enabled, Redis automatically picks whichever file has the newer timestamp." Normally, when **AOF persistence is enabled and valid AOF data exists**, Redis prioritizes **rebuilding data from AOF** at startup, since AOF can typically hold newer updates than a standalone RDB snapshot. If AOF is disabled, Redis uses RDB when an appropriate snapshot exists. Consult your server version/configuration for exact file detection and loading behavior.

~~~text
Redis starts
      |
      +--> Is AOF enabled and AOF set valid?
      |          |
      |          +--> load AOF/base + replay incrementals
      |
      +--> AOF not used
                 |
                 +--> load RDB snapshot if present
      |
      v
Redis ready per actual startup state
~~~

This is a directional diagram, **not complete startup logic**. Corrupted AOFs, missing manifest files, mismatched RDB versions, truncated files, or changed Redis configs can cause startup to fail or drop into data recovery procedures; never skip verification based on a diagram.

### 7.1. Enabling AOF on an Existing RDB-Only System

Suppose Redis holds data in memory using only RDB. Switching to AOF requires a **documented transition procedure for your current version**, typically generating an AOF base from live data, verifying rewrite/initialization, and confirming the new file set is valid. Never:

1. Arbitrarily shut down Redis.
2. Flip `appendonly no` to `appendonly yes` solely in a config file.
3. Start up and assume Redis definitely loads all data from the old snapshot across every topology/version.

When changing persistence modes, **test on staging/a copy first, keep an independent backup, follow an official runbook, and verify key counts/checksums**. A change causing Redis to load from an empty or different AOF set can leave memory out of sync with pre-restart state.

### 7.2. Having Both Enabled Does Not Mean Two "Independent Commit Protocols"

Configuring both `save ...` and `appendonly yes` lets Redis maintain both RDB snapshots and AOF. That provides **additional backup/recovery paths**, yet does not mean:

- Every ACKed command is simultaneously fsynced to **both** RDB and AOF.
- When one mechanism breaks, the other always has the latest data.
- Copying any arbitrary file from the data directory gives a consistent backup.
- Enabling both automatically lets Redis survive full-volume loss.

**Durability of recent writes** still depends on AOF policy, the last RDB point, hardware, and failure mode. **Recoverability** still depends on having backups in another failure domain and having tested restores.

## 8. Persistence Configuration and Inspection Commands on Redis

Common options:

| Setting | Primary Effect | What to Verify |
| --- | --- | --- |
| `save` | Rules triggering RDB snapshots | Are snapshots succeeding as targeted? |
| `dbfilename` / `dir` | RDB filename/path and data directory | Is it a persistent volume with proper file permissions? |
| `appendonly` | Enable/disable AOF | Does startup use AOF or RDB, and is the live mode stable? |
| `appendfsync` | AOF fsync policy | Latency and observed lost writes on crash |
| `appendfilename` / `appenddirname` | AOF naming/directory layout | How to back up the file set and manifest per version |
| `auto-aof-rewrite-percentage` | Triggers rewrite when AOF grows by ratio over prior size | Are rewrites too frequent/rare or causing disk pressure? |
| `auto-aof-rewrite-min-size` | Minimum size threshold for auto rewrite | Do not tune blindly just to shrink file size |
| `aof-use-rdb-preamble` | Allows RDB-formatted AOF base in supported versions | AOF layout and loading behavior on restore |
| `stop-writes-on-bgsave-error` | Can block writes when background save fails under specific conditions | Availability vs. safety when storage breaks |
| `maxmemory` / `maxmemory-policy` | RAM limit and eviction behavior | Is source data evicted unintentionally? |

For a self-managed Redis instance, useful **read-only status commands**:

~~~redis
CONFIG GET save
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appenddirname
CONFIG GET maxmemory-policy
INFO persistence
INFO replication
LASTSAVE
~~~

`CONFIG GET` may be restricted or replaced on managed services/locked-down ACLs; use dashboards, management APIs, or equivalent metrics there. These commands are for **observation**; never run `CONFIG SET`, `SAVE`, `BGSAVE`, or `BGREWRITEAOF` in production without impact assessment and operational authorization.

### 8.1. How to Read INFO Persistence

Fields you may encounter (exact names/statuses depend on version):

| Field | Meaning to Watch |
| --- | --- |
| `rdb_bgsave_in_progress` | Whether a background snapshot is currently running |
| `rdb_last_bgsave_status` | Status of the latest snapshot attempt |
| `rdb_last_save_time` | Timestamp of the last successful snapshot |
| `rdb_changes_since_last_save` | Changes since the last snapshot per Redis metrics |
| `aof_enabled` | Whether AOF is enabled on the server |
| `aof_rewrite_in_progress` | Whether an AOF rewrite is running |
| `aof_last_bgrewrite_status` | Whether the last rewrite succeeded or failed |
| `aof_last_write_status` | AOF write status per reported metric |
| `aof_delayed_fsync` | Sign of delayed AOF fsync under system conditions |
| `loading` / load info | Data loading status or progress if reported |

Never look at `aof_enabled=1` alone and assume persistence is healthy. **Combine AOF/RDB error states, disk health, fsync lag, present files, and actual restore viability.** A cluster can keep serving requests even while backup jobs have been failing for days.

### 8.2. File, Runtime, and Container Configuration Differences

In container or Kubernetes environments:

~~~text
redis.conf    --> Redis process
       |             |
       |             v
       |       /data (volume?)
       |             |
       +-------------+
~~~

If `dir` points to **ephemeral container storage**, RDB/AOF files disappear when the pod/container is replaced, even though Redis reported `BGSAVE` succeeded. Verify persistent volumes, re-attachment after host failure, storage classes, file permissions, disk capacity, and restart/reschedule tests.

**A persistent volume does not equal an independent backup.** If both Redis and its volume are accidentally deleted or cloud access is revoked, you still need a recovery copy in another failure scope.

## 9. Safe Backups: A Consistent Copy Matters More Than Copying Files

Persistence files actively used by Redis **cannot always be copied directly like a static directory**. Completed RDB files are generally straightforward to back up, whereas multi-part AOF may be rotating/rewriting, changing its manifest, or continuously appending to incremental AOFs.

### 9.1. Controlled RDB Snapshot Workflow

In an operations-managed environment, a reference workflow:

1. Identify the Redis instance/topology holding authoritative data or an appropriate backup replica.
2. Trigger a snapshot per an approved runbook (e.g., `BGSAVE` when safe) and monitor until **successful completion**.
3. Copy the **completed RDB**, never a temporary in-flight file, to backup storage in an isolated failure domain.
4. Record metadata: Redis version, configuration version, timestamp, checksum/hash verification, source instance, and replication state at snapshot time.
5. Test **restoring into an isolated Redis instance**, verifying data/TTLs and business invariants.

If snapshotting from a **replica** to offload the primary, monitor replication lag; the replica's recovery point may be **older** than the primary's ACKs. Replica backups reduce I/O impact on one node yet do not prove the newest primary writes made it into the snapshot.

### 9.2. Controlled AOF Backup Workflow

For Redis with multi-part AOF:

- Never grab only `*.aof` while skipping `*.manifest` or `*.rdb` base files belonging to the AOF set.
- Never copy files captured at different timestamps and assume the manifest matches them.
- Use a **consistent filesystem/storage snapshot mechanism** or a Redis/vendor-supported backup workflow; if taking an offline copy, perform a clean shutdown in a suitable environment and copy **the entire AOF set**.
- Record `appendonly`, `appenddirname`, `dir`, version, and how the file set was captured.
- Test-restore onto a fresh instance, inspecting logs, load status, and checksums/business IDs.

An AOF with a brand-new incremental log but missing its base file or manifest may **fail to reload**. A DIY script copying half a directory every minute is not a valid backup solution.

### 9.3. RDB/AOF Do Not Protect Against Logic Errors Without Point-in-Time History

An erroneous `FLUSHALL` or `DEL` can be:

- Applied immediately in Redis memory.
- Recorded in AOF.
- Replicated to replicas.
- Captured in the next RDB snapshot.

Then **the newest persistence files reflect the wrongly deleted state**. To recover before a logic error, you need **a point-in-time backup history**, deletion protection/immutability where appropriate, and enough retention to find a pre-incident point.

Never treat a live replica as a "historical backup"; it normally stays synchronized with current state, including logic mistakes.

## 10. Restoring from RDB, AOF, and Backups: Minimal Runbook

A restore process should validate on an **isolated copy** before replacing production data. Conceptual steps:

~~~text
[1] Identify incident and recovery objectives
          |
          v
[2] Select recovery point and valid backup source
          |
          v
[3] Provision isolated Redis instance/volume with matching version/config
          |
          v
[4] Restore full RDB or AOF set + metadata
          |
          v
[5] Start Redis, monitor loading and log errors
          |
          v
[6] Verify keys, TTLs, checksums, command IDs, and invariants
          |
          v
[7] Cut over safely, monitor caches/consumers/clients
          |
          v
[8] Record actual RPO/RTO and lost-write status
~~~

**Never overwrite the data directory actively used by production Redis with backup files.** While the server has AOF open, overwriting files or manifests can corrupt live state. Restore offline and bring the verified instance into service per operational procedures.

### 10.1. Checking File Integrity and Handling Corrupted Files

Redis provides persistence file inspection tools, commonly:

~~~text
redis-check-rdb <rdb-file>
redis-check-aof <aof-file-or-target-supported-by-version>
~~~

For multi-part AOF, arguments and check/repair capabilities **depend on version**; consult documentation for your exact server. On some setups, an AOF tail can be truncated on crash and Redis offers options around `aof-load-truncated`; repairing/truncating files with tools can **discard trailing commands**.

Safety rules:

1. **Preserve the original copy** for investigation and alternative recovery attempts.
2. Run check/repair tools **on a copy**, never running `--fix` directly on the sole copy by default.
3. If a tool repairs the file, record lost bytes/commands and evaluate RPO against business data rather than just tool exit codes.
4. If consistency cannot be verified, prefer vendor-supported recovery procedures.

A file passing syntax checks does not prove every business decision is intact. Reconcile **operation IDs, keys, totals, TTLs, and consumer states**.

### 10.2. What Must Be Verified After Restore?

| Check | Why Needed |
| --- | --- |
| Redis starts and responds to `PING` | Confirms server is up, though insufficient alone |
| Key counts and sample keys/fixtures | Catches missing data slices or wrong database index |
| `TTL` / `PTTL` of expiring keys | Prevents "resurrecting" sessions or missing expirations |
| Dataset checksums over selected key sets | Detects altered or missing data |
| ACKed operation/command IDs | Quantifies lost-data window and idempotency |
| Sample set/hash/list/stream data | Verifies proper Redis types and element ordering |
| Conditional write test | Proves recovery supports correct writes, not just reads |
| ACL/TLS permissions and client settings | Ensures restore did not break security |
| Event/outbox replay | Avoids duplicate side effects when re-ingesting |

Never run `KEYS *` on a large production-serving dataset just to count keys; it can be expensive and cause stalls. Use bounded/batched `SCAN` or a prepared set of business test IDs.

## 11. Replication, Sentinel, and Redis Cluster Do Not Replace Persistence

Redis supports replication and failover systems like Sentinel or Redis Cluster; however, **standard primary–replica replication is asynchronous**. This is a separate boundary from local disk fsync.

~~~text
Client                 Primary Redis             Replica Redis
  |   SET order:91 v         |                           |
  | -----------------------> |                           |
  |                          | write memory              |
  |         OK               |                           |
  | <----------------------- |                           |
  |                          | --- replication ----------> |
  |                          |           X network cut    |
  |                          X crash                     |

Replica may not have received the write even though client received OK.
~~~

If failover promotes a replica missing an operation recently ACKed on the primary, **that write can be lost from live state**. Having AOF written on the primary's disk **does not guarantee the new primary has that change** without separate recovery/reconciliation mechanisms. Distinguish:

- **Local persistence**: if the Redis instance and volume come back, which RDB/AOF files can it reload?
- **Replication**: did replicas receive commands in time before failover?
- **Backup**: if the whole cluster or volume is lost, is there an independent recovery source?
- **Business durability**: are Java operations that returned success preserved under the failure model?

### 11.1. `WAIT` and `WAITAOF` Are Not Consensus

Redis provides `WAIT` to wait for a given number of replicas to acknowledge receipt up to a relevant replication offset; some versions also support `WAITAOF` to wait for AOF persistence progress per defined semantics. They can **strengthen evidence that replicas received/persisted data** within certain limits.

However:

- They do not turn asynchronous primary–replica replication into **consensus proving zero lost writes**.
- They can timeout or return fewer acknowledgments than requested; the application must **inspect the actual returned count**.
- If a Redis command ACKed and then `WAIT` fails, the preceding command **may already have applied**; never assume rollback.
- Post-failover durability still depends on which replica gets elected and each replica's durability boundary.

Never simply add `WAIT 1 1000` and claim all payment commands achieved RPO=0. Financial invariants, inventory, or unique decisions need an authoritative source/proper transaction design.

### 11.2. Cross-Store Consistency Scenario

~~~text
MongoDB: Order committed (authoritative source)
         |
         v
Event / outbox
         |
         +--> Redis OrderView cache
         +--> Cassandra read model
         +--> Neo4j graph projection
~~~

If Redis loses cache after a crash, the system can rebuild from MongoDB or an event log when designed for it. Thus **Redis cache RPO can be larger than source Order RPO** while still meeting business needs, though **read-page RTO** may increase due to cache cold start.

Conversely, if Redis is the sole confirmer of inventory deductions, lost writes/failover become a **source-of-decision problem** that cannot be pushed off onto a MongoDB projection. Establish the source of truth per data domain and protect invariants there.

## 12. Java Lettuce: Reading/Writing and Observing Persistence at the Right Boundaries

Example using **Lettuce** (Java Redis client) in synchronous mode for illustration. Connections are created outside services; in production applications, share `RedisClient` and manage pool/connection lifecycles appropriately. Never create a new client per HTTP request.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisPersistenceDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("REDIS_URI is required");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String reply = redis.set("demo:cart:91", "sku-A=2");
            System.out.println("set reply = " + reply);
            System.out.println("loaded value = " +
                redis.get("demo:cart:91"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Scope of the example:** receiving `OK` on `SET` confirms only per the semantics of the connected Redis instance/cluster; **it does not wait for a new RDB snapshot** and does not wait for all replicas/fsyncs automatically. If keys must survive restarts and expire per contract, design TTL/persistence separately.

### 12.1. Reading Persistence Info from Java

~~~java
RedisCommands<String, String> redis = connection.sync();

String persistenceInfo = redis.info("persistence");
String replicationInfo = redis.info("replication");

System.out.println(persistenceInfo);
System.out.println(replicationInfo);
~~~

In production, use metric parsers/monitoring rather than logging full INFO output on every request; restrict access permissions and polling frequency. `INFO persistence` helps **observe**, yet **does not confirm a specific operation ID is durable**. `rdb_last_save_time` also does not prove an independent off-cluster backup exists.

### 12.2. Never Turn Network Errors Into "Key Does Not Exist"

~~~java
String value = redis.get("demo:cart:91");
if (value == null) {
    // GET completed but key was absent in the read Redis target.
}
~~~

If Redis loses connectivity, `redis.get` may throw an exception. Never catch every exception and return `null`, which misleads callers into thinking "key does not exist." Especially for caches, a Redis miss triggers fallback to MongoDB; a Redis outage must be classified separately to avoid causing a **cache stampede** against the source.

### 12.3. A Timed-Out Write May Already Have Applied

~~~text
Java sends INCRBY reservation:SKU-01 1
Redis increments value but ACK is lost
Java receives timeout
Java retries INCRBY again -> may increment twice
~~~

RDB/AOF recover **Redis state** per configured mechanics, yet do not protect a Java command from duplicate effects. If a command affects inventory, money, or business decisions, you need an **idempotency** mechanism such as operation ID + decision record stored and updated within the same atomic boundary, or a source with stronger transaction guarantees for invariants.

Even when using a Lua script to combine check-and-update atomically on one instance, the risk of **losing the ACK after the script runs** remains. Redis Cluster also constrains multi-key scripts/operations to compatible hash slots, and there is no Redis transaction spanning MongoDB/Cassandra/Neo4j.

## 13. Reads/Writes During Recovery: Bootstrap, Cache Warming, and Pressure on Sources

Redis RTO does not consist solely of RDB/AOF load time. When Redis restarts:

1. **Which dataset is loaded?** Latest RDB or AOF base/incremental; are keys missing per policy?
2. **How long does loading take?** Dataset size, AOF replay, CPU/disk speed, and memory conditions affect duration.
3. **How do applications reconnect?** Drivers must detect Redis endpoints/failovers with retry budgets and backoff, avoiding retry storms.
4. **Where is hot data?** If Redis is a non-persisted cache, initial cache misses can flood MongoDB/Cassandra with reads.
5. **Do projections stay consistent?** An OrderView cache was lost while MongoDB Order remains; rebuild by ID/version so stale state does not enter the cache.
6. **What is readiness?** Answering `PING` is not enough to prove business data and required routes are ready.

### 13.1. Warmup Can Make RTO Longer Than Startup

~~~text
Redis process started
       |
       v
RDB/AOF loaded
       |
       v
App connections re-established
       |
       v
Hot keys/cache rebuilt from source
       |
       v
Business endpoints meet latency SLO
~~~

A system with a compact RDB may restart faster than a long AOF, yet if the cache loses many keys, warmup time becomes the bottleneck. For fully reconstructible caches, you can **intentionally run without persistence** if load shedding, warming strategies, and source rate limits are in place.

Do not let all requests slam the primary database immediately when Redis is cold; consider request coalescing, stale-while-revalidate at an appropriate layer, rate limits, hot-key warming, and properly TTL'd negative caching.

### 13.2. Never Restore Stale Copies Without Reconciliation

Suppose a Redis cache holds order status `NEW`, while source MongoDB already committed `PAID`. If Redis restarts from an old snapshot and the application checks the cache first:

~~~text
Redis restored:  Order 91 = NEW
MongoDB source:  Order 91 = PAID
Client GET /orders/91 -> Redis returns NEW without freshness checks
~~~

Applications must enforce a **freshness policy**: invalidate/refresh, version checking, TTLs, or routing critical decisions directly to the authoritative source. RDB/AOF do not provide cross-store read-your-writes and cannot determine which copy is right; architecture determines that.

## 14. Decision Matrix: RDB-Only, AOF-Only, Both, or None?

Never define one "best config for every Redis" because data types, command-loss risks, and recovery times vary. The following table is **design guidance**, not an automatically applicable config:

| Data Group or Requirement | Option to Evaluate | Why | Conditions Still Requiring Verification |
| --- | --- | --- | --- |
| **Fully rebuildable cache** | No persistence, or RDB to shorten cold starts | Cuts disk I/O and complexity; no need to recover every cache mutation | Source capacity, warmup, stampede control, read-page RTO |
| **Temporary cart tolerating small change loss** | RDB snapshots per policy, or AOF `everysec` if shrinking loss window | Balances cost and user experience | TTL, documented RPO, restore drills, replication lag |
| **Login sessions** | Choose per session policy: accept full loss, RDB, or AOF | Lost sessions may force re-login, yet carry security ties | Revocation, TTL, cookie/token validity, logout handling |
| **Redis holds critical workflow state** | Benchmarked AOF fsync policy + off-host backup + idempotent protocol; consider another store | Reduces lost commands and tracks ACKed decisions | Async failover, invariants, timeout outcomes, concrete RPO/RTO |
| **Sole source for balances/payments** | Do not approve solely via RDB/AOF; need verifiable decision source/design | Disk logs alone do not guarantee uniqueness, exactly-once, or safe failover | Transaction semantics, consensus, audit, DR, external reconciliation |
| **Point-in-time backup/migration** | RDB snapshot and isolated backup storage | Compact RDB is convenient to inspect and ship by snapshot | Data consistency, encryption, version, restore testing |
| **Want smaller data-loss window on restart** | AOF `everysec`/`always` per benchmark, optionally with RDB | Typically keeps more pre-crash operations than sparse checkpoints | Disk/fsync latency, rewrite overhead, failed writes, startup replay |
| **Very large dataset, short RTO** | Test RDB load or RDB-based AOF; evaluate sharding/parallelism and topology | Tweaking persistence alone may be too slow | Dataset volume, recovery bandwidth, cache warming, restart benchmarks |

### 14.1. Choose by Risk, Not Mechanism Name

Evaluate in order:

1. **Classify data:** authoritative source or cache/projection? Is it reconstructible, and what is the impact of loss?
2. **Define the failure model:** process crash, host power loss, volume loss, AZ/region loss, operator error, and lost responses.
3. **Set RPO/RTO targets:** acceptable loss window/scope; per-endpoint time to resume service.
4. **Measure the workload:** write rate, key count, dataset size, hot-key skew, fsync cost, RDB save, and rewrite cost.
5. **Select persistence/replication/backups:** which failure does each layer cover? Any conflict with write SLAs or RAM/disk budgets?
6. **Test failures and restores:** prove accurate recovery of acknowledged command IDs.
7. **Document residual limits:** if targets are missed, redesign data layout, shrink Redis's decision scope, or pick another store.

If the goal is zero lost financial transactions across every listed failure scenario, **a single `appendfsync` setting alone is not sufficient proof**.

## 15. Optimizing RTO Without Unintended Data Loss

Shrinking recovery time can start from three areas:

### 15.1. Keep Recoverable Data Smaller with Clear Lifecycles

- Set reasonable TTLs on temporary data **by business rule**, rather than using TTLs to mask out-of-memory errors.
- Do not retain unbounded events/logs in lists/streams without retention/archival policies.
- Limit oversized keys/hashes that inflate serialization, replay, and warmup time.
- When Redis is only a projection from another source, consider **partial rebuilds** or intentionally skipping persistence for cheaply regenerated parts.
- Exclude recomputable data from core backups if it does not affect published decisions.

### 15.2. Increase Loading Speed and Infrastructure Recovery Capacity

- Measure storage read throughput and CPU during **RDB load** or **AOF replay**; ensure volumes have sufficient bandwidth.
- For multi-part AOF, evaluate faster loading from base files versus replaying long command logs, based on your actual implementation.
- Provision enough disk headroom for **RDB BGSAVE, AOF rewrite, and temporary backups**; avoid running unnecessary heavy I/O jobs concurrently.
- Test startup on the exact target Redis/OS/image version with a realistically large dataset rather than tiny unit-test datasets.
- Separate backups from primary serving volumes so a single deletion or node loss cannot destroy both live operations and recovery data.

### 15.3. Choose a Verified Rewrite Cadence

If an AOF grows too long, recovery can take excessive time. Rewrites compact it at the cost of RAM/disk/I/O during live traffic. Tune rewrite thresholds based on:

- AOF growth rate between rewrites.
- p95/p99 rewrite duration and latency impact.
- Free disk space when old AOF, new AOF, base snapshot, and incremental logs coexist.
- Time required for Redis to load state after a rewrite.
- Rewrite failure rates and delayed fsync counts.

**Never optimize file size by driving rewrite frequency arbitrarily high**; extra forks/CoW and I/O can degrade application latency or halt writes.

## 16. Failure Testing Matrix for RDB, AOF, and Failover

A persistence test must verify the **recovered dataset**, not just that Redis restarted. Generate a measurable workload: each write carries a stable `operationId`/sequence, server ACKs are recorded, and the test harness tracks which commands started/finished before the injected fault.

| Scenario | How to Test in an Isolated Environment | What to Measure and Verify |
| --- | --- | --- |
| Clean Redis restart | Stop/start per runbook without crashing | Data, TTLs, load time, AOF/RDB status |
| Process crash right after burst of ACKs | Abruptly terminate process in test | Which ACKed writes survive/vanish, observed RPO, log errors |
| Simulated host/power failure | Drop VM/ephemeral volume using safe test tooling | Difference between process crash and lost storage/cache |
| Sparse snapshots under heavy writes | Run write load during `BGSAVE` | Which RDB checkpoint recovers, CoW RAM, and latency |
| `BGSAVE` out of disk | Constrain staging volume, never touch production | Persistence error, write-blocking behavior, alerts |
| AOF `everysec` under I/O load | Inject controlled write load/disk latency | `aof_delayed_fsync`, p99 latency, post-crash data |
| AOF `always` with same workload | Compare against `everysec`/RDB | Throughput/latency, observed durability rate |
| Crash mid-rewrite | Inject failure during rewrite phase in staging | Post-restart AOF/manifest set and integrity |
| Truncated AOF tail | Corrupt a **test copy** | Detection, error reporting, and safe recovery |
| Replica loss / network partition | Sever connection in staging cluster | Which primary ACKs are absent on promoted replica, replication limits |
| Accidental key delete / `FLUSHALL` in test | Run controlled deletion | Which backup restores prior state, logical RPO/RTO |
| Volume loss and off-host restore | Restore backup in a separate failure domain | RTO covering provision + load + validate + cutover |
| Cache rebuild from MongoDB | Wipe entire Redis cache | Warmup, database load, user-facing p99, stampede control |
| Cross-version restore | Restore older file onto target compatible environment | Format compatibility, client serialization, TTLs |

Never inject random faults in production; use **staging environments, non-sensitive data copies, runbooks, and proper authorization**. Simply killing the Redis process does not prove data survives **disk or AZ loss**.

### 16.1. Measure RPO by ACK, Not Just Timestamp

A test workload:

~~~text
operationId=1  SET test:seq:1 v1   ACK at 10:00:00.100
operationId=2  SET test:seq:2 v2   ACK at 10:00:00.200
operationId=3  SET test:seq:3 v3   ACK at 10:00:00.300
operationId=4  SET test:seq:4 v4   ACK at 10:00:00.400

fault at 10:00:00.450

After restore: check each ACKed operationId and its corresponding value.
Do not assume commands unACKed before the fault "definitely failed."
~~~

If `operationId=4` is missing after restore, **an ACKed write was lost in that test**. If `operationId=3` is missing while `4` remains, investigate batching, write/read paths, failure modes, and the test harness rather than assuming losses always form a clean "tail cut" by timestamp.

For accurate reconciliation, **verify contents** rather than existence alone. For example, with `INCRBY` or hash fields, final counts can be wrong even when all key names remain.

### 16.2. Measure RTO When the Business Is Healthy Again

Timestamps to record:

~~~text
faultDetectedAt
infrastructureReadyAt
redisProcessStartedAt
redisLoadCompletedAt
applicationConnectedAt
dataValidatedAt
businessReadWriteHealthyAt
~~~

Measure p50/p95/p99 across drills when enough runs exist, recording **dataset size and failure scenario limits**. Reporting "RTO=30 seconds" is untrustworthy if it only times Redis start to `PING`, ignoring provisioning, data validation, and the minutes before the application serves healthy traffic again.

## 17. Observability: Alerting When Recoverability Degrades

Good persistence policies require **continuous monitoring**. Combine fields from `INFO persistence`, `INFO replication`, and OS/container metrics:

| Group | Metrics / Signals | Action When Degraded |
| --- | --- | --- |
| **RDB** | `rdb_last_save_time`, `rdb_last_bgsave_status`, `rdb_bgsave_in_progress` | Check backup age, disk/RAM, overdue snapshots |
| **AOF** | `aof_enabled`, `aof_last_write_status`, `aof_delayed_fsync` | Check fsync backlog, storage I/O, write errors |
| **Rewrite** | `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, AOF size | Check capacity headroom, failed/stuck rewrites |
| **RAM/CoW** | RSS, memory fragmentation, fork duration/CoW during snapshots | Review headroom, snapshot timing, write workload |
| **Disk** | Free space, fsync latency, throughput, IOPS, mount status | Prevent full disk from breaking persistence/blocking writes |
| **Replication** | Connected replicas, offset/lag, failover events | Verify fault tolerance and ACK-loss exposure |
| **Backup** | Backup age, integrity check, restore drill status | Isolate permissions/volumes, fix backup pipeline |
| **Business** | Unknown commits, lost ACKed commands in tests, queue backlog | Reconcile operation IDs and protect invariants |
| **Recovery** | Actual RPO/RTO, dataset load time, warmup time | Update SLOs and capacity plans |

Avoid high-cardinality metric labels per key or operation ID. Track aggregates by instance, role, environment, and operation type; keep correlation IDs in access-controlled traces/logs.

### 17.1. Alerts Must Reflect Data Objectives

For example, if cached data only needs a 15-minute restart recovery, alerts should focus on rebuild capacity and upstream source load. If Redis holds temporary sessions, RPO alerts should reflect session-loss impact. If Redis stores non-reconstructible decisions, **missing backups or AOF write errors** are high-severity, alongside failover and business protocol checks.

`aof_enabled=1` is not proof of complete health, just as **creating a backup file yesterday** does not prove it can restore onto a new machine today.

## 18. Common Misconceptions to Avoid

**"Redis runs in RAM so it cannot persist data."** Redis has RDB and AOF. However, you must properly design persistence, backups, and failure models; do not infer Redis fits every primary data role.

**"RDB writes an image every 60 seconds."** `save` rules combine elapsed time, change counts, and runtime state; snapshots only count once completed successfully. Data-loss windows can exceed expectations when snapshots fail.

**"`BGSAVE` has no performance impact because it runs in the background."** Fork, CoW, CPU, disk I/O, and memory headroom can still raise latencies.

**"AOF `everysec` guarantees at most one second of data loss."** That is a periodic sync target, not an absolute guarantee under all I/O stalls and storage failures.

**"AOF `always` means an ACK is never lost."** Fsync carries cost and guarantees tied to OS/storage layers; it does not protect against logic errors, full volume/region loss, or async failover to a lagging replica.

**"AOF rewrite deletes history so it misses writes happening during rewrite."** Rewrite is designed to capture current state plus concurrent writes per your version's file/buffer mechanics; what must be verified is integrity, overhead, and recovery if a rewrite fails.

**"One `appendonly.aof` file is enough to back up Redis 7+."** Multi-part AOF can include a manifest, base file, and incremental files. You must capture **a consistent file set**, not just one familiar file extension.

**"With both RDB and AOF enabled, Redis picks the newer file by timestamp on restart."** Redis prioritizes AOF when enabled and valid per its semantics; RDB is not compared by timestamp against AOF.

**"Having a replica means no backups are needed."** Replication propagates accidental deletions too; asynchronous failover can also drop ACKed writes.

**"`WAIT`/`WAITAOF` turns Redis into a CP transaction engine."** Waiting for acknowledgments helps within limits, yet creates neither consensus nor cross-store transactions spanning Redis, MongoDB, Cassandra, and Neo4j.

**"Service `PING` OK means RTO is met."** Data must load, business state must be verified, Java clients must reconnect, and business latency/logic must be healthy.

**"`SET` returned OK, so Java can resend the same command after a timeout."** Timeouts can happen after the server applied the command. For `INCRBY`, `LPUSH`, or event side effects, blind retries can double the effect.

## 19. Hands-On Exercise: Choosing a Policy and Proving Recoverability

A Java system manages four data groups:

- **MongoDB** holds `Order` as the authoritative source of orders.
- **Redis** holds shopping carts, sessions, and the `OrderView` cache. Another service proposes using Redis to conditionally record purchase counts.
- **Cassandra** holds customer order-history read models.
- **Neo4j** holds a graph linking customers to confirmed orders.

Operations wants fast Redis recovery after restarts, whereas the product team does not want users losing their carts when a Redis machine crashes. There is risk of disk exhaustion during AOF rewrites, and some instances run in containers whose data directory lacks a persistent volume.

**Tasks:**

1. Classify cache, sessions, shopping carts, and purchase-count decisions as **reconstructible data** or **source data**. State the business impact of loss and who owns recovery.
2. Write three reference configs: **RDB-only**, **AOF `everysec`**, and **RDB + AOF**. Explain `save`, `appendonly`, `appendfsync`, `dbfilename`, `appenddirname`, and state version assumptions.
3. Sketch a timeline of three `SET`s after one successful `BGSAVE`, crashing before the next snapshot. Identify writes at risk under RDB-only.
4. Sketch a timeline of ACKs and fsyncs under AOF `everysec`; explain why an ACK can fail to recover and why no absolute loss bound can be claimed.
5. Describe the **AOF rewrite** flow and which files must be preserved on Redis 7+ with base/incremental/manifest. Explain how to take a consistent backup while rewrite runs.
6. Generate a test dataset of 1,000 operation IDs and 100 TTL keys; run controlled faults in staging, restore from RDB/AOF, and measure lost ACKed IDs plus remaining TTLs.
7. Compare dataset load times between RDB and a long AOF; measure `BGREWRITEAOF`'s impact on Java API p95/p99 and CoW memory.
8. Evaluate a container Redis config with `dir=/data` lacking a persistent volume; propose how to verify restarts/reschedules preserve recovery files.
9. Describe an accidental `FLUSHALL` incident: why neither replicas nor the latest RDB/AOF suffice, and how point-in-time backups help.
10. Use Lettuce to write `SET`/`GET` and inspect `INFO persistence`; design timeout handling for non-idempotent writes using operation IDs rather than unconditional retries.
11. Compare target RPO/RTO of the **OrderView cache** versus **source Order in MongoDB**; design warming and reconciliation after Redis data loss.
12. Design dashboards and alerts for `rdb_last_bgsave_status`, `aof_last_write_status`, `aof_delayed_fsync`, disk usage, replication lag, backup age, and RPO/RTO restore drills.

A complete report must contain **measured results**, exact file/config versions used, ACKed command logs, backup points, restore steps, time back to healthy service, and **what remains unguaranteed**. Never accept "data is durable because AOF is on" without testing recovery after a defined failure.

## 20. Conclusion and Operational Principles

**RDB and AOF are two Redis state persistence mechanisms with distinct trade-offs.** RDB produces compact point-in-time snapshots suited to backups and restarts, yet risks losing writes after the last snapshot. AOF logs operations and uses fsync policies to narrow write-loss windows at the expense of I/O, disk usage, rewrite cost, and replay duration. On modern Redis servers, AOF can also span **base + incremental files + manifest**, requiring backups to capture **a consistent file set**.

A configuration **cannot be evaluated solely from `save` or `appendfsync`**. You must know whether data is cache or authoritative, which failures it must survive, RPO/RTO targets, how replicas fail over, independent backup availability, CPU/RAM/disk costs, and client recovery time.

In an architecture combining MongoDB, Redis, Cassandra, and Neo4j, assign **authoritative decision owners per domain**, treat Redis caches/projections as allowed to lag or drop when rebuild paths exist, and never treat a Redis ACK on a non-idempotent write as final proof for an entire workflow. For critical data, rely on **operation IDs, decision-state verification, and restore drills** rather than blind retries.

**Durability is what you prove from surviving data after a failure; recovery time is what you measure in restored service capability.** Only when both align with the business contract does choosing RDB, AOF, or both become meaningful.

### Technical References for Version Verification

- [Redis persistence — RDB, AOF, and rewrite mechanics](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [Redis CONFIG GET and configuration management](https://redis.io/docs/latest/commands/config-get/).
- [Redis INFO — persistence observability](https://redis.io/docs/latest/commands/info/).
- [Redis replication — limits of asynchronous replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/) and [WAITAOF](https://redis.io/docs/latest/commands/waitaof/): replica/AOF confirmations and limits.
- [Redis BGSAVE](https://redis.io/docs/latest/commands/bgsave/) and [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/): snapshots and AOF rewriting.
