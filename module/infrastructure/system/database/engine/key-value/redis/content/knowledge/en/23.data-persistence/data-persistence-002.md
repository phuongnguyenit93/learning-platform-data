# Creating RDB Snapshots with SAVE and BGSAVE in Redis

> **Chapter:** Data Persistence  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Focus:** RDB snapshots, `SAVE` and `BGSAVE`, fork/copy-on-write mechanisms, snapshot verification, automatic configuration, backup/restore, AOF interaction, replication/cluster, Java Jedis, and operational safety.

Redis processes data primarily in RAM. As a result, commands like `GET`, `SET`, `HSET`, `SADD`, `ZADD`, and `XADD` have low latency, but if the entire server abruptly stops, **data residing only in RAM can disappear**. To recover on restart, Redis supports persistence mechanisms, among which **RDB (Redis Database snapshot)** writes the point-in-time state of data to a binary file on durable storage.

There are two key commands in this topic:

- `SAVE` creates an RDB **synchronously inside the Redis process**, blocking command processing for other clients while writing the snapshot. This is usually **not** suitable for production.
- `BGSAVE` instructs Redis to create an RDB **in the background**: Redis spawns a child process via `fork()`, the parent continues serving clients, and the child writes a consistent snapshot of the data as of the fork time.

However, an accepted `BGSAVE` **does not mean the RDB file was saved successfully**. A successfully created RDB **does not guarantee all writes after the snapshot time are saved**. And a `dump.rdb` file **is not automatically a safe backup** if it sits solely on the same disk as Redis.

This lesson aims at understanding the exact mechanics, verifying via metrics, choosing how to persist, and operating without data loss.

## 1. Learning Objectives and Scope

After this lesson, you will be able to:

1. Explain RDB as a **point-in-time snapshot** and determine the data interval potentially lost during a server failure.
2. Distinguish `SAVE`, `BGSAVE`, and automatic saving via `save` rules.
3. Describe the `fork → child writes temporary file → replaces old RDB file` lifecycle and how Redis continues handling writes.
4. Understand copy-on-write (COW), fork overhead, memory headroom, and I/O pressure.
5. Use `CONFIG GET save`, `dir`, `dbfilename`, and `INFO persistence` to inspect snapshot conditions.
6. Verify `BGSAVE` success via `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, and `LASTSAVE`.
7. Distinguish RDB from AOF, replication, and offline backups; understand file selection rules on restart.
8. Identify disk full, permissions, fork failures, memory pressure, and `stop-writes-on-bgsave-error`.
9. Design safe backup, recovery, restore drills, and integrity verification workflows.
10. Understand the impact of Redis Cluster, containers, managed Redis, and ACL permissions.
11. Use Jedis to monitor/execute `BGSAVE` inside an authorized administrative tool.
12. Complete labs on a **dedicated practice Redis**, without impacting live environments.

**Scope:** this lesson focuses on creating RDB snapshots. Topics like AOF, high availability, backup rotation, and disaster recovery are explained as needed to use `SAVE`/`BGSAVE` properly, not treated as mutually exclusive substitutes.

## 2. What Is RDB? Point-in-Time Data Snapshot

An RDB snapshot is a binary file containing the state of Redis data within an **instance** scope at the time of capture, including existing keys and values along with necessary metadata such as expiration information. The default filename is typically `dump.rdb`, though it can be changed via configuration.

Example:

```redis
SET lab:rdb:002:product:101 "keyboard"
HSET lab:rdb:002:account:7 plan basic active true
SADD lab:rdb:002:categories devices books
XADD lab:rdb:002:events * event_id evt-1 kind created
EXPIRE lab:rdb:002:product:101 3600
```

RDB does not only save String types; Redis has mechanisms to serialize all supported data types of the instance. Data with a TTL is recorded with expiration metadata, **not** renewed relative to restore time. A key already expired by the wall clock upon reload may no longer exist after restore.

### 2.1. Point-in-Time Snapshot Differs from Per-Write Logs

```text
Time                 t0             t1             t2             t3
                     |--------------|--------------|--------------|
Redis RAM            A=10           A=11           A=12           A=13
                     |
                     +---- BGSAVE starts, snapshot represents state at t0
                                                  |
                                                  +---- RDB write finishes
                                                                  |
                                                                  +---- Power loss
```

If the newly created RDB file only represents the state at `t0`, changes at `t1`–`t3` **are not necessarily in that file**, even though Redis returned `OK` to clients at later moments.

That is the difference between:
- **Snapshot point**: the moment data is captured for writing.
- **Snapshot completion time**: the moment the child finishes writing the RDB file.
- **Write acknowledgment time**: the moment the client receives a success reply from Redis for a command.

These three timestamps are not synonymous.

### 2.2. RDB Is Not an Event Log

If you need to inspect every `INCR` that occurred, a final RDB only holds the **current counter value** at snapshot time; it does not provide a history of increment commands. If business event replay is needed, design Redis Streams, outboxes, or durable logs with appropriate policies.

### 2.3. RDB Is Not an Independent Backup on the Same Disk

A `dump.rdb` sitting beside the Redis process does not protect against disk failure, accidental volume deletion, ransomware, or total machine loss. **Backups** require a copy in an independent location, hash/size checks, retention policies, and **restore drills**.

## 3. SAVE vs. BGSAVE: The Most Important Differences

| Criterion | `SAVE` | `BGSAVE` |
| --- | --- | --- |
| Execution method | Synchronous inside the Redis process | Spawns a child process, writes snapshot in background |
| Serving client commands during write | **Blocked** until SAVE finishes | Parent continues serving, aside from fork/resource pauses |
| When command returns success | SAVE task is finished | Background task **was started or scheduled**, not necessarily finished |
| Child process overhead | No fork needed to write RDB | Fork, COW, RAM/headroom, and I/O |
| Latency risk | Blocks all clients for the entire RDB write duration | Brief fork stall; COW and disk pressure still affect p99 |
| Recommended environment | Lab/very special maintenance windows, last resort when fork fails | Standard Redis Open Source option for manual snapshots |
| Tracking outcome | Command reply and INFO/logs | `INFO persistence`, `LASTSAVE`, logs, and file |
| Redis Cloud/Software | Not directly supported by default | Not directly supported by default; use product backup mechanisms |

### 3.1. Syntax

```redis
SAVE
BGSAVE
BGSAVE SCHEDULE
```

`SAVE` is synchronous and returns `OK` after writing completes or an error if unable to execute. `BGSAVE` typically returns a message like `Background saving started` or `Background saving scheduled` depending on context/version.

**Do not interpret `Background saving started` as `snapshot completed`.** This only confirms Redis accepted starting the task.

### 3.2. What Does SAVE Block?

During `SAVE`, Redis writes data on the main process and does not normally process commands from other clients. Consequences include:
- HTTP handlers calling Redis may time out.
- New connections may queue up or hit limits.
- API SLAs may be violated if the snapshot takes long.
- Dataset size and disk speed dictate the blocking duration.

Do not use `SAVE` as a "quick backup" command in production merely because it seems simpler than `BGSAVE`.

### 3.3. BGSAVE Is Not Completely "Zero Performance Impact"

Redis must execute `fork()`. On certain OSes/large datasets, forking can briefly pause the parent. While the child writes, COW and CPU/I/O contention still impact Redis. Monitor `latest_fork_usec`, bgsave duration, memory/RSS, p99 latency, and set alerts.

## 4. How BGSAVE Works: Parent, Child, Temporary File, and Safe Replacement

Conceptual path:

```mermaid
flowchart TD
    A[Client calls BGSAVE or save rule triggers] --> B[Redis parent checks for conflicting background jobs?]
    B -->|Allowed| C[fork child process]
    B -->|Not allowed| X[Return error or schedule depending on case]
    C --> D[Parent continues processing clients]
    C --> E[Child writes data snapshot to temporary RDB]
    D --> F[New writes trigger copy-on-write when needed]
    E --> G{Write succeeded?}
    G -->|Yes| H[Replace final RDB with new file]
    G -->|No| I[Keep prior RDB, log error and failed status]
    H --> J[INFO/LASTSAVE confirm completion]
