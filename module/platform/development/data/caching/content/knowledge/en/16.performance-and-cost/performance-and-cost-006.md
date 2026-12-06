# Distinguishing Batching, Parallelism, and Atomicity

## 1. Three Techniques Often Lumped Under "Optimization"

In the **DATA_CACHING** module, we design caches to reduce latency and load on data sources while controlling correctness, freshness, and capacity. When using **Redis**, **Caffeine**, **Spring Cache**, or a distributed cache tier, a common question arises: "Can we run multiple operations at the same time to go faster?"

The answer depends on what **"multiple operations at the same time"** means:

- **Batching / pipelining:** reduces network round trips or per-operation overhead when sending multiple operations; the primary goal is **performance**.
- **Parallelism / concurrency:** allows multiple independent tasks to make progress concurrently; the goal is **throughput and completion time**, within resource limits.
- **Atomicity:** an operation or group of operations whose effects are observed as an indivisible unit within a **defined guarantee boundary**; the goal is **correctness under contention**.

These three properties do not imply one another. A Redis pipeline of 100 SET commands may be faster than waiting for 100 separate replies, yet **is not a 100-command transaction**. A hundred workers calling `INCR` on Redis simultaneously increase client-side concurrency; each `INCR` remains atomic on its single key, yet **a workflow of GET, decide, then SET** is not atomic.

> **Rule of thumb:** *Batching cuts wait trips; parallelism advances multiple tasks; atomicity protects state boundaries.* Choose a technique only after deciding whether the objective is lower RTT, higher throughput, or preserving business invariants.

This lesson in the **Performance and Cost** chapter analyzes cost models, Redis and Spring Data Redis calls, and Redis Cluster pitfalls, and shows how to test so you never trade correctness for attractive benchmark numbers.

## 2. Quick Distinction Table and a Counterintuitive Example

| Mechanism | Unit Optimized or Protected | Typical Benefit | What Is **Not** Automatically Guaranteed |
| --- | --- | --- | --- |
| **Application-level batching** | Grouping multiple items into a batch | Cuts call, serialization, or batch-query overhead | Batch-wide invariants |
| **Redis pipelining** | Multiple commands sent without waiting for each reply | Cuts round trips, improves network efficiency | Non-interleaving by other clients |
| **Redis MGET/MSET** | One multi-key command (where supported) | Cuts overhead; command executes as a unit on server | Transactions with DB or cross-slot keys |
| **Parallelism** | Multiple requests/connections/workers | Leverages I/O overlap, multiple CPUs/nodes | Fixed completion order or race freedom |
| **Single atomic Redis command** | E.g., `INCR`, `SET NX` | Protects that command's own effect in Redis | Read-modify-write sequence `GET → app edit → SET` |
| **MULTI/EXEC or Lua** | Grouped commands/logic in Redis per semantics | Prevents other clients interleaving during execution on one server | Rollback on all errors, absolute durability, or DB atomicity |
| **Authoritative source transaction** | Business invariants inside that transaction | Checks and writes under DB guarantees | Simultaneous atomic updates to Redis, Caffeine, or CDN |

**Counterexample:** pipelining:

~~~redis
GET inventory:42
SET inventory:42 0
~~~

Grouping two commands to save a round trip does not mean the client read the value and used it to issue a conditional SET. If logic must decide `SET` based on `GET`'s result, plain pipelining cannot handle that mid-flight dependency without waiting for the reply or moving logic into a conditional primitive, transaction, or script.

Even when two commands are sent back-to-back in one pipeline, **never assume** they form an atomic read-modify-write.

## 3. Three Timelines Showing the Difference

### A. Sequential Sends: Multiple Round Trips

~~~mermaid
sequenceDiagram
    participant A as Client
    participant R as Redis
    A->>R: SET k1 v1
    R-->>A: OK
    A->>R: SET k2 v2
    R-->>A: OK
    A->>R: SET k3 v3
    R-->>A: OK
~~~

The client waits for each reply before sending the next command. When network RTT is high and each command is cheap, most time goes to waiting.

### B. Pipelining: Send First, Read Replies Later

~~~mermaid
sequenceDiagram
    participant A as Client
    participant R as Redis
    A->>R: SET k1 v1
    A->>R: SET k2 v2
    A->>R: SET k3 v3
    R-->>A: OK for k1
    R-->>A: OK for k2
    R-->>A: OK for k3
    Note over A,R: Fewer RTTs, not a transaction
~~~

Replies still must be read and matched to commands per protocol/connection rules. Redis receives commands across many connections; **there is no guarantee** that all pipelined commands execute as an uninterrupted block across all clients.

### C. MULTI/EXEC: Grouping Operations in Redis

~~~mermaid
sequenceDiagram
    participant A as Client
    participant R as Redis
    participant B as Another client
    A->>R: MULTI
    A->>R: SET k1 v1
    R-->>A: QUEUED
    A->>R: SET k2 v2
    R-->>A: QUEUED
    A->>R: EXEC
    Note over R: Redis runs queued commands in EXEC consecutively
    R-->>A: List of results
    B->>R: GET k1
    R-->>B: v1
