# Write Acknowledgments, Replication, and Data-Loss Risks in Failure Scenarios

A `SET progress:u42:l17 COMPLETED` command returning `OK` confirms only that Redis processed the command per the semantics of the current connection and configuration; **it does not automatically prove** the data reached every replica, was `fsync`ed to disk, or will survive a failover. If the primary fails immediately after replying, a replica promoted to new primary may **not contain** the update the API just reported as successful. For operations such as awarding reward points or recording lesson completion, the difference between "received ACK" and "durably protected" can determine business correctness.

This lesson belongs to the **Redis Storage** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Within the scope of Java applications accessing NoSQL stores (MongoDB, Redis, Cassandra, Neo4j), this lesson dives into **Redis write acknowledgments, replication, persistence, failover, and data-loss risks**, while showing how to use Lettuce, retry boundaries, and operational safeguards. Redis mechanisms such as `WAIT`, `WAITAOF`, Redis Sentinel, and Redis Cluster each have specific scopes; they should not be treated as a universal transaction or an equivalent durability guarantee across every database engine.

## 1. Identify Which Layer a "Successful Write" Succeeded At

In a distributed system, these milestones are not identical:

| Milestone | What actually happened | What **cannot** be inferred automatically |
| --- | --- | --- |
| Java writes command to socket | Client prepared/put the request onto the wire | Whether Redis received or executed it |
| Primary processes `SET` and returns `OK` | Operation accepted/executed on primary per command semantics | Whether replicas received it, AOF `fsync`ed, or data survives failover |
| One or more replicas acknowledge offset | Those replicas processed the replication stream up to the requested point | That all replicas updated or data is durable on disk |
| AOF record confirmed synced to disk within supported scope | Reached a specific storage durability milestone | Zero possibility of data loss across all hardware/restore failures |
| Data found after primary switch/restart | That specific recovery path preserved the update | That the configuration will protect every future write |

A single write can also touch multiple **business data units**: updating a Redis score, creating a MongoDB event record, writing a Cassandra feed, and updating a Neo4j graph. **A Redis ACK does not mean other data stores have committed.**

### 1.1. Four Often-Confused Concepts

- **Acknowledgment:** the caller receives a signal that an operation completed under the requested policy.
- **Replication:** changes are transmitted and applied to replicas to support availability, reads, or failover.
- **Persistence:** data is kept in a form recoverable after process shutdown, depending on RDB/AOF settings and disk infrastructure.
- **Durability:** the ability to preserve an acknowledged change across defined failure types.

**Having replication without persistence** can lose data if all nodes lose power. **Having persistence on one primary** can still lose an ACKed write if the disk fails before the record is safely persisted or if failover elects a lagging replica. Define the **failure model** rather than broadly claiming "Redis has backups so it's safe."

## 2. Timeline: A Write Can Vanish After Returning `OK`

Suppose Redis has primary `P` and two replicas `R1`, `R2`. At the start of the session, key `progress:u42:l17` holds `IN_PROGRESS` on all three nodes.

```mermaid
sequenceDiagram
    participant J as Java API
    participant P as Redis primary P
    participant R1 as Replica R1
    participant R2 as Replica R2
    J->>P: SET progress:u42:l17 COMPLETED
    P-->>J: OK
    Note over P,R2: ACK arrives before all replicas catch up
    P-->>R1: Replication: new SET
    Note over R2: R2 still holds IN_PROGRESS
    Note over P: P disconnects / fails
    Note over R2: R2 is promoted as new primary (possible scenario)
    J->>R2: GET progress:u42:l17
    R2-->>J: IN_PROGRESS
```

This is **an illustrative incident timeline**, not a claim that Sentinel/Cluster always chooses replica `R2`. The key point: **Redis replication is normally asynchronous**. Once the primary executes a command, replicas still need to receive and apply the change. If the primary fails before that write point is sufficiently protected by policy, an update Java received `OK` for may be absent on the new primary.

When Redis is a **reconstructible cache** backed by canonical MongoDB, the system can re-read and repopulate the cache. Yet if Redis is the **sole place** holding reward points or transaction outcomes, the exact same incident can cause business data loss.

### 2.1. Do Not Conflate Three Distinct Situations

1. **Temporary stale read:** the primary still holds the change while a replica lags; reading the replica can return old state before eventually reflecting the new state.
2. **Lost write after failover:** the new primary lacks the change ACKed on the old primary; without another source, the data may disappear from cluster state.
3. **Recovery from an old snapshot:** recent writes were not included in the restored RDB/AOF point; even without an immediate failover after writing, a restart can drop the latest updates.

These three phenomena have **different causes and mitigations**. Simply routing reads to the primary does not recover data already lost during a failover.

## 3. Redis Topology Determines Fault Tolerance, Not Durability Automatically

| Deployment Type | Model | Durability Notes |
| --- | --- | --- |
| Standalone Redis | Single server handling reads/writes | No replica for automatic failover; depends on RDB/AOF/backups for recovery |
| Primary + replica without auto-failover | One primary takes writes, replicas follow replication stream | Replicas can lag; requires promotion/ops procedures if primary is lost |
| Redis Sentinel | Monitors and coordinates failover for primary–replica | Electing a new primary **does not** prove every prior write replicated fully |
| Redis Cluster | Partitions keyspace into hash slots, each primary/replica group owns a slice | Each hash slot has its own replication/failover boundary; protecting one slot does not automatically protect others |

Redis Cluster is **sharding combined with replication**; Redis Sentinel primarily handles fault detection and failover in a primary–replica setup. Neither turns Redis into a quorum-consensus data store for normal commands.

