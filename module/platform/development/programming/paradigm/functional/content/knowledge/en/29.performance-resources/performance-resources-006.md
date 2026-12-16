# Memoization: Key Design, Memory Limits, and Stale Eviction

In a functional-style application, the same computation may be called repeatedly with the same data: recomputing the number of paths through a state tree, parsing a configuration string, normalizing a document, or applying pricing rules on a fixed snapshot. If the result does not change, recomputing can be wasteful. **Memoization** stores results by input key and returns the stored result when encountering the corresponding key again.

However, adding a `Map` does not automatically create a correct cache. The hard part is answering: "When are two calls considered equivalent?", "If computation rules change, is the key still valid?", "How much memory can one million keys retain?", "When an old entry is evicted, who recomputes it?", and "What happens when two threads miss simultaneously?".

This lesson belongs to the **Performance and Resources** chapter in the **FUNCTIONAL_PROGRAMMING** module. It connects **pure functions, referential transparency, immutable data, higher-order functions, composition, and reasoning about side effects** with practical resource decisions. Examples use Java 17 and the standard JDK library, distinguishing illustrative code from mechanisms that must be hardened for production.

**Goal:** Understand correctness conditions for memoization; design complete, stable keys; distinguish memoization from caching external data; bound RAM using LRU/weight policies; manage TTL and invalidation; handle concurrent cache misses, negative caching, and errors; test correctness and measure real benefits.

> **Principle:** Memoization trades **computation time for memory**. It is worthwhile when results can be reused per contract and repetition rates are high enough. Correct keys, resource bounds, and stale eviction are part of the design, not optional post-optimization steps.

## 1. How Does Memoization Work?

Given function `f: X -> Y` and key-derivation function `k: X -> K`, a call requires:

~~~text
                 memo(f)(x)
                     |
                     v
              lookup cache[k(x)]
               /          \
             hit           miss
              |             |
              v             v
       return old value   compute f(x)
                            |
                       store k(x)->y
                            |
                            v
                          return y
~~~

Expressed mathematically:

\[
\operatorname{memo}(f)(x)=
\begin{cases}
\operatorname{cache}[k(x)], &\text{when a reusable entry exists};\\
f(x), &\text{when no reusable entry exists}.
\end{cases}
\]

Memoization fits especially well when:

- The function is **pure and CPU-intensive**.
- Calls repeat the same inputs frequently.
- The value of reusing results exceeds memory retention cost.
- Memory/key space can be controlled.

Conversely, very cheap functions or inputs appearing mostly once usually do not benefit: cache lookup, key construction, and maintaining eviction order can **cost more than computing directly**.

## 2. Natural Condition: Pure Functions and Referential Transparency

A pure function returns the same result for the same input data and causes no observable effects.

~~~java
static long square(long n) {
    return Math.multiplyExact(n, n);
}
~~~

If `square(12)` returned `144`, using that result for the next `square(12)` call is equivalent in value.

Conversely:

~~~java
static long currentTimestamp() {
    return System.currentTimeMillis();
}
~~~

There is no explicit input, yet the result depends on the clock. Caching the first call and returning that timestamp forever **changes the meaning** of the function. Similarly, you cannot memoize **sending an email, recording a payment, or updating a database** as if it were merely a computation: skipping a call or re-executing on a miss can trigger unauthorized side effects.

Not every cache must hold pure functions. Caching database/HTTP results can still be useful, yet requires policies for **freshness, consistency, versioning, invalidation, and errors**. That is caching external data, no longer the simple equivalence of a pure function.

## 3. Distinguishing Memoization, Caching, Tabulation, and Lazy Evaluation

| Concept | Idea | Limitations |
| --- | --- | --- |
| Memoization | Remembers function results by input | Needs accurate keys, storage, and eviction policy |
| Cache | Keeps data/results for reuse | May hold I/O data changing over time |
| Tabulation | Fills subproblem table in a planned order | Usually bottom-up, computed over a defined domain |
| Lazy evaluation | Defers computation until needed | Does not necessarily remember results |
| Memoized lazy value | Computes when needed and remembers after first time | Needs synchronization, error, and lifecycle handling |
| Precomputation | Computes predicted future results upfront | Spends work and storage before queries arrive |

`Supplier<T>` in Java **does not auto-memoize**:

~~~java
import java.util.function.Supplier;

Supplier<Integer> value = () -> 10 * 20;
System.out.println(value.get()); // Computes expression.
System.out.println(value.get()); // Recomputes expression.
~~~

A memoized supplier must track "computed or not" state and the stored value; if used across threads, it must also solve synchronization and initialization failures. Deferring execution differs from remembering results.

## 4. Classic Example: Recursive Fibonacci

Naive recursion repeats many subproblems:

~~~java
static long fibNaive(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("Outside long range");
    }
    if (n < 2) {
        return n;
    }
    return fibNaive(n - 1) + fibNaive(n - 2);
}
~~~

`F(92)` still fits in `long`; `F(93)` exceeds `Long.MAX_VALUE`. Yet at much lower `n`, the function above already recomputes `fib(k)` many times.

~~~text
fib(5)
  +-- fib(4)
  |     +-- fib(3)
  |     +-- fib(2)
  '-- fib(3)
        +-- fib(2)
        '-- fib(1)

fib(3), fib(2) are recomputed.
~~~

Top-down memoization in Java 17:

~~~java
import java.util.HashMap;
import java.util.Map;

final class FibonacciMemo {
    private final Map<Integer, Long> memo = new HashMap<>();

    long fib(int n) {
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException("Outside long range");
        }
        if (n < 2) {
            return n;
        }

        Long old = memo.get(n);
        if (old != null) {
            return old;
        }

        long result = Math.addExact(fib(n - 1), fib(n - 2));
        memo.put(n, result);
        return result;
    }
}
~~~

~~~java
FibonacciMemo memo = new FibonacciMemo();

