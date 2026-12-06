# Data Protection Criteria When Redis Serves as the Primary Data Store

## 1. Is Redis a Cache or an Authoritative Data Source?

Redis is an in-memory key–value store offering low-latency operations, rich data structures, and persistence support. In Java applications, Redis often sits in front of MongoDB or another durable store to cut latency. Yet Redis can also be chosen as the **primary data store** (*authoritative store*) for shopping carts, login sessions, quotas, task states, or a set of business records.

The decisive distinction lies in one question: **If Redis lost all data right now, which keys could we rebuild and what evidence would we use to do it?**

- **Cache:** Redis holds a copy reloadable from MongoDB/Cassandra/another source. Losing a key is a cache miss, not necessarily lost business data.
- **Projection:** Redis holds state built from a durable event log. If the log remains intact, it can replay and rebuild.
- **Primary store:** Redis owns the canonical record. If keys disappear without backups, ledgers, or source events, data can be permanently lost.

Example Java service:

```text
Client pays for order O-701
Java: SET order:O-701 "PAID"
Redis primary: OK
Java: returns HTTP 200
Redis primary crashes before replica receives the write
Replica is promoted; key order:O-701 is still "PENDING"
```

For a cache, a stale value can refresh. For authoritative payment state, this is a **severe business contract violation**.

This lesson belongs to the **Redis Storage** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, where Java accesses NoSQL document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j. Today's focus is not `SET/GET` syntax, but the **criteria proving Redis is safe enough when no other database acts as the source of truth**.

After this lesson, you will be able to define durability requirements, choose matching persistence/replication/eviction settings, plan backups and failure testing, implement CAS/idempotency in Java, and recognize when Redis cannot meet requirements.

## 2. First Criterion: Write Down the Data Protection Contract

A statement like "Redis is super fast and has replicas so it's safe enough" is not a testable engineering criterion. For each keyspace, answer:

| Criterion | Decisive Question | Required Evidence |
| --- | --- | --- |
| Ownership | Is Redis the final source? | Data-ownership diagram, rebuild plan |
| Durability | After which failures may an ACKed write be lost? | RPO, crash/failover tests |
| Availability | When the primary fails, can service continue? | RTO, failover drills |
| Consistency | Can a new primary lack confirmed writes? | Operation ID/version history |
| Capacity | Can keys be evicted to free memory? | Policy, memory headroom, metrics |
| Lifecycle | Can keys expire by TTL or unintended deletes? | Retention contract, tests |
| Correctness | Can two clients execute the same intent twice? | CAS, idempotency, race tests |
| Recoverability | Are there readable off-host backups and restore drills? | Restore logs, checksums, real RPO/RTO |
| Security | Who can read/write/delete/restore? | TLS, ACL, network, audit |
| Operations | Are alerts and on-call owners defined? | SLOs, runbooks, pager ownership |

A `cache:product:*` key may tolerate eviction, whereas a `ledger:payment:*` key cannot rely solely on TTLs or daily backups if the business forbids losing a single confirmed payment.

### 2.1. Evaluate by Data Type Rather Than Product Brand

| Data Type | Acceptable Loss | Suggestion |
| --- | --- | --- |
| Product cache | High, if always rebuildable | Redis cache fits well |
| Recomputable rankings | Can tolerate lag | Redis projection + source log |
| Shopping cart | Depends on product promise | Authoritative Redis only if RPO/RTO approved |
| View counters | Can tolerate margin of error per SLO | Redis can fit |
| Anti-replay tokens | Losing state impacts security | Design fail-closed and retention |
| Balances, payments, ledgers | Usually cannot lose ACKed writes | Needs provable durability/transactions; often choose another durable store |

**Redis is not forbidden as a primary store.** Yet approval must rest on **specific business risk**, not latency benchmarks alone.

## 3. RPO, RTO, and What a "Successful Write" Really Means

**RPO (Recovery Point Objective)** describes how much data may be lost upon recovery, typically expressed as time or a set of acknowledged transactions/operations. **RTO (Recovery Time Objective)** is the target time to restore service availability.

Example:

> "If one Redis node is lost, the cart service must recover within the agreed operational window, and mutation loss must stay within the tested acceptable bound."

That is a **target**, not proof. You must measure real recovery conditions and which specific operations were lost.

### 3.1. Multiple Acknowledgment Layers to Distinguish

```text
Java sends SET
    |
    v
Primary processes in memory
    |
    +-- Returns OK to client
    |
    +-- AOF logs/syncs per configuration
    |
    +-- Replicas receive or apply change asynchronously
    |
    +-- Independent backup taken on a separate schedule
```

These branches are **separate protection layers**, not a sequential pipeline guaranteeing all complete before Redis returns `OK`.

A `SET` returning `OK` **does not automatically prove**:

- It was fsynced to disk.
- Every replica received it.
- A later promoted replica definitely holds the new key.
- Backups already contain it.
- Data will not vanish due to TTL, eviction, or operator error.

### 3.2. Failure Modes to Separate

- Redis process crashes while disk remains intact.
- Host loses power while kernel filesystem caches remain unflushed.
- Disk/volume corrupts or is deleted.
- Primary dies before replicas catch up.
- Availability zone or region outage.
- Operator accidentally runs `FLUSHDB` or deploys faulty scripts.
- Application bug overwrites or deletes keys.
- Key expires by TTL or is evicted.
- AOF/RDB/backup file corruption.
- Restoring an older snapshot resurrects deleted records.

No **single** setting guards against all of these. Persistence, replication, backups, access control, and idempotency are complementary layers.

## 4. Redis Persistence: Three Foundational Options

Redis serves primarily from RAM while offering storage persistence mechanisms.

| Mechanism | How It Operates | Risk as Primary Source |
| --- | --- | --- |
| No persistence | Live state in memory/replicas | If no live copy remains, nothing loads |
| **RDB snapshot** | Periodically writes dataset snapshots | Writes after latest snapshot can be lost |
| **AOF** | Logs mutating commands per Redis mechanics | Potential loss depends on fsync, storage, crash |
| RDB + AOF | Combines both per config | Still requires independent backups and restore tests |

### 4.1. RDB Does Not Mean a Snapshot Is Taken Strictly Every N Seconds

Illustrative `redis.conf`:

```conf
save 900 1
save 300 10
save 60 10000
```

These rules trigger snapshots based on change counts within time windows. They are **not** a promise snapshots always finish on schedule: fork errors, full disks, or I/O saturation can stop snapshots from completing.

With **RDB only**, a crash before the next snapshot can discard all writes since the prior snapshot.

### 4.2. AOF Narrows the Data-Loss Window with Trade-Offs

