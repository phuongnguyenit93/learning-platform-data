# AOF Rewrite and Managing Related Files in Redis

Redis primarily serves data in memory. However, when the process stops, the server restarts, or an outage occurs, critical systems need **state recovery**. **Append Only File (AOF)** is a persistence mechanism: Redis writes data-modifying operations to files so the dataset can be rebuilt on startup.

Under workloads with frequent overwrites, counter increments, or key deletions, AOF can grow continuously even when the current dataset is small. **AOF rewrite** creates a more compact representation of the surviving data state, eliminating redundant command history. In **Redis 7+**, this mechanism is managed as **multi-part AOF**, comprising **base**, **incremental files**, and a **manifest**, rather than just a single `appendonly.aof` file as in older models.

This lesson belongs to the **Data Persistence** chapter of the Redis module. It combines AOF rewrites, fork/copy-on-write, fsync policies, disk/RAM capacity, file structure, backup/restore, Redis Cluster, and Java clients. The focus is on **understanding exactly what is guaranteed** and **avoiding dangerous operations on persistence files while Redis is running**.

## 1. Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish AOF, RDB, rewrite, fsync, and backups.
2. Explain why AOF grows in size after many writes.
3. Describe BGREWRITEAOF and fork/copy-on-write costs.
4. Identify base, incremental AOF, and manifest files in Redis 7+.
5. Explain why Redis continues recording writes during a rewrite.
6. Configure `auto-aof-rewrite-percentage` and `auto-aof-rewrite-min-size`.
7. Compare `appendfsync always/everysec/no` and `no-appendfsync-on-rewrite`.
8. Monitor `INFO persistence` to check rewrite progress and outcomes.
9. Budget free disk space, RAM headroom, and I/O before execution.
10. Handle disk full errors, corrupt/truncated AOFs, and verified restores.
11. Understand per-node AOF in Redis Cluster and failover limits.
12. Integrate safe observability in Java and practice on a test Redis.

## 2. AOF in the Redis Persistence Landscape

~~~mermaid
flowchart TD
    A["Client SET/HSET/INCR/XADD"] --> B["Redis dataset in RAM"]
    B --> C["RDB snapshot"]
    B --> D["AOF logs changes"]
    D --> E["AOF rewrite"]
    E --> F["Base + incremental + manifest (Redis 7+)"]
    C --> G["Recover Redis"]
    F --> G
~~~

| Aspect | RDB | AOF |
| --- | --- | --- |
| Data written to disk | Point-in-time snapshot | Dataset-modifying operations, or restructured base |
| Common files | `dump.rdb` or configured name | AOF file set, especially multi-part in Redis 7+ |
| When written | Per `save`/BGSAVE policy | Per write workload and fsync policy |
| Size | Snapshots are usually compact | Can grow due to many old operations |
| Space optimization | BGSAVE creates a fresh snapshot | BGREWRITEAOF creates a compacted AOF |
| Data loss risk | Since last snapshot if RDB-only | Depends on fsync, crashes, replication, and storage |
| Recovery time | Load snapshot | Load base and replay incremental parts |

When Redis enables both RDB and AOF, Redis normally prioritizes AOF on startup because AOF is expected to hold newer data. Exact behavior depends on configuration and version.

### 2.1. AOF Is Not an Audit Log

An AOF after rewrite no longer retains every historical operation. Therefore, do not use AOF to investigate who paid or edited an account, or treat it as an event log with business IDs and retention policies.

If auditing and durable job processing are needed, design a database, outbox, Redis Streams, or dedicated event logging system meeting those requirements.

### 2.2. Rewrite Differs from Backup

**Rewrite** optimizes the persistence set on the same system; it does not create an off-failure-domain copy. If the volume is deleted or corrupted, both the AOF and its rewritten files on that volume can be lost together.

**Backup** requires an independently recoverable dataset stored in an appropriate location and restore-tested.

## 3. Why Does AOF Become Larger Than Current State?

Suppose an application executes:

~~~redis
SET lab:aof:counter 0
INCR lab:aof:counter
INCR lab:aof:counter
INCR lab:aof:counter
INCR lab:aof:counter
~~~

Final state:

~~~text
lab:aof:counter = 4
~~~

Logically, recreating that state needs only a compact representation like:

~~~redis
SET lab:aof:counter 4
~~~

**This is purely a logical illustration.** Redis may rewrite into data-building commands or an RDB-formatted base, not necessarily emitting a literal `SET`.

AOF bloat commonly arises from:

- Repeatedly overwriting the same key.
- Frequent `INCR`/`DECR` or `HSET` updates.
- Adding then deleting elements no longer in the dataset.
- TTL causing data to expire after numerous operations.
- Deleting old keys and creating new keys per workload.
- A large portion of historical commands no longer needed for recovery.

### 3.1. Rewrite Can Eliminate Redundant Operations

Redis rebuilds a representation from the live dataset as a logical snapshot. Historical operations that were overwritten no longer need verbatim replay.

The goal is **state recovery**, not preserving **the entire journey of how state formed**.

### 3.2. No Guarantee Every File Shrinks Dramatically

If the dataset holds millions of live members/entries, the base remains large. If heavy writes arrive during the rewrite, the new incremental file can also grow large.