System.out.println(memo.fib(10)); // 55
System.out.println(memo.fib(45)); // 1134903170
System.out.println(memo.fib(45)); // Hit.
~~~

Here each subproblem `fib(k)` for `k >= 2` is computed once within the visited range. Computing up to `n` takes `O(n)` states instead of an exploding recursion tree, at the cost of holding roughly `O(n)` cache entries. The example uses `HashMap`, so it is **not safe if the same instance is called concurrently from multiple threads**.

There is no need to keep this cache for the lifetime of the application: if computing one Fibonacci sequence in a single call, a local cache suffices. Bottom-up dynamic programming keeping only the previous two values can also be used if querying subproblems again is unnecessary.

### Do Not Arbitrarily Nest Recursion Inside `HashMap.computeIfAbsent`

Writing `memo.computeIfAbsent(n, k -> fib(k-1)+fib(k-2))` on the same `HashMap` can mutate the Map from inside the mapping function via recursive calls. In standard JDKs, that can throw `ConcurrentModificationException` or violate the method contract. The explicit `get`-then-`put` above is more suitable for sequential top-down examples.

## 5. Keys Must Fully Represent Input Meaning

If `k(a)=k(b)`, for the cache to share one value safely, we need:

\[
k(a)=k(b)\implies f(a)=f(b).
\]

This is **the core correctness condition of a cache key**. The converse is not mandatory: two inputs yielding the same output can still use two distinct keys, merely lowering hit rate.

Pricing total example:

~~~java
record QuoteInput(
        String sku,
        int quantity,
        long unitPriceCents
) {}

static long total(QuoteInput input) {
    return Math.multiplyExact(
            input.unitPriceCents(), (long) input.quantity()
    );
}
~~~

Two inputs:

~~~text
("SKU-1", quantity=1, unitPrice=10000) -> 10000
("SKU-1", quantity=5, unitPrice=10000) -> 50000
~~~

If only `sku` is used as the key, the cache can wrongly return the previous order's total. This is a **semantic collision due to missing fields**, not a `hashCode` collision.

In Java `HashMap`, two keys with the same hash yet **different `equals()`** can still coexist separately. Serious bugs occur when `equals`/key treats two requests with different outcomes as "the same key", or when a key is mutated after insertion.

## 6. Designing Composite Keys and Changing Context

In a pricing system, output can depend on:

- SKU, quantity, unit price.
- Currency and rounding rules.
- Tax/discount policies and versions.
- Effective date or timezone.
- Tenant/customer tier if pricing is segmented.
- Feature flags altering the formula.

Value-based key example:

~~~java
import java.time.LocalDate;
import java.util.Objects;

record QuoteKey(
        String sku,
        int quantity,
        long unitPriceCents,
        int discountBasisPoints,
        String currency,
        long policyVersion,
        LocalDate effectiveDate
) {
    QuoteKey {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(effectiveDate);
        if (sku.isBlank() || currency.isBlank()
                || quantity < 1 || unitPriceCents < 0
                || discountBasisPoints < 0
                || discountBasisPoints > 10_000
                || policyVersion < 0) {
            throw new IllegalArgumentException(
                    "QuoteKey violates contract"
            );
        }
    }
}
~~~

`record` auto-generates `equals` and `hashCode` from components. With these immutable components, the key is stable after creation.

~~~java
static long amountAfterDiscount(QuoteKey key) {
    long subtotal = Math.multiplyExact(
            key.unitPriceCents(), (long) key.quantity()
    );

    long discounted = Math.multiplyExact(
            subtotal, (long) key.discountBasisPoints()
    ) / 10_000L;

    return Math.subtractExact(subtotal, discounted);
}
~~~

The illustrative formula **does not replace real monetary policy**: business rules must specify rounding, taxes, overflow, and applicability conditions. Moreover, this calculation is very cheap; memoization may actually be **slower** without evidence of benefit.

### Redundant Key Fields Also Hurt

If a function only depends on `quantity` and `unitPriceCents` yet the key includes `randomRequestId`, two calls with identical results split into two entries. That lowers hit rate and increases memory. Key design needs to be **sufficient without adding non-impacting dimensions** unless serving separate isolation policies.

## 7. Hidden Dependencies and Snapshot Design

A "parameterless" function reading the latest price from a database is not pure even if its name suggests computation:

~~~java
// I/O sketch:
// long price(String sku) {
//     return remoteCatalog.latestPrice(sku);
// }
~~~

If cached by SKU, a stale-data policy is needed because external prices can change.

To make **the computation core** pure, read a snapshot at the I/O boundary and pass data explicitly:

~~~java
record PricingRule(
        long revision,
        long centsPerUnit
) {}

static long quote(PricingRule rule, int quantity) {
    return Math.multiplyExact(
            rule.centsPerUnit(), (long) quantity
    );
}
~~~

A memo key can contain `rule` and `quantity`; or contain a `ruleRevision` if a contract guarantees revision uniquely identifies all used rule values. Do not assume revision alone suffices when multiple tenants can share **the same revision number with different rules**.

Watch every piece of information affecting output, including date, locale, policy, access permissions, and tenant. **A shared cache lacking `tenantId` or proper permissions risks data leakage**, not just wrong numbers.

## 8. Mutable Keys Break Maps

`HashMap` relies on the key's `hashCode` and `equals`. If a key holds a mutable structure and its contents participate in hash/equality, the entry can become unfindable.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BadKey(List<String> names) {}

List<String> mutable = new ArrayList<>(List.of("A"));
BadKey key = new BadKey(mutable);

Map<BadKey, Integer> cache = new HashMap<>();
cache.put(key, 42);

mutable.add("B"); // key's hash/equals may change.

// Stable lookup is no longer guaranteed:
System.out.println(cache.get(key));
~~~

`record` only makes the field reference `final`, without guaranteeing the referenced object is immutable.

Solution for a list containing **immutable strings**:

~~~java
import java.util.List;

record GoodKey(List<String> names) {
    GoodKey {
        names = List.copyOf(names);
    }
}
~~~

`List.copyOf` creates a list unmodifiable via API while not retaining the passed mutable list. However, this is a **shallow copy**: if the list holds `MutableItem`, mutating an item can still change equality/hash. In that case, use immutable value objects, pick stable ID fields, or deep-copy per contract.

Do not use mutable arrays directly as record keys when content comparison is needed: Java arrays use identity-based `equals`/`hashCode`, unless you define custom hashing and comparison.

## 9. Caches Can Retain an Entire Object Graph

An unbounded Map:

~~~java
Map<Key, Value> cache = new HashMap<>();
~~~

can grow forever as new keys keep arriving. Each entry holds strong references to key and value, which in turn can retain **object trees, lists, data arrays, large strings, or buffers**.

Actual costs include:

- Map nodes/buckets and references.
- Key/value objects and the contents they retain.
- Allocations and garbage collector pressure.
- Hash table resizing as entries grow.
- Slowdowns from poor cache locality.
- Synchronization time when multiple threads share the cache.

**Entry count is not byte count.** A 10-entry cache can retain hundreds of MB if each value holds huge data arrays. When designing, bound **entry count, weight, data age, or lifetime scope** as required.

## 10. Common Bounding Policies

| Policy | What Does It Bound? | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Maximum entries | Number of key/value pairs | Each entry can be huge |
| Maximum weight | Estimated total weight | Weight can be wrong if values are mutable |
| LRU | Evicts least recently used entries | Not always optimal for sequential scans |
| LFU | Prioritizes access frequency | Needs frequency tracking/estimation |
| FIFO | Evicts earliest added entries | Does not reflect hot keys |
| TTL | Allowed age of an entry | Does not free expired entries without cleanup |
| Invalidation | Removes by event/version | Requires reliable update protocol |
| Weak references | Allows GC reclamation under suitable conditions | Does not give a deterministic memory budget |

Systems often combine rules, such as **maximum weight + TTL**, or **maximum entries + invalidation**. Eviction policies do not alter a pure function's value: a miss simply forces recomputation. For I/O caches, recomputing can also yield **fresher** values, so freshness must be stated in the contract.

## 11. LRU and the Meaning of "Least Recently Used"

**LRU (Least Recently Used)** evicts the entry whose last access is furthest in the past when the cache must make room.

~~~text
Capacity = 3; left to right: oldest -> newest

put A  -> [A]
put B  -> [A,B]
put C  -> [A,B,C]
get A  -> [B,C,A]
put D  -> [C,A,D]     B is evicted
~~~

LRU is often useful when *temporal locality* exists: recently used keys are likely to be used again. Yet a single scan over many one-off keys can push all "hot" keys out of the cache (*cache pollution*). LFU or another admission/eviction policy may fit that workload better.

Do not confuse:

- LRU measures **recency**.
- LFU measures **frequency**.
- TTL measures **age**.
- Version/invalidation measures **context validity**.

These are distinct dimensions that can complement one another.

## 12. Java 17: Bounded and Synchronized LRU Memoizer

`LinkedHashMap` with `accessOrder=true` allows building a simple LRU. The Java 17 example below is **self-contained**, bounds entries, forbids null keys/values, and synchronizes all `get` calls to prevent races on access ordering.

Save in `BoundedMemoizerDemo.java` if you want to run it yourself:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public class BoundedMemoizerDemo {

    static final class BoundedMemoizer<K, V> {

        private final Map<K, V> cache;
        private final Function<? super K, ? extends V> function;
        private long hits;
        private long misses;

        BoundedMemoizer(
                int maxEntries,
                Function<? super K, ? extends V> function
        ) {
            if (maxEntries < 1) {
                throw new IllegalArgumentException(
                        "maxEntries must be >= 1");
            }
            this.function = Objects.requireNonNull(function);

            this.cache = new LinkedHashMap<K, V>(
                    16, 0.75f, true
            ) {
                @Override
                protected boolean removeEldestEntry(
                        Map.Entry<K, V> eldest
                ) {
                    return size() > maxEntries;
                }
            };
        }

        synchronized V get(K key) {
            Objects.requireNonNull(key, "key");

            V cached = cache.get(key);
            if (cached != null) {
                hits++;
                return cached;
            }

            misses++;
            V value = Objects.requireNonNull(
                    function.apply(key),
                    "function must not return null"
            );
            cache.put(key, value);
            return value;
        }

        synchronized int size() {
            return cache.size();
        }

        synchronized long hits() {
            return hits;
        }

        synchronized long misses() {
            return misses;
        }

        synchronized void clear() {
            cache.clear();
        }
    }

    public static void main(String[] args) {
        BoundedMemoizer<Integer, Integer> memo =
                new BoundedMemoizer<>(
                        2,
                        n -> Math.multiplyExact(n, n)
                );

        System.out.println(memo.get(2)); // 4: miss
        System.out.println(memo.get(3)); // 9: miss
        System.out.println(memo.get(2)); // 4: hit
        System.out.println(memo.get(4)); // 16: miss, evicts 3
        System.out.println(memo.get(3)); // 9: miss

        System.out.println(memo.hits());   // 1
        System.out.println(memo.misses()); // 4
        System.out.println(memo.size());   // 2
    }
}
~~~

**Contract and limitations:**

1. `LinkedHashMap` with `accessOrder=true` updates ordering when `get` hits an entry.
2. `removeEldestEntry` evicts the oldest entry after insertion if size exceeds the limit.
3. `synchronized` protects both access-order mutation and the counters.
4. `function.apply` executes **inside the lock**. Other threads querying any key on the same instance must wait during computation.
5. If computation throws an exception, the example does not cache that exception; later calls can recompute.
6. `clear()` drops references from the cache, without guaranteeing immediate GC reclamation.
7. The cache is only for non-null keys/values; to represent empty results, use an explicit value type like `Optional<V>`.

