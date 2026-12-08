# AOF, fsync Policies, and Data Loss–Latency Trade-Offs in Redis

Redis is often introduced as an in-memory database. That enables low-latency operations on Strings, Hashes, Sets, Sorted Sets, and Streams, yet also raises a question: **if the Redis process, server, or power fails, how much written data survives?** Specifically, does a Java client receiving `OK` from `SET` or a new value from `INCR` mean the data is safely on disk?

**Append Only File (AOF)** is Redis's persistence mechanism that records data-modifying operations into a log sequence usable to recover state on restart. The `appendfsync` parameter controls how often Redis asks the OS to sync AOF data down to the storage device. Choosing `always`, `everysec`, or `no` is not just a config option: it is a **trade-off decision among response latency, I/O load, and the window of data at risk during a failure**.

This lesson belongs to the **Data Persistence** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its contents connect to keys/TTLs, transactions, replication, caching, Redis Cluster, Java clients, and performance observability. You will learn how AOF works, how to interpret fsync policies accurately, the role of `BGREWRITEAOF` and multi-part AOF in Redis 7+, methods to test durability, disk error handling, and designing a reproducible lab.

**Foundational takeaway:** command-level `OK`, data present in RAM, data having been `fsync`ed, data having reached a replica, and a restore-tested backup are **distinct assurance levels**.

## 1. From Writing to RAM to Recovering After Failure

Consider an API storing course view counts:

```redis
SET edu:course:42:views 100
INCR edu:course:42:views
GET edu:course:42:views
```

While Redis runs, the final result is `101`. If Redis stores data solely in RAM **without** persistence, a crash restart can wipe this state. AOF adds a path to disk:

```mermaid
flowchart TD
    A["Java client sends write command"] --> B["Redis executes, updates RAM"]
    B --> C["Writes changes into AOF"]
    C --> D["Data in OS buffer / page cache"]
    D --> E["fsync/fdatasync per policy"]
    E --> F["Storage device"]
    F --> G["Restart: reads AOF, restores state"]
```

The diagram distinguishes **the layers**; each command does not necessarily correspond to a separate physical device write. Redis and the OS buffer and batch operations, while filesystems and devices handle flushes differently.

| Checkpoint | What Is Achieved? | What Cannot Be Assumed Yet |
| --- | --- | --- |
| Redis applies command to RAM | Result available for subsequent reads | Durable on disk |
| AOF content handed to OS buffer | OS holds data pending write | Power loss won't lose that portion |
| `fsync` completes successfully | OS was asked to sync related data | Zero risk from controller, hardware, corruption, or ops mistakes |
| Replica received the change | Additional copy exists on another node | Replica fsynced or cannot lose data on failover |
| Restore-tested backup exists | Independent recovery path available | Backup contains changes occurring after capture |

Using **AOF does not replace backups**. If an application mistakenly runs `DEL`/`FLUSHDB`, AOF can record that deletion itself. Recovering state prior to an operational mistake requires separately managed backups/recovery points.

## 2. What Does AOF Record and Not Record?

Conceptually, Redis records **state-mutating operations** so it can recreate the dataset. For instance, a sequence of operations:

```redis
SET lab:aof:counter 10
INCRBY lab:aof:counter 5
HSET lab:aof:course:42 title "Redis" status published
SADD lab:aof:course:42:tags database cache
```

gives Redis enough information to recover the keys with their corresponding final results. AOF is **not** a file logging every read-only `GET`, `HGET`, or `SCAN`.

**Do not assume every byte in AOF matches the exact command typed by users.** Redis may normalize/choose how operations are recorded, and when AOF is rewritten, contents are regenerated from current state rather than keeping every historical step. For example, a counter after millions of `INCR`s can be concisely represented by its final state in a new AOF.

Important characteristics:

- AOF serves **data recovery**, not an immutable audit trail of every request.
- AOF can contain sensitive key/value content; files, backups, and volumes must be access-controlled.
- Key TTLs and expirations must be semantically preserved after restart; expired keys may be dropped on recovery per expiration time/state.
- Redis module/Redis Stack commands require module and version compatibility during recovery; do not assume an AOF file loads on every core Redis build.
- Writing to AOF and syncing AOF are **two separate operations**: `appendonly yes` alone does not state the crash loss policy.

## 3. Enabling AOF and Reading Live Configuration

Common configuration parameters in `redis.conf`:

```conf
appendonly yes
appendfsync everysec
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
aof-use-rdb-preamble yes
```

This is an **example configuration**, not the default content of every distribution. `appenddirname` and multi-part AOF appear in newer Redis versions; verify before applying to older Redis.

