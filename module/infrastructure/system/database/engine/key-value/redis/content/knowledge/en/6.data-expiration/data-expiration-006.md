# Active and Passive Expiration Mechanisms in Redis

## 1. Why Does Redis Need Two Expiration Mechanisms?

Redis stores key–value data, supporting String, Hash, Set, Sorted Set, Streams, and many other structures. In caches, sessions, one-time verification codes, or temporary data, each key can be assigned a **TTL (time to live)** to bound its lifetime. Yet TTL poses two distinct problems:

1. **Correctness on access:** a key past its expiration must not be returned as valid data.
2. **Resource reclamation:** memory occupied by expired keys must be freed even if no user ever reads those keys again.

Redis solves this with two complementary mechanisms:

- **Passive expiration (lazy expiration):** when an operation touches an expired key, Redis detects that the deadline has passed and treats the key as no longer existing.
- **Active expiration:** Redis periodically samples keys with expirations and deletes expired ones even when nobody accesses them.

Because both mechanisms run concurrently, a `GET` returning `nil` does not tell you whether the key was already removed earlier by active scanning or just caught as expired during access. This distinction is essential when designing caches, monitoring memory, and diagnosing performance.

**Learning Objectives**

- Distinguish when a key **logically expires** from when Redis **reclaims memory**.
- Explain passive expiration and how Redis actively scans keys with TTLs.
- Work with `EXPIRE`, `PEXPIRE`, `TTL`, `PTTL`, `PERSIST`, and `SET ... EX/PX`.
- Read observability metrics related to expiration, distinguishing expiration from eviction.
- Apply TTLs when designing caches, sessions, Java applications, and replicated Redis deployments.

## 2. How Is TTL Stored and Interpreted?

Redis does not require every key to have a TTL. A key without an expiration stays until the application deletes it, overwrites it, eviction selects it, or the server loses data for another reason.

For keys with an expiration, Redis stores an **absolute expiration timestamp** (millisecond precision) alongside the value metadata. Commands like `EXPIRE key seconds` and `PEXPIRE key milliseconds` convert the requested duration into an expiration timestamp. Redis compares this timestamp against the system clock to decide whether the key is still valid.

Timeline example (timestamps for illustration only):

```text
12:00:00.000   SET cache:product:42 "A" EX 10
               └── Expiration deadline = 12:00:10.000

12:00:04.000   GET cache:product:42  -> "A" (still valid)
12:00:10.000   TTL deadline reached
12:00:10.200   No readers; memory may not be reclaimed yet
12:00:11.000   GET cache:product:42  -> nil
               └── Either active scan deleted it earlier,
                   or expiration check ran during GET.
```

An important distinction:

| Concept | Meaning | Guaranteed at exact TTL deadline? |
| --- | --- | --- |
| **Logical expiration** | Clock passed deadline; normal reads must not treat the key as alive. | Expiration is clock-based, but Redis does not provide an exact real-time callback scheduler. |
| **Detection on access** | Redis checks expiration when an operation touches the key. | Happens when the access path checks; the key may already have been deleted beforehand. |
| **Active reclamation** | Server background cycles select and delete expired keys. | Lag depends on load, number of expiring keys, and CPU budget. |
| **Actual memory release** | Memory used by the key is freed or handed to the appropriate allocator/reclamation mechanism. | Depends on deletion method, value structure, allocator behavior, and lazy-freeing configuration. |

TTL is **not automatically refreshed after every read**. A key set with `EX 30` keeps the same deadline after a `GET`, unless the application explicitly extends it with an appropriate command. If *sliding expiration* (extending on user activity) is required, implement an explicit renewal operation and account for possible concurrency races.

## 3. Expiration on Access: Passive Expiration

When processing a key lookup, Redis can compare the key's expiration timestamp against the current clock. If the deadline has passed, the server treats the key as invalid; on a primary, Redis can delete the key inline on this path and return the result appropriate for a non-existent key.

```mermaid
flowchart TD
    A[Application accesses key] --> B{Does key exist in DB?}
    B -->|No| E[Return result for non-existent key]
    B -->|Yes| C{Has TTL and past deadline?}
    C -->|No| D[Process valid key]
    C -->|Yes| F[Apply expiration handling]
    F --> E
```

Example on a standalone test Redis instance:

```redis
SET lab:passive "hello" EX 3
GET lab:passive
TTL lab:passive
```

After more than three actual seconds, run:

```redis
GET lab:passive
EXISTS lab:passive
TTL lab:passive
```