~~~

The diagram shows one valid schedule, without implying B must wait until EXEC ends before sending commands. The guarantee is that **when EXEC runs the queued commands, other clients' commands do not interleave between them on the Redis server**. Runtime error rollback and updating an external database are separate concerns.

## 4. Batching Has at Least Three Different Meanings

The word **batch** is often overloaded for anything involving "many items," leading to flawed designs.

**Grouping data at the business layer.** Instead of calling `findProduct(id)` 100 times, call `findProducts(ids)` once. If the repository runs `WHERE id IN (...)`, the origin saves parsing and round trips, though results may omit missing IDs, arrive out of order, and require list-size caps.

**One multi-key Redis command.** `MGET k1 k2 k3` folds multiple reads into one Redis command. `MSET k1 v1 k2 v2` folds multiple writes. In Redis Cluster, multi-key commands require keys in the same slot per command/client rules; there is **no** default atomic batch across slots.

**Pipelining multiple commands.** A client sends `SET k1`, `EXPIRE k1`, `SET k2`... without awaiting each reply. This trims network overhead yet **does not merge them into one atomic command**.

| Scenario | Candidate Mechanism | What to Check |
| --- | --- | --- |
| Read 100 related keys on one Redis node | `MGET` or pipelined GETs | Key slots, payload size, batch limits |
| Write 10,000 entries with varying TTLs | Pipeline `SET ... EX` | Per-command replies, retries, and memory |
| Update two fields that must stay consistent | Transaction/script or one atomic structure | Server/slot scope, errors, conflicts |
| Compute 100 independent charts | Batched queries and/or worker pool | CPU/DB concurrency and tail latency |
| Conditional quota update | Atomic command/transaction at authoritative source | Not merely pipelined GET/SET |
| Warm a large dataset | Batch + rate limit + coordination | Avoid duplicate loading by multiple workers |

### Why `MSET` Differs from Pipelined `SET`s

On a single Redis server, `MSET` is **one command** whose key updates take effect atomically under Redis semantics. A pipeline of separate `SET` commands **receives no guarantee** that "all keys appear together at once" merely because they were sent back-to-back.

However, `MSET` **does not accept per-key TTLs in the same command**. When distinct expirations are needed, pipeline `SET key value EX seconds`, or use a script/transaction when cross-key atomicity within supported scope is genuinely required. Never drop expiration rules merely for `MSET`'s convenience.

## 5. RTT Cost Model: Why Pipelining Often Boosts Throughput

Suppose RTT between app and Redis is **3 ms**, and each Redis op takes ~**0.1 ms** of server work under light load. These are **hypothetical illustrative numbers**, not benchmarks.

With **100 commands** sent sequentially awaiting each reply, simplified duration is:

\[
T_{\mathrm{sequential}}\approx 100(3+0.1)=310\ \mathrm{ms}.
\]

Sending the same 100 commands via one pipeline, omitting bandwidth limits, buffering, queues, and decode costs:

\[
T_{\mathrm{pipeline}}\approx 3+100(0.1)=13\ \mathrm{ms}.
\]

Idealized speedup is roughly \(310/13\approx23.8\times\) for **completing one batch**, which does not mean Redis executes each command 23.8x faster. The server still performs all 100 commands' work. Once Redis CPU, network throughput, or output buffers saturate, gains shrink.

| Hypothetical Setup | Batch RTT Waits | Total Server Work | Simplified Duration |
| --- | ---: | ---: | ---: |
| 100 commands sequential | 100 trips | 10 ms | ~310 ms |
| 2 pipelines × 50 commands, sequential | 2 trips | 10 ms | ~16 ms |
| 1 pipeline × 100 commands | 1 trip | 10 ms | ~13 ms |

**Caution:** servers may stream packets, clients may cap in-flight commands, and commands vary in cost. Table numbers simply highlight RTT weight and show where to measure.

### Bigger Batches Are Not Always Better

Pipelining 100,000 commands can:

- Swell client and Redis buffers while replies await reading.
- Inflate response lists, straining memory and GC.
- Delay per-item error detection; some commands succeed before the client learns others failed.
- Hog bandwidth and worsen p99 for interactive requests.
- Complicate retries or cause timeouts when it is unclear how many commands ran.

Size batches by **bytes, command count, execution time, reply volume, and SLOs**, not "bigger is better."

## 6. Parallelism: Concurrent Progress Does Not Mean Simultaneous Completion

**Parallelism** in an application can involve multiple threads, async requests, connections, or workers handling independent shards. For I/O-bound work, concurrency lets one task progress while another awaits the network. For CPU-bound work, match CPU cores/workers appropriately; spawning excessive threads creates no extra CPU.

~~~mermaid
flowchart LR
    Q["100 independent requests"] --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    Q --> W4["Worker 4"]
    W1 --> R["Redis or DB"]
    W2 --> R
    W3 --> R
    W4 --> R
    R --> O["100 results; completion order may differ"]
~~~

Differences from pipelining:

| Criterion | Pipelining on One Connection | Multiple Parallel Workers/Connections |
| --- | --- | --- |
| Primary mechanism | Cuts per-reply RTT waits | Increases in-flight/overlapping work |
| Ordering | Replies match command order on connection | Completion order can invert |
| Connections | Can use a single connection | Usually multiple connections or tasks |
| Bottlenecks | Output buffers, network, server work | Thread/connection pools, origin resources |
| Risks | Oversized batches, hard partial-success triage | Overload, contention, deadlocks, retry storms |
| Atomicity | Not automatically provided | Not automatically provided |

Redis executes commands under sequential command semantics at the server, even when newer Redis versions add I/O threads for networking. **Concurrent clients do not split a single command's compute across cores to run faster**, and parallel commands still share CPU/network/node limits.

### Why Adding Workers Can Slow the Whole System Down

Once worker count exceeds Redis or DB capacity:

- Server and client queues grow; requests wait longer for connections.
- CPU climbs from context switching, serialization, callbacks, and GC.
- Hot keys suffer heavier contention; lock retries add extra load.
- Concurrent timeouts and retries amplify QPS spikes further.
- Batches across many workers strain bandwidth and memory simultaneously.

Treat **concurrency as a budget**, not a knob always turned up until CPU hits 100%.

## 7. Differences Among Concurrency, Parallelism, and Atomicity

In conversation, "parallel processing" is sometimes used loosely for both **concurrency** (multiple tasks making interleaved progress) and **parallelism** (truly executing simultaneously across resources). With Redis/caches:

- Two requests arriving together are **concurrent** even when Redis runs their commands consecutively at one execution point.
- Two CPU workers processing independent datasets simultaneously are **parallel**.
- `INCR counter` is atomic in Redis under its command semantics regardless of how many concurrent clients call it.
- `GET counter → add 1 in Java → SET counter` is **not atomic**, even when executed sequentially inside **a single request**.

**Lost update race**:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Redis
    A->>R: GET counter
    R-->>A: 10
    B->>R: GET counter
    R-->>B: 10
    A->>R: SET counter 11
    B->>R: SET counter 11
    Note over R: Two increments yield 11 instead of 12
~~~

Replaced with two `INCR counter` commands, Redis advances the value from 10 to 12 without losing an update, provided both commands are accepted and succeed on the same key. **`INCR` is an atomic primitive**, eliminating the Java-side GET.

Never say "Redis is thread-safe so GET-then-SET is safe": **per-command** safety does not span **two separate network round trips**.

## 8. Atomicity Must Specify an Explicit Scope

| Boundary | Example | Guarantee You Can Claim | Limitations |
| --- | --- | --- | --- |
| Single Redis command | `INCR`, `SET NX`, `MSET` same slot | Effect cannot be interleaved mid-operation | Not atomic with DB or external APIs |
| Redis MULTI/EXEC | Queued commands run at EXEC | EXEC commands run back-to-back in Redis | Does not roll back succeeded commands on runtime errors |
| Redis Lua/Function | Server-side read, check, write | Runs atomically relative to other commands per server semantics | Long scripts block server; not a DB transaction |
| DB transaction | `UPDATE ... WHERE`, constraints/tx | Invariants inside DB boundary per isolation level | Does not auto-sync cache/CDN |
| Caffeine atomic loader | `cache.get(key, loader)` | Coordinates miss/load per key inside one cache instance | Not distributed single-flight |
| Distributed lease | Key/shard lock with TTL | Restricts owner while lease stays valid | Old worker can continue after lease expires |

**Atomic does not mean durable.** A group of commands can appear atomic to observers while still requiring persistence design, crash recovery, Redis replication/failover handling, and confirmation of whether the client received the reply.

**Atomic also does not automatically mean "all-or-nothing on every failure type."** Redis MULTI/EXEC has no SQL-style rollback for runtime errors on individual commands; meanwhile, database, queue, and Redis operations never share a transaction without an explicit coordination protocol.

## 9. MULTI/EXEC: Prevents Interleaving, Not Equal to SQL Transactions

Updating two Redis keys on the same server/slot:

~~~redis
MULTI
SET product:{t7:42}:price 120000
SET product:{t7:42}:version 8
EXEC
~~~

After `MULTI`, commands queue up, and Redis runs them in `EXEC` without interleaving other clients' commands during that execution block. In Redis Cluster, transaction keys must reside in a supported slot—for instance, using the same hash tag `{t7:42}` to co-locate both keys.

Distinguish three error classes:

1. **Queue-time errors:** certain errors while queueing commands cause `EXEC` to reject executing the transaction per Redis rules.
2. **Runtime errors during EXEC:** a command may fail on wrong type or runtime condition while other commands **still execute**; Redis does not automatically roll back completed changes.
3. **Communication errors:** client timeout before receiving `EXEC`'s reply does not prove commands failed to run; blind retries can duplicate side effects.

### MULTI/EXEC Cannot Perform Read-Dependent Check-and-Modify

A `GET` queued inside `MULTI` does not send its value back to Java **before** `EXEC` so Java can decide which command to enqueue next. If you need "update only if version still equals 7", use a **conditional primitive**, **`WATCH`**, or **Lua** per appropriate semantics.