| Setting | Meaning |
| --- | --- |
| `appendonly yes` | Enables the AOF mechanism |
| `appendonly no` | Does not use AOF for persistence via this path |
| `appendfsync always` | Requests AOF sync very frequently, tied to each write batch |
| `appendfsync everysec` | Syncs AOF roughly every second |
| `appendfsync no` | Redis does not proactively fsync per this policy; lets the OS decide |
| `appendfilename` | Base name of the AOF set |
| `appenddirname` | Directory holding AOF files on versions supporting multi-part AOF |
| `aof-use-rdb-preamble` | Allows RDB format to represent the base AOF during rewrites |

Check the **running** instance:

```redis
PING
INFO server
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET aof-use-rdb-preamble
INFO persistence
```

**Runtime config can differ from startup files.** `CONFIG SET` changes live values for supported options; it does not automatically edit `redis.conf` or Docker/Helm parameters so changes survive restarts. `CONFIG REWRITE` also requires a valid config file and write permissions; never run it blindly in production.

If Redis is hosted on a managed cloud service, `CONFIG SET` may be forbidden or non-persistent; use the provider's configuration mechanism.

## 4. Three fsync Policies: always, everysec, no

`fsync` asks the OS to flush buffered data to storage. Redis supports three main levels:

| `appendfsync` | Principle | Strengths | Trade-Offs and Risks |
| --- | --- | --- | --- |
| **always** | Syncs AOF very frequently with write operations | Greatly shrinks window of ACKed-but-unfsynced writes on primary | Higher I/O cost and write latency; depends on device reliability |
| **everysec** | Redis schedules fsync roughly every second, typically in background | Balances throughput and latency with relatively good durability | Usually risks losing around one second of latest changes on crash, **not a hard cap** |
| **no** | Does not proactively fsync on an AOF cycle; OS decides when to flush | Reduces Redis-driven fsync overhead | Failure loss window can be wider and unpredictable |

### 4.1. `appendfsync always`

The idea is requesting AOF data be synced to disk very close to when a write finishes. If the storage device is slow or `fsync` has high latency, Redis's write path can slow substantially, increasing p95/p99 and lowering throughput.

Do not interpret `always` as "guaranteed zero data loss ever". Storage devices, firmware, controller caches, filesystems, power supplies, OS configs, and hardware failures can still break persistence expectations. This is a **stronger software policy**, not a mathematical guarantee against all failures.

### 4.2. `appendfsync everysec`

This is the common balanced choice. Redis typically executes `fsync` roughly every **1 second** in the background, so on sudden system crash, recent unsynced operations may be lost upon recovery.

**"Roughly one second" is an operational expectation under normal conditions**, not a hard-guaranteed maximum RPO. Slow devices, delayed fsyncs, heavy I/O load, OS errors, or rewrite issues can widen the loss window. Redis tracks delayed `fsync`s and may stall certain writes if a prior fsync has not finished to avoid unbounded buffering.

### 4.3. `appendfsync no`

Redis continues writing AOF content to the OS I/O path without **calling fsync on a periodic AOF policy**. Flush timing depends on the kernel, filesystem, dirty-page settings, and device. Never claim "`no` always loses exactly 30 seconds" or "`no` never loses anything because the OS handles it".

The `no` policy may suit rebuildable data tolerant of larger losses; it should **not** be the default for workflows needing strict RPO without measurements and recovery plans.

## 5. Timeline: ACK, fsync, and Power Failure

Suppose Java increments a counter at these times:

```text
Time (illustrative)
  12:00:00.100  INCR counter -> Redis returns 101
  12:00:00.450  INCR counter -> Redis returns 102
  12:00:00.900  INCR counter -> Redis returns 103
  12:00:01.000  AOF fsync completes (assumed)
  12:00:01.200  INCR counter -> Redis returns 104
  12:00:01.350  Server suddenly loses power
```

With `everysec` and the simulated fsync occurring as shown, data after the last fsync **risks** not being durable. Upon restart, the counter may revert to **103** instead of **104**, depending on which bytes actually hit persistent media.

This is a **hypothetical scenario**, not a precise fixed fsync timer for every Redis. In practice, `fsync` is not a perfect stopwatch, and the OS can proactively flush data earlier than requested.

### Three Easily Conflated Levels of "Success"

```text
Redis returned OK
    !=
Fsync completed on primary
    !=
Durably stored by replica
    !=
Recoverable backup exists outside the system
```

A successful `INCR` in RAM only answers "Did Redis process the command?", not "If power drops at the same instant, will that exact value definitely recover?"

## 6. RPO, RTO, and Policy Selection Decisions

Two critical design targets:

- **RPO (Recovery Point Objective):** amount/time window of data loss the business can tolerate after an incident.
- **RTO (Recovery Time Objective):** target duration for the system to return to service after an incident.

