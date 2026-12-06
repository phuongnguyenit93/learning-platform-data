# Designing Batch Reads When Keys Span Multiple Nodes

> **Module:** DATA_CACHING · **Chapter:** Distributed Caching
>
> When an API needs to read dozens or hundreds of objects at once, sending sequential `GET` commands to Redis inflates network latency. Switching to `MGET` seems simple, yet in **Redis Cluster**, keys can belong to different **hash slots** and different nodes: a single `MGET` requires all keys to share a slot, unless the client performs *scatter–gather* on the application's behalf. This lesson walks through designing safe batch read paths: canonicalizing and deduplicating keys, grouping by slot/node, dispatching with bounded parallelism, reassembling results in exact order, batch-loading cache misses from the origin, and handling partial failures. The goal remains reducing latency and origin load **without corrupting data, forgetting TTLs, or causing load surges**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how data is distributed across **hash slots** in Redis Cluster and why cross-slot `MGET` can hit `CROSSSLOT`.
2. Distinguish sequential `GET`, same-slot `MGET`, pipelined `GET`, client **scatter–gather**, and origin bulk loads.
3. Design cache keys with intentional **hash tags** to group related keys without creating hot slots/hot nodes.
4. Structure read paths across Caffeine L1, multi-node Redis L2, and authoritative origins: deduplication, accurate key mapping, chunking, bounded concurrency, deadlines, and partial results.
5. Handle slot migrations (`MOVED`, `ASK`), resharding, failovers, replica lag, timeouts, cache misses, cache errors, and not-found outcomes.
6. Apply Java/Spring Data Redis and evaluate client cluster support; know when to group by slot explicitly instead of trusting a `multiGet` call to handle everything.
7. Measure effectiveness via p95/p99, round trips, network bytes, miss amplification, Redis/DB QPS, throughput, freshness, and multi-node load testing.

## 2. Business example: a request reading 120 product cards

Suppose a catalog page needs **120 ProductCards** in one request. Each card may be cached by `tenantId + productId + locale`. The system has Caffeine L1 on each pod, Redis Cluster L2, and an origin database:

~~~text
                   GET /catalog/cards?ids=...
                             |
                          API Pod
                   Caffeine L1 (local)
                             |
               Redis Cluster (distributed L2)
                 /          |           \
             Node A       Node B        Node C
                 \          |           /
                    Origin DB/API on miss
~~~

If we issue 120 sequential `GET`s averaging 1 ms per network round trip, network round trips alone approach 120 ms (an illustrative estimate, **not** a benchmark). Grouping properly and executing with bounded parallelism per slot/node overlaps network hops and lowers latency; total requests/bytes and Redis/DB load still must be measured.

The problem goes beyond "sending fewer commands":

- Duplicate IDs in the request: should not be loaded/cached multiple times.
- Caffeine L1 may partially hit: do not query Redis for keys with valid local hits.
- Redis L2 has keys across **multiple slots**: calling one raw `MGET` for all keys can error.
- Redis may return only existing keys: **nil** is a miss, not a connection error.
- One node fails while others stay healthy: need **per-key** results and a partial-failure policy.
- Origin DB may return rows in a **different order** from the input list.
- Keys across tenants/permissions: must never be mixed merely for query convenience.
- After DB commits, L1/L2 copies may be stale; a batch read is not automatically a consistent snapshot.

**The response contract** must be designed upfront: does the API require all-or-nothing or allow partial results? Must caller ID order be preserved? Are duplicate IDs kept in the output? Are missing items per-item 404 or omitted? Should Redis timeouts fall back to the origin? Only with those answers can you pick the right batching design.

## 3. Redis Cluster distributes keys by hash slot

In standard Redis Cluster mode, the keyspace is divided into **16,384 hash slots**. A key's slot is roughly:

~~~text
slot(key) = CRC16(key bytes or hash-tag bytes) mod 16384
~~~

The cluster assigns slots to primary nodes; slots can move when scaling out/in. A slot's **physical node** can change, yet a key's slot remains deterministically derived from the key itself.

~~~text
product:v2:tenant:42:id:982  -> slot S1 -> primary A
product:v2:tenant:42:id:983  -> slot S2 -> primary C
product:v2:tenant:42:id:984  -> slot S3 -> primary B
~~~

`S1/S2/S3` are illustrative names: to know real slots, compute CRC16 or use cluster client utilities/`CLUSTER KEYSLOT`. **Two keys on the same node yet in different slots are still invalid for a standard server-side multi-key `MGET` in Redis Cluster.**

### 3.1. What does CROSSSLOT mean?

In Redis Cluster, many commands operating on **multiple keys as a single command** are valid only when all keys belong to **the same hash slot**. For example:

~~~redis
MGET product:v2:tenant:42:id:982 product:v2:tenant:42:id:983
~~~

If the two keys map to different slots, the server can return an error like:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

It is **not** that Redis Cluster cannot read multiple keys. It simply does not execute a single server-side cross-slot `MGET` as one atomic command. Some cluster-aware libraries **automatically split `MGET` into multiple commands**, send them across nodes/slots, and merge results. That is a **client** feature, not a universal guarantee across all `MGET` calls and library versions.

### 3.2. Hash tags: grouping selected keys into the same slot

Redis Cluster supports **hash tags**: if a key contains a valid `{...}` pair with **non-empty** content, only the substring inside the braces is hashed for the slot.

~~~text
product:v2:{tenant:42:bucket:03}:id:982
product:v2:{tenant:42:bucket:03}:id:1099
                        ^ same hash tag ^

=> same slot, despite differing outer IDs.
~~~

The crucial rule is that **the content inside the braces must match identically**. Two keys sharing only an outer prefix are not guaranteed to share a slot. Also avoid putting every key of a large tenant inside `{tenant:42}` just for `MGET` convenience: that pins the tenant's entire cache onto **one slot**, creating hot nodes, limiting scale, and heating up resharding.

### 3.3. Hash tags are not the only partitioning scheme

In other distributed caches, keys may be split via consistent hashing, rendezvous hashing, or client/proxy rules. This lesson uses Redis Cluster concretely because of its **same-slot multi-key constraints**, yet the general mindset is **identifying where keys live, grouping work by target, bounding load, and assembling results without semantic errors**.

## 4. Five options for reading a batch

| Option | Execution | Pros | Risks / conditions |
| --- | --- | --- | --- |
| **Sequential `GET`** | 120 `GET`s, waiting per result | Simple, easy per-key errors | Many sequential round trips, bad p99 on large batches |
| **Same-slot `MGET`** | Group keys by slot and send one `MGET` | Fewer commands/network round trips per group | In Redis Cluster, cannot mix different slots in one command |
| **Pipelined `GET`** | Send multiple `GET`s without waiting per reply | Cuts wait latency, preserves per-node routing | Not a transaction/snapshot; must track reply order and partial errors |
| **Client scatter–gather** | Split batch by slot/node, send in parallel, merge | Convenient when supported and verified by driver | Behavior varies by library/version, topology refreshes, retries, fan-out cost |
| **Origin batch load on miss** | `SELECT ... WHERE id IN (...)` or bulk API | Avoids origin N+1 reads; fits cold workloads | Does not replace cache reads; must bound batch size, auth, order, DB load |

**Note on pipelining:** Pipelined `GET`s differ from `MGET`. Each `GET` is a single-key command routable to its slot; one `MGET` still faces same-slot limits. Some drivers support cross-node pipelining, while others only pipeline per connection/node or restrict Cluster mode. Never assume arbitrary pipelining works identically across all `RedisTemplate` or raw connection setups.

### 4.1. When is MGET better than pipelining?

If a group has 20 keys in one slot, `MGET` reduces command count compared to 20 `GET`s. Yet with 20 keys across 20 slots, you cannot send **one** direct `MGET`. You can group across the 20 slots and run 20 properly routed parallel/pipelined `GET`s. If those slots happen to sit on one physical node, the driver can pipeline multiple `GET`s to that node—they still **do not become a cross-slot `MGET`**.