Measure actual outcomes instead of assuming "rewrite always saves 90% disk".

## 4. BGREWRITEAOF: Rewriting in the Background

Command:

~~~redis
BGREWRITEAOF
~~~

On a test Redis with AOF enabled:

~~~bash
redis-cli BGREWRITEAOF
redis-cli INFO persistence
~~~

The reply from BGREWRITEAOF indicates **the start or schedule request was accepted**, not proof the rewrite finished.

### 4.1. Logical Workflow

~~~mermaid
flowchart TD
    A["Redis appending AOF"] --> B["BGREWRITEAOF / auto-trigger"]
    B --> C["Fork child process"]
    C --> D["Child builds base from dataset snapshot"]
    C --> E["Parent continues serving writes"]
    E --> F["Incremental AOF holds new writes"]
    D --> G{"Rewrite succeeded?"}
    F --> G
    G -->|Yes| H["Switch active AOF set via manifest"]
    H --> I["Clean up old files safely"]
    G -->|No| J["Keep old recovery path, report error"]
~~~

The diagram illustrates the Redis 7+ model at a high level. Pre-7 Redis has a different file mechanism, so never apply new file-management instructions verbatim to older versions.

### 4.2. Redis Continues Serving Requests

Redis uses a background task to minimize blocking normal operations. Yet fork, CPU, COW RAM, and I/O during rewrite can still raise latency.

**Background does not mean "free".** Systems with tight p99 SLAs must measure actual impact before enabling scheduled rewrites during peak hours.

### 4.3. Do Not Invoke Multiple Rewrites Back-to-Back

If a rewrite or conflicting background persistence task is already running, a new request may be rejected or scheduled depending on version. Never loop BGREWRITEAOF repeatedly to force Redis to shrink files.

## 5. Fork and Copy-on-Write

When Redis forks a child, the child sees a dataset view at fork time. The OS allows parent and child to share unmodified memory pages via **copy-on-write (COW)**.

~~~text
T0:
    Parent and child have many shared memory pages.

T1:
    Child reads snapshot dataset to create base.
    Parent continues SET/HSET/INCR.
    A page written by parent may be copied due to COW.

T2:
    Child finishes base and reports result.
    Parent switches AOF set per version mechanism.
~~~

### 5.1. Why Does Peak RAM Rise?

If Redis modifies many memory pages while the child runs, COW drives up RSS. If Redis is near physical RAM or container limits, fork/COW can trigger memory pressure or OOM.

Monitor:

- `used_memory` and `used_memory_rss`.
- Memory fragmentation.
- Host and container memory headroom.
- COW metrics exposed by the Redis version.
- Write rate during rewrite.
- OS overcommit/fork policies.

Do not use on-disk AOF size to estimate the child's peak RAM.

### 5.2. Fork Latency and I/O

Forking can create a brief stall on the server, especially with large datasets. The child scans the dataset and writes the base while the parent appends new data.

If storage also serves other databases or concurrent RDB snapshots, I/O contention can spike sharply.

## 6. Multi-Part AOF in Redis 7+

Redis 7+ uses an AOF file set managed via a **manifest**. Illustrative layout:

~~~text
<dir>/
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.3.base.rdb
    appendonly.aof.3.incr.aof
~~~

These **are not fixed filenames**: names depend on `appendfilename`, sequence numbers, config, rewrites, and incremental file count.

### 6.1. Base File

The base represents the dataset at a checkpoint. With **aof-use-rdb-preamble yes**, the base is usually in RDB format, e.g.:

~~~text
appendonly.aof.3.base.rdb
~~~

The `.base.rdb` suffix does not mean AOF is off. Redis still treats it as the **base of the AOF set**, then replays incremental files.

Without RDB preamble, the base holds an AOF representation as supported by the version.

### 6.2. Incremental AOF Files

Incremental AOF holds changes occurring after the base state. During a rewrite, Redis can create a new incremental file to capture ongoing client writes.

**Losing one incremental file referenced by the manifest can make the backup unable to recover fully.**

### 6.3. Manifest

The manifest lists which files compose the active AOF set and their order. Illustrative example:

~~~text
file appendonly.aof.3.base.rdb seq 3 type b
file appendonly.aof.3.incr.aof seq 3 type i
~~~

- **type b** denotes base.
- **type i** denotes incremental.
- **seq** describes ordering.
- A manifest can list **multiple incremental entries**, not always just one file.

Never hand-edit the manifest, rename files, or alter `seq` to "fix errors". Redis manages consistency between the manifest and data files.

## 7. How Does Rewrite Proceed in Redis 7+?

Conceptual view:

~~~text
Before rewrite:
  Current manifest -> old base + old incrementals.

Start:
  Parent prepares new incremental file.
  Child builds new base from dataset at fork.
  Parent continues appending new writes.

On completion:
  Redis switches to valid manifest for new base
  and needed incrementals.
  Redis can clean up obsolete files.
~~~

### 7.1. Why Not Use Only the New Base?

The base created by the child reflects data around fork time. Writes received by the parent afterward are absent from it. Incremental AOFs store the subsequent changes required.

Logical recovery expression:

\[
\text{Recovered state} =
\text{base state} + \text{replayed valid incremental writes}
\]