| Workload | Question to Ask | Suggested Direction |
| --- | --- | --- |
| Course cache rebuildable from SQL | Is losing the entire Redis cache acceptable? | AOF may be unnecessary or use lighter policy |
| Non-billing view counters | Is losing the last few views acceptable? | `everysec` may be reasonable after verification |
| In-flight job state | Does losing ~1s of commands drop/duplicate jobs? | Needs idempotency, replay, possibly higher durability |
| Balances or ledgers | Is losing one confirmed transaction acceptable? | Do not rely solely on AOF; use a transactional system with suitable guarantees |
| Mandatory immutable audit systems | Is AOF an audit history? | No; use separate event log/audit storage and backups |

**Do not decide based solely on speed.** A Redis cache for rebuildable data can set a wide RPO and prioritize latency; an order-recording system must clearly define commit flows, replayability, reconciliation, multi-node failures, and retention before making Redis the primary source.

In real software, an RPO of "roughly one second" from `everysec` **is not an SLA guaranteed by Redis**. Target RPO must be engineered and verified across the whole architecture including backups/failover.

## 7. AOF and RDB: Two Persistence Mechanisms, Two Purposes

Redis has two common persistence families:

| Criterion | AOF | RDB Snapshot |
| --- | --- | --- |
| Principle | Log of write operations/reconstructed state | Point-in-time snapshot of data |
| Risk of losing latest changes | Depends on `appendfsync` and I/O | Depends on interval between snapshots |
| Size/cost | Can grow rapidly, requires rewrite | Snapshot dataset is usually compact |
| Startup/recovery | Reads AOF, may replay incremental parts | Loads data image |
| Creation resources | Write I/O, fsync, rewrite/fork | Fork, copy-on-write, disk I/O |
| Best suited for | Shrinking recent data loss window | Backups/snapshots and image-based startup |

Redis can enable **both RDB and AOF**. When AOF is enabled and usable, Redis usually prioritizes recovering from AOF because it likely reflects fresher state than RDB.

**Do not assume enabling both means a write command was atomically committed by two mechanisms.** RDB has its own snapshot schedule; AOF has its own fsync. Maintain versioned backups stored off-node and test restores periodically.

Newer Redis versions allow an **RDB preamble inside the AOF set** during rewrites. This does not equate AOF and RDB: base data can be encoded in RDB format, with newer changes appended to incremental AOF files.

## 8. Multi-Part AOF in Redis 7+: Base, Incremental, and Manifest

Redis 7 introduced **multi-part AOF** management to optimize rewrites and file transitions.

```text
data/
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.1.base.rdb       (or .base.aof)
    appendonly.aof.1.incr.aof

Names, sequence numbers, and file counts are examples; actual files change across rewrites.
```

Components:

- **Base AOF:** represents baseline data state at rewrite time; may use RDB preamble or AOF commands.
- **Incremental AOF:** contains changes newer than the base state as writes arrive.
- **Manifest:** tracks which AOF files belong to the active set and their load order.

```mermaid
flowchart LR
    A["Redis state at rewrite"] --> B["New Base AOF"]
    C["Concurrent writes"] --> D["Incremental AOF"]
    B --> E["Valid Manifest"]
    D --> E
    E --> F["Restart: load base then incremental"]
```

**Do not** manually delete or edit an `.incr.aof` file merely because `.base.rdb` exists: the manifest and full file set work together to preserve changes. Nor should you copy only `appendonly.aof.manifest` while omitting the files it references.

Lab inspection commands:

```redis
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET aof-use-rdb-preamble
INFO persistence
```

AOF layout in older Redis versions differs (e.g., a single main AOF file). Recovery procedures must match the **actual version and format**, never guessing file combinations.

## 9. Why Is AOF Rewrite Necessary?

A key incremented 1 million times does not need 1 million `INCR` commands kept in the log forever just to recover its final value. AOF rewrite creates a **more compact** representation of the current live state.

```redis
BGREWRITEAOF
INFO persistence
```

`BGREWRITEAOF` asks Redis to perform a background rewrite (typically via a child process on platforms supporting fork). While rewrite runs, Redis keeps serving commands normally and new changes continue to be recorded via the AOF mechanism.

### How Does Rewrite Differ from Halting Writes?

1. Redis begins creating a new base AOF from existing data.
2. Writes arriving during rewrite are captured in the needed incremental files.
3. When the new base finishes and qualifies, Redis switches the active AOF set using its version's safe mechanism.
4. Obsolete files are cleaned up by Redis's AOF manager; do not delete them manually.

**Rewrite does not discard writes occurring during the rewrite.** However, it has costs: fork, copy-on-write (COW), CPU, I/O, disk bandwidth, and temporary storage space can spike.

### Auto-Rewrite by Size

Common configuration:

```conf
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

These are **common illustrative values**, not mandatory defaults. Redis considers rewriting when AOF grows by a sufficient percentage over the prior base and exceeds a minimum size threshold. Never treat these thresholds as a guarantee that AOF size will never exceed a cap.

In write-heavy environments, a failing rewrite can let AOF keep growing; monitor `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, and available disk space.

## 10. Rewrite, fsync, and no-appendfsync-on-rewrite

Rewrites generate disk load and can contend with AOF fsync for I/O. Redis provides:

```conf
no-appendfsync-on-rewrite no
```

When kept at `no`, Redis continues trying to perform normal fsyncs during rewrites, though latency may rise or fsyncs may lag on a busy disk.

When set to `yes` (on supported Redis builds), Redis can **temporarily skip normal AOF fsync calls while a background disk write like rewrite/snapshot runs** to reduce I/O contention. Major trade-off: **the crash data loss window can widen**, even when `appendfsync everysec` is chosen.

| Setting | Potential Benefit | Risk |
| --- | --- | --- |
| `no-appendfsync-on-rewrite no` | Maintains fsync policy cadence better | I/O load and latency during rewrites |
| `no-appendfsync-on-rewrite yes` | Can reduce latency from fsync/rewrite disk contention | Widens duration of un-fsynced data |

**This is not "turn on yes for free optimization".** Under strict RPO requirements, evaluate rewrite duration, disk latency, write rate, and fsync policy separately rather than benchmarking only on an idle system.

## 11. Errors Where AOF Cannot Guarantee Data

### 11.1. Out of Disk Space or Filesystem Errors

If the AOF volume fills up, turns read-only, disconnects, or throws write errors, Redis cannot persist data normally. Impact on write commands depends on error type, timing, and Redis version. Commands may be rejected or the server may hit severe issues; **never keep treating received replies as durable commitments**.

Monitor:

```redis
INFO persistence
INFO memory
INFO stats
```

Useful fields (version-dependent) include `aof_last_write_status`, `aof_last_bgrewrite_status`, `aof_delayed_fsync`, `aof_pending_bio_fsync`, `aof_current_size`, `aof_base_size`, and rewrite status. Outside Redis, monitor **volume capacity, IOPS, disk latency, filesystem errors, and OS logs**.

### 11.2. Crashes Leaving an Incomplete AOF Tail

An abrupt process or machine halt mid-AOF-write can leave an incomplete command at the **end of the file**. Redis has `aof-load-truncated` governing how truncated tails are handled at startup.

```redis
CONFIG GET aof-load-truncated
```

Where permitted by config/version, Redis can **accept and discard the incomplete tail** to start up, meaning unrecoverable tail changes are lost. Corruption **mid-file** or an invalid manifest cannot be treated like a normal truncated tail and can block Redis startup.

### 11.3. Recovering a Corrupted AOF

**Do not edit AOF files while Redis is running.** Controlled handling workflow:

1. Isolate the affected node to prevent further writes to suspect data.
2. Keep an **exact copy** of the entire AOF set and manifest for investigation.
3. Check Redis startup logs, device errors, and replica/backup state.
4. If using `redis-check-aof`, read matching version docs, inspect **the copy**, and understand repair options may **truncate data**.
5. Restore from a suitable backup/replica, verify business data correctness, then re-admit traffic.

**Do not blindly run `redis-check-aof --fix` on the sole production file.** Repairing the file resolves format errors by discarding data; it does not restore lost changes.

## 12. Redis Replication, WAIT, and WAITAOF

Replication and persistence address **different risks**:

- **Replication:** forwards changes from primary to replicas; improves availability when a node dies, though replication lag can exist.
- **AOF:** persists changes on the node's local storage per configured policy.
- **Backup:** retains an independent data copy for recovering from accidental deletion, corruption, or major outages.

`WAIT` can wait for a number of replicas to acknowledge receipt of prior operations on the connection:

```redis
WAIT 1 2000
```

This example waits up to 2,000 ms for 1 replica to acknowledge the relevant replication offset. **`WAIT` does not mean the replica fsynced AOF**, nor does it turn Redis replication into an exactly-once consensus system.

### WAITAOF: When Applications Need Explicit fsync Waiting

On Redis versions supporting `WAITAOF` (Redis 7.2+), you can wait for AOF syncing of preceding operations on the **same connection** across desired local/replica counts:

```redis
WAITAOF 1 0 2000
```

Parameters in order: **numlocal, numreplicas, timeout (ms)**. The example waits for local AOF sync with zero replicas required, up to 2,000 ms. The return value indicates **how many local/replicas actually met the requirement**; never assume timing out means the goal was reached. Check server capability, active AOF, and client support before use.

**Note:** `WAITAOF` waits for AOF sync levels, not distributed transactions or immunity against independent device failures. Nor does it replace backups. Across Redis Cluster, replicas, failovers, and connection switches, verify semantics on the actual topology.

