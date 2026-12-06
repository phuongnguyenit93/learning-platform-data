# Testing Eviction When Hitting Capacity Limits

A cache that works well when empty does not necessarily keep working well when memory is nearly full. Imagine a product catalog service holding hundreds of thousands of read results in Caffeine on every JVM plus a shared Redis tier. Under normal conditions, the hit ratio is high and p99 is low. Yet when a campaign generates many new cache keys, less-used data can be evicted, hot keys can be pushed out, many requests reload PostgreSQL concurrently, or Redis rejects writes due to `maxmemory`. If you only test `put → get` in an empty cache, the system can pass every unit test and still collapse at capacity limits.

The lesson **"Testing Eviction When Hitting Capacity Limits"** belongs to the **Testing** chapter in the **DATA_CACHING** module. The module's goal is designing caches to **reduce latency and data source load** while keeping **correctness, freshness, and capacity** under control; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching with **Caffeine, Redis, and Spring Cache**, and measuring operational impact. In this lesson, we design a test suite spanning unit, integration, and load/chaos tests, distinguishing eviction from expiration, evaluating entry-count, weight, and RAM policies, observing source impact, and ensuring caching does not introduce wrong values or data leaks under memory pressure.

**Core idea:** eviction testing is not just checking "did the cache delete some key?"; it verifies that **resource bounds are respected**, **data reloads accurately**, **the system stays stable under concurrent misses**, and **what happened can be accurately measured**.

## 1. What Is Eviction and Why Test It Separately?

**Eviction** occurs when a cache proactively drops one or more entries to obey capacity/access-frequency policies or internal constraints. Some caches also have an **admission policy** that declines to store a new candidate if its expected value is lower than existing entries.

Example:

```text
Caffeine L1:
  maximumSize = 3 entries

Initial cache:
  K1 -> V1
  K2 -> V2
  K3 -> V3

Add:
  K4 -> V4

After the system completes eviction maintenance:
  Retained entries must remain within the configured limit.
  Do not assume K1 is definitely the evicted entry.
```

Modern caches consider access history, estimated frequency, window/probation partitions, and asynchronous maintenance. Therefore, testing strict LRU order is often **testing an assumed algorithm**, not the contract of the cache actually used.

### Questions to Prove

- Is the limit enforced on **entry count**, **weight**, or **memory bytes**?
- Does the cache keep count/total weight within budget after maintenance completes?
- Do infrequently used entries yield space to a new workload?
- How is an oversized value handled?
- Does eviction produce valid cache misses and accurate source reloads?
- Are reloads coalesced/bounded when many requests miss simultaneously?
- Does reloaded data meet revision, tenant, and freshness contracts?
- Do metrics distinguish eviction, expiration, invalidation, and backend failure?

## 2. Distinguishing Eviction, Expiration, Invalidation, Admission, and Cache Errors

| Mechanism | Trigger | Meaning | Is cache backend broken? |
| --- | --- | --- | --- |
| **Capacity eviction** | Entry count/weight/RAM limit | Frees space for other data | No, if per policy |
| **TTL expiration** | Time since write/access | Entry expired per config | No |
| **Explicit invalidation** | App/event after source change | Drops invalidated entry | No |
| **Admission rejection** | Retention-value policy | Candidate not admitted | No |
| **Cache MISS** | Key lacks a usable entry on read | Must load source if contract requires | No |
| **Cache GET/SET ERROR** | Network, ACL, resource, config, OOM command | Operation did not complete cleanly | Yes, classify it |
| **Stale hit** | Entry physically present but past freshness deadline | Cannot be treated as usable hit | Not necessarily |
| **Source NOT_FOUND** | Authoritative source reports no data | Domain result | No |

### Easy-to-Confuse Example

```text
T=0: SET product:42 TTL 30s
T=31: GET product:42 -> nil
```

This may be **expiration**, not memory eviction. Conversely, if Redis still has 30s TTL yet hits `maxmemory` pressure and drops the entry at T=10, that is **eviction**.

**Seeing `GET nil` alone is insufficient to conclude why the entry vanished.** Measure eviction counters or observe provider events/causes under a controlled workload.

## 3. Cache Capacity Is Not a Single Number

Common capacity budgets:

- **Entry count:** max 10,000 mappings; simple to count, though values vary in size.
- **Logical weight:** each mapping has an app-computed weight, e.g., estimated payload bytes or recomputation cost.
- **Resident memory:** real RAM consumed by Redis/JVM, including object headers, allocator, metadata, and fragmentation.
- **Per-tenant/per-region quota:** limits by customer or data class.
- **Node/shard capacity:** Redis Cluster shards can fill unevenly.
- **Source fallback budget:** queries/minute and concurrency the source tolerates during eviction.
- **Latency budget:** time users tolerate for reloading an entry.
- **Disk/object cache:** may have separate byte or entry quotas in another tier.

**Caffeine's `maximumSize(10_000)` does not guarantee the cache uses under 10 MB.** A 2 KB value differs from a 5 MB report. Similarly, `maximumWeight(100_000)` is only in the unit defined by `weigher`—never equate it directly to JVM heap bytes.

## 4. Define Business Requirements Before Designing Tests

Product service example:

```text
Data source          = PostgreSQL product read model
L1                   = per-JVM Caffeine
L2                   = shared Redis Cluster
Cache key            = tenant + product + viewVersion
Positive TTL         = 60s
Freshness deadline   = 60s from source snapshot
L1 maximumSize       = 10,000 entries / JVM
Redis maxmemory      = per-node budget
Source safe capacity = 400 loads/s cluster-wide
Business             = ProductCard may be stale up to 60s;
                       checkout still verifies price/stock at source
```

Acceptance tests should go beyond "after adding 10,001 entries, one entry disappears":

1. The cache does not exceed its configured bound after a valid quiescent point.
2. Source values after eviction reload accurately without leaking another tenant's data.
3. API p99 under the defined workload meets SLO or degrades controllably.
4. DB load stays within budget during cold-miss bursts.
5. Redis does not silently turn `OOM command not allowed` into `NOT_FOUND`.
6. Metrics separate capacity eviction from TTL/invalidation.
7. The system recovers after pressure subsides without a retry storm.

### SLOs Must Be Measured With Realistic Workloads

A one-shot test with 100 entries does not represent 10,000 product keys/s continuously. You need **key popularity, churn, payload sizes, concurrency, and TTL**, because they govern admission and eviction behavior.

## 5. Caffeine: What Semantics Does `maximumSize` Have?

Caffeine is an in-process cache. It can be configured as:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(3)
    .recordStats()
    .build();
```

Caffeine manages capacity to optimize hit ratio (common versions use a Window TinyLFU variant). Key testing facts:

- `maximumSize(3)` is a logical entry count constraint, not 3 bytes.
- A newly put entry is not guaranteed to survive candidate admission.
- The evicted victim is not necessarily the earliest-put key.
- Maintenance/cleanup may be deferred; call `cleanUp()` or await quiescence before asserting steady state.
- Under concurrent races, `estimatedSize()` is an estimate at read time.
- Provider stats reflect provider policy; they omit business facts like usable hits or source staleness.
- A key dropped due to capacity is a normal miss, not source `NOT_FOUND`.

**Do not write `assertNull(cache.getIfPresent("oldest"))` when only `maximumSize` is specified.** If exact FIFO/LRU is required, choose a provider/algorithm with that contract and test it explicitly.

## 6. Caffeine: `maximumWeight` and `weigher`

When payloads vary widely in size:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Weigher;
import java.nio.charset.StandardCharsets;

Weigher<String, String> weigher = (key, value) ->
    value.getBytes(StandardCharsets.UTF_8).length;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumWeight(100)
    .weigher(weigher)
    .recordStats()
    .build();
```

Here **weight** is the UTF-8 payload byte length, **excluding** keys, object headers, references, cache metadata, map nodes, and JVM allocation/fragmentation. A cache with logical weight 100 **does not** prove 100 bytes of resident heap.

### Rules for Weighers

- Weight is computed at insertion/update per provider contract; if a mutable value grows internally afterward, cached weight **does not auto-update**.
- Prefer immutable values or replace the mapping when payload changes.
- Use consistent units; never mix "byte" weights with "business score" weights and call it RAM.
- Distinguish one oversized entry from many small entries.
- Measure actual heap/GC whenever performance matters.
- Test zero weight, invalid weights, and overflow per library contract.
- Never claim Caffeine `maximumWeight` bounds native/off-heap memory referenced by values.

## 7. Redis: `maxmemory` and `maxmemory-policy`

Redis enforces memory limits server-side. Depending on the policy, when allocation is needed under `maxmemory` pressure, Redis can evict keys or reject certain write operations.

| Redis policy | Eligible eviction set | General criterion | Testing note |
| --- | --- | --- | --- |
| `noeviction` | Evicts no keys under this policy | Writes needing more memory return errors | Must test error classification |
| `allkeys-lru` | All eligible keys | Approximated sampling-based LRU | Never assert exact victim |
| `allkeys-lfu` | All eligible keys | Approximated/decayed-frequency LFU | Hot-key warmup needs workload |
| `allkeys-random` | All eligible keys | Random selection | Test aggregate behavior |
| `volatile-lru` | Only keys with expiration | Approximated LRU | Keys without TTL are excluded |
| `volatile-lfu` | Only keys with expiration | Approximated LFU | Never assume non-TTL keys evict |
| `volatile-random` | Only keys with expiration | Random selection | Candidate set depends on TTL |
| `volatile-ttl` | Only keys with expiration | Prefers shorter remaining TTL per policy | Never assert strict ordering |

**Policies and algorithm details can vary by Redis version**; test against the exact Redis server/version used in production. Common LRU/LFU policies are **approximations**—they do not guarantee a specific hot key always stays or a specific cold key is always evicted.

### How Redis Differs From Caffeine in Control Scope

- Caffeine `maximumSize`/`maximumWeight` applies per **JVM cache instance**.
- Redis `maxmemory` applies per **Redis node/instance**, which may host multiple cache regions/tenants.
- One key-heavy tenant can hurt another tenant's hit rate when sharing the same Redis memory pool.
- Redis `TTL` does not replace `maxmemory`: keys with remaining TTL can still be evicted under `allkeys` policies.
- Under `noeviction`, cache `SET` can fail while `GET` for existing keys still succeeds.

## 8. Do Not Use Assumed LRU to Test LFU and TinyLFU

A broken test:

```text
PUT A
PUT B
PUT C
GET A
PUT D
ASSERT B is evicted
```

Under approximate LRU/LFU/TinyLFU, which key is evicted depends on many factors:

- Prior access frequency.
- Admission/probation windows.
- Sampling/randomness.
- Maintenance scheduling.
- Entry/weight size.
- Concurrent accesses.
- Other keys in the Redis test keyspace.
- Expiration policies.

A more contract-faithful test:

```text
Given maximumSize=3
When insert >3 distinct keys
And maintenance has settled
Then retained mappings <=3
And any missing key can be reloaded from source
And no cached value has wrong tenant/version
```

To verify hot-key preference, use **repeated workloads across multiple samples/seeds**, measuring hit-rate and retention **distributions** rather than asserting a specific key survives 100% of the time.

## 9. Eviction Testing Pyramid

| Tier | Scope | Goal |
| --- | --- | --- |
| **Unit** | Small Caffeine/cache adapter, fake source | Entry count limit, reload, value correctness |
| **Component** | Service + Caffeine + fake clock | TTL vs capacity eviction, source load count |
| **Integration** | Isolated real Redis, Spring Cache adapter | `maxmemory`/policy, OOM behavior, serializer, GET/PUT |
| **Concurrency** | N requests across one or more JVMs | Stampede, follower waits, source budget |
| **Load** | Hot/cold/skew, churn, payload sizes | Hit rate, p95/p99, eviction churn |
| **Chaos/fault** | Redis failover, `noeviction`, source throttle | Degraded path, error labels, recovery |
| **Security/regression** | Multi-tenant, revisions, negative cache | No cross-tenant leak, stale fill, or fake `NOT_FOUND` |
| **Capacity forecast** | Measured hot set and growth scenarios | Headroom, cost, bytes, shard skew |

Each tier answers a different question. **Passing unit tests does not prove Redis Cluster is safe when a shard fills**; a load test achieving target hit rate does not prove authorization is right.

## 10. Arrange–Act–Assert Structure for a Capacity Test

Good tests isolate conditions:

**Arrange**

- Fresh, empty cache instance.
- Small capacity to trigger eviction easily.
- Distinct key/value identities.
- Fake source counting physical loads.
- TTL set long enough not to expire during the eviction test.
- No unrelated workload on the same Redis/node.

**Act**

- Fill the cache deliberately beyond its limit.
- Call `cleanUp`/await quiescence where required by the provider.
- Re-read keys or invoke the cache-aside loader.
- Optionally loop hot/cold accesses to build a workload.

**Assert**

- Retained size/weight stays within limits.
- Some mapping was dropped due to capacity pressure, when the test guarantees eviction is needed.
- Reload returns the right source value.
- Every request outcome `HIT`/`MISS`/`ERROR` is instrumented properly.
- Actual source loads/retries stay within budget.
- No stale values or wrong tenants.
- No dependency on which specific key was evicted when the algorithm makes no such promise.

## 11. JUnit 5: Testing the `maximumSize` Bound

A relatively stable test of bound behavior:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CaffeineCapacityTest {

    @Test
    void cacheDoesNotRetainMoreThanConfiguredLimitAfterCleanup() {
        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(3)
            .recordStats()
            .build();

        for (int i = 0; i < 20; i++) {
            cache.put("product:" + i, "value-" + i);
        }

        // Flush pending eviction/maintenance work for this test cache.
        cache.cleanUp();

        assertTrue(cache.estimatedSize() <= 3);
        assertTrue(cache.stats().evictionCount() > 0);

        // Do not assert specifically that "product:0" must be evicted:
        // admission/eviction policy does not guarantee strict LRU.
    }
}
```

This test assumes **no concurrent accesses/inserts** and a Caffeine provider/version supporting these APIs. It proves the count cap and that eviction occurs under sufficient pressure, not exact resident heap.

### Why Not `assertEquals(3, cache.estimatedSize())`?

An admission policy may decline to keep certain candidates, though caches generally try to utilize their limit. Still, when the contract is **not exceeding the cap**, `<= 3` is the core invariant. You can also assert the cache is non-empty when checking storage capability, without requiring entry count to always equal maximum.

## 12. JUnit: Accurate Reload After Capacity Eviction

The cache-aside loader must be invoked when a key no longer has an entry:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Map;
import java.util.HashMap;

@Test
void evictedValueCanBeLoadedFromAuthoritativeSource() {
    Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(2)
        .build();

    Map<String, String> source = new HashMap<>();
    for (int i = 0; i < 30; i++) {
        source.put("k-" + i, "source-v-" + i);
        cache.put("k-" + i, "source-v-" + i);
    }
    cache.cleanUp();

    AtomicInteger loads = new AtomicInteger();
    String missingKey = source.keySet().stream()
        .filter(k -> cache.getIfPresent(k) == null)
        .findFirst()
        .orElseThrow();

    String result = cache.get(missingKey, k -> {
        loads.incrementAndGet();
        return source.get(k);
    });

    assertEquals(source.get(missingKey), result);
    assertEquals(1, loads.get());
}
```

**This is a test body** (place inside a JUnit 5 class with matching `Cache`/`Caffeine`/assertion imports). It does not require a specific key to be evicted; it locates a key absent after capacity pressure and verifies **source-of-truth reload**.

### Extension Scenario

After reload, the cache may still decide not to admit the new candidate per policy; it **can still return the right source value**. Do not assert the newly loaded key becomes resident unless the provider guarantees that.

## 13. Testing Weight With Differently Sized Payloads

Example:

```java
import java.nio.charset.StandardCharsets;

Weigher<String, String> bytesOfValue = (key, value) ->
    value.getBytes(StandardCharsets.UTF_8).length;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumWeight(16)
    .weigher(bytesOfValue)
    .recordStats()
    .build();

cache.put("a", "12345678");   // logical weight 8
cache.put("b", "abcdefgh");   // logical weight 8
cache.put("c", "12345678");   // adds logical weight 8
cache.cleanUp();

long retainedWeight = cache.asMap().entrySet().stream()
    .mapToLong(e -> e.getValue()
        .getBytes(StandardCharsets.UTF_8).length)
    .sum();

assertTrue(retainedWeight <= 16);
```

This is **illustrative test code**; place inside a JUnit method with proper imports. Recomputing logical weight on remaining values works here because the values are **immutable strings**. With mutable objects or a weigher relying on external state, recomputed weight may not match the weight Caffeine recorded at insertion.

### Why Is This Test Valuable?

Two 8-byte entries and one 1 MB entry cannot be controlled by `maximumSize(3)`. Weight-based tests verify **the budget in application-chosen units**, kept separate from actual heap checks via profiling/load tests.

## 14. Testing Values Too Large to Retain

A single entry whose logical weight exceeds the total budget:

```text
maximumWeight = 100
oversizedValue weight = 500
```

What to check:

- The loader can still **return the valid value** to the request even if policy refuses to retain it.
- After maintenance, the cache does not exceed its budget.
- Oversized entries do not repeatedly wipe out the hot working set if policy/admission protects it.
- Are oversized payloads intentionally blocked/bypassed from admission?
- Does source loading for an oversized hot key repeat excessively?
- Do API latency and serialization remain within budget?
- Do not confuse "uncacheable" with source `NOT_FOUND`.

An adapter may specify:

```text
if estimatedPayloadWeight > admissionLimit:
    return sourceValue without cache.put
    increment cache_admission_rejected_total{reason="oversize"}
```

**Do not treat `maximumWeight` as a response-size limit.** A huge result can still cause memory/network/GC pressure during the request even if the cache refuses to store it.

## 15. Testing Mutable Values: Weight Does Not Auto-Update

Scenario:

```text
T0 cache.put("report-1", object(weight=10))
T1 code mutates object internally to weight=10_000
T2 Caffeine retains old weight estimate recorded at write time
```

The cache can then exceed **real memory** relative to the logical weight tracked by the provider.

### How Should Tests Be Designed?

1. Build a cache with a payload-size weigher.
2. Put a mutable object.
3. Mutate the object after putting.
4. Verify provider stats/estimated weight do not automatically reflect the new weight.
5. Enforce application policy: immutable values or replacing the mapping with a new object.
6. Use concurrency tests to expose shared mutation when multiple users read concurrently.

**Recommendation:** cache immutable DTOs, store immutable/copied byte arrays when needed, or perform a new `put` whenever values change. This protects both capacity and correctness/cross-user data isolation.

## 16. How `maximumSize` Testing Differs From GC Testing

An in-JVM cache uses the Java heap:

```text
Cache estimatedSize = 5,000
Heap used grows from 300 MB to 1.2 GB
GC pause p99 increases
```

There is no contradiction: `estimatedSize` is only a count, not value size. In addition:

- Keys/values can have large object graphs.
- Entries can hold references to external buffers/objects.
- Short-lived allocations occur during source loading/serialization.
- Class metadata and other JVM regions consume memory.
- Caches can retain references long after consumers no longer need them.
- Automatic cleanup may not have run at the instant of observation.
- With weak/soft references in the provider, GC becomes a removal cause distinct from capacity eviction.

**Unit tests cannot draw conclusions about heap headroom.** Real capacity assessment requires heap/GC metrics, allocation profiling, and workloads mimicking production object sizes.

## 17. Eviction, Expiration, and Explicit Removal Can Co-Occur

Suppose:

```text
maximumSize = 100
expireAfterWrite = 1 minute
manual invalidate on product update
```

In a load test, a key may be absent because of:

- Max size pressure.
- TTL expiration.
- A product event invoking invalidate.
- Cache admission rejecting the candidate.
- A key namespace change after deploy.

To test **capacity eviction independently**:

- Set TTL well longer than the test duration.
- Do not invoke explicit invalidation inside the same scenario.
- Use a fresh isolated cache.
- Push entry count clearly past the limit.
- Observe provider `RemovalCause.SIZE` or eviction stats where available.
- Avoid wall-clock sleeps to infer causes.

In multi-cause integration tests, do not attribute a single `GET nil` to eviction without provenance; measure **aggregate statistics** and interpret them within observability limits.

## 18. Caffeine Removal Listeners: Event Delivery Is Not Immediate State

A configuration can attach a listener:

```java
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.util.concurrent.ConcurrentLinkedQueue;

var removed = new ConcurrentLinkedQueue<String>();

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(2)
    .removalListener((String key, String value, RemovalCause cause) -> {
        if (cause == RemovalCause.SIZE) {
            removed.add(key);
        }
    })
    .build();
```

Caffeine removal notifications may be **dispatched asynchronously** via an executor; therefore calling `cache.cleanUp()` and immediately checking `removed.size()` **does not always synchronize all callbacks**. Tests need:

- A controllable executor (such as a direct-run test executor where appropriate).
- Or a bounded-timeout await for the event to be delivered.
- No assertions on callback ordering unless guaranteed by the provider.
- Distinguishing `SIZE` from `EXPIRED`, `EXPLICIT`, `REPLACED`, and `COLLECTED` per provider API/version.
- No blocking I/O or dangerous exceptions inside the listener.
- Avoiding logging raw cache keys containing PII into logs/metrics.

**Listeners observe causes**; they are neither a business data source nor a transactional guarantee that eviction events reached all other components.

## 19. Test Expiration With Fake Time, Not Long Sleeps

An eviction test should remove `time` as a variable. When comparing expiration vs eviction, using a **fake ticker** for Caffeine is clearer than sleeping:

```java
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nowNanos = new AtomicLong();
Ticker ticker = nowNanos::get;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(2)
    .expireAfterWrite(Duration.ofSeconds(10))
    .ticker(ticker)
    .build();

cache.put("A", "value-A");
nowNanos.addAndGet(Duration.ofSeconds(11).toNanos());
cache.cleanUp();

assertNull(cache.getIfPresent("A"));
```

This proves **expiration** after 11 seconds of fake time, not capacity eviction. To test capacity, keep the ticker frozen and insert keys past the cap.

### Why Is a Fake Ticker Better?

- Independent of CI scheduling accuracy.
- No need for `Thread.sleep(11_000)`.
- Easy to test exact time boundaries/replays.
- Isolates TTL failures from memory-limit failures.

Redis server TTL follows the Redis/server clock; a Java fake ticker **never changes Redis time**. Redis integration tests require a separate strategy.

## 20. Do Not Assert a Specific Eviction Victim Under TinyLFU

Suppose a test runs:

```text
maximumSize = 100
90 hot keys: each GET repeatedly
1,000 cold keys: each read once
```

Business expectations:

- The hot set achieves a **higher hit rate** than cold scans across workloads.
- Cold scans do not flush out the cache and destroy effectiveness.
- A working set fitting within capacity stays relatively stable.
- Source load and miss spikes stay within budget.

There is, however, no guarantee that:

```text
"K-hot-17 is guaranteed never to be evicted."
```

Good tests are **statistical performance tests** with adequate sample size, explicit distributions, fixed seeds for pseudo-random harnesses, and sensible acceptance tolerances. Never test an "exact victim" unless the target policy promises a deterministic eviction order.

## 21. Test Data Must Have Realistic Sizes and Popularity

A workload using sequential keys only:

```text
k1, k2, k3, ..., k1_000_000
```

produces a **scan with almost zero reuse**. If the cache yields poor hit rates, that is a workload property rather than an eviction bug.

Another workload:

```text
80% requests -> 20% hot keys
20% requests -> 80% cold keys
```

has reuse, yet remains only one assumption. For production caches, test:

- Zipf-like hot-key skew.
- Shifting hot sets over hours or events.
- Key cardinality by tenant/region.
- Skewed payload size distributions.
- New-key churn vs repeated reads.
- Concurrent burst levels.
- TTL and invalidation cadence.
- Local L1 skew vs shared Redis.
- Whether the hot set fits in the capacity budget.

**A cache with working eviction yet low hit rate can still be a poor fit** for that workload. Tests should demonstrate **performance value**, not merely configuration status.

## 22. Redis Integration Tests Must Use an Isolated Instance

To deliberately induce memory pressure, **test only against a dedicated Redis test instance/container**. Never configure `maxmemory`, run `FLUSHALL`, insert tens of MB of keys, or tweak eviction policies on a Redis instance shared with other applications.

A Redis test setup:

```text
Dedicated Redis test node
  maxmemory = 48 MiB
  maxmemory-policy = allkeys-lru
  persistence = disabled for short-lived test
  clients = only test harness
  traffic = controlled
```

Practically, allocate enough headroom for Redis startup, protocol/connection buffers, and overhead; setting `maxmemory` below Redis's idle memory causes writes to fail immediately without producing useful measurements.

### Why Never Use Production Redis?

- Eviction can wipe cache entries belonging to other tenants.
- Memory pressure can spike latency or trigger failover.
- `CONFIG SET` can alter behavior across the entire application.
- `FLUSHALL`/`FLUSHDB` destroys data.
- Benchmark traffic can exhaust connection or network budgets.

**Isolation is a test safety requirement**, not an optional optimization.

## 23. Dedicated Redis Configuration for Testing

Example command on **a dedicated Redis test node serving only this test**, not a production operations guide:

```bash
redis-server \
  --port 6379 \
  --maxmemory 48mb \
  --maxmemory-policy allkeys-lru \
  --save "" \
  --appendonly no
```

`48mb` is illustrative and may need adjustment by Redis version/baseline. With Testcontainers, configure the Redis container with the command above; tests must connect to the mapped container port rather than assuming `localhost:6379` is always the test instance.

### Metadata to Record in Test Reports

```text
Redis version
maxmemory
maxmemory-policy
maxmemory-samples, if non-default
persistence / replication mode
number of nodes (standalone vs Cluster)
maxmemory used / baseline
test payload size distribution
total keys/commands
concurrency and duration
evicted_keys delta
write error/timeout counts
```

Without recording the environment, a pass on standalone Redis can be misinterpreted as a guarantee for a multi-shard Cluster with failover.

## 24. Redis: Designing Byte-Pressure Eviction Tests

Conceptual workflow:

```text
1. Start dedicated Redis with maxmemory and allkeys-lru.
2. Wait until healthy; record INFO memory/stats baseline.
3. Insert stable-size random/incompressible-ish payloads
   under test-prefixed keys until memory pressure occurs.
4. Continue inserts with bounded iteration count.
5. Read INFO stats again.
6. Verify evicted_keys increased under pressure,
   while Redis remained available for permitted operations.
7. Check GET for any absent entry causes cache-aside source reload.
8. Verify values loaded from source have correct tenant/revision.
9. Assert memory/eviction behavior with tolerances,
   not exact victim order.
10. Stop and dispose isolated Redis test instance.
```

**Never write an infinite loop "write until Redis dies".** Bound max keys, bytes, duration, and errors to prevent CI hangs.

### Payloads Must Be Controlled

Using trivial repeated strings or serialization differing from production yields unrepresentative memory pressure. In Redis, string overhead, key length, and allocator fragmentation affect RAM usage. Generate deterministic-size payloads and measure **real `INFO memory`**, rather than treating $N \times \text{payload bytes}$ as true memory.

## 25. Redis: Metrics Confirming Real Eviction

Commands to inspect metrics:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace
```

Relevant fields depending on Redis version:

- `used_memory`, `used_memory_peak`.
- `maxmemory` and `maxmemory_policy`.
- `mem_fragmentation_ratio`/allocator stats where applicable.
- `evicted_keys` — counter of evicted keys.
- `expired_keys` — counter of expired keys.
- `keyspace_hits`/`keyspace_misses` — server lookup stats, not application hit ratio.
- `rejected_connections` or OOM command errors if instrumented.
- Per-cache-region client stats, since Redis server has no built-in awareness of business regions.

### Measuring Deltas Properly

For an isolated test, compute:

$$
E_{\text{test}}=
evicted\_keys_{\text{after}}-
evicted\_keys_{\text{before}}
$$

Never assert `evicted_keys == N` if the Redis test process ran earlier tests. Also verify TTL is long enough so `expired_keys` does not account for most missing keys.

**`evicted_keys` is a Redis server-wide total**; do not treat it as per-tenant/per-region eviction counts when they share the backend.

## 26. Test Each `maxmemory-policy`, Do Not Extrapolate From One

| Scenario | Expected | What to verify |
| --- | --- | --- |
| `allkeys-lru` | Any key may evict under pressure | `evicted_keys` rises; do not assert exact LRU order |
| `allkeys-lfu` | Approximate frequency-aware retention | Hit/load metrics on hot/cold workload |
| `volatile-lru` | Only keys with TTL are candidates | Without enough candidates, writes can fail |
| `volatile-ttl` | Prefers shorter remaining TTL among candidates | Never assert strict order |
| `noeviction` | Evicts no keys under policy | Writes needing extra memory may error |
| Oversized object | Single write exceeds memory capacity | API classifies error/admission properly |
| Redis Cluster | One shard fills before others | Observe per-shard pressure/failures |

You do not need to run every policy in every CI build. Pick the **production policy**, migration-related policies, and one `noeviction` test to verify the app never turns OOM write errors into misses or successes.

## 27. `noeviction`: Test Write Errors, Do Not Expect Keys to Vanish

With Redis `maxmemory-policy noeviction`, when memory pressure leaves no room for a write requiring allocation, certain commands can be rejected with OOM-style errors.

### What a Proper Test Must Prove

```text
Given dedicated Redis with noeviction and small maxmemory
When filling cache until SET requires more memory than allowed
Then cache write operation reports an error
And error is NOT classified as GET MISS or domain NOT_FOUND
And authoritative source value remains correct
And API chooses explicit best-effort/degraded policy
And no infinite retry loop starts
```

Notes:

- Some commands may still succeed when full if they require no additional memory.
- `GET` on existing keys can still succeed.
- Redis memory usage includes overhead/allocations, so do not assert the exact key number that triggers OOM.
- You may need to tune memory headroom/payload size to trigger OOM reliably.
- If Redis holds locks, sessions, or consistency markers, write errors **must not be ignored** like ordinary cache PUTs.

**A cache WRITE error is not capacity eviction**, and certainly not missing source data.

## 28. Testing `volatile-*` With and Without TTL

A Redis test instance configured with `volatile-lru`:

```text
Key A: SET A value       (no TTL)
Key B: SET B value EX 60
Key C: SET C value EX 60
Memory pressure...
```

When eviction is needed, **only B/C belong to the candidate set** under volatile policies; A is excluded because it has no expiry. If all keys in the instance lack TTL, volatile policies **find no keys to evict** and writes needing memory fail.

Checks to include:

- Cacheable keys actually have TTL set.
- Intentional non-TTL keys can consume most of RAM, preventing eviction from freeing enough space.
- Expiration during the test does not happen before the test finishes (or is measured separately).
- Do not assert specifically whether B or C is evicted first.
- The application does not silently switch policies upon deployment.
- Cache PUT errors have a domain-appropriate degraded path.

### A Common Trap

A team picks `volatile-lru` assuming "every key has a TTL". If one cache region calls `SET` without `EX`, those keys **never participate in eviction**, causing write failures even when Redis holds plenty of entries. Tests should deliberately mix keys with and without TTL to expose this issue.

## 29. Testing Cache-Aside After Redis Eviction

Even though Redis `GET` after eviction legitimately returns nil, the source loader must:

- Check authorization and tenant scope before lookup/fallback.
- Bound concurrency/QPS.
- Read from the right authoritative/read-model source per consistency policy.
- Distinguish `FOUND`, `NOT_FOUND`, and `SOURCE_UNAVAILABLE`.
- Re-cache the value if policy/admission/TTL allow.
- Never reset the source hard freshness deadline when promoting L2→L1.
- Never synthesize a negative result from a Redis timeout or OOM write error.
- Apply single-flight on hot keys to prevent stampedes.

### Integration Assertion

```text
Given Redis key K was evicted due to memory pressure
And PostgreSQL source has ProductCard(tenant=A, id=42, rev=9)
When authorized tenant A calls GET K
Then Redis GET yields MISS (not network error)
And source loader returns rev9 exactly
And API responds with rev9
And cache PUT may succeed or be rejected by capacity policy
And no value from tenant B is ever served
```

**Do not require cache `SET` to succeed** if Redis is full/`noeviction`; users can still receive the valid source value when caching is a best-effort optimization.

## 30. Spring Cache: Where Capacity Is Configured and How to Test It

Spring `@Cacheable` is an **abstraction**. It does not choose eviction policy itself; the policy comes from the provider and `CacheManager` configuration.

### Caffeine-Backed Cache

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LocalCacheConfig {
    @Bean("localCacheManager")
    CacheManager localCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager();
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(1_000)
                .expireAfterWrite(java.time.Duration.ofSeconds(60))
                .recordStats()
        );
        return manager;
    }
}
```

