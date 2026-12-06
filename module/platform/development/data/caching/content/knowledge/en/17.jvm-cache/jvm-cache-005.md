# Strong, Weak, and Soft References in Cache Management

> **Module:** DATA_CACHING · **Chapter:** Caching in the JVM

When a Java application uses an in-process cache, every entry lives inside a **JVM-managed object reference graph**. If a cache holds objects via **strong references**, the garbage collector (GC) cannot reclaim those objects simply because the rest of the application stopped using them. If the cache holds them via **weak references** or **soft references**, entries can vanish whenever GC runs — even before TTL expires and without the application calling `invalidate()`.

These three reference types therefore directly impact **hit ratio, heap usage, GC latency, cache misses, and data source load**. They are not three levels of TTL, nor do they provide three guarantees of “how long an entry is kept”. Misusing weak references for keys constructed anew on each request can drop the cache hit rate to nearly zero; using soft references in place of memory limits can trigger mass evictions under heap pressure and unleash a **cache stampede** onto the database.

In the **DATA_CACHING** module, the goal is to design caches that cut latency and source load while controlling **correctness, freshness, and capacity**. This lesson covers strong, weak, and soft references in Java; illustrates `WeakHashMap`, `ReferenceQueue`, and Caffeine `weakKeys()`/`weakValues()`/`softValues()`; and connects them to TTL, eviction, Redis L2, Spring Cache, GC measurement, and practical testing.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **strongly reachable**, **weakly reachable**, and **softly reachable** from the JVM reachability perspective.
2. Explain why strongly referenced caches can occupy heap for a long time, and why weak/soft references carry no lifetime guarantees.
3. Use `WeakReference`, `SoftReference`, and `ReferenceQueue` with proper semantics; never mistake `System.gc()` for a deterministic test mechanism.
4. Recognize `WeakHashMap` traps: values retaining keys, ephemeral keys, `equals()`/`hashCode()`, and thread safety.
5. Compare Caffeine's default **strong keys/values** against `weakKeys()`, `weakValues()`, and `softValues()`; explain **identity equality** consequences.
6. Choose size limits, TTL, refresh, and policy-driven eviction instead of delegating cache management entirely to GC.
7. Measure hits/misses, GC-collected entries, heap/GC pauses, allocations, DB QPS, and p95/p99 for in-JVM caches.
8. Test multi-instance L1 Caffeine + Redis L2, invalidation, cache stampedes, and permission or source-failure edge cases.

## 2. Foundation: The JVM Reclaims Objects by Reachability

GC primarily determines which objects remain **reachable** from a set of roots (*GC roots*) such as active stack frames, static fields, and JVM-defined roots. It does not simply ask “how long ago was this object created?” or “does this object have a TTL?”.

~~~mermaid
flowchart TD
    R["GC roots"] -->|"strong"| Cache["Cache object"]
    Cache -->|"strong"| A["Key / value A"]
    Cache -.->|"weak"| B["Key / value B"]
    Cache -.->|"soft"| C["Key / value C"]
    Other["Another strong path"] -->|"strong"| B
    Other -->|"strong"| C
~~~

In this diagram, B and C still have an independent strong reference path, so **you cannot conclude they will be collected** merely because the cache holds weak/soft references to them. Reachability is evaluated over the **entire object graph**, not just the reference field inside the map.

### 2.1. Strongly Reachable

An object is strongly reachable when a valid path of strong references leads to it from GC roots. If a cache holds strong keys/values, objects can remain alive long after the request ends.

### 2.2. Softly Reachable

Under Java's reachability model, an object is *softly reachable* when it is **no longer strongly reachable** yet can still be reached through a soft reference. GC may reclaim it according to its policy and memory pressure. There is no promise that it will stay alive for any specific duration.

### 2.3. Weakly Reachable

An object is *weakly reachable* when no strong or soft paths reach it, yet it is still pointed to by a weak reference. When GC processes an object in that state, the weak reference can be **cleared** and the object reclaimed. It does not need to wait until heap is “nearly full” as commonly associated with soft references.

### 2.4. Do Not Substitute Reachability for Usage Authorization

“GC still holds the object” does not mean “the cached value is still valid”. A DTO collected from cache is easy to reload, whereas a DTO still sitting in heap may be **stale**, belong to another tenant, or carry recently revoked permissions. Data policy and memory policy are **two independent layers**.

## 3. Strong References: The Right Default for Bounded Caches

Consider a standard map:

~~~java
Map<String, CourseView> cache = new ConcurrentHashMap<>();

cache.put("course:v3:t17:735:vi", courseView);
~~~

`ConcurrentHashMap` holds **strong references** to keys and values. After the write method exits, as long as the map stays reachable and the entry is not removed, the cache keeps both key and value strongly alive.

### 3.1. Advantages

- Entries do not vanish unpredictably just because GC sweeps the heap.
- Hit/miss behavior is predictable; entry removal follows cache operations and policies.
- Keys match via standard `equals()`/`hashCode()`, fitting value keys recreated on every request.
- Ideal for immutable DTOs, hot keys, stable lookups, and cache-aside with TTL/invalidation.

### 3.2. Weakness When Unbounded

~~~text
Cache retains 2,000,000 DTOs
Each DTO + retained object graph averages 1 KiB
=> Roughly 1.9 GiB of raw data kept reachable
~~~

This is only an approximation; real usage adds keys, buckets, map nodes, headers, alignment, child objects, and GC overhead. On a map that only receives `put` without bounds, retained memory can grow until heap runs short.

