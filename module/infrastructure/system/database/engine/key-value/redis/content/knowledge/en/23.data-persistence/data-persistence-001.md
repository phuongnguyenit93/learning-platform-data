# Choosing No Persistence, RDB, AOF, or a Combined Approach

## 1. Why Must You Choose a Persistence Policy for Redis?

Redis is commonly used to store caches, sessions, counters, ranking Sorted Sets, event Streams, fast-access application data, and other key-value structures. Data is primarily manipulated in memory, providing low response times. However, **a successful write command on Redis does not automatically mean the data is safe on disk or will survive after a node power loss**.

With a Java system that has multiple instances and Redis replication/Cluster, the question to answer is not just "should persistence be enabled?", but also:

- If the Redis process crashes right after returning OK, **how much data is allowed to be lost**?
- If the server or volume fails, **how long does it take to restore the service and data**?
- Which data **can be rebuilt** from a database, message broker, or other API?
- Can disk I/O, RAM, CPU, and the workload's write rate handle snapshots or continuous log writing?
- When a replica is promoted, does Redis's AOF/RDB persistence guarantee **not losing an acknowledged record**?
- Who backs up, tests restoration, and verifies the result after a restart?

Redis has common options:

1. **No automatic persistence**: used for data like caches that can be recreated.
2. **RDB**: writes a data snapshot (*snapshot*) to a file on a schedule or on demand.
3. **AOF**: logs operations that modify data for recovery via replay.
4. **RDB + AOF**: enables both mechanisms simultaneously, leveraging the advantages and accepting the costs of both.

~~~mermaid
flowchart TD
    A["Redis workload: cache, session, queue, state"] --> B{"Is there another data source to rebuild from?"}
    B -- "Yes, cache loss is acceptable" --> C["Consider no persistence"]
    B -- "No / need to retain state" --> D{"Acceptable RPO?"}
    D -- "Can lose data since latest snapshot" --> E["Consider RDB"]
    D -- "Want to reduce data loss window" --> F["Consider AOF"]
    F --> G{"Need convenient extra snapshot/backup?"}
    G -- "Yes" --> H["AOF + RDB"]
    G -- "No" --> I["AOF with suitable fsync policy"]
    E --> J["Backup + restore drill + measure RPO/RTO"]
    H --> J
    I --> J
    C --> K["Warm-up plan + fallback"]
~~~

**Note:** the diagram provides guidance and does not replace real failure tests. A requirement **not to lose any transaction** may require a durable/consensus write source other than Redis or an additional application protocol; no persistence option alone guarantees that every write acknowledged to a client survives every type of failover.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **data in RAM**, **RDB snapshots**, **AOF logs**, **replication**, and **backups**.
2. Explain **save** policies, **BGSAVE**, **appendonly**, **appendfsync**, **BGREWRITEAOF**, and their performance impact.
3. Choose among the four modes based on **RPO, RTO, write rate, disk, RAM, rebuildability, and data criticality**.
4. Understand why **enabling both RDB and AOF** does not mean Redis performs SQL-style transactional durable commits.
5. Read **INFO persistence**, verify actual configuration, and build a safe backup/restore workflow.
6. Design Redis for Java applications with retries, idempotency, replication, and Cluster, knowing when to reconcile uncertain write outcomes.

## 2. Foundational Concepts: Durability, RPO, RTO, and Failure Scope

### 2.1. Redis Processes Writes in RAM Before Considering Recovery

A command sequence such as:

~~~bash
redis-cli -p 6379 SET lab:persistence:cart:42 "2-items"
redis-cli -p 6379 GET lab:persistence:cart:42
~~~

may return **OK** and the newly written value. That proves the current Redis primary is serving the corresponding state; it **does not prove the snapshot file already contains the key or that the AOF log has been fsynced to the storage device**.

Command atomicity, processing order on a primary, file durability, and the ability not to lose updates after failover are **different properties**.

### 2.2. RPO and RTO Measure Two Different Types of Impact

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **RPO — Recovery Point Objective** | What is the maximum amount of data loss acceptable after an incident? | Lose no more than 30 seconds of updates |
| **RTO — Recovery Time Objective** | How long is the service/data allowed to take to become operational again? | Restore within 5 minutes |
| **Durability** | After a write is accepted, does the data survive the failure mode under consideration? | Process crash, power loss, disk failure |
| **Availability** | Can the system continue serving when a node fails? | Replica is promoted |
| **Post-recovery Consistency** | Does the recovered data align with the state of related systems? | SQL orders and Redis cache match |

RPO/RTO are **objectives that must be verified**, not values Redis automatically guarantees via a single configuration option. For example, if the latest RDB snapshot was 8 minutes before an incident, changes after the snapshot can be lost if no other source exists. AOF with per-second fsync usually yields a smaller data loss window during ordinary crashes, but does not guarantee an absolute threshold under all I/O/failover scenarios.

### 2.3. Define the Failure Model Before Choosing a Mode

| Incident | No Persistence | RDB | AOF | RDB + AOF |
| --- | --- | --- | --- | --- |
| Process restart, RAM lost | Data only in RAM is not automatically recovered | Loads available snapshot | Replays valid log | Usually prefers AOF data when AOF is enabled and usable |
| Crash between two snapshots | Loses state if no other source exists | Loses changes after the latest successful snapshot | Depends on how much log was written/fsynced | AOF remains the most recent recovery path if valid |
| Entire disk/volume lost | No file to load | File on that volume is also lost | File on that volume is also lost | Both are lost if in the same location |
| Asynchronous replication/failover | Can lose unreplicated writes | Can still lose unreplicated writes | Can still lose unreplicated writes | Can still lose unreplicated writes |
| Accidental deletion of valid keys then persisted | Data already deleted from RAM | New snapshot may no longer contain the key | Log may replay the DEL operation | Two mechanisms do not prevent accidental deletion |

**Persistence does not replace backup**, and **a replica does not replace backup**: an accidental DEL command or application bug can propagate to replicas and be recorded in both RDB and AOF. Recovering a version of data prior to a logical error requires separate backups, retention, and restore testing.

### 2.4. Properties That a Single Option Does Not Provide

Do not conflate:

- **Atomicity**: an INCR executed atomically on the primary.
- **Replication**: a replica has received the same change at some point in time.
- **Persistence**: Redis has written data/logs to storage.
- **Backup**: an independent copy exists that can be recovered after accidental deletion/volume failure.
- **Cross-system transaction**: Redis and a SQL database committing or rolling back together; Redis persistence does not provide this.

A system requiring exact account balances or payment states must manage idempotency, transactions, and the corresponding authoritative data source; it cannot be replaced simply by enabling appendonly.

## 3. No-Persistence Mode: Fast, Simple, Only Used When Data Loss Is Permitted

### 3.1. When Should It Be Considered?

Suitable when Redis is strictly a **rebuildable cache layer**:

- HTTP/API cache, database query results, feature flags loaded from a source configuration.
- Temporary data with short TTLs where users tolerate cache misses after a restart.
- Job states persisted elsewhere, with Redis holding only an access-acceleration copy.
- Test/lab environments needing clean startups without relying on stale state.

Unsuitable if Redis is the **sole source** of non-renewable sessions, transactions not recorded elsewhere, unbacked work queues, or billing counters.

### 3.2. Illustrative Configuration

~~~conf
# redis.conf: disable automatic snapshots and AOF
save ""
appendonly no
~~~

**save ""** removes automatic snapshot rules, while **appendonly no** disables AOF. Do not confuse this with Redis being unable to take manual RDB snapshots: **SAVE/BGSAVE** commands or certain shutdown operations can still create snapshots when invoked/specified. An old RDB file lying in the data directory can also affect startup loading; files, volumes, and lifecycles must be managed rather than just looking at two config lines.