### Durability Does Not Solve Retries/Idempotency

If Java sends `INCR` and loses network connectivity **before receiving the reply**, the command may already have executed and even fsynced. Retrying `INCR` immediately can double-increment the counter. Even `appendfsync always` does not solve this. Event/request IDs and business-layer deduplication/reconciliation are required.

## 13. Transactions, Lua, and Streams from an AOF Perspective

### MULTI/EXEC Does Not Automatically Make Writes More Durable

`MULTI/EXEC` ensures queued commands execute sequentially without other client commands interleaving when `EXEC` runs. It **does not automatically upgrade `appendfsync everysec` to `always`**. Moreover, if one command inside `EXEC` errors at runtime, Redis can still execute the others; this is not a rollback transaction.

### Lua/Functions Have Similar Limits

A Lua script enables server-side check-and-write in one step, yet does not force immediate fsync unless AOF policy demands it. If a script errors after a write operation, Redis does not automatically roll back that write either.

### Redis Streams Require Attention to RPO

`XADD`, `XACK`, and consumer group state changes are Redis mutations. If an application uses Streams as a job queue, losing recent operations on crash can drop events or alter processing state after restart. Never assume that having Stream IDs and consumer groups guarantees every entry/ACK is durably persisted.

Reliable design requires coordination:

| Layer | Question |
| --- | --- |
| Producer | Do events have immutable IDs for retry deduplication? |
| Redis persistence | Does the AOF policy fit the RPO? |
| Consumer | Is handling idempotent and `XACK` sent properly after side effects? |
| Database | Is there an outbox or transaction when writing business data? |
| Recovery | After Redis restart/replica failover, who reconciles missing events? |

A lab exercise with `XADD` succeeding does not prove a job queue survives a **crash at any instant**.

## 14. Restart: How Is AOF Loaded?

When Redis starts with AOF enabled, it reads the active AOF set (which in modern versions may comprise base, incremental, and manifest) to rebuild memory state. This requires:

- Volume and AOF files still exist at the right path.
- Read permissions and valid metadata/manifest.
- Redis version and required modules are compatible with saved formats/commands.
- Sufficient RAM/disk to rebuild data, avoiding starting under resource exhaustion.
- No corruption beyond what Redis can safely handle.

If both RDB and AOF are enabled, **AOF is prioritized on load when healthy**, as it usually contains newer changes than the snapshot.

### Is a Restart the Same as a Crash?

**No.** Stopping Redis cleanly via `SHUTDOWN` or normal termination signals gives Redis a chance to close and sync files. A `docker stop` then start lab **proves data recovers across a normal restart**, yet **does not accurately measure potential loss on sudden power failure**.

Measuring crash resilience requires a completely isolated test environment, data preservation plans, approved failure-injection models, and verification after each run. Never pull power or kill production to guess RPO.

## 15. Java Clients: Receiving OK Does Not Mean Durably Written

A simple Java Jedis snippet:

```java
import redis.clients.jedis.JedisPooled;

public class AofDurabilityDemo {
    public static void main(String[] args) {
        // Illustrative only on a lab Redis configured with AOF.
        try (JedisPooled jedis = new JedisPooled("127.0.0.1", 6379)) {
            String key = "lab:aof:java:views";
            jedis.set(key, "100");

            long newValue = jedis.incr(key);
            System.out.println("Redis acknowledged value: " + newValue); // 101

            String current = jedis.get(key);
            System.out.println("Current Redis value: " + current); // "101"
        }
    }
}
```

Jedis may require URL, TLS, auth, timeout, and pool configuration depending on version and environment. This snippet **does not verify fsync**: `newValue = 101` means Redis returned the operation reply for that call.

### When Business Logic Needs Stronger Durability Confirmation

Illustrative flow:

```text
1. Send SET/INCR/XADD on a controlled Redis connection.
2. Receive command-level success reply.
3. If server supports and policy requires, send WAITAOF on the same connection.
4. Check local/replica counts satisfied; handle timeouts separately.
5. Record business IDs and clarify retry policy on network errors.
```

**With connection pools:** do not send `WAITAOF` on an arbitrary connection different from the one that sent the write assuming it waits on your command stream. Connection-scoped commands have specific semantics; use appropriate APIs or dedicated connections and test thoroughly.

If Redis is strictly a cache, waiting for fsync is often unnecessary; if Redis holds essential state, the bigger issue is the **whole architecture** (backups, replicas, idempotency, recovery), not just adding one Java command.

## 16. Observing Latency, Disk I/O, and AOF Status

Admin commands to know:

```redis
INFO persistence
INFO stats
INFO memory
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET no-appendfsync-on-rewrite
CONFIG GET auto-aof-rewrite-percentage
CONFIG GET auto-aof-rewrite-min-size
```

Some `INFO persistence` metrics by version:

| Field | How to Read |
| --- | --- |
| `aof_enabled` | Whether AOF is currently enabled |
| `aof_rewrite_in_progress` | Whether a rewrite is currently running |
| `aof_last_bgrewrite_status` | Whether latest rewrite succeeded or failed |
| `aof_last_write_status` | Whether AOF writing reported an error |
| `aof_current_size` | Current AOF size estimated by Redis |
| `aof_base_size` | Base checkpoint for evaluating growth |
| `aof_pending_bio_fsync` | Pending background fsync jobs, if exposed by version |
| `aof_delayed_fsync` | Count of delayed fsync occurrences |
| `aof_last_cow_size` | COW memory from latest rewrite, if available |

**Do not look at only one counter.** Rising `aof_delayed_fsync` suggests I/O stalls, yet must be cross-checked against disk utilization, `iowait`, fsync duration, swap, cgroups, Redis latency, and backup jobs.

Measurements to collect:

1. Application write throughput and p50/p95/p99.
2. Frequency of slow `fsync`, write errors, rewrite failures, and disk full.
3. Rewrite duration/frequency, AOF growth during peak hours.
4. AOF size, remaining free space, volume IOPS/latency.
5. Startup/restore duration from large AOF sets.
6. Failover frequency and post-incident reconciliation scope.

`SLOWLOG` helps spot CPU-heavy Redis commands, but does not fully measure network or disk fsync outside command execution. Measuring tail latency requires OS, Redis, and Java metrics together.

## 17. Docker Lab: Configuration, fsync, and Controlled Restarts

**Practice only on a dedicated Redis.** The commands below are instructions for learners to run themselves, not pre-executed outputs. They use Docker in a POSIX/Bash-compatible shell. Never run them against production volumes, instances, or hosts.

### Step A — Initialize Volume and Redis with AOF

```bash
docker volume create redis-aof-lab-data
docker pull redis:7.4
docker run --name redis-aof-lab --rm -d -v redis-aof-lab-data:/data redis:7.4 redis-server --appendonly yes --appendfsync everysec --save ""
docker exec redis-aof-lab redis-cli PING
```

Explanation:

- `-v redis-aof-lab-data:/data` mounts a **named volume** retaining files after the container stops.
- `--rm` removes only the **container** on stop, not the named volume.
- `--appendonly yes` enables AOF.
- `--appendfsync everysec` sets the initial sync policy.
- `--save ""` disables RDB snapshot schedules for **this lab** to focus on AOF; disabling RDB in production solely to learn AOF is not recommended.
- Do not publish the Redis port to the host, reducing risk of accidental external writes.

### Step B — Confirm Policy Before Writing

```bash
docker exec redis-aof-lab redis-cli CONFIG GET appendonly
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
docker exec redis-aof-lab redis-cli INFO persistence
```

Expected: AOF enabled, `appendfsync` is `everysec`. If your image/version uses different field names than these examples, prioritize live output and matching docs.

### Step C — Write Data and Check in Redis

```bash
docker exec redis-aof-lab redis-cli SET lab:aof:course:42 "Redis"
docker exec redis-aof-lab redis-cli SET lab:aof:counter 100
docker exec redis-aof-lab redis-cli INCR lab:aof:counter
docker exec redis-aof-lab redis-cli HSET lab:aof:stats:42 completed 10 active 3
docker exec redis-aof-lab redis-cli GET lab:aof:counter
docker exec redis-aof-lab redis-cli HGETALL lab:aof:stats:42
```

Expected counter is `101`; Hash has two fields. These commands confirm **Redis RAM holds the data**, not that it has been fsynced.

### Step D — Observe AOF Files by Version

```bash
docker exec redis-aof-lab redis-cli CONFIG GET appenddirname
docker exec redis-aof-lab redis-cli CONFIG GET appendfilename
docker exec redis-aof-lab sh -c 'ls -lah /data/appendonlydir'
```

If Redis 7.4 uses default `appendonlydir`, you will see AOF files and the manifest. Do not alter or delete files while Redis runs. If the path differs per config, check `dir`, `appenddirname`, and `appendfilename` first.

### Step E — Change appendfsync in the Lab

```bash
docker exec redis-aof-lab redis-cli CONFIG SET appendfsync always
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
docker exec redis-aof-lab redis-cli INCR lab:aof:counter

docker exec redis-aof-lab redis-cli CONFIG SET appendfsync no
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
docker exec redis-aof-lab redis-cli INCR lab:aof:counter

docker exec redis-aof-lab redis-cli CONFIG SET appendfsync everysec
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
```