### Cached Reader

```java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "productCard",
    key = "#p0.tenantId().toString() + ':' + #p0.productId().toString()"
)
public ProductCard read(ProductKey query) {
    return repository.load(query);
}
```

This is an **illustrative snippet needing real classes, imports, and dependencies**. Never assume this snippet enforces tenant-level authorization: enforce permissions in a facade running before every hit, and include scope in the key if representations vary by user/view.

### What to Test

- Spring injects the intended `CacheManager` into the actual bean.
- `@Cacheable` is invoked through the Spring proxy, with no self-invocation.
- Capacity matches the region/provider configuration.
- On a miss caused by eviction, the repository loader runs.
- When a manager owns multiple cache names, policies apply as intended.
- Never assume L1/L2 tiering exists merely because two `CacheManager` beans are defined.

## 31. `RedisCacheManager` Does Not Configure Redis Server `maxmemory`

In Spring Data Redis, `RedisCacheManager` can configure:

- Cache names/prefixes.
- Serializers.
- TTL/time-to-idle support depending on version/commands.
- Null caching policy.
- Transaction awareness/behavior per configuration.

However, `maxmemory` and `maxmemory-policy` are **Redis server settings**, not `@Cacheable` attributes.

Hence, a unit test on `RedisCacheManager` with `TTL=60s` **does not prove** Redis will evict via LRU when RAM fills. Run integration tests against a dedicated Redis instance with the real policy/config.

### Do Not Use `@CacheEvict` as a Capacity Eviction Test

`@CacheEvict` is **explicit invalidation**. Observing a key disappear after invoking it only proves the eviction API/application path works—it **does not** prove capacity eviction under `maxmemory` pressure.

## 32. Redis Cluster: Test When One Shard Fills Before Others

A Redis Cluster spans multiple slots/shards. Even when total cluster memory has room, a single node can:

- Hold a skewed share of hot keys.
- Experience pressure from overly broad hash tags.
- Evict more aggressively than other nodes.
- Return write errors under `noeviction`.
- Suffer latency spikes, failover, reconnects, or redirects.

**Redis `maxmemory` is enforced per node/instance**, not as one global RAM pool that auto-balances every key.

### Test Scenario

```text
Multi-shard test cluster
1. Pick valid key tags for controlled distribution.
2. Drive workloads across slots/shards.
3. Track used_memory and evicted_keys per shard.
4. Measure source fallback per cache region.
5. Shift traffic so one shard receives most hot keys.
6. Verify error/miss classification and bounded retries.
7. Controlled resharding; never serve wrong source data on MOVED/ASK.
```

Never tag millions of keys with `{tenant-A}` if that funnels everything onto a single hot slot; hash tags exist to co-locate multi-key operations, **not as a security boundary or load-balancing guarantee**.

## 33. Eviction Must Not Lose the Authoritative Source

Proper cache-aside design:

```mermaid
flowchart TD
    REQ[Authorized read] --> CACHE{Cache contains usable value?}
    CACHE -->|Yes| HIT[Return value]
    CACHE -->|No: eviction/miss| B[Bounded source loader]
    B --> DB[(Authoritative PostgreSQL)]
    DB --> RES[Validate tenant, revision, freshness]
    RES --> PUT{Safe to cache?}
    PUT -->|Yes| W[Best-effort cache put]
    PUT -->|No| SKIP[Skip cache admission]
    W --> RET[Return source result]
    SKIP --> RET
```

Evicting an entry only removes a value from the **optimization path**. It **must never erase products, orders, or balances** stored in the source of truth.

Key assertions:

- Redis `GET` after eviction may return `MISS`, while the source still returns `FOUND`.
- Never treat an evicted Redis counter as `0` for accurate reporting.
- Source results must still pass authorization, tenant, and revision checks.
- Redis `SET` may fail when full, yet a best-effort cache policy can still return the source result.
- If source capacity is exhausted, return degraded/503 per business policy—**never fake `NOT_FOUND`**.
- Never serve a stale value past its hard deadline merely because the cache lacked capacity to reload.

**Proper cache eviction preserves reconstructibility**, unless the application deliberately uses Redis as a state store—which demands a different durability contract outside basic cache-aside.

## 34. Test That Old Values Do Not Resurface After Source Updates

Timeline:

```text
T0  Redis caches Product p42, sourceRevision=8.
T1  Redis evicts p42 due to maxmemory.
T2  PostgreSQL updates Product p42 -> sourceRevision=9.
T3  Reader requests p42.
```

Expectations:

- Reader MISSes in Redis.
- Source returns revision 9.
- Cache PUT stores revision 9 if policy allows.
- User receives revision 9.
- Revision 8 is never "restored" from a side map or outdated local fallback.

Repeat this scenario when Caffeine L1 still holds revision 8. If the request demands `minRevision=9` or the business hard deadline has passed, a physical L1 hit **must not be treated as a usable hit**.

### Why Does This Scenario Matter?

Eviction exposes cache-aside bugs normally masked by warm caches: source queries missing tenant predicates, replica lag, or fallbacks reading stale backups. Good capacity tests also verify **correctness on reload**.

## 35. Testing Stale Fill When Eviction and Writers Interleave

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    A->>DB: Load Product rev8 after cache miss
    DB-->>A: rev8
    W->>DB: Update Product rev9; COMMIT
    W->>C: Invalidate/bump generation rev9
    A->>C: Late PUT rev8
    Note over C: Old candidate can resurrect
```

What to test:

1. Pause Reader A before cache PUT using a latch.
2. Commit revision 9 in the writer.
3. Apply rev9 invalidation/generation.
4. Resume Reader A to attempt PUT rev8.
5. Reader B requests revision ≥ 9.
6. Assert rev8 is never returned as a valid value.

`maximumSize` or short TTLs alone cannot prevent this. You need **version-aware puts**, revision floors/tombstones, generation keys, or source checks when required.

**Eviction and invalidation can both produce a `MISS`, yet revision semantics must still be protected.**

## 36. Testing Hot-Key Stampedes After Eviction

Suppose a key is read **5,000 times/s** and the source takes **400 ms** to load. When evicted, arrivals during one load are roughly:

$$
N=5{,}000\times0.4=2{,}000\text{ arrivals}
$$

If every request launches a SQL query, the source gets hit with 2,000 concurrent queries for **the exact same value**. Protections:

- Caffeine `get(key, loader)` coalesces same-key loads within **one cache/JVM**.
- Redis L2 shares the value across JVMs once one put succeeds.
- Add cluster-wide coordination/coalescing with deadlines if needed.
- A source bulkhead caps concurrent loads.
- Follower waits must have timeouts.
- When the leader fails, followers do not all retry at once.
- Cache write failure from a full Redis must not trigger endless leader reloads.

### Measure Three Distinct Numbers

```text
2,000 request arrivals
1-20 or more logical leaders (depending on JVMs/keys)
physical DB query attempts actually executed
```

**Never label a system "stampede-proof" just because a single-JVM unit test ran one loader.** Multi-replica integration/load tests are needed to verify the real source is protected.

## 37. Testing Concurrent Same-Key Loads With Caffeine

Barrier scenario:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

// Place inside a JUnit test with appropriate imports and assertions.
Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(2)
    .build();

AtomicInteger sourceLoads = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch allowLoaderToReturn = new CountDownLatch(1);

var pool = Executors.newFixedThreadPool(8);
try {
    var tasks = new java.util.ArrayList<
        java.util.concurrent.Future<String>>();

    for (int i = 0; i < 8; i++) {
        tasks.add(pool.submit(() ->
            cache.get("hot-product", key -> {
                sourceLoads.incrementAndGet();
                loaderEntered.countDown();

                try {
                    if (!allowLoaderToReturn.await(
                            2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("test timeout");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(ex);
                }
                return "authoritative-value";
            })
        ));
    }

    assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));
    allowLoaderToReturn.countDown();

    for (var result : tasks) {
        assertEquals("authoritative-value",
                     result.get(2, TimeUnit.SECONDS));
    }

    assertEquals(1, sourceLoads.get());
} finally {
    allowLoaderToReturn.countDown();
    pool.shutdownNow();
}
```

When concurrent calls share the same key on **one native Caffeine cache instance**, `Cache.get(key, mappingFunction)` performs atomic compute-if-absent per key per provider contract. The test above demonstrates observing a single load. Also test error/timeout paths, where followers may receive the failure and retry.

**Do not infer from this test that 20 JVMs sharing one Redis L2 automatically have global single-flight.**

## 38. Testing Overload When a Hot Key Is Repeatedly Evicted

Some heavily read keys have large payloads or get continuously pushed out by incoming keys:

```text
hot K miss
-> source load 400ms
-> cache PUT K
-> capacity pressure evicts K quickly
-> next request miss
-> source load 400ms
...
```

If `K`'s value is too large to stay cached, the system enters a **permanent miss** state.

Workload test:

1. Set `maximumWeight`/Redis RAM smaller than the hot set.
2. Mix 1–5 hot keys with many cold keys.
3. Measure source loads/s per key class without exposing raw IDs in metrics.
4. Inspect p95/p99, DB inflight, queue wait, and eviction rate.
5. Evaluate precomputation, admission control, or separate cache regions.
6. Check total cost, not just hit rate.
7. Ensure fallback loaders do not spike memory on large values.

