# The Role of Main Memory and Persistent Storage in Redis

Redis is often referred to as an *in-memory data store*. This term emphasizes that Redis serves operations on data primarily from **RAM**, but it does not mean Redis only exists in RAM or cannot recover data when the process stops. Redis also provides mechanisms to write data to persistent storage, notably **RDB** and **AOF**.

Within the scope of studying the Redis key–value data system, distinguishing between RAM, persistence mechanisms, and backups helps answer three critical questions:

1. Why is Redis well suited for serving caches, sessions, counters, and data structures requiring fast access?
2. What remains after Redis stops abruptly or the server loses power?
3. Which configuration should be chosen when data can be regenerated versus when data must be recovered?

## 1. Two Distinct Roles: RAM for Serving, Disk for Recovery

In a typical Redis deployment, the **active dataset** (keyspace) along with String, Hash, List, Set, Sorted Set, and Streams structures are maintained in RAM. When an application calls `GET`, `HGET`, `ZADD`, or `XREAD`, Redis operates directly on the in-memory data structures instead of seeking and reading a record from disk for every request.

This delivers very low latency and high throughput, but RAM has constraints:

- **Capacity:** data, metadata, client buffers, replication buffers, and background tasks all consume RAM together.
- **Volatility:** the process's RAM contents are lost when the process terminates or the machine loses power.
- **Cost:** keeping the entire dataset in RAM requires capacity planning and appropriate key eviction policies.

Conversely, **persistent storage** such as SSD/HDD is responsible for retaining state that can be used to reload data after Redis starts up. Redis does not turn into a disk-reading-per-query database simply because persistence is enabled: RDB/AOF files primarily serve **recovery**, while normal read/write operations still take place against in-memory data.

```mermaid
flowchart LR
    App["Application: GET, SET, HSET, XADD"] -->|Request| Mem["Redis: active data served in RAM"]
    Mem -->|Point-in-time snapshot| RDB[("RDB file on disk")]
    Mem -->|Log of changes| AOF[("AOF log on disk")]
    RDB -->|Load on startup if using RDB| Restore["Recover Redis state"]
    AOF -->|Replay / load if using AOF| Restore
    Restore --> Mem
```

The diagram illustrates **two different persistence paths**. A deployment can disable both, enable RDB, enable AOF, or enable both simultaneously. The recovery sequence depends on the actual configuration; when both RDB and AOF are enabled and AOF is valid, Redis typically prioritizes AOF because it is likely to contain newer changes than the RDB snapshot.

### Example: Where Does a Shopping Cart Live?

```redis
SET cart:42 "{\"itemIds\":[101,205],\"quantity\":2}"
EXPIRE cart:42 1800
GET cart:42
TTL cart:42
```

The key `cart:42` is accessed from RAM and has a lifetime of about 30 minutes. Whether persistence is enabled is an **independent** decision from whether the key has a TTL: RDB/AOF can store expiration information, so once the expiration time has passed, the key will no longer be valid after recovery. Persistence does not mean every key is kept permanently.

## 2. Why Does In-Memory Create a Performance Advantage?

Redis eliminates most random disk access overhead from the normal processing path. Simple operations on keys/values and data structures are designed to execute very quickly. Latency still depends on the network, value size, command complexity, number of clients, and system load; not every Redis command has the same cost.

For example:

| Scenario | Role of RAM | Design Implication |
| --- | --- | --- |
| Frequent product cache reads | Responds directly from data in RAM | Reduces query load on the source database |
| Incrementing a view counter | Updates a key's value directly in memory | Well suited for many small updates |
| Reading a user profile Hash | Retrieves needed fields inside the Hash structure | Reduces having to process the whole object in the application |
| Using Sorted Set for leaderboards | Maintains scored ordering in RAM | Fast rank queries with good key design |
| Using Stream for event flows | Stores Stream records and metadata in memory | Must manage data growth and retention policies |

Point to remember: **in-memory is a choice about how data is served; durability is the degree to which data can be recovered after an incident**. The two properties are related but do not substitute for one another.

## 3. RDB: Point-in-Time Data Snapshots

**RDB (Redis Database snapshot)** creates a consistent snapshot of the dataset at a point in time and saves it as a binary file, commonly named `dump.rdb`. When Redis starts with the appropriate configuration, it can load that file into RAM.