### WATCH: Optimistic Concurrency Before EXEC

~~~text
WATCH product:{t7:42}:version
GET product:{t7:42}:version       -> 7
# Application verifies value matches condition.
MULTI
SET product:{t7:42}:price 120000
SET product:{t7:42}:version 8
EXEC
# If the watched key changed under WATCH rules before EXEC:
# the transaction is aborted; application must re-evaluate.
~~~

Implement bounded abort/retry loops and never mix connections across `WATCH`/`MULTI`. `WATCH` monitors only registered keys and creates no constraint across external DB or API updates. If an invariant spans multiple keys, include the **entire state set to guard**.

## 10. Lua: Atomic Read–Check–Write, Though Not Free

When logic must check and write in Redis as one unit, a **Lua script** can fit better than separate client GET and SET calls:

~~~lua
-- KEYS[1]: quota key sharing one Redis slot
-- ARGV[1]: requested units to consume; ARGV[2]: limit
local requested = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not requested or requested <= 0 or not limit then
    return redis.error_reply("invalid arguments")
end
local used = tonumber(redis.call("GET", KEYS[1]) or "0")
if used + requested > limit then
    return 0
end
redis.call("SET", KEYS[1], used + requested)
return 1
~~~

For a quota key where **Redis is the approved authoritative store for that value**, the script fuses read–check–write so no client interleaves in between. If the value is merely a cache of an authoritative DB quota, however, a Lua script **does not** make Redis the authoritative source of truth for DB quotas.

Also manage:

- **Quota window TTL:** if periods reset, the script must initialize/expire windows consistently. The snippet above omits expiration.
- **Idempotency:** after a timeout, retrying the same consumption call can deduct twice without an idempotency key/reconciliation.
- **Execution budget:** slow scripts block Redis from serving other commands; never run large queries or loops in Lua.
- **Cluster hash slots:** multi-key scripts must respect single-slot constraints and Redis Cluster rules; never access undeclared dynamic keys outside `KEYS`.
- **Versioning/script deployment:** manage code, errors, inputs, and tests like production code.

Lua/Redis Functions cut round trips **and** provide server-side atomicity within scope, yet that does not mean every batch should become a script, or that scripts raise throughput when Redis is already CPU-bound.

## 11. Redis Cluster: Multi-Key Atomicity Trades Off Against Co-Location

Redis Cluster maps keys to **16,384 hash slots**. Multi-key commands, transactions, or scripts must operate on keys in the same slot. For example:

~~~redis
MGET product:{t7:42}:price product:{t7:42}:version
MSET product:{t7:42}:price 120000 product:{t7:42}:version 8
~~~

Both keys share hash tag `{t7:42}` and land in the same slot. Conversely:

~~~redis
MGET product:{t7:42}:price product:{t7:43}:price
~~~

uses different tags that may map to different slots, violating cluster multi-key constraints—causing `CROSSSLOT` or forcing the client to split requests. When a client splits `MGET` across slots, there is **no longer an atomic cross-slot snapshot**.

### Never Force an Entire Tenant into One Slot Just for MGET

~~~text
product:{tenant:t7}:1
product:{tenant:t7}:2
product:{tenant:t7}:3
...
~~~

All keys sharing `{tenant:t7}` map to one slot. For large tenants, this creates a **hot slot** even when other primaries sit idle. Redis cannot automatically split one hot slot across two primaries.

Key design must balance:

- Which keys genuinely need **multi-key atomicity**?
- Can they be grouped by the **smallest entity or invariant unit** instead of an entire tenant?
- When reading independent entities, is **per-slot batching/pipelining** enough to trim network hops without co-location?
- When changing key formats, do you need **versioned namespaces, dual-reads, invalidation, and migration**?

**Multi-key atomicity trades off against load distribution.** Never "fix CROSSSLOT" with a global hash tag at the cost of a physical bottleneck.

## 12. Spring Data Redis: Pipeline Example and Real Limits

An illustrative Spring Boot example using `RedisTemplate<String,String>` and `RedisCallback`. Assume UTF-8 keys/values and a 120-second TTL per entry:

~~~java
Map<String, String> batch = Map.of(
        "product:v3:t7:42", "view-42",
        "product:v3:t7:43", "view-43");

List<Object> results = redisTemplate.executePipelined(
        (RedisCallback<Object>) connection -> {
            for (var entry : batch.entrySet()) {
                byte[] key = entry.getKey().getBytes(StandardCharsets.UTF_8);
                byte[] value = entry.getValue().getBytes(StandardCharsets.UTF_8);
                connection.stringCommands().setEx(key, 120, value);
            }
            return null; // Pipeline callback does not return results directly.
        });
~~~

Production code requires matching **serializers/key prefixes** with the read path and properly decoding `executePipelined` results. This shows *sending multiple commands in one batch*, not a transaction. APIs with `multi` or `pipeline` in their names carry distinct semantics; verify your exact provider/driver.

**Key points:**