**A system can "evict strictly per policy" and still fail its source-load SLO.** Tests must surface this risk.

## 39. Testing Admission: Not Every Miss Deserves a Cache Entry

A practically one-off query:

```text
GET /reports?from=arbitrary&to=arbitrary&filter=arbitrary
```

can generate endless rarely reused keys. Caching everything pushes hot keys out.

Admission tests should compare:

- **Always-admit** every candidate.
- **Admission by frequency/size/cost**.
- **Bypass** for oversized payloads or ultra-rare queries.
- **Region quotas** per workload type or tenant.
- **Precomputed hot reports** instead of arbitrary ad-hoc queries.

### Do Not Confuse Admission Rejection With Eviction

- **Candidate rejected:** no resident entry necessarily gets removed.
- **Resident entry evicted:** frees already-occupied capacity.
- **Cache PUT error:** backend write operation failed.

A provider may not expose all three events through the same API. When designing metrics, distinguish **application-level admission**, **provider eviction**, and inferences from missing keys.

## 40. Testing Cold Starts and Rolling Deployments

When multiple Spring Boot JVMs restart:

```text
Before deploy:
    each JVM Caffeine cache hot
After restart:
    L1 entries = 0
    Redis L2 may still be warm
```

This is a **cold-start cache miss**, not capacity eviction, yet its source impact can resemble a major eviction wave.

Test:

1. Warm L1/L2 with a steady workload.
2. Restart JVMs sequentially to simulate a rolling deployment.
3. Measure the L1 miss burst and Redis L2 traffic.
4. Run once with Redis L2 healthy and once with L2 under memory pressure.
5. Verify DB fallback budgets and p99.
6. Test bounded hot-key prewarming.
7. Check permissions, tenants, and versions across namespace changes.
8. Never prewarm the **entire keyspace** and trigger a new stampede.

**Separate `cold_start` and `capacity_eviction` metrics** so operators know whether to adjust rollout pacing or resize caches.

## 41. Testing Eviction Combined With TTL and Refresh

A Caffeine cache with:

```text
maximumSize = 10,000
expireAfterWrite = 60s
refreshAfterWrite = 20s
```

These mechanisms interact across multiple states:

- Entry is alive yet eligible for refresh.
- Refresh is running while old values may be served per provider/policy.
- Entry is evicted while refresh is in flight.
- Refresh fails because the source is unavailable.
- Key expires before refresh finishes.
- Reader specifies `minRevision` and must not use the old copy despite a physical hit.
- Redis L2 promotion preserves the original `hardExpiresAt`.

### Time-Matrix Test

| Time | Event | Assertion |
| --- | --- | --- |
| T0 | Put rev1 | Valid HIT |
| T+20s | Refresh eligible | Loader starts per provider semantics |
| T+21s | Capacity pressure | Key may be evicted |
| T+22s | Source updated rev2 | Future reload must pass version guard |
| T+30s | Old refresh finishes rev1 | Never overwrites backward if contract requires |
| T+60s | Hard deadline rev1 | Never returns rev1 as usable hit |
| T+65s | Redis timeout | Fallback/503 per policy |

Do not expect identical refresh behavior across every library. **Caffeine `refreshAfterWrite` only carries its full meaning on loading caches/compatible refresh paths; it does not create automatic background refresh for plain caches.**

## 42. Testing Eviction of Negative Cache Entries

A cache may store:

```text
Product p-42 -> NOT_FOUND
(validatedAt=T0, negativeTTL=5s)
```

When evicted for capacity, the next read must query the source rather than keeping `NOT_FOUND` in an unexpiring external state. Scenario:

```text
T0  source p42 absent -> cache negative
T1  negative entry evicted
T2  source p42 created
T3  request p42
```

Correct behavior:

- Cache miss at T3.
- Source returns `FOUND`.
- Cache may store the positive entry.
- Do not return 404 based on an evicted negative entry.
- Do not classify a Redis timeout as a negative cache entry.

**Positive, negative, zero/empty, and unavailable have distinct semantics.** Capacity eviction only drops a cached copy of an outcome; it does not alter source state.

## 43. Testing Zero and Empty Collections Under Memory Pressure

A result:

```json
{"paidOrderCount":0,"orders":[]}
```

can be a **valid business value**, not a cache miss. After eviction, reloading from the source can again compute `0`. Tests should verify:

```text
Before eviction:
  GET K -> HIT(value=0)

After eviction:
  GET K -> MISS -> source FOUND(value=0)

Under Redis timeout:
  GET K -> CACHE_UNAVAILABLE
  NOT auto substitute value=0
```

If code checks `if (!count)` or `if (list.isEmpty())` to detect a miss, this test exposes the bug. **Cache hit/miss is a lookup status**, never inferred from the value's truthiness.

## 44. Testing Tenant Isolation When Redis Holds Multiple Customers

A shared Redis cluster can encounter:

```text
Tenant A: 50,000 new keys/s from a big campaign
Tenant B: 500 hot keys, frequently read
Redis maxmemory reached
```

Under an `allkeys` policy, B's keys can also be evicted even though B caused no capacity pressure. **Tenant key partitioning alone does not guarantee RAM quotas or fairness.**

Test:

1. Warm tenant B's cache and record baseline hit rate/latency.
2. Generate A's churn in an isolated environment.
3. Measure B's cache hits, evictions/misses, source loads, and p99.
4. Verify B never receives A's data (scope isolation).
5. Evaluate quotas, admission, region separation, or capacity scaling.
6. If business SLOs require fairness, set thresholds per tenant tier rather than creating unbounded per-tenant Prometheus labels.
7. When the source is overloaded, prioritization must never drop authorization.

### Two Kinds of Isolation

- **Data:** keys/values never mix (mandatory security requirement).
- **Resources:** one tenant cannot exhaust another tenant's RAM/QPS beyond agreed limits (SLO/capacity requirement).

These are distinct goals; cross-tenant tests should verify both **correctness** and **noisy-neighbor performance**.

## 45. Testing Key Cardinality and Working-Set Growth

A dashboard key consisting of:

```text
tenant × merchant × date × currency × channel
```

With:

```text
100 tenants
50 merchants per tenant
7 days
3 currencies
4 channels
```

Maximum combinations:

$$
100\times50\times7\times3\times4=420{,}000
$$

Before even counting dynamic filters, view versions, pagination, and negative keys.

Assuming 2 KiB logical payload per value:

$$
420{,}000\times2\text{ KiB}
=840{,}000\text{ KiB}
\approx820.3\text{ MiB}
$$

This **still excludes keys, metadata, allocator overhead, and replicas**. With only 128 MiB of usable Redis RAM, all combinations cannot fit. Tests should simulate the **real working set** and measure hit rate/evictions across capacity budgets.

### Cache Investment Tradeoff

A region with vast unique keys read once per day can consume more RAM than the value it saves. Instead of caching every arbitrary query result, consider materialized daily buckets or aggregates with higher reuse.

## 46. Plotting Hit Rate Against Capacity

A capacity experiment can sweep levels:

| Illustrative Redis memory budget | Measured hit rate | Source loads/s | API p99 | Evictions/s |
| --- | ---: | ---: | ---: | ---: |
| 32 MiB | 70% | 900 | 400 ms | 2,000 |
| 64 MiB | 85% | 450 | 260 ms | 900 |
| 128 MiB | 94% | 180 | 160 ms | 230 |
| 256 MiB | 95% | 150 | 155 ms | 60 |
| 512 MiB | 95.2% | 144 | 154 ms | 10 |

**Numbers in this table are entirely hypothetical** to illustrate the methodology. They show **diminishing marginal returns**: doubling from 128 to 256 MiB may not justify the cost if SLOs are already met, whereas moving from 64 to 128 MiB cuts source load dramatically.

### Variables to Hold Constant

- Same key popularity distribution.
- Same payload sizes.
- Same QPS/concurrency.
- Same TTL and invalidation rate.
- Same Redis version/policy.
- Same app instance count and source capacity.
- Separate warmup from steady state.
- Compare percentiles and confidence intervals when variance exists.

**Never compare two capacity levels when traffic or key distributions also changed** and attribute the difference to memory.

## 47. Estimated Memory and Headroom Formulas

A simple model:

$$
M_{\text{logical}}=N_{\text{entries}}\times
(\bar S_{\text{key}}+\bar S_{\text{value}}+
\bar S_{\text{overhead}})
$$

However, on Redis/JVM, overhead and fragmentation are non-constant and must be measured.

If a Redis instance currently uses `used_memory=6 GiB` with `maxmemory=8 GiB`:

$$
\text{Nominal headroom}=8-6=2\text{ GiB}
$$

You cannot safely assume exactly 2 GiB more payload fits because of:

- Per-key overhead and allocator fragmentation.
- Temporary allocations during serialization/copying.
- Replication buffers and persistence overhead depending on config.
- Accounting differences across Redis versions.
- Node skew in Cluster mode.
- Burst traffic creating sudden new keys.

### Headroom Testing Conditions

Measure `used_memory`, `used_memory_peak`, fragmentation, `evicted_keys`, and write errors while ramping workload to the design threshold—**never rely on payload math alone**.

**Reserve capacity must account for workload growth, failover, and operational safety**, not an arbitrary fixed percentage across all environments.

## 48. Metrics Separating SIZE, EXPIRED, EXPLICIT, and OOM

Suggested metric set:

| Metric | Unit | Purpose |
| --- | --- | --- |
| `cache_eviction_total{tier,region,cause}` | Counter | Capacity vs expiration if classified by provider |
| `cache_eviction_weight_total` | Counter logical weight | Evicted weight if API supports |
| `cache_lookup_total{outcome}` | Counter | Hit/miss/error/invalid |
| `cache_admission_rejected_total{reason}` | Counter | Oversize/low-reuse bypass |
| `cache_put_total{outcome}` | Counter | Redis OOM/write error vs success |
| `cache_entries` | Gauge | Caffeine retained entries |
| `cache_weight_estimated` | Gauge | App-tracked logical weight |
| `redis_used_memory_bytes` | Gauge | Backend RAM |
| `redis_evicted_keys_total` | Counter | Redis server evictions |
| `redis_expired_keys_total` | Counter | Redis server expirations |
| `redis_memory_fragmentation_ratio` | Gauge | Track allocator/fragmentation |
| `source_load_started_total` | Counter | Actual leaders loading source |
| `source_attempt_started_total` | Counter | Actual DB/HTTP physical attempts |
| `source_inflight` | Gauge | Source concurrency |
| `source_bulkhead_rejected_total` | Counter | Source protection |
| `cache_reload_duration_seconds` | Histogram | p95/p99 reload after MISS |
| `cache_stale_write_rejected_total` | Counter | Version guard |
| `cache_invalid_scope_total` | Counter | Security mismatch |
| `commit_to_visible_seconds` | Histogram | Post-update freshness |