After this step, counter is expected to be `103` if all commands succeeded. These `CONFIG SET` changes are runtime-only **on the lab Redis**. If the container restarts, the startup parameter `everysec` takes effect; do not assume runtime values were persisted to a config file.

**Do not use a few `INCR` commands to conclude how much slower `always` is.** Proper load benchmarks measuring disk latency are needed, especially during rewrites or high concurrency.

### Step F — Test Rewrite and Track Status

```bash
docker exec redis-aof-lab redis-cli BGREWRITEAOF
docker exec redis-aof-lab redis-cli INFO persistence
docker exec redis-aof-lab sh -c 'ls -lah /data/appendonlydir'
```

`BGREWRITEAOF` starts a background task; `INFO persistence` immediately afterward may show rewrite **in progress**. Only evaluate final status once rewrite finishes and `aof_last_bgrewrite_status` succeeds; do not assume one `BGREWRITEAOF` command instantly produces a finished file.

### Step G — Clean Stop and Restart from the Same Volume

```bash
docker stop redis-aof-lab
docker run --name redis-aof-lab --rm -d -v redis-aof-lab-data:/data redis:7.4 redis-server --appendonly yes --appendfsync everysec --save ""
docker exec redis-aof-lab redis-cli GET lab:aof:counter
docker exec redis-aof-lab redis-cli GET lab:aof:course:42
docker exec redis-aof-lab redis-cli HGETALL lab:aof:stats:42
```

Expected counter `103`, course name `"Redis"`, and Hash restored. This is a **controlled restart**: do not use it to conclude data loss bounds during sudden crashes or power failures.

### Step H — Clean Up Lab Safely

```bash
docker exec redis-aof-lab redis-cli UNLINK lab:aof:course:42 lab:aof:counter lab:aof:stats:42 lab:aof:java:views
docker stop redis-aof-lab
```

**The named volume still exists** after stopping a `--rm` container. If just finishing the lab, keep the volume for inspection. Only after verifying the exact volume name **you created** and no longer needing data should you explicitly run Docker's volume removal command. Never use `FLUSHALL`/`FLUSHDB`, and never delete another application's AOF folder or volume.

## 18. Incident Analysis and Policy Selection Exercises

### Scenario A — Cache from PostgreSQL

Redis caches course objects rebuildable from the database. AOF is disabled; Redis restarts and the cache starts empty.

**Question:** is this necessarily business data loss? What must the application handle during mass cache misses?

**Hint:** the authoritative source still holds the data; cache-aside, backpressure, cache stampede limits, and warm-up plans are needed. Enabling `appendfsync always` can sacrifice latency advantages without proportionately improving business correctness.

### Scenario B — Counter Using `everysec`

Java receives `500` from `INCR`, then the primary loses power before the next fsync. After recovery, Redis returns `498`.

**Question:** why didn't the `500` reply prove fsync completed? Can you deduce the exact number of lost operations solely from `appendfsync everysec`?

**Hint:** no; the exact count depends on fsync timing, what OS/disk actually persisted, and failures. The design needs RPO, reconciliation, or event logs if the counter has business significance.

### Scenario C — Rewrite Spikes p99

`aof_delayed_fsync` rises, disk I/O saturates, and `SET` p99 degrades while `BGREWRITEAOF` runs.

**Question:** should you immediately enable `no-appendfsync-on-rewrite yes`?

**Hint:** not automatically. Measure fork/COW, IOPS, bandwidth, other loads, and free space; that option can widen the data loss window. Faster volumes, throttling rewrites/load, or adjusting architecture to fit RPO may be needed.

### Scenario D — Newly Promoted Replica Becomes Primary

The old primary just returned `OK`, and the replica has not yet received the write before failover occurs.

**Question:** does having AOF `always` on the old primary guarantee the new replica holds that change?

**Hint:** no. Primary durability and replica replication are two separate layers. You need failover/replication strategies, data acceptance criteria, and reconciliation.

### Scenario E — AOF Has a Truncated Tail

Redis fails to start due to a truncated/corrupted AOF. Someone proposes immediately running the fix tool on the sole file.

**Question:** what are the risks? What should be done first?

**Hint:** preserve the original file, inspect logs and disk health, check backups/replicas, and only attempt repairs on a planned copy. Repair tools may truncate data and cannot recreate lost changes.

## 19. Troubleshooting and Deployment Checklist