```conf
appendonly yes
appendfsync everysec
```

`appendfsync everysec` usually balances throughput and durability, yet **is not a hard cap of exactly one second lost across every failure**. Filesystems, kernels, storage controllers, overload, and crash type all affect real behavior.

```conf
appendonly yes
appendfsync always
```

`appendfsync always` increases storage sync frequency, potentially shrinking crash loss windows at the cost of higher latency/lower throughput. It **does not protect** against full disk/site loss, deletion bugs, failover to slow replicas, invalid backups, or lying storage hardware.

`appendfsync no` leaves flushing to OS policy, requiring strict risk analysis before using it for non-reconstructible sources.

### 4.3. Durability Claims Must Tie to a Failure Model

Never write "AOF on = zero data loss." A better contract:

> "When the Redis process restarts on intact storage, we verify recovery of writes matching our chosen persistence/ACK level; disk loss, replica lag, and operator errors are covered by separate layers."

Every claim must have **test scenarios and evidence**, not merely config files.

## 5. AOF Rewrite, RDB Fork, and Disk/Memory Headroom

An AOF grows far larger than the live dataset because it records mutation history. Redis supports **AOF rewrite** to produce a compacted log state. Newer Redis versions can organize AOF as **multiple files with a manifest**.

Consequences:

- Rewrite **is not an independent backup**.
- Backing up a multi-part AOF requires a **consistent snapshot procedure**, never grabbing arbitrary individual files.
- RDB saves/AOF rewrites can use `fork` and copy-on-write (CoW), spiking temporary memory demand.
- AOF append/fsync/rewrite can trigger I/O contention and tail latency.
- Full disks, bad permissions, or storage faults can break persistence while Redis keeps partially serving traffic.
- Know how to inspect/repair corrupted files for your Redis version; never delete a damaged persistence file and treat it as "fixed."

### 5.1. Capacity Is More Than Raw Key/Value Bytes

```text
Required Memory
  = payloads + key/object/hash-table overhead
  + fragmentation + client/replication buffers
  + growth headroom + fork/CoW peaks

Required Disk
  = RDB/AOF files + rewrite temporary space
  + snapshots/backups + log/storage headroom
```

Never set `maxmemory` equal to 100% of host physical RAM assuming persistence needs zero memory. Redis Cluster also enforces memory budgets **per shard**, not as one boundless cluster-wide pool.

### 5.2. When Do Persistence Errors Become Critical Incidents?

If Redis is the primary store, AOF write/rewrite errors, repeated RDB save failures, or exhausted disk headroom must be treated as **durability contract violations**, not low-priority warnings.

Define metrics, alerts, playbooks, and whether writes must halt while persistence degrades.

## 6. Asynchronous Replication and Post-Failover Write Loss

In common Redis deployments, the primary accepts writes and replicas receive updates **asynchronously**.

```mermaid
sequenceDiagram
    participant App as Java client
    participant P as Redis primary
    participant R as Redis replica
    App->>P: SET order:O-701 "PAID"
    P-->>App: OK
    Note over P,R: Replica has not necessarily received write
    P--xR: Primary fails
    Note over R: Promoted replica may lack PAID
```

**High availability** means continuing to serve after failures. **Durability of ACKed writes** means the new source retains confirmed updates. The two goals are not identical.

### 6.1. Sentinel and Redis Cluster Are Not Default Consensus Transactions

- **Sentinel:** monitors, detects primary failure, and coordinates failover in that model. Replication can still be asynchronous, leaving a data-loss window.
- **Redis Cluster:** shards via hash slots and fails over per shard; each shard has its own failure domain and replica lag.
- **Managed services:** may offer stronger backup/HA tooling, yet real durability depends on **specific tier, version, topology, and SLA**.

Never assume "three replicas" means every `SET` is majority-committed durably.

### 6.2. Drills Must Track ACKed Operations

A drill:

1. Write a sequence of operation IDs and versions.
2. Record only operations where the client **received an ACK**.
3. Inject primary failures at varying instants.
4. Wait for/promote a replica via real mechanisms.
5. Reconcile ACKed operations against the new Redis state.
6. Measure lost writes, downtime, and unverified outcomes.

If an ACKed `PAID` vanishes when the use case forbids it, **that deployment fails requirements**, even if failover finished in seconds.

## 7. `WAIT`, `WAITAOF`, and Replication Guardrails

### 7.1. `WAIT` Waits for Replica Acknowledgments, Not Fsync

```redis
SET order:O-701 "PAID"
WAIT 1 1000
```

`WAIT 1 1000` waits up to roughly 1,000 ms for at least one replica to confirm replication progress for prior writes on that connection per Redis semantics. It returns **the count of ACKing replicas**, not a boolean meaning "data lives forever."

- If the count is lower than requested, **do not** infer `SET` rolled back.
- A replica receiving a write does not mean it fsynced to disk.
- `WAIT` does not turn Redis into a consensus/linearizable store.
- Enforce `SET` then `WAIT` on **the same client connection context**; never mix two random connections assuming shared ordering.
- Waiting for more replicas raises latency.

### 7.2. `WAITAOF` When Supported by Redis Version

On Redis versions providing `WAITAOF`, clients can request waiting on AOF fsync criteria locally and on replicas per supported parameters. This is an additional signal distinct from `WAIT`, **not an automatic backup or cluster-wide transaction**.

Verify server versions, topology, AOF settings, Lettuce driver behavior, and timeouts. Falling short of the requested target **does not prove the prior write was not applied**.

### 7.3. Guarding Writes When Replicas Are Unhealthy

```conf
# Illustrative guardrail, NOT synchronous replication
min-replicas-to-write 1
min-replicas-max-lag 10
```

These options limit writes when too few replicas appear close enough per Redis's observations. They **do not wait for replica confirmation on each write before returning primary ACK**. Thus they reduce risk without proving RPO=0.

## 8. Redis Cluster: Multi-Key Transactions Have Hash-Slot Limits

A source of truth might need to update an order and deduct stock for the same intent:

```text
order:O-701
inventory:P-101
```

In Redis Cluster, two keys can belong to **two different hash slots**. Multi-key Lua scripts or transactions lack atomic semantics across slots merely by sharing a cluster.

Hash tags can place keys in the same slot:

```text
{order:O-701}:state
{order:O-701}:operations
```

This helps protect an aggregate and its operation ledger in one slot, yet carries costs:

- One slot/shard can become a **hot spot** if over-aggregated.
- It does not automatically protect invariants between orders and product stock if they belong to separate aggregates.
- Changing key/sharding models later can require migrations.
- Single-shard atomicity does not remove write-loss risk on shard primary failover.