### Double-Counting Warning

Caffeine's `evictionCount` may count differently from a custom removal listener. **Never sum both counters into a single eviction total** when they report the same underlying event. Likewise, never sum Redis server evictions and Caffeine local evictions to infer a single "lost business keys" figure.

## 49. PromQL: Monitoring Eviction Rate and Memory Pressure

Suppose the Redis exporter exposes `redis_evicted_keys_total`:

```promql
sum by (instance) (
  rate(redis_evicted_keys_total[5m])
)
```

Percentage of Redis memory used with illustrative metric names:

```promql
100 *
  redis_memory_used_bytes
  /
  clamp_min(redis_memory_max_bytes, 1)
```

These **series names depend on the exporter**. `redis_memory_max_bytes` may be absent or 0 when no limit is configured; check actual emitted series, exclude instances without a `maxmemory` policy, and note version-specific `used_memory` accounting.

### A Useful Combined Dashboard

- Redis memory usage % per shard.
- Redis evicted keys/s and expired keys/s.
- L1 cache eviction count/weight.
- L1/L2 conditional hit/miss rates.
- Actual source QPS and p99.
- Redis GET/SET errors, especially OOM.
- API p99 and 503 rate.
- Cache key cardinality and value size distribution.

**Rising evictions alone do not mean the backend is failing**; the concern is impact on source load, tail latency, write errors, fairness, or SLOs.

## 50. Distinguishing an Eviction Spike From a Redis Timeout

Scenario A:

```text
12:00 Redis memory reaches limit.
12:01 evicted_keys/s rises.
12:02 Redis GETs still succeed, yet MISSes spike.
12:03 PostgreSQL QPS climbs, pool wait lengthens.
12:04 API p99 rises and 503s appear.
12:05 Redis SETs may still succeed under allkeys policy.
```

Here the source is overwhelmed by a **miss storm**, not necessarily Redis GET failures.

Scenario B:

```text
12:00 Redis networking timeout.
12:01 cache_get_error increases.
12:02 CacheErrorHandler suppresses errors.
12:03 all L1 misses redirect straight to DB.
12:04 PostgreSQL QPS spikes sharply.
```

Both incidents share similar API symptoms yet require different fixes:

- **Capacity pressure:** size/weight, eviction policy, admission, key churn, working set.
- **Backend timeout:** Redis connectivity, pools, routing, failover, circuit breakers.

**Never merge both into one `cache_miss_total` metric**; otherwise runbooks cannot tell which remediation applies.

## 51. Testing Caffeine + Redis L1/L2 After Eviction

```mermaid
flowchart TD
    R[Authorized request] --> K[Canonical scoped key]
    K --> L1[Caffeine L1]
    L1 -->|hit usable| O[Return value]
    L1 -->|capacity miss| L2[Redis L2]
    L2 -->|hit usable| P[Promote to L1]
    P --> O
    L2 -->|memory miss| SRC[Bounded source load]
    L2 -->|backend error| ERR[Degraded/limited source fallback]
    SRC --> DB[(PostgreSQL)]
    DB --> W[Conditional cache put]
    W --> O
```

Matrix:

| L1 | L2 | Expected |
| --- | --- | --- |
| HIT fresh | Any (L2 not queried) | Return if scope/version valid |
| MISS capacity | HIT | Promote while preserving source hard deadline |
| MISS capacity | MISS capacity | Source load with single-flight/bulkhead |
| HIT stale | L2 HIT fresh | Never keep stale L1 over fresh |
| MISS | L2 OOM SET failure after source | Return source value if best-effort |
| MISS | L2 GET timeout | `CACHE_UNAVAILABLE`, not fake miss |
| HIT low revision | L2 HIT low | Check `minRevision`; may bypass to source |
| MISS | L2 HIT wrong tenant (bug) | Security invalid, never return |

**Two `CacheManager` beans do not automatically form a tiered cache.** These tests make sense only if the application implements a coordinating tiered adapter or custom structure.

## 52. Testing Bulkheads When Both Caches Are Cold

Suppose:

```text
16 JVMs
Each local source semaphore: 8 permits
Source safe concurrent budget: 100
Redis L2 unavailable
Cold L1
```

Maximum concurrent source loads from local semaphores:

$$
C_{\text{cluster}}\approx16\times8=128
$$

128 **exceeds** the 100 budget. This illustrates that a per-JVM concurrency cap is not a global quota.

Acceptance test:

```text
Given L1 cold and Redis L2 under capacity/error pressure
When 10,000 concurrent eligible read requests arrive
Then actual source in-flight stays within safe budget
And source queue length stays bounded
And follower waits have deadlines
And rejected requests are explicitly degraded
And Redis error is not turned into NOT_FOUND
```

When using per-JVM limiters, size them for the **maximum replica count** or add a source-side coordinator/rate limiter. When HPA scales from 16 to 32 JVMs, re-verify the total concurrency budget.

## 53. Testing Full Redis Coinciding With Source Failures

A chaos test:

```text
T0 Redis near maxmemory, L1 partly cold
T1 Increase unique keys to force eviction
T2 PostgreSQL source latency rises to 500ms
T3 2,000 hot-key requests arrive
T4 Redis SET may evict/write-fail depending on policy
```

Expectations:

1. No fake business 404 or `count=0` from cache/source errors.
2. Bounded fallback and retries.
3. No unbounded queues or executor growth.
4. Cache PUT errors never retry source mutations and duplicate side effects.
5. Source deadlines/circuit breakers are observable.
6. Stale data is served only within the hard freshness budget.
7. When load drops, the system recovers gradually without a full flush.
8. Metrics report eviction, MISS, source timeouts, and user 503s separately.

**Run experiments only in authorized, safe environments**—never induce Redis memory exhaustion in production.

## 54. Eviction vs Post-Transaction Invalidation: Same Missing Key, Different Meaning

Suppose a writer runs:

```text
DB product rev9 COMMIT
Redis DEL product K
```

If Redis `DEL` succeeds, the next cache miss is **proper invalidation**, not capacity eviction. If `DEL` fails after commit, the cache can retain rev8 even though Redis is nowhere near `maxmemory`.

Testing must therefore separate:

- `@CacheEvict` or `DEL` path after a business write.
- Automatic Redis eviction from memory pressure.
- TTL expiration.
- Cache refill after source update.
- Stale-fill races.
- Loss of revision floors/tombstones if floors themselves get evicted.

**Never let a Redis capacity policy evict a version floor, lock, or dedup marker and still assume correctness holds** when those keys are part of the consistency protocol. Use durable storage, a separate region, or rebuild/revalidation mechanisms.

## 55. Keys That Should Not Share Eviction With Best-Effort Data

One Redis instance might hold:

- Best-effort `ProductCard` cache.
- Session/token state.
- Distributed locks/leases.
- Idempotency markers.
- Business counters.
- Permission-generation markers.

Applying `allkeys-lru` across everything on one instance risks **evicting critical state**. Capacity tests must expose this risk rather than checking hit ratio alone.

Design guidance:

1. Classify keys by **rebuildability**.
2. Separate backends/instances/regions for state with different durability/availability needs.
3. Never rely on a best-effort Redis cache as the sole store for payment/idempotency markers.
4. Fail closed on permission checks if authorization cannot be verified.
5. Pair distributed locks with fencing/versioning in case locks expire or vanish.
6. Test eviction/failover to see how the system behaves when markers disappear.
7. Optimize RAM for best-effort keys without sacrificing correctness.

**Cacheability is a business property, not "everything in Redis is disposable".**

## 56. Testing Source Isolation After Cache Eviction

A multi-tenant system:

```text
Tenant A orderId=42
Tenant B orderId=42

Redis shared L2 evicts both keys during pressure.
Caffeine L1 for some JVM remains warm.
```

Test:

- Authorized tenant A reloads `tenant=A,orderId=42`.
- Authorized tenant B reloads `tenant=B,orderId=42`.
- Cache keys are scoped properly in both L1 and L2.
- Source SQL always includes `WHERE tenant_id=:authorizedTenant` or proper DB RLS.
- A cached value from A is never returned to B even if a key collision bug occurs.
- A's negative `NOT_FOUND` is never reused for B.
- Source fallback enforces authorization before loading.
- Revoked users cannot bypass checks via a warm L1 hit.
- Do not log keys containing PII in eviction alerts.

**Memory pressure must never relax authorization.** A system that survives eviction yet returns another tenant's data is a severe failure.

## 57. Benchmarks: Stabilize Distributions Before Concluding

A benchmark should have three phases:

**Phase 1 — Warmup**

- Start apps/caches and selectively warm the hot set.
- Do not mix JIT/JVM cold-start latency into steady-state p99 if measuring steady state.
- Record warmup source QPS and memory peak separately.

**Phase 2 — Steady state**

- Maintain key distribution, QPS, and payload mix.
- Measure hit rate, evictions, p99, source loads, and GC.
- Run long enough for eviction/TTL/refresh to stabilize.
- Never load all keys once and measure for only a few seconds.

**Phase 3 — Pressure/burst/recovery**

- Increase unique-key rate or payload size to stress capacity.
- Observe eviction spikes, hot-key loss, and source backpressure.
- Return load to baseline and measure recovery time.
- Verify hit rate and p99 recover.
- Check stale fills/revisions during re-warming.

### Reports Must State Test Conditions

```text
CPU/RAM per JVM
Redis version, maxmemory, policy, nodes/shards
Caffeine version, maxSize/maxWeight
Payload distribution and key locality
Concurrency and QPS per phase
TTL, refresh, invalidation rate
Source query latency/capacity
Statistics sample/window duration
Confidence intervals when comparing variants
```

**Without a workload description, a 95% hit rate cannot compare two configurations.**

## 58. Quantitative Exercise: Miss Ratio and Source Load

A system has:

```text
Cache-eligible API QPS = 30,000/s
Caffeine L1 hit rate = 80%
Redis L2 conditional hit rate = 90% on L1 misses
Source safe budget = 500 physical queries/s
```

In steady state:

$$
Q_{L2}=30{,}000\times0.20=6{,}000/s
$$

$$
Q_{\text{source}}=6{,}000\times0.10=600/s
$$

**Even under normal conditions, 600 queries/s already exceeds the 500/s safe budget.** Do not wait for a Redis eviction storm to discover misconfiguration. To stay within budget:

$$
(1-H_{L1})(1-H_{L2})\le\frac{500}{30{,}000}
$$

$$
(1-H_{L1})(1-H_{L2})\le0.01667
$$