Do not change these options on production Redis without understanding the current data, the node's role, and the recovery path. The config examples in this lesson are only for a lab instance you are authorized to administer.

### 3.3. The Biggest Risk Is Not Just Losing RAM

If a non-persistent node restarts:

~~~text
Redis restart -> cached keys disappear
        |
        v
Thousands of concurrent requests cache miss
        |
        v
Database/source-of-truth experiences a sudden load spike
~~~

Therefore, even when no file is needed to restore Redis state, the system still needs a **warm-up plan**:

1. Limit concurrent requests hitting the database while the cache is empty.
2. Use cache-aside, TTL with jitter, and request coalescing/single-flight to prevent multiple clients from rebuilding the same key simultaneously.
3. Set timeouts/circuit breakers and fallback response policies if the data source is overloaded.
4. Monitor cache hit ratio, miss spikes, DB p95/p99, and warm-up time.

**Trading persistence for operational performance is only valid when the cost of rebuilding the cache is genuinely acceptable.**

### 3.4. A Replica Does Not Make This Mode Durable

If both primary and replica have persistence disabled while replication is active, the replica can serve failover when a node dies. However, if all nodes restart or a replica is promoted before receiving all writes, data preservation is not guaranteed. Replication is a mechanism for **copying live state**, not an independent point-in-time backup.

## 4. RDB: Periodic Dataset Snapshots

### 4.1. What Does RDB Store?

**RDB (Redis Database)** is a point-in-time snapshot file of Redis data state, typically named **dump.rdb** depending on **dbfilename**. Redis can create snapshots when configured **save** conditions are met or when an administrator explicitly requests one.

~~~mermaid
sequenceDiagram
    participant W as Java writers
    participant P as Redis primary
    participant C as Background RDB process
    participant D as Disk
    W->>P: SET/HSET/ZADD...
    P->>C: BGSAVE (fork/capture state)
    C->>D: Write snapshot to temporary file
    W->>P: Write new data during BGSAVE
    C->>D: Finish and replace RDB file safely
    Note over P,D: RDB reflects the snapshot, excluding writes after start time
~~~

When using **BGSAVE**, Redis forks a child to write the snapshot. The parent typically continues serving requests. The OS **copy-on-write (CoW)** mechanism lets both processes share memory pages until a modifying write occurs. Consequently, snapshots do not require halting all requests for the entire file write, but still incur CPU, RAM, disk I/O, and fork time costs.

### 4.2. Save Configuration by Time and Change Count

~~~conf
# The numbers below are examples for a lab instance only.
save 900 1
save 300 100
save 60 10000
dbfilename dump.rdb
dir /var/lib/redis
~~~

A line **save seconds changes** means: if at least **changes** modifications are recorded over at least **seconds**, Redis may trigger a background snapshot per the save condition. Different lines are **alternative conditions**, not all required simultaneously. Actual snapshotting also depends on background save availability, error status, configuration, and load.

This is **not** a guarantee to "snapshot precisely every 60 seconds"; when change counts are insufficient or BGSAVE encounters issues, intervals between snapshots can be longer.

### 4.3. BGSAVE, SAVE, and LASTSAVE

~~~bash
redis-cli -p 6379 BGSAVE
redis-cli -p 6379 LASTSAVE
redis-cli -p 6379 INFO persistence
~~~

- **BGSAVE** requests saving a snapshot in a background process and returns acceptance of the request; **it does not prove the snapshot completed immediately when the command returns**.
- **LASTSAVE** returns the Unix timestamp of the most recent successful snapshot; compare before/after BGSAVE and check **rdb_bgsave_in_progress** and **rdb_last_bgsave_status** to confirm.
- **SAVE** performs the save synchronously and can **block other clients during the write**; generally avoided in production, especially for large datasets.

Do not repeatedly run BGSAVE in a tight loop just to "increase safety"; creating snapshots too frequently can cause disk contention, surging CoW, and degraded performance.

### 4.4. RDB Advantages

| Benefit | Why It Is Useful |
| --- | --- |
| Relatively compact snapshot file | Suitable for periodic backups and file transfers |
| Restores a data image at a defined point in time | Convenient for DR/seeding replicas if the snapshot is valid |
| No per-write fsync in an RDB-only model | Write overhead is usually lower than frequent AOF fsync |
| Clear data checkpoint | Easy to rehearse restoring a test state |

### 4.5. RDB Limitations

- **RPO depends on the last snapshot time**: writes after the snapshot can be lost if the node crashes and no other source exists.
- Forking can cause **latency spikes** when memory regions are large or infrastructure lacks resources.
- **CoW** can increase RAM usage during snapshots, especially under heavy update workloads.
- Writing the snapshot file requires sufficient **disk space and bandwidth**.
- If disk is full or file permissions are wrong, BGSAVE can fail; alerts and understanding the write-blocking policy on snapshot errors are required.

**RDB is suitable when recovering from a snapshot checkpoint is acceptable, compact backup files are needed, and the data loss window is clearly understood.**

## 5. AOF: Write Log and Disk Sync Policy

### 5.1. How Does Append Only File Differ from RDB?

**AOF (Append Only File)** records operations that modify data state in a log format that Redis can use to rebuild data on startup. Instead of relying solely on periodic snapshots, Redis can continuously record changes into the AOF.

~~~text
Client --> Redis primary (RAM)
                |
                +--> Append write command to AOF
                           |
                           +--> fsync per configured policy
                                      |
                                      +--> Restart: load/replay valid data
~~~

Do not interpret this mechanism as Redis appending **every user-entered command line** verbatim: Redis must produce logs in a valid format and order for recovery. Some operations may be re-represented or recorded in ways compatible with the AOF mechanism. AOF is not a human-readable audit log and should not be used to reconstruct an exact list of "who did what, when".

### 5.2. Important AOF Configurations

~~~conf
appendonly yes
appendfsync everysec
~~~

**appendonly yes** enables the AOF log. **appendfsync** determines how frequently Redis asks the OS to sync written data to durable storage.

| Policy | Approximate Behavior | Advantages | Risks/Costs |
| --- | --- | --- | --- |
| **appendfsync always** | Requests frequent fsync for newly written data per policy | Reduces data loss window in ordinary crashes | High write latency and I/O; not an absolute guarantee across all failures |
| **appendfsync everysec** | Performs fsync periodically, usually around every second | Common balance between performance and durability | Can lose un-fsynced log tail on crash; slow I/O can widen the window |
| **appendfsync no** | Lets the OS decide when to sync | Reduces Redis-forced fsync overhead | Can lose more updates on crash/power loss |

**Writing to the OS page cache differs from fsyncing to the device.** When the Redis process crashes while the kernel and disk remain healthy, some written data may still be flushed later; on power loss or OS crash, unpersisted bytes can disappear. RPO cannot be deduced from the option name alone without considering the **failure type**.

### 5.3. Do Not Describe everysec as "Losing at Most Exactly One Second"

With **appendfsync everysec**, Redis typically syncs periodically to shrink the data loss window. However:

- The disk or OS can be slow or experiencing I/O congestion.
- AOF rewrite/backup processes, high write load, and fsync latency can affect timing.
- Power, filesystem, controller, or drive failures can break ideal assumptions.
- Failover can promote a replica that has not received some writes, regardless of whether the prior primary used everysec.

Therefore, saying "it usually risks losing only about one second of updates in an ordinary crash when everything operates as designed" is more accurate than claiming an **absolute RPO ≤ 1 second SLA**. If the business requires RPO 0 for financial data, stricter transaction/durability mechanisms and an authoritative source at another layer must be considered.

### 5.4. AOF Grows in Size with Write History

Example:

~~~bash
redis-cli -p 6379 SET lab:persistence:counter 0
redis-cli -p 6379 INCR lab:persistence:counter
redis-cli -p 6379 INCR lab:persistence:counter
redis-cli -p 6379 INCR lab:persistence:counter
~~~