This is **conceptual** addition, not summing two numbers. Redis must read and apply valid changes in manifest order.

### 7.2. Why Must Manifest Transitions Be Strictly Managed?

While the child creates new files, the old file set must remain a valid recovery path. If new files fail, you cannot replace the old set with an incomplete base.

**Do not pick the file with the newest timestamp and discard the rest.** File timestamps do not substitute for manifest logic.

### 7.3. If the Rewrite Child Fails

The server can keep using the prior valid persistence set, though a failed rewrite may leave intermediate files and impact disk space.

Do not delete every file named old or temp. Inspect logs, Redis status, manifest, backups, and version-specific cleanup procedures.

## 8. Pre-7 Redis: Avoid Confusing Models

Before multi-part AOF, Redis typically managed one main AOF file and rewrote via a temporary file swapped after merging changes accumulated during background work.

| Aspect | Pre-7 Redis | Redis 7+ |
| --- | --- | --- |
| Typical AOF shape | Single main file | Base, incremental, and manifest |
| Rewrite | Writes new AOF file then replaces | Builds new base and switches file set via manifest |
| Backup | Must back up active file consistently | Must preserve manifest and all referenced files |
| Restore | Loads version-compatible AOF | Loads base then replays valid incrementals |
| Repair tools | Depends on old file format | Must understand multi-part and manifest |

Do not apply old Redis file-cleanup shell scripts to Redis 7+ without verification.

## 9. Configuring AOF Names and Paths

Useful commands:

~~~bash
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfilename
redis-cli CONFIG GET appenddirname
redis-cli CONFIG GET dir
redis-cli CONFIG GET aof-use-rdb-preamble
~~~

Illustrative Redis 7+ config:

~~~conf
appendonly yes
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
dir "/var/lib/redis"
aof-use-rdb-preamble yes
~~~

**appenddirname** is the directory for multi-part AOF in supported versions; verify exact **dir**, Docker volumes, and filesystem permissions.

### 9.1. Do Not Hardcode Filenames in Backup Scripts

Java apps generally do not need to know AOF filenames. Backup tooling should inspect server config and identify the exact file set.

On managed Redis, providers may restrict `appendonlydir` access or `CONFIG SET`, so use provider-supplied APIs/backup services.

### 9.2. Do Not Move Files While Redis Is Appending

Moving, deleting, or overwriting files held open by Redis can desynchronize RAM state from on-disk persistence. Any storage migration requires a runbook, backups, controlled stop/cutover, and restore tests.

### 9.3. Do Not Treat Temporary Files as Trash

During rewrites, older files or files with different sequences may still be active or needed for crash recovery. Never decide cleanup based purely on filenames or modification dates.

## 10. Enabling AOF and Initial Rewrite

Basic configuration:

~~~conf
appendonly yes
~~~

On local or staging Redis:

~~~bash
redis-cli CONFIG GET appendonly
redis-cli INFO persistence
~~~

In some versions, enabling AOF when Redis already holds a dataset can trigger an initial AOF creation/rewrite process to persist existing data.

**Do not run CONFIG SET appendonly yes in production as a harmless check.** Enabling AOF can trigger forking, CPU, I/O, disk consumption, and require persistent post-restart config updates.

### 10.1. AOF Enabled Does Not Mean Every Write Is Safe

Know `appendfsync`, storage health, replication, backup systems, and RPO/RTO. A rebuildable cache Redis has different requirements from Redis holding critical data without an external source of truth.

### 10.2. AOF Does Not Create Cross-System Transactions

A Redis write and a SQL `COMMIT` are not atomic just because Redis enables AOF. Multi-system workflows need transactional outboxes, idempotency, or separate reconciliation.

## 11. Auto Rewrite: Percentage and Minimum Size

Redis can automatically trigger AOF rewrite when the file grows sufficiently above its base size and exceeds a minimum threshold.

~~~bash
redis-cli CONFIG GET auto-aof-rewrite-percentage
redis-cli CONFIG GET auto-aof-rewrite-min-size
redis-cli INFO persistence
~~~

Common example configuration:

~~~conf
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
~~~

| Parameter | Purpose |
| --- | --- |
| **auto-aof-rewrite-percentage** | Relative AOF growth threshold compared to base size |
| **auto-aof-rewrite-min-size** | Minimum size avoiding overly frequent rewrites |
| **aof_current_size** | Current AOF size as measured by Redis |
| **aof_base_size** | Baseline for computing percentage growth |
| **aof_rewrite_in_progress** | Current rewrite execution state |

### 11.1. Hypothetical Threshold Calculation

Given:

~~~text
aof_base_size = 100 MiB
auto-aof-rewrite-percentage = 100
auto-aof-rewrite-min-size = 64 MiB
~~~

Estimated trigger size:

\[
100 \times (1+100/100) = 200\ \text{MiB}
\]

When AOF reaches roughly 200 MiB and background persistence conditions permit, Redis may consider rewriting.

**This is a simplified model**, not an exact timing promise. Triggers also depend on Redis version, actual size, existing rewrites, and server state.

### 11.2. Why Is min-size Needed?

With a 1 MiB AOF, growing 100% to 2 MiB is not worth forking to rebuild files. Minimum size prevents excessive rewrites on small datasets.

### 11.3. Should Auto-Rewrite Be Disabled?