If L1 stays at 80%, L2 conditional hit rate must be:

$$
1-H_{L2}\le\frac{500}{30{,}000\times0.20}=0.08333
$$

$$
H_{L2}\ge91.67\%
$$

This assumes **each source-bound request equals one physical query**, ignoring coalescing, retries, and multi-query loaders. Real systems must measure actual source attempts.

### When Redis Eviction Drops L2 Hit Rate to 60%

$$
Q_{\text{source candidates}}=6{,}000(1-0.60)=2{,}400/s
$$

**4×** the 600/s baseline and **4.8×** the 500/s budget. Tests must confirm bulkheads/rejection/coalescing genuinely keep the DB below threshold, not just that Redis keeps returning `GET nil` cleanly.

## 59. Caffeine Sizing Problem Across 20 JVMs

Suppose:

```text
20 Spring Boot JVMs
Local Caffeine per JVM retains 5,000 hot entries
Average measured resident footprint per entry = 3 KiB
Redis shared L2 contains 50,000 entries
Average measured Redis footprint per entry = 4 KiB
```

Estimated resident data in L1:

$$
M_{L1}=20\times5{,}000\times3\text{ KiB}
=300{,}000\text{ KiB}
\approx292.97\text{ MiB}
$$

L2:

$$
M_{L2}=50{,}000\times4\text{ KiB}
=200{,}000\text{ KiB}
\approx195.31\text{ MiB}
$$

These figures **assume measured per-entry footprints**, not raw payloads alone. You still need headroom for peak allocations, replication, fragmentation, and other services/regions.

### What to Test When Autoscaling

Scaling from 20 to 40 JVMs nearly doubles total L1 RAM footprint for the same per-instance hot set. Shared Redis L2 stays one cluster yet faces higher connection/client concurrency. **Cutting L2 traffic with L1 multiplies RAM cost by the replica count.**

## 60. Acceptance Test Matrix by Failure Mode

| ID | Scenario | Expected |
| --- | --- | --- |
| 01 | Caffeine count limit 3, put 20 keys | After cleanup, retained entries ≤ 3 |
| 02 | Caffeine weight limit, varied sizes | Retained logical weight ≤ budget |
| 03 | Oversized entry | Does not breach budget; loader still returns value |
| 04 | Mutable value changes size after put | Test reveals weight does not auto-update; app policy safe |
| 05 | Hot/cold scan workload | Hit rate fits baseline/threshold; no exact victim asserted |
| 06 | Caffeine `expireAfterWrite` via fake ticker | Expiration separated from capacity eviction |
| 07 | Caffeine explicit `invalidate` | Proper removal cause and lookup |
| 08 | Caffeine removal listener | `SIZE` vs `EXPIRED` vs `EXPLICIT`; accurate callback timing |
| 09 | Caffeine reload after eviction | Accurate source `FOUND` value |
| 10 | Redis `allkeys-lru` pressure | `evicted_keys` rises and GETs remain valid |
| 11 | Redis `allkeys-lfu` pressure | Frequency workload measured; no exact victim |
| 12 | Redis `volatile-lru` with TTL keys | Only eligible TTL keys selected |
| 13 | Redis `volatile-lru` without TTL keys | Writes may error; no fake eviction |
| 14 | Redis `noeviction` full | Write error, never domain `NOT_FOUND` |
| 15 | Redis real memory accounting | Never extrapolated solely from payload bytes |
| 16 | Redis keyspace hits/misses | Never mistaken for app L2 hit rate |
| 17 | Redis Cluster shard skew | Per-shard pressure/errors visible and bounded |
| 18 | Redis Cluster `MOVED`/`ASK` | Not classified as `MISS` |
| 19 | Caffeine L1 MISS + Redis HIT | Promotion preserves source hard deadline |
| 20 | L1 MISS + L2 MISS | Bounded source load |
| 21 | L2 SET error after source load | Source result still returnable if best-effort |
| 22 | Source timeout after eviction | Explicit degraded response, never fake 404 or `count=0` |
| 23 | Same-key 1,000 concurrent requests | Coalescing reduces physical source loads |
| 24 | 1,000 distinct cold keys | Source bulkhead/rate limit engages |
| 25 | Leader source load fails | Followers do not trigger retry storm |
| 26 | Multi-JVM eviction | Never assume Caffeine provides global single-flight |
| 27 | Low-reuse random filters | Admission/bypass reduces churn |
| 28 | Negative `NOT_FOUND` evicted | Source can load newly created `FOUND` |
| 29 | Cached zero/empty value | HIT, never treat truthy/falsy as `MISS` |
| 30 | Source revision advances after eviction | Reloads newer revision |
| 31 | Old loader puts after invalidation | Version guard blocks stale fill |
| 32 | Full cache drops floor/dedup marker | Consistency protocol stays safe or test fails |
| 33 | Tenant A fills shared Redis | Tenant B correctness and SLO protected |
| 34 | Tenant A/B share resource ID | No cross-tenant reuse |
| 35 | Permission revoked mid-burst | Authorization still executes on hit |
| 36 | Rollout restarts Caffeine L1 | Cold-start source load measured and bounded |
| 37 | Redis memory pressure + slow DB | Degraded path bounded; no fabricated data |
| 38 | Redis failover when nearly full | Retry/GET/SET errors classified |
| 39 | Cache clear for debugging | Not treated as a capacity eviction test |
| 40 | Spring `@Cacheable` self-invocation | Test detects bypassed cache |
| 41 | Separate Caffeine/Redis `CacheManager`s | Not assumed to be a tiered cache |
| 42 | Serializer schema version rollout | Invalid decode distinct from MISS/eviction |
| 43 | Huge response/object | Oversize admission/GC/network guards |
| 44 | Short TTL + capacity pressure | Causes and metrics separated |
| 45 | Hot-key restore after eviction | p99 and source QPS within SLO |
| 46 | Prometheus eviction counters | No double-counting across provider/listener |
| 47 | Redis `maxmemory=0`/unlimited | Test recognizes absence of hard memory cap |
| 48 | Shared Redis key prefixes | Proper key cardinality/namespace isolation |
| 49 | Test instance cleanup | Does not wipe or reconfigure other apps' Redis |
| 50 | Repeated experiment seeds | Performance conclusions based on multiple samples |

A good matrix is **prioritized by production risk**—not every test needs to run on every commit; Redis Cluster/chaos scenarios can run nightly or in staging if local CI lacks infrastructure. However, **Caffeine unit tests plus an isolated Redis integration test** form the baseline to catch common pitfalls.

## 61. Integration Tests and Execution Environment

Illustrative Testcontainers template:

```java
// Java Testcontainers pseudocode: image version,
// dependencies, and port mappings must be pinned per real build.

@Container
static GenericContainer<?> redis = new GenericContainer<>(
    DockerImageName.parse("redis:7.4-alpine"))
    .withExposedPorts(6379)
    .withCommand(
        "redis-server",
        "--maxmemory", "48mb",
        "--maxmemory-policy", "allkeys-lru",
        "--save", "",
        "--appendonly", "no"
    );
```

**Do not assume the example image tag is always suitable**; pin a verified image digest/version and matching Testcontainers dependencies. Tests must:

- Connect to `redis.getHost()` / `getMappedPort(6379)`.
- Wait for readiness.
- Set bounded memory/CPU on the container.
- Run solely against an exclusive instance/container.
- Never use production Redis config.
- Measure baseline `used_memory`.
- Emit `evicted_keys`/`expired_keys` in failure reports.
- Tear down harness-managed containers after tests.
- Never run `FLUSHALL` against unverified endpoints.

### Pre-Pressure Safety Check

Tests can verify a **sentinel test key**, Redis ID/version, container identity, or harness-assigned ephemeral port before writing large payloads. If isolation cannot be confirmed, **abort the test** rather than risking another cache.

## 62. Eliminating Flakiness in Eviction Tests

Common causes of flaky pass/fail results:

- Asserting exact victims under approximate LRU/LFU/TinyLFU.
- TTL expiring mid-test, confusing expired with evicted.
- Async listener has not executed before assertion.
- Concurrent source loads not gated by latches.
- Redis test instance contains leftover data from another test.
- Redis `maxmemory` set too close to idle memory baseline.
- Relying on wall-clock sleeps instead of clocks/barriers.
- Slow CI CPUs making tight deadlines unrealistic.
- Unfixed random payload distribution seeds.
- Redis Cluster topology changing between assertions.
- Sample windows too short for hit-rate comparisons.
- Mixing warmup and steady state.
- Reading cumulative metric counters without computing before/after deltas.
- Client libraries performing hidden internal retries/redirects.
- Mutable cached objects changing weights/behavior unexpectedly.

### How to Stabilize Tests

- Enforce **isolation and fixed seeds**.
- Assert contract invariants, not implementation details.
- Let maintenance quiesce or use controllable test executors.
- Use latches/barriers instead of sleep for concurrency.
- Use multiple runs and sufficiently long windows for performance tests.
- Log versions, configs, and payload distributions.
- Apply sensible statistical tolerances.
- Separate deterministic correctness tests from noisy benchmarks.

**Loosening assertions excessively is a poor fix for flakiness**; identify the source of non-determinism and measure properly.

## 63. Post-Eviction SLO Testing: Beyond Hit Rate

An acceptance suite should verify:

| Dimension | Question |
| --- | --- |
| Capacity | Are RAM/weight/entry counts within reasonable bounds? |
| Performance | Do API p95/p99 meet SLO through pressure and recovery? |
| Source safety | Do DB QPS/inflight/pool wait stay within capacity budget? |
| Freshness | Are values within hard deadlines/`minRevision`? |
| Correctness | Do reloads match source values, tenants, and domain outcomes? |
| Error handling | Are `GET MISS`, Redis timeouts, and OOM `SET` kept distinct? |
| Resilience | Are bounded retries, breakers, bulkheads, and single-flight active? |
| Cost | Does added memory deliver sufficient marginal gain? |
| Observability | Are eviction, miss, error, and fallback metrics clear? |
| Operations | Are runbooks and recovery paths usable without a cluster-wide purge? |

**Illustrative** acceptance criterion:

```text
For 20-minute steady-state at 10k QPS:
- API p99 <250 ms
- 99.9% responses within freshness contract
- DB source physical attempts <=300/s
- Redis OOM write error rate = 0 in normal workload
- Redis/node memory within configured headroom envelope
- No cross-tenant response under concurrency test

During 3-minute controlled pressure:
- source attempts remain within emergency capacity budget
- requests beyond budget receive explicit degraded response
- no invalid stale value served
- system recovers after pressure subsides
```