Typical results are `nil` for `GET`, `0` for `EXISTS`, and `-2` for `TTL`. However, this example **does not isolate passive expiration on its own**, because active expiration may already have cleaned up the key before `GET` arrived.

**Advantage:** Redis does not need to scan every key continuously; reads of past-due values still receive non-existent-key semantics. **Limitation:** an expired key that is never accessed again could continue occupying memory until active expiration handles it.

Commands beyond `GET` also evaluate key existence/expiration. When diagnosing behavior, focus on final command semantics rather than assuming only `GET` triggers checks.

## 4. Active Expiration: Background Cleanup

If checks only happened on access, a cache with millions of expired keys that are never read again would hold memory needlessly for a long time. Therefore, Redis runs **active** expiration cycles as part of the server's periodic work.

Conceptually, the process consists of:

1. Sampling keys **that have expiration metadata** from the expiration tracking structure; it does not scan the entire dataset every cycle.
2. Checking sampled deadlines against the current time.
3. Deleting expired keys, updating statistics, and continuing while CPU/time budget remains.
4. Stopping or throttling inspection intensity to avoid consuming too much CPU and delaying command serving.
5. Repeating in subsequent cycles; keys not sampled yet will be handled later or upon access.

```mermaid
flowchart TD
    A[Expiration cycle] --> B[Sample keys with TTL]
    B --> C{Key past deadline?}
    C -->|Yes| D[Delete and update stats]
    C -->|No| E[Keep]
    D --> F{Processing budget left?}
    E --> F
    F -->|Yes| B
    F -->|No| G[End cycle]
    G --> H[Next cycle]
```

This diagram is a conceptual model: Redis uses fast/slow loops and algorithms optimized across versions, not just a single naive fixed loop as illustrated.

### Why Doesn't Redis Scan Every Key Every Millisecond?

Scanning the entire keyspace when key counts are large consumes heavy CPU, increases read/write latency, and scales poorly. Instead, Redis keeps separate TTL metadata and uses sampling/prioritization to detect expired keys. Modern Redis versions improve selection of keys expiring soon; since Redis 6, the active expiration algorithm uses a **radix tree as a hint** to reduce how long expired keys linger before deletion.

Do not assume every key is physically deleted at the exact millisecond of expiration. Reclamation speed depends on how many keys have TTLs, the proportion expired, system load, Redis version, and the work budget allocated to expiration.

### Configuration Affecting CPU Cost

In Redis versions that support it, `active-expire-effort` tunes the effort devoted to active expiration; typical values range from **1–10**, defaulting usually to `1`. Increasing effort can reduce uncollected expired keys, at the cost of Redis spending more CPU on cleanup.

With proper permissions on a test environment:

```redis
CONFIG GET active-expire-effort
CONFIG GET hz
```

`hz` affects the server's periodic task frequency, though you should not interpret it as Redis checking every TTL key every `1/hz` seconds. Parameters and implementations vary by Redis version and managed service provider. Do not raise settings solely because expired keys haven't been swept yet; measure actual state and latency first.

## 5. How Do Passive and Active Work Together?

Both mechanisms serve different goals and operate concurrently on expiring data.

| Criterion | Passive expiration | Active expiration |
| --- | --- | --- |
| Trigger | Operation touching a key checks its expiration. | Periodic background task executed by the Redis server. |
| Requires client access? | Yes, for this mechanism. | No. |
| Scope | Keys targeted by incoming operations. | Keys with TTLs sampled for inspection. |
| Primary purpose | Return correct semantics for invalidated data. | Reclaim memory of keys no longer accessed. |
| Cost | Small overhead on the command execution path. | Consumes CPU budget during expiration cycles. |
| Limitation | Cannot clean up untouched keys. | Does not guarantee deleting every key instantaneously at its deadline. |

Example of a system using Redis to cache search results:

- `cache:search:q1` is accessed continuously. Once its TTL expires, the next access will not receive the stale result; the key may be deleted via passive expiration if not already swept.
- `cache:search:q2` had a 60-second TTL and nobody accesses it again. Active expiration cleans up this key to return memory.
- If a huge batch of keys expire at the same instant, the active loop splits the work according to its budget. Expired keys might not all be reclaimed immediately, yet normal Redis reads will not return them as valid data.

**Key technical distinction:** TTL is a rule about **data validity**; active expiration is the mechanism Redis uses to **sweep overdue data**. Do not rely on physical reclamation timing to schedule a business action at an exact moment.

## 6. Practicing TTL Commands

### Setting Expiration in a Single Write Command