```

Step-by-step explanation:

1. Redis receives the `BGSAVE` command.
2. If state permits, Redis creates a **child** via `fork()` on supported platforms.
3. The child sees a view of data at fork time per OS semantics.
4. The parent continues receiving/writing Redis commands.
5. The child writes a **temporary** RDB file.
6. If writing succeeds, the temporary file replaces the target RDB file using Redis/OS-appropriate safe mechanisms.
7. Redis updates status, statistics, and the last successful save timestamp.

### 4.1. Why Not Overwrite dump.rdb Directly from Byte Zero?

If Redis opened `dump.rdb` directly and overwrote from the first byte, an interruption mid-write could destroy the **last good snapshot**. By writing to a temporary file and replacing upon completion, Redis prevents an incomplete RDB from being treated as the latest valid file in ordinary cases.

**Do not infer** this grants absolute durability against every hardware, power, filesystem, or distributed storage failure. Independent backups and restore verification remain necessary.

### 4.2. When Is the Snapshot State Determined?

The child is forked at a specific point in time. Logically, the child's snapshot represents state at that fork point; new writes processed by the parent afterward **do not automatically appear** in the snapshot being written.

This explains why `BGSAVE` can keep serving queries continuously while the RDB image stays consistent: the data the child sees is not mutating unpredictably mid-write.

### 4.3. What If Writing Fails?

On disk full, wrong permissions, or child errors, Redis may:
- Write an error to the log.
- Set `rdb_last_bgsave_status` to `err`.
- Not update `LASTSAVE` for the failed attempt.
- Preserve the old RDB if the new snapshot failed to replace it.

Do not treat an existing `dump.rdb` as proof that the **just-requested BGSAVE succeeded**. It could be hours old.

## 5. Copy-on-Write (COW): Background Snapshots Still Need RAM

When `fork()` creates a child, the OS does not immediately copy the entire RAM dataset to a separate memory region. Parent and child initially reference the same physical pages; when either needs to modify content, the OS creates a page copy via **copy-on-write**.

```text
Immediately after fork:
    Parent ──┐
             ├──> Page A (same physical data)
    Child  ──┘

After parent modifies a key in Page A:
    Parent ─────> Page A' (new copy)
    Child  ─────> Page A  (old image for writing RDB)