If business logic genuinely requires **immediate transactions across multiple aggregates on multiple shards**, redesign the data model or pick a store with fitting transaction support.

## 9. Protecting Data from Eviction When RAM Fills

When Redis is the primary store for non-reconstructible data, `maxmemory-policy` directly governs **which keys Redis is allowed to drop**.

Example:

```conf
maxmemory 8gb
maxmemory-policy noeviction
```

`noeviction` causes commands needing extra memory to **be rejected at the ceiling** instead of Redis proactively evicting keys under cache policies.

This generally suits source data better than `allkeys-lru`, yet does not guarantee all writes succeed or data is safe across every fault.

### 9.1. Choose Policies by Data-Loss Tolerance

| Policy | General Behavior | Suitable for Non-Reconstructible Source? |
| --- | --- | --- |
| `noeviction` | Rejects memory-allocating writes when space runs out | Usually the safer direction |
| `allkeys-lru` | Can evict keys across the entire keyspace via approximate LRU | Do not use by default |
| `allkeys-lfu` | Can evict keys by estimated access frequency | Do not use by default |
| `allkeys-random` | Can evict keys randomly | Unsuitable if keys must not vanish |
| `volatile-lru`/`volatile-ttl` | Selects among keys with expirations | Can still lose source keys that carry TTLs |

Redis offers additional policies depending on version. **A key whose TTL has not yet expired can still be evicted** if eligible under the policy.

### 9.2. `noeviction` Does Not Replace Capacity Planning

At the memory ceiling, writes can return OOM/capacity errors. Applications must distinguish these from:

- `NOT_FOUND` on reads.
- `CONFLICT` on failed CAS versions.
- Timeout/`UNKNOWN` when write application is unclear.
- ACKed success.

A primary source **explicitly rejecting writes** is normally better than silently dropping old records, though degradation behavior, backpressure, autoscaling/migration, and SLOs must be designed.

### 9.3. Never Mix Cache and Authoritative Data Under One Policy

Putting `cache:product:*` and `order:*` in one Redis instance with `allkeys-lru` exposes both to eviction even though only the cache can rebuild. **Key prefixes do not isolate memory policies.**

When protection requirements differ, use dedicated Redis instances/clusters, separate quotas, or another storage engine for source data.

## 10. TTL, `DEL`, and Eviction Are Three Distinct Causes

Redis supports key lifetimes:

```redis
SET session:S-701 "active" EX 600
TTL session:S-701
DEL session:S-701
```

Three behaviors to distinguish:

1. **Expiration:** key hits its TTL deadline via active/lazy expiration.
2. **Explicit deletion:** client/operator explicitly invokes `DEL` or `UNLINK`.
3. **Eviction:** Redis drops keys to free RAM under `maxmemory` policy.

`GET` returning `nil` or `TTL` returning `-2` proves only that the key is absent at read time, **not why**.

### 10.1. `noeviction` Still Lets TTL Keys Expire

`noeviction` does not stop expiration. If a source key gets a 24-hour TTL, it can still disappear at 24 hours even with abundant free RAM.

For orders/ledgers that must not vanish after 24 hours, **never attach TTLs just to save RAM**. Retention must come from business policy.

### 10.2. `SET` Does Not Preserve TTL by Default in Every Case

```redis
SET session:S-701 "v1" EX 600
SET session:S-701 "v2"
TTL session:S-701
```

A plain value-replacing `SET` can **strip existing expiration** unless using a TTL-preserving variant like `KEEPTTL` in supporting versions. Conversely, repeatedly calling `SETEX` can **extend** sessions even when business rules require an absolute deadline.

### 10.3. Logical Expiration Differs from Physical Erasure

Expired data stops appearing in lookups, yet RDB/AOF/backups and downstream projections may still retain it. Never rely on TTL alone as proof personal data was thoroughly purged everywhere.

## 11. Data Invariants: Atomic Commands Are Not Business Transactions

Redis offers single-instance atomic commands like `INCR` and `HINCRBY`. Yet if stock is 0, `HINCRBY ... -1` can still drive it negative without checks.

Java anti-pattern:

```java
String raw = redis.get("stock:P-101");
long current = Long.parseLong(raw);
redis.set("stock:P-101", Long.toString(current - 1));
```

Two clients can read 10 and both write 9, losing one deduction. `synchronized` inside one JVM does not protect across multiple application replicas.

### 11.1. Lua Check-and-Mutate Within One Atomic Boundary

```lua
-- KEYS[1] = inventory Redis Hash
-- ARGV[1] = quantity to deduct (positive integer)

local raw = redis.call('HGET', KEYS[1], 'available')
if not raw then
    return -1 -- NOT_FOUND
end

local stock = tonumber(raw)
local qty = tonumber(ARGV[1])

if not stock or not qty or qty <= 0
   or qty % 1 ~= 0 then
    return redis.error_reply('INVALID_QUANTITY')
end

if stock < qty then
    return 0  -- INSUFFICIENT
end

redis.call('HINCRBY', KEYS[1], 'available', -qty)
return 1      -- APPLIED
```

Illustrative script; production must validate integer ranges and Lua/Redis numeric precision, avoiding `tonumber` beyond exact-integer limits. The script runs atomically relative to other commands on the serving instance, yet **is not a transaction with arbitrary rollback** if a runtime error strikes after writes.

### 11.2. Calling Lua from Lettuce

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

static int reserve(
    RedisCommands<String, String> redis,
    String inventoryKey,
    long quantity
) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    Long code = redis.eval(
        RESERVE_SCRIPT,
        ScriptOutputType.INTEGER,
        new String[]{inventoryKey},
        Long.toString(quantity)
    );

    if (code == null) {
        throw new IllegalStateException("Missing Redis result");
    }
    return Math.toIntExact(code);
}
```

`RESERVE_SCRIPT` is the application-defined Lua string. Map return codes cleanly to `APPLIED`/`NOT_FOUND`/`INSUFFICIENT`, separate from transport/OOM/timeout errors.

### 11.3. Atomic Scripts Do Not Make Data More Durable

Even when a script deducts stock cleanly once on the primary, replicas may not have received the write, AOF may not have fsynced, and failover may restore the old stock value. **Correctness during execution** differs from **durability afterward**.

## 12. `WATCH/MULTI/EXEC` and Transaction Scope

Redis supports optimistic concurrency with `WATCH`, `MULTI`, and `EXEC`:

```redis
WATCH order:O-701
HGET order:O-701 version
MULTI
HSET order:O-701 version 8 status "PAID"
EXEC
```

This sketches the sequence; the application must compare `version` against expected values **after `HGET` and before `MULTI`** before queuing the update.

- `WATCH` state attaches to the connection; never share a transaction connection across concurrent threads that interleave commands.
- `EXEC` can abort if watched keys mutate; inspect results explicitly.
- Redis transaction queues do not automatically roll back prior side effects if a later queued command raises a runtime error.
- Redis Cluster restricts multi-key transactions by hash slot.
- `EXEC` timing out after sending can still leave an **uncertain write outcome** on the client.

Neither `WATCH/MULTI/EXEC` nor Lua brings MongoDB, Cassandra, or Neo4j into a shared transaction.

## 13. CAS and Version Fields to Prevent Lost Updates and ABA

Example Redis Hash:

```text
HGETALL order:O-701
status   -> PENDING
version  -> 7
```

Two clients both read version 7. One wants `PAID`, the other `CANCELLED`. Unconditional `HSET status` lets the latter overwrite the former.

A CAS on a Hash needs:

```text
If current.version == expectedVersion:
    status = newStatus
    version = expectedVersion + 1
    return APPLIED