**The standard solution is not switching all entries to soft references.** For business caches with stable keys, prefer **strong references + size/weight limits + TTL + invalidation**, such as Caffeine `maximumSize` and `expireAfterWrite`.

## 4. WeakReference: Objects Can Vanish After GC

`java.lang.ref.WeakReference<T>` does not strongly retain its referent. Once no strong or soft paths remain to the referent, GC can clear the weak reference in an appropriate cycle.

~~~java
CourseView course = repository.loadCourse(735L);
WeakReference<CourseView> weak = new WeakReference<>(course);

// While course remains a strong reference,
// weak.get() can return the same object.
CourseView first = weak.get();

course = null;
first = null;

// Never assume the object is reclaimed at this exact instant.
// GC may not have run or another strong reference may still exist.
CourseView later = weak.get(); // may be the object or null
~~~

### 4.1. When Are Weak References Useful?

- Linking metadata to **objects whose lifecycles are managed elsewhere**, without letting the cache become the sole reason the object stays alive.
- Attaching metadata to an instance/type/class so that when nothing else uses that instance, the metadata can be dropped.
- Certain canonicalization tables or association maps where identity and GC scope are well controlled.
- Temporary caches for objects strongly owned elsewhere, **if misses are acceptable whenever no owner remains**.

Do not interpret “weak references save RAM” as “all business value caches should use `weakValues`”. If requests only hold a DTO on the stack for a few milliseconds, a weak-value cache can lose nearly all values on the very next GC.

### 4.2. Checking `get()` Properly

~~~java
WeakReference<CourseView> ref = weakCache.get(key);
CourseView value = (ref == null) ? null : ref.get();

if (value == null) {
    // Either never cached, or referent was already cleared by GC.
    value = loadWithCoordination(key);
}
return value;
~~~

Once `ref.get()` returns an object into a used local variable, `value` is a strong reference for as long as it remains live per program semantics. However, **reading `ref` twice** can yield different results if no strong reference is held between calls. Always read it **once** into a local variable rather than writing `if (ref.get()!=null) use(ref.get())`.

### 4.3. System.gc() Is Not a Deterministic Verification Mechanism

`System.gc()` is only a **hint** to GC; the JVM may ignore, defer, or handle it differently. A test asserting `System.gc(); assert weak.get()==null;` is not portable or reliable across JVMs and collectors. When verifying entry reclamation capability, combine structural logic checks with an integration test under GC/memory pressure using timeouts and criteria independent of a single GC call.

## 5. SoftReference: Neither a TTL Policy Nor a Reliable Heap Cap

`java.lang.ref.SoftReference<T>` lets a referent remain alive when only softly referenced, allowing GC to clear it per memory-management decisions.

~~~java
CourseView loaded = repository.loadCourse(735L);
SoftReference<CourseView> soft = new SoftReference<>(loaded);

loaded = null;

CourseView current = soft.get();
if (current == null) {
    // Referent is gone; reload per cache miss policy.
}
~~~

### 5.1. “Soft” Does Not Mean “Keep Until Exactly 10% RAM Remains”

No standard Java contract forces GC to:

- Keep soft entries for at least 5 minutes.
- Clear only when heap exceeds 90%.
- Reclaim an exact fraction of entries under load.
- Clean up strictly from least recently used (LRU).
- Prevent every `OutOfMemoryError` when a cache consumes lots of RAM.

Exact soft-reference reclamation depends on JVM/collector implementation and flags, GC timing, memory pressure, and other references. Never write SLOs like “soft cache will auto-evict cleanly when heap drops to 5%”—no such guarantee exists.

### 5.2. Why Are Soft-Value Caches Usually Unpredictable?

Suppose an API runs 8 JVMs, each holding 50,000 values via soft references. When a JVM experiences memory pressure and GC clears many values, a wave of subsequent requests turns into **cache misses**:

~~~text
Memory pressure
   -> GC clears many SoftReferences
   -> cache hit ratio drops abruptly
   -> thousands of requests load from Redis/DB
   -> CPU/network/DB QPS surge
   -> response times worsen right when the system is already strained
~~~

Soft references can help in specialized cases, yet **must not be treated as a substitute for bounded eviction** when predictable latency SLOs and steady source load are needed.

### 5.3. Soft References Do Not Protect Freshness Either

A value at `sourceVersion` 41 can remain softly retained even after the primary commits 42; GC has no idea which version is valid. Ensuring freshness still requires TTL/invalidation/commit watermarks/version checks and read-your-writes policies.

## 6. Comparison Table: Strong, Weak, Soft

| Property | Strong Reference | Weak Reference | Soft Reference |
| --- | --- | --- | --- |
| Keeps referent alive when only cached? | **Yes** | **No**; can be reclaimed when GC processes weakly reachable objects | **May** keep temporarily, though GC can clear it |
| When is it cleaned up? | When strong reachability from cache and elsewhere ends | By GC once no strong/soft reachability remains | By GC decision, typically tied to memory pressure |
| Guaranteed TTL/lifetime? | No, unless added by policy | **No** | **No** |
| Predictable hit ratio? | Relatively predictable with size/TTL policies | No, unless a strong owner exists | Unstable under GC/memory pressure |
| Suits value-based keys (`String`/fresh records)? | Usually yes | Must understand weak-key identity/retention | Does not address key identity |
| Replaces `maximumSize`/TTL? | No | No | No |
| Visible GC effect on cache? | Via heap pressure; does not clear strong entries | Can clear referents and cause misses | Can clear en masse and cause misses |
| Typical use case | Bounded L1 Caffeine DTO cache | Associations tied to owner lifecycle | Special cases tolerating unpredictable reclamation |