Real thresholds must derive from your SLOs and measured systems—**never copy example numbers as default commitments**.

## 64. Runbook for Sudden Eviction Spikes

1. **Identify the cause:** memory pressure, TTL expiry, invalidation, cold rollout, or Redis command errors?
2. Inspect Caffeine eviction stats and Redis `evicted_keys`/`expired_keys` separately.
3. Check `used_memory`, fragmentation, `maxmemory` policy, and per-shard skew.
4. Check unique-key rates, filter cardinality, payload sizes, and oversized entries.
5. Compare L1/L2 conditional hit rates with physical source load counts.
6. Check source inflight/pool wait, API p99, circuit breakers, and bulkhead rejections.
7. If the DB nears overload, enable planned bounded fallbacks/degradation.
8. Do not blindly increase TTL when out of RAM; that can worsen churn.
9. For low-reuse new keys, apply admission/bypass/precomputation.
10. If hot keys keep getting pushed out, consider separate regions/weights and capacity.
11. With `volatile-*`, verify keys actually have TTLs and check eligible key counts.
12. With `noeviction`, look for `SET` OOM errors rather than `evicted_keys`.
13. Check for noisy-neighbor tenants and preserve permission scope on retries/reloads.
14. Recover controllably; never `FLUSHALL` to wipe every key cold.
15. Verify revisions/freshness once source loading stabilizes.
16. Record the incident timeline, memory/p99/QPS metrics, and root cause.

**An eviction event itself is not inherently bad**; the alarm bells are source load, tail latency, write errors, fairness, or correctness breaching committed budgets.

## 65. Comprehensive Exercise: 24 JVMs, Redis Cluster, and Three Data Classes

An e-commerce platform:

```text
Application:
    24 Spring Boot JVMs
    Caffeine L1 per JVM (maximumWeight = 64 MiB logical)
    Redis Cluster L2 (maxmemory = 512 MiB/node)
    Redis policy = allkeys-lfu

Source:
    PostgreSQL product/order read model
    Safe total source physical query budget = 600/s
    Source read duration ~200ms

Traffic:
    20,000 product reads/s
    L1 usable hit = 85%
    L2 conditional hit = 90% when warm
    During eviction pressure L2 conditional hit = 50%

Value classes:
    ProductCard: 2 KiB common, many hot keys
    DailyReport: 1 MiB rare, keyed by many filters
    Negative NOT_FOUND: small, 5s TTL

Security:
    Multi-tenant key space
    Authorization required on every request
    User-specific price view for some users

Events:
    DB updates product rev8 -> rev9
    Redis eviction and invalidation may interleave
    Cold restart of 8 JVMs during traffic
```

### Questions

1. When does a cache remove an entry for capacity vs TTL?
2. With Caffeine `maximumWeight`, why is 64 MiB logical not 64 MiB of JVM heap?
3. Why should TinyLFU/LFU tests avoid asserting which specific key was evicted?
4. Should a rarely read 1 MiB report always be admitted to L1/L2?
5. Can Redis `allkeys-lfu` ever evict a hot key?
6. Does `Redis maxmemory=512 MiB/node` mean total Cluster RAM acts as one self-balancing bucket?
7. How many source candidates/s arise when Redis L2 hit rate drops to 50%?
8. Roughly what source concurrency occurs at baseline with 200 ms query service time and baseline QPS?
9. Is the 600/s source budget sufficient at baseline?
10. If `noeviction` replaces `allkeys-lfu`, how do test expectations change?
11. What happens under Redis `volatile-lru` if no keys have TTL?
12. A cached `NOT_FOUND` is evicted and the product is then created: what is the right response?
13. The cache holds `COUNT=0`; does eviction turn `0` into a fake MISS?
14. L1 holds rev8 while L2 has rev9: what decides which value is returned?
15. Can an old loader reading rev8 put after rev9 invalidation? What blocks it?
16. Does Caffeine across 24 JVMs share one distributed eviction policy?
17. Does Redis eviction automatically clear local L1 caches?
18. Do multi-key hash tags provide tenant-specific Redis ACLs?
19. How can one tenant creating 100,000 new keys impact another tenant?
20. How do you test that 1,000 requests for the same hot key do not cause 1,000 DB loads?
21. When cache PUT hits OOM yet the source read succeeds, what should the API do?
22. Should permission checks be dropped when source fallback slows down?
23. Which metrics separate eviction, expiration, and Redis errors?
24. How many pressure/warmup phases should be used to test recovery?
25. When Redis recovers, why avoid `FLUSHALL` to "clean up" in production?
26. If L1 `maximumWeight` increases, which extra JVM metrics should be watched?
27. Should a `FINAL` report live only in Redis? Why or why not?
28. Propose at least 10 assertions for the test plan.
29. Name two reasons capacity tests become flaky.
30. What runbook steps and alerts are needed when a miss storm overloads the DB?

### Quantitative Analysis

L2 reads when L1 hit rate is 85%:

$$
Q_{L2}=20{,}000(1-0.85)=3{,}000/s
$$

Normal source load with 90% L2 hit rate:

$$
Q_{\text{source,normal}}=3{,}000(1-0.90)=300/s
$$

Within the 600/s budget.

When eviction drops L2 hit rate to 50%:

$$
Q_{\text{source,candidate}}=3{,}000(1-0.50)=1{,}500/s
$$

**5×** baseline and **2.5×** budget. With 200 ms per query:

$$
L_{\text{baseline}}\approx300\times0.2=60
$$

$$
L_{\text{pressure}}\approx1{,}500\times0.2=300
$$

That is the expected concurrent source load in a simplified steady-state model **without coalescing/rate limits and assuming constant latency**. In reality, latency rises once pools saturate, compounding the problem.

### Solution Direction

- Keep hot `ProductCard`s and isolate them from low-reuse reports via admission/region strategies.
- Enforce max weight/size and measure actual resident heap and Redis memory.
- Protect the source with global budgets, source bulkheads, single-flight, and degraded policies.
- Use short negative cache TTLs and never merge `CACHE_UNAVAILABLE` with `NOT_FOUND`.
- Use version floors/candidate revision guards against stale fills.
- Keep authorization and tenant predicates running on both cache hits and misses.
- Classify Redis eviction, Redis OOM writes, and TTL expiration separately.
- Build tests for pressure, cold starts, and cluster skew with end-to-end metrics.
- Report Redis memory budgets **per node**, never assuming automatic cluster-wide balancing.
- Persist `FINAL` reports in durable storage; use Redis solely as an acceleration cache.

## 66. Final Acceptance Checklist

- [ ] Know whether the cache limits entry count, logical weight, or server memory.
- [ ] Document the exact eviction policies used in Caffeine and Redis.
- [ ] Never assert exact victims under approximate or admission-filtered policies.
- [ ] Separate eviction, expiration, invalidation, admission rejection, and backend errors.
- [ ] Caffeine `maximumSize` tested after appropriate maintenance/`cleanUp`.
- [ ] Caffeine `maximumWeight` tested with payloads of varied sizes.
- [ ] Weight is never confused with actual heap footprint.
- [ ] Mutable cached values and oversized entries have explicit policies/tests.
- [ ] Caffeine listener/callback timing does not introduce flakiness.
- [ ] Fake tickers are used when testing Caffeine TTL.
- [ ] Redis pressure tests run exclusively on isolated instances/containers.
- [ ] Tests enforce upper bounds on key count, bytes, duration, and retries.
- [ ] Redis `maxmemory`/policy/version are recorded in test reports.
- [ ] Redis `evicted_keys` and `expired_keys` are measured as deltas.
- [ ] Memory headroom, fragmentation, and peak usage are observed.
- [ ] `allkeys-lru`/`lfu` tests do not demand strict victim ordering.
- [ ] `volatile-*` tests mix keys with and without TTL.
- [ ] `noeviction` tests detect OOM write errors rather than treating them as `MISS`.
- [ ] Redis Cluster tests include per-shard pressure and hot-slot scenarios.
- [ ] Source values reload accurately after eviction.
- [ ] Cache PUT errors never turn existing source data into `NOT_FOUND`.
- [ ] Cache `MISS` bursts cannot issue unbounded source queries.
- [ ] Source rate/concurrency budgets are verified under pressure.
- [ ] Multi-JVM local single-flight is never confused with global single-flight.
- [ ] Same-key leader failure and follower retry storms are tested.
- [ ] Stale-fill, version-floor, and `minRevision` races are tested.
- [ ] Negative caches and `value=0` are classified accurately.
- [ ] Cross-tenant/user access control holds on cache hits and reloads.
- [ ] Best-effort Redis caches are never the sole store for critical state.
- [ ] L1/L2 TTLs never extend source hard deadlines during promotion.
- [ ] Cold starts, hot/cold workloads, key churn, and payload skew are tested.
- [ ] Capacity vs hit-rate/source-load/latency curves are plotted.
- [ ] Cache region/tenant noisy-neighbor risks are evaluated.
- [ ] Provider metrics are not double-counted via custom listeners.
- [ ] API p95/p99, DB QPS/inflight, and GC are monitored.
- [ ] Redis GET/SET/EVICT errors are separated from `MISS`.
- [ ] Never run `FLUSHALL` or modify `CONFIG` on shared environments.
- [ ] Runbooks exist for eviction surges and controlled recovery.
- [ ] CI flakiness factors, fake clocks, and reproducible workload seeds are checked.
- [ ] Test results are interpreted within the measured scope/workload, not extrapolated recklessly.

## Conclusion

**Testing eviction when hitting capacity limits** is not an exercise in finding one specific key to prove LRU works. What must be proved is that the cache **honors resource limits per the provider contract**, data **reloads accurately and safely from the source**, the system **avoids cache stampedes or source overload** when eviction occurs, and metrics **track eviction, expiration, errors, and admission separately**.

With **Caffeine**, test `maximumSize`, `maximumWeight`, weighers, maintenance, listeners, hot/cold workloads, and per-JVM concurrency. With **Redis**, test `maxmemory`, `maxmemory-policy`, memory pressure, `evicted_keys`/`expired_keys`, `noeviction` write failures, and shard skew on **isolated test instances**. With **Spring Cache**, remember `@Cacheable` is only an abstraction: eviction belongs to the underlying provider and `CacheManager`; test real beans, proxies, and cached read paths.

In **DATA_CACHING**, caching succeeds when it cuts latency and source load **without sacrificing correctness, freshness, security, or capacity**. A trustworthy acceptance report therefore does not merely state "eviction passed"—it provides **the workload, capacity curve, p99, actual source QPS, memory headroom, freshness, tenant isolation, and error behavior**. A well-designed cache can lose any entry under policy without **losing business truth or the safe availability of the system**.
