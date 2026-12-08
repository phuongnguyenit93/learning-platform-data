# Data Durability When Process, Operating System, or Server Fails

## 1. Why Can Redis Return OK Yet Still Lose Data?

Redis is a key-value data system primarily operating in memory, featuring Strings, Hashes, Sets, Sorted Sets, Streams, along with TTL, replication, and clustering mechanisms. A Java application might invoke:

~~~redis
SET order:42:status paid
# OK
~~~

Then Redis fails a few milliseconds later. When the service restarts or fails over to another node, the `paid` status **is not guaranteed to survive**. The `OK` reply proves the command executed cleanly per Redis's command contract; it does **not automatically** prove that:

- Data has been safely written to physical disk.
- The OS has flushed data from page cache down to the storage device.
- Standby replicas have received and persisted that data.
- An independent backup contains the new record.
- During failover, the node promoted to primary holds the newest state.
- Applications can retry after a timeout without causing duplicate side effects.

**Durability** must be understood in connection with **failure type**, **persistence mechanism**, **fsync policy**, **replication/failover**, **disk environment**, and **authoritative data sources**. That is the direct topic of this lesson in the *Data Persistence* chapter of the Redis module.

### Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish Redis process crashes, OS crashes, power outages, disk loss, and total server loss.
2. Explain RDB snapshots, AOF append-only logs, `appendfsync`, and data-loss risk levels.
3. Understand why replication/Redis Sentinel/Redis Cluster improve availability without automatically guaranteeing every write is durable.
4. Distinguish a successful write reply from `WAIT` replication confirmations and `WAITAOF` AOF confirmations (where supported by version).
5. Diagnose persistence errors, disk full, container volume configs, and startup recovery mechanisms.
6. Design backup/restore, RPO/RTO testing, monitoring, and incident runbooks.
7. Integrate Java clients with proper timeout, retry, idempotency semantics, and separate cache vs. authoritative data.

## 2. Core Concepts: Durability, Availability, Consistency

Three related yet non-synonymous concepts:

| Property | Question |
|---|---|
| **Durability** | After an incident, which changes remain recoverable? |
| **Availability** | Can the system continue serving requests/writes during a failure? |
| **Consistency** | Which data version do nodes and clients observe? |

Consider a Redis system with a primary and a replica:

~~~text
Java client ---- SET x 42 ---> Primary A
                                  |
                                  +---- replication ---> Replica B
~~~

If A returns `OK` before B receives the write, and A fails, B may become primary without `x=42`. The system **recovers availability** via the replica, yet **loses a write the application saw succeed**.

### Failures Must Be Defined

A promise of "zero data loss if Redis crashes" is too vague. A "crash" can mean:

- The Redis process stops abruptly while the OS stays healthy.
- A kernel panic or server reboot.
- Machine power loss wiping RAM and page cache.
- Physical SSD/HDD failure or filesystem corruption.
- Container destruction erasing an ephemeral volume.
- An entire node or availability zone becoming unreachable.
- Primary disconnection with Cluster/Sentinel failing over to a lagging replica.

Each case impacts different state layers and demands its own recovery strategy.

## 3. Diagram of a Write Command's Path

~~~mermaid
flowchart TD
    A["Java sends write command"] --> B["Redis processes in RAM"]
    B --> C["Redis sends success reply"]
    B --> D["Persistence: RDB / AOF"]
    D --> E["OS buffers"]
    E --> F["fsync / data sync"]
    F --> G["Storage device"]
    B --> H["Asynchronous replication"]
    H --> I["Replica receives and applies"]
    I --> J["Independent persistence on replica"]
    G --> K["Local recoverability"]
    J --> L["Recoverability from replica"]
~~~

This diagram is a conceptual model. Redis performs I/O, buffering, and persistence steps depending on version/config; they **do not** necessarily happen in a single linear order for every write. Specifically:

- `OK` **does not sit downstream of every fsync/replication arrow**.
- A write inside the OS page cache may not yet have reached physical media.
- A replica applying a write may still hold it solely in RAM.
- Having fsynced on one machine does not guarantee the machine chosen during failover also has that write.

### Questions to Ask During an Incident

Instead of asking only "Did Redis return OK?", ask: **How far along the write path did the command get? Which nodes survive? Which copy will be recovered or elected to serve?**

## 4. Failure Domain Table: Process, OS, Disk, and Datacenter

| Failure Type | Redis Memory | OS Page Cache | Disk/Volume | Primary Risk |
|---|---|---|---|---|
| Redis process dies, OS stays up | Lost | May survive | Usually intact absent storage errors | Writes not yet written to file or buffered in process |
| OS crash/reboot | Lost | Not guaranteed to survive | Trust only properly synced data | Un-fsynced data can be lost |
| Sudden power loss | Lost | Lost | Depends on device, filesystem, and flushes | Unpersisted writes, write caches, corruption |
| Disk/volume loss | Lost if machine stops | Unusable | Gone or corrupted | Needs independent replica/backup |
| Node/zone loss | Node unavailable | Irrelevant | Potentially unreachable | Failover and copies in another failure domain |
| Failover to lagging replica | Old primary may still hold newer copy | Depends on case | No guarantee replica holds newest state | Loses latest ACKed writes |

You cannot take one row of this table and assume another mechanism behaves identically: a **process crash** and a **power outage** carry different protection levels despite both being casually called "crashes".

## 5. Redis Without Persistence: Right for Caches, Risky for Primary Data

In some cache architectures, Redis runs **without saving RDB or AOF**. This is acceptable if the application can fetch all data anew from SQL, object storage, or another source.

Conceptual configuration:

~~~conf
# Disable RDB save rules.
save ""

# Disable AOF.
appendonly no
~~~

This is an **explanatory config example**, not an instruction to modify production Redis. With both RDB and AOF disabled, when Redis stops abruptly and restarts:

- In-RAM data normally has no persistence to reload.
- Redis may need to rebuild the cache via cache-aside, warm-up, or preloading.
- If the app uses Redis as the **sole data source**, data loss can be severe.

### Not Every Cache Is Harmless

A cache holding sessions, rate limiters, locks, dedup markers, or idempotency states can disrupt business behavior after a restart. Document explicitly **what the system does if the cache is wiped**, even if the data is classified as "non-authoritative".

## 6. RDB: Point-in-Time Data Snapshots

RDB (*Redis Database snapshot*) writes dataset state at a point in time to a snapshot file, typically `dump.rdb` depending on config.

Model:

~~~text
T0 -- write A -- write B -- [RDB snapshot S1] -- write C -- write D -- crash
                                 ^
                                 |
                           data up to S1
~~~

With only RDB S1 to recover from, writes `C` and `D` after snapshot time can be lost, even though the application received `OK`.

### BGSAVE and SAVE

~~~redis
BGSAVE
~~~

Instructs Redis to build a background snapshot (typically via child process/fork on supported platforms), letting it keep serving most commands during snapshotting. The snapshot reflects logical state around process start, not changes occurring throughout the file write.