**Note:** Other GC roots/reachable paths can still keep a weakly/softly referenced referent alive. This table describes cases where the cache holds the **only** reference of that kind.

## 7. WeakHashMap: Weak Keys, Strong Values

`WeakHashMap<K,V>` is a map with **weak references to keys**. It does not weakly reference values by default. An entry can be removed once its key loses strong reachability elsewhere; that behavior is not TTL.

~~~java
Map<LookupKey, CourseView> weakKeyMap = new WeakHashMap<>();

LookupKey key = new LookupKey(17L, 735L, "vi");
weakKeyMap.put(key, repository.loadCourse(735L));

// While key remains strongly held, lookup can succeed:
CourseView value = weakKeyMap.get(
    new LookupKey(17L, 735L, "vi"));

key = null;
// Once no strong references to the original key remain and GC runs,
// the entry may be removed; there is no fixed timestamp.
~~~

Assume `LookupKey` is a record or class properly implementing content-based `equals()`/`hashCode()`. `WeakHashMap` uses key equality semantics on lookup while the entry still exists; looking up with a **different but equal object** can succeed. This **differs** from Caffeine `weakKeys()`, examined shortly.

### 7.1. Trap One: The Value Strongly Retains the Key

If the value holds a back-reference to the key:

~~~java
final class CachedComputation {
    private final LookupKey originalKey;
    private final byte[] payload;

    CachedComputation(LookupKey key, byte[] payload) {
        this.originalKey = key;
        this.payload = payload;
    }
}

WeakHashMap<LookupKey, CachedComputation> map =
    new WeakHashMap<>();

LookupKey key = new LookupKey(17L, 735L, "vi");
map.put(key, new CachedComputation(key, new byte[1024]));
key = null;
~~~

The strong graph is then:

~~~text
GC root -> WeakHashMap -> STRONG VALUE -> originalKey
                          ^                    |
                          |____ strong ________|
WeakHashMap --weak key--------------------------> originalKey
~~~

Because the map holds values strongly and the value holds the key strongly, **the key stays strongly reachable**. Weak keys in the map cannot make the entry disappear. This is a common retention bug, especially with values/closures/listeners holding back-references or owner objects.

### 7.2. Trap Two: Ephemeral Keys Created per Request

In the earlier snippet, nothing else may retain the original `LookupKey` after the method returns. GC can reclaim the entry even though it was just put and business TTL hasn't elapsed. For value-based cache keys like `tenant:id:locale`, strong keys + TTL/size policies are far easier to reason about.

### 7.3. Trap Three: Concurrency

`WeakHashMap` is **not thread-safe**. In multi-request services, never share it across threads without proper synchronization. `Collections.synchronizedMap` covers individual operations, yet iterations still require explicit locking per the docs; for production caches, prefer dedicated concurrent cache libraries.

### 7.4. Avoid Confusing Disappearing Entries with Data Bugs

Because GC can expunge weak keys between accesses, `size()` and `get()` can reflect changing entry counts without `remove()` calls. `get()==null` may mean missing key, cleared value, or expunged entry; never treat it as proof that the entity **does not exist in the database**.

## 8. ReferenceQueue: Detecting Cleared Referents

`ReferenceQueue<T>` lets code process references enqueued by the JVM during GC handling. It is useful when a custom cache must clean up **entry metadata** after a referent is cleared.

Illustrative example using weak values and removing only the mapping of the dead reference:

~~~java
import java.lang.ref.Reference;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.util.concurrent.ConcurrentHashMap;

final class WeakValueStore {
    private final ReferenceQueue<CourseView> queue = new ReferenceQueue<>();
    private final ConcurrentHashMap<String, ValueRef> values =
        new ConcurrentHashMap<>();

    private static final class ValueRef
            extends WeakReference<CourseView> {
        final String key;

        ValueRef(
                String key, CourseView value,
                ReferenceQueue<CourseView> queue) {
            super(value, queue);
            this.key = key;
        }
    }

    void put(String key, CourseView value) {
        drainQueue();
        values.put(key, new ValueRef(key, value, queue));
    }

    CourseView get(String key) {
        drainQueue();
        ValueRef ref = values.get(key);
        return ref == null ? null : ref.get();
    }

    void drainQueue() {
        Reference<? extends CourseView> polled;
        while ((polled = queue.poll()) != null) {
            if (polled instanceof ValueRef dead) {
                values.remove(dead.key, dead);
            }
        }
    }
}
~~~

The illustration assumes Java supports `instanceof` pattern matching (Java 16+ per language level) and a defined `CourseView` type. This is **not a production-ready cache**: it lacks max size, TTL, single-flight, source reload, metrics, and error handling. It only demonstrates **ReferenceQueue + cleanup**.

### 8.1. Why `remove(key, deadRef)` Matters

Suppose key K's value A was cleared; before cleanup runs, another request puts a new value B for K. If cleanup called unconditional `remove(K)`, it would **delete the new B too**. `remove(K, deadRef)` removes the entry only if the map still holds **that exact old reference**.

### 8.2. Enqueue Timing Is Not a TTL Schedule

GC and queue processing **provide no exact expiration timestamp**. Never design an SLA claiming “entries will be cleaned after 60 seconds via ReferenceQueue”. When TTL or memory bounds are needed, use explicit expiration/maintenance policies.

## 9. Caffeine Default: Strong Keys and Strong Values

Caffeine is a popular choice for **in-JVM L1 caching**. A typical starting configuration for business DTOs is:

~~~java
Cache<String, CourseView> courseCache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
~~~

Without weak/soft options enabled, Caffeine retains keys and values using **strong references** by default; eviction, expiration, and explicit invalidation control entry age and working set.

### 9.1. Why Are Strong + Bounded Defaults Easier to Operate?

1. `String` keys recreated with identical content still hit via `equals()`/`hashCode()`.
2. Expected bounds can be set using `maximumSize` or `maximumWeight` with an appropriate `weigher`.
3. Write/access TTLs have clearer semantics than “whenever GC decides”.
4. Hit/miss, load success/failure, and eviction metrics can be tracked alongside GC/memory metrics.
5. Mutations and invalidations have explicit control paths instead of hoping GC detects source changes.

**Limitations:** `maximumSize` is a cache eviction policy, not a strict instantaneous hard bound on objects/bytes in heap under all concurrency. `maximumWeight` depends on the app-defined `weigher` and does not measure deep heap size automatically. Monitor real heap and payload sizes.

### 9.2. Do Not Cache Shared Mutable Objects

If `CourseView` is mutable, one request can mutate it directly inside the cache, exposing unverified state to other requests. Cache **immutable DTOs** or snapshots with clear contracts; update the source via transactions and then invalidate/refresh rather than mutating cached objects arbitrarily.

## 10. Caffeine `weakKeys()`: More Than Just GC Timing Changes

~~~java
Cache<LookupKey, CourseView> cache = Caffeine.newBuilder()
    .weakKeys()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .build();
~~~

When `weakKeys()` is enabled, Caffeine holds keys with weak references and **compares keys by identity (`==`)**, differing from normal `equals()` semantics. This change easily causes unexpected misses in business caches.

### 10.1. Two Equal Keys May Not Hit

~~~java
record LookupKey(long tenantId, long courseId, String locale) {}

LookupKey a = new LookupKey(17, 735, "vi");
LookupKey b = new LookupKey(17, 735, "vi");

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false

cache.put(a, repository.loadCourse(735L));

// With weakKeys(), getIfPresent(b) is not equivalent to a:
CourseView fromB = cache.getIfPresent(b); // typically null
CourseView fromA = cache.getIfPresent(a); // can hit
~~~

In a default strong-key cache, two record keys `a` and `b` with identical contents share the entry. With `weakKeys()`, they have **different object identities**. Even while `a` remains strongly reachable, looking up with `b` will miss.

### 10.2. When `weakKeys()` Makes Sense

One valid use case is metadata attached to a key's **exact object identity**, such as a `Class<?>`, descriptor, or handle whose lifecycle is owned elsewhere. Once the owner drops the key object, the cache should not be the sole reason that key or classloader stays alive.

However, a `Class<?>` or classloader can still be strongly referenced elsewhere, so `weakKeys()` alone does not guarantee class unloading. Values must also never accidentally hold strong back-references to the key or classloader.

### 10.3. When `weakKeys()` Does Not Make Sense

- REST endpoints constructing `new LookupKey(...)` on every GET.
- Keys built with `String.format(...)` or fresh string concatenation per request.
- Business lookups relying on record `equals/hashCode`.
- TTL or read-your-writes needs requiring entries to survive for a set window.

In those cases, **strong keys with size + TTL** are far more appropriate. Never call `String.intern()` merely to “fix” identity misses without assessing retention, scope, and key volume impacts.

## 11. Caffeine `weakValues()` and `softValues()`

### 11.1. Weak Values

~~~java
Cache<String, CourseView> weakValueCache = Caffeine.newBuilder()
    .weakValues()
    .maximumSize(10_000)
    .build();
~~~

Values are held weakly; if no other strong references point to `CourseView`, GC can clear it. Caffeine applies **identity equality** to values when `weakValues()` is enabled, unlike content-based `equals()`. This affects `asMap` operations, conditional removal, and value comparisons; do not extrapolate from strong-value map behavior.

For short-lived DTOs created solely for caching, `weakValues()` can cause sharp hit-ratio drops after GC. If another service/component strongly holds the value, the cache may keep hitting, with lifetime governed by that **external owner**.

### 11.2. Soft Values

~~~java
Cache<String, CourseView> softValueCache = Caffeine.newBuilder()
    .softValues()
    .maximumSize(10_000)
    .build();
~~~

`softValues()` holds values via soft references; reclamation depends on GC and heap pressure. Caffeine likewise uses identity semantics for values under this reference mode. It **is not a guarantee of a specific RAM bound**, nor does it replace `maximumSize`, TTL, or cache stampede protections.

### 11.3. Combine Capacity Limits and Reference Policies When Needed

Weak/soft references govern **how objects are referenced**, whereas `maximumSize`/`expireAfterWrite` govern **entry removal policies**. They can be combined where justified, yet entries can still disappear **before** policy expiry due to GC; never promise “a 2-minute TTL means weak entries always live 2 minutes”.

### 11.4. Do Not Pick One Setting Blindly for Every Cache

| Scenario | Recommended Starting Point | Why |
| --- | --- | --- |
| Cache-aside DTOs by String/record key | Strong key/value + size/TTL | Stable hits, value-based key equality |
| Metadata tied to object identity owned elsewhere | `weakKeys()` after auditing key/value graph | Avoids retaining owner objects solely for cache |
| Values strongly owned elsewhere, cache should not extend lifetime | `weakValues()` if natural misses are fine | GC reclaims once owner releases |
| Large values wanting heap-pressure adaptability | Bounded strong cache + benchmark first | Soft references lack stable latency/hit SLAs |
| Need eviction by approximate byte footprint | `maximumWeight` + `weigher` + heap profiling | Explicit weight is clearer than GC heuristics |
| Data requiring immediate consistency (permissions, payments) | Strong source/validation path, possibly skip L1 | Reference types do not cure staleness |