| Symptom | What to Check | Do Not Jump to Conclusions |
| --- | --- | --- |
| Redis restarts, keys disappear | Is AOF/RDB enabled, does volume persist | "`SET OK` definitely meant AOF existed" |
| `appendonly yes` yet last changes lost | Fsync policy, crash timing, disk | "AOF does not work" |
| Write p99 rises under `always` | Fsync latency, IOPS, TLS/network, command load | "Redis is always slow at Strings/Hashes" |
| `aof_delayed_fsync` rises | Busy disk, slow background fsync, rewrite | "RPO is still guaranteed to be 1 second" |
| AOF grows too fast | Rewrites skipped/failing, write rate, thresholds | "AOF always stays small automatically" |
| `BGREWRITEAOF` fails | Logs, fork/COW, RAM, free disk, permissions | "Just keep calling rewrite repeatedly" |
| No single `appendonly.aof` file found | Redis 7 multi-part AOF, manifest | "There is no AOF" |
| Replicas exist yet transaction lost on failover | Replication lag, failover policy, replica fsync | "`WAIT` guarantees fsync" |
| AOF backup fails to load | Missing files/manifest, version/modules, corruption | "Just copying one `.aof` file is enough" |
| Java times out on `INCR` | Uncertain whether side effect ran | "Immediate retry is definitely safe" |
| Disk full or read-only | AOF write, fsync, filesystem errors | "New data is still durable" |

**Pre-production checklist:**

1. Define RPO/RTO per key category and authoritative data source.
2. Select `appendonly` and `appendfsync` based on business risk, not solely throughput benchmarks.
3. Verify live `CONFIG GET` and `INFO persistence` after deployment/restart.
4. Ensure AOF volumes persist outside container/process lifecycles with spare capacity.
5. Monitor `aof_last_write_status`, rewrites, fsync delays, free disk, and p95/p99 latency.
6. Budget copy-on-write overhead, temporary disk space, and rewrite duration during peak hours.
7. Evaluate `no-appendfsync-on-rewrite` separately before changing it.
8. Configure appropriate replicas/failover, **never** treating replicas as backups or AOF as multi-node transactions.
9. If needed, verify `WAITAOF` support and command ordering on the **same connection**.
10. Keep independent backups with proper encryption/access controls and **perform real restore tests**.
11. Audit retry/idempotency strategies when clients lose responses.
12. Maintain runbooks to recover corrupted AOF/manifests without destroying evidence/original data.

## 20. Self-Check Questions

1. What risk does AOF address when Redis stores most data in RAM?
2. Distinguish data in RAM, written to page cache, fsynced, and backed up.
3. Why does `SET key value` returning `OK` not prove data survives a power failure?
4. How do `appendfsync always`, `everysec`, and `no` differ in sync behavior and latency cost?
5. Why can't `everysec` guarantee a hard maximum RPO of exactly one second in all scenarios?
6. With `no-appendfsync-on-rewrite yes`, what is the primary trade-off?
7. Does AOF rewrite delete historical commands so Redis "forgets" the final value? How does Redis 7 handle base/incremental/manifest?
8. Why must you not copy only a `.base.rdb` file while dropping incremental AOFs and the manifest?
9. How does AOF differ from RDB snapshots in writing, cost, and recovery?
10. Why can't a clean `docker stop` restart serve as proof of resilience against power loss?
11. How does `WAIT` differ from `WAITAOF`? Does either command guarantee an offsite backup exists?
12. Why can retrying an `INCR` after timeout still double-increment a counter even if it was fsynced?
13. Rising `aof_delayed_fsync` during rewrite signals you to inspect which OS/disk metrics?
14. When AOF is truncated at the tail, why shouldn't the first step be repairing the sole file directly?
15. When Redis is a cache rebuildable from PostgreSQL, how should you weigh AOF against cache stampedes?
16. If Redis holds Streams for jobs with external side effects, does persistence replace idempotency and reconciliation?

**Key takeaway:** **AOF records data changes so Redis can recover after restarts**; `appendfsync` governs how frequently AOF syncs to disk, directly shaping the **write latency vs. data loss window trade-off**. `always` favors durability at high I/O cost; `everysec` is the common balance yet **does not guarantee losing at most one second**; `no` leans heavily on the OS. Redis 7+ uses **multi-part AOF** with base, incremental, and manifest files; `BGREWRITEAOF` compacts state while incurring fork/COW/disk load. Distinguish **ACK, fsync, replication, backup, and business correctness**, monitor I/O errors, test restores, and never blindly retry side-effecting commands after timeouts.

### Official References

- [Redis persistence — AOF, RDB, and rewrites](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [BGREWRITEAOF — rewrite AOF in the background](https://redis.io/docs/latest/commands/bgrewriteaof/).
- [CONFIG GET — inspect live Redis configuration](https://redis.io/docs/latest/commands/config-get/).
- [INFO — persistence metrics and monitoring](https://redis.io/docs/latest/commands/info/).
- [WAITAOF — wait for fsync in supported versions](https://redis.io/docs/latest/commands/waitaof/).
- [WAIT — replication acknowledgement, not synonymous with fsync](https://redis.io/docs/latest/commands/wait/).