```redis
SET lab:token:1 "abc" EX 60
SET lab:token:2 "xyz" PX 1500
```

`EX` takes duration in seconds; `PX` takes milliseconds. Setting value and TTL in the same command avoids the failure mode where the write succeeds but a separate TTL command fails or the app crashes in between.

Commands to set expiration on an already-existing key:

```redis
SET lab:session:42 "active"
EXPIRE lab:session:42 30
PTTL lab:session:42
PEXPIRE lab:session:42 2500
TTL lab:session:42
```

Redis also supports absolute timestamps with `EXPIREAT` (Unix epoch seconds) or `PEXPIREAT` (Unix epoch milliseconds). This remains Redis key expiration, not a guaranteed callback fired at that timestamp.

### Reading `TTL` and `PTTL` Results

| Return value | Interpretation |
| --- | --- |
| Non-negative number | Remaining time: `TTL` in seconds, `PTTL` in milliseconds. |
| `-1` | Key exists but has no expiration time. |
| `-2` | Key does not exist, including when already past its deadline. |

```redis
SET lab:permanent "value"
TTL lab:permanent
EXPIRE lab:permanent 20
PTTL lab:permanent
PERSIST lab:permanent
TTL lab:permanent
```

`PERSIST` removes an existing expiration while preserving the key's value; `TTL` afterward returns `-1` if the key still exists. Measured remaining time decreases with the clock, so results need not match the initial value exactly.

### Do Overwrites and Updates Preserve TTL?

Operations that modify a value without replacing the entire key, such as `INCR` on a numeric String or `HSET` on a Hash, normally **keep the key's existing TTL**. Conversely, a plain `SET key value` operation **clears the old TTL** when overwriting the value, unless the `KEEPTTL` option is used on a supported Redis version.

```redis
SET lab:counter 10 EX 60
INCR lab:counter
TTL lab:counter
SET lab:counter 20
TTL lab:counter
SET lab:counter 30 EX 60
SET lab:counter 40 KEEPTTL
TTL lab:counter
```

If every login session must expire, design all write and update paths consistently so you do not accidentally turn a TTL-bound session into an indefinitely persistent key.

Expiration commands such as `EXPIRE` support conditions like `NX`, `XX`, `GT`, `LT` on Redis 7.0+. These conditions prevent extending or shortening lifetimes contrary to business rules; always verify server version before using them.

## 7. How Does Expiration Differ from Eviction?

**Expiration** happens because a key's deadline has arrived. **Eviction** is the mechanism Redis uses to select keys to free memory under `maxmemory` pressure according to the configured policy.

| Attribute | Expiration | Eviction |
| --- | --- | --- |
| Reason | Key has passed its expiration time. | Redis must enforce memory limits per policy. |
| Must the key have a TTL? | Yes, to expire automatically by time. | Depends on policy: `allkeys-*` can pick keys without TTL; `volatile-*` only considers keys with TTL. |
| Can it happen with plenty of free memory? | Yes. | Normally tied to `maxmemory` pressure. |
| Can a key vanish before its TTL? | Not from pure expiration. | Yes, if the key is an eviction candidate. |
| Metric to observe | `expired_keys`. | `evicted_keys`. |

For example, a cache key with `EX 300` is not guaranteed to survive the full 300 seconds if Redis uses an eviction policy allowing early removal. Conversely, even under `noeviction`, keys that reach their expiration continue to expire as usual.

```redis
INFO stats
INFO memory
CONFIG GET maxmemory-policy
```

`CONFIG GET` may be restricted on managed Redis services. When investigating cache misses, compare `expired_keys` and `evicted_keys` instead of blaming every disappearance on TTL.

## 8. Replication, Persistence, and Expiration Timing

### Primary and Replica

In Redis replication, the primary decides when keys are deleted due to expiration and **propagates the corresponding delete event to replicas** so their state stays synchronized. Replicas connected to a primary typically do not delete keys on an independent expiration schedule like the primary; however, they can check logical expiration so they do not return stale values on certain read paths.

This reduces the risk of primaries and replicas deleting keys on divergent schedules. If a replica is promoted to primary, it takes over expiration handling. Do not use replication as a timer guaranteeing notifications right when TTL hits 0.

```text
Application ── SET session:42 ... EX 60 ──> Primary
                                               │
                                               ├── Propagates write + TTL metadata
                                               v
                                            Replica

Expires on primary ── deletes key ──> Propagates delete operation to replica
```

### RDB, AOF, and System Clock