## 12. Relationship Between TTL, Eviction, and GC

These three mechanisms can cause entries to disappear for **three different reasons**:

~~~mermaid
flowchart TD
    A["Existing cache entry"] --> B{"Entry still within policy?"}
    B -->|"TTL expired / evicted / invalidated"| C["Miss / reload"]
    B -->|"Policy still allows"| D{"Referent still reachable?"}
    D -->|"Strong cache retains value"| E["Value can hit"]
    D -->|"Weak/soft cleared by GC"| C
    D -->|"Weak/soft not cleared yet"| E
~~~

### 12.1. TTL Does Not Reclaim the Full Object Graph Instantaneously

An entry expired by TTL **must not be served** via the cache API, yet cleaning up map nodes/objects occurs during maintenance or subsequent operations. Caffeine uses internal maintenance; `cleanUp()` helps in certain test scenarios, though you must never assume heap shrinks instantaneously upon calling it.

### 12.2. GC Does Not Know About Business Invalidation

A writer updates course v42 → v43 in the database. A strong-value Caffeine L1 can keep v42 until TTL or invalidation; weak/soft references **are not guaranteed to clear at commit time either**. Freshness requires post-commit invalidation, generation/`sourceVersion`, or source checks matching the API contract.

### 12.3. Expire-After-Access Can Keep Hot Values Alive Too Long

An ultra-hot key accessed continuously may never expire under `expireAfterAccess`. If the source changes and an invalidation event is lost, the entry remains stale. When an upper age bound from load time is required, use `expireAfterWrite` or a logical deadline; never equate “accessed frequently” with “sufficiently fresh”.

### 12.4. Soft References Do Not Prevent All OutOfMemoryErrors

Even when GC clears soft entries, the app can still run out of memory from strongly reachable objects, large arrays, direct memory, native allocations, or fragmentation. Enabling `softValues()` is no substitute for **heap sizing, bounded caches, and process-wide memory measurement**.

## 13. Sizing Capacity by Bytes Instead of Entry Count Alone

`maximumSize(20_000)` caps entry count per policy, saying nothing about retained bytes. When value sizes vary wildly:

~~~text
19,000 keys x 500 bytes      ≈   9.1 MiB raw data
 1,000 keys x 200 KiB        ≈ 195.3 MiB raw data
=> 20,000 keys, yet most bytes belong to 1,000 large keys.
~~~

An in-JVM cache should consider:

1. Using **`maximumWeight` + `weigher`** based on byte estimates or reasonable cost metrics.
2. Measuring real object graphs/heap with a profiler when needed; serialized payload bytes **do not equal** deep DTO heap size.
3. Limiting oversized objects or storing compressed bytes if measurements justify it.
4. Avoiding keys/values holding references to request contexts, connections, threads, or overly broad objects.
5. Monitoring GC pauses, allocation rate, RSS/heap, and hit rate **together**.

### 13.1. Example `maximumWeight` with Estimated Weights

~~~java
record WeightedCourseView(CourseView data, int estimatedBytes) {}

Cache<String, WeightedCourseView> cache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, WeightedCourseView value) ->
        Math.max(1, value.estimatedBytes()))
    .recordStats()
    .build();
~~~

64 MiB is an **application-estimated weight budget**, not a hard guarantee that heap cannot exceed 64 MiB. Weight is assigned when entries are loaded/updated per policy; if `CourseView` is mutable and grows internally without replacing the entry, `weigher` will not notice the byte change. Prefer immutable DTOs and audit gaps between estimated weight and actual heap.

## 14. Caffeine L1 + Redis L2: GC Only Acts Locally

~~~mermaid
flowchart LR
    A["API instance A"] --> L1A["Caffeine L1 A"]
    B["API instance B"] --> L1B["Caffeine L1 B"]
    L1A -->|"Miss"| Redis["Shared Redis L2"]
    L1B -->|"Miss"| Redis
    Redis -->|"Miss"| DB["DB / source"]
~~~

If GC on API A clears many weak/soft entries:

- API A sees more **L1 misses** and calls Redis more often.
- API B has independent GC behavior and hit ratios; there is no “shared GC”.
- Redis L2 can still hit, shielding DB QPS if the value remains valid.
- If Redis is also cold, out, or invalidated, multiple JVMs can query the database concurrently and cause a stampede.

**Redis is not governed by Caffeine's Java weak/soft references**: Redis manages keys/values via its own memory, TTLs, eviction policies, and topology. Java GC in one JVM never deletes a Redis key.

### 14.1. Do Not Reset Source Age When Promoting L2 → L1

~~~text
T0:     Redis loads v42, hardExpiresAt=T0+120s.
T0+115s: API A L1 misses, Redis hits v42.
T0+115s: API A puts L1 with expireAfterWrite=30s.
T0+130s: L1 can still return v42 unless deadline is checked.
~~~

If data may only be served until `T0+120s`, copying it to L1 must not grant “another 30 seconds of freshness”. Store `loadedAt`/`hardExpiresAt` or an appropriate deadline in an envelope and check it on hits. Strong/weak/soft references do not fix this freshness bug.

### 14.2. Invalidation Across Distinct L1s

Redis `DEL key` does not call `invalidate(key)` on every Caffeine L1. Use event fanout, short L1 TTLs, generation checks, or reconnect resync depending on consistency SLAs. Best-effort Pub/Sub can be missed while an instance is offline; for stronger durability, consider durable outboxes/streams and reconciliation.