~~~redis
SAVE
~~~

`SAVE` creates a snapshot synchronously and can **block the server** while executing; it is normally avoided in production request paths. Redis also supports automatic snapshot rules via `save` in configuration.

### What Is RDB Good For?

- Booting recovery from a compact snapshot.
- Creating periodic backup checkpoints.
- Supporting safe snapshot copy/backup workflows.
- Lower continuous write overhead compared to certain AOF policies.

**Primary drawback:** on crash, RDB risks losing all changes between the last recovered snapshot and the failure.

## 7. RDB Scheduling and the Data Loss Gap

Configuration may specify snapshot rules:

~~~conf
save 900 1
save 300 10
save 60 10000
~~~

These are **example rules**: if enough mutations occur within the corresponding seconds, Redis may start an RDB save. Never assume these lines are defaults across **every Redis build** or managed service.

### Snapshot Interval Is Not a Hard RPO Guarantee

Choosing a per-minute snapshot rule does not mean at most 60 seconds of data can be lost:

- A single BGSAVE can take significant time.
- Snapshots may not trigger if mutation counts fall short.
- BGSAVE can fail due to disk full, fork, filesystem, or low RAM.
- Software/OS/disk errors can happen mid-write.
- The latest snapshot may be unreachable in surviving failure domains.

Therefore, real RPO must be measured and verified via **simulated failures**, never deduced from a single `save` config line.

## 8. BGSAVE, Fork, and Copy-on-Write

On many Unix-like OSes, Redis uses `fork` to spawn a child process for snapshots. Initially parent/child share memory pages via **Copy-on-Write (CoW)**. As the parent mutates data, touched pages get copied so the snapshot child reads a consistent state.

~~~text
Redis parent (continues processing requests)
      |
      +-- fork --> RDB child (reads logical snapshot)
      |
      +-- writes new data --> CoW allocates new pages as needed
~~~

Consequences:

- Large snapshots consume disk I/O and time.
- Heavy writes during BGSAVE can **spike CoW RAM**.
- Without sufficient container/host memory headroom, fork/BGSAVE can fail or trigger OOM.
- Snapshot success does not make post-snapshot writes durable.

### Monitoring RDB Status

~~~redis
INFO persistence
LASTSAVE
~~~

Important `INFO persistence` fields in supporting versions include `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_save_time`, `rdb_last_cow_size`, and related counters. `LASTSAVE` shows when Redis last saved RDB cleanly, and **cannot** alone prove new writes are durable.

## 9. AOF: Append-Only File Logging Changes

AOF (*Append Only File*) stores a sequence of mutating operations replayable to reconstruct the dataset. Instead of periodically snapping full state, Redis can log changes incrementally.

~~~text
SET user:42:name "An"
HSET user:42:profile city Hue
INCR counter:views
EXPIRE user:42:name 3600
...
~~~

This illustrates semantic command replay, **not** raw byte formatting inside an actual AOF file.

Conceptual AOF configuration:

~~~conf
appendonly yes
appendfsync everysec
~~~

AOF can shrink the data-loss gap relative to periodic RDB, yet still depends on **fsync policy, OS, drives, failure types, and recovery**.

### AOF Is Not a Business Audit Log

An AOF file is a mechanism to recover **Redis state**, not a schema-governed business transaction log with user attribution and long-term audit retention. AOF can be rewritten/compacted to reproduce the same end state, so never inspect AOF to prove business events happened exactly once.

## 10. Three appendfsync Modes: always, everysec, no

A pivotal piece of AOF durability:

| Config | Practical Meaning | Risks/Trade-Offs |
|---|---|---|
| `appendfsync always` | Requests AOF sync after each write per Redis mechanics | Usually increases latency and I/O; does not guarantee against all hardware failures |
| `appendfsync everysec` | Redis typically requests fsync roughly every second | Can lose newest writes, and fsync stalls can widen under I/O pressure |
| `appendfsync no` | Delegates file syncing to the OS per its policies | Less controlled RPO; potentially larger losses |

**Important:** `everysec` is not a contract saying "lose at most exactly 1 second in every failure". If disks or I/O are busy, fsyncs lag, and crashes hit at unlucky instants, unpersisted data can exceed a neat one-second bound.

### Does appendfsync always Guarantee Zero Loss?

No. Redis and the OS ask the filesystem to flush appropriately, yet ultimate durability still hinges on:

- Whether devices honor flush/fsync commands properly.
- RAID/controller write caches and battery-backed cache protection.
- Device, firmware, filesystem errors, and corruption.
- Volume reachability after host or zone failure.
- App behavior when failing over to a replica lacking newest writes.

`always` is chosen when higher local protection justifies extra latency/I/O cost; engineered backups and replication remain essential.

## 11. Process Crashes Differ from OS Crashes Because Buffers Span Multiple Layers

Separate three layers:

~~~text
Layer 1: Redis process RAM / AOF buffer
Layer 2: kernel page cache / filesystem buffers
Layer 3: storage device and durable flush mechanisms
~~~

When **only the Redis process crashes**, data already pushed to the kernel page cache can survive because the OS stays alive. Data Redis had not yet written out, or incomplete file tails, can still be lost/corrupted.

When **the OS crashes or power drops**, page cache vanishes, so durability depends entirely on what safely flushed to reliable storage and infrastructure quality.

### Do Not Over-Extrapolate from Mild Tests

If you `kill -9` Redis in a lab with `appendfsync everysec`, restart, and see all writes intact, that **does not prove** resistance against power failures or kernel panics. Process death with a healthy OS is a milder failure domain than "lost machine".

## 12. Both AOF and RDB Enabled: Which Source Loads on Startup?

Redis can configure both RDB and AOF simultaneously:

~~~conf
appendonly yes
appendfsync everysec
save 300 10
~~~

When both valid persistence sources exist and AOF is enabled, Redis typically prioritizes **loading AOF** at startup because AOF usually captures newer changes than the RDB snapshot.

Never conclude "a fresh RDB file exists" means Redis definitely booted from it. Check:

- `appendonly`/`save` status.
- Persistence directory and valid files.
- Startup logs and load status.
- Redis version and version-specific AOF structure.

Never delete AOF to force Redis to load RDB without **backups, a restore plan, and full awareness of data consequences**.

## 13. Redis 7 and Multi-Part AOF

Starting in Redis 7, AOF uses a **multi-file** model (*multi-part AOF*):

- **Base file**: baseline data, either AOF or RDB format depending on rewrite settings.
- **Incremental AOF**: changes appended after the base checkpoint.
- **Manifest**: metadata describing which AOF files form a valid set.

~~~text
appendonlydir/
    manifest
    base snapshot/log
    incremental append-only segments
~~~

Actual filenames depend on AOF name, version, and config. This is a **conceptual** layout, not exact filenames to copy blindly.

### Why Does the Manifest Matter?