Percentage **0** normally disables automatic triggers without necessarily forbidding manual `BGREWRITEAOF`. If disabled, operator schedules and capacity alerts are mandatory; never let AOF grow without bounds.

## 12. Controlled Manual BGREWRITEAOF

When AOF is enabled, operators can run:

~~~bash
redis-cli BGREWRITEAOF
~~~

Check beforehand:

1. Target node, role, and version.
2. AOF enabled.
3. Whether another rewrite or BGSAVE is running.
4. Disk space and I/O capacity.
5. RAM/copy-on-write headroom.
6. Current traffic load and latency SLAs.
7. Backup status and recoverability.
8. Metrics/alerts to confirm rewrite success.

### 12.1. Command Reply Is Not Final Outcome

BGREWRITEAOF may report launch or scheduling. When another background job is active, execution may be deferred depending on version.

**Only conclude completion after checking INFO persistence and background task status.**

### 12.2. Do Not Run a Cron Calling Rewrite Continuously

If a rewrite has not finished, repeating the call will not compact files faster. Use auto-rewrite thresholds or bounded operational schedules—never a loop triggered by HTTP requests.

## 13. appendfsync: always, everysec, no

Redis can write AOF to OS buffers before data is durably synced to storage media.

~~~bash
redis-cli CONFIG GET appendfsync
~~~

| Value | Idea | Trade-Off |
| --- | --- | --- |
| **always** | Fsyncs very frequently per write policy | Better durability at higher I/O and latency cost |
| **everysec** | Usually fsyncs every second | Balances performance and durability |
| **no** | Lets OS decide flush timing | Potentially faster, higher data loss risk on crash |

### 13.1. everysec Is Not an Exact 1-Second Loss SLA

Disk overload, fsync delays, OS crashes, storage controllers, and failovers can yield worse outcomes than the name `everysec` intuitively suggests. Understand failure modes and measure RPO instead of making absolute assumptions.

### 13.2. Rewrite Differs from fsync

- **Rewrite** compacts the representation of live data.
- **Fsync** asks the OS to sync written bytes to storage.
- **Backup** copies the dataset to a recoverable location.
- **Replication** transmits data to other nodes.

These four mechanisms are related but **do not replace one another**.

### 13.3. Does Not Solve Exactly-Once

If a client sends EXEC/INCRBY, the server executes it, and the reply drops, `appendfsync always` cannot inform the client the request ran. Non-idempotent retries still require operation IDs and reconciliation.

## 14. no-appendfsync-on-rewrite

Inspect config:

~~~bash
redis-cli CONFIG GET no-appendfsync-on-rewrite
~~~

Example:

~~~conf
no-appendfsync-on-rewrite no
~~~

In applicable versions, this option adjusts AOF fsync behavior while background rewrite/save is active.

### 14.1. Why Does This Option Exist?

While a child writes a large base, parent appends/fsyncs can contend for I/O. Skipping fsyncs during that window can reduce disk-contention latency.

### 14.2. Durability Trade-Off

Reducing fsync calls widens the potential data loss window on crash. Do not toggle a flag for benchmark speed without evaluating RPO.

### 14.3. If the Disk Is Chronically Slow

Examine storage latency, queue depth, write rate, overlapping snapshots, and storage upgrades instead of merely suppressing fsync.

## 15. Estimating Disk Space for Rewrite

Common mistake:

~~~text
Old AOF set = 1 GiB
Expected new base = 650 MiB
=> Only need 650 MiB free
~~~

During a rewrite, Redis may simultaneously retain:

- The valid old AOF set.
- The new base being written.
- The incremental receiving live writes.
- Temporary/manifest files.
- RDB snapshots, backups, and other files on the volume.

### 15.1. Headroom Calculation Example

~~~text
Old AOF set:                    1,000 MiB
New base:                         650 MiB
Incremental during rewrite:       180 MiB
Reserve:                          not yet included
~~~

At some phase, **both old set and new files** must coexist. You cannot look solely at the post-compaction file size.

Estimate:

\[
D_{\text{peak}}\approx
D_{\text{old}}+
D_{\text{new-base}}+
D_{\text{incremental}}+
D_{\text{other}}+
D_{\text{reserve}}
\]

This is a capacity model, not a Redis-enforced formula. Size margins based on write rate, rewrite duration, storage characteristics, and co-located backups.

### 15.2. Disk Full Mid-Rewrite

Consequences can include the child failing to finish the base, parent AOF append/fsync errors, write rejections, or difficult startup recovery.

**Never delete the manifest or active incremental files** to free space. Prioritize safely expanding disk, checking existing backups, and recovering via runbook.

## 16. INFO persistence: Reading Rewrite State

~~~bash
redis-cli INFO persistence
~~~

Common fields depending on version:

| Field | Meaning |
| --- | --- |
| **aof_enabled** | Whether AOF is enabled |
| **aof_rewrite_in_progress** | Rewrite currently running |
| **aof_rewrite_scheduled** | Rewrite queued/scheduled |
| **aof_last_bgrewrite_status** | Outcome of latest background rewrite |
| **aof_current_size** | Current AOF size |
| **aof_base_size** | Baseline for auto-rewrite |
| **aof_last_write_status** | AOF write status where available |
| **aof_delayed_fsync** | Signal of delayed fsyncs |
| **aof_last_cow_size** | COW of latest background write where available |
| **rdb_bgsave_in_progress** | RDB save currently running |