### 14.3. Never Cache Permission Decisions Relying Only on Weak/Soft References

If a user's permission is revoked at the source while API B holds an L1 entry saying “ALLOWED”, GC has no duty to clear it immediately. Security decisions needing immediate effect require checkpoints with appropriate consistency or explicit version/epoch checks—not cache reference types.

## 15. GC-Induced Misses Can Trigger Cache Stampedes

A key `course:735` receives 1,000 requests/s with a 100 ms source load. If GC clears the L1 value and concurrent requests miss:

~~~text
1,000 requests/s * 0.100 s = roughly 100 requests
~~~

Without load coalescing, many duplicate source queries can fire for **one key** before the entry is repopulated. This is a rough steady-traffic estimate excluding bursts, network delays, queues, and instance counts.

### 15.1. Caffeine Local Atomic Loader

~~~java
Cache<String, CourseView> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

CourseView result = cache.get(
    "course-public:v3:t17:735:vi",
    key -> repository.loadCourse(735L));
~~~

`cache.get(key, mappingFunction)` provides Caffeine's per-key atomic loading semantics within **that cache instance**, avoiding concurrent mapping calls for the same key. If a weak/soft value is cleared by GC, a loader runs again; single-flight curbs local bursts, yet multiple JVMs can still each run one loader.

### 15.2. Spring Cache `sync=true` Is Not Automatically a Distributed Lock

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId + ':' + #locale",
    sync = true
)
public CourseView getCourse(long tenantId, long courseId, String locale) {
    return repository.loadCourse(courseId);
}
~~~

`sync=true` asks the cache provider to synchronize loading for the same key when supported; synchronization scope depends on the provider. It **does not automatically create a Redis distributed lease**, nor does it fix staleness or replica lag. In standard Spring proxy mode, self-invocation within the same bean bypasses the cache interceptor.

### 15.3. Choosing Safe Fallback Policies

When Redis fails at the same time GC clears many L1 entries, letting every miss hit the DB can overwhelm the source. Enforce rate limits, source-load concurrency/bulkheads, timeouts, circuit breakers, and API-appropriate fallbacks. Stale-while-revalidate applies only to stale-tolerant data; never return stale data for permissions requiring immediate updates.

## 16. Unintended Sources Retaining Strong References

Switching a cache to weak keys/values **does not solve** cases where objects remain strongly referenced elsewhere:

| Retention Source | Example | How to Inspect |
| --- | --- | --- |
| Static fields/singletons | Static map/list never cleared | Heap dump, retained paths from GC roots |
| Listeners/callbacks | Event bus holds listener, listener holds DTO/classloader | Registration/unregistration lifecycle |
| `ThreadLocal` | Pooled thread retains context after request | Clear in `finally`, inspect retained graph |
| Executor tasks/futures | Unfinished task retains closure/DTO | Queue depth, task completion/cancellation |
| Value back-referencing key | `WeakHashMap` value with `originalKey` field | Retained path through value |
| ClassLoaders/plugins | Static cache holds `Class<?>`/metadata | Class unloading/JFR/heap dump |
| Large collections/graphs | Cached value retains whole entity graph | Deep object size, dedicated DTO design |

**Useful debugging tactic:** examine **retained paths to GC roots** in a heap dump, not just class instance counts. A cache value with a tiny payload can retain an entire object graph via linked fields.

### 16.1. Never Store Request-Scoped State in Cache

Never cache controller requests, `HttpServletRequest`, `SecurityContext`, transaction handles, sockets, or DB connections as shared values. These carry dedicated lifecycles and ownership, easily causing leaks, races, or cross-user data exposure.

## 17. Measuring Hits, Heap, and GC Together

A dashboard showing only hit ratio is insufficient. If switching from strong to `softValues` cuts heap by 15% while quadrupling DB QPS, that is not automatically an improvement.

| Logical Metric | Question | Notes |
| --- | --- | --- |
| `cache_l1_hit_total` / `cache_l1_miss_total` | How did L1 effectiveness change? | Distinguish cache name and instance |
| `cache_eviction_total` | Which policy removed entries? | Separate size/TTL evictions from GC-collected when supported |
| `cache_estimated_size` | Estimated entry count | Not exact heap bytes |
| `jvm_memory_used_bytes` | How much heap is used? | Check committed/max and collector regions |
| `jvm_gc_pause_seconds` | Are p95/p99 GC pauses impacting requests? | Depends on collector and pause type |
| `jvm_gc_overhead` | CPU/time spent in GC | Evaluate alongside allocations and live set |
| `allocation_bytes_per_request` | Do L1 misses/decodes allocate heavily? | Profile with JFR when needed |
| `source_load_started_total` | How many Redis/DB reads were triggered? | Post-GC miss storms are a warning sign |
| `redis_get_total` / `redis_rtt_seconds` | How much extra traffic did L1 misses push to L2? | L1 weak/soft misses do not always mean DB misses |
| `source_db_reads_total` | Did source load jump after memory pressure? | Separate L2 hits from misses |
| `cache_stale_served_total` | Was stale data served past SLO? | Reference types do not cure staleness |
| `api_request_duration_seconds` | Did p50/p95/p99 improve? | Inspect during GC events |

Metric names are illustrative; Micrometer/Caffeine stats, JVM JFR, GC logs, and observability backends can collect them. Never use full cache keys, user IDs, or tokens as high-cardinality metric labels; use sampled traces/logs with sensitive fields masked.