In Redis Cluster, `SET user:{u42}:profile ...` routes to the primary owning that key's slot. A `WAIT` command or sync operation must go on the **matching connection and primary involved in that write**, never to an arbitrary node expecting every slot to be protected. Client Cluster configuration, per-node connections, and redirect/routing handling must be examined carefully during design.

### 3.1. Primary and Replica Can Observe Different Data

Many clients read from the primary by default, though an application may deliberately read from replicas to offload traffic and tolerate some lag. In Redis Cluster, replica reads depend on how the client configures `READONLY`/read preferences and routing. When reading from a replica:

- Reads can be older than the primary.
- After failover, the same key may be served by a new primary with different state.
- TTL/eviction and cache updates from flows outside Redis add more divergence sources beyond replication lag.

**Never conclude "Redis `GET` is always stale"**: if Java reads the primary that applied the write under normal conditions, it typically sees the primary's current state. The issue is **guarantees across replicas, failovers, and crashes**, not that every `GET` inherently returns wrong data.

## 4. RDB Snapshot: Capturing State at a Point in Time

Redis can persist **RDB snapshots**: a representation of data at snapshot time written to disk for recovery. Snapshots are typically triggered by `save` configuration or operational tasks.

```conf
# Illustrative snapshot config based on change count and elapsed time.
# Verify syntax, defaults, and deployment policy against your Redis version.
save 900 1
save 300 10
save 60 10000
```

If Redis creates a snapshot at `T0`, receives 1,000 more `SET` operations before `T1`, and then the process/host loses power before the next snapshot completes, changes after the snapshot may not recover under **RDB alone**.

```text
T0: RDB snapshot completed, balance=100
T1: SET balance 120 -> OK
T2: SET balance 140 -> OK
T3: host fails and only T0 RDB remains
T4: Redis restarts from RDB -> balance=100
```

**RDB is a snapshot strategy, not per-command durable logging.** Snapshot frequency shapes the potential loss window; snapshots also incur CPU, copy-on-write memory, and I/O costs depending on size/load.

### 4.1. `BGSAVE` and `LASTSAVE` Do Not Replace Per-Request Durability Checks

```redis
BGSAVE
LASTSAVE
INFO persistence
```

`BGSAVE` requests a background snapshot when accepted; it does not mean updates occurring *after* the snapshot started will appear in that snapshot. `LASTSAVE` reports when the last snapshot finished, not whether the `SET` you just sent made it to the file.

Normal Java applications **should not call `BGSAVE` on every HTTP request** trying to manufacture durability. That raises operational cost without replacing an intentionally designed persistence and write-acknowledgment policy.

### 4.2. Snapshots and Backups Are Two Different Layers

An RDB file used for restarts does not protect against total disk loss, accidental deletion, or infrastructure-zone outages. Independent backups require off-host storage, schedules, encryption, retention, restore drills, and access controls. Likewise, an old backup containing deleted records can "resurrect" data unless restores replay deletion events per policy.

## 5. AOF: Operation Log and Disk Sync Policies

**Append Only File (AOF)** logs state-changing commands so Redis can recover by replaying them. AOF typically narrows the potential data-loss window compared to periodic snapshots alone, yet **protection depends on `appendfsync`** and storage infrastructure quality.

Example config:

```conf
appendonly yes
appendfsync everysec
```

Important modes:

| `appendfsync` | How disk sync works | Consequences to understand |
| --- | --- | --- |
| `always` | Requests durable sync very frequently, typically per write operation | Shrinks crash loss window at the cost of higher latency/I/O |
| `everysec` | Typically syncs roughly once per second | Can lose recent changes after a crash; "1 second" is an approximation, not an absolute SLA |
| `no` | Lets the operating system/I/O layer decide when to sync | Loss window can be larger depending on environment |

**Note:** `SET` returning `OK` does not mean the operation was durably `fsync`ed under AOF policy, especially with `everysec` or `no`. `appendonly yes` does not mean "never lose an ACKed command."

AOF also requires **rewrites** to keep the log from growing indefinitely. AOF file mechanisms, background snapshots, and rewrites evolve across Redis versions (such as multi-part AOF in modern versions). Never design backup/restore plans assuming there is always **only one `appendonly.aof` file**.

### 5.1. AOF and RDB Can Coexist

Redis can configure both RDB snapshots and AOF. On restart, Redis normally prioritizes AOF data if AOF is enabled and usable, since it generally reflects newer history than a snapshot; exact recovery depends on version and file state.

**Never treat "enabling both" as an absolute guarantee.** Verify actual config, disk capacity, AOF write status, error/file-repair handling, and off-node backups. If a disk fills up or fsync fails, writes and recoverability can degrade even while clients still see some responses.

### 5.2. Does AOF `always` Replace Replication?

No. It raises durability on **the node holding the AOF**, yet a single node remains a single point of failure for hardware/disks/zones. Conversely, multiple in-memory replicas without durable files do not substitute for AOF or backups. Both axes must be evaluated independently.

## 6. `WAIT`: Waits for Replica Offsets, Not Every Durable Disk

Redis provides `WAIT numreplicas timeout` so a client can wait for a number of replicas to acknowledge the write stream up to the point covering **prior writes on that same client connection**.

```redis
SET progress:u42:l17 "COMPLETED"
WAIT 1 1000
```