The example suits understanding the policy, **not as a concurrency-optimized production cache**. Do not pass a callback that recursively re-enters the same memoizer without analyzing computation cycles.

## 13. Entry Limit Does Not Equal RAM Budget

Suppose values hold a 20 MB array:

~~~java
record ReportKey(String id) {}
record ReportValue(byte[] payload) {}
~~~

Just 50 entries already hold about 1 GB of payload, excluding object overhead. `maxEntries=100` does not mean the cache stays under 100 KB.

With weight-based bounding, pick a function:

\[
w(k,v)\rightarrow \mathbb{N}
\]

and strive to maintain:

\[
\sum_{\text{entry}}w(k,v)\le W_{\max}.
\]

Details to design:

- Is weight an **estimate** or measured precisely per domain?
- Is an entry heavier than `W_max` cached, or returned without storing?
- On eviction, is total weight updated?
- Is there an overflow guard when summing weights?
- Are values mutable so weights change after caching?
- Is there off-heap data or resources that must be closed?

Dedicated caching libraries can help manage eviction/weights/metrics, yet **defining the cost of each entry still belongs to the application**.

## 14. TTL: How Long Can a Result Be Used?

**TTL (Time To Live)** is the duration an entry is allowed to exist or be considered valid to return.

~~~text
TTL = 5 seconds, expire-after-write

t = 0s  : store A -> V1
t = 2s  : read A -> hit, return V1
t = 5s  : read A -> expired, must recompute/reload
~~~

Two common policies:

- **Expire after write:** age is measured from creation/update. A hit **does not** extend expiration.
- **Expire after access:** each access can reset expiration, keeping hot keys alive longer.

For a **truly pure function** and complete immutable keys, results do not turn wrong as time passes; TTL is not required for correctness. It can still be chosen to **free memory** and regulate retention.

For a cache reading database/HTTP results, TTL reflects a policy of **accepting stale data for a period**, not guaranteeing the latest data. A price can change at t=1s while an entry stored at t=0s has a 5s TTL: the cache continues returning the old price within the allowed window.

### TTL Does Not Mean Immediate Cleanup

If a cache checks TTL only when **the same key is accessed again**, one million expired keys that nobody accesses can sit in the Map. This is *lazy expiration*. To reliably reduce memory, combine **maximum entries/weight**, periodic sweeps, or policy-driven eviction/cleanup.

## 15. Clocks for Measuring TTL and Testability

Elapsed duration differs from calendar timestamps. Within a single process, `System.nanoTime()` is generally better suited for measuring elapsed duration than `System.currentTimeMillis()` because it does not directly depend on wall-clock adjustments.

~~~java
long started = System.nanoTime();
// ... work ...
long elapsedNanos = System.nanoTime() - started;
~~~

`nanoTime()` is not a UTC timestamp to store or compare across machines. Subtraction must follow elapsed-time contract rules and sensible TTL bounds; the counter can wrap over very long uptimes.

To test **without `Thread.sleep`**, inject a `LongSupplier` supplying fake nanoseconds:

~~~java
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

AtomicLong fakeNanos = new AtomicLong(0L);
LongSupplier now = fakeNanos::get;

fakeNanos.set(9L);
System.out.println(now.getAsLong()); // 9
~~~

When converting `Duration` to nanos, `Duration.toNanos()` can throw `ArithmeticException` for huge durations. Bounding TTL configuration sensibly avoids overflow and meaningless cases.

## 16. Java 17: TTL Memoizer and Testing with Fake Time

This example demonstrates `expire-after-write`. It **recomputes upon TTL expiration**, yet **lacks entry-count eviction**, so it should not be used as a standalone production cache with large key spaces.