Else:
    return CONFLICT
```

### 13.1. CAS Script Example

```lua
-- KEYS[1] = order hash
-- ARGV[1] = canonical decimal expectedVersion
-- ARGV[2] = nextVersion computed and overflow-checked by Java
-- ARGV[3] = newStatus

local current = redis.call('HGET', KEYS[1], 'version')
if not current then
    return -1
end

if current ~= ARGV[1] then
    return 0
end

redis.call(
    'HSET', KEYS[1],
    'version', ARGV[2],
    'status', ARGV[3]
)
return 1
```

Using **canonical version strings** avoids Lua floating-point precision loss on huge numbers. Standardize formatting and guard against overflow or version resets.

### 13.2. The ABA Problem

```text
T0 status=ACTIVE, version=7
T1 status=PAUSED, version=8
T2 status=ACTIVE, version=9
T3 Stale client checking only status==ACTIVE -> fooled
T3 Stale client checking version==7 -> CONFLICT
```

Monotonic versions detect that state changed and returned. Yet deleting and recreating the same key while resetting version reintroduces lifecycle ABA. Consider generation IDs/tombstones when business logic distinguishes lifecycles.

## 14. Idempotency: One Intent Must Carry a Stable Operation ID

CAS guards concurrent state transitions, yet **does not resolve** lost ACKs after a successful write.

```text
Client sends CAS expectedVersion=7
Primary applies, version becomes 8
ACK is lost
Client retries CAS expectedVersion=7
Primary returns CONFLICT
```

The second conflict does not prove the first attempt failed; **the client's own first attempt may have succeeded**.

Commands should carry:

```json
{
  "operationId": "req-701",
  "orderId": "O-701",
  "expectedVersion": 7,
  "newStatus": "PAID"
}
```

When safe retries are needed, store outcomes **keyed by `operationId`** alongside the state transition within whatever atomic scope the Redis topology supports. One layout:

```text
{order:O-701}:state        -> Hash(status, version, ...)
{order:O-701}:operations   -> Map(opId -> payloadHash, outcome, version)
```

Both keys share a hash tag so they reside on one Redis Cluster slot for multi-key scripts. Workflow:

1. Check if `operationId` exists and whether the payload matches the original intent.
2. If already processed, return the **prior result** without reapplying.
3. Otherwise verify version/business state.
4. Persist both state change and outcome inside the same atomic Redis scope.
5. Retain operation records long enough to cover retry/reconciliation windows.

Remember **the operation ledger itself sits in Redis and shares failover data-loss risks**. If proof of an ACKed transaction can never be lost, an independent durable ledger or different architecture may be needed.

### 14.1. Never Retain Operation IDs Forever Without Budgeting Memory

Retention must weigh:

- HTTP/gateway/broker retry windows.
- Time needed to resolve `UNKNOWN` outcomes and reconcile.
- Backup restore/event replay paths.
- Risk of idempotency markers expiring before stale requests replay.
- RAM/AOF/backup cost of the ledger.

Ledger TTL is a **business decision**, not purely memory cleanup.

## 15. Errors and Timeouts: Never Equate `UNKNOWN` with `FAILED`

```mermaid
flowchart TD
    A["Java sends write"] --> B{"Reliable result?"}
    B -->|Applied ACK| C["APPLIED"]
    B -->|Condition unmet| D["CONFLICT"]
    B -->|Validation/authorization| E["REJECTED"]
    B -->|Timeout after possible send| F["UNKNOWN"]
    F --> G["Query operation ledger, version, evidence source"]
    G --> H{"Verified?"}
    H -->|Yes| C
    H -->|Unclear| I["Keep UNKNOWN and reconcile"]
```

A command may commit on the primary before the reply drops. When that happens:

- Never report "definitely did not write."
- Never blindly retry `INCR`/`DECR` or stock reservations.
- Never generate a fresh `operationId` for the same intent.
- Never treat `GET` returning an expected-looking value as absolute proof **your own request** committed.
- Use operation ledgers and properly protected versioned state.

### 15.1. Java Lettuce Needs Clear Retry Ownership

Lettuce handles transport reconnects/commands; Spring Retry, Resilience4j, or gateways may wrap outer retries. Never allow uncoordinated multi-layer retries of whole use cases.

Configuration needs:

- Overall deadline.
- Sensible connect/command timeouts.
- Attempt budgets and backoff with jitter.
- In-flight limits/bulkheads.
- Clear distinction among OOM, permission errors, conflicts, missing keys, and unknown outcomes.
- Fixed `operationId` across all attempts.

**Reconnecting does not prove the earlier command never ran.**

## 16. Java/Lettuce: Managing Connections, Timeouts, and ACKs

A Java adapter needs clear lifecycle management: initialize the client once, manage connections at application scope, and close on shutdown. Never instantiate new Redis clients per HTTP request.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

RedisClient redisClient = RedisClient.create(redisUri);
StatefulRedisConnection<String, String> connection =
    redisClient.connect();

try {
    RedisCommands<String, String> commands = connection.sync();
    String status = commands.get("order:O-701");
    // Process per business contract.
} finally {
    connection.close();
    redisClient.shutdown();
}
```

This illustrates lifecycle; production manages `RedisClient`/connections via Spring beans or equivalent infra, with auth/TLS, connection limits, command timeouts, pooling where needed, and avoiding blocking sync commands on event loops.

### 16.1. Create Key Only If Absent: Use `SET NX`