Redis typically creates snapshots via a background job (`BGSAVE`). On operating systems supporting `fork`, a child process writes the snapshot while the main process continues serving requests; *copy-on-write* allows both processes to share many memory pages until modifications occur.

Configuration example:

```conf
# Illustrative example, not default values for every version
save 300 10
save 60 10000
```

These conditions mean Redis can trigger a snapshot when at least the specified number of changes occur within the given window: 10 changes in 300 seconds **or** 10,000 changes in 60 seconds. These are snapshot trigger conditions, not a promise that every write has been immediately synced to disk.

**Advantages of RDB:**

- Compact snapshot file, convenient for backups, transferring copies, and restarting with a data image.
- Less continuous disk writing compared to a log recording every change.
- Useful for restoring to saved checkpoints and environments needing I/O cost control.

**Limitations of RDB:**

- Changes occurring **after the most recent successful snapshot** can be lost if the server crashes before the next snapshot.
- Creating snapshots requires extra CPU, I/O, and memory; when data is heavily modified while `BGSAVE` runs, *copy-on-write* can increase RAM usage.
- A snapshot only captures the state at the moment it was taken, without recording individual operation history.

Example: a snapshot succeeds at **10:00**, write commands continue until **10:07**, and the server loses power at **10:08**. If using only RDB and no newer snapshot succeeded, recovery may only restore data to its **10:00** state. This is RDB's **data-loss window**.

## 4. AOF: Logging Changes for Replay

**AOF (Append Only File)** records data-modifying operations into a log on disk. Upon restart, Redis uses the information in AOF to rebuild data state. As the log grows in size, Redis can **rewrite AOF** to produce a more compact representation of the current state, reducing the amount of data that must be retained and replayed.

Configuration example:

```conf
appendonly yes
appendfsync everysec
```

Here we must distinguish between **writing commands to a buffer/OS** and **`fsync` asking the OS to flush to the storage device**. Redis supports three common policies:

| `appendfsync` | Meaning | Key Trade-Off |
| --- | --- | --- |
| `always` | Requests syncing AOF data on every relevant write | Higher I/O cost and latency; stronger protection against crashes |
| `everysec` | Syncs AOF periodically, typically roughly every second | Common balance; can still lose updates very close to crash time |
| `no` | Lets the OS decide when to sync | Performance may be better, but data-loss window is harder to predict |

The `everysec` option is often described as having a **risk of losing roughly the last second of writes on a crash**, but this is an approximation, not a guarantee of losing at most exactly one second across all failure types. `always` also does not replace reliable hardware, backups, monitoring, and recovery testing procedures.

In newer Redis versions, AOF can be managed as multiple components (such as a base file and incremental files) along with related metadata, rather than always being a single simple file. Therefore, when backing up or restoring, follow the AOF file layout of the **running Redis version** instead of assuming you can arbitrarily copy a single file.

**Advantages of AOF:**

- Can recover state closer to the time of failure compared to infrequent RDB snapshots.
- Provides clear trade-offs between write latency and data protection via `appendfsync`.
- Includes a rewrite mechanism to control log size.

**Limitations of AOF:**

- Writes to storage more frequently, generating more I/O and potentially affecting latency.
- The log can grow rapidly, especially under heavy update workloads; rewriting requires resources.
- If files or disks become corrupted, run out of space, or are misconfigured, AOF still carries risk of failing to guarantee recovery.

## 5. Comparing and Combining RDB and AOF

| Criterion | Persistence Disabled | RDB Only | AOF Only | RDB + AOF |
| --- | --- | --- | --- | --- |
| Data remaining after restart | Usually none | As of latest snapshot | Per valid AOF contents | Per prioritized recovery mechanism; usually AOF |
| Potential data loss on crash | Can lose all data in RAM | Changes after latest snapshot | Depends on `appendfsync` and crash conditions | Still depends on AOF configuration and file usability |
| Disk write overhead | Lowest | During each snapshot | Continuous per modifying operation and sync cycle | Overhead of both mechanisms |
| Convenience for data image backups | No auto-generated image | RDB is convenient | Must handle per AOF format/file set | Can use snapshots and appropriate AOF backup strategies |
| Suitable scenarios | Recomputable cache | Acceptable to roll back to snapshot point | Prioritize recovery close to crash time | Need both snapshots and update log |