- `WAIT 1 1000` waits at most around **1,000 ms** for at least **one replica** to confirm processing the replication stream up to the corresponding offset.
- **The return value is the count of acknowledging replicas** when returning. If 0 replicas respond within timeout, the command can return `0`; **it does not throw an error by default**.
- If two replicas exist and one acknowledges, `WAIT 1 ...` can return `1` and finish. That says nothing about whether the second replica received the data.
- Must be sent on **the same connection** as the relevant writes and to the right primary. Calling `WAIT` from another connection does not automatically cover writes from the earlier connection.
- In non-blocking contexts (such as inside an executing transaction/script), wait behavior differs; never place `WAIT` inside `MULTI/EXEC` or a Lua script assuming it blocks like a top-level command.

```mermaid
sequenceDiagram
    participant J as Java client, same connection
    participant P as Redis primary
    participant R as Redis replica
    J->>P: SET key newValue
    P-->>J: OK
    P-->>R: Replication stream to offset X
    J->>P: WAIT 1 1000
    R-->>P: ACK offset ≥ X
    P-->>J: 1 replica ACKed
```

**`WAIT` improves observability of replication confidence, yet does not turn Redis into a strongly consistent or quorum-consensus system for every write.** A replica acknowledging an offset may not have `fsync`ed yet; failover may elect a different lagging replica depending on state and election logic. Also, if Java times out on `WAIT` itself, it cannot assume the preceding `SET` failed.

### 6.1. Why Should `WAIT` Results Never Be Ignored?

```text
SET ... -> OK
WAIT 2 1000 -> 1
```

If the application requires at least two replicas to acknowledge, returning `1` means **the required target was not met**, even though the primary wrote and one replica ACKed. Never convert that result into "nothing was written" and resend a non-idempotent `INCR`. Treat the operation as applied on the primary but **short of the desired replication confirmation**, and report or reconcile per business contract.

When using `WAIT` regularly on the request path, budget `WAIT` latency into the API deadline. If the requested replica count exceeds available replicas, every request can block until timeout, driving in-flight and pool pressure.

## 7. `WAITAOF`: Waiting for AOF Sync Confirmation Within Supported Scope

In Redis versions supporting **`WAITAOF` (Redis 7.2 and later)**, clients can request waiting for AOF synchronization of prior writes under local server and replica conditions. This differs from `WAIT` because the criterion targets **AOF fsync**, not just processed replication offsets.

Syntax:

```redis
WAITAOF numlocal numreplicas timeout
```

Illustrative example **when AOF is enabled, properly configured, and the command is supported**:

```redis
SET progress:u42:l17 "COMPLETED"
WAITAOF 1 1 1000
```

Idea: wait for local primary AOF to satisfy `numlocal=1` and at least one replica to satisfy `numreplicas=1`, up to roughly 1,000 ms. The response reports **counts of local/replicas satisfied**; the client must inspect both counts rather than just checking for a non-error reply.

**Important limits:**

- `WAITAOF` requires matching server versions, persistence modes, and deployment setups; do not assume every Redis/managed service or client library supports it.
- It does not replace backups, disk-failure handling, restore testing, or consensus-based failover.
- Achieving AOF ACKs on some nodes does not guarantee the replica promoted later in every failure timeline will be one of those nodes.
- If the command times out or returns fewer confirmations than desired, **the preceding `SET` does not automatically roll back**.
- In Redis Cluster, operations still tie to the exact key slot/primary and connection; never treat `WAITAOF` on one node as protecting the entire cluster.
- Never issue it in a context disallowing blocking waits and assume confirmation succeeded.

**Brief comparison:** `WAIT` asks "how many replicas ACKed the replication offset?", while `WAITAOF` asks "how many local/replicas met the requested AOF fsync milestone?" Both can raise durability in specific cases, yet **neither** gives Redis distributed transactions or zero data loss across all failures.

## 8. `min-replicas-to-write`: Availability Guardrail, Not Per-Write Confirmation

Redis provides two settings commonly paired together:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Meaning: the primary can reject writes when fewer than the configured number of replicas are seen as **online and lagging no more than the threshold** per its checks. This example wants at least one eligible replica within the configured lag bound.

However, **do not interpret this as**:

- "Every `SET` returns `OK` only once a replica receives that command."
- "All writes are `fsync`ed on replicas."
- "Setting `min-replicas-to-write 1` guarantees failover never loses an ACKed write."

This setting relies on replica state observed by the primary at relevant check intervals; it limits accepting writes when replication appears unhealthy, **not per-write synchronous acknowledgment**. Checking a write's replication offset uses `WAIT`; checking AOF fsync within supported scope uses `WAITAOF`.

Trade-off: when replicas drop or networks partition, writes may be rejected to avoid accepting data under unsafe conditions. Thus **raising safety guardrails can lower write availability**. Never set thresholds without accounting for replica counts, failover, geo-latency, and API SLOs.

## 9. Matrix of Data-Loss Scenarios and Uncertain Write Outcomes

No single "Redis HA" label covers every failure. Evaluate by **persistence config, replication, and fault type**.