```java
import io.lettuce.core.SetArgs;

String result = commands.set(
    "order:O-701",
    serializedOrder,
    SetArgs.Builder.nx()
);

if ("OK".equals(result)) {
    // Key did not exist at the moment of SET NX.
} else {
    // NX condition failed: handle ALREADY_EXISTS.
}
```

`NX` gives an atomic condition on one key, safer than separate `EXISTS` then `SET` where two clients can interleave.

However:

- If the key existed before and was evicted/expired, `NX` can recreate the entity with broken lifecycle state.
- If the insert succeeds and ACK drops, retrying `NX` fails without proving who created the key.
- You still need `operationId`/unique business identities and retention if an intent must run once.
- `NX` does not automatically guarantee fsync or replication.

### 16.2. One Command ACK Differs from Full-Workflow Rollback

```text
Java:
  SET order:O-701 PAID -> OK
  SET ledger:req-701 APPLIED -> timeout
```

These are two separate Redis operations; there is no guarantee both finish unless wrapped in an appropriately scoped atomic script/transaction. Never treat sequential Java lines as a transaction. For multiple keys in Redis Cluster, account for slots and multi-key constraints.

### 16.3. Responses When Writes Are Unverified

An API can expose domain-defined statuses:

```java
public enum StoreOutcome {
    APPLIED,
    ALREADY_APPLIED,
    CONFLICT,
    NOT_FOUND,
    REJECTED,
    UNKNOWN
}

public record StoreWriteResult(
    StoreOutcome outcome,
    String operationId,
    Long resultingVersion
) {}
```

If Redis explicitly returns OOM or permission errors without applying, map to an appropriate storage error; if the request may have reached the server before timing out, keep `UNKNOWN`. Never map every `RedisException` to `NOT_FOUND`.

## 17. Redis Streams and Outbox: Events Can Still Be Lost with Redis

Redis Streams support message storage, consumer groups, pending entries, and ACKs. When Redis is the source, Streams can record intents or state-change events, yet **Streams are still Redis data**.

```text
State: order:O-701 -> PAID
Event stream: Product/OrderUpdated
Consumer: updates MongoDB/Neo4j/Cassandra projections
```

Risks:

- Events and state may live on different keys/shards.
- If a state update commits and `XADD` fails, events can be lost.
- If a consumer commits a projection and crashes before `XACK`, messages can redeliver.
- On Redis failover, both state and stream depend on Redis persistence/replication.
- Wrong trimming/TTLs can discard events before all consumers process them.

### 17.1. Atomic State + Event Requires Proper Scope

On a single instance or compatible hash slot, a Lua script/Function can **update state and append a Redis event** inside one Redis-atomic execution scope. Yet runtime errors still do not roll back prior writes, and durability for both follows persistence/failover.

When events themselves are **proof that cannot be lost**, consider whether an independent ledger or higher-durability event log should hold the original record.

### 17.2. Delivery Semantics

Consumer groups do not automatically ensure **exactly-once** side effects in MongoDB/Cassandra/Neo4j. Design:

1. Stable `eventId` and `aggregateVersion` on messages.
2. Conditional/idempotent application by consumers.
3. `XACK` only after results persist durably per contract.
4. Pending/reclaim, retries, dead-lettering, and replay handling.
5. Monitoring backlogs, lag, and source-vs-projection divergence.

Never configure unbounded retries on failing consumers, which turns outages into retry storms.

## 18. Multi-Store: Redis Transactions Cannot Span Every NoSQL Engine

A Java application might use:

- Redis as source for inventory reservations.
- MongoDB as source for orders.
- Cassandra for activity history.
- Neo4j for recommendation graphs.

Suppose:

```text
1. Redis reserve stock -> APPLIED
2. MongoDB create order -> TIMEOUT/UNKNOWN
3. Neo4j update projection -> not run yet
4. Cassandra append event -> not run yet
```

There is no atomic rollback across four stores simply because they sit inside one Java method. Two architectural paths:

**Move the source boundary:** if order creation and stock deduction must be atomic immediately, store both invariants in one fitting datastore/transaction; let Redis serve as a fast cache/projection.

**Workflow/saga:** if intermediate states are acceptable, coordinate steps with operation IDs, compensations, bounded retries, durable event logs, and transparent `PENDING/COMPLETED/FAILED/UNKNOWN` statuses.

### 18.1. Where Does the Real Outbox Live?

If Redis holds authoritative state while the outbox sits in MongoDB, writing Redis then MongoDB is not atomic. Conversely, a MongoDB transaction cannot encompass Redis state. Source-of-truth decisions must define **which commit point** decides business state and **guarantee durable evidence** of event intents after commit.

A simpler operational model in many cases writes source + outbox inside one MongoDB transaction, then updates Redis as a projection. That changes Redis's role—never call Redis primary if MongoDB is actually what restores state.

## 19. Backups Differ from Replication, Persistence, and Archives

| Component | Primary Protection | Does Not Automatically Solve |
| --- | --- | --- |
| Replicas | Certain node/infra failures and HA | Replicated accidental deletes; lag |
| AOF/RDB | Restarts/crashes while storage survives | Full disk/site loss, corruption, logic bugs |
| **Independent backups** | Restores to a historical point when valid | Post-backup writes, restore duration |
| Durable event/ledger in separate failure domain | Replays evidenced intents | Automatic sync/reconciliation |
| Audit logs | Explains who/what changed data | May lack full payloads to restore state |

Three Redis replicas **do not replace** versioned backups capable of restoring after a `FLUSHDB` replicates to all nodes.

### 19.1. Minimum Backup Procedure

1. Inventory authoritative keyspaces and companion state (operation ledgers, schema versions, tombstones).
2. Choose snapshot/log backup cadence matching RPO and retention; handle AOF layout per Redis version.
3. Capture consistent backup sets—never omit manifests or AOF segments.
4. Encrypt backups, manage keys/secrets, and restrict download/delete permissions.
5. Keep isolated copies in separate failure domains where required.
6. Record timestamps, checksums, Redis version, topology, and capture method metadata.
7. Test restores in **an isolated environment**.
8. Reconcile operation IDs, key counts, versions, and aggregate invariants post-restore.
9. Measure restore/replay duration and verify staged traffic per playbook.
10. Maintain aging, rotation, and anti-accidental-deletion/ransomware controls per policy.

### 19.2. Backup Frequency Alone Does Not Set RPO

With 15-minute backups, losing the entire online cluster can drop writes since the last backup unless another log/ledger exists to replay. Failed backups, consistency points, and copy lag further widen actual RPO beyond cron schedules.

**Never declare RPO solely from a cron expression.** Drill with real ACKed operations.

## 20. Restore: Bringing Service Up Is Not Enough—Restore Correct Data