**Never force all keys into one slot unnecessarily.** For broad, naturally distributed workloads, scatter–gather orchestration is usually better than breaking cluster balance just to optimize one command type.

## 5. Batch read architecture: from request to result

~~~mermaid
flowchart TD
    A["Batch request: IDs in caller order"] --> B["Validate size/tenant/auth/scope"]
    B --> C["Deduplicate by canonical key; retain original positions"]
    C --> D["Caffeine L1 bulk lookup"]
    D --> E["L1-missed keys"]
    E --> F["Group Redis L2 by hash slot/node"]
    F --> G["Chunk + bounded parallelism"]
    G --> H["Same-slot MGET or properly routed pipelined GET"]
    H --> I{"Per key: hit / miss / error"}
    I -->|Valid hit| J["Populate L1 if freshness passes"]
    I -->|Miss| K["Batch load authoritative source"]
    I -->|Error| L["Budgeted fallback or explicit error"]
    K --> M["Map source results by ID, never row order"]
    M --> N["Bounded cache put with TTL/version guard"]
    J --> O["Assemble results into original positions"]
    N --> O
    L --> O
    O --> P["Return batch contract: success / partial / failed"]
~~~

### 5.1. Eight steps to make explicit

1. **Validate upfront:** cap ID count (e.g., max 200/request), key length, ID format, tenant, auth, projection, and locale; stop unbounded batches from exhausting connection pools.
2. **Preserve original list and deduplicate:** `[982, 983, 982]` needs three output positions yet only **two unique keys** to look up.
3. **Check L1:** keep hits valid under revision/TTL rules; skip L2 for them. Handle stale L1 via invalidation/freshness policies.
4. **Group L2 by slot:** for remaining misses, use Redis Cluster slot mapping; each `MGET` contains only same-slot keys. If using pipelined `GET`s, group per connection/node per driver API.
5. **Chunk and bound concurrency:** never spawn unbounded Futures/connections per ID; enforce max chunk size, max concurrent requests, overall batch deadline, and bulkheads.
6. **Classify results:** `value != null` is a hit needing deserialization/validation; `nil` is a cache miss; timeouts, failed `MOVED`s, or decode failures are **errors**, not NotFound.
7. **Batch-load misses:** the origin may return fewer IDs, out-of-order rows, or partial errors. Match by key ID/scope rather than list index; never cache 500/403 as NotFound.
8. **Restore order/output:** map resolved items back to original positions and follow the contract for duplicates, partials, errors, or whole-batch aborts.

**Critical principle:** Number of Redis requests, number of keys read, and number of origin rows returned are three distinct figures. Every metric, limit, and hit-rate calculation must use the right denominator.

## 6. Cache key design: balancing data placement and load

There are two common options for keys used in batch reads:

**Naturally distributed per key**:

~~~text
card:v3:tenant:42:id:982:locale:vi
card:v3:tenant:42:id:983:locale:vi
card:v3:tenant:42:id:984:locale:vi
~~~

Keys naturally spread across many slots, balancing capacity and throughput. In return, a batch may require fan-out operations.

**Co-located into fixed buckets via hash tags**:

~~~text
card:v3:{tenant:42:bucket:03}:id:982:locale:vi
card:v3:{tenant:42:bucket:03}:id:1099:locale:vi
card:v3:{tenant:42:bucket:07}:id:983:locale:vi
~~~

Both keys in `{tenant:42:bucket:03}` share a slot; `{tenant:42:bucket:07}` can map elsewhere. Here, IDs 982 and 1099 are **assumed** to hash to the same bucket under the chosen rule. In implementation, buckets must be computed **deterministically from ID and scope**, never assigned ad-hoc per request.

### 6.1. Splitting a tenant into multiple buckets

For workloads doing frequent same-tenant batch GETs on products, a strategy can be:

~~~text
bucket = stableHash(productId) mod 32
hashTag = "tenant:" + tenantId + ":bucket:" + bucket
cacheKey = "card:v3:{" + hashTag + "}:id:" + productId + ":locale:" + locale
~~~

Advantage: keys spread across a bounded set of slots instead of piling onto one slot per tenant, while still forming key groups eligible for same-slot `MGET`. **There is no universal bucket count for every system**; pick based on keys/tenant, access patterns, memory, hotspots, and round trips.

Trade-offs:

| Design | Benefit | Risk |
| --- | --- | --- |
| No hash tag | Natural distribution across many slots | Few arbitrary pairs share a slot; needs scatter–gather |
| `{tenant:42}` for all cards | Can `MGET` many cards of same tenant | Hot tenant overloads one slot/primary, hard to scale |
| `{tenant:42:bucket:03}` via stable bucket | Small co-located groups, cuts fan-out when groups hit together | Must manage bucket algorithm and per-bucket hotspots |
| `{product:982}` for all views of a product | Read/write multiple views of one product in one slot | Does not help batching across products; increases coupling |
| One global tag for entire system | Syntactically easy `MGET` | Destroys distribution, very dangerous under heavy load |

`32` buckets do not create **exactly 32 nodes**: Redis has 16,384 slots and each node owns many slots. Distinct bucket hash tags can also collide onto the same slot, so when grouping commands for Redis Cluster, **compute actual slots** or use a cluster-aware client.

### 6.2. Changing bucket count changes cache identity

Changing from 32 to 64 buckets shifts hash tags and keys for the same product. Plan key/namespace versioning (e.g., `card:v4`), warm-up, or cold-cache absorption so old/new readers never mix data. Changing buckets **does not move origin data**, yet can trigger mass misses, higher Redis/DB QPS, and cache stampedes.

Never put per-request inputs like current timestamps, request IDs, or arbitrary tokens into hash tags; they explode cardinality. Keys must encode every tenant/scope/locale/projection that genuinely alters the value; if prices depend on currency/permissions, never drop those dimensions just for `MGET` convenience.

### 6.3. When should keys stay non-colocated?

If APIs almost always read **one** product or batches pick widely scattered IDs, bucket grouping may just shift load into hot slots. Redis Cluster is built to distribute load, so measure real access patterns first. Never sacrifice cluster balance merely to save a couple of commands on an infrequent API.

## 7. Computing hash slots accurately in Java

Redis Cluster computes CRC16/XMODEM over key bytes (or valid hash-tag bytes) modulo 16,384. This Java 17 snippet suffices to illustrate grouping; production code should prefer the slot utility provided and tested by your Redis client library:

~~~java
// RedisSlot.java
import java.nio.charset.StandardCharsets;

public final class RedisSlot {
    private RedisSlot() {}

    public static int of(String key) {
        int open = key.indexOf('{');
        if (open >= 0) {
            int close = key.indexOf('}', open + 1);
            if (close > open + 1) {
                // Valid hash tag: substring between first matching braces.
                key = key.substring(open + 1, close);
            }
        }

        byte[] bytes = key.getBytes(StandardCharsets.UTF_8);
        int crc = 0; // CRC16/XMODEM: init=0, poly=0x1021
        for (byte raw : bytes) {
            crc ^= (raw & 0xff) << 8;
            for (int bit = 0; bit < 8; bit++) {
                crc = ((crc & 0x8000) != 0)
                        ? ((crc << 1) ^ 0x1021) & 0xffff
                        : (crc << 1) & 0xffff;
            }
        }
        return crc % 16384;
    }
}
~~~

Testing the principle:

~~~java
String a = "card:v3:{tenant:42:bucket:03}:id:982";
String b = "card:v3:{tenant:42:bucket:03}:id:1099";
String c = "card:v3:{tenant:42:bucket:07}:id:983";

assert RedisSlot.of(a) == RedisSlot.of(b);
// a and c may differ in slot; do not infer solely from bucket names
// without computing CRC. Two different hash tags can still collide onto one slot.
~~~