| Failure | RDB-only | AOF `everysec` | Replication / HA | What Java Must Remember |
| --- | --- | --- | --- | --- |
| Redis process crashes and restarts on same disk | Can lose changes after latest snapshot | Can lose recent un-fsynced updates | Replicas may hold newer or older data depending on events | `OK` before crash does not prove the write sits in recovered data |
| Sudden power loss | Loss window per snapshot schedule | Recent window depends on fsync/disk | If replicas also lose power without persistence, data can be lost | Never promise zero loss purely from multiple RAM replicas |
| Primary fails before replicating new write | Isolated primary may keep old snapshot | Isolated primary may have newer AOF if disk intact | Promoted replica may lack ACKed writes | `WAIT` observes ACKs but is not an absolute guarantee |
| Slow replica while primary stays up | Primary still reads fresh values | Primary still reads fresh values | Replica reads may be stale | Distinguish stale reads from lost writes |
| Network partition between primary and replicas | Node persistence stays independent | Node persistence stays independent | Failover can occur and drop unpropagated writes on convergence | Never infer from an ACK on one side that the healed cluster preserves it |
| AOF write/fsync failure or full disk | RDB may remain usable if independent and valid | AOF recovery and continued writes at risk | Healthy replicas do not auto-fix local disk errors | Monitor persistence errors; fail closed for source-of-truth data |
| Old snapshot/backup restored | Sees data as of snapshot point | Depends on captured AOF/backup package | Live cluster replicas do not rewrite backup history | Reconcile/replay from canonical source and deletion markers |
| Client timeout after `INCR` | Command may have run | Command may have run | Unclear how far replication progressed | Never blindly retry `INCR`; use idempotency and reconciliation |

Read this matrix as **possible outcomes**, not claims that RDB/AOF always lose data. Real assessment requires identifying which node failed, whether hosts rebooted or lost disks, whether persistence was active, which replicas received the write, how the new primary was elected, and where the authoritative source resides.

### 9.1. A Successful Failover Can Still Lose Data

A system that auto-elects a new primary and resumes traffic **has restored availability**. Yet if the new primary lacks the latest updates, the system may serve **stale state**. This is the distinction between:

- **RTO (Recovery Time Objective):** time required to restore service.
- **RPO (Recovery Point Objective):** data loss acceptable prior to the incident.

A setup with low RTO does not automatically achieve RPO = 0. For learning progress or critical counters, determine whether lost writes are business-acceptable and how to rebuild from canonical sources.

## 10. Reading `INFO replication` and `INFO persistence` During Investigation

Redis offers direct inspection commands:

```redis
INFO replication
INFO persistence
ROLE
INFO memory
```

Watch fields/signals depending on role and version:

| Signal | Investigation Clue | Limit |
| --- | --- | --- |
| `role` / `ROLE` | Is this node primary or replica? | Does not say whether a just-ACKed write is durable |
| `connected_slaves` / connected replica list | How many replicas are connected? | Connected does not mean caught up to latest offset |
| `master_repl_offset`, `slave_repl_offset` (or equivalents) | Replication position gap between primary and replica | Offset gap does not directly equal seconds of staleness or disk durability |
| `master_link_status` | Is the replica still linked to upstream? | Link "up" does not guarantee fully caught up |
| `master_last_io_seconds_ago` | Has the replica exchanged I/O with upstream recently? | Not a per-write confirmation |
| `aof_enabled`, `aof_last_write_status` | Is AOF enabled and are recent AOF writes error-free? | Does not prove every command was fsynced |
| `aof_pending_bio_fsync` and related fsync metrics | Are background fsync tasks queued/running? | Examine version-specific semantics |
| `rdb_last_bgsave_status` / `rdb_last_save_time` | When did the last snapshot finish successfully? | Snapshot may predate recent ACKed writes |
| `used_memory`, `maxmemory`, `mem_fragmentation_ratio` | Is RAM overloaded or fragmented? | Does not replace tracking evicted keys |

**Never monitor only `PING`.** Redis can reply `PONG` while replicas lag badly, AOF fails, disks fill up, client queues back up, or stale data is served. In particular, "connected" status and low read latency do not prove crash recoverability.

### 10.1. Replication Backlog and Full Synchronization

Redis maintains a replication backlog supporting **partial resynchronization** when a replica disconnects briefly and enough history remains. If a replica falls too far behind or the backlog overflows, it may trigger **full resynchronization**, transferring a large dataset snapshot and applying updates generated during sync.

Consequences:

- Full sync consumes network, CPU, memory, and I/O.
- Replicas may not yet serve up-to-date reads.
- Systems with large keys or high write rates need properly sized backlogs and recovery time budgets.
- Never treat "reconnected" as proof a replica caught up.

Write throughput limits and failover plans must be sized alongside dataset volume, network links, replica counts, and geographic placement.

## 11. Java with Lettuce: Distinguishing `SET` and `WAIT`