1. Always inspect per-command results; never assume the whole batch succeeded simply because no exception was thrown.
2. `SET EX` attaches TTL per key; switching to `MSET` can drop TTL policies unless handled separately.
3. On Redis Cluster, account for slot mapping, how the driver routes pipelines, and errors when multi-key ops span slots.
4. Bound large batches by **command/byte count**, flush interval, and in-memory reply count.
5. Client timeouts leave **partial/unknown** state; retry using idempotent keys/values or version/conditional publishes rather than arbitrary side effects.

### Multi-Key Read Path with `multiGet`

~~~java
List<String> keys = List.of(
        "product:{t7:catalog}:42",
        "product:{t7:catalog}:43");

List<String> views = redisTemplate.opsForValue().multiGet(keys);
// Each position can be null if the key is absent;
// result order matches input keys per API contract.
~~~

The example uses a shared hash tag so a multi-key command works in Cluster—**not a recommendation to co-locate an entire catalog into one slot**. For multi-tenant, widely distributed keys, consider per-slot batching or single-key APIs, weighing cost against consistency needs.

## 13. Caffeine: Atomic Loading Is Not Bulk Loading or Parallelism

Local **Caffeine** caches are API thread-safe, yet usage pattern determines whether duplicate source loads occur.

~~~java
// Separate operations: two threads missing together can both load.
ProductView value = cache.getIfPresent(key);
if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}
~~~

~~~java
// Within one cache instance, per-key get/load coordinates atomically.
ProductView value = cache.get(key, repository::load);
~~~

`cache.get(key, loader)` coordinates value computation per key within that single cache instance; it does not deduplicate across JVMs, nor merge a DB load and Redis SET into one transaction.

**Bulk loading** is distinct: for multiple keys, `getAll` or a `LoadingCache` bulk loader can combine source work into one batch query. Understand exact semantics for missing keys, loader exceptions, and cache population. Never treat `getAll` as an automatic transaction across all keys.

With **`AsyncLoadingCache`**, multiple async tasks run concurrently; it does not grant infinite concurrency, and callers can share one future for the same key per API contract. Executors, connection pools, and in-flight caps are still required.

**Spring Cache `@Cacheable(sync = true)`** likewise provides neither batching nor distributed atomicity. It asks the underlying provider to coordinate per-key loads where supported. Check your `CacheManager`'s actual semantics rather than guessing from the annotation name.

## 14. The Database and Redis Do Not Share an Atomic Boundary

Suppose an order service runs:

~~~text
1. UPDATE database inventory: available = available - 1
2. SET cache:inventory:42 = newValue
3. Publish OrderConfirmed event
~~~

Even if Step 2 is an atomic `SET` and Step 3 pipelines with other Redis commands, **the three steps do not form a distributed transaction**. The DB can commit and Redis time out, or Redis `SET` succeeds while event publishing fails.

For critical decisions, enforce conditions and writes inside the **authoritative source**:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

Check updated row counts, transaction boundaries, and idempotency rules in the owning service. Post-commit, cache invalidation/refresh can run via suitable events/outbox; cache failures must never allow overselling inventory.

| Goal | Mechanism to Use | Do Not Substitute With |
| --- | --- | --- |
| Reserve stock only if enough remains | Conditional UPDATE/transaction at origin | Redis pipelined GET/SET |
| Cut RTT setting 10,000 cache entries | Batched Redis pipelining | One giant global Redis transaction |
| Keep a metadata group consistent in Redis | MULTI/EXEC or same-slot script | DB transaction guaranteeing across Redis |
| Prevent lost events after DB commit | Transactional outbox or durable relay | `MSET` or `@CachePut` |
| Prevent stale cache writes after invalidation | Version/generation, conditional publish | Simply adding parallel workers |
| Cut duplicate loads in one JVM | Caffeine atomic loader | Redis distributed lock for everything |

**Even reading the authoritative source is insufficient** if `SELECT` and `UPDATE` are separated under concurrency (TOCTOU). Protect the **entire decision and mutation** within a defined boundary.

## 15. Pipelining and Parallelism During a Cache Stampede

A hot key just expired; 200 requests simultaneously want the value. Three actions superficially sound like "speedups" yet behave very differently:

1. **Pipeline 200 Redis GETs:** cuts round trips for 200 keys from one client holding keys to read, yet when all 200 miss, it does not merge the **200 subsequent DB queries**.
2. **200 parallel workers:** spikes origin QPS, saturating DB connection pools and worsening p99.
3. **Per-key single-flight/locking:** requests for the same key share one loader's outcome within the coordination scope; this actually eliminates **duplicate source loads**.

~~~mermaid
flowchart TD
    R["200 callers ask for key K"] --> M{"Cache MISS"}
    M -->|"Uncoordinated"| P["200 concurrent DB loaders"]
    P --> F["DB QPS and pool contention spike"]
    M -->|"Single-flight on K"| L["One active loader in coordination scope"]
    L --> W["Remaining callers wait with deadline"]
    L --> C["Cache SET K with TTL/version"]
    C --> W
~~~

In Caffeine, single-flight spans one cache instance. Across multiple Spring Boot instances missing Redis together, **distributed load coordination** may be needed if metrics prove it. When using Redis leases, enforce token-safe release, timeouts, backoff, and stale-writer guards upon lease expiry. Never turn a lock key into a hot slot by spinning aggressively on `SET NX`.