The final logical value is 3, yet the log may represent many mutations over time. If it only appends forever without reorganization, AOF size can grow significantly larger than the current data state.

Hence Redis supports **AOF rewrite** to regenerate a more compact representation of the accumulated state, rather than arbitrarily deleting commands inside an active write stream.

### 5.5. Advantages and Limitations of AOF

**Advantages:** near-continuous logging; typically smaller data loss window than periodic RDB; tunable fsync levels; recoverable by replaying valid logs.

**Limitations:** increased disk writes and latency, logs require rewriting to manage space, replay can be time-consuming, AOF can become **truncated/corrupted**, and files on the same volume do not protect against volume loss or accidental deletion.

## 6. AOF Rewrite and Multi-Part Format: Understand Before Backing Up

### 6.1. Rewrite Does Not Mean "Re-Running Every Command on Production"

**BGREWRITEAOF** instructs Redis to rebuild the AOF in the background based on current data state to compact the log needed for the next startup. For example, a key incremented millions of times that currently holds a single value can be expressed by its corresponding final state when rebuilding the base.

~~~bash
# Run only on lab Redis or an instance you are authorized to administer.
redis-cli -p 6379 BGREWRITEAOF
redis-cli -p 6379 INFO persistence
~~~

The command returning that rewrite has been scheduled/started **does not prove rewrite has completed successfully**. Monitor **aof_rewrite_in_progress**, **aof_last_bgrewrite_status**, AOF size, and free disk space after completion.

### 6.2. Redis 7+ and Multi-Part AOF

In modern Redis versions, especially from **Redis 7**, AOF is typically managed as multiple parts:

- **Base AOF**: represents the baseline data state at a checkpoint. May use command format or an **RDB preamble** depending on configuration.
- **Incremental AOF**: records new updates occurring after the corresponding base checkpoint.
- **Manifest**: records the list/relationship of file parts that must be loaded in the correct order.

~~~text
data directory
  appendonlydir/
    appendonly.aof.manifest           <- declares active AOF components
    appendonly.aof.<generation>.base.rdb
    appendonly.aof.<generation>.incr.aof
    ... (filenames/extensions vary by version and config)
~~~

This is an **illustrative filename layout**, not a contract that every Redis 7/8 version uses those exact names or extensions. Older versions may use a single AOF file; newer Redis versions may change file organization during rewrite or recovery.

**Operational consequence:** do not copy only "appendonly.aof" out of old habit when the server uses multi-part AOF. A consistent backup requires handling the **manifest and its corresponding base/incremental files**, accounting for any ongoing rewrite, and using proper volume/filesystem snapshots.

### 6.3. RDB Preamble in AOF Does Not Mean Separate RDB Snapshots Are Enabled

A familiar configuration:

~~~conf
appendonly yes
appendfsync everysec
aof-use-rdb-preamble yes
~~~

When AOF rewrite uses an RDB preamble, the base portion can be stored in **RDB format** to improve save/load efficiency, while incremental parts still capture subsequent changes. This **does not mean** the instance has enabled **periodic RDB save rules**.

Distinguish between:

- **Independent RDB snapshots** via BGSAVE commands or save conditions.
- **Base AOF in RDB preamble form** as part of the AOF rewrite mechanism.

Both may use RDB format at one point, but their purpose, schedule, filename, and recovery method are not identical.

### 6.4. Rewrite Cost

BGREWRITEAOF typically uses background work/forking and can cause **CoW memory**, heavy I/O, cache churn, and latency. Under high write workloads, the incremental AOF continues growing during rewrite, so total disk I/O and temporary space usage can exceed steady state.

Do not configure frequent rewrites just to shave off a few MB of AOF; observe **aof_current_size**, **aof_base_size**, rewrite progress, disk utilization, and latency before tuning automatic thresholds.

### 6.5. When AOF Is Truncated or Corrupted

A power/disk incident can leave the tail of the AOF incomplete. Redis has startup mechanisms and options to handle truncated AOFs depending on version/config (e.g., **aof-load-truncated**), but **you must not rely on this as proof of zero data loss**.

Safe procedure when encountering errors:

1. **Stop writes to the corrupted data copy**, preserving logs and original files.
2. Create an **exact copy** of the entire related AOF set before repairing.
3. Identify the Redis version, single/multi-part mechanism, manifest, and reported error.
4. Only use AOF check/repair tools like **redis-check-aof** following version-specific documentation and after taking a backup; repair operations may **truncate data at the end of the log**.
5. Test starting up in an isolated environment and reconcile against data sources/backups.
6. Only bring the recovered result into production after explicitly accepting the level of data loss.

Do not edit the manifest, delete incremental files, or run fix commands on the sole unbacked file just because Redis fails to start.

## 7. Enabling Both RDB and AOF: More Recovery Options, Not Two Independent Copies

### 7.1. Illustrative Configuration

~~~conf
# Example config; do not apply blindly to an instance with critical data.
save 900 1
save 300 10
save 60 10000

appendonly yes
appendfsync everysec
aof-use-rdb-preamble yes
~~~

Redis can maintain **separate RDB snapshots** and **AOF data** on the same instance. When Redis starts with AOF enabled and a valid AOF file set, Redis typically prioritizes **loading from AOF** because it likely contains newer updates than the RDB snapshot; do not assume Redis will automatically merge everything by "loading RDB then replaying any arbitrary AOF".

With multi-part AOF, the base and incremental parts of that AOF set are loaded according to that mechanism's **manifest**. Do not mix a handpicked RDB file with an incremental AOF from a different generation and treat it as a valid restore procedure.

### 7.2. Why Keep RDB When Already Using AOF?

Some practical reasons:

- Having an **independent snapshot** that is easy to store, transfer, and test-restore.
- Building a point-in-time backup policy, retaining multiple RDB versions to recover from logical errors.
- Having an additional recovery or investigation option if AOF encounters issues, even though snapshot data may be older.
- Meeting DR and point-in-time backup audit requirements.

However, every BGSAVE and BGREWRITEAOF consumes resources; running both on a high-load node requires **RAM/IO/CPU headroom** and coordinated scheduling.

### 7.3. When Both Are Enabled, the Loss Window Depends on the Restore Path

Example:

~~~text
10:00:00  RDB snapshot succeeded
10:04:00  AOF contains writes up to 10:04:00
10:04:01  Server loses power
~~~

If the AOF set is recoverable, data will usually be closer to 10:04 than the 10:00 RDB. If AOF is unusable and you must restore from the 10:00 RDB, several additional minutes of updates may be lost. **Enabling RDB does not improve AOF fsync frequency**; it adds an independent recovery point per the snapshot policy.

All timestamps above are examples; on a real system, you must check how far AOF had fsynced, the RDB timestamp, file validity, and when nodes/replicas were recovered.

### 7.4. Combining Both Does Not Replace Isolated Backups

If RDB and AOF are stored on the same destroyed drive, both disappear. If an attacker gains permission to wipe the entire volume, or an operator mistakenly runs a destructive command that Redis persists, two files on the same machine cannot provide reliable independent history.

**Backup design must still include location separation, access control, retention, restore testing, and at least one copy not easily modified/deleted alongside the source.**

## 8. Mode Selection Matrix by Workload and RPO/RTO

### 8.1. Practical Comparison