```

### 5.1. Do Not Naively Calculate COW by Key Byte Size

Updating a few bytes can trigger copying an entire memory page. Actual usage depends on memory pages, allocator, write frequency, dataset size, and child lifetime. There is no fixed formula like "COW = X% dataset" valid for all applications.

### 5.2. Headroom Estimation Example

Suppose Redis holds 8 GiB of active data and many clients continuously update large keys while the child writes the RDB. During bgsave, the OS may need to keep both old pages for the child and new pages for the parent, raising RSS/physical memory significantly.

Therefore:
- `maxmemory = 8 GiB` does not mean an 8 GiB RAM container is safe for BGSAVE.
- Do not set container RAM limits tightly matching Redis `used_memory`.
- Memory headroom is required for COW, page tables, kernel, client buffers, replication/AOF buffers, allocator fragmentation, and fork operations.
- When RAM runs short, `fork()` can fail or the kernel/container OOM killer can terminate processes.

### 5.3. Metrics to Monitor

Commonly useful commands:

```redis
INFO persistence
INFO memory
INFO stats
```

Observe:
- `rdb_last_cow_size`: COW bytes from the most recent RDB fork when provided by the version.
- `used_memory`, `used_memory_rss`, and fragmentation.
- `latest_fork_usec` in `INFO stats`: duration of the latest fork in microseconds.
- VM/container memory limits, peak RSS, and OS OOM logs.

### 5.4. Transparent Huge Pages and Latency

On Linux, Transparent Huge Pages (THP) can make COW significantly more resource-intensive in certain workloads. Redis operational docs generally recommend checking/configuring THP for specific environments. Do not alter kernel settings or overcommit in production purely from lesson examples; OS changes must be vetted by SRE/DBAs per OS and deployment type.

## 6. SAVE: Understanding True Value and Limits

Redis describes `SAVE` as creating an RDB snapshot **synchronously**. In most production environments, it should not be used because it blocks all other clients. One special scenario to consider is when the system cannot `fork()` a child for `BGSAVE`, yet an operator needs a recent dump and can accept downtime.

### 6.1. Do Not Use SAVE as a Health Check

Wrong:

```text
GET /health → redis SAVE → if OK then Redis is healthy
```

This can make every health check call **block Redis**, especially dangerous when load balancers poll repeatedly.

Better:
- Health checks verify connectivity and essentials with lightweight commands.
- Persistence-specific health reads `INFO persistence` and alerts.
- BGSAVE/backup schedules are managed by authorized jobs, outside the request path.

### 6.2. When Is SAVE Permitted in the Lab?

Only on a **small, isolated Redis instance serving no real application**, learners can:
1. Create a few demo keys.
2. Call `SAVE`.
3. Verify `OK`.
4. Inspect `LASTSAVE` and `INFO persistence`.

Do not generate millions of keys just to "watch SAVE be slow"; that is unnecessary and can affect shared machines.

### 6.3. SAVE and Client Timeouts

If a client has a short timeout while `SAVE` is still writing, the client may report a timeout while Redis continues executing `SAVE`. Do not treat a Java exception as definitive proof that disk was not written.

## 7. BGSAVE: How to Start and Track the Task

`BGSAVE` is the standard option for manually creating an RDB snapshot on **self-managed Redis Open Source**.

```redis
BGSAVE
```

The response is typically a confirmation message that saving started, not the dataset contents.

### 7.1. When a Background Save or AOF Rewrite Is Already Running

Redis avoids running multiple disk/CPU-intensive background processes concurrently. If a `BGSAVE` is already active, another `BGSAVE` request may return an error. If an AOF rewrite is in progress, Redis may also refuse to start saving immediately.

```redis
BGSAVE SCHEDULE
```

Depending on the Redis version, `SCHEDULE` allows **scheduling BGSAVE for an appropriate time**, especially when an AOF rewrite is underway. The command may return `Background saving scheduled`.

**Important:** scheduling does not mean:
- The snapshot has completed.
- The snapshot will start at a specific timestamp chosen by the application.
- The task cannot fail when executed later.
- Multiple parallel BGSAVE commands should be allowed.

### 7.2. BGSAVE Does Not Create a Unique File Per Invocation

Successful BGSAVE runs normally update the configured target RDB file. If **multi-version history** is needed, an external backup process must copy the finished file to a folder/object storage with versioned names, timestamps, checksums, and separate retention.

### 7.3. RDB in Replicas and Replication

A replica also has its own data state and persistence settings; replication is not backup. Snapshotting may interact with full synchronization or backup depending on Redis mode, yet `BGSAVE` on one node **does not create a cluster-wide atomic snapshot**. Before invoking on a replica, verify permissions, configuration, replica lag, and whether the data suits backup goals.

## 8. Configuring Automatic Snapshots with Save Points

Redis Open Source can automatically create RDBs based on modification counts and elapsed time. Configuration syntax:

```conf
save 900 1
save 300 10
save 60 10000
```

Meaning:
- `save 900 1`: if at least 1 change occurs within at least 900 seconds.
- `save 300 10`: if at least 10 changes occur within at least 300 seconds.
- `save 60 10000`: if at least 10,000 changes occur within at least 60 seconds.

Lines represent **alternative conditions**; all three do not have to be true simultaneously. Redis checks dirty counts, last save timestamps, and background job status to decide when to snapshot.

This is **an example set**, not a claim that every Redis version/`redis.conf` uses these three defaults. Always inspect the live instance's actual config.

### 8.1. Checking Config Without Altering the Server

On Redis Open Source with permissions:

```redis
CONFIG GET save
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET stop-writes-on-bgsave-error
```

Questions to answer:
- Which thresholds is `save` currently enabled with?
- Which filesystem is `dir` on? Is it a durable volume?
- What is `dbfilename`? Often `dump.rdb`, but never assume.
- Is `appendonly` enabled?
- If BGSAVE fails, does config restrict writes?
- Are values set via config file, CLI flags, or a managed environment?

`CONFIG GET` may be blocked by ACLs or managed Redis. Do not grant `CONFIG SET` permissions to application accounts.

### 8.2. Runtime Config Changes Differ from Post-Restart Config

A `CONFIG SET save ...` change may exist only at runtime unless persisted back to the config file or deployment manifest. Container, Kubernetes, Redis Operator, or managed services may apply config via their own mechanisms.

**Do not run `CONFIG SET save ""` on production during this exercise**, as that can disable automatic snapshots. The goal is understanding and observation, not modifying live machines.

### 8.3. RDB Does Not Guarantee Snapshots Precisely Every N Seconds

`save 60 10000` does not mean writing precisely 60,000 ms after the last write. It requires a minimum change count and also depends on background scheduling, resources, fork errors, and AOF rewrites. Do not treat save thresholds as a second-accurate SLA without monitoring verification.

## 9. RDB Path: dir, dbfilename, and Volumes

Typically Redis determines the file path from:

```text
<dir>/<dbfilename>
```

For example, if:

```conf
dir /var/lib/redis
dbfilename dump.rdb
```

then the target file is at:

```text
/var/lib/redis/dump.rdb
```

**This is an example**; the actual path depends on OS, container image, and active configuration. If Redis lacks write permission on the directory, snapshots will fail. If the path lies on an ephemeral container filesystem, the file can vanish when the pod/container is replaced.

### 9.1. Do Not Assume Redis Works Inside the Program Installation Directory

The Redis binary may sit in `/usr/bin/redis-server` while RDB resides on a separate volume. Check the process's exact `dir` and verify mounts/persistent volumes.

### 9.2. Temporary Filenames and Atomic Replace

While `BGSAVE` runs, temporary files like `temp-*.rdb` may appear. **Do not copy temporary files as valid backups.** Only copy the completed RDB after Redis reports save success and replacement finishes, or use the product's official snapshot/backup mechanism.

### 9.3. Backups on the Same Disk Do Not Achieve Disaster Recovery

A schedule to "hourly copy `dump.rdb` to another folder on the same drive" does not protect against total drive loss. Maintain a backup layer to an independent system (object storage, backup vault, offsite), with encryption, checksums, and restricted access.

## 10. Verifying BGSAVE: Command Reply Alone Is Not Enough

Commands to know:

```redis
LASTSAVE
INFO persistence
```

`LASTSAVE` returns the **Unix timestamp in seconds** of the most recent successful database save. Use `INFO persistence` to inspect progress and final status.

### 10.1. Minimum Verification Workflow

1. Read `LASTSAVE` and `INFO persistence` fields before starting.
2. Call `BGSAVE` once within an appropriate window.
3. If BGSAVE is accepted, poll `rdb_bgsave_in_progress` periodically with a reasonable timeout.
4. When finished, verify `rdb_last_bgsave_status = ok` (if provided by the version).
5. Check `LASTSAVE`/`rdb_last_save_time` and logs to confirm the new save.
6. Verify the file/backup copy in an authorized environment.
7. Only mark "backup completed" after the **independent copy and integrity test** pass requirements.

### 10.2. Useful INFO persistence Fields

| Field | Practical Meaning | Notes |
| --- | --- | --- |
| `rdb_bgsave_in_progress` | `1` when BGSAVE is running, `0` otherwise | Does not itself indicate the run succeeded |
| `rdb_last_bgsave_status` | Most recent outcome: `ok`/`err` | Check after the job finishes |
| `rdb_last_bgsave_time_sec` | Duration of most recent completed BGSAVE | Often `-1` before any outcome exists |
| `rdb_current_bgsave_time_sec` | Duration of active BGSAVE if running | Field/version may vary |
| `rdb_changes_since_last_save` | Changes since last save | Not exact count of entries or bytes at risk |
| `rdb_last_save_time` | Unix timestamp of last successful save | Unit is **seconds** |
| `rdb_last_cow_size` | COW of most recent RDB child | Measures extra RAM generated |
| `rdb_saves` | Counter of saves in supported versions | Does not replace status/error checks |
| `aof_rewrite_in_progress` | Is AOF rewrite running? | Can affect BGSAVE scheduling |
| `aof_last_bgrewrite_status` | AOF rewrite outcome | Relevant only when AOF is enabled |

Exact fields depend on Redis version/build/edition. **Do not hardcode parsers assuming every server returns every field.**

### 10.3. Why LASTSAVE Alone Is Insufficient Proof

`LASTSAVE` has one-second resolution, and Redis considers the DB state saved per command contract. Hence:
- Two saves within the same second may not visibly increment the value.
- `LASTSAVE` advancing does not prove the backup was copied offsite.
- `LASTSAVE` is not the timestamp of "last durable write".
- A `BGSAVE` returning an error or scheduled status must be cross-checked with status fields and logs, not merely comparing two numbers.

### 10.4. When to Alert

Example alert conditions:
- `rdb_last_bgsave_status = err`.
- `rdb_changes_since_last_save` grows abnormally high and time since last save exceeds target.
- BGSAVE takes longer than budget and `rdb_current_bgsave_time_sec` crosses threshold.
- `latest_fork_usec` rises causing pauses.
- `rdb_last_cow_size` nears memory limits.
- Disk nearly full, high IOPS/latency, RDB files failing to copy to backup storage as planned.

Tie metrics to **RPO/RTO and application SLOs**, not just a single global threshold.

## 11. STOP-WRITES-ON-BGSAVE-ERROR and Losing Write Capability

The `stop-writes-on-bgsave-error` setting exists to protect systems from accepting writes indefinitely when Redis is configured for RDB yet fails to persist.

For example, when:
- Save points are configured.
- `stop-writes-on-bgsave-error yes`.
- BGSAVE fails due to full disk or permissions.

Redis may begin rejecting commands that modify the dataset (typically displaying a `MISCONF` error) until the persistence issue is resolved and snapshotting succeeds again.

### 11.1. Do Not Blindly Disable the Protection Mechanism

Wrong remediation:

```text
BGSAVE failed → disable stop-writes-on-bgsave-error
               → applications keep writing
               → disk/memory/permissions remain unfixed