Field names and availability vary by Redis version.

### 16.1. Do Not Confuse Prior Outcome with Active Task

Hypothetical example:

~~~text
aof_enabled:1
aof_rewrite_in_progress:1
aof_last_bgrewrite_status:ok
aof_current_size:209715200
aof_base_size:104857600
~~~

**aof_last_bgrewrite_status:ok** may reflect only the prior rewrite, while `in_progress=1` shows a new run is still active.

### 16.2. Final Verification Criteria

- `in_progress` returns to 0.
- `last_bgrewrite_status` reflects final outcome.
- Redis logs show no fork/I/O errors.
- Disk/RSS/latency return to normal levels.
- Keys remain readable with expected values.
- Backup/restore tests remain valid.

Merely seeing a smaller file does not prove it can recover data cleanly.

## 17. Crashes at Different Rewrite Stages

### 17.1. Before Rewrite

Redis has the active persistence set. Writes fsynced/replicated per config have a chance of recovery; never assume all newest writes are durable.

### 17.2. Child Creating Base

The old AOF set must remain a valid recovery path while the new base may be unfinished. Multi-part AOF is designed to manage state transitions.

Un-fsynced data can still be lost on crash, especially on physical storage failure or intense write traffic.

### 17.3. Manifest Transition

Redis manages the manifest to select the active file set. Never hand-pick files by newest timestamp or edit sequences if the server fails to start.

Preserve logs, files, and manifest, select the matching version, and execute a verified recovery procedure.

### 17.4. After Rewrite

The new base and valid incrementals serve future startups; subsequent writes continue appending to AOF per active policy. Rewrites do not freeze dataset state.

## 18. Truncated AOF, Corruption, and Inspection

~~~bash
redis-cli CONFIG GET aof-load-truncated
~~~

In supported versions, this setting can allow Redis to handle certain cases of a **truncated AOF tail** after a crash.

**It cannot fix every error**: corrupted base files, manifests referencing missing files, mid-file byte corruption, incompatible formats, or bad business data.

### 18.1. redis-check-aof

Redis provides **redis-check-aof** matching the format/version to inspect or help repair errors. Running repair mode **--fix** can truncate data.

Never run `--fix` directly on live production AOF sets. Instead:

1. Isolate the instance and preserve originals.
2. Create an intact copy of the manifest and all related files.
3. Use the exact matching version of the tool.
4. Inspect before repairing.
5. Assess data potentially lost.
6. Repair only on an approved working copy.
7. Restore onto a test instance and reconcile business data.

### 18.2. Do Not Mistake Permission Errors for Corruption

Redis may fail to read/write AOF due to ownership, read-only filesystems, mount options, SELinux/AppArmor, or quotas. Diagnose the root cause before altering files; never open permissions across the whole filesystem as a quick workaround.

## 19. Consistent Multi-Part AOF Backups

Illustrative file set:

~~~text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.5.base.rdb
  appendonly.aof.5.incr.aof
  appendonly.aof.6.incr.aof
~~~

Backups must include **the manifest and all referenced files**, plus config/Redis version needed to restore.

### 19.1. Copying File-by-File While Redis Writes Is Risky

~~~text
T0: copy manifest
T1: Redis completes rewrite, switches manifest
T2: copy base
T3: copy incremental
~~~

Files captured at staggered moments may not belong to the same valid set.

### 19.2. Backup Strategies

Depending on infrastructure:

- Consistent filesystem/volume snapshots compatible with Redis.
- Dedicated backup tooling/provider APIs.
- Controlled server/write quiesce when a static file copy is needed.
- Creating a complete RDB snapshot as a separate backup mechanism.
- Storing backups outside the failure domain with matching config/ACL metadata.
- Periodic restore testing.

An independent Redis snapshot does not create a consistent cross-database transaction with SQL if workflows write to both.

## 20. Restoring on an Isolated Instance

~~~text
Preparation:
  Redis version supporting the format.
  Clean volume with ample free disk.
  Manifest plus all referenced files.
  Matching appendonly/appenddirname/dir config.

Execution:
  Stop target instance if running.
  Place backup set into valid path.
  Verify owner and file permissions.
  Start Redis to load base and incrementals.
  Inspect logs and INFO persistence.
  Verify keys, types, TTLs, and sample data.
  Reconcile business data before opening traffic.
~~~

### 20.1. Do Not Overwrite Files on a Running Redis

Redis holds RAM state and open file handles; overwriting AOF directly under a live primary can mismatch state and persistence.

### 20.2. Do Not Arbitrarily Delete Incrementals to Roll Back

Incrementals may contain newer writes after the base. Deleting them can lose data—it is not a safe compaction operation.

### 20.3. TTL Considerations During Restore

A key whose TTL was alive at backup time may have expired by startup after downtime. Thus post-restore key counts may differ; account for timestamps, TTLs, and recovery targets.

## 21. Replication, Failover, and Data Durability

Redis replication is typically asynchronous. When a client writes to primary:

~~~mermaid
flowchart LR
    A["Client"] --> B["Redis primary"]
    B --> C["RAM Dataset"]
    B --> D["AOF append/fsync"]
    B --> E["Replica receives writes asynchronously"]
    D --> F["Local disk"]
~~~

A successful write reply from the primary **does not necessarily** prove:

- Replicas received the change.
- Replicas fsynced the change.
- Local disk fsynced to every desired guarantee level.
- Failover will promote a replica containing all newest writes.

### 21.1. BGREWRITEAOF Does Not Create Synchronous Replication

AOF rewrite only compacts the persistence set on **the node running the rewrite**. It does not broadcast a consensus snapshot to all replicas or create distributed transactions.

Replicas maintain their own persistence configs and background tasks. Never treat a primary rewrite succeeding as proof every replica has a fresh AOF.

### 21.2. WAIT and WAITAOF

Commands that can strengthen post-write acknowledgement in appropriate versions:

- **WAIT**: waits for a count of replicas to acknowledge receiving prior writes per Redis semantics.
- **WAITAOF**: in supported versions, waits for local/replica AOF write conditions.

They raise assurance levels yet **do not turn Redis into an absolute strong-consistency system** and do not prevent every failover data loss case.

### 21.3. Failover Around Rewrite

If the primary changes mid-BGREWRITEAOF, identify each node's new role, its own AOF state, and persistence config. Never send admin commands using a stale primary list without refreshing topology.

## 22. Redis Cluster: Per-Node Persistence, Not Cluster-Wide

Redis Cluster partitions keys by hash slot. **Each Redis process has its own AOF file set and rewrite state.**

~~~text
Primary A:
  appendonlydir A
  aof_rewrite_in_progress A

Primary B:
  appendonlydir B
  aof_rewrite_in_progress B

Primary C:
  appendonlydir C
  aof_rewrite_in_progress C
~~~

Consequences:

1. `BGREWRITEAOF` on A does not rewrite B's files.
2. Free disk on A does not represent free disk on B.
3. Backing up one node is not a complete Cluster backup.
4. Simultaneous rewrites across many nodes can trigger fork/COW and I/O peaks.
5. On failover, verify persistence settings on the new primary.

### 22.1. Avoid Simultaneous Rewrites on Shared Hosts/Storage

If three primaries share a host or storage backend, concurrent forking and base writing can spike latency, memory pressure, or I/O saturation.

Stagger operations based on load and capacity; never blindly trigger BGREWRITEAOF across all nodes at once for convenience.

### 22.2. Managed Redis

Providers may restrict CONFIG, BGREWRITEAOF, and physical AOF file access. Use supported APIs, backup features, and monitoring; never try shell scripts touching inaccessible `appendonlydir` paths.

## 23. Java/Lettuce: Safe AOF Observability

Normal business Java apps **should not call BGREWRITEAOF**. An observability tool can query `INFO persistence` to display status and fire alerts.

Lettuce example on standalone local Redis:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class PersistenceMonitor {

    public String readPersistenceInfo() {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands = connection.sync();
            return commands.info("persistence");
        } finally {
            client.shutdown();
        }
    }
}
~~~

Illustrative only, omitting TLS/auth/Cluster setup. In production, `RedisClient` is typically reused across the application lifecycle rather than created per HTTP request.

### 23.1. Parsing INFO by Field Name

INFO returns text of name–value pairs. Java should:

1. Skip empty lines and comment lines.
2. Split on the first colon.
3. Parse numbers with format/range checks.
4. Tolerate new or missing fields across versions.
5. Never conclude a rewrite succeeded solely because one status field says `ok`.

### 23.2. Classifying Health

Pseudo-code:

~~~text
info = read INFO persistence

if aof_enabled != 1:
    report AOF_DISABLED
else if aof_rewrite_in_progress == 1:
    report REWRITE_RUNNING
else:
    report aof_last_bgrewrite_status

check aof_delayed_fsync trend
compare aof_current_size / aof_base_size
join metrics for disk free and Redis RSS
~~~

Host free disk typically requires node exporters/monitoring systems outside Redis `INFO`.

### 23.3. Operational Permissions

If an admin page needs to trigger rewrites, enforce strong authorization, auditing, and rate limits, and prefer orchestration operators over business app HTTP endpoints.

Never allow an unauthenticated request to trigger fork/rewrite and choke storage.

## 24. Metrics and Alerting

| Metric | Question to Answer |
| --- | --- |
| **aof_enabled** | Does the node have AOF enabled per policy? |
| **aof_current_size** | Is AOF growing rapidly? |
| **aof_base_size** | Is the rewrite trigger approaching? |
| **aof_rewrite_in_progress** | Is a rewrite currently active? |
| **aof_rewrite_scheduled** | Is a rewrite deferred/waiting? |
| **aof_last_bgrewrite_status** | Did the latest rewrite succeed? |
| **aof_delayed_fsync** | Is I/O causing fsync delays? |
| **aof_last_cow_size** | How much memory did fork/COW consume? |
| **used_memory_rss** | How much RSS is Redis using? |
| **disk_free_bytes** | Does the volume have enough headroom? |
| **disk_write_latency** | Is storage congested? |
| **restore_test_success** | Are backups genuinely restorable? |

Names like `disk_free_bytes` and `restore_test_success` are **monitoring system suggestions**, not necessarily Redis `INFO` fields.