**Unicode note:** Redis computes slots from **the exact key bytes sent to the server**. If a serializer/key codec does not use UTF-8 or adds prefixes/encoding, computing slots from the raw Java string can mismatch. This helper assumes Redis keys are UTF-8 identical to the constructed string; in Spring apps using serializers, verify exact wire bytes and prefer the driver's slot utility when available.

### 7.1. Checking slots on Redis

In a test environment with cluster access, verify against:

~~~redis
CLUSTER KEYSLOT card:v3:{tenant:42:bucket:03}:id:982
CLUSTER KEYSLOT card:v3:{tenant:42:bucket:03}:id:1099
CLUSTER KEYSLOT card:v3:{tenant:42:bucket:07}:id:983
~~~

The first two outputs must match; observe the third empirically. `CLUSTER KEYSLOT` computes slots without proving keys exist; slot→node mapping requires cluster topology.

## 8. Java/Spring Data Redis: grouping MGET by slot

In Spring Data Redis, `StringRedisTemplate.opsForValue().multiGet(keys)` reads multiple keys. In Redis Cluster, however, **do not pass keys scattered across arbitrary slots assuming the provider automatically runs scatter–gather**. Verify exact behavior for your Spring Data Redis, Lettuce/Jedis, and adapter version. An explicit strategy is **grouping by slot before calling `multiGet`**.

### 8.1. Result separating hits, misses, and errors

~~~java
// SlotBatchResult.java
import java.util.Map;
import java.util.Set;

public record SlotBatchResult(
        Map<String, String> hits,
        Set<String> misses,
        Map<String, String> errors
) {}
~~~

`hits` contains only raw values read from Redis before freshness/serializer checks; `misses` are keys returning nil; `errors` are keys whose Redis operation failed, **never collapsed into NotFound**. Production code must further distinguish parse errors, stale versions, and origin errors in later steps.

### 8.2. Service grouping by slot and reading in chunks

~~~java
// RedisSlotBatchReader.java
import java.util.*;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSlotBatchReader {
    private static final int MAX_MGET_KEYS = 50; // Illustrative cap.
    private final StringRedisTemplate redis;

    public RedisSlotBatchReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public SlotBatchResult read(List<String> inputKeys) {
        Map<String, String> hits = new LinkedHashMap<>();
        Set<String> misses = new LinkedHashSet<>();
        Map<String, String> errors = new LinkedHashMap<>();

        // Dedup: preserve first-seen order without inventing new keys.
        List<String> unique = new ArrayList<>(
                new LinkedHashSet<>(inputKeys));
        Map<Integer, List<String>> bySlot = new LinkedHashMap<>();
        for (String key : unique) {
            bySlot.computeIfAbsent(
                    RedisSlot.of(key), slot -> new ArrayList<>()).add(key);
        }

        for (List<String> keysInSlot : bySlot.values()) {
            for (int from = 0; from < keysInSlot.size();
                    from += MAX_MGET_KEYS) {
                List<String> chunk = keysInSlot.subList(
                        from,
                        Math.min(from + MAX_MGET_KEYS, keysInSlot.size()));
                try {
                    List<String> values =
                            redis.opsForValue().multiGet(chunk);
                    if (values == null || values.size() != chunk.size()) {
                        throw new IllegalStateException("MGET shape mismatch");
                    }
                    for (int i = 0; i < chunk.size(); i++) {
                        String key = chunk.get(i);
                        String value = values.get(i);
                        if (value == null) misses.add(key);
                        else hits.put(key, value);
                    }
                } catch (RuntimeException failure) {
                    // Redis error != cache miss. Never default to NotFound.
                    for (String key : chunk) {
                        errors.put(key, failure.getClass().getSimpleName());
                    }
                }
            }
        }
        return new SlotBatchResult(hits, misses, errors);
    }
}
~~~

This example intentionally uses **sequential chunk reads** for clarity and to demonstrate per-chunk fault isolation; it does not claim optimal p99. In production:

- Validate/cap `inputKeys` **before** calling, handling null/empty/duplicates and accepting keys only from a trusted key builder.
- Pick per-node concurrency/pipelining matching connection pool limits. Never spawn unbounded threads per slot.
- Validate **deserialization + schema + tenant/scope + revision** before treating hits as valid.
- Classify Redis connection, timeout, slot-redirect, and decode errors; log/meter by **error category**, never logging raw keys.
- Never loop retries endlessly on a chunk inside a request. When drivers handle topology redirects, set explicit retry budgets and deadlines.
- Never use `StringRedisTemplate` to read data serialized with incompatible binary/structured JSON codecs; match serializers consistently across the system.

If 100 keys map to 100 distinct slots, grouping yields 100 single-key chunks; per-slot `MGET` will not reduce command count there. You can use **per-node pipelined `GET`s** or a cluster client with efficient scatter–gather after verifying behavior and measuring.

## 9. Bounded parallel scatter–gather

Slot grouping only determines **where commands go**. To cut latency, independent groups can be read in parallel while bounding concurrent tasks and total request duration.

~~~text
Batch with 120 unique keys
  -> 5 L1 hits, 115 remaining
  -> Grouped into 68 slots
  -> Split into 68 chunks (mostly single-key)
  -> Worker pool runs at most 8 Redis tasks concurrently
  -> Collect hits/misses/errors, never wait forever
  -> Bounded batch DB load for misses
  -> Assemble 120 output positions matching input
~~~

**Never spawn 68 new threads** just because a batch spans 68 slots. Use a bounded executor and shared connection pool, avoiding both extremes: all commands serialized and thousands of concurrent commands saturating Redis/DB.

### 9.1. CompletableFuture orchestration pattern

~~~java
// Illustrative orchestration for slot-specific chunks.
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

public final class ParallelSlotReader {
    private final RedisSlotBatchReader slotReader;
    private final Executor ioExecutor; // Bounded queue + thread pool.

    public ParallelSlotReader(
            RedisSlotBatchReader slotReader, Executor ioExecutor) {
        this.slotReader = slotReader;
        this.ioExecutor = ioExecutor;
    }

    public SlotBatchResult readChunks(
            List<List<String>> chunks, Duration timeout) {
        long deadline = System.nanoTime() + timeout.toNanos();
        List<CompletableFuture<SlotBatchResult>> futures =
                new ArrayList<>();
        Map<String, String> errors = new LinkedHashMap<>();

        for (List<String> chunk : chunks) {
            try {
                futures.add(CompletableFuture.supplyAsync(
                        () -> slotReader.read(chunk), ioExecutor));
            } catch (RejectedExecutionException overloaded) {
                for (String key : chunk) {
                    errors.put(key, "BATCH_OVERLOADED");
                }
            }
        }

        Map<String, String> hits = new LinkedHashMap<>();
        Set<String> misses = new LinkedHashSet<>();
        for (CompletableFuture<SlotBatchResult> future : futures) {
            long leftNanos = deadline - System.nanoTime();
            if (leftNanos <= 0) {
                // Illustrative: production code must track chunk->future
                // to mark per-key errors and manage in-flight tasks.
                throw new IllegalStateException("Batch deadline exceeded");
            }
            try {
                SlotBatchResult part =
                        future.get(leftNanos, TimeUnit.NANOSECONDS);
                hits.putAll(part.hits());
                misses.addAll(part.misses());
                errors.putAll(part.errors());
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", interrupted);
            } catch (ExecutionException | TimeoutException failure) {
                // Example refuses to misclassify errors as misses.
                throw new IllegalStateException("Batch read failed", failure);
            }
        }
        return new SlotBatchResult(hits, misses, errors);
    }
}
~~~

This is a **concurrency skeleton**, not complete partial-failure handling: it does not map `chunk→future` to record errors per key on timeout, cancel running tasks, or cap total chunks queued before awaiting. In real implementations:

1. **Cap API inputs**, total unique keys, and chunk counts; optionally bound concurrent batches across users via a service semaphore.
2. **Bounded executor** with bounded queue and explicit rejection policy (e.g., 8 workers, queue 32). Fail cleanly on overload; `CallerRunsPolicy` pushes I/O onto request threads and degrades p99, so never pick it blindly.
3. **Track `chunk→future`**, attributing timeout/rejection errors to the affected keys. Avoid throwing away hits from already-completed chunks if the API supports partial responses.
4. **Compute deadline from request start**, never granting a fresh full timeout per chunk when collecting results. Giving every chunk 1 second sequentially can stall a batch for tens of seconds.
5. **Enforce socket/command timeouts on the Redis client**; `CompletableFuture.cancel(true)` or `orTimeout` does not guarantee server-side I/O stopped. Commands may still finish after caller timeout.
6. **Accurate topology routing**: same-slot `MGET` via a Redis Cluster-aware client; for per-node pipelined `GET`s, maintain node–slot mappings and refresh on redirects.

Only introduce parallel execution when measurements show significant network wait time. For 20 keys in one slot, one `MGET` is usually simpler than 20 separate Futures.

### 9.2. Why does fan-out make p99 sensitive to slow nodes?

When a batch depends on **every** group's result, total completion time is governed by the slowest group:

~~~text
batch_latency ≈ max(latency_of_shard_groups)
                + decode/merge/serialization_overhead
~~~

Under a simple independence assumption: if each of 20 groups has a 95% probability of finishing under 10 ms, the probability that all 20 finish under 10 ms is roughly:

\[
0.95^{20}\approx 0.358
\]

This illustrative model omits real correlations across groups, yet highlights why **wide fan-out hurts batch tail latency** even when every node looks fast on average. Mitigations include reducing fan-out groups (L1, sensible key locality), bounded parallelism, overall batch deadlines, and partial results where contracts permit.

## 10. Resharding, MOVED, ASK, and topology shifts

Redis Cluster can migrate slots between nodes, fail over primaries, or change mappings. A client that computes slots accurately yet holds **stale slot→node metadata** will still send requests to the wrong node.

| Situation | Meaning | How to handle |
| --- | --- | --- |
| `MOVED` | Slot is now served at a different address; old routing is obsolete | Cluster client refreshes mapping, redirects within limit, and retries eligible command |
| `ASK` | Temporary state during slot/key migration; command targets destination for this call | Client follows `ASKING` redirect per Redis Cluster protocol without making it permanent |
| `TRYAGAIN` / transient migration error | Keys in a multi-key op are in an unready transitional state | Bounded retry with backoff and deadline; avoid infinite loops |
| Primary failover | Slot-serving node changes; connections may drop | Refresh topology, throttle retries, keep errors distinct from misses |
| Cluster partitioned | One or more slots unavailable | Partial errors or approved fallback; never assume keys do not exist |
| Lagging replica | Read preference hits a replica lacking latest data | Choose origin/primary per freshness SLO; never cache stale data with a fresh TTL |

**`MOVED` and `ASK` do not prove a key missed.** They are routing/slot-migration signals. Read-only commands are generally easier to retry within budgets; for `SET`, `DEL`, or conditional commands, handle ambiguous timeout outcomes and use idempotency/revision fencing.

### 10.1. Never pin slot→node permanently

In the Java helper above, `RedisSlot.of(key)` returns a **deterministic slot**; however, which node owns that slot is **dynamic**. Never hardcode `slot 1200 → Redis A` in immutable code/config. With a cluster-aware Redis client, let the driver manage topology, redirects, and connection pools. If building an advanced custom router, refresh topology on `MOVED`, failover/resharding, and keep metadata from going stale.

### 10.2. Partial results during resharding

Suppose a batch has 12 chunks; 11 succeed, and 1 errors after exhausting its retry budget. Never:

- Convert keys of the failed chunk into `NotFound` or negative-cache them.
- Treat a failed `MGET` as returning all nulls.
- Write empty default cache values for unreadable keys.
- Infinitely retry the entire already-succeeded batch, piling load onto healthy nodes.

Record **per-chunk/per-key errors**, then decide origin fallback or partial/503 responses per the API contract. Even if callers demand all-or-nothing failure, retain per-shard hit/miss metrics for debugging.

### 10.3. Replica reads and "fast yet stale"

Some Redis Cluster clients allow reading replicas to offload primaries; this is not always the freshest path. Redis replication is typically asynchronous per config, so right after a primary `SET`, replicas may not yet hold the value. A pipeline fanning out across replicas on different shards can observe mixed revisions.

For display data tolerating eventual consistency, consider replica reads and monitor lag. For read-your-writes or transactional decisions, enforce proper origin/revision policies; **reading the Redis primary** alone also does not prove the DB commit has propagated to cache.

## 11. Batch-loading cache misses from the origin without reintroducing N+1

Optimizing Redis only to call `repository.findById(id)` **once per miss** simply moves the N+1 problem from cache to DB. For 100 misses sharing tenant/projection, prefer one or a few batched origin queries:

~~~sql
-- SQL example with safely bound parameters.
SELECT tenant_id, product_id, revision, title
FROM product
WHERE tenant_id = :tenant_id
  AND product_id IN (:requested_ids);
~~~

The real origin must also enforce authorization/visibility, projection, publish state, and transaction isolation. An absent row does not automatically mean "does not exist" if the query includes permission filters that the API must distinguish from access denial.

### 11.1. Choose DB chunk sizes independently of Redis chunks

`MGET` limits are a cache concern; SQL `IN` sizes are another. Choose origin batch sizes based on driver/DB parameter limits, SQL length, query planner behavior, indexes, response size, connection hold times, and upstream bulk API caps. Never blindly reuse `MAX_MGET_KEYS=50` for SQL.

If the origin offers a bulk endpoint, use it to avoid N+1. If only single-ID APIs exist, enforce bounded concurrency, origin-specific timeouts, and backpressure separate from Redis fan-out. Never mix IDs across incompatible tenant/permission scopes just to enlarge batches.

### 11.2. Map results by ID, never by row order

~~~text
Input IDs:           [982, 983, 984, 982]
L1 hit:              {983 -> value983}
Redis L2 hit:        {984 -> value984}
DB request IDs:      [982]
DB result rows:      [row982]

Output must be:      [value982, value983, value984, value982]
~~~

SQL does not guarantee rows return in `IN` order. Build a `Map<ProductKey, ProductCard>` after checking tenant/ID/revision, then reassemble against the original input list. **Deduplication saves I/O only**—it must never drop positions or repeats required by the output contract.

### 11.3. Cache fill after DB batch

If the DB returns 70 out of 80 IDs:

1. Verify the 70 rows match tenant/scope and revision; write positive cache entries with TTL, serializer, and version guards.
2. For the 10 missing IDs, **write NotFound only** when the authoritative source truly confirms absence and the contract allows negative caching.
3. Use shorter negative TTLs when `CREATE` can occur, plus post-`CREATE` invalidation.
4. If the origin times out or returns 500, never turn all 80 keys into NotFound. Return per-item or whole-batch errors per contract.
5. If cache `SET` fails after obtaining valid origin data, returning the data per policy is acceptable; caching is an optimization.
6. Guard against stale-write races where a reader writes an old revision after a writer committed/invalidated.

### 11.4. Stop origin overload when a Redis shard fails

The naive strategy "if Redis fails, read DB for every key" can overload the DB when thousands of batches hit a failed node simultaneously. Enforce:

~~~text
max fallback keys/request
max concurrent DB loads/service
DB batch timeout and retry budget
single-flight for hot keys where helpful
source bulkhead / circuit breaker / rate limit
load shedding when origin nears capacity
~~~

If origin budget runs out, return `UNAVAILABLE` or fail the batch cleanly; **never fabricate stale returns** when business rules require current state.

## 12. Result contracts when only part of a batch succeeds

Not every API may return partial results. A catalog UI can tolerate a few missing cards, whereas a checkout total or order placement usually needs **a complete dataset and origin consistency rules**.