```

This hides storage failures and extends the unsnapshotted data gap. Correct approach:
1. Identify the error via `INFO persistence` and logs.
2. Check disk space, inodes, permissions, mounts, memory/fork, and AOF rewrite.
3. Fix the root cause per operational runbooks.
4. Run/wait for a successful BGSAVE and verify status.
5. Only adjust the stop-writes policy with an operational decision aligned to RPO and risk.

### 11.2. Read Errors May Still Differ from Write Errors

In this state, read commands may still run while writes are rejected. Applications must classify Redis errors clearly to avoid marking failed writes as successful or retrying infinitely and choking the system.

## 12. SAVE/BGSAVE vs. AOF: Not Two Names for the Same Feature

**RDB** writes point-in-time snapshots; **AOF (Append Only File)** logs mutating commands that can be replayed to recover data.

| Aspect | RDB Snapshot | AOF |
| --- | --- | --- |
| Stored data | Dataset state at capture time | Sequence of mutating operations (and base/incremental structure by version) |
| On power loss | Can lose writes after latest snapshot | Depends on `appendfsync` and save policy |
| Size | Often compact, convenient to copy for backup | Has log/rewrite overhead |
| Recovery | Loads RDB file | Replays AOF; newer Redis supports multi-part AOF |
| Creation/update cost | Fork and periodic snapshot write | Continuous appends, rewrites as needed |
| Monitoring targets | `rdb_last_bgsave_status`, LASTSAVE | `aof_enabled`, rewrites, fsync errors |
| Independent of replication? | Yes | Yes |

### 12.1. RDB Does Not Recover Every Recently ACKed Write

Suppose RDB is created at `10:00`, the server accepts many writes until `10:04`, and crashes at `10:05`. With RDB-only enabled, the latest snapshot can only restore the `10:00` state. Losing changes after that point is an inherent design risk.

### 12.2. Combining RDB and AOF

Redis supports enabling both. On restart with AOF configured and valid, Redis usually **prioritizes loading AOF** because AOF may hold fuller write history than RDB. **Do not** simply assume copying a new `dump.rdb` into the Redis directory and restarting will restore from RDB if AOF remains enabled.

AOF from Redis 7+ can include an RDB/AOF base and incremental files; backup/recovery must encompass the full AOF manifest and related components, not just a single `appendonly.aof` file from outdated guides.

### 12.3. Do Not Arbitrarily Switch to AOF by Editing Config and Restarting

Redis provides specific migration steps when switching a live instance from RDB to AOF. If you alter the config file without ensuring AOF has been properly generated/synced, restarting can load unexpected data or lose data. That migration operation is **outside this lesson's lab scope**.

## 13. RDB, Replication, HA, and Cluster: Four Distinct Concepts

- **RDB:** writes point-in-time data to a file for recovery/backup.
- **Replication:** copies state from primary to replica, typically with lag, not replacing historical backups.
- **Failover:** switches primary when a node fails; does not prove all prior writes were durably persisted.
- **Redis Cluster:** partitions data across hash slots among multiple primaries; each node holds part of the dataset.

### 13.1. One BGSAVE Does Not Snapshot an Entire Redis Cluster

Suppose a Cluster has three primaries:

```text
node A: slots 0..5460
node B: slots 5461..10922
node C: slots 10923..16383
```

Sending `BGSAVE` to node A only snapshots the data managed by node A; it does not make B/C write snapshots at a **global transaction timestamp**.

To back up a cluster, you need orchestration across shards/nodes, correlation of timestamps, replica lag, and topology/mapping recovery plans. Merely collecting three `dump.rdb` files taken at different times **does not create a strongly consistent cross-shard snapshot**.

### 13.2. Snapshotting on a Replica Can Reduce Primary Impact

Some architectures back up from a replica to avoid direct impact on the primary. However:
- The replica may lag behind the primary, so the snapshot may miss the latest writes.
- The replica still requires fork/RAM/I/O headroom.
- Full resync or failover may occur right during backup.
- Backup copies and restores must be verified, not just checking `role=slave/replica`.

### 13.3. WAIT Does Not Replace Durable Snapshots

`WAIT` can wait for a number of replicas to acknowledge receiving writes per command semantics, but **it does not guarantee data was fsynced into RDB files on all nodes** nor create a backup snapshot.

### 13.4. Sentinel Does Not Replace RDB Either

Redis Sentinel monitors and orchestrates failover for Redis replication. It does not create snapshot histories or offsite backups with retention. RDB/AOF/backups still require separate plans.

## 14. RPO and RTO: Evaluating Whether Snapshots Meet Business Needs

**RPO (Recovery Point Objective)**: maximum data loss acceptable in time or state during an incident.  
**RTO (Recovery Time Objective)**: maximum acceptable time to restore service.

Example:

```text
Configured successful snapshot every 10 minutes
Service crashes before next snapshot
→ data after last snapshot can be lost, approximately 10 minutes
```

This is a simplified model; long-running BGSAVE, failures, unmet write thresholds, or delayed backup copies can make actual RPO **worse** than scheduled.

### 14.1. Workloads Have Different RPOs

| Workload | Example RPO | Architectural Suggestion |
| --- | --- | --- |
| Rebuildable cache | Can tolerate losing entire cache | RDB optional |
| Login sessions | A few minutes or less depending on product | Consider TTL, AOF/replicas, UX on session loss |
| Temporary metrics/analytics | Depends on recollection frequency | RDB + durable source elsewhere |
| Critical message queue | High consequence for lost messages | AOF, durable upstream/outbox, recovery |
| Payments/ledger | Near zero tolerance for loss or duplicates | Authoritative transactional database; Redis not sole source |

**Do not** rely on periodic RDB snapshots as the sole guarantee against financial data loss when business requires every commit to be durable.

### 14.2. Fast Snapshot Does Not Guarantee Fast Recovery

RDB can speed up restarts for many datasets, but RTO also includes:
- Incident detection time.
- Restoring files/volumes from backup storage.
- Provisioning VM/container/node.
- Reading RDB into RAM and verifying integrity.
- Re-establishing Cluster/replication/routing.
- Cache warming, data reconciliation, and opening traffic.

A good backup must be **restore-tested** under the target time.

## 15. Building a Backup Workflow: Do Not Stop at BGSAVE

Structured workflow:

```mermaid
flowchart TD
    A[Confirm right instance/role and permissions] --> B[Read LASTSAVE/INFO]
    B --> C[Trigger BGSAVE in suitable window]
    C --> D[Wait for rdb_bgsave_in_progress to hit 0]
    D --> E{rdb_last_bgsave_status == ok?}
    E -->|No| X[Incident and do not mark success]
    E -->|Yes| F[Identify dir/dbfilename and completed file]
    F --> G[Copy to independent staging/backup area]
    G --> H[Checksum, metadata, encryption]
    H --> I[Upload offsite and verify readability]
    I --> J[Periodically restore to test Redis]
    J --> K[Reconcile data, RTO/RPO, and retention]