Place in `TtlMemoizerDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Function;
import java.util.function.LongSupplier;

public class TtlMemoizerDemo {

    record Entry<V>(V value, long writtenAtNanos) {}

    static final class TtlMemoizer<K, V> {
        private final long ttlNanos;
        private final LongSupplier nanoTime;
        private final Function<? super K, ? extends V> function;
        private final Map<K, Entry<V>> cache = new HashMap<>();

        TtlMemoizer(
                long ttlNanos,
                LongSupplier nanoTime,
                Function<? super K, ? extends V> function
        ) {
            if (ttlNanos <= 0L) {
                throw new IllegalArgumentException(
                        "TTL must be positive"
                );
            }
            this.ttlNanos = ttlNanos;
            this.nanoTime = Objects.requireNonNull(nanoTime);
            this.function = Objects.requireNonNull(function);
        }

        synchronized V get(K key) {
            Objects.requireNonNull(key);

            long now = nanoTime.getAsLong();
            Entry<V> old = cache.get(key);

            if (old != null
                    && now - old.writtenAtNanos() < ttlNanos) {
                return old.value();
            }

            V value = Objects.requireNonNull(
                    function.apply(key),
                    "Null values not cached"
            );

            // Age measured from write time after computation finishes.
            cache.put(
                    key,
                    new Entry<>(value, nanoTime.getAsLong())
            );

            return value;
        }

        synchronized int size() {
            return cache.size();
        }
    }

    public static void main(String[] args) {
        AtomicLong clock = new AtomicLong(0L);
        AtomicInteger evaluations = new AtomicInteger();

        TtlMemoizer<String, Integer> memo = new TtlMemoizer<>(
                10L,
                clock::get,
                key -> evaluations.incrementAndGet()
        );

        System.out.println(memo.get("A")); // 1, miss
        clock.set(9L);
        System.out.println(memo.get("A")); // 1, hit
        clock.set(10L);
        System.out.println(memo.get("A")); // 2, expired
        System.out.println(evaluations.get()); // 2
    }
}
~~~

**Limitations to read accurately:**

- `AtomicInteger` here is an **evaluation-count test fixture**, not a pure business function to cache.
- `clock` uses **fake** nanoseconds; not a real-time benchmark.
- All `get` calls synchronize on the same lock, even when recomputation takes long.
- New keys are unbounded, and expired entries are replaced only when the same key is accessed. That poses a memory retention risk.
- Fake time source should increase monotonically; real clocks require proper difference and range handling per contract.
- If external values change before TTL expires, the cache can return stale data until expiration.

The example intentionally stops at the **TTL mechanism**, without pretending to solve every requirement of an operational cache.

## 17. Invalidation and Versioning: Context Changes Must Change Lookup

If tax rules change, old results are no longer valid for the new rules. A clean approach is putting **policy version** into the key:

~~~java
record TaxKey(
        String region,
        long taxableCents,
        long policyRevision
) {}
~~~

Two keys:

~~~text
TaxKey("VN", 10000, revision=1) -> V1
TaxKey("VN", 10000, revision=2) -> V2
~~~

are unambiguous, even when the cache holds both. However, revision 1 entries still **occupy memory** until evicted.

Some strategies:

1. **Invalidate one key:** delete the specific entry after underlying data changes.
2. **Invalidate by group/tag:** delete entries belonging to a policy scope.
3. **Generation/version in key:** ensure new versions never read old-version entries by mistake.
4. **Clear all:** simple when the cache is small or rules change very rarely.
5. **TTL/eviction:** bound retention duration or capacity for old entries.

### Race Between Cache Miss and Invalidation

~~~text
Thread A: misses, starts computing with rule revision=1
Thread B: updates rule to revision=2, deletes old entry
Thread A: finishes computing, writes revision=1 result into cache
~~~

If the key contains only region, a **stale value can be written back into the cache after deletion**. Put generation/revision into the key, check revision before publishing, or use a commit/invalidate protocol aligned with the data source to prevent stale results from resurrecting.

Calling `Map.remove(key)` does not solve every race if an in-flight miss computation lacks an explicit publication rule.

**Versioning differs from memory cleanup:** Versioning protects context correctness; eviction must still bound retention of old-version data.

## 18. Caching External Data Differs from Pure Function Memoization

Consider two designs:

~~~java
record PriceRule(long revision, long centsPerUnit) {}

static long quotedPrice(
        PriceRule rule,
        int quantity
) {
    return Math.multiplyExact(
            rule.centsPerUnit(),
            (long) quantity
    );
}
~~~

For the same `PriceRule` and valid quantity, `quotedPrice` yields the same result; it can be memoized by the values of both parameters.

Conversely:

~~~java
// I/O sketch:
// PriceRule loadLatestPriceRule(String productId);
~~~

`loadLatestPriceRule` depends on a database that can change while `productId` stays the same. If cached, you must specify **when data is refreshed**; this is a consistency issue.

| Question | Pure Memoization | Database/API Cache |
| --- | --- | --- |
| Same input gives same output? | By contract | Not necessarily |
| Can old entries become wrong over time? | No, if inputs are complete | Possibly |
| Needs TTL/invalidation to reflect changes? | Not for pure computation | Usually needed |
| Can I/O/connection errors occur on miss? | Not inside pure core | Possibly |
| Does reusing results alter business meaning? | No, if values are immutable | Can alter freshness |
| Risk of leakage across cache scope? | Yes if key/scope wrong | Even more critical |

Separating **snapshot reading at the I/O boundary** and **computing on the snapshot in the pure core** gives memoization a clearer contract. Reading the snapshot still requires error handling and consistency timing.

## 19. Multithreading: ConcurrentHashMap and computeIfAbsent

Mutable `HashMap` is not safe when multiple threads concurrently write/read without synchronization. `ConcurrentHashMap` provides concurrent operations according to its contract.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

record Input(int x, int factor) {}

static long compute(Input input) {
    return Math.multiplyExact(
            (long) input.x(),
            (long) input.factor()
    );
}

ConcurrentMap<Input, Long> memo =
        new ConcurrentHashMap<>();

long result = memo.computeIfAbsent(
        new Input(6, 7),
        input -> compute(input)
);

System.out.println(result); // 42
~~~

The snippet above illustrates statements inside a method/class where `compute` is defined in scope.

Limitations:

- `ConcurrentHashMap` does not automatically bound entry count or entry age.
- The mapping function should be **short, clear, and not recursively modify the same Map**.
- Computation can be repeated if an entry is removed or no value was stored.
- If the callback throws an unchecked exception, no new update completes for that call.
- `null` is not a valid key or value.
- A heavy mapping function can cause contention or block related updates; measure on workload.
- A thread-safe Map does not make a **multi-step sequence** around it atomic (e.g., read → compute → put → invalidate → metrics).

Do not use `computeIfAbsent` as a **general recursion engine**; recursive updates to the same cache may be detected and rejected or cause logical loops. For dynamic programming with complex dependencies, design subproblem lifecycles separately.

## 20. Cache Stampede: Many Requests Missing Simultaneously

When a popular key expires, many requests may recompute simultaneously:

~~~text
                 key K expired
                       |
              +--------+--------+
              |        |        |
             R1       R2       R3  ...
              |        |        |
           compute  compute  compute
~~~

If `compute` performs I/O or heavy CPU work, this phenomenon is called a **cache stampede**.

Mitigations:

- **Per-key single-flight:** store a handle representing an in-progress computation (e.g., a future); concurrent requests for the same key await the shared result.
- **Whole-cache lock:** easy to implement, yet forces unrelated keys to wait; as in the synchronized LRU example.
- **Compute outside lock:** different keys proceed concurrently, though the same key may compute redundantly.
- **Bound concurrent computations:** prevent overwhelming CPU or data sources.
- **Early refresh and jittered expiration:** avoid all hot keys missing at once.
- **Stale-while-revalidate:** return old value within an allowed grace window while refreshing; valid only if business rules tolerate stale data.

Single-flight does not guarantee **exactly-once** across processes/nodes, does not replace transactions, and does not automatically resolve every cancellation or error case. Error propagation, removing failed futures, and subsequent retries must be defined.

Further distinctions:

| Phenomenon | Problem |
| --- | --- |
| Stampede | Many requests concurrently miss one hot key |
| Penetration | Repeated queries for non-existent keys hitting the source every time |
| Pollution | Many rarely used keys fill the cache, evicting useful keys |
| Thrashing | Entries are continuously added/evicted due to insufficient capacity or mismatched workload |

Increasing `maxEntries` does not solve all of these phenomena.

## 21. Negative Caching: Storing "Not Found" Results

If a lookup **succeeds yet yields no value**, you can cache an `Optional.empty()`. However, you must distinguish **absent entry** from **entry holding an empty value**:

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

Map<String, Optional<String>> cachedLookups =
        new ConcurrentHashMap<>();

cachedLookups.put("absent", Optional.empty());

System.out.println(cachedLookups.get("absent"));
// Optional.empty: an entry storing a missing result.

System.out.println(cachedLookups.get("never-queried"));
// null: no entry in Map yet.
~~~

In this example, `containsKey` or a cache API distinguishing hit/miss may be needed. `Optional.empty()` is **not** `null`.

**Do not cache timeouts, connection drops, or permission errors as "not found"** if the contract requires distinguishing them. Infrastructure failures differ from valid absence.

Negative caching usually requires a short TTL or invalidation: a previously non-existent key can be created later. In multi-tenant applications, keys/data types must stay properly permission-scoped, never reusing "not found/unauthorized" from one tenant for another.

## 22. Mutable Values Also Break Memoization Correctness

Keys are not the only things needing immutability. If a cache returns a mutable value and a caller mutates it, the next call can observe a result **that is not the function's original result**.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, List<String>> cache = new HashMap<>();
cache.put("A", new ArrayList<>(List.of("one")));

List<String> first = cache.get("A");
first.add("two");

// Next caller receives data mutated by previous caller.
System.out.println(cache.get("A")); // [one, two]
~~~

Options:

- Return **immutable value objects**, records with immutable components, or `List.copyOf`.
- Create defensive copies on write and/or on return.
- Use persistent immutable structures if sharing most data without full deep copying is needed.
- If forced to return a fresh mutable instance each time, do not memoize that object's **identity**, and instead memoize an immutable snapshot used to construct instances.

**Value equivalence differs from reference identity.** If external code checks `==` or mutates returned objects, a cache can change behavior even when initial attributes match.

## 23. Do Not Cache Streams, Connections, and Live Resources as Pure Values

Java `Stream` is **one-shot**; file-reading streams can hold descriptors that must be closed. One terminal operation consumes the Stream so it cannot be reused.

~~~java
// ANTI-EXAMPLE - do not do this in production:
//
// Map<Path, Stream<String>> cache = new HashMap<>();
// A Stream from Files.lines must handle IOException,
// be closed, and cannot have a terminal operation called twice.
~~~

If reusable data is needed, take a **snapshot** after closing the resource:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> loadSnapshot(Path path)
        throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return List.copyOf(lines.toList());
    }
}
~~~

Caching this snapshot still requires deciding:

1. Can the file change while `Path` stays the same?
2. Are TTL/file modification metadata sufficient for requirements?
3. Must the source close before returning?
4. For very large files, what is the memory/weight budget?
5. Does the caller have permission to read the file?
6. What `IOException` errors and file descriptor lifecycles must be handled?

Never directly cache `AutoCloseable` objects without **ownership and close-on-eviction rules**, especially when multiple callers share the resource. Pure-function memoization does not replace resource management.

## 24. Cache Scope: Per Computation, Per Request, or Process-Wide?

| Scope | Benefit | Risk |
| --- | --- | --- |
| Single computation | Easy to free, no cross-request mixing | No reuse across calls |
| Single request | Reused within one workflow | Must tie to request lifecycle |
| Single service instance | Hits across requests | Must bound instance lifetime |
| Process-wide | Broad sharing, potentially high hit rate | Memory/concurrency/tenant isolation |
| Distributed | Shared across nodes | Network, serialization, consistency, permissions |

For Fibonacci within a single call, a local cache already trims subproblems. For a CPU-heavy document analysis repeated across requests, a process-level cache may pay off, yet needs clear weight limits and data permissions.

**The longer a cache lives, the more attention lifecycle, invalidation, and concurrent access require.**

## 25. Cost, Hit Rate, and Deciding Whether to Cache

Let:

- `C_f`: cost of computing the function directly.
- `C_l`: cost of cache lookup.
- `h`: hit ratio from 0 to 1.
- `C_e`: average cache management overhead (eviction, locking, GC, etc.).

Simple model:

\[
C_{\text{cache}}\approx C_l+(1-h)C_f+C_e.
\]

Whereas:

\[
C_{\text{direct}}\approx C_f.
\]

In this model, caching pays off on average cost if:

\[
hC_f>C_l+C_e.
\]

For example, `C_f=10ms`, `C_l=0.1ms`, and `h=0.8`, ignoring eviction:

\[
C_{\text{cache}}\approx 0.1+0.2\cdot 10=2.1ms.
\]

Compared to 10 ms per direct call, this is a promising case. Yet real numbers also depend on key distribution, varying computation times, GC, contention, load conditions, value sizes, and tail latency.

**A high hit rate does not automatically mean faster.** If the function takes a few nanoseconds while Map lookup costs more, caching can be a negative optimization.

## 26. Measuring and Testing Caches Meaningfully

Metrics to monitor:

- **Hit/miss rate:** level of result reuse.
- **Current entries / estimated weight:** retained data volume.
- **Evictions / expirations:** why entries are dropped.
- **Load success/failure:** whether miss computations fail.
- **Load latency:** recomputation duration.
- **Lock contention / waiting:** multithreaded impact.
- **Allocation/GC/heap:** real memory cost.
- **Staleness** when caching I/O data, if data age matters to the business.
- **Throughput and p95/p99 latency** under heavy workloads.

Tests must verify **results and policies**, not just speed:

| Scenario | Expectation |
| --- | --- |
| Same key, same input | Memoized result equals direct function |
| Two semantically distinct keys | Must not return wrong value |
| LRU capacity 2 | Never holds more than 2 entries after operations |
| Re-access hot key | Least recently used key evicted first |
| TTL not yet reached | Returns old value |
| TTL just reached | Recomputes per expire-after-write |
| Rule version changed | Must not use previous version's value |
| Function throws exception | Error is not turned into valid cached value |
| Mutable objects | Keys/values protected per contract |
| Multiple threads | No Map races or computation deadlocks |

Example using the class from Section 12:

~~~java
BoundedMemoizerDemo.BoundedMemoizer<Integer, Integer> memo =
        new BoundedMemoizerDemo.BoundedMemoizer<>(
                2, n -> n * n
        );

assert memo.get(2) == 4;  // miss
assert memo.get(3) == 9;  // miss
assert memo.get(2) == 4;  // hit, refreshes order
assert memo.get(4) == 16; // evicts 3
assert memo.get(3) == 9;  // miss

assert memo.size() == 2;
assert memo.hits() == 1;
assert memo.misses() == 4;
~~~

Java `assert` requires enabling with `-ea`, or use JUnit assertions in a test suite.

Example testing TTL **without sleep**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong clock = new AtomicLong(0L);
AtomicInteger count = new AtomicInteger(0);

TtlMemoizerDemo.TtlMemoizer<String, Integer> memo =
        new TtlMemoizerDemo.TtlMemoizer<>(
                10L,
                clock::get,
                key -> count.incrementAndGet()
        );

assert memo.get("A") == 1;
clock.set(9L);
assert memo.get("A") == 1;
clock.set(10L);
assert memo.get("A") == 2;
assert count.get() == 2;
~~~

`AtomicInteger` in the fixture observes **computation count**. Do not place measurement side effects like that inside pure business functions without reason.

### Bounded Multithreaded Testing

A sequential unit test does not prove thread-safety. Contention cases to test:

1. Two threads concurrently miss the same key.
2. One thread reads while another evicts.
3. Invalidation happens during a cache-miss computation.
4. Computation fails while multiple requests wait.
5. Re-invoked after timeout without hung state.
6. Capacity still obeys policy under concurrent load.

Stress tests encountering no races **do not prove absence of races**. Synchronization contracts and data structure reviews remain crucial.

## 27. Choosing Tools: Is a Dedicated Cache Library Needed?

If only memoizing recursive states within one call, a local `HashMap` or array may be the best solution.

If you simultaneously need features such as:

- Maximum weight/entries.
- Expire-after-write/access.
- Statistics, eviction listeners, and cleanup.
- Single-flight, refresh, or async loading.
- High-throughput concurrency management.
- Large datasets or per-tenant cache isolation.

then a dedicated caching library can be worthwhile. For example, the Java ecosystem has **Caffeine**, though you must pick a JDK-compatible version, check its docs/API contracts, and benchmark on the real workload before adopting. This lesson does not depend on any specific version.

A library executes policies; it **cannot decide whether your key carries sufficient semantics**. A key missing version or tenant remains wrong even with a highly optimized cache library.

## 28. Design Mistakes to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "Memoization only needs `Map.computeIfAbsent`." | Must design keys, memory limits, eviction, and thread-safety. |
| "A DB-calling function is pure if its return type looks pure." | External state changes; needs separate freshness and error handling. |
| "Key only needs SKU." | Quantity, price, policy, and tenant can change output. |
| "Two keys sharing a hash definitely collide wrongly." | `HashMap` also checks `equals`; wrong key meaning is the real danger. |
| "Records guarantee deep immutability." | Nested objects can still be mutable. |
| "100 entries must be under 100 KB." | A single value can retain tens of MB. |
| "LRU is always best." | Large scans can flush hot keys out of cache. |
| "TTL deletes all expired keys automatically." | Lazy expiration can leave unaccessed entries around. |
| "TTL guarantees always fresh." | Data can go stale before TTL expires. |
| "Changing policy version auto-deletes old entries." | Old-version entries still occupy memory. |
| "`ConcurrentHashMap` has built-in LRU/TTL." | It does not have automatic eviction. |
| "`computeIfAbsent` can recursively call the same Map arbitrarily." | Recursive updates can fail or cause loops. |
| "Atomic counters make a cached function pure." | Atomicity differs from determinism. |
| "You can cache a file-reading Stream for reuse." | Streams are one-shot and require resource closing. |
| "`Optional.empty` is a cache miss." | An empty Optional value can be a stored entry. |
| "High hit rate means better performance." | Must measure lookup, contention, GC, and compute time. |
| "Cache solves exactly-once email sending." | Caches do not replace transactions/idempotency. |
| "Shared cache doesn't need tenant in key." | Risks data leakage and wrong authorization scope. |

## 29. Design Checklist Before Memoizing

1. **Is the function pure?** If not, specify snapshot, freshness, and external state.
2. **How repetitive are inputs?** Measure distinct key counts and expected hit rate.
3. **Is the function costly enough?** Compare against key construction, hash/equality, and lookup.
4. **Does the key contain complete info?** Include rule revision, locale, date, tenant if impactful.
5. **Are keys/values genuinely immutable?** Use defensive copies/deep immutability as needed.
6. **What is the cache scope?** Single computation, request, service, process, or distributed?
7. **How is memory bounded?** Max entries and/or weight; handling oversized entries.
8. **When are results evicted?** LRU/LFU/FIFO, TTL, versioning, invalidation.
9. **Are multiple threads involved?** Choose synchronization and bound concurrent computations.
10. **How are absence/errors handled?** Distinguish negative caching from infrastructure failures.
11. **Are live resources inside values?** Never cache Streams/connections without lifecycle management.
12. **Are tests and metrics in place?** Ensure correct values before optimizing speed.
13. **Is there a bypass switch?** When benchmarking or debugging incidents, a direct path helps verify.

## 30. Applied Exercises

**Exercise 1 — Correct key condition.** Analyze `k(a)=k(b) => f(a)=f(b)`. Why is using only SKU as key for a total-price function depending on quantity wrong?

**Exercise 2 — Fibonacci.** Write top-down memoization with a Map, comparing state counts against naive recursion at `n=35`. When is a local cache enough?

**Exercise 3 — Caching external data.** Is a function fetching current weather via HTTP pure? If cached, which freshness and error policies are needed?

**Exercise 4 — Composite key.** Design a `record` containing SKU, quantity, currency, `policyVersion`, and effective date. Consequences of omitting version or currency?

**Exercise 5 — Redundant fields.** A function depends only on two numbers, yet the cache key adds a random `requestId`. What happens to hit rate and memory?

**Exercise 6 — Mutable key.** Why can `record BadKey(List<String> items)` still let the hash change? Fix with `List.copyOf` and explain shallow-copy limits.

**Exercise 7 — LRU.** Capacity 3; execute put A, put B, put C, get A, put D. Which key is evicted? Why?

**Exercise 8 — Weight limit.** 50 entries, each value a 20 MB array. Why does `maxEntries=100` fail to cap memory below 500 MB? Propose `maxWeight`.

**Exercise 9 — TTL.** Expire-after-write TTL 5 seconds. Write A at t=0, hit at t=4, read again at t=5. When is it recomputed? If hits extend expiration, what is that policy called?

**Exercise 10 — Cleanup.** One million keys expire without ever being accessed again. Does lazy expiry free all memory immediately? What must be combined?

**Exercise 11 — Versioning.** Entries share the same logical key with policy revisions 1 and 2. Why does versioning preserve correctness yet still require eviction?

**Exercise 12 — Invalidation race.** Thread A computes a v1 result while thread B switches to v2 and clears the cache. What happens if A writes v1 after invalidation? Design a prevention method.

**Exercise 13 — Concurrent miss.** Two threads concurrently miss CPU-heavy key K. Compare whole-cache locking versus per-key single-flight.

**Exercise 14 — Negative caching.** Distinguish `Map.get(k)==null` from `Map.get(k)==Optional.empty()`. Should timeout errors be cached as "not found"?

**Exercise 15 — Mutable value.** A cache returns an `ArrayList`, and the caller appends an element. How are subsequent calls affected? Propose an immutable data contract.

**Exercise 16 — Resources.** Why not directly cache `Stream<String>` from `Files.lines`? Outline a snapshot design and how to detect file changes.

**Exercise 17 — Cost calculation.** Given `C_f=10ms`, `C_l=0.1ms`, `h=0.8`, ignoring `C_e`. Compute average cached cost and compare with direct computation.

**Exercise 18 — Testing.** Write tests for LRU capacity 2 and TTL using a fake clock, with a counter observing function invocations. When should integration/concurrency tests run?

**Exercise 19 — Multi-tenant data.** A CPU-heavy document analysis depends on `ruleVersion` and `tenant`. Values can be 5 MB. Choose key, scope, `maxWeight`, eviction, and sensitive-data controls.

**Exercise 20 — Should we memoize?** An API serves 100,000 requests where almost every key appears once; the function takes 50 ns while key creation/hashing takes 200 ns. Propose a choice and how to verify via benchmark.

### Suggested Reference Answers

1. Same key must yield same output; quantity changes output.
2. Use a Map over `n`, subproblem count scales as `O(n)`; the cache can live only within the call.
3. Not pure; needs TTL/refresh/invalidation and explicit I/O error handling.
4. Include all fields affecting output; dropping a dimension can return wrong results.
5. Random `requestId` fragments the cache, lowering hit rate and inflating entry count.
6. `record` is not deeply immutable; `List.copyOf` protects list structure only when elements are immutable.
7. B is evicted because A was accessed more recently.
8. Payloads can reach ~1 GB excluding overhead; use `maxWeight` and skip caching entries exceeding budget.
9. Expires at t=5; extending upon hit is expire-after-access.
10. No; requires cleanup and capacity limits.
11. Old-version entries remain until evicted or cleared.
12. V1 can reappear; include version in key or check generation on publish.
13. Whole-cache lock is easy to get right yet stalls other keys; single-flight lets independent keys proceed.
14. Null indicates no entry; `Optional.empty` indicates cached absence; timeout is a separate error.
15. Cached result gets mutated by caller; use immutable values/defensive copies.
16. Stream is single-use and holds resources; use `try-with-resources` to create snapshots and invalidate when source changes.
17. `0.1 + 0.2*10 = 2.1ms` vs 10ms; overhead/GC and real load can change conclusions.
18. Fake clock and counters yield deterministic tests; concurrency and I/O need separate tests.
19. Keys must distinguish tenant, rule version, and content identity; bound weight and enforce access permissions.
20. Do not cache by default: lookup costs more than computation and hits are low; benchmark on real workload.

---

**Remember:** Memoization is an optimization for **computations with reusable results**, ideally pure functions over immutable inputs. To cache correctly, **keys must include all variables affecting the output**; to be resource-safe, you must set **entry/weight limits, lifecycles, and eviction policies**. LRU governs recency, TTL governs data age, and versioning/invalidation govern semantic validity when rules change; they do not replace one another. When multiple threads share a cache, design synchronization, prevent stampedes, distinguish empty values from errors, and never cache live resources casually. Always verify **correctness before performance**, then measure hit rate, lookup cost, CPU, contention, and memory on real workloads.