**Lettuce** is a popular Java Redis client supporting sync, async, and reactive APIs. The example below uses the sync API on a **standalone primary + replica** topology, not cluster routing. `RedisClient` is created/reused at the infrastructure layer; `StatefulRedisConnection` isolates the command sequence on a single connection.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisWriteExample {
    public static void writeAndCheckReplica(RedisClient redisClient) {
        // URI/client config must point to the replication group's primary.
        try (StatefulRedisConnection<String, String> connection =
                 redisClient.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String key = "progress:u42:l17";
            String status = commands.set(key, "COMPLETED");

            if (!"OK".equals(status)) {
                throw new IllegalStateException(
                    "Primary did not acknowledge SET");
            }

            // Same connection, immediately after SET.
            long acknowledged =
                commands.waitForReplication(1, 1000);

            if (acknowledged < 1) {
                // SET may have executed, but fewer than 1 replica ACKed.
                // Do not treat as rollback or blindly resend
                // non-idempotent writes.
                throw new ReplicationNotConfirmedException(
                    "Replication acknowledgment below required level");
            }
        }
    }

    static final class ReplicationNotConfirmedException
            extends RuntimeException {
        ReplicationNotConfirmedException(String message) {
            super(message);
        }
    }
}
```

**Contract of the example:**

- `waitForReplication` is Lettuce's API for Redis `WAIT` in supported Lettuce versions; match your real driver version and connection config.
- Use **the same connection** so `WAIT` observes the prior writes; never issue `SET` on pooled connection A and `WAIT` on connection B assuming they belong to the same sequence.
- The connection here is used **sequentially**, not shared across threads/requests that could interleave commands between `SET → WAIT`. In Redis Cluster, route to the exact slot primary and manage node connections accordingly.
- An external timeout on `WAIT` or fewer replicas acknowledging than requested does not mean `SET` failed. The example throws so the service layer knows **the replication confirmation target was missed**, not as a license to blindly retry writes.
- The driver maintains its own timeouts, reconnects, and command queues; coordinate them with HTTP deadlines and bulkheads rather than relying solely on Redis's `1000` parameter.
- If survival across disk crashes is required, `WAIT` is **not enough**; evaluate AOF/`WAITAOF` and backups, or select a more durable canonical datastore.

### 11.1. Why Does This Code Not Guarantee "Durably Persisted"?

Even when `acknowledged == 1`, that replica may have applied the command only in memory. Whether it was written to AOF or disk depends on **persistence settings and separate confirmations**, not `WAIT`'s return value. Furthermore, with multiple replicas, the replica promoted during failover is not guaranteed to be the exact replica that ACKed this write under all circumstances.

## 12. Retries After Timeout and Idempotency: Avoiding Duplicate Writes

Even seemingly simple Redis commands carry side effects:

| Command | If Java resends it as a new request | Safety |
| --- | --- | --- |
| `SET key "COMPLETED"` | Usually yields the same final value on the same key | Can still reset TTL, emit logs/events, or overwrite newer concurrent state |
| `INCR score:u42` | Can increment a second time | **Not idempotent** |
| `LPUSH queue event` | Can push a duplicate element | **Not idempotent** |
| `SADD set member` | Adding the same member normally avoids duplicates | Set state is relatively idempotent, though external side effects still need handling |
| `SET key value NX` | Resend may find "key already exists" | Cannot tell whether your prior request or someone else created it without an operation ID |
| `XADD stream * ...` | Generates a new message ID every call | Retries can produce duplicate events |
| Lua script incrementing + marker in same slot | Can deduplicate by operation ID within one execution | Marker can still be lost if Redis loses data; requires retention and source-of-truth |

A client disconnected **after Redis executed the command** can experience a timeout. Creating a fresh command solely from that exception cannot assume the first attempt did not happen—even when Redis looks healthy after reconnecting.

### 12.1. Lua Pattern Checking Operation ID Before Incrementing a Counter

Suppose temporary scores live in Redis and each event carries a stable `operationId`. A Lua script can perform **read marker → increment score → write marker** in one server execution:

```lua
-- KEYS[1] = "score:{u42}:total"
-- KEYS[2] = "score:{u42}:op:op-900"
-- ARGV[1] = integer delta, e.g. "10"
-- ARGV[2] = marker TTL in seconds, e.g. "86400"
local delta = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not delta or delta <= 0 or math.floor(delta) ~= delta
   or not ttl or ttl <= 0 or math.floor(ttl) ~= ttl then
    return redis.error_reply('invalid delta or ttl')
end

local previous = redis.call('GET', KEYS[2])
if previous then
    return {0, tonumber(previous)} -- operation already applied
end