A primary-store Redis recovery runbook:

```mermaid
flowchart TD
    I["Incident detected"] --> S["Isolate broken source and stop duplicate writes"]
    S --> A["Assess replicas, disks, AOF/RDB, backups"]
    A --> C{"Valid newer recovery source exists?"}
    C -->|Yes| F["Fail over/restore from fitting source"]
    C -->|No| B["Restore consistent backup"]
    F --> V["Reconcile operation IDs/versions/invariants"]
    B --> R["Replay ledgers, events, and tombstones"]
    R --> V
    V --> O["Reopen write traffic safely"]
    O --> M["Monitor real RPO/RTO and backlogs"]
```

Clarify ahead of time:

- Who holds authority to trigger failover, select restore points, and reopen writes?
- Could split-brain windows accept writes on two nodes simultaneously?
- Which requests were ACKed vs. `UNKNOWN`?
- Is a replica holding newer data than a backup trustworthy?
- Must post-snapshot deletes/tombstones be re-applied?
- How do Java Redis clients switch to the new primary and bound reconnect retries?
- When can the system be declared recovered with valid business state?

### 20.1. Old Snapshots Can Resurrect Deleted Data

An account was deleted at 10:00; a 09:30 snapshot restores at 11:00. The old image still holds the deleted data.

For sensitive data, maintain deletion logs/tombstones and replay/reconcile rules. Online TTLs or `DEL` do not scrub existing backups, nor prevent old backups from resurrecting erased data on restore.

### 20.2. Never Test by Overwriting Production

Run restore drills in isolated environments rather than swapping live primaries. Record checksums, key counts, sample records, operation IDs, versions, business invariants, per-step timings, and persistence file readability.

## 21. Security: Primary-Store Redis Needs Database-Grade Protection

When Redis holds non-reconstructible data, a leaked credential or bad admin command destroys business data, not just cache.

| Protection Layer | Required Measures |
| --- | --- |
| Network | Private networks, firewalls, segmentation; never expose Redis directly to the internet |
| Transport | TLS between apps/Redis and required internal links per deployment |
| Identity | Per-app Redis ACL users, separate admin/monitoring/backup accounts |
| Authorization | Least-privilege key patterns and command categories |
| Secrets | Secret managers, rotation, never log passwords/sensitive URIs |
| Data | Minimize PII, encrypt backups, enforce retention and erasure workflows |
| Operations | Admin audits, change approvals, alerts on dangerous commands |
| Application | Validate key/tenant namespaces, payloads/schemas/versions, block mass assignment |

### 21.1. Never Grant Business Workers Global Flush Permissions

Applications rarely need admin commands like `FLUSHALL`, `FLUSHDB`, `CONFIG`, or unrestricted access across all namespaces. Use ACLs fitting your version/configuration to restrict commands and key patterns.

A prefix `tenant:A:*` **is not a security boundary** if all accounts hold wildcard key permissions. Tenant authorization must be enforced in both the application and infrastructure.

### 21.2. TLS and Secret Persistence

Enabling TLS does not automatically encrypt data inside RDB/AOF/backups. Manage storage encryption, key management, file permissions, backup access, and retention separately.

Never put tokens, passwords, or PII keys into high-cardinality logs/metrics when recording failure traces.

## 22. Observability: Monitor Durability, Not Just Latency

A Redis primary can answer `PING` cleanly while AOF writes fail or replicas lag severely behind. Network healthchecks **do not prove source data is safe**.

### 22.1. Metric Groups

| Group | Signals to Watch | Meaning |
| --- | --- | --- |
| Persistence | RDB save status, AOF write/rewrite status, delayed fsync, disk errors | Crash recoverability |
| Memory | `used_memory`, RSS, fragmentation, `maxmemory`, peak growth | OOM/eviction exposure |
| Eviction/expiration | `evicted_keys`, `expired_keys`, key TTLs | Keys vanishing early or by policy |
| Replication | Role, link status, offset/lag, replica sync | Risk of failing over to stale data |
| Availability | Connection errors, failover duration, retry rates | Application impact |
| Latency | p95/p99 commands, event loop, slowlog, fsync/rewrite pauses | SLO compliance |
| Correctness | Unknown writes, version gaps, duplicate operation IDs, conflicts | Business invariant health |
| Backups | Latest backup age, checksums, restore drill status | Cluster-loss recoverability |
| Security | ACL failures, admin commands, config drift | Unauthorized modification/deletion risk |

Inspection commands:

```redis
INFO persistence
INFO memory
INFO replication
INFO stats
```

Exact field names and metrics vary by Redis version/managed service. Build dashboards against **your actual deployed version** rather than blindly copying field names from articles.

### 22.2. Alert on Evictions in Primary Stores

When authoritative data must never vanish under memory pressure, rising `evicted_keys` on that instance indicates a policy violation. Because aggregate counters do not tell which key was evicted, isolate workloads for clear interpretation.

### 22.3. Never Use Operation IDs as Metric Labels

Operation IDs, key IDs, and user IDs have huge cardinality. Put them in access-controlled traces/logs with proper retention; aggregate metrics by operation type, namespace, error category, shard, and retry owner.

## 23. Capacity and Behavior When Write Space Runs Out

Suppose 4 million records average 1.5 KiB total measured key/value/metadata footprint each:

\[
4{,}000{,}000 \times 1.5\ \text{KiB} \approx 5.72\ \text{GiB}
\]

This is only a **simple model**, excluding fragmentation, buffers, fork/CoW peaks, and growth over time. Never take this number and set `maxmemory=6gb` on a host with only 6 GiB of RAM.

### 23.1. Scenarios to Simulate

- Traffic peaks and a hot key/slot.
- Full synchronization when a new replica joins.
- RDB snapshot/AOF rewrite under heavy write load.
- Slow or nearly full disks.
- Clients holding large pipelines/queued commands.
- Misconfiguration flipping `noeviction` to `allkeys-lru`.
- Rejected writes from OOM causing cascading retries.

### 23.2. Backpressure Matters More Than Adding Retries

When Redis is out of memory, retrying 100 times creates zero RAM. Bound in-flight commands and timeouts, return clear capacity errors, scale proactively, and never report success when writes were rejected.

Systems unable to tolerate write rejections need durable queues/ledgers or guaranteed alternate write paths—**never turn on source-data eviction just to keep returning 200s**.

## 24. Schemas and Serialization Are Part of Data Protection

Redis provides String, Hash, List, Set, Sorted Set, Stream, and rich commands. Yet Redis does not know what currency unit `amountMinor` uses or that `version` is a concurrency token.

Aggregate layout example:

```text
Key: {order:O-701}:state
Redis Hash:
  schemaVersion  -> 2
  version        -> 8
  status         -> PAID
  amountMinor    -> 199500
  currency       -> VND
  updatedAtMs    -> 1795944600000
```

Rules:

- `schemaVersion` supports migrations, **distinct** from the aggregate's CAS `version`.
- `version` must stay monotonic and never reset arbitrarily on delete/recreate.
- `amountMinor` has explicit currency/scale; avoid doubles for exact financial figures.
- `updatedAtMs` has explicit units, yet does not replace commit ordering/versions.
- Keys need namespaces and generation IDs when guarding against ABA on ID reuse.

### 24.1. Post-Restore Migrations Can Be Tricky

After restoring an older snapshot, apps may encounter an older `schemaVersion` than current code expects. You must:

1. Read the version accurately.
2. Run testable converters/migrations.
3. Never silently default missing fields to 0/null if invalid for business rules.
4. Preserve versions/operation IDs to block stale-event regressions.
5. Verify Redis server, Lettuce client, and backup format compatibility before upgrades.

Never bake unverified data migrations into a restart without rollback/recovery plans.

## 25. Mandatory Test Matrix on Real Topology

| Test | Outcome to Record |
| --- | --- |
| Redis process killed right after ACK | Which operation IDs survive restart |
| Host/power loss before AOF fsync | Observed RPO per persistence policy |
| Primary killed before replica catches up | Does new primary hold ACKed writes |
| Replica link lost during client writes | How guardrails and API errors behave |
| `WAIT` timeout or count below threshold | Does app retain `UNKNOWN`/reconcile |
| Full disk causing AOF write failure | Alerts, write behavior, and runbook |
| RDB/AOF rewrite under load | Memory, latency, disk headroom |
| `noeviction` + `maxmemory` | Writes explicitly rejected, no false success |
| `allkeys-lru` accidentally enabled | Are source keys evicted |
| TTL key updated via plain `SET` | Is deadline dropped/reset |
| Two clients race CAS | Both cannot win on one version |
| `INCR` timeout after commit | No double-apply when retrying same intent |
| Lua script errors after partial writes | Rollback limits understood and pre-validated |
| Multi-key across Cluster slots | Never assumed atomic cross-slot |
| Transaction `EXEC` lost ACK | Path classifies `UNKNOWN` outcome |
| Restoring older snapshot | Replay/deletes/tombstones and schemas reconciled |
| Admin accidentally deletes source key | Off-host backup recovers it |
| Command blocked by ACL | App user lacks admin privileges |
| Spring/Lettuce/gateway retries combined | Attempts do not multiply past budget |
| Redis or Java driver upgrade | Restore compatibility and behavior do not regress |

### 25.1. Testing Committed Writes with Lost Responses

```text
1. Client sends operationId=req-701
2. Redis applies mutation
3. Fault injection drops ACK
4. Client observes timeout
5. Client queries operation ledger or retries with same ID
6. System produces zero duplicate business side effects
```

Testing normal `GET/SET` success proves none of this. If state and ledger share Redis and can drop on failover, tests must also quantify loss within the committed failure model.

### 25.2. Tests Must Measure Real RPO/RTO

In each scenario:

- Count and age of lost ACKed operations.
- Failover or restore duration.
- Timeouts, `UNKNOWN` outcomes, and duplicate writes.
- Drift among primary, replicas, backups, and projections.
- Preservation of business invariants post-recovery.

A green "Redis up" dashboard never replaces reconciliation results.

## 26. When Does Redis Fit as a Primary Store?

| Go / No-Go Question | GO If... | If Unmet... |
| --- | --- | --- |
| Is data loss allowed? | Business accepts concrete RPO | Pick a more durable store |
| Persistence? | AOF/RDB and storage verified | Do not go live |
| Failover? | ACK/data loss measured in failure model | Change topology or source |
| Eviction? | Source keys shielded from cache eviction | Separate workloads / change policy |
| Capacity? | Headroom, backpressure, forecasts ready | Add capacity / change model |
| Invariants? | Atomic commands/CAS match boundaries | Pick a transactional store |
| Retries? | Operation IDs and reconciliation work | Disable auto-retry of mutations |
| Multi-key? | Atomic keys share slot or use workflows | Change data model |
| Backups? | Off-host backups + restore drills passed | Do not go live |
| Security? | ACL/TLS/network/audit/secret hygiene | Block deployment |
| Operations? | On-call, alerts, runbooks, RPO/RTO reports | Not ready as primary store |
| Compliance? | TTL/erasure/backup/restore governed | Add controls |

### 26.1. Three Decision Levels

**GO:** business contract accepts measured Redis limits; all controls and restores are verified.

**GO WITH GUARDRAILS:** Redis is authoritative only for bounded-impact keyspaces, backed by backups/ledgers/retention and explicit loss controls.

**NO-GO:** zero confirmed transactions may be lost yet deployment cannot prove it; requires atomic multi-shard/cross-system transactions; source keys face eviction; lacks backups/restores/incident ownership.

### 26.2. Moving Redis from Primary to Projection

If MongoDB or a durable ledger holds canonical state with fitting guarantees, Redis can serve low-latency projections/caches. That greatly simplifies Redis-loss risks while introducing cache/event sync and lag to manage.

Never force Redis to own an invariant requiring durability or transactions beyond your deployed tech's scope merely because Redis is fast.

## 27. Comparing Redis Against MongoDB, Cassandra, and Neo4j

| Requirement | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Low-latency key/value | Strong | Usable with different profile | Per partition model | Not primary focus |
| Rich documents & multi-doc transactions | Manual modeling, slot limits | Supported per topology | Different CQL/data model | Not document-focused |
| High-volume distributed writes | RAM/shard limits | Sharding support | Wide-column model | Graph model |
| Deep relationship traversals | Not core strength | Different model | Different model | Built for graphs |
| Durability / consistency | AOF/RDB/replication trade-offs | Configurable concerns/transactions | Tunable consistency/repair | Configurable ACID tx/bookmarks |

No summary table replaces **version docs and real topology benchmarks**. Choosing a canonical store hinges on transactions, data shape, SLAs, and ops maturity—not throughput alone.

### 27.1. An Alternative Often Easier to Audit

```mermaid
flowchart LR
    API["Java service"] --> DB[("MongoDB / transactional ledger")]
    DB --> OUT["Transactional outbox"]
    OUT --> REDIS[("Redis low-latency projection")]
    OUT --> CASS[("Cassandra activity")]
    OUT --> NEO[("Neo4j graph projection")]
```