### 17.1. Distinguishing Miss Causes

Not every provider exposes a built-in “miss due to GC clearing weak value” label per lookup. Use removal listeners/causes and instrumentation per API, correlated with GC timelines and sampling. Never assume **every miss right after GC was caused by weak/soft references**: TTL, eviction, invalidation, and cold starts also cause misses.

### 17.2. Measure Heap, Not Just Serialized Bytes

A `CourseView` with 2 KiB of JSON can hold many `String`s, `List`s, and `Map`s with a very different heap byte footprint. Monitor live set, retained size, allocation rate, GC pauses, and off-heap regions as actually used. Redis RAM is also independent of JVM heap.

### 17.3. Compare Under Identical Workloads

To compare strong vs. weak/soft meaningfully, hold constant:

- Java/GC/JVM flags, heap size, CPU, and deployment topology.
- Value sizes, entropy, key count, hot/cold skew, and request rate.
- Caffeine size/TTL and serializers if any.
- Redis hit ratio, source read latency, and invalidation schedule.
- Warmup duration, concurrency, and iteration count.

Measure both **steady state** and memory pressure; report p95/p99, hit ratio, and DB QPS instead of just memory from a single run.

## 18. Testing Properly with GC and Concurrent Requests

### 18.1. Deterministic Assertions You Can Test Reliably

These cases **do not require forcing GC**:

1. With strong-key Caffeine, two `LookupKey` instances with `equals()==true` read the same entry.
2. With `weakKeys()`, two keys with different object identities miss even when `equals()==true`.
3. While a key has a strong owner, a weak-key entry still hits via that object's identity.
4. For `maximumSize`/TTL, verify policies using provider facilities and controlled clocks/tickers.
5. When the source errors, the cache does not turn timeouts into `NOT_FOUND`.
6. Under concurrent requests for the same key, loads coalesce within the cache instance scope.

### 18.2. Assertions That Should Not Hardcode Fixed GC Timing

~~~java
WeakReference<Object> ref = new WeakReference<>(new Object());
System.gc();
assert ref.get() == null; // NOT a portable or reliable test
~~~

GC might not run immediately, compiler/runtime optimizations can temporarily retain references, and collectors behave differently. If an **integration test** must show entries can be reclaimed:

- Create the referent in a separate scope without lingering strong variables.
- Observe `ReferenceQueue` or provider behavior using **eventual observation**.
- Use bounded timeouts and controlled memory pressure in test harnesses rather than assuming a single `System.gc()` suffices.
- Mark the test clearly as collector/environment-dependent; do not treat it as a deterministic unit test.
- Use heap dumps/JFR to verify retained references if investigating a **leak**, instead of demanding instant GC reclamation.

### 18.3. Test Case Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| Strong map retains values | Strong cache keys/values, no invalidation | Values stay retained while only the entry holds strong references |
| Weak reference without owner | Only `WeakReference` points to referent | Can be cleared by GC; do not assert exact timestamp |
| Soft reference under pressure | Controlled memory pressure | Entries may be cleared; evaluate hit-ratio impact |
| `WeakHashMap` value retains key | Value back-references original key | Retention trap detected |
| `WeakHashMap` unheld key | Ephemeral key created in method | Entry can disappear before intended TTL |
| Caffeine `weakKeys` identity | Two equal records that are not `==` | Lookup with second key misses |
| Caffeine `weakValues` | Value has no remaining strong owner | Entry can miss after GC |
| Caffeine strong + max size | Insert more keys than budget | Controlled eviction per policy |
| `ReferenceQueue` race | Old weak ref cleared, new value put for key | Cleanup does not delete the newer mapping |
| GC pause/CPU pressure | Controlled heap/collector variation | Observe p99, GC time, and throughput |
| Multi-JVM L1 | One JVM runs GC, another does not | No “shared GC”; Redis can still hit |
| Redis outage after GC misses | Mass L1 misses, L2 failing | Bulkheads/timeouts protect DB |
| Concurrent hot-key miss | 100 requests for same key | Load coalescing within expected scope |
| DB commit/invalidation | Cache holds v41, source at v42 | Reference type does not make stale valid |
| Negative cache | Source timeout or replica lag | No false `NOT_FOUND` per policy |
| Tenant isolation | Two tenants sharing same ID | No cross-scope cached value sharing |
| JVM restart | Caffeine wiped completely | Cold-start/warmup handled |
| Mutable value | Request mutates DTO inside L1 | Test catches state leakage; switch to immutable |
| Classloader lifecycle | Plugin/module unloaded after releasing owner | No static/value chain unexpectedly pinning classloader |

### 18.4. Barrier-Based Stress Test

~~~text
T0: Caffeine L1 lacks key K; Redis L2 holds sourceVersion=42.
T1: 100 concurrent requests read K on one JVM.
T2: Record L1 loads, Redis GETs, and actual DB SELECTs.
T3: Simulate L1 entry becoming unusable (controlled GC-clear or invalidate).
T4: Fire 100 concurrent requests for the same key again.
T5: Inject Redis outage in a separate pass.

ASSERT:
  - Within local single-flight scope, there are not 100 independent source loaders.
  - Redis hits do not needlessly turn into DB misses.
  - During Redis outage, DB concurrency is capped without cascading timeouts.
  - Never return values below minSourceVersion or from the wrong tenant.
  - p95/p99, heap/GC, and DB QPS stay within measurable targets.
~~~

Do not equate `invalidate` (a deterministic test trigger) with proving GC automatically clears weak/soft references. Keep two separate test groups: **concurrency correctness** and **GC/reachability observation**.