local newTotal = redis.call('INCRBY', KEYS[1], delta)
redis.call('SET', KEYS[2], tostring(newTotal), 'EX', ttl)
return {1, newTotal}
```

Both keys share **the `{u42}` hash tag** so they land in one hash slot under Redis Cluster. The script resolves **concurrent contention** on those keys within an eligible Redis instance/slot, yet note:

- Reuse the exact same `operationId` and payload on retry. If the same ID arrives with a different delta, this basic script **does not yet check a payload hash**; production code should verify and reject mismatched payloads.
- `ttl` must outlive the window during which requests/events can replay; after expiration, old operations could apply again.
- Script execution does not imply changes were `fsync`ed or durably replicated; **both marker and counter can be lost** if Redis loses data.
- Redis scripts run atomically relative to other commands yet **lack general rollback** if a trailing command errors after prior side effects. Validate preconditions and types before mutating state.
- If scores represent monetary/entitlement value, never rely on volatile Redis and TTL markers as the sole ledger. Maintain a durable event/ledger at a canonical source.

### 12.2. Redis `MULTI/EXEC` Does Not Eliminate Lost-Write Risk

```redis
MULTI
INCR score:u42
SET event:op-900 applied
EXEC
```

`MULTI/EXEC` queues commands for sequential server execution per Redis semantics, preventing other client commands from interleaving mid-group on that instance. However:

- One command failing at `EXEC` runtime does not roll back earlier commands that succeeded.
- The command group may still lack full replication/fsync before a crash.
- Retrying `EXEC` as a new operation can double-increment without idempotency.
- In Redis Cluster, multi-key transactions must obey slot constraints.

**Group execution atomicity** and **durability across failover** are independent requirements.

## 13. TTL, Eviction, and Deletion: Missing Data Does Not Necessarily Mean Replication Failed

Redis is frequently used as a TTL cache. Thus, a missing key can be **intended behavior**:

```redis
SET cache:profile:u42 "{...}" EX 600
TTL cache:profile:u42
EXISTS cache:profile:u42
```

After 600 seconds, the key qualifies for expiration. Redis can also **evict** keys under `maxmemory` and `maxmemory-policy` if configured. This differs completely from losing a write during primary failover.

| Reason a key disappeared | Signal | Should it count as data loss? |
| --- | --- | --- |
| TTL expired | Expiration set by policy | Usually legitimate cache expiration; check if data is rebuildable |
| Evicted under memory pressure | `evicted_keys` rising; memory near `maxmemory` | Normal for caches; dangerous if keys hold canonical data |
| `DEL` or `UNLINK` | Application/job deleted explicitly | Inspect command issuer and audit logs |
| Failover to lagging replica | Primary changed and replication position was not preserved | Can be a genuine lost write |
| Restart from stale snapshot/AOF | Post-checkpoint writes missing | Can be a durability loss |
| Cache invalidation / lagging read model | Source is newer or cache was purged | Distinguish app sync bugs from Redis failures |

For critical data, **`noeviction`** rejects memory-growing writes at the limit instead of evicting keys under cache policies. Yet it **does not solve** replication lag or persistence loss; capacity headroom, OOM handling, and recovery remain required.

### 13.1. Restoring from Backup Can Resurrect Deleted Data

Suppose `profile:u42` was deleted at user request, yet an older snapshot still contains it. Restoring that snapshot can bring the old key back unless a **deletion event log/business tombstone** replays before traffic resumes. RDB/AOF protect state as of specific points in time, not system-wide privacy/erasure policies.

## 14. Redis as Cache vs. Source of Truth: Architecture Completely Changes Risk

| Use Case | Typical Redis Role | If Redis Loses Recent Data | Design to Consider |
| --- | --- | --- | --- |
| Learner profile cache | TTL read model | Cache miss, reloadable | Canonical MongoDB, TTL/invalidation, stampede control |
| Login sessions | Can be stateful session store | Users may get logged out; security risks vary by mechanism | Session policy, TTL, persistence/failover, revocation |
| Display leaderboard | Sorted Set read model | Displayed scores lag or reset | Rebuild from canonical events/ledger with checkpoints |
| Rate limiting | Time-window counter | Quotas may reset after failover | Accept tolerance or require stronger enforcement? |
| Temporary queue | List/Stream | Unpersisted messages may drop; replay semantics vary | Specify ACK, consumer groups, persistence, dedupe, backups |
| Business-valued reward points | High risk if sole canonical source | Lost points or double-awards on retries | Durable ledger, unique operation IDs, reconciliation |
| Real-time access permissions | Should not depend on unguarded lagging caches | May honor revoked permissions | Read authoritative store meeting freshness requirements |

**Redis excels at low-latency key access**, yet storing a given data class in Redis must follow **allowable data loss (RPO), recovery time (RTO), and business correctness**. Setting `appendfsync always` does not make an idempotency-free design safe; calling `WAIT` does not commit operations across MongoDB/Cassandra/Neo4j together.

### 14.1. With Multiple NoSQL Stores, Identify the Authoritative Source

A learning platform might use:

```mermaid
flowchart LR
    API[Java API] --> DB[(MongoDB: canonical progress)]
    DB --> O[Outbox / durable event]
    O --> W[Consumer with checkpoint]
    W --> R[(Redis: cache and leaderboard)]
    W --> C[(Cassandra: activity feed)]
    W --> N[(Neo4j: recommendation graph)]
    R --> UI[Dashboard]
    C --> UI
    N --> UI
```

Mandatory condition: progress mutations and events updating projections must persist **durably inside the same appropriate commit boundary** (such as a MongoDB transactional outbox). Workers must retry, deduplicate by `eventId`, and ignore stale event `version`s arriving after newer ones.

When Redis loses partial state after failover, workers can **rebuild Redis** from the canonical source/events. If Redis is the sole holder of fresh state with no reliable rebuild path from remaining stores, persistence and replication must meet strict risk thresholds—or the architecture must change.

## 15. Designing Java APIs That Do Not Hide Uncertain Outcomes

A `void saveProgress(...)` method is too vague if callers must know durability status. Outcomes can be modeled explicitly:

```java
enum WriteObservation {
    PRIMARY_ACKNOWLEDGED,
    REPLICA_ACK_TARGET_MET,
    REPLICA_ACK_TARGET_MISSED,
    UNKNOWN_OUTCOME
}