**Enabling both RDB and AOF does not mean every write immediately has two safe copies**. Redis still serves data primarily from RAM, and durability levels depend on snapshot timing, fsync policy, disk state, and the specific failure.

Besides using them side by side, some versions/configurations support storing the base part of AOF in an RDB-style representation during rewrite (commonly called *RDB preamble*). This is an optimization of the AOF recovery mechanism, not a direct disk-reading database mode.

## 6. What Happens When Redis Stops or Crashes?

Consider this sequence of events:

1. At **09:00**, Redis completes a successful RDB snapshot.
2. At **09:04**, the application runs `SET order:501 pending` and Redis replies with success.
3. At **09:04:00.5**, the server loses power.
4. Redis restarts and loads data according to its persistence configuration.

The outcome depends on the enabled mode:

- **No persistence:** `order:501` cannot be reconstructed from the lost RAM; the application must reload data from another source if available.
- **RDB only:** `order:501` will not appear in the 09:00 snapshot. Without a snapshot after the write, that update is lost on recovery.
- **AOF `everysec`:** the command may or may not have been synced to disk before power loss; therefore, an `OK` response does not guarantee the update survived a power outage.
- **AOF `always`:** Redis attempts to sync more frequently at the cost of write overhead. Hardware failures, filesystem behavior, and operational conditions must still be considered.

Three concepts need to be separated:

| Concept | Question to Answer |
| --- | --- |
| **Acknowledgement** | Has Redis replied to the client's write command? |
| **Durability** | After a process/server failure, does the update remain in the recovered data? |
| **Availability** | When one Redis node fails, does the system have another node to continue serving requests? |

An acknowledged write is not necessarily `fsync`ed. Replication and failover can increase availability, but **do not automatically make every write durable**: Redis replication is normally asynchronous, so replicas may not have received the latest changes when an incident occurs.

Similarly, `MULTI`/`EXEC` transactions group commands under Redis execution semantics, but **do not automatically substitute for persistence configuration**.

## 7. How Do TTL, Eviction, Replication, and Backups Relate?

These mechanisms are easily confused with persistence:

| Mechanism | Primary Goal | Does It Replace Persistence? |
| --- | --- | --- |
| **TTL / expire** | Defines when a key expires | No. Expiration metadata can be persisted, yet keys still expire against real time |
| **Eviction** | Reclaims RAM when exceeding memory limit policies | No. Keys are removed from the dataset; persistence is not an archive to automatically retrieve evicted keys |
| **Replication** | Maintains copies on other nodes for reads/failover | No. Replication lag and deletions can propagate to replicas |
| **RDB / AOF** | Generates data for recovery after restart/crash | Redis's persistence mechanism, but does not automatically create off-node backups |
| **Independent backups** | Keeps restorable copies from another location/point in time | Complements persistence, handling user error, data corruption, or total server loss |

When using TTL, Redis stores expiration timestamps in a way that allows re-evaluation after startup. For example, if a session had 5 minutes left when the machine stopped, and the machine restarts 20 minutes later, the session has already expired; the 5 minutes are not added back just because of a restart.

When configuring `maxmemory`, Redis can reject certain commands requiring additional memory (`noeviction` policy) or evict keys under a policy such as `allkeys-lru`, `allkeys-lfu`, or `volatile-ttl`. Using eviction is generally more appropriate for caches than for business data that must be retained intact.

**Do not equate replication with backups.** If an application accidentally deletes keys or data is corrupted unexpectedly, those changes can replicate to replicas. A sound recovery plan requires backups separate from the current node, retention management, and restore drills.

## 8. Monitoring RAM and Persistence Health in Operations

A Redis instance with persistence enabled can still run out of RAM. Capacity planning must include not just total value size, but also keys, metadata, data structures, memory allocator overhead, client buffers, replication buffers, and extra memory used during snapshots/AOF rewrites.

Useful commands for inspection:

```bash
# View effective persistence configuration (subject to server permissions)
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync

# View snapshot, AOF, background save progress, recent errors...
redis-cli INFO persistence

# View RAM metrics and memory limit policies
redis-cli INFO memory
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy

# Check latest RDB save timestamp and estimate memory of a key
redis-cli LASTSAVE
redis-cli MEMORY USAGE cart:42
```

Metrics to understand:

- `used_memory`: memory managed by the Redis allocator; does not equal the total physical RAM reported by the OS for the process.
- `used_memory_rss`: resident memory size from the OS perspective; can be larger due to fragmentation and overhead.
- `rdb_last_bgsave_status` and `rdb_last_save_time`: indicate whether the most recent snapshot succeeded and when it was written.
- `aof_enabled` and `aof_last_write_status`: whether AOF is enabled and recent write status.
- `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`: whether background persistence tasks are currently running.

Do not simply check that `appendonly yes` is set and assume the system is safe. You must monitor write errors, disk fullness, background task completion times, free space, latency, and **test restoring from actual backups**.

### Illustrative Configuration Example for Recoverable Data

```conf
# redis.conf - learning example only, must be tuned for workload and resources
save 300 10
appendonly yes
appendfsync everysec

# maxmemory must be calculated from actual RAM plus headroom
maxmemory 2gb
maxmemory-policy noeviction
```

This configuration combines snapshots and AOF for recovery while prioritizing **returning errors when allocation space runs out** instead of automatically evicting keys. It does not guarantee zero data loss in every incident; `everysec` still carries a risk window. `maxmemory 2gb` is only an example and does not guarantee total process RAM usage always stays below 2 GB.

If Redis is strictly a cache for data reliably stored elsewhere, an eviction policy like `allkeys-lru` or `allkeys-lfu` may be more suitable. When Redis stores critical business data, thoroughly evaluate maximum acceptable data loss, latency, backups, and failover plans before using it as a primary data source.

## 9. Choosing Persistence Levels by Business Requirements

Selection should begin with two targets:

- **RPO (Recovery Point Objective):** how much maximum data loss can the system tolerate during an incident? A smaller RPO demands stricter persistence design and write mechanisms.
- **RTO (Recovery Time Objective):** how fast must the system recover to resume serving? Data volume, AOF/RDB loading speed, and standby infrastructure all affect RTO.

| Case | Data Loss Tolerance | Suggested Approach |
| --- | --- | --- |
| Cache of reloadable query results | High, because primary source still exists | Can disable persistence or use sparse RDB; pick appropriate eviction and TTL |
| Partially recoverable sessions or carts | Depends on user experience | Consider AOF `everysec`, along with a strategy for handling lost sessions/carts |
| Aggregated statistical counters | Depends on recomputability | Use RDB or AOF per RPO; periodically sync to durable storage if needed |
| Queues/Streams for critical tasks | Usually low | Enable suitable persistence, replicas, backups; applications need retries, idempotency, and duplicate handling |
| Monetary balances or strict ledgers | Very low or near zero | Do not treat a standalone Redis config as the sole guarantee; use a data source with transactional and durability guarantees meeting requirements |

There is no single optimal persistence configuration for every system. Writing to disk more frequently reduces the risk window at the cost of resources; sparse snapshots reduce I/O but increase potential data loss; multiple replicas improve availability without replacing independent backups.

## 10. Practice Lab and Self-Check Questions

With **Redis running in a practice environment**, you can observe keys, TTLs, and persistence metrics:

```bash
redis-cli SET lab:counter 1
redis-cli INCR lab:counter
redis-cli EXPIRE lab:counter 600
redis-cli GET lab:counter
redis-cli TTL lab:counter
redis-cli INFO persistence
redis-cli LASTSAVE
```

Next, inspect the RDB/AOF configuration and try restarting an isolated instance to observe whether the data reloads. If testing **crash** behavior, distinguish it from a normal shutdown: a controlled Redis shutdown can trigger saving data, producing different results from a power-loss incident. Never run sudden termination tests on a Redis instance serving real users.

Answer these questions yourself:

1. When Redis is writing AOF, is data automatically read from the AOF file on every `GET` command? Why or why not?
2. Why is `SET` returning `OK` insufficient to confirm that data will definitely survive a power loss?
3. In the 10:00 snapshot and 10:08 crash example, which data is at risk of loss if only RDB is used?
4. Why do a replica and an independent backup address two different categories of risk?
5. When using Redis strictly for caching, why can accepting eviction make sense, whereas for financial data it does not?

**Core takeaway:** Redis uses **RAM to deliver speed**, and **RDB/AOF to support state recovery** after incidents. Real durability is always the product of configuration, when data is flushed to storage, TTL/eviction policies, infrastructure, and backup/restore processes. Understanding this boundary is the foundation for designing safe caching, persistence, replication, and Redis operations.