```

### 15.1. Metadata to Store Alongside Backups

A backup record might store:

```yaml
backupId: redis-rdb-20261129-090000-utc
sourceNode: redis-primary-a
redisVersion: "7.x-example"
rdbFileName: dump.rdb
snapshotCompletedAt: "2026-11-29T09:00:00Z"
backupUploadedAt: "2026-11-29T09:02:00Z"
checksumSha256: "<computed-checksum>"
fileBytes: "<measured-size>"
verification: "restored-to-isolated-test"
```

This is merely a **sample metadata schema for the lesson**, not an auto-generated file, with illustrative timestamps/versions. Use UTC timestamps and job-correlatable names; do not conflate filename time with fork time unless recorded separately.

### 15.2. Copy at the Right Moment

Redis writes a temporary RDB and replaces upon completion. After BGSAVE succeeds, copying the **completed target file** is common practice. However, if a new BGSAVE starts/finishes while copying, explicit state tracking and snapshot references are needed to avoid mixing content/versions.

A backup system may use filesystem snapshots or coordinated copying. Verify backup consistency on the exact filesystem rather than relying solely on filenames.

### 15.3. Rotation and Offsite Storage

Example retention:
- Keep hourly backups for 48 hours.
- Keep daily backups for 30 days.
- Keep weekly/monthly backups per policy.

These are examples, not rigid rules for every organization. Include:
- Encryption at rest and in transit.
- Separation of read/write/delete permissions.
- Object versioning/immutability where appropriate.
- Capacity monitoring and late-backup alerts.
- Periodic integrity and restore verification.

## 16. Safe RDB Restoration: Conceptual Runbook

**Do not practice replacing RDB files in production.** A restore procedure must fit how Redis is operated, version, AOF, Cluster, ACLs, and applications.

### 16.1. Restoring to a New Test Instance

1. Pick a backup meeting RPO, verify origin, timestamp, and checksum.
2. Prepare a test Redis **not sharing a data directory** with production.
3. Confirm the Redis version supports the backup's RDB format and relevant data types/modules.
4. Shut down the test Redis cleanly per admin procedures before replacing data files.
5. Place the valid RDB file into `dir` with the `dbfilename` configured on the test instance.
6. Ensure `appendonly`/AOF is handled properly so Redis actually loads the **intended RDB**, rather than accidentally prioritizing another AOF set.
7. Start the test instance and inspect load logs.
8. Verify key counts, sample keys/TTLs/types, and reconcile business invariants.
9. Record restore duration and results. Do not automatically shift production traffic.

### 16.2. redis-check-rdb

Redis includes tools like `redis-check-rdb` to inspect RDB file validity/structure in authorized environments. It is useful for integrity checks but **does not replace real restore testing**: a parseable file may still lack needed data or be incompatible with the application.

Do not ask learners to run this command on a file concurrently being written by production Redis. Copy the backup to an independent inspection area and use the matching tool version.

### 16.3. Do Not Copy RDB into a Running Redis Directory Hoping It Auto-Loads

A running Redis holds its dataset in RAM. Replacing `dump.rdb` on disk **does not make Redis swap its live dataset**; subsequent saves may overwrite the backup file or confuse runbooks. Restoration requires a coordinated, verified process.

### 16.4. Do Not Use FLUSHALL to "Prepare for Restore"

Deleting keys in a running Redis to copy an RDB is destructive and **not a safe snapshot import mechanism**. Use an isolated instance/volume and dedicated workflow.

## 17. Redis in Containers and Kubernetes

Redis container images typically have a data directory, yet the container filesystem layer may be **ephemeral** once the container is deleted. Even if `BGSAVE` returns success and `dump.rdb` exists, pod replacement can lose the file if volumes are misconfigured.

### 17.1. What to Check in Containers

- Mount a persistent volume at the exact `dir`.
- Pod/container has sufficient memory **beyond the dataset** for fork+COW.
- Disk quotas and filesystem permissions.
- Restart policies, liveness/readiness probes, and termination grace period.
- Volume/object storage backup jobs live outside the pod lifecycle.
- The Redis user inside the container can read/write RDB files.
- Alerts for `OOMKilled`, disk full, and stale backups.

### 17.2. Do Not Use BGSAVE as a Default preStop Hook

Kubernetes preStop hooks have finite durations. If BGSAVE takes several minutes, the job may not finish before container termination. An older RDB may be all that remains.

To safeguard data, design graceful shutdown, persistence strategies, and backup control planes matching SLOs—not just one `BGSAVE` line in a lifecycle hook.

## 18. Redis Cloud/Software: Do Not Assume SAVE/BGSAVE Permissions

According to current Redis command documentation, **`SAVE`, `BGSAVE`, and `LASTSAVE` are not supported on Redis Cloud/Software** (or may be restricted by managed services) because the platform manages backups and persistence internally.

Therefore:
- Do not attempt to grant `+@admin` to force commands if the product does not support them.
- Do not attempt `CONFIG SET dir` or access managed filesystems directly.
- Consult your **provider's** backup/retention schedules, point-in-time restore, RDB export, SLAs, and management APIs.
- Do not assume that because standard RESP commands work, all Redis Open Source admin commands are available.

**Direct `SAVE`/`BGSAVE` exercises apply to self-managed Redis Open Source or appropriately authorized lab Redis instances.**

## 19. Java Jedis: Observing BGSAVE, Not on the Hot Path

Normal Java applications **should not** invoke `SAVE`/`BGSAVE` from business HTTP requests. If an organization has an authorized administrative job running against Redis Open Source, Jedis can issue `BGSAVE` and read status.

The basic API below follows common Jedis conventions; overloads/return types may vary by client version, so verify your actual dependency before running.

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisRdbStatus {
    private final JedisPool pool;

    public RedisRdbStatus(JedisPool pool) {
        this.pool = pool;
    }

    public Map<String, String> snapshotInfo() {
        try (Jedis jedis = pool.getResource()) {
            return parseInfo(jedis.info("persistence"));
        }
    }

    public long lastSuccessfulSaveUnixSeconds() {
        try (Jedis jedis = pool.getResource()) {
            return jedis.lastsave();
        }
    }

    // Call only from an admin job after verifying permissions and
    // impact on CPU, I/O, RAM, and AOF rewrite schedules.
    public String requestBackgroundSave() {
        try (Jedis jedis = pool.getResource()) {
            return jedis.bgsave(); // STARTED/SCHEDULED, not yet completed.
        }
    }

    private static Map<String, String> parseInfo(String info) {
        Map<String, String> out = new HashMap<>();
        if (info == null) return out;
        for (String line : info.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int sep = line.indexOf(':');
            if (sep < 0) continue;
            out.put(line.substring(0, sep).trim(),
                    line.substring(sep + 1).trim());
        }
        return out;
    }
}
```