**TTL jitter** spreads expiration times across many keys; it does not replace single-flight on a single hot key. Pipelining can speed up warming many keys, yet faster bulk loading itself can cause **synchronized expiration waves** under a fixed TTL.

## 16. Resource Budget Model and Batch Sizing

A proper pipeline balances time, memory, network, and freshness:

| Variable | Symbol | Effect |
| --- | --- | --- |
| Commands/batch | \(B\) | Larger B amortizes RTT further, raises buffer/recovery cost |
| Avg command+reply size | \(S\) | \(B\times S\) approximates per-batch payload |
| Network RTT | \(R\) | Amortized across the pipeline |
| Server work per command | \(c\) | Not eliminated by pipelining |
| Concurrent batches | \(P\) | Can increase server load and queueing latency |
| Arrival rate | \(\lambda\) | Exceeding capacity causes queues/timeouts |
| Mean response time | \(W\) | Relates to active/in-flight work |

A simplified single-batch model:

\[
T_{\mathrm{batch}}\approx R+B\,c+T_{\mathrm{serialize}}+
T_{\mathrm{networkBytes}}+T_{\mathrm{queue}}.
\]

If each command+reply averages **4 KiB** and a pipeline sends **2,000 commands**, exchanged payload already reaches ~**8 MiB** ideally, excluding buffer/metadata overhead. No universal optimal `B` fits every system.

### Little's Law and the Risk of Excessive Parallelism

For a stable system, the average relationship is:

\[
L=\lambda W
\]

where \(L\) is average requests inside the system, \(\lambda\) is completion/request throughput, and \(W\) is average residence time. Raising concurrency once the server saturates increases \(W\) and \(L\) without proportional throughput gains.

This is not a direct formula for thread-pool sizing; inspect queues, connection utilization, and latency distributions to pick limits. Never spawn thousands of workers simply because pipelines can dispatch thousands of commands.

## 17. Handling Errors and Unknown Outcomes in Batches

| Situation | Batching / Pipelining | Parallelism | Atomic Operations |
| --- | --- | --- | --- |
| Redis command returns type error | Some replies error while others succeed | Workers fail independently | Depends on primitive; MULTI does not roll back runtime errors |
| Client times out mid-flight | Unclear which commands reached server if replies are incomplete | Many tasks left in unknown state | Server atomicity does not guarantee client knows outcome |
| Redis failover | Batch may require reprocessing | Concurrent retries cause load storms | Durability/replication depend on config, not atomicity alone |
| A key does not exist | `MGET` returns null at that slot | Multiple loaders may query source | Negative cache must distinguish MISS vs. NOT_FOUND |
| Non-idempotent command | Retrying `INCR` can double-count | Re-running tasks duplicates side effects | Per-call atomicity does not ensure exactly-once |
| Oversized batch | Output buffers/memory/latency surge | Interactive traffic gets pushed behind | Long transactions/scripts can block the node |
| Origin changes mid-sequence | Pipeline can observe two versions across timestamps | Workers read different snapshots | Requires atomic read/check/write or contractual versioning |

### Why Retrying `SET` Is Usually Safer Than Retrying `INCR`

`SET key value` with the same key/value is **idempotent regarding that key's final state** when no concurrent updates occur; yet if the origin/version changed, retrying an old `SET` can still **overwrite v2 with v1**. Under concurrent writes, use version checks or conditional publishes.

`INCR counter` is non-idempotent: resending after a timeout can increment again. If that tracks quota consumption or a consequential transaction, enforce an **idempotency key** and matching atomic constraints.

Never equate "atomic command" with "safe to retry."

## 18. Benchmark Design: Separate Throughput, Latency, and Correctness

Benchmarks should compare at least four setups:

- **A — Sequential:** each request awaits every Redis reply.
- **B — Pipelined:** same commands and data, sent in an appropriate batch size B.
- **C — Parallel:** multiple workers/connections without pipelining or at fixed pipeline size.
- **D — Atomic logic:** primitives/transactions/scripts needed to uphold invariants under the same business workload.

Never compare the total time of a 100-command pipeline against one isolated GET and claim pipelining is faster "per operation." State units explicitly: **items/s, batches/s, request latency, end-to-end completion time, or cost/request**.

### Workload Matrix

| Dimension | Values to Test | Why |
| --- | --- | --- |
| Items/batch | 1, 10, 100, 1,000, 5,000 | Locate where pipeline gains plateau |
| Concurrent workers | 1, 2, 4, 8, 16... | Detect queueing/contention |
| Key distribution | Uniform, Zipfian/hot keys | Hotspots and lock contention |
| Value size | 100 B, 4 KiB, 64 KiB | Network/serialization/GC |
| Cache hit rate | High, low, negative misses | Origin path impact varies |
| RTT | Localhost, same AZ, cross-region | Pipelining sensitivity to RTT |
| Failures | Timeouts, network drops, Redis failover | Verify partial/unknown handling |
| Consistency | Concurrent writes, invalidations | Catch races and stale publishes |