| Mode | Behavior | Best suited when |
| --- | --- | --- |
| **All-or-nothing** | If any required item is missing or unverifiable, fail the whole request | Calculations/state transitions requiring completeness |
| **Per-item partial** | Return `FOUND`/`NOT_FOUND`/`UNAVAILABLE` per ID; preserve order and duplicates | Product cards, recommendations, independent items |

### 12.1. Testable response template

~~~json
{
  "items": [
    { "requestedId": 982, "status": "FOUND", "title": "Notebook" },
    { "requestedId": 983, "status": "NOT_FOUND" },
    { "requestedId": 984, "status": "UNAVAILABLE", "error": "CACHE_TIMEOUT" },
    { "requestedId": 982, "status": "FOUND", "title": "Notebook" }
  ],
  "partial": true
}
~~~

HTTP status codes (e.g., 200 with per-item statuses vs. whole-request error codes) must be specified in the API contract. Do not default to HTTP 207 merely because results are partial. For sensitive data, never leak "ID exists yet access denied"; enforce auth and status-hiding policies before building responses.

### 12.2. Java: preserve order and distinguish three states

~~~java
// BatchItem.java
public record BatchItem<T>(
        long requestedId,
        State state,
        T value,
        String errorCode
) {
    public enum State { FOUND, NOT_FOUND, UNAVAILABLE }

    public static <T> BatchItem<T> found(long id, T value) {
        return new BatchItem<>(id, State.FOUND, value, null);
    }

    public static <T> BatchItem<T> missing(long id) {
        return new BatchItem<>(id, State.NOT_FOUND, null, null);
    }

    public static <T> BatchItem<T> unavailable(long id, String reason) {
        return new BatchItem<>(id, State.UNAVAILABLE, null, reason);
    }
}
~~~

~~~java
// BatchResultAssembler.java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class BatchResultAssembler {
    private BatchResultAssembler() {}

    public static <T> List<BatchItem<T>> assemble(
            List<Long> requestedIds,
            Map<Long, BatchItem<T>> resolvedById) {
        List<BatchItem<T>> ordered = new ArrayList<>();
        for (Long id : requestedIds) {
            BatchItem<T> item = resolvedById.get(id);
            if (item == null) {
                // Missing outcome is a pipeline bug, not NotFound.
                item = BatchItem.unavailable(id, "UNRESOLVED");
            }
            ordered.add(item);
        }
        return List.copyOf(ordered);
    }
}
~~~

This Java 17+ snippet illustrates **only the assembly step**. Public types belong in separate files; `resolvedById` assumes prior authentication, authorization, and resolution from L1/L2/origin. If the same ID varies by tenant, locale, or projection, the map must use **the full `ProductKey`**, not just `Long`.

### 12.3. Three meanings of null must never be mixed

~~~text
Redis MGET nil           -> Cache Miss       (unknown if row exists in DB?)
DB confirms no row       -> Source NotFound
Redis/DB timeout         -> Error / Unavailable
~~~

Never build `Map<Key, Value?>` and treat every null as 404. Model explicit states:

~~~text
CacheResult  = Hit(value) | Miss | Error(reason)
SourceResult = Found(value) | NotFound | Error(reason)
APIResult    = Found(value) | NotFound | Unavailable(reason)
~~~

Transition from `Cache Miss` to `Source NotFound` only upon origin confirmation. If an item hits a Redis error yet DB fallback succeeds, it becomes `FOUND`; if DB also fails, it becomes `UNAVAILABLE`. Schema/serializer errors or cross-tenant mismatches must never count as valid hits.

## 13. Multi-shard batches are NOT atomic snapshots

Suppose the API reads two products from two Redis nodes while a writer updates the origin:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Batch service
    participant A as Redis node A
    participant B as Redis node B
    participant D as DB primary
    U->>S: Read product 982 + 983
    S->>A: GET product 982
    A-->>S: Revision 41
    D-->>D: COMMIT update revision 42
    S->>B: GET product 983
    B-->>S: Revision 42
    S-->>U: Batch contains mixed revisions
~~~

A batch across multiple nodes **carries no shared transactional snapshot guarantee** just because the GETs ran nearly concurrently. Even a same-slot `MGET` executed as one Redis command does not mean its values came from the same DB transaction or timestamp.

### 13.1. Choose consistency levels per business need

- **Display catalog:** may accept cards at slightly differing revisions within a disclosed staleness budget.
- **Published snapshot list:** attach `catalogEpoch`/snapshot ID to keys/values; return items from the same epoch when contracted.
- **Read-your-writes:** a user who just wrote may need a minimum revision/commit token so they never see older copies on another pod/shard.
- **Payments, stock reservations, granting/revoking access:** never decide from cross-shard cache snapshots when strong consistency is required; check conditions at the authoritative source in an appropriate transaction.

If matching `catalogEpoch` is needed, read a trusted reference epoch, accept only values from that epoch, reload mismatched items, and re-verify the epoch. **Epoch double-checking detects some races**, without turning multi-shard reads into a linearizable transaction.

### 13.2. Old readers can write back values after writer invalidation

~~~text
t0 Reader A misses and reads DB revision 7
t1 Writer B COMMITs revision 8
t2 Writer B invalidates keys in Redis L2 and Caffeine L1
t3 Reader A SETs revision 7 into a Redis slot
t4 New batch GET returns revision 7
~~~

This is a stale-write race, unrelated to slot calculation correctness. Enforce explicit revision/source timestamps inside values, post-commit invalidation with retries/outboxes if needed, versioned keys/epochs or fencing, and required TTLs/hard ages.

**Trap:** Redis `DEL` before a reader `SET` does not prevent stale writes. A script saying "only SET if greater than revision in the current data key" also fails once `DEL` clears the key; stronger guarantees require checking against a **trusted revision fence/metadata that is not deleted with the data key**.

### 13.3. L1, L2, and replicas can diverge in version

Pod A's Caffeine L1 can hold revision 7 while Redis L2 holds revision 8, because L1 hits **skip L2**. Conversely, an L2 miss loaded from a lagging read replica can cache revision 7 after the primary committed 8.

Thus for freshness-sensitive data:

1. Define the staleness window from commit until covered read paths stop serving old versions.
2. Protect L1 with hard TTLs, multi-pod invalidation, or appropriate revision checks.
3. Specify Redis primary/replica read preferences, lag limits, and loader sources.
4. Never treat a new TTL started after a replica fetch as proof the snapshot is fresh.
5. Measure revision gaps/commit-to-visible lag and run fault tests across multiple pods, not just Redis hit rates.

### 13.4. Negative caches in batches also have staleness windows

If a DB batch omits ID 982, the service caches NotFound with a 60-second TTL. Two seconds later the object is created and COMMITted; readers may keep getting NotFound. For read-after-create flows, invalidate negative entries, route to appropriate sources, or use revision tokens. If negative cache entries came from a lagging replica, the NotFound state was **already wrong when written**.

Never turn one caller's 403/deny into a shared NotFound. Negative keys/results must respect tenant and visibility scopes; never turn Redis timeouts into negative caches just because a batch had partial failures.

## 14. Preventing cache stampedes when multiple nodes miss together

Batch `GET`s reduce network round trips, yet **do not automatically cut duplicate DB loads**. Right after a Redis Cluster restart or simultaneous hot-key TTL expiry, 100 pods can fire identical batch DB loads for the same IDs.

~~~mermaid
flowchart LR
    A["N pods simultaneously miss hot keys"] --> B["Redis scatter-gather misses"]
    B --> C["N duplicate batch DB queries"]
    C --> D["DB pool/CPU spikes"]
    D --> E["Origin slows -> more requests miss together"]
~~~

Complementary mechanisms:

- **Per-key local single-flight:** Caffeine `Cache.get(key, loader)` or a `CompletableFuture` registry coalesces one key within a JVM. Never assume multi-ID source batches auto-coalesce when each pod requests a different ID list.
- **Selective cluster-wide coordination:** Redis leases/locks for hot keys if genuinely required, with token-safe unlock, lease expiry, retries, and revision fences; never promise exactly-once.
- **DB bulk queries + chunking** eliminate N+1 inside each pod.
- **Rate limits and bounded concurrency** on total source batches when many distinct keys miss together.
- **TTL jitter** stops keys from expiring in the same second; does not prevent concurrent misses on one already-missing key.
- **Selective warm-up** after cold starts/resharding with an upfront origin budget.
- **Refresh-ahead** for hot keys when data permits and the origin has headroom; avoid unbounded background refreshes.