This snippet only illustrates reading status and initiating BGSAVE; it does not yet handle:
- Redis ACL/TLS permissions, secret rotation.
- Redis Cluster/replica routing.
- Deadlines, rate limits, leader election for cron jobs.
- Existing active BGSAVE/AOF rewrite states.
- Polling until completion, verifying status, and copying RDB offsite.
- Timeout/connection failover handling and failure notifications.

### 19.1. Do Not Return Success Just Because jedis.bgsave() Returned

Wrong:

```java
jedis.bgsave();
return "BACKUP_SUCCESS"; // WRONG: child may still be writing.
```

Conceptually correct:

```text
reply = bgsave()
if reply == accepted/scheduled:
    mark JOB_STARTED
poll INFO persistence with bounded deadline:
    if rdb_bgsave_in_progress == 0:
        if rdb_last_bgsave_status == ok AND
           observed save belongs to requested attempt:
            proceed to copy/checksum/restore-test
        else:
            mark JOB_FAILED
```

In environments where multiple actors can invoke BGSAVE, you cannot rely solely on the latest status without job correlation/ownership and start timestamps. Use a single authorized backup coordinator rather than letting multiple services trigger snapshots concurrently.

### 19.2. Timeouts and Unknown Outcomes

If Jedis times out after sending `BGSAVE`, Redis may have accepted the task while the response was lost. Do not retry `BGSAVE` in an infinite loop; check `INFO persistence`, logs, and backup schedules to decide whether to wait or retry.

## 20. Case Study: 20 GiB RAM, BGSAVE During Peak Hours

A service has:
- Redis dataset `used_memory` around 20 GiB.
- Container limit 24 GiB.
- Write-heavy workload continuously updating in-RAM data.
- BGSAVE duration 70 seconds on the current disk.
- Cron triggers BGSAVE right as traffic climbs.

### 20.1. The Problem

`fork()` can cause a pause while the child holds the old data view; over 70 seconds the parent modifies many pages so COW pushes RSS up. The 4 GiB headroom **may be insufficient** for peak RSS, leading to OOM kills/fork failures. Simultaneously, RDB disk I/O can spike API p99 latency.

### 20.2. Diagnosis

Collect:
- `rdb_last_cow_size` and peak RSS.
- `latest_fork_usec`.
- `rdb_last_bgsave_time_sec`.
- `rdb_last_bgsave_status`.
- Host/container memory/OOM events.
- Disk throughput, fsync/disk latency, and `INFO persistence`.
- QPS/write throughput before, during, and after snapshots.

### 20.3. Remediation Directions

- Provision memory headroom sufficient for worst-case COW + overhead.
- Avoid write peak hours for proactive backups.
- Increase I/O capacity or upgrade storage infrastructure.
- Shrink dataset size or split into appropriate namespaces/shards.
- Consider backing up from a replica if replication lag/RPO permits.
- Re-evaluate AOF/RDB strategy per RPO instead of simply increasing BGSAVE frequency.
- Rehearse failures and confirm recovery from independent backups.

**Do not conclude** that simply bumping CPU/RAM suffices; measure real conditions and compare against RPO/RTO targets.

## 21. Case Study: BGSAVE Fails Due to Disk Full

Scenario:
1. Prior snapshots succeeded.
2. Dataset grew and the new RDB file needs more space.
3. Disk nears capacity; child fails to create/finish the temporary file.
4. `rdb_last_bgsave_status` reports `err`, logs cite write error.
5. With `stop-writes-on-bgsave-error yes` and save points enabled, writers may receive `MISCONF`.

Runbook:

1. **Do not** label it "Redis lost data" merely because BGSAVE failed; RAM data may still exist.
2. Identify node, disk mount, free space/inodes, and retention policies.
3. Check if an older complete RDB exists.
4. Do not hastily delete files currently in use by Redis or the last good RDB.
5. Expand disk/restore permissions or clean up approved old logs/backups.
6. Trigger BGSAVE in an authorized window and observe success.
7. Copy the new snapshot to the backup vault and test restore.
8. Update disk space alerts and rotation schedules.

Distinguish **disk full for RDB** from **RAM OOM/fork failure**; both report snapshot failure yet require different fixes.

## 22. Case Study: RDB Exists, Yet Restore Yields Stale Data

Events:
- Latest snapshot of `orders:cache` created at 09:00.
- Application writes more data until 09:08.
- Redis crashes at 09:09; RDB-only, no AOF.
- Redis restarts and reads the 09:00 snapshot file.

Data from 09:00–09:09 may be gone. **This is not a `SAVE`/`BGSAVE` bug** if the product accepted a periodic snapshot model; it is the actual RPO of the design.

If the application must replay those 9 minutes, an authoritative source, AOF, change log, outbox, or another durable mechanism is required. Do not blame "Redis didn't write enough" when no durable write requirement was implemented.

### 22.1. Rebuildable Cache Differs from Accountable Queue

If Redis merely caches database results, reverting to an older snapshot can be handled via invalidation/rebuild. If Redis is the **sole holder** of critical messages, losing writes can permanently drop jobs. Assess data ownership before selecting persistence.

## 23. Safe Lab: Observing BGSAVE on a Test Redis

**Prerequisites:** A **dedicated practice** self-managed Redis Open Source instance, containing no real data, where the learner is authorized to run snapshot admin commands, with a proper persistent RDB directory. Never run `SAVE`/`BGSAVE` on shared or production Redis just to learn.

### 23.1. Check Version and Configuration

```redis
PING
INFO server
CONFIG GET save
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET stop-writes-on-bgsave-error
```

Record in personal notes:
- Redis version.
- RDB file path.
- Active save points.
- Whether AOF is enabled or disabled.
- Behavior setting on snapshot error.

If you receive `NOPERM` or unsupported command errors on a managed product, **stop the exercise**. Do not elevate permissions or force managed services to run blocked commands.

### 23.2. Create a Few Illustrative Keys

```redis
SET lab:rdb:002:counter 10
HSET lab:rdb:002:user:17 name demo score 42
SADD lab:rdb:002:tags red blue green
EXPIRE lab:rdb:002:user:17 7200
GET lab:rdb:002:counter
TTL lab:rdb:002:user:17
```