| Criterion | No Persistence | RDB Only | AOF Only | RDB + AOF |
| --- | --- | --- | --- | --- |
| Primary goal | Rebuildable cache | Point-in-time snapshots | Near-continuous change log | Both recent logs and snapshots |
| Recovery after restart | Does not auto-recover lost RAM | Loads latest snapshot | Loads/replays valid AOF | Usually loads valid AOF when AOF is enabled |
| Update loss window | Potentially entire node state | After last snapshot | Depends on fsync/IO | Depends on AOF when restoring via AOF; RDB serves as fallback checkpoint |
| Periodic I/O | Low from persistence | Spikes during snapshots | Continuous log writes and fsync | Combined cost of both mechanisms |
| Temporary RAM for fork/CoW | None from RDB/AOF rewrite | Present during BGSAVE | Possible during BGREWRITEAOF | Possible from both types of background tasks |
| Point-in-time backup capability | Must rebuild from source | Good with verified snapshots | Requires consistent AOF set backup | Flexible but more complex |
| Operational complexity | Low for files, high for warm-up | Medium | Medium–high | Higher |
| Best suited for | Pure cache, data with authoritative source | State tolerating loss of recent checkpoints | State needing smaller RPO and tolerating AOF | Critical state requiring multiple recovery paths |

**Do not read this table as an absolute ranking.** For instance, AOF generally has better RPO than RDB, yet if a disk is lost without backups, the result is still total loss. RDB can load quickly and simply, but with large datasets or limited memory it can still extend RTO.

### 8.2. Four Typical Design Scenarios

**Scenario A — Catalog cache:** PostgreSQL is the authoritative source; Redis only holds frequently read records with a few minutes TTL. Losing the entire cache on restart is acceptable, provided cache warming/backpressure exists. **No persistence** can be a good choice if the source DB can handle miss bursts.

**Scenario B — Temporary analytics data:** Redis holds in-progress counters/aggregations that can be reloaded at high cost. Losing data since the latest snapshot is acceptable and a backup schedule exists. **RDB** may suffice if RPO/RTO are measured and the product accepts rollback.

**Scenario C — Hard-to-rebuild job state:** a worker writes many changes not easily replayed; the update loss window must be minimized. **AOF everysec/always depending on goals** may fit better than RDB-only, with I/O costs and failover limits evaluated.

**Scenario D — Redis holding diverse critical state:** you want AOF for recent recovery, plus independent RDB for backup/DR and restore testing. **Combining RDB + AOF** can be a balanced choice, provided fork/CoW resources, backup consistency, and restore procedures are carefully planned.

### 8.3. Establish Numbers Before Deciding

Suppose a system has:

~~~text
Average write rate:   5,000 mutating operations/second
Target RPO:           <= 15 seconds
Target RTO:           <= 10 minutes
RAM capacity:         16 GiB
Redis nodes:          1 primary + 1 replica
~~~

With RDB-only snapshots spaced minutes apart, **data loss risk after a snapshot** may fail a 15-second RPO. AOF everysec can shrink the window in ordinary crashes, but **does not automatically prove a 15-second RPO** against disk failure, slow replica failover, or faulty backup operations. You must run write-load tests, controlled fault injection, and measure recovered data.

At the same time, estimate **AOF bytes/s** and **disk bandwidth**, not just commands/s: a 1 KiB HSET value differs greatly from a few-byte INCR. A 10-minute RTO also depends on file load speed, recovery CPU/disk, dataset size, and Java connection warm-up.

### 8.4. Preliminary Data Loss Estimation Formula

If writes average \(W\) mutations/second and an incident loses the latest \(\Delta t\) seconds of writes, the approximate number of operations potentially needing reconciliation is:

\[
\text{lost operations} \approx W \times \Delta t
\]

For example, **5,000 writes/sec × 10 sec = approximately 50,000 operations** to verify after an incident. This is an operation count, **not** the number of unique keys or business records lost: many operations may update the same key, some commands are idempotent, and some affect multiple fields.

Do not deduce exact business data loss solely from this calculation; reconcile against the source of truth, event logs, and states acknowledged to clients.

## 9. Properly Configuring and Observing Persistence State

### 9.1. Do Not Treat redis.conf as the Sole Proof

Redis can run via containers, systemd, command-line flags, or managed Redis with configurations differing from the file you are viewing. To know how the live instance is actually operating, query **the exact Redis endpoint the application connects to**:

~~~bash
redis-cli -p 6379 CONFIG GET save
redis-cli -p 6379 CONFIG GET appendonly
redis-cli -p 6379 CONFIG GET appendfsync
redis-cli -p 6379 CONFIG GET dir
redis-cli -p 6379 CONFIG GET dbfilename
redis-cli -p 6379 INFO persistence
~~~

Some managed/ACL environments restrict CONFIG GET. In those cases, read parameters via the provider dashboard and verify using authorized methods; do not relax ACLs or use admin credentials just to run a test.

**CONFIG GET returns active runtime config**, not proof that disk files are successfully writing. **INFO persistence** and system logs help evaluate recent errors and actual behavior.

### 9.2. Useful Fields in INFO persistence

| Common Field | Diagnostic Meaning |
| --- | --- |
| **rdb_bgsave_in_progress** | Whether a background RDB snapshot save is currently running |
| **rdb_last_bgsave_status** | Success/failure status of the latest BGSAVE |
| **rdb_last_save_time** | Timestamp recorded for the latest snapshot |
| **rdb_changes_since_last_save** | Tracked changes since the latest snapshot |
| **aof_enabled** | Whether AOF is enabled |
| **aof_rewrite_in_progress** | Whether an AOF rewrite is currently running |
| **aof_last_bgrewrite_status** | Status of the latest AOF rewrite |
| **aof_last_write_status** | Whether an AOF write error has been recorded |
| **aof_current_size** | Logical/reported size of the current AOF |
| **aof_base_size** | Baseline reference for evaluating AOF growth relative to base |
| **aof_delayed_fsync** | Count of delayed fsyncs per version-supported metrics |

Field names, units, and counts can vary by **Redis version, persistence mode, and managed environment**. A missing field does **not** automatically mean Redis is broken; consult version-specific docs and compare before/after a controlled change.

Example observation workflow:

~~~text
1. Check CONFIG GET appendonly / save.
2. Read INFO persistence, noting rdb_last_bgsave_status and aof_last_write_status.
3. Inspect free disk space, disk latency, Redis logs, and OS logs.
4. When errors appear, determine since when Redis has been unable to persist.
5. Cross-reference against RPO/RTO requirements and fallback recovery paths.
~~~

### 9.3. stop-writes-on-bgsave-error and Disk Errors

When RDB is configured and snapshot saving fails, Redis has options like **stop-writes-on-bgsave-error** to stop accepting certain write operations by policy, avoiding giving a false sense of security while persistence is failing.

When encountering:

~~~text
MISCONF Redis is configured to save RDB snapshots,
but it is currently unable to persist on disk
~~~

do not "fix" it by hastily disabling the write protection in production. Investigate:

- Is the volume full or out of inodes?
- Does the Redis user have write permissions on the directory and file?
- Did BGSAVE fail due to fork, RAM/CoW, kernel policy, or I/O errors?
- When did the last snapshot succeed, and are there independent backups?
- Can load be reduced, storage expanded, or traffic safely shifted?

After remediation, confirm snapshot/AOF actually works. **A successful write response while protection is disabled does not prove durability has returned.**

### 9.4. CONFIG SET and CONFIG REWRITE Are Not Harmless Operations

In environments allowing administration, Redis may support runtime configuration changes via **CONFIG SET**. However:

- Some parameters can be changed at runtime while others cannot or have version limits.
- Runtime changes can trigger background tasks, increasing disk I/O, latency, and RAM.
- **CONFIG REWRITE** can write config back to a file if an appropriate file and write permissions exist; container/managed environments may not support it.
- When the server restarts or is recreated by orchestration, runtime config not saved or managed in IaC can **lose effect**.

**Do not run CONFIG SET appendonly yes/no on an instance with critical data just to practice.** Spin up a dedicated lab Redis with explicit startup configuration, then measure differences on that node.

## 10. RAM, CPU, Disk Costs and Impact on Java Latency

### 10.1. Fork and Copy-on-Write