Redis persists expiration metadata so keys do not accidentally become permanent after reloading from RDB/AOF. Expirations are stored as absolute timestamps; upon reload, keys already past their expiration should not be restored as valid data. This also means the **server clock is critical**: changing system time or moving data files to a host with a skewed clock can heavily affect expiration timing.

When designing systems, keep clocks synchronized via proper operational tooling, define recovery policies, and test short-TTL data. Key TTL is not a standalone source of truth for legal obligations or workflows requiring exact absolute timing.

## 9. Observing and Diagnosing Expiration Performance

### Metrics to Monitor

```redis
INFO stats
INFO keyspace
INFO memory
```

| Metric group | How to read | Interpretation notes |
| --- | --- | --- |
| `expired_keys` in `INFO stats` | Total keys removed due to expiration over the counter's lifetime. | Cumulative counter, not keys expired in the last second; compute deltas between two samples. |
| `evicted_keys` in `INFO stats` | Number of keys removed due to eviction policy. | Separate from expiration; can rise while TTLs remain. |
| `dbN:keys`, `dbN:expires`, `dbN:avg_ttl` in `INFO keyspace` | Estimates of keyspace size, keys with TTL, and average TTL per DB. | Point-in-time estimates that do not list individual keys. |
| `used_memory` in `INFO memory` | Memory currently used by Redis. | Also depends on data structures, fragmentation, replication buffers, and other components. |
| Server latency / CPU | Use appropriate monitoring tools and latency features. | Correlate with command traffic and overall load; do not infer from a single TTL metric. |

Example sampling `expired_keys` at two timestamps:

```text
t0: expired_keys = 50,000
t1: expired_keys = 53,000
Interval = 60 seconds
Average rate ≈ (53,000 - 50,000) / 60 = 50 keys/sec
```

This only measures the rate of keys **deleted due to expiration** during the window. From it alone, you cannot determine exactly how many keys just passed their TTL, how many were removed actively vs. passively, or how much CPU was spent.

### Can Keyspace Notifications Replace a Scheduler?

Redis can publish *keyspace notifications* for `expired` events when configured, for instance via the `Ex` event flags in `notify-keyspace-events`. A subscriber can observe when a key is deleted due to expiration, but the event fires **when Redis actually deletes the key**, which can lag past the TTL deadline; sometimes active expiration sweeps it before any read occurs.

Pub/Sub notifications offer no durable persistence for disconnected subscribers, making them **unsuitable as a replacement for a durable job queue or scheduler** in workflows requiring exact-once or guaranteed delivery. If a task must run at a scheduled time, use a scheduler/queue with delay handling, retries, and idempotency; TTL's sole job is managing key validity.

## 10. Common Misconceptions

| Symptom or assumption | Problem | Fix |
| --- | --- | --- |
| "If nobody calls `GET`, the key will never be deleted." | Ignores active expiration. | Redis runs background cleanup, even if reclamation is not instantaneous at the deadline. |
| "TTL = 0 means an exact callback fires at that second." | Confuses logical expiration with deletion and notification events. | Never use TTL as a real-time business timer. |
| "After setting `EX 60`, calling `GET` refreshes the TTL." | `GET` does not auto-extend TTL. | If sliding expiration is needed, build an explicit renewal operation. |
| "`SET` on a key with a TTL preserves the old expiration." | Plain `SET` clears the prior TTL when overwriting. | Use `KEEPTTL` where supported and appropriate, or explicitly reapply TTL. |
| "Memory stays high after expiration means Redis is broken." | Active reclamation has lag; allocators and data structures also affect memory. | Track metrics over time alongside workload, version, and configuration. |
| "Every cache miss is caused by TTL." | Eviction, manual deletion, wrong key, wrong DB, or failover can also cause misses. | Compare `expired_keys`, `evicted_keys`, and application access paths. |
| "Just crank `active-expire-effort` to max." | Trades CPU cost for faster sweeps, potentially raising latency. | Measure before and after in an appropriate environment, balancing CPU and latency. |
| "`expired` events are guaranteed on-time triggers." | Deletion timing can lag and Pub/Sub drops missed events. | Use a durable queue/scheduler for business workflows. |

## 11. Practical Cache and Session Design in Java Applications

**Product cache:** suppose a Java application loads product data from the source of truth and wants to cache it for at most 5 minutes. Use a single command setting both value and TTL:

```redis
SET catalog:product:42 "{\"id\":42,\"name\":\"Book\"}" EX 300
```