### 14.1. Batch coalescing is harder than per-key coalescing

Suppose request A needs `[1,2,3]` and B needs `[2,3,4]`. If a single-flight registry keys on **the entire list**, two separate flights still load 2 and 3 twice. Avoiding duplicates requires **per-key** coalescing or a short collection window micro-batching misses into bulk origin calls.

This introduces trade-offs:

- Per-key coalescing cuts duplicates, yet can spawn many small loaders.
- Micro-batching cuts origin call counts, yet adds wait latency and routing complexity.
- Bound total work with semaphores/bulkheads and deadlines so requests never queue forever.

Never build micro-batching on an unbounded queue; if one client cancels a request, never cancel shared loads for other requesters without clear ownership rules.

### 14.2. Cache admission and capacity affect batch hits

A single 120-ID request can load 120 large values into cache even if most IDs are queried once. That causes **cache pollution** and capacity eviction of hot keys. Measure:

- Unique keys/batch and reuse ratios per key category.
- Value size p50/p95/p99 and total bytes per batch.
- Caffeine `maximumSize`/`maximumWeight`, Redis `maxmemory`, and eviction policy.
- Positive/negative TTLs, version namespaces, and uncleaned old-epoch entries.

Never raise TTLs or cram all keys into one slot merely to boost one batch hit rate at the cost of memory or hotspot imbalance.

## 15. Spring Cache and Caffeine L1 in batch APIs

Spring Cache simplifies declaring or accessing caches via `CacheManager`, yet does not design multi-slot scatter–gather for you. Two patterns are often confused:

### 15.1. Many individual @Cacheable calls are NOT a Redis bulk read

~~~java
// ProductCardService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardService {
    private final ProductRepository repository;

    public ProductCardService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard findOne(long tenantId, long productId) {
        return repository.loadCard(tenantId, productId);
    }
}
~~~

If a controller loops 120 times calling `productCardService.findOne(...)` through a proxy, that executes **120 individual cache lookups** (hits or misses)—not one `MGET` or bulk SQL query. `sync=true` can cut duplicate loaders **within a supporting provider's scope**, without solving multi-slot Redis Cluster reads or snapshot consistency.

Do not "optimize" batches simply by wrapping a method taking `List<Long>` in `@Cacheable` and using the entire list as the key:

~~~text
cacheKey([982,983]) differs from cacheKey([983,982])
cacheKey([982,983,984]) differs from cacheKey([982,983])
~~~

Caching **an entire response list** works when the list is a stable business entity with clear versions and high reuse; for arbitrary caller-supplied ID lists, it explodes combinations, pollutes caches, and complicates invalidation. Prefer caching per item/stable group while having the batch API run dedup + scatter–gather.

### 15.2. Using CacheManager to check L1 before L2 slot grouping

~~~java
// L1CardLookup.java - Spring Cache integration snippet.
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

public final class L1CardLookup {
    private final Cache l1;

    public L1CardLookup(CacheManager cacheManager) {
        this.l1 = cacheManager.getCache("localCatalogCards");
        if (l1 == null) {
            throw new IllegalStateException("Missing local cache");
        }
    }

    public ProductCard getIfPresent(String key) {
        return l1.get(key, ProductCard.class);
    }

    public void put(String key, ProductCard card) {
        l1.put(key, card);
    }

    public void invalidate(String key) {
        l1.evict(key);
    }
}
~~~

Here `localCatalogCards` must be configured as an **in-JVM Caffeine cache**, never assumed local merely from its name. Configure TTL, max size/weight, `recordStats()`, and serializers (if any) on that provider.

**Never treat `getIfPresent` as proof of freshness**: Caffeine can hold an older revision after Redis L2 updated. When needed, store revision/`observedAt` inside values and enforce L1 hard TTLs or scoped invalidation/version checks.

### 15.3. Combining Caffeine and Redis Cluster explicitly

A batch service usually needs these components:

~~~text
CatalogBatchService
  ├── Auth/KeyBuilder/KeySchema
  ├── Caffeine L1 cache, TTL, revision checks
  ├── RedisSlotBatchReader (MGET per same slot)
  ├── RedisClusterClient (topology/redirects/command timeouts)
  ├── ProductRepository.bulkLoad(tenant, ids)
  ├── CacheFillWriter (TTL, serializer, fence, negative policy)
  └── Metrics/Deadline/RateLimit/ResultAssembler
~~~

Do not cram all of this into `@Cacheable` expecting Spring to route, split slots, handle partial failures, and reassemble ordered lists automatically. Spring Cache remains useful for L1 and stable units; batch orchestration usually calls for **explicit code** in an application service.

**Watch out for self-invocation:** In Spring proxy caching mode, calling a `@Cacheable` method from another method on the same bean bypasses the proxy. If using per-item annotations, ensure calls go through the proxy/bean and test it. Even then, it still does not collapse N calls into one `MGET`.

### 15.4. Separate responsibilities in two-tier configs

| Policy | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| Lifecycle | Expire-after-write/access, max size/weight | Per-key/cache TTL, `maxmemory` policy |
| Allocation | Heap/RAM per JVM | Redis Cluster memory, keys sharded by slot |
| Invalidation | Independent per pod, needs events/epochs | Redis `DEL`/`SET` on key's slot |
| Stats | Caffeine stats/removal causes | Redis `INFO` stats/memory, command latency |
| Consistency | Can stay stale even when L2 is fresh | Can lag DB, especially outbox/replicas |
| Bulk API | Fast local `getIfPresent` loop over unique keys | Same-slot `MGET`, pipelined `GET`, or client scatter–gather |

An oversized L1 multiplies RAM across pods; an undersized Redis triggers evictions and origin load. An overly long L1 TTL hides L2 invalidations from users. Measure both tiers separately and never add their percentage hit rates, since their denominators differ.

## 16. Measuring batch read effectiveness per node and stage

Dashboards must answer: **did batching actually cut Redis/DB reads and latency**, or merely widen fan-out, unbalance node load, and hurt p99?

| Group | Metrics to track | Question |
| --- | --- | --- |
| Input | Requested IDs, unique IDs, duplicate ratio, batch size p50/p95/p99 | Are there many duplicates or oversized batches? |
| Key distribution | Unique slots/batch, unique nodes/batch, keys/slot, hot buckets | Is locality helping or creating hot slots? |
| Redis commands | `GET` vs. `MGET` counts, keys/`MGET`, pipeline depth, network bytes | Are round trips dropping without huge payload bloat? |
| Router | `MOVED`/`ASK`, topology refreshes, redirect retries, `TRYAGAIN`, per-node errors | How are resharding/failover affecting batches? |
| Latency | L1 read, Redis scatter–gather, DB bulk, merge/serialize, API p95/p99 | Which stage dominates tail latency? |
| Hit/miss | L1 hit keys, L2 hit keys, L2 miss keys, negative hit keys | What share actually avoids the origin? |
| Origin | DB batch calls, rows/request, origin QPS/CPU/pool, timeouts | Did batch fallback truly eliminate N+1? |
| Partial failure | Unavailable items, origin fallback count, rejected chunks | Does one slow node fail the whole API or degrade cleanly? |
| Memory | Used bytes/entry count, value size p99, expired/evicted keys | Is cache suffering pollution/capacity churn? |
| Correctness | Cross-tenant errors, stale revision gaps, invalidation lag | Are returned copies properly scoped and fresh? |
| Concurrency | Concurrent DB batch loads, duplicate loaders, queue wait, rejected tasks | Are retries/cold starts overloading the origin? |