Measure **Redis CPU, memory, commands/s, network, output buffers, server p95/p99, client queues, connection pools**, plus DB metrics. At the API, measure **end-to-end p50/p95/p99, error rate, source QPS, stale-read rate, and duplicate effects**.

Never ramp load endlessly while averaging only fast successful requests—report queueing and timeout latencies clearly without stripping failures.

## 19. Concurrency Tests: Proving the Three Properties Are Independent

### A. Pipelining Speeds Things Up Without Atomicity

1. Run two clients A and B accessing Redis under interleaved reads/writes.
2. Have A pipeline multiple `SET`s to independent keys without `MULTI/EXEC`.
3. Have B repeatedly inspect those keys' states.
4. Observe a schedule where B reads a **partial** pipeline result; use proxy hooks or controlled timing if needed.
5. Re-run using an appropriate same-slot primitive/transaction if consistent multi-key observation is required.

### B. Parallelism Causes Lost Updates

1. Initialize a counter to 0.
2. Launch 100 workers running `GET → +1 → SET` behind a barrier to trigger races.
3. Observe the final value can be **less than 100**.
4. Replace each workflow with one `INCR`; verify the result reaches 100 when every command succeeds once with no external interference.
5. Simulate timeouts/duplicate retries to show why **`INCR` is atomic yet not exactly-once**.

### C. MULTI/EXEC and Runtime Errors

1. Queue two commands in a transaction: one valid, one triggering a runtime error.
2. Execute `EXEC` and inspect each command's reply.
3. Verify the valid command's change persists; Redis does not auto-rollback like SQL transactions.
4. Rewrite to validate conditions upfront or use a suitable primitive; still test races against concurrent clients.

### D. Lua and Contention

1. Run conditional update scripts on the same key from multiple clients.
2. Observe conditions enforced **inside Redis** rather than split GET/SET across the client.
3. Run an artificially heavy script in a test environment; measure impact on unrelated requests and p99.
4. Set a script execution/complexity budget rather than treating scripts as free.

### E. Cluster and `CROSSSLOT`

1. Create keys spanning multiple hash slots.
2. Attempt a multi-key command requiring one slot; confirm the resulting error/handling.
3. Compare against small groups co-located via hash tags.
4. Measure load skew when using one tenant-wide hash tag to demonstrate hot-slot risk.
5. Pipeline commands per slot in the client; never mistake the batch for a single transaction.

### F. Batch Failures and Retries

1. Send 1,000 pipelined `SET`s and drop the connection mid-batch.
2. Inspect actual key state alongside missing replies.
3. Retry using idempotent keys/versions and verify final state.
4. Change some commands to `INCR` to demonstrate duplicate side-effect risk on retry.
5. Limit concurrent retry workers to prevent retry storms.

Tests must assert **origin and cache state, caller outputs, observed ordering, and side-effect counts**, not execution speed alone.

## 20. Case Study: Refreshing 50,000 Products Across Redis Cluster

A system has **8 Spring Boot instances**, Redis Cluster, Caffeine L1 per JVM, and a product data source. On each deployment, it must load 50,000 product views within 60 seconds without overwhelming the source.

**Initial design:**

~~~text
for product in allProducts:
    redis.SET(productKey, productValue)
    redis.EXPIRE(productKey, 300)
~~~

Each product sends two sequential Redis commands (`SET` then `EXPIRE`), with zero coordination across the eight instances. Crashing between `SET` and `EXPIRE` leaves **entries with no TTL**. Note this is an **atomicity bug between `SET` and `EXPIRE`**, not merely a network bottleneck.

**Layered improved design:**

1. **Fix the primitive:** use `SET key value EX 300` so value and TTL are written **in one Redis command**, closing the `SET`-without-`EXPIRE` window.
2. **Bounded batching:** pipeline batches of ~200–500 `SET`s; measure network, memory, and p99. Never assume pipelining publishes all 50,000 entries atomically.
3. **Do not multiply origin work by instance count:** one coordinated job or leased shards with idempotent checkpoints, rather than eight JVMs reading the whole dataset redundantly.
4. **Budgeted parallelism:** cap active shards and rate-limit the source. Partition batches by key/slot or source partition.
5. **Dataset consistency:** write into a **generation**-scoped namespace, verify key completeness and source snapshot/version; switch `active-generation` only once `READY` via an atomic conditional publish per store semantics.
6. **Stale-writer protection:** workers from an old generation must be blocked from overwriting a newer version even after a lease expires; verify version/fencing at publish time.
7. **Caffeine L1:** retain only the hot subset per JVM rather than pushing all 50,000 keys into every instance's heap.
8. **Observability:** track source QPS, Redis commands/s, batch completion, p99, memory, retries/partial writes, stale reads, and publish completeness.

~~~mermaid
flowchart LR
    S["Job scheduler"] --> W["Bounded worker pool"]
    W --> D[("Versioned product source")]
    W --> P["Batched pipelined SET EX"]
    P --> R[("Redis staging generation V")]
    R --> C["Verifier: completeness and TTL"]
    C --> A["Atomic conditional publish pointer"]
    A --> U["Readers use READY generation"]