When Redis spawns a background process for BGSAVE or certain forms of AOF rewrite, the parent continues handling writes. Memory pages modified after the fork may need to be **copied via copy-on-write**. Impacts:

~~~text
Large Redis dataset + high write rate
         |
         +--> fork can cause a latency spike
         +--> parent writes increase CoW pages
         +--> actual RAM usage can grow significantly
         +--> child writing RDB/AOF base consumes disk I/O
~~~

A node with **maxmemory 8 GiB** and physical RAM only slightly above 8 GiB is not automatically safe for fork, CoW, client buffers, allocator overhead, and page cache. Headroom must be provisioned based on workload. **maxmemory is not a hard cap for total RSS of Redis and child processes.**

### 10.2. Disk Bandwidth and fsync Can Affect p99

AOF appendfsync always can demand low persistence latency on the write path. If the disk is serving snapshots, rewrites, or other containers, p95/p99 of SET/HSET/INCR may rise.

Metrics to correlate during analysis:

| Where to Measure | Indicators |
| --- | --- |
| Java/Lettuce | Command latency p50/p95/p99, timeouts, retries, connection pool wait |
| Redis | INFO persistence, INFO memory, INFO stats, SLOWLOG, LATENCY if enabled |
| Operating System | Disk throughput, disk utilization, I/O wait, fsync latency, filesystem errors |
| Container/VM | CPU throttling, memory limit, OOM kills, volume quota |
| Application | Rate of write timeouts with unknown outcomes, request replay/reconciliation |

~~~bash
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO stats
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 LATENCY LATEST
~~~

**SLOWLOG** does not include full socket/network/client queue time, and LATENCY monitor depends on collection settings. Seeing no slow commands in SLOWLOG **does not prove** Java is free from disk/connection latency at another layer.

### 10.3. Running Snapshots and Rewrites Concurrently Requires Consideration

A large RDB BGSAVE and an AOF rewrite can both require background jobs, fork/CoW, and disk usage. Redis has coordination/deferral mechanisms for background jobs depending on version, but **never assume everything runs in parallel for free or without throughput impact**.

If external backup schedules and auto-rewrites exist, monitor overlaps and latency. Business schedules or IO capacity can be adjusted to avoid peak hours, based on measurements rather than random guesses.

### 10.4. Checking Startup Latency

RTO is not just process boot time:

~~~text
Redis startup time
    + RDB/AOF loading time
    + replication / failover catch-up time
    + DNS/endpoint switch time
    + cache/client warm-up
    + application readiness verification
~~~

Redis may answer PING before or after other operational steps depending on the environment; application readiness must clearly verify load levels, data completeness, and dependency health. If loading a large dataset from AOF is required, rehearse restoration rather than measuring restarts only on small datasets.

### 10.5. Eviction and Expired Keys Differ from Persistence Data Loss

Redis can automatically delete keys when TTL expires and can evict keys under **maxmemory-policy**. If a key is missing after restart, possible reasons include:

- The key was never in the restored snapshot/AOF.
- The key's **TTL expired**, and Redis removed it on load/access per expiration semantics.
- The key was deleted via DEL or evicted before saving.
- The application wrote to a different **database index/endpoint**.

Do not conclude "RDB is broken" just because a key with a 30-second TTL is gone after a 10-minute restore. Verify with non-TTL keys in the lab and record timestamps/TTLs of expiring keys.

## 11. Backup and Restore: Only Testing Restoration Reveals Real Durability

### 11.1. Distinguish Three Recovery Layers

| Layer | Purpose | What It Cannot Replace |
| --- | --- | --- |
| **Node-level persistence** | Reloads data after restart/crash when files remain intact | Does not protect against entire volume loss |
| **Replica / Sentinel / Cluster failover** | Continues serving when a node fails | Does not keep history before accidental deletion or guarantee latest writes were replicated |
| **Independent backup** | Recovers from volume loss, logic bugs, ransomware, accidental edits | Does not automatically resume traffic instantaneously without a DR plan |

A reliable architecture evaluates all three rather than picking just one.

### 11.2. Point-in-Time RDB Backup

Sample operational procedure:

1. Identify source node, access permissions, free disk space, and save time.
2. Request **BGSAVE** during an appropriate window if a fresh snapshot is needed.
3. Wait for **rdb_bgsave_in_progress=0**, verify **rdb_last_bgsave_status=ok** and that **LASTSAVE** updated as expected.
4. Copy the **completed RDB file** to a separate backup location using authorized tools.
5. Record metadata: environment/cluster, Redis version, snapshot time, checksum, size, and encryption key if used.
6. Test restoring the backup in an isolated environment, inspect data and TTLs, then confirm the backup is usable.

The mere existence of **dump.rdb** does not prove it is the latest snapshot or contains complete data. If BGSAVE failed, the old file may still sit there. Do not declare "copy finished" as a **successful backup** without verifying restoration.

### 11.3. Backing Up Multi-Part AOF

With Redis using multi-part AOF, you must capture a **base, incremental, and manifest set consistent with the same logical state**. Copying individual files while BGREWRITEAOF alters the manifest can produce an inconsistent backup.

Use a mechanism supporting **quiesce, consistent filesystem/volume snapshots, or Redis-version-compatible backup procedures**; do not manually combine file parts captured at different moments. Preserve metadata and verify files on a restore test machine.

If you have reliable independent RDB snapshots and business event logs, you can choose RDB backup plus event replay by design; however, **never** assume yesterday's RDB can recreate all updates if event logs do not exist.

### 11.4. Restores Must Be Tested in an Isolated Environment First

Sample workflow:

~~~mermaid
flowchart TD
    A["Receive backup + metadata"] --> B["Verify checksum/version/permissions"]
    B --> C["Create isolated Redis instance, empty volume"]
    C --> D["Place appropriate RDB or AOF file set"]
    D --> E["Start up and inspect loading logs"]
    E --> F["Check key counts, data types, TTLs, and sample values"]
    F --> G["Reconcile business data, measure restore duration"]
    G --> H{"Meets RPO/RTO and data correctness?"}
    H -- "Yes" --> I["Approve DR/cutover per procedure"]
    H -- "No" --> J["Investigate and select another backup"]
~~~

**Do not** copy backup files over the data directory of a running production Redis. Do not route an unverified restoration to an endpoint serving live write requests. If the old Redis had AOF enabled and you only drop in a new RDB, Redis may still load the old AOF per configuration; spin up a restore environment with config and file sets **matching your exact intent**.

### 11.5. Check Data Semantically, Not Just DBSIZE

After restoring, you can verify:

~~~bash
redis-cli -p 6389 PING
redis-cli -p 6389 DBSIZE
redis-cli -p 6389 TYPE lab:persistence:cart:42
redis-cli -p 6389 GET lab:persistence:cart:42
redis-cli -p 6389 TTL lab:persistence:cart:42
redis-cli -p 6389 INFO persistence
~~~

**DBSIZE** is the key count in a single logical Redis database at read time; it is not proof that all business records match. In Cluster, logical databases differ from standalone limits and DBSIZE on one node is not the Cluster total. Inspect **sample keys**, data type distributions, counts of critical sets, and cross-check against database/event IDs if required by the business.

### 11.6. Backup Security Strategy

RDB and AOF can contain sensitive data per application schemas, including tokens, sessions, emails, or cached database values. You should:

- Encrypt backups **at rest** and protect transit over trusted connections.
- Separate backup read access from direct Redis admin privileges.
- Apply retention, audit logging, and restrict downloading backups to personal machines.
- Test restores in properly authorized environments and purge temporary copies per policy.
- Retain a backup copy not easily altered/deleted alongside source data if the threat model requires it.

Do not upload raw dump or AOF files to public analysis services without authorization, as key names and values may contain confidential information.

## 12. Hands-On: Comparing No Persistence, RDB, and AOF on Three Separate Instances