### 24.1. Alerts to Have

- Repeated rewrite failures.
- Rapid AOF growth or prolonged failure to compact.
- Free disk dropping below actual rewrite peak margin.
- `aof_delayed_fsync` rising during busy hours.
- Fork failures, high COW, OOM, or Redis restarts.
- Unusually long rewrite runs.
- Failed or overdue backup/restore tests.
- Write p99 latency spikes around background persistence.

Never apply one flat free-disk threshold like 10% across all datasets; measure peak file footprints and throughput per node.

## 25. Runbook: Before, During, and After BGREWRITEAOF

### 25.1. Read-Only Preflight

~~~bash
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO replication
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET auto-aof-rewrite-percentage
redis-cli CONFIG GET auto-aof-rewrite-min-size
redis-cli CONFIG GET aof-use-rdb-preamble
~~~

Correlate filesystem/host metrics for free disk and COW headroom. Confirm the right Redis node/role/topology, no active rewrite, and no overlapping heavy maintenance.

### 25.2. Execute When Conditions Permit

~~~bash
redis-cli BGREWRITEAOF
~~~

Run only on authorized instances with full monitoring and error-handling capability.

### 25.3. Observe

~~~bash
redis-cli INFO persistence
redis-cli INFO memory
redis-cli LATENCY LATEST
redis-cli SLOWLOG GET 10
~~~

Run periodic checks via monitoring tools rather than tight polling. SLOWLOG reflects part of server execution, not end-to-end Java latency.

### 25.4. Verify

- `in_progress` back to 0.
- `last_bgrewrite_status` reflects final outcome.
- Logs show no persistence/fork/I/O errors.
- Disk and RAM are normal.
- Test/business keys hold expected states.
- Backup pipelines and restore tests remain healthy.

### 25.5. When Rewrite Fails

1. Preserve the current AOF/manifest set intact.
2. Collect logs, `INFO persistence`, and disk/memory metrics.
3. Fix the root cause (disk, fork, permissions, storage).
4. Never delete files referenced by the manifest.
5. Retry rewrite only with sufficient headroom.
6. If data recovery is required, use backups and restore runbooks in an isolated environment.

## 26. Case Study: 80 GiB AOF, 16 GiB Disk Remaining

A Redis primary has:

~~~text
Dataset in RAM:                25 GiB
Current AOF:                   80 GiB
Base size after last rewrite:  30 GiB
Volume capacity:              120 GiB
Used:                         104 GiB
Free:                          16 GiB
Write rate:                    10 MiB/s
~~~

An operator wants to run BGREWRITEAOF immediately to shrink AOF. That is a high-risk decision.

### 26.1. Why Should You Not Start Yet?

During rewrite, Redis may retain the old AOF set while writing a new base and new incrementals concurrently. With 16 GiB free, **disk can fill up before Redis successfully switches the manifest**.

Even though the new base is smaller than 80 GiB, that does not prove peak disk occupancy is safe.

### 26.2. Safer Plan

1. Inspect current/base AOF sizes, disk utilization, logs, and write latency.
2. Estimate rewrite duration and incoming write bytes during that window.
3. Check RAM/COW headroom and container limits.
4. Expand volume capacity or migrate storage with a rollbackable plan.
5. Never delete manifests/incrementals to reclaim space.
6. Once space suffices, pick a quiet window and run rewrite.
7. Monitor outcome; allow cleanup only via Redis mechanisms/verified procedures.
8. Verify independent backup/restore.

### 26.3. Wrong Approaches

- Switching `appendfsync no` thinking it immediately shrinks AOF.
- Deleting old-looking files without checking manifest usage.
- Overwriting a new base onto a live Redis.
- Sending BGREWRITEAOF repeatedly after `ENOSPC` errors.
- Believing files with the latest timestamp are guaranteed sufficient for restore.

## 27. Hands-On Exercises on Local or Staging Redis

All operations are strictly for test Redis, key prefix **lab:aof:**. Never practice on production or critical data.

### Exercise 1 — Inspect Persistence

~~~bash
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli INFO persistence
~~~

Record AOF enabled state, fsync policy, and rewrite status.

### Exercise 2 — Command History vs. Final State

~~~bash
redis-cli SET lab:aof:counter 0
redis-cli INCRBY lab:aof:counter 10
redis-cli INCRBY lab:aof:counter 20
redis-cli INCRBY lab:aof:counter 30
redis-cli GET lab:aof:counter
~~~

Expected result **60**. Explain why replaying full history versus compacting state can differ in size.

### Exercise 3 — Trigger BGREWRITEAOF

On a lab Redis with AOF enabled:

~~~bash
redis-cli INFO persistence
redis-cli BGREWRITEAOF
redis-cli INFO persistence
~~~

Wait until rewrite actually finishes, inspecting `aof_last_bgrewrite_status` and changes in current/base size.

### Exercise 4 — Identify Manifest

On a test instance with volume inspection access, distinguish manifest, base, incremental, and temp files in `appenddirname`.

**Observe only; never edit or delete any file while Redis is running.**

### Exercise 5 — Calculate Auto-Trigger Threshold