A recoverable AOF set is no longer necessarily **a single `appendonly.aof` file**. Manually backing up only one segment or only the base without matching incremental files and manifest can leave backups missing writes or unrecoverable.

Therefore, backup tools must understand how your target Redis version manages persistence, take consistent snapshots/backups, and test restores. Never copy files randomly while they mutate during rewrites.

## 14. BGREWRITEAOF: Shrinking Logs Without Losing Needed State History

AOF can grow long over time. Example:

~~~redis
SET counter 1
SET counter 2
SET counter 3
~~~

To restore final state, logically only `counter=3` is needed rather than replaying every intermediate mutation. `BGREWRITEAOF` instructs Redis to reorganize AOF from current state while continuing to capture incoming writes via version-appropriate mechanics.

~~~redis
BGREWRITEAOF
~~~

Never treat rewrite as providing a **transaction audit trail** or raw event analysis tool. Rewrite preserves dataset recoverability per Redis mechanics, not every historical command.

### Risks During Rewrite

- Consumes I/O and CPU building the new base file.
- Can spike CoW memory via child/fork.
- Temporarily requires extra disk space.
- Disk full or write/fsync errors can fail the rewrite.
- Options like `no-appendfsync-on-rewrite` alter performance vs. durability trade-offs mid-rewrite; never flip casually.

When Redis and storage work properly, rewrite avoids switching to an invalid file set. Still, this **does not replace backups** or prevent corruption across all layers.

## 15. RDB Snapshots, AOF, and Independent Backups Differ

| Mechanism | Protected Data | Typically Recovers When | Limits |
|---|---|---|---|
| Active RDB | Dataset at snapshot time | Redis restarts with intact file | Can lose post-snapshot changes |
| Active AOF | Logged replayable changes | Redis restarts from valid log | Depends on fsync, file integrity, disk |
| Replica | Relatively fresh copy of dataset | Primary fails, replica survives | Async replication; may lack newest writes |
| Independent backup | Point-in-time copy in another failure domain | Disk fails, accidental delete, DR | Has backup-schedule RPO; must restore-test |
| External business data source | Orders/ledgers with own transactions | Redis cache rebuild or reconciliation | Requires recovery logic and consistency checks |

A replica **is not an immutable backup**. If an app accidentally deletes a key and replication forwards the delete, replicas lose the key too. If ransomware or ops scripts wipe all volumes in a zone, same-zone replication cannot recover data either.

## 16. Durability and Availability Cannot Substitute for Each Other

~~~mermaid
flowchart LR
    A["Client: write OK"] --> B["Redis Primary"]
    B -->|"Async replication"| C["Redis Replica"]
    B --> D["AOF/RDB on primary disk"]
    C --> E["AOF/RDB on replica disk"]
    B -->|"Primary lost"| F["Failover"]
    C --> F
    F --> G["Replica promoted"]
    G --> H{"Replica has new write?"}
    H -->|"Yes"| I["Write may survive"]
    H -->|"No"| J["ACKed write may be lost"]
~~~

Redis Sentinel and Redis Cluster detect failed nodes and orchestrate failover per their protocols. They **do not turn asynchronous replication into a lossless synchronous commit protocol**.

A primary with `appendfsync always` can have a fresh write **durably on its own disk** yet **absent from the promoted replica**, if replication lagged and the old primary became unreachable. Post-failover state may **miss that write**, even if the old drive turns up later.

## 17. RPO and RTO: Two Targets That Must Be Quantified

**RPO (Recovery Point Objective)**: acceptable time or version gap of data loss during an incident.

**RTO (Recovery Time Objective)**: time allowed for the system to restore service after an incident.

Example requirements:

~~~text
Catalog cache:
  RPO: refreshable from authoritative source
  RTO: a few minutes

Wallet balances:
  RPO: zero loss of committed writes per ledger contract
  RTO: per business SLA
~~~

RPO "0" is an exacting requirement and **cannot be asserted merely by turning on RDB/AOF/replicas**. For authoritative money/inventory workflows, transactional sources and matching durability/consensus designs are mandatory.

### Measured RPO Differs from Desired RPO

A team might set `appendfsync everysec` hoping to lose minimal data, yet actual post-failover RPO depends on:

- Replication lag at crash time.
- Un-fsynced writes.
- Which copy is selected for recovery.
- Volume/backup integrity.
- Reconciliation and event replay capability.

Measure RPO via proper *failure injection*, rather than reading config names.

## 18. WAIT: Replication Confirmation, Not fsync Confirmation

Redis provides:

~~~text
WAIT numreplicas timeout
~~~

Example on a connection that ran a write:

~~~redis
SET lab:durable:wait-demo 123
WAIT 1 1000
~~~

`WAIT 1 1000` waits up to 1,000 ms for **at least one replica** to acknowledge processing replication offsets covering prior writes on that connection, returning the number of acknowledging replicas when waiting ends.

### What WAIT Does Not Guarantee

- Acknowledging replicas may **not yet have fsynced** data to disk.
- Replicas can fail right after acknowledging.
- Failover won't necessarily pick the replica you expect.
- `WAIT` can return fewer than requested on timeout; **clients must inspect the return count**.
- `WAIT` does not turn Redis into a consensus store or cross-system durable transaction.

**Important:** run `WAIT` on the **same logical connection** after the write needing confirmation. Mixing arbitrary pooled connections breaks offset correlation for the write your app thought it issued.

## 19. WAITAOF: Waiting for AOF Write Confirmation When Supported

Redis **7.2+** offers `WAITAOF` in compatible deployments to wait for prior writes on the connection to be **fsynced into AOF** locally and/or on desired replicas.

Syntax:

~~~text
WAITAOF numlocal numreplicas timeout
~~~

Where:

- `numlocal`: required local AOF acknowledgement per command interface; typically `0` or `1`.
- `numreplicas`: number of replicas required to confirm AOF writes.
- `timeout`: wait duration in milliseconds; exact timeout behavior follows version contract.

Conceptual example on Redis 7.2+ with suitable AOF:

~~~redis
SET lab:durable:await-demo 456
WAITAOF 1 0 1000
~~~

Where supported and properly configured, `WAITAOF 1 0 1000` waits for local AOF confirmation per command rules. The reply reports local/replica counts satisfied; applications must **inspect the actual reply**, never assuming calling the command guarantees targets met.

### WAITAOF Is Not an Absolute Guarantee Either

Even after fsync ACK:

- Storage hardware can fail, corrupt, or be wiped.
- Failover may elect a node lacking the latest record.
- Not supported in all contexts like certain scripts/transactions or topologies.
- Provides zero transactional atomicity with external SQL/payment/API calls.

`WAITAOF` strengthens persistence waiting on supporting builds, **never replacing backups, replicas, authoritative sources, and DR testing**.

## 20. WAIT vs. WAITAOF Differ in Confirmation Layer