### 12.1. Lab Safety Rules

**Do not** disable persistence on production Redis and restart to "verify". The lab requires three **isolated Redis containers/instances** containing no real data:

| Instance | Host Port | Mode |
| --- | ---: | --- |
| **redis-no-persist-lab** | 6388 | No snapshots, no AOF |
| **redis-rdb-lab** | 6389 | RDB only, manual snapshot requested |
| **redis-aof-lab** | 6390 | AOF only, appendfsync everysec |

The Docker examples below are for **Bash/WSL-style shells** with Docker and an authorized Redis image. On Windows PowerShell, passing empty-string arguments may differ; you can use WSL/Git Bash or create separate config files in the lab environment. Do not run Docker commands on shared servers if container names/ports are already in use.

Docker image **redis:7.4** is an example version known to support the mechanisms in this lesson; substitute a Redis image verified by your ops team if that tag is unavailable. Containers use **their own writable layer** to observe restarts; **deleting a container deletes lab data** unless a separate volume is mounted.

### 12.2. Start Three Isolated Redis Instances

~~~bash
# Create only if the three container names below do not already exist.
docker run -d --name redis-no-persist-lab -p 127.0.0.1:6388:6379 redis:7.4 redis-server --save "" --appendonly no
docker run -d --name redis-rdb-lab -p 127.0.0.1:6389:6379 redis:7.4 redis-server --save 60 1 --appendonly no
docker run -d --name redis-aof-lab -p 127.0.0.1:6390:6379 redis:7.4 redis-server --save "" --appendonly yes --appendfsync everysec
~~~

In Docker examples **without `-v` volumes**, **docker restart** on the same container preserves its writable layer, unlike **docker rm** followed by creating a new container. If the goal is testing total volume loss, a separate DR exercise with independently stored backups is needed.

Check:

~~~bash
docker exec redis-no-persist-lab redis-cli PING
docker exec redis-rdb-lab redis-cli PING
docker exec redis-aof-lab redis-cli PING

docker exec redis-no-persist-lab redis-cli CONFIG GET appendonly
docker exec redis-rdb-lab redis-cli CONFIG GET save
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
~~~

Each PING should return **PONG**. If not, inspect the logs of that specific lab container; do not conclude data was lost when the container actually failed to start.

### 12.3. Test No-Persistence Mode

~~~bash
docker exec redis-no-persist-lab redis-cli SET lab:persistence:marker no-persist
docker exec redis-no-persist-lab redis-cli GET lab:persistence:marker
docker restart redis-no-persist-lab
docker exec redis-no-persist-lab redis-cli GET lab:persistence:marker
~~~

On a **cleanly created** container with both RDB and AOF disabled and no manual BGSAVE invoked, the result after restart is typically **nil**. This demonstrates **RAM state is not automatically written to file** for this lab scenario; it does not prove Redis cannot be backed up by other means.

If the old value persists, check active configuration, pre-existing files from a prior instance, mounted volumes, or whether you are querying the wrong endpoint.

### 12.4. Test RDB After a Successful BGSAVE

~~~bash
docker exec redis-rdb-lab redis-cli SET lab:persistence:marker rdb-value
docker exec redis-rdb-lab redis-cli BGSAVE
docker exec redis-rdb-lab redis-cli INFO persistence
docker exec redis-rdb-lab redis-cli LASTSAVE
~~~

**Do not restart immediately after the BGSAVE command**: it only initiates background saving. Wait until **rdb_bgsave_in_progress=0** and **rdb_last_bgsave_status=ok**, and check that **LASTSAVE** reflects an updated success timestamp.

Once you have evidence of a successful BGSAVE:

~~~bash
docker restart redis-rdb-lab
docker exec redis-rdb-lab redis-cli GET lab:persistence:marker
docker exec redis-rdb-lab redis-cli INFO persistence
~~~

The key **lab:persistence:marker** has no TTL, so it normally restores to **rdb-value** from the RDB preserved in the container's writable layer.

**Limitation:** because this lab explicitly triggers a snapshot right before restart, it **does not test update loss risk** when crashing between snapshots. To test RPO, you need a scenario creating/modifying data **after** a snapshot, injecting faults in a test environment, and knowing the exact restart/crash type simulated.

### 12.5. Test AOF and Observe fsync/rewrite Status

~~~bash
docker exec redis-aof-lab redis-cli SET lab:persistence:marker aof-value
docker exec redis-aof-lab redis-cli INCR lab:persistence:counter
docker exec redis-aof-lab redis-cli INCR lab:persistence:counter
docker exec redis-aof-lab redis-cli INFO persistence
~~~

With AOF enabled and the container writable layer intact, after data has been written/synced under normal conditions:

~~~bash
docker restart redis-aof-lab
docker exec redis-aof-lab redis-cli GET lab:persistence:marker
docker exec redis-aof-lab redis-cli GET lab:persistence:counter
~~~

Typical results are **aof-value** and **2**. However, **docker restart is a relatively orderly shutdown**, not a simulation of sudden power loss, controller failure, or replica promotion. Thus this lab only checks restarting from a valid AOF; **it does not prove fsync everysec has an absolute zero RPO**.

To observe a rewrite:

~~~bash
docker exec redis-aof-lab redis-cli BGREWRITEAOF
docker exec redis-aof-lab redis-cli INFO persistence
~~~

Wait for rewrite completion before checking status; do not assume success the moment BGREWRITEAOF is accepted. Do not edit manifest files directly inside the container.

### 12.6. Clean Up the Lab Environment

~~~bash
# This command DELETES the three created containers and all data in their writable layers.
# Run only after confirming these are lab containers you own.
docker rm -f redis-no-persist-lab redis-rdb-lab redis-aof-lab
~~~

Do not use **FLUSHALL**, do not alter config on Redis port 6379 serving other applications, and do not delete containers/volumes outside the lab scope.

### 12.7. Lab Expectation Table

| Check | No Persistence | RDB After BGSAVE | AOF everysec |
| --- | --- | --- | --- |
| SET before restart | Succeeds in RAM | Succeeds in RAM | Succeeds in RAM |
| Automatic state-saving mechanism? | No | Snapshot requested/automatic per config | AOF log present |
| Restart **same container** after successful save | Key usually lost | Key usually preserved | Key usually preserved |
| Proves zero data loss on power failure? | No | No | No |
| Independent backup yet? | No | No | No |

## 13. Java Applications: Persistence Changes Incident Handling, Not SET/GET APIs

### 13.1. Java Clients Do Not "Enable Durability" with a SET