Suppose `base=100 MiB`, `percentage=100`, `min-size=64 MiB`. Threshold is roughly `200 MiB`. If `percentage=50`, the model threshold is roughly `150 MiB` when other conditions hold.

### Exercise 6 — Compare fsync Policies

Build a pros/cons table for:

~~~conf
appendfsync always
appendfsync everysec
appendfsync no
~~~

Explain impacts on latency, I/O, and crash data loss exposure.

### Exercise 7 — Calculate Incremental Growth

Given a write rate of 20 MiB/s and a 120-second rewrite:

\[
20\times120 = 2400\ \text{MiB}
\]

Estimate required headroom if the old AOF set is 2 GiB and expected new base is 1.3 GiB, before reserve/temp files. Why isn't 1.3 GiB free enough?

### Exercise 8 — RDB Preamble

Inspect `aof-use-rdb-preamble`. Explain why a base with `.rdb` extension is still an AOF component and why incremental files remain necessary for post-snapshot writes.

### Exercise 9 — Crash Mid-Rewrite

Sketch three moments: pre-fork, mid-base-creation, post-manifest-switch. For each, explain the valid persistence set, un-fsynced write risk, and why old/new files must not be deleted manually.

### Exercise 10 — Restore Test

Create a proper backup using test tools/volume snapshots and restore onto another Redis instance:

1. Use a compatible Redis version.
2. Keep the manifest and all referenced files.
3. Configure `dir`/`appenddirname`/`appendonly` accurately.
4. Start up and inspect Redis logs.
5. Read `lab:aof:counter`, types, TTLs.
6. Record restore time, errors, and reconciliation results.

### Exercise 11 — Java Monitoring

Using `PersistenceMonitor` from Section 23, parse `INFO` fields and define alert rules for failed rewrites, excessive duration, or rising fsync delays.

### Exercise 12 — Production Cluster Design

A Cluster has six primaries, 20 GiB RAM each, AOF `everysec`, continuous writes. Design auto-rewrite thresholds, stagger policy to avoid simultaneous forks, backups, RPO/RTO, disk alerts, restore testing, and operational ownership.

## 28. Self-Assessment Questions

1. How does AOF support Redis recovery?
2. Why can AOF be large even when the current dataset is small?
3. How does `BGREWRITEAOF` differ from `BGSAVE`?
4. Does rewrite preserve complete request history?
5. Why does the child process need `fork` and COW?
6. How can rewrite drive up RSS?
7. What file types exist in Redis 7+ multi-part AOF?
8. How does the manifest determine the recovery file set?
9. Why shouldn't you edit `seq` or rename files inside the manifest?
10. Does a `.rdb` base file mean AOF is disabled?
11. What do incremental files store?
12. Why must Redis retain writes occurring while the child builds the base?
13. Why can't old files be deleted purely by timestamp?
14. What baseline does `auto-aof-rewrite-percentage` measure against?
15. What is the purpose of `auto-aof-rewrite-min-size`?
16. Once `BGREWRITEAOF` replies, is the rewrite done?
17. Does `appendfsync everysec` strictly guarantee losing at most one second?
18. How does rewrite differ from fsync and backup?
19. How does `no-appendfsync-on-rewrite` affect durability?
20. Why can rewrite temporarily fill up disk?
21. How should `aof_rewrite_in_progress` and `aof_last_bgrewrite_status` be read together?
22. If a rewrite child errors, should you delete the manifest manually?
23. Does `aof-load-truncated` fix every form of corruption?
24. What data loss can `redis-check-aof --fix` cause?
25. Which files must a multi-part AOF backup retain?
26. Why shouldn't you copy AOF files one-by-one during live writes?
27. What should a restore test verify beyond clean startup?
28. How does TTL affect comparing post-restore key counts?
29. Does each Redis Cluster node maintain its own persistence set?
30. Does `BGREWRITEAOF` on primary A directly affect B's AOF?
31. Are replication/failover solved by rewrites?
32. Why shouldn't a Java business API invoke `BGREWRITEAOF` on every request?
33. Which metrics help spot disk-full risk before a rewrite?
34. Why is AOF unsuitable as a business audit log?
35. How do RPO, RTO, disk, COW memory, and restore tests relate?

## 29. Summary and Operational Rules

To operate AOF safely, answer five questions:

1. **How is Redis persisting data?** Know `appendonly`, `appendfsync`, version, and `aof-use-rdb-preamble`.
2. **When does it rewrite?** Monitor auto-rewrite thresholds, current/base size, and `BGREWRITEAOF` status.
3. **Which file set is valid?** On Redis 7+, keep the manifest, base, and all referenced incrementals.
4. **Are resources sufficient?** Capacity-plan for peak disk, fork/COW RAM, CPU/I/O, and write rate.
5. **Can it recover?** Maintain consistent off-failure-domain backups, runbooks, and periodic restore tests.

**Key takeaway:** **AOF rewrite produces a compact representation of surviving Redis state**, but it is not a backup, does not replace fsync, and does not guarantee exactly-once processing. **Redis 7+ uses a manifest to manage base/incremental file sets**, so manually deleting or renaming files on a running Redis risks breaking recovery. Monitor `INFO persistence`, keep ample disk/RAM headroom, understand fsync and failover, and test restoration on an isolated instance before trusting that your system has reliable persistence.