## 19. Case Study: Choosing Reference Types for an L1 Cache

An online learning platform uses:

- 8 Spring Boot instances, each with Caffeine L1.
- Shared Redis L2 and PostgreSQL as the source of truth.
- 1,500 GETs/sec for course metadata; 85% L1 hit rate with strong values.
- L1 holds 30,000 entries, each DTO averaging 2 KiB raw payload (excluding overhead).
- 1 GiB max JVM heap; during peak hours, GC pause p99 climbs and hit ratio occasionally dips.
- `LookupKey(tenantId, courseId, locale)` is a record constructed **anew on each request**.
- The team proposes switching Caffeine to `weakKeys().softValues()` so “GC manages it automatically”.
- Some revoked student permissions must take effect immediately; read replicas can lag 2 seconds.

**Questions:**

1. Why does `weakKeys()` jeopardize hit ratio with per-request newly constructed record keys even when `equals()` is correct?
2. Does `softValues()` guarantee keeping entries for 30 seconds or preventing OOME?
3. Calculate approximate raw value volume for 30,000 entries × 2 KiB; why is that not the final heap footprint?
4. What cache policy should you start with to cap heap while keeping hits stable?
5. When GC clears soft values en masse, how can Redis L2 and the database be impacted?
6. If the API invalidates Redis while an L1 still holds positive permission v41, will GC fix security automatically?
7. When caching by key where the value back-references the key, will `WeakHashMap` reclaim the key as expected?
8. Pick at least six metrics and five test cases to decide strong vs. weak/soft using data.

### 19.1. Suggested Answers

**1.** Caffeine `weakKeys()` uses **object identity (`==`)**. Two `LookupKey` records with identical fields are still distinct object instances, so lookups do not hit via normal `equals()`. Once GC collects the original key, the entry can disappear entirely.

**2.** No. Soft references can be cleared per GC/memory policy with no minimum lifetime; they neither replace heap bounds nor eliminate every cause of OOME.

**3.** `30,000 × 2 KiB = 60,000 KiB ≈ 58.6 MiB` of raw data. This excludes object headers, `String`s, collections, keys, map nodes, metadata, and other referents; measure retained heap size.

**4.** Try **strong keys/values + `maximumSize` or `maximumWeight` + `expireAfterWrite` + `recordStats`**, with immutable DTOs, profiling, and admission tuning. If value sizes are skewed, weight by size estimate.

**5.** When L1 loses values, Redis GET/s rises. If Redis has valid entries, DB load may stay flat; if Redis misses or fails, DB QPS climbs with stampede risk. Use single-flight, capacity limits, and timeouts.

**6.** No. GC is unaware of mutations or permissions. Use fresh permission checks, invalidation fanout, or versions/epochs per contract—never wait for weak/soft clearing.

**7.** No, if the value holds a strong reference to the key; the map strongly holds the value, which strongly holds the key, keeping the key strongly reachable.

**8.** Measure L1 hits/misses, evictions, heap live set, GC pause/time, allocations, Redis GET/RTT, source QPS, DB pool wait, API p95/p99, and stale-permission incidents. Test equality vs. identity, value→key retention, GC observation, hot-key misses, Redis outages, multi-instance invalidation, and `minSourceVersion`.

## 20. In-JVM Cache Design Checklist

~~~text
Where are objects still strongly reachable from? Checked heap dump/retained paths?
Does the cache use strong keys/values or weakKeys/weakValues/softValues?
Are business keys compared by equals/hashCode or object identity?
Does every request allocate a new String/record key?
Do WeakHashMap values hold strong back-references to keys?
Does ReferenceQueue cleanup avoid deleting newer entries when an old ref clears?
Have you decoupled GC reachability from business TTL/eviction/invalidation?
Are maximumSize/maximumWeight and Expiry sized to the workload?
Is the weigher a size estimate or does it actually account for the object graph?
Are cached values immutable and free of request/transaction context?
Are GC pauses, allocations, live set, and hit ratio measured together?
Are you avoiding System.gc() as a deterministic test assumption?
When L1 misses en masse, can Redis L2 absorb the load?
If Redis fails, does the DB have bulkheads/single-flight/timeouts?
Does copying L2 to L1 preserve loadedAt/hardExpiresAt?
Does L1 receive invalidations from writers/Redis and resync after being offline?
Is the source a primary or lagging read replica; is minVersion enforced?
Does negative caching distinguish confirmed not-found from timeouts?
Do keys properly include tenant/locale/visibility/contract version?
Does Spring @Cacheable(sync=true) actually run via a supporting proxy/provider?
Could stale cached values holding permissions wrongly allow access?
Do JVM restarts/scale-outs have warmup and cold-miss plans?
Do metrics separate L1/L2 hits/misses, GC, memory, evictions, and source loads?
Have you tested identity keys, GC pressure, stampedes, outages, and stale fills?
Did optimizations actually improve p95/p99 and cut source load, not just shrink heap?
~~~

**Remember:** **Strong references** keep cache entries reachable until policies evict them or strong paths vanish; **weak references** let GC reclaim referents once no strong/soft owners remain; **soft references** may retain objects slightly longer under some conditions yet carry no lifetime or capacity guarantees. For business caches in the JVM, start with **strong keys/values with `maximumSize`/`maximumWeight`, TTL, invalidation, and GC measurement**; use weak/soft only when object lifecycles genuinely demand them. Regardless of reference type, a cache must preserve **properly scoped keys, fresh-enough data, bounded source load, and consistent behavior across multiple instances**.