Do not generate huge datasets; the goal is verifying snapshots and checking status, not benchmarking disk throughput.

### 23.3. Record State Before BGSAVE

```redis
LASTSAVE
INFO persistence
```

Note down:
- Current `LASTSAVE`.
- `rdb_bgsave_in_progress`.
- `rdb_last_bgsave_status`.
- `rdb_changes_since_last_save`.

Do not worry about forcing a large LASTSAVE difference if Redis just auto-saved per schedule.

### 23.4. Call BGSAVE

```redis
BGSAVE
```

If another background task or AOF rewrite is already running, **do not spam the command repeatedly**. Check status and wait for the active background task to finish or follow authorized procedures for `BGSAVE SCHEDULE` per version.

Do not declare snapshot success the instant CLI prints `Background saving started`.

### 23.5. Check State After BGSAVE

```redis
INFO persistence
LASTSAVE
```

Verify:
- `rdb_bgsave_in_progress` returned to `0`.
- `rdb_last_bgsave_status` is `ok`.
- LASTSAVE/rdb_last_save_time reflects a valid save.
- No errors in Redis logs.

Because the dataset is tiny, BGSAVE may finish too quickly for you to catch `in_progress = 1`; that is not an error.

### 23.6. Verify Post-Snapshot State Does Not Retroactively Enter Old RDB

After BGSAVE succeeds:

```redis
INCRBY lab:rdb:002:counter 5
GET lab:rdb:002:counter
```

Redis returns 15 in RAM. However, **do not restart Redis yourself to test losing those 5 units** on a non-isolated instance. Subsequent/automatic snapshots may already save the new value; to demonstrate restoring an older image, use a versioned RDB copy and restore it into **a second lab Redis** per runbook.

### 23.7. Observe SAVE Only in a Small Lab

```redis
SAVE
LASTSAVE
```

This is an **optional** step strictly for a **tiny, isolated instance** serving no users. `SAVE` blocks other client processing until the write finishes, though a few-key lab may show no noticeable delay. Do not scale data to millions of keys just to "measure blocking".

If lab policies prohibit the `SAVE` admin command, skip this step; conceptual understanding remains complete.

### 23.8. Inspect the RDB File on Host/Container

Using administrative access scoped to the **lab Redis**, verify:
- File sits at exact `dir/dbfilename`.
- Size and modification time match.
- New file is a completed RDB, not `temp-*.rdb`.
- It can be copied to a lab backup folder and checksummed.
- That copy can be restored into an independent lab instance.

Do not probe Redis Cloud/Software filesystems at assumed paths, and never upload dumps containing sensitive data to public services.

### 23.9. Clean Up Demo Keys Only in Lab Redis

```redis
UNLINK lab:rdb:002:counter
UNLINK lab:rdb:002:user:17
UNLINK lab:rdb:002:tags
UNLINK lab:rdb:002:product:101
UNLINK lab:rdb:002:account:7
UNLINK lab:rdb:002:categories
UNLINK lab:rdb:002:events
```

**Note:** cleaning keys in RAM **does not erase values already captured inside old RDB backup files**. If backups contain sensitive data or the lab is shared, apply controlled retention/cleanup. Do not use `FLUSHDB`/`FLUSHALL` and never delete production RDB files.

## 24. Analysis Exercises: Three Decision Scenarios

### Scenario A: Redis 16 GiB RAM, Continuous Writes, 30-Second RPO Needed

Questions:
1. Does relying solely on RDB save points every 5 minutes meet RPO?
2. Does increasing BGSAVE frequency eliminate data loss risk?
3. Which resource costs must be measured?

Hint: no; raising frequency also hits fork/COW/I/O limits and snapshot gaps. Evaluate AOF/fsync alongside durable data sources and replication/backups per target, rather than merely tweaking `save`.

### Scenario B: LASTSAVE Is Today, Yet No Offsite Backup Exists

Questions:
1. Can you claim disaster recovery backup coverage exists?
2. What happens if the entire Redis drive fails?
3. What extra stages are needed?

Hint: no. You need completed file copies, checksums, offsite storage, retention, and restore testing.

### Scenario C: BGSAVE Returns OK, No New RDB Created

Questions:
1. What does "OK" indicate?
2. Which fields must be inspected?
3. When should the job be marked failed?

Hint: BGSAVE accepted/scheduled, not completed; check in-progress, last status, LASTSAVE, logs, and files, and mark failed if no new successful snapshot arrives within the deadline.

## 25. Self-Check Questions

**Question 1.** What does RDB store, and why is it called a point-in-time snapshot?

**Question 2.** Why can `SAVE` cause other clients to time out? What should be preferred in production?

**Question 3.** Does `BGSAVE` returning `Background saving started` mean a new `dump.rdb` is ready to copy?

**Question 4.** What are the roles of parent and child processes after `fork()`? Do writes after fork appear in that run's RDB?

**Question 5.** What is copy-on-write? Why might container RAM barely exceeding `used_memory` be insufficient for BGSAVE?

**Question 6.** What is the benefit of Redis creating a temporary file and replacing the old RDB only on write success?

**Question 7.** In what unit does `LASTSAVE` return time? Why shouldn't you rely solely on LASTSAVE to verify an entire backup pipeline?