record RedisWriteReceipt(
    String key,
    String operationId,
    WriteObservation observation,
    long replicaAcks
) {}
```

This is an **illustrative application model**, not a built-in Lettuce return type. `REPLICA_ACK_TARGET_MET` proves only that the checked `WAIT` target was met, **not** fsync or zero data loss. To reflect disk durability requirements, add statuses tied to `WAITAOF`/persistence and real infrastructure conditions.

### 15.1. Handling Exceptions by Their True Nature

| Observed Java Response | What Is Known | What Remains Unknown |
| --- | --- | --- |
| `SET -> OK` | Primary processed the write on the chosen path | Whether replicas and disk reached desired durability |
| `SET OK; WAIT -> 0` | Write ran on primary; insufficient replica ACKs at check time | Whether write replicated afterward or survives failover |
| `SET OK; WAIT -> 1` | At least 1 replica ACKed up to the target offset | Whether that replica fsynced or which replica wins failover |
| `SET timeout / connection reset` | Client lacks a certain ACK | Redis may have received/executed none, part, or all of it |
| Client-side `WAIT` timeout | Client lacks full verification result | Preceding `SET` may still stand; `WAIT` may have satisfied on server |
| `READ returns null` | Key absent at the queried read target | TTL, eviction, failover, replica lag, wrong DB/slot, or never written? |
| Persistence error from Redis | Signal that desired persistence failed | Mutations may live only in RAM; investigate and stop claiming durability |

On **UNKNOWN_OUTCOME**, never convert it into `NOT_FOUND` or "definitely failed to write." When business logic needs certainty, query by `operationId` against a store with suitable guarantees. When Redis acts as a cache, it is often better to **bypass cache and read the canonical source** than infer anything from a potentially evicted key.

## 16. Timeout Budgets, Bulkheads, and Avoiding Retry Storms During Failover

If Redis primary fails over and every Java request waits 2 seconds then retries three times, waiting commands multiply rapidly. While `WAIT` observes replicas, it also **lengthens request paths** when replicas slow down.

Operational configuration must define:

1. **Overall deadline** per API call (covering pool wait, connection, commands, `WAIT`/`WAITAOF`, and any retries).
2. **Concurrency limit** for Redis calls; avoid unbounded in-flight commands on multiplexed connections.
3. **Circuit breaker** for dependencies with high timeout/error rates; distinguish infra faults from `SET NX` failing because a key exists.
4. **Retry budget** capping attempts, applying backoff + jitter, and never retrying non-idempotent mutations blindly.
5. **Business-sound fallback:** guard the authoritative source with its own bulkhead; never let a Redis outage unleash 10,000 concurrent requests onto MongoDB.
6. **State-specific metrics:** failovers, replica offsets, AOF health, `WAIT` under-ACK ratios, unknown outcomes, stale reads, and post-recovery losses.

For instance, a 1-second total deadline **cannot** allocate `WAIT 1000 ms` plus 800 ms for retries and still finish within 1 second. Budget time explicitly, and on critical write paths return a pending-reconciliation status rather than promising certainty without confirmation.

Never silently downgrade durability requirements when Redis degrades if the business disallows it. For recommendation caches, degraded results can work; for valuable point balances, returning a transient/reconciliation error is safer than a false `200 OK`.

## 17. Operational Observability and Alerting

A useful dashboard distinguishes **write ACKs**, **replica catch-up**, **healthy persistence**, and **recoverability**.

| Metric / Log | When to Alert? | Action |
| --- | --- | --- |
| Primary role / failover count | Repeated primary flips or prolonged elections | Inspect Sentinel/Cluster, network, logs, and replica promotions |
| Replication offset / lag | Growing replica lag or broken links | Inspect network, backlog, full syncs, CPU/I/O |
| `WAIT` ack count vs. required | Rising ratio below threshold | Stop claiming target replication level; investigate replicas |
| `WAITAOF` local/replica acks (if used) | AOF fsync misses target within deadline | Check persistence, disk/IOPS, and topology |
| `aof_last_write_status` / fsync delay | AOF errors or stalled fsyncs | Check full disks, filesystem errors, `appendfsync` settings |
| `rdb_last_bgsave_status` / snapshot age | Failed or stale snapshots | Fix I/O/memory and snapshot schedules |
| `rejected_connections` / client queues | Excessive connections or queued commands | Cap concurrency, check pools and timeouts |
| `evicted_keys` / `expired_keys` | Unexpected growth on critical keys | Review `maxmemory` policy, TTLs, and canonical sources |
| Time to recover (RTO) / observed lost window (RPO) | Exceeds approved targets | Revise persistence/topology/architecture or restore tooling |
| Outbox backlog and cache version lag | Cache projections falling behind source | Replay, deduplicate, and reconcile |

Avoid high-cardinality labels like unbounded `userId` or `operationId` on metrics; use correlation-ID logs with sampling instead. Never log raw session tokens, passwords, PII, or sensitive payloads to "debug durability."

### 17.1. Criteria for Trustworthy Restore Tests

Having backups **without restore drills** proves nothing. A restore test should record:

- Which snapshot/AOF point was used and whether loading succeeded.
- How many keys/business records from the verification sample recovered.
- Which events occurred after the snapshot and whether **a replay source exists**.
- Elapsed time to resume healthy service (RTO) and observable loss window (RPO).
- Whether caches/read models reconciled against canonical sources before serving users.
- Whether deletion events/erasure requests re-applied after restoring an older backup.

## 18. Fault-Injection Practice: Reproducing the Gap Between ACK and Durability

Testing only against a single local `redis-server` and asserting `SET → GET` **cannot test** replication, failover, or disk loss. Use an isolated test environment with a primary + at least one replica, Sentinel, or Cluster as appropriate; never disrupt production.

| Test | How to Induce | Outcome to Prove |
| --- | --- | --- |
| Replication lag | Throttle/pause replica link in lab | Primary `SET` can still return `OK` before replica receives it |
| `WAIT` with insufficient replicas | Write then request more ACKs than available replicas | Command returns actual ACK count after timeout; Java does not claim target met |
| Primary crash right after `OK` | Kill primary in lab before replica catches up | Failover can drop the write; do not rely on luck from a single run |
| AOF `everysec` and restart | Compare recent writes against fsync/restore points | Risk window differs from snapshot-only; do not treat one run as an SLA |
| Stale RDB-only snapshot | Snapshot at T0, write more at T1, restore T0 | Post-snapshot writes are absent in that restored state |
| Replica ACK without durable disk | Measure `WAIT` with persistence disabled or un-fsynced | Replication ACK differs from disk durability |
| `WAITAOF` under supported setup | Use supporting Redis version/AOF config | Accurately read local/replica fsync counts |
| Redis Cluster slot failover | Write key in one slot, trace that slot's primary | Understand ACKs/routes belong only to that replication group |
| `INCR` timeout after execution | Drop ACK in test proxy | Non-idempotent retries double-count without operation ID |
| Event replay after cache loss | Wipe/restore Redis then replay canonical events | Ordered rebuild, no double-counting, no stale resurrection |
| `maxmemory` and TTL | Push cache past limit in lab | Separate eviction/expiration from failover write loss |

During fault injection, log **timestamps, replication offsets, ACK counts, node roles, and persistence status**. Zero observed loss in one run **does not prove RPO = 0**. Many race conditions require tight timing control and repeated runs across varied disk/network conditions.

## 19. Case Exercise: Lesson Completion When Redis Loses Its Primary

A Java learning platform receives `POST /users/u42/lessons/l17/complete`. Operations wants Redis to power a fast dashboard while ensuring users never have to redo a lesson because of a failover.

Facts:

1. MongoDB can store `COMPLETED` version 8 as the **canonical source**, or the team could **write only to Redis**. Evaluate both options.
2. Redis has primary `P` and replicas `R1`, `R2`. The app executes `SET progress:u42:l17 COMPLETED` and receives `OK`.
3. `R1` received the change while `R2` lagged; primary `P` fails.
4. `WAIT 1 1000` (if invoked on the same connection before the crash) may return 1; `WAIT 2 1000` may fail to reach 2.
5. Current persistence is RDB every few minutes; AOF is off.
6. After failover, a user reads the dashboard via Redis and sees `IN_PROGRESS`.
7. An event `PROGRESS_COMPLETED(version=8, eventId=e900)` can be replayed from the canonical source.
8. A delayed `version=7` event arrives after `version=8`.

**Questions:**

1. What does `SET → OK` prove, and what does it fail to prove about replicas/disk?
2. Why can a successful Sentinel/Cluster failover still revert the dashboard to old state?
3. Does `WAIT 1` let you claim data can never be lost? When will `WAIT 2` increase wait time?
4. If AOF `everysec` is enabled, how does risk change? What does `appendfsync always` trade off? What milestone does `WAITAOF` observe when supported?
5. Does `min-replicas-to-write 1` prevent all write loss or simply restrict writes when eligible replicas are lacking?
6. To ensure users never redo lessons, where should the canonical source live and how should Redis rebuild work?
7. When Java times out after `INCR` on points, why can retrying without an operation ID cause duplicates?
8. Redis cache receives version 7 after version 8; what marker/version check stops state from regressing?
9. If `GET` returns null after failover, how do you distinguish TTL/eviction cache misses from lost writes or routing errors?
10. Which metrics will you monitor to verify recovery, RTO/RPO, and below-target replica ACK rates?

**Reference guidance:**

- Choose MongoDB as canonical source with conditional/versioned updates and a durable outbox, treating Redis as a rebuildable projection. API completion confirmation relies on canonical source commit, **not** Redis cache.
- `WAIT` observes replica ACKs for prior writes on the same connection; it does not promise disk fsync or lossless failover.
- RDB-only carries a snapshot-sized loss window. AOF shrinks risk per fsync mode yet is no "zero-loss switch."
- Rebuild Redis using unique `eventId`s and monotonically increasing `version`s, applying only newer versions and keeping deletion watermarks/idempotency state where needed.
- On stale cache reads, fall back to the canonical source through an appropriate bulkhead instead of forcing users to resubmit completions.
- Run controlled fault tests: primary loss before replication, reconnects, failovers, and replays; never treat one benchmark as a permanent guarantee.

## 20. Checklist and Conclusion

Before storing important data in Redis from Java, check:

1. **Data role:** is Redis a rebuildable cache/read model or the sole authoritative source?
2. **ACK:** which primary returned `OK`? Are replica ACK or AOF fsync checks required?
3. **Persistence:** how are RDB, AOF, and `appendfsync` configured? Are off-host backups and restore tests in place?
4. **Replication:** how many replicas exist, what is current lag/offset, and can full resyncs occur?
5. **Failover:** which replica will Sentinel/Cluster promote; can an ACKed write vanish before failover?
6. **`WAIT`/`WAITAOF`:** are they issued on the same connection/primary, with counts checked and budgeted into deadlines?
7. **Write guardrails:** does `min-replicas-to-write` match expected replicas/health, and is it understood not to be synchronous write confirmation?
8. **Retries:** are `OK`, insufficient replication ACKs, and `UNKNOWN_OUTCOME` separated? Are `INCR`/`XADD` idempotent?
9. **Valid disappearance:** are TTL/eviction permitted for this data class?
10. **Load bounds:** are connection/command queues, retry budgets, bulkheads, and failover bursts bounded?
11. **Observability:** do metrics cover AOF/RDB health, replica offsets, role changes, read staleness, RTO/RPO, and cache rebuild backlogs?
12. **Multiple datastores:** if Redis loses data, which MongoDB/Cassandra/Neo4j source or event log rebuilds true state?
13. **Security/lifecycle:** could old backups resurrect erased data, and do deletion events replay before reopening access?
14. **Testing:** have you injected replication lag, disk/fsync faults, restarts, failovers, and lost ACKs?

**Remember:** In Redis, **a write ACK**, **replica receipt confirmation**, **recoverable AOF/RDB**, and **actual post-crash data loss** are distinct states. `WAIT` and `WAITAOF` improve visibility into protection milestones, yet cannot eliminate every risk of failover, disk failure, or duplicate retries. Reliable Java applications tie durability to **business contracts**, define RPO/RTO, persist stable operation IDs, measure real infrastructure, and maintain canonical sources with rebuild mechanisms whenever Redis serves as a cache.