With Lettuce, Java can send SET/HSET/INCR similarly across all Redis modes:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisPersistenceObservationDemo {
    private RedisPersistenceObservationDemo() {}

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6389");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String reply = redis.set(
                    "lab:persistence:java:marker", "created-by-java");
            System.out.println("SET reply: " + reply);
            System.out.println("GET: " +
                    redis.get("lab:persistence:java:marker"));

            // Observation only: do not toggle persistence modes from application code.
            System.out.println(redis.info("persistence"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

This snippet assumes the RDB lab Redis is running on port 6389 and the client has permission for the INFO command. **SET returning OK does not mean BGSAVE succeeded**. INFO output must be parsed/interpreted according to the actual version. The example uses lab-only keys and makes no server config changes.

### 13.2. Separate "Written to Redis" from "Durable" in API Contracts

Example API accepting shopping cart updates:

~~~text
POST /cart/items
    -> validate payload
    -> HSET Redis cart
    -> Redis returns OK
    -> HTTP 200
~~~

If Redis is only a **cart cache with the primary record in a database**, HTTP 200 can rely on the **database commit**, while Redis HSET is merely an optimization. If Redis is the **sole source of the cart**, returning HTTP 200 after HSET must be evaluated alongside persistence policy, RPO, write failure handling, and user experience after failover.

Define clear states:

- **Committed to authoritative source:** the authoritative store confirmed completion per its contract.
- **Cached in Redis:** Redis replied to the cache update command.
- **Persisted/replicated as required:** met any additional technical confirmation level if applicable.

Do not name a state **DURABLE_SUCCESS** if you only checked that SET returned OK.

### 13.3. WAIT and WAITAOF: Additional Confirmation, Not a Cure-All for Failover

Redis has **WAIT** to wait for replicas to acknowledge receipt up to a corresponding write offset per protocol; this gives insight into replication progress, but **does not guarantee each replica has fsynced logs durably**.

Some newer Redis versions have **WAITAOF** to wait for local/replica AOF fsync confirmation conditions, subject to specific configuration requirements and command restrictions. When considering its use:

1. Verify **version and support level** of Redis/managed provider.
2. Know whether AOF is enabled on the nodes expected to acknowledge.
3. Understand the reply is an **acknowledgement count** and timeout condition, not just a boolean.
4. Account for latency cost when waiting for disk/replicas.
5. Do not treat WAIT/WAITAOF as a **consensus protocol across all failovers** or a shared transaction with SQL.

Do not blindly add WAIT/WAITAOF after every GET or low-latency request without a matching durability requirement.

### 13.4. Retrying After Timeouts Still Requires Idempotency

Suppose Java sends **INCR bookings:count**, Redis increments the counter successfully, but the reply is lost. If Java retries INCR, the counter can be incremented twice. **Even AOF always does not prevent double processing**, because it only concerns log writing and does not recognize two requests belonging to the same logical operation.

A safer pattern:

~~~text
Client sends fixed requestId
    -> Java validates + checks idempotency
    -> atomic command/Lua updates state and marker in the same Redis slot
    -> stores result keyed by requestId
    -> returns result or allows querying again on timeout
~~~

If a database other than Redis is the source of truth or external payments are involved, idempotency/outbox belongs in that authoritative system. Do not use persistence as a substitute for unique constraints or transactional outboxes.

### 13.5. When Applications Use Redis Streams

Stream entries and consumer group metadata are also Redis data subject to the chosen persistence mechanism. If AOF/RDB lacks recent entries/ACKs and the node must recover, consumers may:

- Lose an entry that was recently XADDed but not yet persisted.
- Re-observe pending or previously ACKed entries in a pre-incident state.
- Encounter mismatches between committed database side effects and Redis state.

Therefore, designing **at-least-once handlers/idempotent consumers**, outbox/inbox patterns, or durable event stores is far safer than assuming enabling AOF automatically gives exactly-once semantics.

### 13.6. Cache-Aside with Non-Persistent Redis

~~~mermaid
flowchart TD
    A["Java GET product"] --> B["Redis GET cache"]
    B --> C{"Cache hit?"}
    C -- "Yes" --> D["Return cached result"]
    C -- "No / Redis restart" --> E["Read source database"]
    E --> F["SET Redis TTL + jitter"]
    F --> G["Return result from source"]
~~~

When Redis loses data, the DB read path still yields accurate results but risks overload from a miss storm. Add per-key single-flight, concurrency limits, and exponential backoff/circuit breakers when upstreams are weak. TTL jitter reduces massive simultaneous expirations.

Do not enable AOF for every cache solely out of fear of losing hit ratio; measure warm-up cost against persistence overhead and source-of-truth availability.

## 14. Common Persistence Errors and Diagnostics

### 14.1. Categorizing Incidents by Symptom

| Symptom | Possible Cause | Troubleshooting/Remediation Direction |
| --- | --- | --- |
| Redis restarts and keys vanish | No persistence, stale snapshot, AOF disabled, or wrong endpoint loaded | CONFIG GET save/appendonly, load logs, backups, and write timestamps |
| **MISCONF** regarding RDB | Latest snapshot failed with write-blocking policy active | INFO persistence, disk, RAM, file permissions, fork/BGSAVE logs |
| **rdb_last_bgsave_status:err** | BGSAVE failed | Check disk space, permissions, RAM/CoW, filesystem |
| **aof_last_write_status:err** | AOF write error | Check volume, quota, logs, filesystem, and impact on write availability |
| AOF/Redis fails to start | Log truncated, missing manifest, or incompatible file | Keep original files, inspect with matching version, test isolated restore |
| Snapshot/AOF size grows abnormally | High write rate, rewrite blocked or failing | Monitor aof_current_size, rewrite status, free disk space |
| p99 latency spikes during BGSAVE | Fork/CoW, disk contention, heavy write workload | Memory headroom, disk latency, INFO, benchmarks |
| OOM during rewrite/snapshot | Insufficient RAM for CoW, buffers, and child process | Provision RAM, reduce load, scale capacity, review config |
| Restore succeeds but values are stale | Old RDB, AOF loaded instead of RDB, wrong checkpoint backup | Check files/directories, manifest, config, and timestamps |
| Keys with TTL vanish after restore | TTL expired before restore or keys were evicted | Compare times/TTLs and eviction policy |
| Write succeeded but lost on failover | Replica had not received writes, async replication | INFO replication, write confirmation, RPO, and reconciliation |
| Disk/volume lost | No independent backup | Restore backup from external storage; fix DR strategy |
| Accidental key deletion persisted in AOF | Persistence faithfully recorded the bad change | Restore backup from before the error, reconcile, fix app |
| New node lacks full dataset | Startup/restore/replica sync incomplete | Readiness checks, loading logs, replica sync, and key checks |
| Only AOF base file present without manifest/incremental | Incomplete multi-part backup | Use another consistent backup; do not stitch parts arbitrarily |

### 14.2. Four-Layer Diagnostics

**Configuration layer:** determine Redis server version, effective **save/appendonly/appendfsync**, data directory location, filenames, and how containers/orchestrators persist volumes.

**Execution layer:** examine **INFO persistence**, BGSAVE/BGREWRITEAOF/AOF fsync logs, and the timeline between incident and last save.

**Resource layer:** measure RAM/CoW, disk space, I/O wait, quotas, filesystem errors, output buffers, and OOM kills.

**Business layer:** inspect acknowledged request IDs, missing events, balances/orders in source systems, and safe replay capability. A server loading a file cleanly **does not prove business consistency**.

### 14.3. Do Not Blindly Re-Enable Writes When Persistence Is Broken

When Redis blocks writes due to an RDB error, operators might think of disabling **stop-writes-on-bgsave-error** to clear errors. This can mask a severe issue:

~~~text
Disk full
    -> BGSAVE fails
    -> Redis blocks certain write commands as a warning
    -> Protection disabled; app continues writing in RAM
    -> Node crashes; no new saved copy exists
    -> More data lost than anticipated
~~~

Instead, **fix the root persistence failure**, assess business risk tolerance before allowing writes to resume, and verify actual backups/DR. Never make operational changes risking data loss just to make a red dashboard turn green.

### 14.4. Changing Configuration After Redis Already Holds Data

Switching from **RDB-only to AOF** or from **AOF to no persistence** is not merely changing one config line:

- Enabling AOF on a populated instance may require generating initial AOF state and appropriate background work.
- Existing files and config used on **restart** dictate which source Redis loads.
- Container volumes/permissions and manifests vary by version; backups must follow the matching version/mechanism.
- If a mode is disabled while old files remain on disk, administrative procedures are needed to avoid unintentionally loading stale data.
- In Sentinel/Cluster, changing one node does not prove the entire cluster shares the policy.

Create a **migration plan** covering backups, testing on copied data, downtime bounds, post-restart verification, monitoring, and rollback. **Do not run CONFIG SET appendonly no directly on a production primary just to save disk space.**

## 15. Selection Checklist and Self-Check Questions

### 15.1. Deployment Checklist

| Question | Required Evidence |
| --- | --- |
| Can Redis data be rebuilt from another source? | Identify source-of-truth and rebuild cost |
| Does Redis hold cache or sole business state? | Read/write flow diagram and criticality of each key |
| What RPO in seconds/minutes is acceptable? | Target agreed by business owners and fault-tested |
| What is the target RTO? | Drill results for startup/dataset loading/cutover |
| RDB or AOF needed per workload? | Decision matrix and write rate/size metrics |
| Which appendfsync setting? | Latency p95/p99 benchmarks, I/O, and measured RPO |
| Enough RAM during BGSAVE/BGREWRITEAOF? | Fork/CoW headroom under high write workloads |
| Are AOF files multi-part/manifest? | Redis version and consistent backup process |
| Monitoring in place for save errors? | INFO persistence, alerts for RDB/AOF status and disk |
| Where are persistence files stored? | Durable volume, disk quota, and access permissions |
| Are backups independent from the node? | Separate storage and retention/versioning |
| Have backups been test-restored? | Restore drill, checking sample keys and business data |
| How are primary and replicas persisting? | Config/checks on every node, not just primary |
| Tested failover write loss? | Replication lag scenarios and reconciliation |
| Does Java handle uncertain timeout outcomes? | Idempotency keys, operation logs, and retry policy |
| Is there a post-restore warm-up plan? | Cache miss limits and DB concurrency controls |
| Sensitive data in AOF/RDB? | Backup encryption, ACL, TLS, and retention |

### 15.2. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "Redis returned OK, so data is definitely on SSD." | Command reply and fsync are two separate confirmation levels. |
| "With no persistence, Redis cannot create RDB files." | Manual snapshots or old files can still exist when triggered. |
| "RDB always saves exactly every 60 seconds." | Save rules depend on time and change count, and can be delayed/fail. |
| "BGSAVE returning success means the file finished writing." | You must wait for background save completion and check status. |
| "RDB uses no RAM because it runs in the background." | Fork and CoW can increase RAM usage. |
| "AOF everysec guarantees losing at most one second on any error." | I/O/failover/infrastructure can widen the window. |
| "AOF always gives absolute RPO 0 in Redis Cluster." | Replication, failover, hardware failures, and confirmation scope still apply. |
| "AOF grows forever and cannot be compacted." | Redis has BGREWRITEAOF, at the cost of I/O/CoW. |
| "Redis 7 AOF only needs backing up one appendonly.aof file." | Multi-part AOF has base, incremental, and manifest files. |
| "AOF with RDB preamble means periodic RDB snapshots are on." | Base AOF and independent RDB snapshots have separate lifecycles. |
| "Enabling RDB + AOF equals two offsite backups." | Both file sets on the same volume can be lost together. |
| "Replicas replace backups." | Replication can propagate accidental deletes and lose un-synced writes. |
| "WAIT is fsync or consensus." | WAIT confirms replication progress conditionally, not full durability. |
| "TTL keys missing after restore mean file corruption." | Keys may have expired in real wall-clock time. |
| "Restored DBSIZE matches, so all business data is accurate." | Content, request IDs, events, and TTLs must be reconciled. |
| "Persistence blocks all duplicate requests." | Idempotency is needed at the business layer. |

### 15.3. Self-Check Questions

1. Why is SET returning OK insufficient to conclude data was fsynced?
2. What is the difference between **RPO** and **RTO**? Give concrete examples.
3. When is **no persistence** an intentional choice rather than a misconfiguration?
4. What do **save ""** and **appendonly no** mean? Is manual BGSAVE still relevant?
5. Why does RDB typically have a data loss window from the last snapshot to crash?
6. How does BGSAVE let Redis serve concurrent requests, and what cost does CoW incur?
7. What do **appendfsync always**, **everysec**, and **no** trade off?
8. Why can't you promise absolute RPO ≤ 1 second merely by enabling **appendfsync everysec**?
9. What problem does **BGREWRITEAOF** solve, and how can it affect latency?
10. What logical components make up Redis 7 multi-part AOF? Why is the manifest critical?
11. How does **aof-use-rdb-preamble yes** differ from enabling RDB save rules?
12. When both RDB and AOF are enabled, which source does Redis usually prefer on startup and why?
13. If both RDB and AOF reside on a completely lost volume, does enabling both save the data?
14. Why is an asynchronous replica not a backup, and why doesn't it guarantee all ACKed writes survive failover?
15. When Redis reports **MISCONF** due to RDB save errors, what is a better course of action than disabling write protection?
16. How do **LASTSAVE** and **rdb_last_bgsave_status** differ from an accepted BGSAVE reply?
17. Why doesn't a Docker restart in the lab prove resistance to power loss or failover?
18. When an RDB restore succeeds yet a key with a 30-second TTL is missing, what causes should be checked?
19. Java calls INCR and times out; does persistence prevent a retry from incrementing the counter twice?
20. Propose a DR drill scenario to test RPO/RTO of a multi-primary Redis Cluster.

### 15.4. Suggested Answers

1. Redis may acknowledge an operation while data is still in RAM/page cache; fsync runs on its own policy.
2. RPO is acceptable data loss; RTO is acceptable recovery time.
3. Pure caches with a rebuildable source and tolerance for cold starts.
4. Disables automatic snapshots and AOF; manual snapshots can still be created.
5. Writes after the snapshot are absent from the older data image.
6. A child process writes the file while the parent serves clients; modified pages may be copied via CoW.
7. Frequency of forced disk flushes traded against latency, I/O, and data loss window.
8. Slow disk/OS, failover, and device failures break ideal timing assumptions.
9. Regenerates a compact AOF representation, but requires fork/CoW and disk I/O.
10. Compatible base, incremental, and manifest; the manifest specifies which file set to load.
11. RDB preamble is the AOF base portion, not a separate RDB snapshot schedule.
12. Usually loads valid AOF when AOF is enabled, as it likely reflects newer state than RDB.
13. No; independent backups are required.
14. A replica may lack the latest writes and also replicates accidental deletions.
15. Inspect disk, permissions, RAM/fork, logs, and backup state; resolve the root cause.
16. BGSAVE returns request acceptance; metrics are required to confirm background save completion.
17. An orderly restart differs from sudden power loss/crash and does not simulate replica promotion.
18. Expired TTL, prior eviction/deletion, or loading the wrong dataset.
19. No; idempotency and reconciliation are required.
20. Log request IDs/timestamps, inject controlled faults, recover from supported sources per shard, reconcile, and measure end-to-end latency.

### 15.5. Design Exercise

Design persistence for three services sharing Redis:

**Service A — Product cache:** PostgreSQL is the authoritative data source, Redis TTL 5 minutes, 80,000 requests/second, total cache loss allowed.

**Service B — Leaderboard:** Redis Sorted Set updated 500 times/second, losing up to 5 minutes of scores is acceptable given backups and application log replay.

**Service C — Critical job stream:** Redis Streams receives 20,000 events/second, workers process orders and write to PostgreSQL, requiring no double-charging and RTO under 15 minutes.

For each service, choose **no persistence / RDB / AOF / combined**, explain RPO/RTO, estimate RAM/disk costs, describe backup/restore, and define fallback conditions when Redis fails. For C, explain why **AOF does not replace idempotent handlers, outboxes, and transactional state at the authoritative source**.

**Conclusion:** Choosing Redis persistence is a **decision about acceptable data loss and recoverability**, not merely toggling an option in `redis.conf`. **No persistence** fits rebuildable caches; **RDB** gives periodic snapshots and convenient backup points; **AOF** narrows the data loss window per fsync policy; **RDB + AOF** adds recovery choices at higher operational cost. Verify with **INFO persistence, restore tests, disk/RAM monitoring, RPO/RTO measurements, and business reconciliation**, while keeping persistence distinct from replication, backups, and idempotency in Java applications.