### 16.1. Sample formulas with clear denominators

~~~text
unique_ratio       = unique_keys / requested_items
L1_hit_ratio       = L1_hit_keys / unique_keys
L2_hit_ratio       = L2_hit_keys / keys_sent_to_L2
source_key_ratio   = keys_loaded_from_source / unique_keys
partial_error_rate = batches_with_unavailable_items / total_batches
~~~

For example, a 120-ID batch with 20 duplicates yields 100 unique keys. Out of those 100, 40 hit L1 and 60 query Redis L2. If 30 hit L2 and 30 miss L2, 30 keys need the origin:

~~~text
L1 hit ratio over unique keys     = 40 / 100 = 40%
L2 hit ratio over L2 queries      = 30 / 60  = 50%
Origin-read avoidance ratio       = 70 / 100 = 70%
Origin keys to fetch              = 30 (coalesced into 1 or a few bulk queries)
Output items                      = 120 (preserving duplicates)
~~~

In reality, cache errors, negative hits, background refreshes, origin coalescing, and bypasses complicate denominators. Never add `40% + 50% = 90%` to report an end-to-end hit rate.

### 16.2. Round trips are not identical to key count

If 60 L2 keys span 20 slots, per-slot `MGET` sends roughly 20 commands (before chunking) instead of 60 single `GET`s. Yet if 60 keys span 60 slots, per-slot `MGET` still issues 60 commands. There, **per-node pipelined `GET`s** or cluster-aware fan-out can cut network wait time even without reducing command count.

Track **command counts**, **network round trips**, **bytes**, **node counts**, and **latency** separately. Some clients open hidden extra connections or retries, requiring client-side tracing or metrics rather than counting API method calls.

### 16.3. The p99 cost of scatter–gather

When a batch awaits all groups, the slowest shard dictates tail latency. If one slot/node frequently slows down due to a hot key or GC/Redis failover, total batch p99 can spike even while most groups are fast. Use stage-level waterfall traces and bounded-cardinality shard group tags—never put raw keys/tenant IDs into metric labels.

### 16.4. Avoid metric cardinality explosion and data leaks

Never put ID lists, key contents, PII, or tokens into Prometheus/Micrometer labels. Use `cache_name`, `stage=L1/L2/source`, `command=GET/MGET`, `outcome=hit/miss/error`, `bucket_size_band`, and error category names. For debugging a specific hot key, use sampled tracing with hashing/anonymization and access controls.

## 17. Testing from slot unit behavior to cluster-wide failover

A standalone Redis test cannot prove batch code works on a multi-node Redis Cluster. At minimum, test against a **real multi-primary environment with multiple hash slots**, using a production-like Redis client configuration.

| Test case | Scenario | What to prove |
| --- | --- | --- |
| **Same hash tag** | Two keys `{tenant:42:bucket:03}` with different IDs | Slot helper/`CLUSTER KEYSLOT` match; same-slot `MGET` succeeds |
| **Different hash tags** | Two keys in verified different slots | Never sends one cross-slot server-side `MGET`; router splits properly |
| **Different slots on same node** | Pick two slots currently on the same primary | Still never merges into one `MGET` across distinct slots |
| **Duplicate IDs in input** | Input `[982, 983, 982]` | Queries only 2 unique keys; returns 3 positions in exact order |
| **Empty input** | 0-item batch | Zero Redis/DB calls; returns contract result for empty list |
| **Batch exceeds max size** | 20,000 IDs against 200 API limit | Rejects/splits per policy before spawning thousands of tasks |
| **Multiple locales/tenants** | Same ID across differing scopes | Never mixes keys/values/permissions during dedup or slot grouping |
| **Redis nil interleaved with values** | `MGET` returns `[v1,null,v3]` | Only middle slot is a miss; mapping never shifts |
| **Key holds schema-broken payload** | Redis returns undecodable string/bytes | Never serves corrupted value; classifies error and repairs cache |
| **DB returns rows out of order** | Input `[3,1,2]`, origin returns `[1,2,3]` | Matches by key and preserves caller order |
| **DB misses one row** | Origin returns 9 of 10 IDs | NotFound only upon origin confirmation, never confused with Redis errors |
| **One chunk `MGET` times out** | Fail one group while others succeed | Errors attributed to right keys; partial or whole-batch fail per API |
| **Origin fallback overload** | Redis node down, many concurrent batches | Bulkheads/origin budgets hold, never dumps 100% traffic onto DB |
| **Bounded executor full** | Many batches fill bounded queue | Controlled rejection without unbounded threads/memory |
| **One slow node** | Inject latency on node A while B/C stay normal | Whole-batch deadline and p99 hold without hanging on slow node |
| **`MOVED` during topology shift** | Move slot mid-read | Client refreshes topology and retries within budget |
| **`ASK` during migration** | Migration in progress | Temporary redirect and `ASKING` work; never pins wrong mapping |
| **Primary failover** | Slot-owning node switches | Never conflates errors with misses; degraded mode/recovery works |
| **Lagging replica read** | Primary updated, replica lags | Paths needing strong freshness never accept stale copy as fresh |
| **Reader `SET` after writer `DEL`** | Barrier forces stale-write race | Version/fence or stale budget matches contract |
| **Stale L1 A, fresh L2** | Pod A L1 rev 7, Redis rev 8 | Invalidation/version check/hard TTL handles properly |
| **Batch hot keys expire together** | Send many concurrent batches | Single-flight/origin concurrency prevents stampede |
| **Hot bucket** | Heavy requests hit one fixed hash tag | Detects skew and avoids overloading one Redis primary |
| **Multi-pod cold start** | Restart multiple L1s or L2 caches in test | Warm-up and origin load stay within budget |
| **Redis `maxmemory` eviction** | Key evicted before TTL | Miss handled properly without errors or stale cache |
| **Negative cache after `CREATE`** | Cache NotFound then DB COMMITs `CREATE` | Never hides new object beyond freshness contract |
| **Client cancels request** | Cancel batch while nodes are in flight | Releases local resources without retry storms or breaking shared flights |

### 17.1. CROSSSLOT verification test

An integration test should compute slots on actual key bytes:

~~~text
keyA = "card:v3:{tenant:42:bucket:03}:id:982"
keyB = "card:v3:{tenant:42:bucket:03}:id:1099"
keyC = "card:v3:{tenant:42:bucket:07}:id:983"

assert slot(keyA) == slot(keyB)
// If slot(keyA) != slot(keyC):
//     never place keyA and keyC into one cluster-server MGET.
//     verify router returns two distinct groups.
~~~

Because hash collisions can occur between different tags, tests **must not assume** slots A and C always differ solely from differing tags; pick verified non-colliding keys or branch on computed slot.

### 17.2. Barrier test for post-cache-fill race

~~~text
Reader R:
  Redis miss
  DB SELECT -> revision 41
  [pause before Redis SET]

Writer W:
  DB COMMIT revision 42
  invalidate Redis + notify L1s

Reader R:
  resumes SET revision 41

Reader C:
  GET via L1/L2
  verify version/staleness contract
~~~

Sequential testing alone may never trigger this race. Barrier tests verify revision-guard/tombstone protocols or confirm TTL bounds staleness per contract. If business rules demand absolute latest data at decision points, test origin transactions/conditional updates, not just caches.

### 17.3. Performance evaluation with representative workloads

Run at least three workload shapes:

1. **Batch keys sharing a slot:** favors `MGET`; measure saved round trips and hotspots.
2. **Batch keys spread across many slots/nodes:** tests scatter–gather/pipelining, tail latency, and connection pools.
3. **Cold cache + repeated hot keys:** tests DB bulk loads, duplicate loaders, TTLs, retries, negative caches, and origin limits.

Compare baseline (sequential `GET`s) against alternatives using **the exact same keyset, pod count, hit/miss ratio, and value-size distribution**. Measure p95/p99 latency, network bytes, Redis/DB QPS, peak memory, error rates, and stale violations. Never flood production traffic or real user data to induce test faults.