~~~

**Keep responsibilities clear:** pipelining writes 50,000 entries faster; the worker pool parallelizes independent shards; `SET EX` binds value and TTL atomically; conditional publish guards the **active-state transition**. No single technique solves the whole problem alone.

## 21. Pre-Optimization Decision Matrix

| Design Question | Starting Mechanism | What to Verify |
| --- | --- | --- |
| Many small commands dominated by RTT? | Bounded pipelining | Buffers, p99, partial failures |
| Reading many independent keys? | `MGET` if valid, or per-slot batch/pipeline | Ordering, missing keys, cross-slot |
| Independent jobs that can overlap? | Worker pool/async with concurrency budget | Queues, CPU, pools, and origin |
| Single key suffering read–modify–write races? | Atomic primitive like `INCR`, Lua/WATCH | Retries, data types, semantics |
| Redis metadata group needing joint update? | `MULTI/EXEC` or same-slot Lua | Runtime errors, failover, durability |
| Keys spanning different slots? | Redefine atomic boundary or data model | Never assume cross-slot atomicity |
| Workflow spanning Redis and DB? | Enforce invariants at origin; outbox/relay if needed | No automatic cross-system transaction |
| Same-key loader stampede? | Local Caffeine single-flight; distributed coordination if needed | Never use pipelining as a lock |
| Bulk warm-up needing speed and version safety? | Batch + bounded workers + generation/publish | Completeness, TTL, stale writers |
| Redis/DB overloading as workers scale? | Rate limit, lower concurrency, sane batching | Throughput, latency, and failure rates |

### Pre-Deployment Checklist

- **Unit of optimization:** cutting RTT, raising items/s, or protecting an invariant?
- **Dependencies:** does a later command depend on an earlier reply? If yes, plain pipelining is insufficient.
- **Data boundaries:** single key, single hash slot, single DB transaction, or multiple systems?
- **Sizing:** what are the batch command/byte caps, active worker count, and memory budget?
- **Failures:** if half a batch succeeds and the client times out, how is state reconciled?
- **Retries:** are commands idempotent; are idempotency keys and versions blocking stale writes?
- **Correctness:** does server atomicity actually protect the required business invariant?
- **Freshness:** how do TTL, eviction, invalidation, and read replicas affect results?
- **Costs:** does it genuinely cut source QPS/p99 or merely shift load to Redis/network?
- **Testing:** have you injected interleavings and faults, not just measured happy paths?

## 22. Self-Check Questions and Exercises

1. Why can a pipeline of 100 `SET` commands run faster than sequential sends yet fail to guarantee all 100 keys appear atomically?
2. Compare `MGET`, pipelined GETs, and parallel GET workers across round trips, result scope, and ordering.
3. Why does `MSET` on one server differ from pipelining multiple `SET`s when another client observes state?
4. On Redis Cluster, what constraints affect multi-key `MGET` or `MULTI/EXEC`? Why should you avoid forcing an entire tenant into one hash tag?
5. Given 3 ms RTT, 0.1 ms/command server work, and 100 commands: estimate sequential vs. single-pipeline duration, then list the model's limitations.
6. Two clients both run `GET counter=10` then `SET 11`. Which parts are thread-safe/atomic and which suffer lost updates?
7. Why can concurrent workers calling `INCR` preserve exact counts for executed calls, yet retrying after a timeout still double-count?
8. Does `MULTI/EXEC` roll back succeeded commands when another command fails at runtime?
9. If you must `GET` a version and `SET` only when it matches, how do `WATCH` or Lua solve this?
10. Why can Lua simultaneously cut RTT and preserve server atomicity yet still risk hurting p99?
11. Does `@Cacheable(sync = true)` provide batching or distributed atomicity across all JVMs?
12. With a 2,000-command batch averaging 4 KiB per reply, what memory and network considerations apply?
13. If a pipelined `SET` batch loses replies mid-way, what state must be verified before retrying?
14. Design a warm-up for 50,000 keys with TTL, sharding, version/generation, and `READY` publication; specify which operations are atomic.

## 23. Conclusion: Pick the Right Tool for the Measured Goal

**Batching** reduces round trips and overhead, especially when many tiny commands are RTT-bound. **Parallelism** lets independent tasks progress concurrently, provided concurrency is capped by Redis, database, and network capacity. **Atomicity** protects an operation or invariant inside a defined boundary; it never emerges merely from sending commands in one batch or at the same time.

In **DATA_CACHING**, combine mechanisms deliberately: Caffeine atomic loaders against duplicate JVM loads, Redis pipelining/`MGET` for suited batches, `SET EX` or scripts/`MULTI`/`WATCH` when guarding state, and Spring Cache/Spring Data Redis strictly per their real semantics. For high-consequence business rules, enforce invariants at the authoritative source rather than treating pipelines or Redis caches as database transactions.

**Sound optimization lowers latency and operational cost while proving what is atomic, what simply runs faster, which outcomes become ambiguous on failure, and how freshness, capacity, and correctness are preserved.**