Access after the deadline produces a cache miss; the app reloads and writes a fresh cache entry. To limit multiple concurrent requests from reloading simultaneously on a miss (*cache stampede*), add synchronization or early-refresh mechanisms. TTL alone does not solve that contention.

**Sessions:** a session key can be given a 30-minute lifetime:

```redis
SET auth:session:123 "opaque-session-value" EX 1800
```

If policy requires sessions to expire after 30 minutes of **inactivity**, valid user activity should extend the TTL; if policy requires ending no later than an absolute time, never extend past that cutoff. Do not rely solely on `expired` event delivery to allow or deny requests; every request must validate session validity directly.

**Jedis/Lettuce:** many Java clients natively support `SET` expiration options. Example synchronous usage with Lettuce (standalone Redis or compatible endpoint, once library and connection are configured):

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;

public class ExpiringCacheExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            String key = "catalog:product:42";
            conn.sync().set(key, "cached-value", SetArgs.Builder.ex(300));

            String cachedValue = conn.sync().get(key); // May be null after expiration.
            Long remainingSeconds = conn.sync().ttl(key);
            System.out.println("value=" + cachedValue + ", ttl=" + remainingSeconds);
        } finally {
            client.shutdown();
        }
    }
}
```

This example demonstrates the TTL API; production projects require TLS, authentication, connection pooling, and environment-appropriate error handling. In Redis Cluster, clients must support slot routing and topology; **active/passive expiration still applies to keys on their owning node**, without altering hash slot rules.

### Avoiding All Keys Expiring at the Exact Same Time

If hundreds of thousands of cache keys are created with `EX 300` in one batch, many keys can expire together after 5 minutes, causing a burst of source-reload requests. Consider adding bounded randomness (*TTL jitter*) for data where permissible, such as choosing TTLs between 270–330 seconds instead of all exactly 300 seconds. This is a **business decision**; never apply random jitter to security tokens or strict deadlines. Jitter spreads out cache refreshes, though it does not guarantee physical deletion at each exact deadline.

## 12. Practice Labs and Self-Check Questions

### Lab A — Observing Logical Expiration

On a test Redis instance, set a key with a short TTL:

```redis
SET lab:expire:a "A" PX 5000
PTTL lab:expire:a
GET lab:expire:a
```

After more than 5 actual seconds, call `GET`, `EXISTS`, `PTTL` and record the outputs. Explain why you cannot tell from `GET` alone whether the key was removed passively or actively.

### Lab B — Comparing Overwrites and In-Place Modifications

```redis
SET lab:expire:counter 1 EX 120
INCR lab:expire:counter
TTL lab:expire:counter
SET lab:expire:counter 5
TTL lab:expire:counter
EXPIRE lab:expire:counter 30
PERSIST lab:expire:counter
TTL lab:expire:counter
```

Explain when results are positive, when they are `-1`, and the difference between modifying a value and overwriting a key. Try deleting the key with `DEL lab:expire:counter`, then verify whether `TTL` returns `-2`.

### Lab C — Reading Metrics

Capture `INFO stats` and `INFO keyspace` at two points separated by a fixed interval. Compute the deltas for `expired_keys` and `evicted_keys`; compare them to distinguish the two causes of key disappearance. Do not attempt to use these numbers alone to measure the passive/active ratio or evaluate CPU without additional metrics.

### Self-Assessment Questions

1. Why can a key past its TTL still occupy memory for some time?
2. How are passive expiration and active expiration triggered differently?
3. A key with `EX 60` is `GET`-ed after 30 seconds. Does Redis automatically extend it by 60 more seconds?
4. How do `TTL` return values `-1` and `-2` differ? Which command removes TTL while keeping the value?
5. Why can `SET key value` after `EXPIRE key 30` strip the TTL?
6. Why can a key with a 300-second TTL disappear before 300 seconds on a server under memory pressure?
7. Why should `expired` keyspace notifications not be used as a system requiring exact-once reminder execution?
8. When increasing `active-expire-effort`, what additional operational metrics should be monitored to evaluate impact?

## 13. Summary

Redis uses **passive expiration** to handle expired keys during access and **active expiration** to proactively reclaim overdue keys even when nobody reads them again. Together, these two mechanisms ensure stale data is no longer served as valid while reducing memory held by unused data.

When designing caches, sessions, and Java applications, set TTLs aligned with business rules, remember that `SET` can clear prior expirations, distinguish `expired_keys` from `evicted_keys`, and never treat physical deletion timing or `expired` notifications as real-time timers. Monitoring CPU, latency, and TTL distributions helps choose expiration settings suited to each Redis deployment's workload.