**Question 8.** What questions do `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, and `rdb_changes_since_last_save` answer?

**Question 9.** Does `save 60 1000` guarantee capturing an RDB every 60 seconds regardless of changes?

**Question 10.** When does `BGSAVE SCHEDULE` help? Why is scheduled not synonymous with complete?

**Question 11.** What can `stop-writes-on-bgsave-error yes` cause when disk is full and save points are active?

**Question 12.** How does RDB differ from AOF in data scope and when writes can be lost?

**Question 13.** When both AOF and RDB are enabled, which source does Redis usually prioritize for recovery and why?

**Question 14.** How do `dir` and `dbfilename` relate to snapshot files? What risk does Docker/Kubernetes introduce?

**Question 15.** Why does one `BGSAVE` on Cluster node A not create an atomic snapshot across nodes B and C?

**Question 16.** Why don't replication/replicas replace versioned offsite backups?

**Question 17.** If a product requires near-zero RPO, is an RDB every 5 minutes suitable as the sole data source?

**Question 18.** If an RDB file copies cleanly yet restoration fails due to version/data types, does it pass "backup success" criteria?

**Question 19.** Why shouldn't `SAVE` be put inside a Java API health check?

**Question 20.** If Java hits a timeout right after calling `BGSAVE`, should it retry unconditionally or check status?

**Question 21.** After cleaning lab keys with `UNLINK`, do old RDB backups automatically remove those key values?

**Question 22.** An instance has a successful BGSAVE at 10:00, takes writes until 10:05, then crashes. What changes can be lost under RDB-only?

**Question 23.** Why might `SAVE`/`BGSAVE` be rejected on Redis Cloud/Software even when `GET`/`SET` work?

**Question 24.** Name at least four metrics or logs to check when backup jobs repeatedly fail.

### Suggested Answers

1. Data and metadata needed to recover at a point in time; does not retain per-write history.
2. SAVE writes synchronously, blocking the main process; use BGSAVE on OSS when appropriate.
3. No; it only starts the task; check INFO/LASTSAVE.
4. Parent serves commands, child writes the old view; writes after fork are excluded from that image.
5. Fork shares pages and writes copy them; RSS/COW can grow substantially.
6. Prevents partial writes from corrupting the previous complete RDB directly.
7. Unix seconds; does not verify copy/checksum/restore.
8. Running status, last outcome, and changes since last successful save.
9. No; requires at least 1,000 changes and scheduling conditions.
10. Queues save when background tasks conflict, especially AOF rewrite; the queued task can still fail later.
11. Redis may reject writes with MISCONF until persistence recovers.
12. RDB snapshots periodically; AOF logs writes with fsync policies and rewrites.
13. Usually prefers AOF because it reflects more recent writes.
14. File location/name; ephemeral container volumes can lose files across restarts/recreates.
15. Each node stores a subset of slots with no global transaction snapshot.
16. Replicas replicate bugs/accidental deletes and lack independent offsite history.
17. Insufficient; different durability design and source of truth are needed.
18. No; actual restore/correctness must be tested.
19. Blocks Redis under load, causing downtime and timeouts.
20. Inspect INFO/backup jobs before considering retry.
21. No; backup snapshots are historical recorded images.
22. Writes after the t0 snapshot may be lost, depending on AOF and other mechanisms.
23. Managed products orchestrate backups via control plane and restrict admin commands.
24. `rdb_last_bgsave_status`, `rdb_last_bgsave_time_sec`, `latest_fork_usec`, disk/OOM/logs, backup copy status.

## 26. Production Operational Checklist Before Using RDB

| Group | Question to Verify | Evidence |
| --- | --- | --- |
| Version/edition | Self-managed OSS or managed product? | `INFO server`/control plane |
| RPO/RTO | Max acceptable loss and recovery time? | SLOs and drills |
| RDB schedule | Save points, backup window, dirty thresholds? | `CONFIG GET save` |
| Execution rights | Admin `BGSAVE` rights, never called from business APIs? | ACL/job ownership |
| Snapshot success | In-progress back to 0, status ok, LASTSAVE/reconciled? | `INFO persistence` and Redis logs |
| Independent copy | File copied and checksum verified? | Job metadata, object storage |
| Restore | RDB loaded in lab with matching version/data types? | Restore test report |
| RAM | Headroom for fork+COW? | `rdb_last_cow_size`, peak RSS |
| CPU/latency | Fork pause/p99 within limits? | `latest_fork_usec`, application tracing |
| Disk | Free space, inodes, IOPS, permissions? | Host/volume metrics |
| AOF | Enabled and how loaded on restart? | `CONFIG GET appendonly`, AOF metrics |
| Cluster | All shards snapshotted, topology mapped, replica lag checked? | Cluster backup runbook |
| Container | Persistent volume mounted at `dir`, no OOM? | Verified mounts/limits |
| Security | Backups with sensitive data encrypted/ACL-protected? | Key management/audit |
| Retention | Scheduled retention and safe pruning? | Backup policy |
| Incident | Runbooks for BGSAVE failed/MISCONF? | Drills, alerts |
| Deployment | No abrupt config changes causing RDB/AOF mismatch? | Change review |

## 27. Common Errors and Diagnostics

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `SAVE` causes Redis timeouts | Synchronous write on main process | Do not run in production; use controlled BGSAVE |
| `BGSAVE` returns started but LASTSAVE is old | Child still running or failed | Check `INFO persistence`, logs, wait or investigate |
| `rdb_last_bgsave_status = err` | Disk, permissions, OOM/fork, or filesystem | Check logs/host; do not declare backup success |
| `Background save already in progress` | Job currently running | Wait for job; do not spam BGSAVE |
| AOF rewrite conflict | Redis avoids running two heavy background tasks together | Monitor AOF, consider SCHEDULE |
| `MISCONF` on writes | `stop-writes-on-bgsave-error` and save failed | Fix persistence; do not blindly disable alerts |
| `dump.rdb` file missing | Different `dir/dbfilename` or container mount | Read live config; do not guess paths |
| RDB file smaller than expected | Different data/encoding/compression | Compare DBSIZE, key types, test restore |
| RDB restore misses latest writes | Stale snapshot, RDB-only | Check RPO, AOF/source of truth |
| Restore loads unexpected data | AOF prioritized on restart, wrong file/volume | Inspect startup config and logs |
| p99 spikes during BGSAVE | Fork stall or disk/COW pressure | `latest_fork_usec`, disk, RSS, SLOs |
| Redis OOMKilled during BGSAVE | Insufficient memory/COW headroom | Add headroom, measure peak, reschedule/re-architect |
| Backup on same volume all lost | Volume/host failure | Offsite, immutable backups, restore drills |
| Cluster snapshot missing keys | Only backed up one primary | Orchestrate across all shards, slot mappings |
| Cloud returns unknown/unsupported command | Managed service disables SAVE/BGSAVE | Use provider backup API/control plane |
| BGSAVE succeeds yet no new backup exists | Copy to separate vault failed/missing | Complete pipeline and checksums |
| Health check calls SAVE | Flawed operational design | Read health/persistence metrics only |

## References

- [Redis persistence — RDB, AOF, fork, backup, and restore](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis SAVE — synchronous snapshot and blocking impact](https://redis.io/docs/latest/commands/save/)
- [Redis BGSAVE — background snapshot, SCHEDULE, and limitations](https://redis.io/docs/latest/commands/bgsave/)
- [Redis LASTSAVE — timestamp of most recent successful save](https://redis.io/docs/latest/commands/lastsave/)
- [Redis INFO — persistence/memory/stats metrics](https://redis.io/docs/latest/commands/info/)
- [Redis CONFIG GET — inspect active settings](https://redis.io/docs/latest/commands/config-get/)
- [Redis CONFIG SET — notes on runtime config changes](https://redis.io/docs/latest/commands/config-set/)
- [Redis CLI — basic interaction and administration](https://redis.io/docs/latest/develop/tools/cli/)
- [Redis Cluster specification — hash slots and cluster limits](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis replication — role, replica lag, and sync](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Jedis — Java client connection and admin commands](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis administration — protecting instances and persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/)
- [Redis Cloud backup and restore — product-specific backup management](https://redis.io/docs/latest/operate/rc/databases/back-up-data/)

**Key takeaway:** `SAVE` writes RDB **synchronously and blocks clients**, whereas `BGSAVE` uses **fork/child processes** to write snapshots in the background—still incurring fork, copy-on-write, and I/O costs. A `BGSAVE` reply only confirms **start or scheduling**; `INFO persistence`, `LASTSAVE`, logs, and verified backups are needed to conclude success. RDB always carries a **potential post-snapshot data loss window** and does not replace AOF, business transactions, or offsite copies. A persistence solution is only trustworthy with proper **RPO/RTO, headroom, monitoring, and restore drills**.