| Question | `WAIT` | `WAITAOF` |
|---|---|---|
| Waits for replicas to confirm replication offset? | Yes | Can evaluate replica AOF fsync |
| Confirms AOF fsync? | **No** | **Yes, per command contract and confirming nodes** |
| Requires appropriate AOF enabled? | Not a core requirement | Yes |
| Works on all Redis versions? | Yes on WAIT-supporting versions | Needs Redis 7.2+ and supporting products |
| Guarantees all primaries/replicas retain write on failover? | **No** | **No** |
| Replaces distributed transactions? | **No** | **No** |

Mental model of confirmation layers:

~~~text
Redis write OK
  |
  +-- WAIT: did replicas ACK replication offset?
  |
  +-- WAITAOF: did required local/replicas ACK AOF fsync?
  |
  +-- BACKUP: does an independent restorable copy exist?
  |
  +-- BUSINESS COMMIT: was business state committed at the authoritative source?
~~~

These questions **complement one another**; no single command satisfies every layer.

## 21. min-replicas-to-write and min-replicas-max-lag

Redis offers settings making the primary reject writes when too few replicas meet connectivity/lag thresholds:

~~~conf
min-replicas-to-write 1
min-replicas-max-lag 10
~~~

These are **illustrative samples**, not production prescriptions. The idea is limiting how long a primary accepts writes when replication appears unhealthy.

### Limitations of These Settings

- Replicas are judged by heartbeat/lag thresholds, not proof they **fsynced individual writes**.
- Under async replication, a write can still be ACKed before replicas receive it.
- These thresholds do not convert Redis into synchronous consensus writes.
- Overly strict settings can make healthy primaries reject writes, hurting availability.

When used, balance **shrinking data loss exposure** against write availability during network partitions, transient replica lag, and failovers.

## 22. TTL and Persistence: Never Recover Expired Keys as Live Values

Redis stores expiration by deadline timestamp, not merely a countdown ticking only in RAM. Example:

~~~redis
SET lab:persist:session active EX 60
~~~

If Redis stops and restarts **past the deadline**, do not expect the key to live another 60 seconds from restart. On load/access, Redis enforces expiry per key time semantics.

### What to Check

- Are host system clocks synchronized?
- Do absolute deadlines remain sensible when restoring backups to another machine?
- Does the app accidentally extend sessions via flawed key recreation?
- Do you rely on expired Pub/Sub notifications as reliable job triggers?

**Never assume expired events occurring during downtime get replayed** when Redis comes back up. Persistence protects state, never turning Pub/Sub into a durable event log.

## 23. Disk Full and I/O Errors: Can Happen Before Any Machine Crash

Persistence can break **while Redis is still running**:

- Disk runs out of space for new RDB snapshots.
- AOF directory cannot create incremental files or rewrite bases.
- Filesystem remounts read-only.
- Redis process permissions forbid writing/renaming files.
- Devices return I/O or fsync errors.
- Volume unmounts or becomes unreachable.
- Inodes, file descriptors, or storage quotas exhaust.

Here, writes may be rejected, persistence errors logged, or unsafe windows prolonged depending on **persistence mode, Redis version, and protection policies**.

### Never Fix by Deleting Live AOF Files

Deleting/truncating AOF to free space without knowing Redis state destroys recoverability. When a volume fills:

1. Verify utilization and I/O errors.
2. Check `INFO persistence` and server logs.
3. Expand the volume or clean **verified-safe files**, never touching active manifests/segments.
4. Throttle write workloads if necessary.
5. Back up readable current state.
6. Execute controlled recovery, testing restores before altering originals.

Well-operated systems alert on **disk headroom before hitting full**, rather than waiting for `MISCONF` or write failures.

## 24. stop-writes-on-bgsave-error: Why Redis May Reject Writes

Redis includes:

~~~conf
stop-writes-on-bgsave-error yes
~~~

When applicable conditions hold and background RDB save failed, Redis can reject writes to **avoid silently accepting mutations while desired persistence is broken**.

For instance, clients may see `MISCONF` errors tied to RDB snapshot failure depending on version/config. This is an **operational incident signal**, not a normal business validation error.

### Why You Should Not Immediately Disable the Flag to "Quick-Fix"

~~~conf
stop-writes-on-bgsave-error no
~~~

Disabling protection may let Redis keep accepting writes in some situations, yet new data still risks never being snapshotted. That is a **durability and risk-tolerance decision**, never a default Java app workaround.

Proper workflow:

- Inspect `rdb_last_bgsave_status` root causes and logs.
- Check disk, permissions, fork/CoW memory, container/cgroup constraints.
- Fix the root cause first, then confirm BGSAVE succeeds.
- Only toggle write blocking with authorization, fallback plans, and clear RPO awareness.

A deployment using AOF-only or a managed service behaves **per its real configuration**; never extrapolate blindly from errors seen elsewhere.

## 25. Redis Startup Recovery Must Be Observed

On startup, depending on config, Redis may:

1. Initialize services and read config.
2. Identify the valid selected persistence file, AOF or RDB.
3. Load data into memory, handling expirations semantically.
4. Validate/restore related metadata per version and data types.
5. Become ready to serve or join replication/Cluster per topology.

Never equate "process running" with "data recovery completed". In many deployments, Redis refuses normal commands during loading.

### Three Things to Verify After Restart

**1. Process health:** Is Redis stable, with ports and auth working?

**2. Data health:** Which persistence source loaded, any loader/recovery errors, do marker keys exist?

**3. Role health:** Is the node primary/replica, topology stable, are clients routing to the right node?

~~~redis
PING
INFO persistence
INFO replication
ROLE
~~~

In Redis Cluster, also check topology/slots with authorized commands. Never assume data "vanished from Redis" merely because an app sent `GET` to a **lagging replica**, a different DB index, or the wrong node.

## 26. Truncated AOF and Unsynced Data

If Redis or the host crashes mid-AOF-write, the file tail can hold an incomplete command. Redis includes detection and handling for certain truncated tails at load time.

Depending on version, settings like:

~~~conf
aof-load-truncated yes
~~~

allow Redis to handle certain tail-truncated AOFs per configured policy. This is **no** miracle curing all lost writes or all corruption types.

### Truncated Tail Differs from Mid-File Corruption

- **Incomplete tail**: detectable and trunnable by dropping the partial end.
- **Mid-file corruption**: may prevent reconstructing valid state; requires tools/backups/recovery workflows.
- **Missing incremental file or bad manifest** in multi-part AOF: can make the entire AOF set unrecoverable.

Redis includes utilities like `redis-check-aof` and `redis-check-rdb`, yet **never run repair modes directly on originals without backing up first**. Truncating logs to boot Redis can drop trailing operations; keep evidence and assess business impact before deciding to repair.

## 27. RDB Corruption and Snapshots That Exist Yet Cannot Load

A `dump.rdb` sitting on disk does not prove it is restorable:

- The snapshot may not have finished cleanly.
- Copy to backup may have truncated/dropped bytes.
- Storage may suffer bit rot or corruption.
- Redis versions/data types/modules may mismatch the restore target.
- Volume encryption/permissions/ownership may block Redis from reading it.

### Process to Guarantee Restorability

1. Create snapshots/backups via supported workflows.
2. Save metadata: Redis version, config, modules/features, topology.
3. Verify checksums/sizes and store securely per policy.
4. Restore into an **isolated environment**, never overwriting production.
5. Read verification keys covering Strings, Hashes, Streams, TTLs, and key business invariants.
6. Measure restore duration and list writes missing from the restored image.

A backup plan without **periodic restore drills** remains strictly theoretical.

## 28. Containers and Kubernetes: Process Survival Does Not Dictate Volume Survival

In Docker/Kubernetes, separate:

~~~text
Container filesystem layer  !=  persistent volume
Redis process RAM            !=  durable host disk
Pod restart                  !=  persistent data restored
~~~

If Redis writes `dump.rdb` or AOF to an unmounted ephemeral container layer, **recreating the container** wipes the files—even if Redis `fsync`ed cleanly inside the previous container.

### Minimum Design Questions

- Where does Redis `dir` point?
- Do RDB/AOF and multi-part AOF directories sit on a real PersistentVolume?
- Does the volume survive pod rescheduling or node failure?
- What are the StorageClass and reclaim policy?
- Are IOPS, throughput, and latency stable enough for `appendfsync`?
- Are capacity limits, quotas/inodes, snapshot features, and offsite backups configured?
- Are Redis UID/GID read/write permissions and container security contexts aligned?

If `emptyDir` or ephemeral volumes suit a cache, state explicitly that this **does not guarantee durability across pod/node failures**.

### StatefulSet Is Not Automatically Backup

StatefulSets provide stable identities and per-pod persistent volumes, yet do not replace **replication, off-cluster backups, snapshot consistency, and restore drills**. If a volume fails, StatefulSet cannot recreate unbacked data.

## 29. Storage Durability: SSD, RAID, and Controller Caches

`fsync` is necessary to push data past the OS page cache, yet physical durability also relies on:

- Devices honoring and executing flush commands cleanly.
- Absence of volatile caches on controllers/drives.
- Proper battery-backed cache protection if write caches exist.
- Storage-layer RAID/replication covering single-drive failure.
- Filesystem and mount options honoring required write/metadata ordering.
- Cloud block storage completion semantics.

**Never equate RAID with backup.** RAID improves continuity when one drive dies, yet gives zero protection against accidental dataset deletion, logical corruption replicated to all members, ransomware, or total volume/domain loss.

For stringent RPO/RTO, audit your storage provider's durability contract and test recovery in real failure domains.

## 30. Cluster Backups Need Cross-Shard Consistency

A Redis Cluster spreads keys across multiple primaries. Backing up nodes at staggered times yields a **backup set misaligned in logical time**:

~~~text
10:00:00  snapshot shard A
10:00:05  app updates A and B
10:00:10  snapshot shard B
~~~

If business state spans shards, the combined backup may show A pre-update and B post-update. Never assume that forms a **cluster-wide consistent snapshot** just because each individual RDB is valid.

### Options Depending on Requirements

- Design data shard-independently; accept and reconcile inconsistencies on restore.
- Use orchestrated backup tooling supporting consistent snapshots per your Redis product.
- Schedule quiesce/maintenance windows if permitted.
- Store events/transactions outside Redis and rebuild derived state.
- Record backup timestamps, offsets/topology, and keep reconciliation runbooks.

Never promise "backing up a three-node Redis Cluster is a cluster-wide atomic transaction" unless your platform provides that mechanism.

## 31. Good Backups Need an Independent Failure Domain

If Redis and its backups sit on the same drive, volume, or loss-prone zone:

~~~text
Primary Redis : /data
Backup tar    : /data/backup.tar
~~~

a drive failure can destroy both.

Better design per organization needs:

- Backups shipped to storage independent of node/zone or region as required.
- Checksums, encryption at rest, and tight read permissions.
- Multi-version retention; never keep just one latest copy.
- Consider immutable backups difficult to delete even from production accounts.
- Monitor backup success, duration, and size.
- Periodically restore to isolated environments and run integrity/business checks.

### The Goal Is Not Just Having a File

A useful backup answers: **How do we restore it, how long does it take, how much data can be lost at most, and which Redis version/metadata must accompany it?**

## 32. Be Careful Copying Active Persistence Files

Avoid doing:

~~~text
cp /data/appendonly.aof /backup/
~~~

as if AOF files were static, especially on Redis versions using multi-part AOF/manifests. While rewrites, appends, or snapshots run, copying files piecemeal produces inconsistent manifest/base/incremental sets.

### Safer Directions

1. Use official product or storage infrastructure snapshot/backup mechanisms.
2. For RDB backups, pick **completed** snapshots/timings and safe copy tools.
3. For AOF, understand multi-part manifests and consistent set capture.
4. Verify restoration succeeds before trusting copies.
5. Never alter permissions/names/locations of active Redis files without planned stop/recovery workflows.

Never turn a naive `cp` command into a production runbook across Redis versions.

## 33. Observing Persistence: Which Metrics Help?

On an authorized Redis:

~~~redis
INFO persistence
INFO memory
INFO replication
INFO stats
LASTSAVE
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
CONFIG GET dir
~~~

Exact `INFO persistence` fields vary by version, yet commonly watch:

| Metric Type | Meaning |
|---|---|
| `aof_enabled` | Whether AOF is enabled |
| `aof_last_write_status` | Recent AOF write status |
| `aof_last_bgrewrite_status` | Whether recent AOF rewrite succeeded |
| `aof_rewrite_in_progress` | Whether rewrite is running |
| `aof_pending_bio_fsync` | Pending fsync requests in supported modes |
| `aof_delayed_fsync` | Count of delayed fsyncs tracked by Redis |
| `rdb_last_bgsave_status` | Recent BGSAVE status |
| `rdb_bgsave_in_progress` | Whether snapshot is running |
| `rdb_last_save_time` | Timestamp of last successful snapshot |
| `rdb_last_cow_size` | CoW memory of recent snapshot |
| `role`/replication offsets | Primary/replica role and replication lag |

Never blindly hardcode a single field name if your actual product/version uses a different INFO schema. On managed Redis, some values appear via dashboards instead of `CONFIG GET`.

### Questions Metrics Must Answer

- Are we accepting writes while persistence is failing persistently?
- Is AOF fsync lagging or queuing up?
- Does disk have capacity for a fresh rewrite?
- Does RAM have CoW headroom for BGSAVE/BGREWRITEAOF?
- Does replica offset/lag exceed our data-loss budget?
- When did the last backup finish, and did the latest restore drill pass?
- After failover, how far did data diverge from the app's write log?

## 34. Redis Returns Write Errors on Persistence Failure: How Should Java Handle Them?

Redis can return errors across scenarios like:

~~~text
MISCONF ... RDB persistence failure ...
ERR ... AOF or disk I/O problem ...
READONLY ... replica does not accept writes ...
OOM command not allowed ...
~~~

Actual messages vary by server, version, ACLs, and policies. **Never** lump them all into "HTTP request validation error".

Handling strategies:

1. **Permanent schema/command errors**: never retry blindly; fix data/code.
2. **I/O/persistence errors**: alert operations, consider shedding load or degraded mode.
3. **Failover/read-only**: client must refresh topology and reconnect to the true primary.
4. **Unknown-outcome timeouts**: never assume the command failed; handle idempotency/reconciliation.
5. **Disk/OOM**: fix underlying resources instead of amplifying load via retries.

For un-losable data, business APIs must **avoid returning "committed" before the authoritative source confirms** per its durability contract.

## 35. Timeouts with Unknown Outcomes: Double-Write Risk

Suppose Java sends:

~~~redis
INCR payment:attempts
~~~

Timeline:

~~~text
T0: Java sends INCR.
T1: Redis executes INCR -> increments by 1.
T2: Connection drops before Java receives reply.
T3: Java times out.
T4: Java retries INCR.
T5: Redis increments a second time.
~~~

The root cause isn't "Redis isn't durable"; it is that the first operation's outcome was **unknown to the client**. Persistence/replication add variants: an ACKed write might vanish on failover, or a timed-out client write might actually persist.

### Idempotent Design

- Attach a **requestId/operationId** to business operations.
- Store result markers and related updates inside an appropriate conditional atomic operation.
- Do not rely on short-TTL Redis markers if deduplication must last days.
- For payments/orders, keep a transactional database ledger/outbox as authoritative source.
- When status is unknown, **query/reconcile** the authoritative source before retrying side effects.

`SET key fixedValue` looks safer to retry than `INCR`, yet still depends on versions, TTLs, timing, and concurrent writers. Idempotency is a **property of the business operation**, not merely the Redis command name.

## 36. Java Lettuce: Write Then WAIT on the Same Connection

Java example using Lettuce demonstrating the gap between **Redis write ACK** and **replication acknowledgement**. The code does not spin up replicas; it requires a lab Redis already running primary/replica and Lettuce supporting custom command dispatch.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.codec.StringCodec;
import io.lettuce.core.output.IntegerOutput;
import io.lettuce.core.protocol.CommandArgs;
import io.lettuce.core.protocol.ProtocolKeyword;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.nio.charset.StandardCharsets;

public final class RedisDurabilityWaitDemo {
    enum WaitKeyword implements ProtocolKeyword {
        WAIT;

        @Override
        public byte[] getBytes() {
            return "WAIT".getBytes(StandardCharsets.US_ASCII);
        }
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            StringCodec codec = StringCodec.UTF8;
            String key = "lab:durable:java:demo";

            String result = redis.set(key, "v1");
            System.out.println("SET reply: " + result); // OK

            // WAIT for replication offset of preceding writes ON THE SAME CONNECTION.
            Long acknowledgedReplicas = redis.dispatch(
                WaitKeyword.WAIT,
                new IntegerOutput<>(codec),
                new CommandArgs<>(codec).add(1).add(1000)
            );

            if (acknowledgedReplicas == null ||
                    acknowledgedReplicas < 1) {
                System.err.println(
                    "Replication target not reached within budget");
            } else {
                System.out.println(
                    "Replicas acknowledged: " + acknowledgedReplicas);
            }