## 18. Practice scenarios and solution hints

### A. 120 keys across 75 slots; one MGET fails with CROSSSLOT

A developer passes 120 product keys to `StringRedisTemplate.opsForValue().multiGet(keys)`. Standalone Redis tests pass; Redis Cluster fails with `CROSSSLOT`.

**Analysis:** Keys span multiple hash slots. Standalone tests never exercise Redis Cluster constraints. First check whether the client/library supports cluster scatter–gather. Otherwise, group by slot and run per-slot `MGET`, or use cluster-aware pipelined `GET`/per-node routing. Never put all keys under one global hash tag just to bypass the error, as it creates a hot slot.

### B. All products of a large tenant share one hash tag

To optimize `MGET`, the team formats every key as:

~~~text
card:{tenant:42}:product:982
card:{tenant:42}:product:983
card:{tenant:42}:product:984
~~~

The API is fast under low load tests, yet in production one tenant drives most QPS and one Redis primary stays pegged hot.

**Analysis:** All keys with the same tag fall into **one slot**, preventing load distribution across products. Split the tenant into multiple stable buckets or avoid co-locating everything. Measure keys/slot, per-node latency, batch/chunk sizes, and scatter–gather cost on real workloads.

### C. MGET returns three elements, yet the app maps wrong IDs

Input is `[982, 983, 982]`; the service deduplicates to `[982,983]`, Redis returns two values in order, and the service maps those two values directly onto the caller's three positions.

**Analysis:** Deduplicating to save I/O must preserve mapping back to original positions. Build `Map<FullCacheKey, TypedResult>` per unique key, then iterate the original input to build output, keeping duplicates as contracted. Never rely on DB row order or unordered Map iteration.

### D. One Redis node times out; the API returns 404 for 30 products

A 100-item batch gets 70 hits from two nodes; the third node times out for 30 keys. The service turns `null`/exceptions into NotFound and writes negative cache entries.

**Analysis:** A timeout is **unknown**, not origin confirmation of absence. Keep the 70 valid items; the 30 items need budgeted origin fallback or `UNAVAILABLE`/whole-request failure per contract. Never negative-cache connection errors. Measure errors per node, shard/chunk, and retry activity.

### E. Redis resharding spikes p99 suddenly

During slot transfers between primaries, `MOVED`/`ASK` and retries climb. Some requests run slowly while API logs report only "cache miss."

**Analysis:** Redirects are routing events, not misses. Use a cluster-aware driver with topology refresh, `ASK` support, retry budgets, and deadlines. Add dedicated metrics for redirects, topology refreshes, command timeouts, and per-node latency; check if pipelines are sticking to old connections/nodes.

### F. Redis batching works, yet DB still runs 100 SELECTs for 100 misses

The app uses a same-slot `MGET`, gets 100 nils, and then calls `repository.findById` 100 times sequentially.

**Analysis:** You optimized the cache step without fixing origin N+1. Use origin bulk queries/chunks, map by key, enforce authorization, and separate NotFound from origin errors. Bound concurrency on cold caches; for concurrent requests hitting the same key, use per-key single-flight or micro-batching.

### G. Batch reads prices across two shards during checkout

The API fetches prices for product A and product B from two Redis nodes; between the two GETs, a DB transaction updates pricing. The API uses the combined results to finalize payment.

**Analysis:** Two GETs do not form a shared transactional snapshot. When checkout pricing requires consistency, use origin snapshots/versions or compute/verify amounts at the origin inside commit transactions/conditional updates. Redis batches can still serve **preview display**, never transactional proof.

### H. Cold cache start overloads DB despite Redis pipelining

After a deploy, Caffeine L1s across 30 pods are empty; Redis L2 was also cleared. Concurrent requests want the same IDs, and every pod bulk-loads the DB simultaneously.

**Analysis:** Pipelining/`MGET` cannot help when all keys miss. Use selective warm-up, TTL jitter, single-flight, bounded concurrent DB batches, deadline-capped fallbacks, and retry-storm controls. Monitor origin QPS/connection pools, cache fill rates, and p99 during recovery.

### I. Reading a Redis replica returns stale value and caches it in L1

Redis primary has revision 42 while replica holds 41. Bulk L2 reads route to the replica, and Caffeine L1 caches revision 41 with a fresh 10-minute TTL.

**Analysis:** Read preferences can inflate staleness; a fresh TTL does not prove the read source was fresh. Attach accurate revisions and `sourceObservedAt`, enforce freshness checks, route to primary/DB when needed, invalidate L1, and bound staleness per contract.

### J. Adding more buckets increases Redis QPS without lowering p99

The team splits a tenant hash tag into 128 buckets. 120-product batches that used to hit a few groups now scatter across many slots; cluster throughput balances out, yet each batch issues more commands and tail latency rises.

**Analysis:** This is the genuine trade-off between **locality and load balancing**. No magic bucket count fits all. Measure slot fan-out, per-node QPS, hot slots, batch p99, and network bytes. You may tune bucket count down, co-locate by common operations, or pipeline `GET`s per node without recreating hotspots.

## 19. Distributed batch read design checklist

- [ ] Defined whether the batch API is **all-or-nothing** or **per-item partial**, preserving caller order and duplicates per contract.
- [ ] Validated ID counts, parameter lengths, tenant/locale/projection, and authorization **before** cache access.
- [ ] Deduplicated by full key while keeping mapping back to caller positions and avoiding cross-tenant mixing.
- [ ] Distinguished Redis **hash slots** from **physical nodes**; same-node different-slot keys cannot share a raw `MGET`.
- [ ] `MGET` used only on same-slot keys or via **verified client scatter–gather capabilities**.
- [ ] When using hash tags, evaluated hot slots, bucket counts, key formats, and migration plans for bucket/version changes.
- [ ] Enforced bounded chunk sizes, bounded parallelism, overall batch deadlines, and connection/queue budgets.
- [ ] Handled `MOVED`/`ASK`/failovers/resharding with bounded retries and topology refreshes; never treat redirects as misses.
- [ ] Treated Redis nil as **cache miss**, Redis timeouts/errors as **unknown/error**, and only origin-confirmed absence as NotFound.
- [ ] Validated serializer/schema, scope, tenant, and revision/TTL on cached values before serving hits.
- [ ] Checked L1 first, sending only missing keys to Redis L2 without conflating two-tier hit rates.
- [ ] Used bulk origin queries or batch APIs for misses; mapped DB rows by ID, never row order.
- [ ] Never turned origin 500/timeouts, 403 denials, or replica lag into negative cache entries.
- [ ] Bounded origin fallbacks so a single failed Redis shard cannot trigger a stampede or drain DB pools.
- [ ] Defined freshness contracts: multi-shard caches are not atomic snapshots; L1 can be stale while L2 is fresh.
- [ ] Accounted for post-commit invalidation, stale-write races, versioned keys/fences, and read-your-writes on required paths.
- [ ] Handled concurrent hot-key misses via single-flight, TTL jitter, refresh/warm-up, and bulkheads.
- [ ] Measured unique keys/batch, slot/node fan-out, keys/`MGET`, round trips, Redis metadata QPS, DB QPS, p95/p99, and errors.
- [ ] Tested on multi-primary Redis Cluster (not standalone Redis only), covering `CROSSSLOT`, `MOVED`, `ASK`, timeouts, and partials.
- [ ] Ran representative-load canaries/benchmarks with rollback plans if hotspots, p99, errors, or staleness exceed budgets.

**Takeaway:** **Reading many keys in Redis Cluster does not mean one cluster-wide `MGET`.** You must understand slots, group keys by where they live, pick `MGET`/pipelining/scatter–gather based on actual client capabilities, bound fan-out, and reassemble results by original keys. On misses, batch-load the origin; on node failures, preserve the distinction between "data does not exist" and "could not retrieve data." Good design cuts both round trips and DB QPS while preventing hot slots, cache stampedes, and wrong data across multi-tier, multi-node systems.