Here Redis can drop completely and rebuild from source, requiring outbox/replay, versions/idempotency, and freshness SLOs. If Redis remains the primary store, document explicitly where **recovery proof** lives if Redis vanishes.

## 28. Case Exercises

### Exercise A: `SET` OK Yet Order Lost After Failover

Redis primary confirms `order:O-701 = PAID`; promoted replica after failover still holds `PENDING`.

**Question:** why does HA not equal durability? What must change if zero ACKed orders may be lost?

**Hint:** async replication can lag. RPO=0 needs explicit scope verified via failure drills, a fitting source/ledger, and idempotent reconciliation. Merely adding replicas does not prove safety.

### Exercise B: Enabling `allkeys-lru` to Avoid OOM

A cluster holds authoritative carts near RAM capacity. An operator suggests `allkeys-lru`.

**Question:** what can happen before TTL expires? What approach keeps the contract intact?

**Hint:** carts can be evicted early; if non-rebuildable, data is lost. Separate workloads, use `noeviction` with backpressure, capacity-plan, or pick a more fitting source.

### Exercise C: Does RDB + AOF Equal RPO 0?

A team enables `appendonly yes`, `appendfsync everysec`, and periodic RDB, then promises zero lost ACKs ever.

**Task:** name three failure modes and tests to demonstrate them.

**Hint:** crash before fsync, disk/site loss, failover to lagging replica, accidental operator deletion. Crash/failover drills and backup/restore tests are needed, not just config checks.

### Exercise D: `WAIT 1 1000` Returns 0

A client sends `SET` then `WAIT` on the same connection. Result is 0.

**Question:** was `SET` rolled back? What should the API contract state?

**Hint:** required replica acknowledgment was missed, yet the write may have applied on primary. Never report "definitely not written"; reconcile or return an unverified status.

### Exercise E: Retrying a Counter After Lost ACK

An intent incrementing booking count via `INCR` times out after send and Spring retries.

**Question:** why can it double-increment? Design idempotency.

**Hint:** use a fixed `operationId` and store outcome atomically with the mutation (or in a durable ledger), looking up that same intent's status; never generate a new ID on retry.

### Exercise F: Updating Order and Stock in Two Slots

Order sits in `order:O-701`, inventory in `inventory:P-101` across different hash slots.

**Question:** can Lua ensure cross-slot multi-key atomicity? If not, what then?

**Hint:** not by default; co-locate an aggregate in one slot when fitting, or redesign transaction/workflow boundaries, weighing hot shards vs. a durable transactional store.

### Exercise G: Backup Resurrects Deleted Account

A user deletes their account at 10:00; the app restores a 09:30 snapshot at 11:00.

**Question:** does this violate retention/privacy and how do you prevent it?

**Hint:** older backups can resurrect data; maintain tombstone/deletion ledgers, replay them, and audit across restores rather than calling online `DEL` alone.

### Exercise H: Redis Green While Persistence Red

`PING`/latency dashboards look great, yet AOF rewrite failed from a full disk.

**Question:** can the app keep accepting primary writes as if nothing happened?

**Hint:** durability contract degraded. Require alerts, policies to block/throttle writes or shift traffic per runbook, fix storage, and drill recovery rather than equating "Redis up" with safe data.

## 29. Approval Checklist for Redis as an Authoritative Store

1. **Keyspace ownership:** which keys are source vs. cache/projection?
2. **Rebuild:** if all of Redis vanishes, where can data rebuild from?
3. **RPO/RTO:** which targets are business-approved and measured in drills?
4. **ACK:** what persistence/replication level does `OK` from each command imply?
5. **Persistence:** which RDB/AOF/fsync settings are active, with failure alerts and restore tests?
6. **Disk/memory:** is headroom sized for AOF rewrites, RDB forks, CoW, buffers, and growth?
7. **Replication:** have lag/offsets, post-failover write loss, and split-brain exposure been measured?
8. **Guardrails:** are `WAIT`/`WAITAOF`/`min-replicas-to-write` semantics clearly understood?
9. **Sharding:** do multi-key scripts/transactions match slot rules and data models?
10. **Eviction:** do policies prevent source keys from dropping under memory pressure?
11. **OOM:** do rejected writes return clear errors and trigger backpressure?
12. **TTL:** can source keys expire unintentionally or have `SET` reset TTLs?
13. **Concurrency:** are atomic ops/CAS and proper versioning in place?
14. **Idempotency:** do post-commit timeouts carry operation IDs and lookup paths?
15. **Multi-store:** is there one clear commit source and workflow/outbox where needed?
16. **Backups:** are off-host copies, checksums, encryption, and real restore drills verified?
17. **Restore:** do deletion/tombstone replays and schema migrations run after older snapshots?
18. **Security:** are ACLs, TLS, segmentation, secret rotation, and admin audits enforced?
19. **Monitoring:** persistence, eviction, lag, memory, unknown writes, backup age?
20. **Capacity:** benchmarked with real persistence/replication and errors under load?
21. **Testing:** crashes, failovers, full disks, post-commit timeouts, cross-slot?
22. **Owner:** documented runbooks, on-call, SLOs, and signed go/no-go decision?

## 30. Remember

- **Redis as primary store differs from Redis as cache.** When keys cannot rebuild, durability, backups, and recovery become part of the business contract.
- **A `SET` ACK does not prove data sits on disk or on a promoted replica.** Verify acknowledgment layers, persistence, and failover behavior.
- **RDB, AOF, replication, and backups are separate layers.** Each covers specific failure modes with its own limits.
- **`appendfsync everysec` is a trade-off**, not a promise of at most one second lost across every case; `always` also does not remove all data-loss risks.
- **Common Redis replication is asynchronous.** Sentinel/Cluster failovers can drop primary-ACKed writes.
- **`WAIT` measures replication acknowledgments; `WAITAOF` (where supported) tracks AOF sync**, turning Redis into neither consensus transactions nor a backup substitute.
- **`noeviction` fits better when keys must not drop early**, yet introduces OOM write rejections; TTL and `DEL` still delete keys.
- **Lua, atomic commands, and `WATCH/MULTI/EXEC` protect operations within supported scope**, never becoming cross-slot or cross-MongoDB/Cassandra/Neo4j transactions.
- **Timeouts can happen after writes apply.** Design idempotency keys, operation ledgers, versions, and reconciliation before enabling automatic retries.
- **Backups must be restore-tested with evidence.** Older snapshots can resurrect deleted records or lack recent ACKed writes.
- **Choosing authoritative Redis requires a clear go/no-go**, grounded in RPO/RTO, security, capacity, fault injection, recovery drills, and business correctness—never low latency alone.