            // Still does not prove AOF fsynced or failover won't lose writes.
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Explanation

- `redis.set` sends the write, receiving `OK` once processed.
- `WAIT 1 1000` waits up to 1,000 ms for one replica to confirm the replication offset.
- `dispatch` reuses the same `connection.sync()` preserving **same connection** semantics of WAIT.
- With no replicas, the result may be `0` after timeout; that does not roll back `SET`.
- If the client times out, classify state carefully rather than auto-retrying side effects.
- `WAIT` **does not confirm fsync**; persistence config and/or `WAITAOF` remain relevant where needed.

APIs may vary across Lettuce versions; check your dependency. This illustrates standalone Redis, not replacing topology-aware clients and failover flows in Redis Cluster. Never hardcode passwords/TLS credentials in production examples.

## 37. When Should Java Invoke WAITAOF?

A service on Redis supporting `WAITAOF` might call:

~~~text
WRITE key/value
WAITAOF 1 N timeout
CHECK response local/replica confirmations
~~~

Requirements:

1. Invoke on a supporting connection/context tied to the prior writes.
2. Verify Redis version and proper AOF configuration across relevant nodes.
3. Parse the `WAITAOF` reply accurately; never use `IntegerOutput` if the command returns **multiple elements**.
4. Only report policy met when the reply satisfies **both local and replica targets**.
5. Never use the command as a substitute for durable cross-SQL/Redis commits.

Example condition:

~~~text
Policy:
  local AOF confirmations >= 1
  replica AOF confirmations >= 1

Actual reply:
  local = 1
  replicas = 0

Result:
  Policy NOT MET, even though command returned normally after timeout.
~~~

**Waiting for fsync adds latency** and lowers throughput on some storage tiers. For a rebuildable cache, adding WAITAOF after every GET/SET is both unnecessary and wasteful.

## 38. Case Study: Redis as Catalog Cache vs. Payment Ledger

### Case A – Catalog Cache

~~~text
Source Database/Service: product catalog
Redis: product cache, 10-minute TTL
Java: cache-aside; read authoritative source on miss
~~~

If Redis crashes and loses the entire cache:

- Database traffic surges (*cache stampede*).
- The system needs warm-up, rate limiting, or request coalescing.
- Yet product prices remain rebuildable from the authoritative source.

**Choice:** persistence may be unnecessary, or snapshots used solely to speed warm-up per RTO; what matters is surviving wide cache misses.

### Case B – Recorded Payments

~~~text
API returns "payment successful"
Redis SET payment:42=paid
Redis crashes / fails over losing final write
~~~

If Redis alone decides "payment collected", losing a write causes severe divergence. Normally a transactional ledger/database serves as authoritative source; Redis merely caches state/notifications and can be rebuilt.

**Never claim `appendfsync always` turns Redis into a complete financial ledger.** Business commit semantics, cross-system consistency, backup/DR, and duplicate prevention demand a broader architecture.

## 39. Case Study: Redis Streams as a Job Queue

Suppose an app runs:

~~~redis
XADD jobs:events * type email userId 42
~~~

After `XADD`, the producer returns HTTP 202 to clients while workers `XREADGROUP` events and `XACK` on completion.

Risks:

- The `XADD` write may not be durable when primary crashes.
- Failover to a lagging replica can drop producer-ACKed entries.
- Worker finishes work yet crashes before `XACK` → entry redelivered, needing idempotency.
- Trimming/retention dropping entries before processing loses application work.
- Stream persistence does not mean external email/SQL side effects committed.

**Safer path for mandatory jobs:** a transactional/outbox source holds work records, Stream serves as delivery channel, consumers run idempotently, and reconciliation handles Redis booting from older state.

## 40. Exercise A — Inspecting Current Persistence Configuration

On an authorized **lab** Redis:

~~~redis
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
INFO persistence
LASTSAVE
~~~

**Questions:**

1. Does RDB have automatic snapshot schedules?
2. Is AOF enabled, and what is its fsync policy?
3. Did recent BGSAVE runs succeed?
4. Without RDB or AOF, where is the dataset rebuilt from after Redis restart?

**Suggested answer:** inspect real settings; never project doc defaults onto live systems. If all persistence is off, another source/backup is required to recreate state.

## 41. Exercise B — Analyzing Process Crash vs. Power Failure

A Redis instance has:

~~~conf
appendonly yes
appendfsync everysec
~~~

The app writes `SET x 1`, Redis replies `OK`, then a failure hits.

| Scenario | Question |
|---|---|
| Redis process dies, OS alive | Can data survive in the kernel page cache? |
| OS crashes losing page cache | Is an un-fsynced write guaranteed to survive? |
| Power failure, volatile controller cache | Does calling fsync alone guarantee every hardware layer? |
| Physical SSD death | Can AOF on that lost SSD recover itself? |

**Hint:** different crashes strike different memory/cache/storage layers; `everysec` cannot promise a hard RPO figure. You do not need to pull real power plugs to finish this exercise; use controlled isolated lab designs if infrastructure permits.

## 42. Exercise C — Why RDB Does Not Guarantee Latest Writes

Timeline:

~~~text
10:00:00  RDB snapshot S1 completes
10:00:10  SET user:1 status=active -> OK
10:00:25  INCR counter -> OK
10:00:30  Redis crashes
~~~

With only S1 for restoration:

**Question:** which mutations are at risk of loss?

**Answer:** both `SET` and `INCR` after S1 can be lost because the snapshot excluded them. To shrink RPO, consider AOF, suitable replication, and backups/authoritative sources, noting each carries its own limits.

## 43. Exercise D — What Does WAIT Mean After a Write?

On a lab Redis with primary and one replica:

~~~redis
SET lab:persist:wait-a hello
WAIT 1 1000
~~~

**Questions:**

1. Why must WAIT tie to the preceding write on the same connection?
2. Does returning `1` prove the replica fsynced to disk?
3. If it returns `0`, is the prior SET rolled back?

**Answer:** WAIT waits for replication offset ACKs, not fsync; `0` does not roll back SET. Only conclude WAIT targets passed when the actual reply meets the threshold.

## 44. Exercise E — WAITAOF and How It Differs from WAIT

On Redis 7.2+ with AOF configured, study the syntax:

~~~text
WAITAOF numlocal numreplicas timeout
~~~

**Tasks:**

1. Explain how `numlocal=1` relates to local AOF confirmation.
2. Explain how `numreplicas=1` differs from `WAIT 1`.
3. If the reply falls short before timeout, how should Java record status?
4. If the primary fsynced yet fails over to a replica lacking the write, what data might the app see?

**Hint:** check actual reply structures and server versions; never treat an error-free call as guaranteed policy compliance. Fsync on one host does not ensure every replica/failover retains that write.

## 45. Exercise F — Container Volumes and Restarts

A Redis container writes to `/data`, yet the Pod uses an ephemeral filesystem:

~~~text
Redis:
  appendonly yes
  dir /data

Container:
  /data not mounted to a persistent volume
~~~

**Question:** is `appendfsync always` enough to protect data when the Pod is deleted/recreated?

**Answer:** no. Data may have persisted inside the old container's filesystem yet vanished with its ephemeral storage layer. Persistent volumes/backups across appropriate failure domains are required; StatefulSet alone does not protect against volume loss.

## 46. Exercise G — Designing a Backup/Restore Drill

Given a Redis system with one primary, one replica, RDB, and AOF:

**Task:** design a backup procedure capable of recovering from total primary volume loss.

**Suggested answer:**

1. Pick backup source and consistent snapshot method.
2. Copy backups to independent storage with checksums/encryption/retention.
3. Record Redis version, configs, module info, topology.
4. Restore to an **isolated** instance without overwriting production.
5. Inspect sample String, Hash, Stream, and TTL keys.
6. Measure RTO and RPO on verification data.
7. Document failover/restore runbooks with authorization gates and rollback paths.

**Never treat existing backup files as proof of recoverability** without loading and checking contents.

## 47. Exercise H — Failover Dropping Final Writes

~~~text
T0: Primary A receives SET x 5 -> OK
T1: Replica B has not yet received x=5
T2: A is isolated
T3: B is promoted to primary
T4: Java GETs x from B
~~~

**Question:** can B return an older value? What if A used AOF `always`?

**Answer:** B can still miss `x=5` due to async replication; A's local fsync does not update B's state. When A returns, reintegration must follow topology/replication rules to avoid split-brain. Use authoritative sources or stronger durability protocols if business cannot lose writes.

## 48. Exercise I — Choosing Policies by Data Category

Given three categories:

| Data | Rebuildable? | Acceptable Write Loss? |
|---|---|---|
| Product price cache | Yes, from database | Yes, if app handles cache misses |
| Sliding-window rate limiter | Hard to rebuild completely | Depends on SLA and security |
| Financial transaction ledger | Cannot lose commits | Requires durable transactions/authoritative store |

**Task:** select usage of RDB, AOF, replicas, and backup sources.

**Answer:** no single Redis config fits all three. Caches may skip persistence; limiters must weigh counter loss on restart; ledgers belong in transactional sources meeting business contracts, with Redis acting only as cache/accelerator where appropriate.

## 49. Exercise J — Distinguishing Data Loss from Unknown Timeouts

Scenario 1:

~~~text
Java sends INCR.
Redis executes INCR.
Java drops reply.
Java retries.
~~~

Scenario 2:

~~~text
Java receives OK.
Primary fails over before replication.
Write disappears on new primary.
~~~

**Question:** are both cases "Redis isn't durable"?

**Answer:** no. Scenario 1 is an **unknown outcome and non-idempotent retry** issue; Scenario 2 is an **ACKed write missing on the promoted replica after failover** issue. Both hurt correctness yet require distinct remedies.

## 50. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`SET` returning OK means data fsynced on all nodes." | Command replies do not confirm disk/replica/backups. |
| "RDB captures every newest write." | Snapshots capture one checkpoint, risking subsequent writes. |
| "`BGSAVE` only uses disk, no extra RAM." | Fork and CoW can raise RAM usage. |
| "`appendfsync everysec` guarantees losing at most 1 second." | Fsync/I/O can lag; not a hard RPO bound. |
| "`appendfsync always` guarantees zero data loss ever." | Device failures, corruption, failover, and storage domains remain risks. |
| "If process crashes cleanly without loss, power loss is safe too." | OS cache survives process crashes yet vanishes on power loss. |
| "AOF rewrite keeps full command history for audits." | Rewrite preserves recovery state, not business audit logs. |
| "Redis 7 AOF still has just one file to back up." | Multi-part AOF has base, incrementals, and manifest. |
| "With both RDB and AOF on, Redis always boots from RDB." | Redis usually prioritizes AOF when enabled and valid. |
| "Replicas are immutable backups." | Replication propagates accidental deletes and logic corruption. |
| "Sentinel/Cluster failover never loses ACKed writes." | Async replication can lag at promotion time. |
| "`WAIT` means replicas fsynced." | `WAIT` waits for replication offset ACKs, not AOF fsync. |
| "`WAITAOF` equals distributed transactions." | Waiting for AOF on some nodes does not replace external consensus/transactions. |
| "`min-replicas-to-write` makes Redis synchronous replication." | It restricts writes by replica/lag checks, not synchronous per-write commits. |
| "AOF inside a container survives pod recreation." | Requires persistent volumes across proper failure domains. |
| "StatefulSet is backup." | StatefulSet cannot recover a lost volume without copies/backups. |
| "Having a `dump.rdb` file equals a complete backup." | Requires validity, freshness, restore testing, and data integrity. |
| "Repairing AOF has zero data loss risk." | Truncating logs drops trailing writes; back up first. |
| "`stop-writes-on-bgsave-error` is a Java coding bug." | It is an operational disk/persistence safeguard. |
| "Timeout means the write never happened." | Server may have applied it before the reply dropped. |
| "Retrying `INCR` after network errors is always safe." | Can double-count; requires idempotency/reconciliation. |
| "TTL resets completely on Redis restart." | Expiry tracks deadlines; expired keys are not renewed. |
| "Adding replicas suffices for RPO 0." | Lag, failover policy, durability, and authoritative sources all matter. |

## 51. Summary Runbook When Redis Reports Persistence Errors

**Step 1 — Scope the impact.** Are all writes failing, one node failing, replicas failing, or are clients hitting the wrong endpoint?

**Step 2 — Do not destroy evidence.** Never run `FLUSHALL`, delete AOF manifests, or edit production persistence files without protective backups/snapshots.

**Step 3 — Collect state.**

~~~redis
PING
ROLE
INFO persistence
INFO replication
INFO memory
LASTSAVE
~~~

**Step 4 — Check host systems.** Disk capacity, inodes, permissions, filesystem status, I/O errors, memory/CoW pressure, container/PV mounts.

**Step 5 — Classify decision.** Can it stay read-only? Must writes pause, fail over, expand disk, restore from backup, or rebuild cache?

**Step 6 — Recover per plan.** Use valid persistence sets, backups, and compatible Redis versions; verify startup config.

**Step 7 — Reconcile business data.** Compare ACKed data with authoritative sources, resolve unknown-outcome requests, and retry idempotently.

**Step 8 — Verify post-recovery.** Read verification keys, monitor replica lag, RDB/AOF status, backup success, and app health.

**Step 9 — Document the incident.** Impact duration, actual RPO/RTO, lost/unknown writes, root cause, and prevention improvements.

This runbook is a **knowledge framework**, not commands to blindly apply on every production Redis. Live destructive/restore/failover actions require operational authorization and organizational procedures.

## 52. Verification Checklist Before Treating Redis as a Critical Data Store

- [ ] Classified Redis data as rebuildable cache vs. authoritative source?
- [ ] Defined explicit RPO/RTO per **failure type**?
- [ ] Separated process crashes, OS crashes, power failures, disk loss, and failovers?
- [ ] Confirmed whether Redis uses RDB, AOF, both, or no persistence?
- [ ] If using RDB, monitored real snapshot intervals and latest BGSAVE?
- [ ] If using AOF, selected `appendfsync` aligned to SLAs and storage?
- [ ] Understood `everysec` is not a hard data-loss ceiling?
- [ ] Provisioned RAM headroom for fork/CoW and disk for AOF rewrites?
- [ ] Understood your running version's multi-part AOF/manifest?
- [ ] Alerted on `aof_last_write_status`, `rdb_last_bgsave_status`, and disk full?
- [ ] Reviewed `stop-writes-on-bgsave-error` behavior?
- [ ] Mounted persistent volumes across proper failure domains for containers/Pods?
- [ ] Verified storage genuinely honors expected fsync/flushes?
- [ ] Measured/tested replication lag and failover policies?
- [ ] Separated `WAIT` from `WAITAOF` and inspected replies in applications?
- [ ] Avoided issuing `WAIT` on a different connection from the write?
- [ ] Stored backups **off node/volume/zone** per DR requirements?
- [ ] Restore-tested backups and verified data integrity?
- [ ] Addressed cross-shard consistency for Cluster backups?
- [ ] Prepared cache rebuild paths from business sources if lost?
- [ ] Controlled unknown-outcome timeouts, retries, and idempotency?
- [ ] Separated HTTP success from appropriate business commit guarantees?
- [ ] Written runbooks for disk errors, startup loading, failover, and recovery?
- [ ] Tested process/OS/node failures in an **authorized isolated environment**?
- [ ] Measured **actual RPO/RTO** rather than assuming from config names?

## 53. Summary

Redis durability cannot be inferred from a single `OK` reply. When **the Redis process** crashes, RAM data is lost while bytes already sent to the OS cache may survive. On **OS crash or power failure**, page cache is unsafe and recovery depends on fsync/hardware. On **disk or node loss**, replicas, independent volumes/backups, and restore strategies are required. During **asynchronous failover**, a promoted replica can still lack writes ACKed by the old primary.

**RDB** suits periodic snapshots and checkpoint backups yet risks post-snapshot writes. **AOF** records changes for fresher recovery, trading off `appendfsync always/everysec/no` alongside I/O, AOF rewrites, and multi-part manifest risks. `WAIT` waits only for replication offset ACKs; `WAITAOF` on supporting builds waits for AOF fsync confirmation, yet neither guarantees zero loss across every replica, device, and business workflow.

Sound design begins with **data classification, RPO/RTO, timeouts/idempotency, real persistence config, replication/failover, storage/volumes, independent backups, and restore drills**. For caches, rebuildability often outweighs avoiding key loss. For un-losable transactional commits, Redis should only serve roles matching the overall architecture's guarantees; authoritative sources require tested transactional and durability mechanisms.

## References

- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — overview of RDB, AOF, fsync, and combining modes.
- [Redis — Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — asynchronous replicas and consistency limits.
- [Redis — WAIT](https://redis.io/docs/latest/commands/wait/) — replication offset confirmation.
- [Redis — WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — AOF fsync confirmation on supported versions.
- [Redis — BGSAVE](https://redis.io/docs/latest/commands/bgsave/) and [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/) — background persistence processes.
- [Redis — INFO](https://redis.io/docs/latest/commands/info/) — observing persistence/replication state.
- [Redis — Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — failover and replication system limits.
