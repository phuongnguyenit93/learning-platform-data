# Reusing Intermediate Results When It Provides Real Benefit

In a dataflow graph, multiple branches may need the same intermediate result. A pipeline may also encounter the same key repeatedly across many events or runs. Recomputing everything wastes CPU, I/O, and time. Yet caching everything can inflate memory, GC, invalidation complexity, and the risk of serving stale data.

Reuse pays off only when retrieving the cached result is cheaper than recomputing it, the result remains valid for its context, and the storage mechanism does not introduce a new bottleneck. In dataflow, three patterns are common: **sharing one result within the same graph**, **caching results across multiple executions**, and **materializing durable results for reuse across batches/restarts**.

This lesson covers selecting the right reuse scope, evaluating cost models, designing cache keys and freshness, building a bounded single-flight cache for async operations, coordinating with backpressure, measuring effectiveness, and testing correctness. The Java 17 example shares one future across branches and uses a bounded async cache to avoid loading the same profile repeatedly.

## 1. Three Scopes of Result Reuse

Not every reuse scenario requires a cache. Determine how long the result lives and who reuses it.

| Scope | Mechanism | Lifecycle | Example |
| --- | --- | --- | --- |
| Within the same graph | Share a node or Future/CompletionStage | One graph run or one event | Two branches reuse a normalized order |
| Across events/requests | In-memory or distributed cache | Multiple calls over a period | Multiple orders look up the same customer profile |
| Across batches/restarts | Materialization, checkpoint, or persisted intermediate | Multiple runs, potentially across restarts | Store expensive parse/aggregate output to resume |

### 1.1. Sharing Results Within the Same Graph

Suppose two branches need the same normalized order:

```mermaid
flowchart LR
    S["Raw event"] --> N["Normalize once"]
    N --> R["Risk branch"]
    N --> O["Offer branch"]
    R --> J["Join"]
    O --> J
```

If each branch calls normalize separately, the same work may run twice. If normalize is a pure transformation, create one stage and wire both branches to its output.

```java
CompletableFuture<NormalizedOrder> normalized =
        CompletableFuture.supplyAsync(
                () -> normalize(rawOrder),
                cpuExecutor);

CompletableFuture<Risk> risk =
        normalized.thenApply(this::calculateRisk);

CompletableFuture<Offer> offer =
        normalized.thenApply(this::selectOffer);

CompletableFuture<Decision> decision =
        risk.thenCombine(offer, Decision::new);
```

Normalize runs once for that order. Both branches receive the same immutable result from the shared future. No global cache is required because the data's lifetime stays within one graph execution.

### 1.2. Caching Across Multiple Events or Requests

Many orders may need the same customer profile. If profiles change more slowly than orders arrive, caching can avoid repeated database reads or service calls.

```mermaid
flowchart TD
    O1["Order 1"] --> C["Profile cache"]
    O2["Order 2"] --> C
    O3["Order 3"] --> C
    C -->|miss| DB["Profile service"]
    C -->|hit| P["Cached profile"]
    DB --> P
    P --> R["Downstream branches"]
```

A cache requires keys, freshness policies, capacity limits, and miss/failure handling. A cache should never become an unbounded store for every key ever seen.

### 1.3. Materializing Results Across Runs

For long batch graphs, an intermediate dataset can take minutes or hours to compute. Persisting computed results along with sufficient metadata to identify their source input/version enables:

- Resuming after restarts without recomputing everything.
- Multiple downstream jobs reading a shared result.
- Separating compute jobs from serving jobs.
- Replaying a downstream step to investigate failures.

This is materialization/checkpointing. It requires durable storage, schema/version tracking, atomic commits, and cleanup rules. An in-memory cache cannot substitute for this mechanism.

## 2. When Does Reuse Actually Pay Off?

Compare total costs of both options.

Without reuse:

\[
C_{recompute} = N \times C_{compute}
\]

With reuse:

\[
C_{reuse} = C_{compute} + N \times C_{lookup}
              + C_{store} + C_{maintenance}
\]

Where N is how many times the same result is needed; C_compute is fresh computation cost; C_lookup is lookup cost; C_store is storage cost; and C_maintenance covers eviction, refresh, invalidation, serialization, and operations.

Reuse is beneficial when:

\[
(N - 1) \times C_{compute}
>
N \times C_{lookup} + C_{store} + C_{maintenance}
\]

This is a simplified mental model, not a replacement for benchmarks. In practice, factor in hit ratio, cache misses, tail latency, memory pressure, and synchronization costs.

### 2.1. Beneficial Example

A service reads a profile from a database in 40 ms. Over a short window, 100 orders reference the same customer. The cache achieves a high hit ratio and in-memory lookups take tiny time. If freshness permits, loading the profile once and reusing it dramatically lowers database traffic and latency.

### 2.2. Non-Beneficial Example

Trimming a string takes microseconds, whereas cache keys and entries allocate objects, acquire locks, retain memory, and run evictions. If each value appears only once, caching can cost more than recomputing.

### 2.3. Questions to Answer

- Is the result genuinely requested repeatedly?
- Is recomputation cost significant?
- Is the result stable over the reuse window?
- Can a deterministic, complete key be constructed?
- Can entry counts and byte usage be bounded?
- Do cache hits reduce end-to-end latency or dependency load?
- When underlying data changes, is there a way to detect and refresh it?

Without evidence, measure before adding a cache.

## 3. Which Results Are Safe to Reuse?

Caching works best for results deterministically derived from explicit inputs and version/configuration metadata.

### 3.1. Pure Computation

A pure computation produces identical outputs for identical inputs with no side effects:

```java
NormalizedAddress normalize(Address input) {
    return new NormalizedAddress(
            input.street().strip(),
            input.city().strip().toUpperCase(Locale.ROOT));
}
```

If a function avoids clocks, randomness, default locales, mutable global state, or caller-specific permissions, its results are straightforward to reuse.

### 3.2. Context-Dependent Results

A result may vary by tenant/account, user authorization, locale/timezone, feature flags, model/rule versions, currency, rounding policies, source data snapshots, or request-specific context.

If these factors alter outputs, include them in the key or bind them via version/invalidation policies. Never cache isCustomerAllowed solely by customerId if authorization also depends on tenant and role. Keys missing security scope can return another context's data.

### 3.3. Avoid Caching Side Effects

Do not cache the result of creating a payment, sending an email, writing a database row, or issuing a shipment thinking the cache will prevent duplicate execution. Caches are not an exactly-once mechanism.

To prevent duplicate side effects, use idempotency keys, transactional outboxes/inboxes, durable deduplication stores, unique constraints, or workflow state machines. A cache may assist status lookups, but never replaces side-effect correctness.

### 3.4. Immutable Results

Cached values should be immutable or guarded against mutation. If one caller modifies a shared object, other callers observe mutated state. Prefer Java records, immutable collections, or defensive copies at API boundaries.

## 4. Choosing Complete and Stable Keys

Cache keys determine whether two requests are truly equivalent. Keys missing fields cause business-logic collisions; keys with extraneous fields hurt hit ratios.

Example key for a customer profile:

```java
record ProfileKey(
        String tenantId,
        String customerId,
        long profileVersion) {}
```

Tenant isolates data scope, customer identifies the entity, and profileVersion pins the snapshot. If profiles also depend on locale or policy version, include those fields too.

Do not use keys whose equals/hashCode changes after insertion. Keys should be immutable records/value objects. Canonicalize IDs with explicit domain rules, such as Locale.ROOT, rather than relying on the host's default locale.

If algorithms change, identical inputs may yield different outputs. Include rule/model/transform versions in the key or invalidate the corresponding namespace.

Logical key example:

```text
tenant=acme
customer=customer-42
profileVersion=17
riskModelVersion=2026-12
locale=vi-VN
```

Never put secrets/tokens into keys or metric labels.

## 5. Freshness, TTL, and Invalidation

Caching is correct only while results remain valid for the current request.

| Strategy | How It Works | Suitable When |
| --- | --- | --- |
| TTL | Entries expire after a duration | Staleness up to a bounded limit is acceptable |
| Versioned key | Key includes version/snapshot | Source exposes monotonically increasing versions or snapshot IDs |
| Explicit invalidation | Source changes trigger delete/refresh signals | Near-real-time freshness is required |

### 5.1. TTL

A 5-minute TTL means an entry can be nearly 5 minutes stale before expiring. It does not guarantee updates appear immediately when the source changes. Pick TTLs from business rules: display profiles may tolerate minutes, whereas permissions or credit limits may demand fresher checks.

### 5.2. Versioned Keys

If the source provides profileVersion, newer requests with newer versions automatically produce different keys. This reduces reliance on timely deletion of old entries. Old-version entries still occupy memory until eviction/TTL, so pair this with proper capacity and cleanup.

### 5.3. Explicit Invalidation

When data changes, sources can emit invalidation events or bump versions. Distributed invalidation must handle delayed/lost events, per-instance local caches, concurrent reads and updates, races between refresh and invalidation, and keys shared across graphs/services.

If correctness demands strict freshness, consider querying the source of truth or using versioned/transactional mechanisms rather than relying on best-effort invalidation.

### 5.4. Stale-While-Revalidate

For data tolerating temporary staleness, the system can return an expired entry while refreshing in the background. Distinguish fresh entries, stale entries, in-flight refreshes, and refresh failures. Policies must state explicitly whether stale data may be served when refresh fails.

Do not apply stale-while-revalidate to sensitive authorization, payment, or risk-control data unless business rules permit it.

## 6. Caching in a DAG: Share Stages Before Adding a Cache

If two branches in the same execution need the same result, share the stage first. That is the lowest-complexity form of reuse.

```mermaid
flowchart TD
    I["Order input"] --> N["Normalize once"]
    N --> P["Load profile once"]
    P --> R["Risk evaluation"]
    P --> O["Offer selection"]
    R --> J["Join"]
    O --> J
    J --> S["Decision sink"]
```

Create one profile future and feed it to both branches:

```java
CompletableFuture<CustomerProfile> profile =
        CompletableFuture.supplyAsync(
                () -> profileRepository.load(customerId),
                ioExecutor);

CompletableFuture<Risk> risk =
        profile.thenApplyAsync(
                this::calculateRisk,
                cpuExecutor);

CompletableFuture<Offer> offer =
        profile.thenApplyAsync(
                this::selectOffer,
                cpuExecutor);

CompletableFuture<Decision> decision =
        risk.thenCombine(offer, Decision::new);
```

One profile load serves both branches for that order. Only when multiple orders for the same customer also share profiles should a broader cache be considered.

## 7. Concurrent Caches and Cache Stampedes

When multiple events simultaneously request an uncached key, a naive cache can send every caller to the loader:

```mermaid
flowchart TD
    A["Request A"] --> C["Cache miss"]
    B["Request B"] --> C
    D["Request C"] --> C
    C --> L1["Load profile"]
    C --> L2["Load profile"]
    C --> L3["Load profile"]
```

This is a cache stampede: a hot-key miss causes many requests to recompute or hit the database concurrently. Outputs are identical, yet the dependency gets hammered repeatedly.

### 7.1. Single-Flight

Single-flight stores an in-flight loading future keyed by cache key. The first request creates the future; subsequent requests for the same key receive that future and wait on the same result.

```mermaid
flowchart TD
    A["Request A"] --> C["Cache / in-flight map"]
    B["Request B"] --> C
    D["Request C"] --> C
    C --> L["One loader for key"]
    L --> F["Shared CompletionStage"]
    F --> A
    F --> B
    F --> D
```

Caching retains completed results for future reuse. Single-flight coalesces concurrent in-flight loads. A solid cache usually needs both.

Callers should receive their own view of the shared future. If one caller cancels its view, that caller stops waiting without cancelling the shared load serving other callers. Cancel the loader only when the cache knows zero waiters remain and the adapter supports safe cancellation.

### 7.2. Failures and Nulls

If a loader fails, the failed future must not stay cached as a successful result. Evict the failed entry so subsequent calls can retry per policy. If the dependency is failing continuously, unbounded retries create heavy load; apply bounded retries, backoff, circuit breakers, and admission control.

Null creates ambiguity between missing data and ignored errors. Use Optional or explicit negative-cache entries with dedicated TTLs when caching "not found" outcomes.

## 8. Bounding Memory and Eviction

Unbounded caches let heap grow with every unique key ever seen. Enforce entry capacity or byte limits paired with eviction policies.

### 8.1. LRU and LFU

Least Recently Used evicts entries untouched for the longest time. Least Frequently Used favors entries accessed most often. Admission policies may reject caching single-hit keys to prevent cache pollution.

No single policy fits every workload. Measure actual key distributions and hit ratios. LRU does not replace TTL or invalidation.

### 8.2. True Cost per Entry

Each entry also includes key objects, hash metadata, futures/wrappers, map nodes, timestamps/expiry metadata, and payload object graphs. A million small entries can still occupy substantial heap. When payloads are large, byte limits matter more than entry counts.

### 8.3. Do Not Evict In-Flight Loads Arbitrarily

If an in-flight entry is evicted and another request for the same key arrives, a second loader starts. That breaks single-flight and doubles dependency load.

A simple policy:

- Evict only completed entries.
- If the cache is full and every entry is in-flight, reject or apply backpressure to new keys.
- Free slots when loads fail.
- Never allow pending futures to hang forever; set loader timeouts.
- Loaders should return a CompletionStage quickly; do not run blocking I/O synchronously inside cache admission.

## 9. Backpressure When the Cache Is Full

A bounded cache caps its own memory, yet it does not automatically cap all upstream work. If the cache fills with in-flight loads, the system must pause upstream requests, wait for slots via bounded mechanisms, reject new requests, or route work to durable queues if business rules require.

Do not place an unbounded queue in front of a cache to work around cache-full conditions; that merely moves the memory leak elsewhere.

### 9.1. Capacity vs. Loader Concurrency

Capacity caps retained entries. Loader concurrency caps concurrent calls to dependencies. If a cache holds 10,000 slots while the database only handles 100 concurrent requests, add a separate concurrency limit on the loader.

### 9.2. Admission Control

A new request can be admitted if it hits the cache, joins an in-flight load for the same key, or finds both a free cache slot and available loader capacity. Otherwise, it must wait or be rejected per policy. This is where caching, scheduling, and backpressure work together.

## 10. Local Cache, Distributed Cache, and Materialization

| Mechanism | Advantages | Costs/Risks |
| --- | --- | --- |
| Local in-memory cache | Fast lookup, no network hop | Per-instance copies, bounded memory, distributed invalidation |
| Distributed cache | Shared across instances | Network latency, serialization, availability, consistency |
| Durable materialization | Recoverable and reusable across restarts | Storage, schema evolution, commit protocols, cleanup |

### 10.1. Local Cache

Fits when data repeats within a single instance, per-instance caching is acceptable, TTL/version policies suffice for freshness, and entry sizes/cardinality are bounded.

### 10.2. Distributed Cache

Fits when multiple instances need to share expensive results, hit ratios justify network lookups, and serialization, key versioning, and invalidation strategies are established.

Do not assume a distributed cache is always faster than the database. Measure end-to-end latency, network hops, and tail latency before choosing.

### 10.3. Materialized Intermediates

For batch computations, persist input snapshot/version, transform code/version, schema version, partition/window identity, output location/checksum, and completion/commit markers.

On restart, reuse materialization only if metadata proves compatibility with current inputs and computation.

## 11. Reuse and Correctness

Caching changes when work occurs and can serve older results. Verify:

- **Determinism:** identical keys must represent identical inputs and computation.
- **Isolation:** one tenant/user's result must never leak to another tenant/user.
- **Freshness:** maximum allowed staleness.
- **Failure semantics:** how misses, timeouts, load failures, stale results, and cache full are handled.
- **Cancellation:** one waiter cancelling must not abort a shared load needed by others.

Decouple waiter cancellation from shared computation cancellation. Cancel the loader only when zero consumers remain and the adapter supports safe cancellation.

## 12. Measuring Reuse Effectiveness

Do not look solely at hit ratio. A cache can achieve high hits yet save almost nothing if the underlying computation was already trivial.

| Metric | Meaning |
| --- | --- |
| cache_requests_total | Total cache lookup requests |
| cache_hits_total | Requests served from completed cache entries |
| cache_misses_total | Requests requiring a new load |
| cache_loads_total | Actual loader invocations |
| cache_singleflight_joins_total | Requests joining an in-progress load |
| cache_load_duration_seconds | Time for loader completion |
| cache_evictions_total | Entries evicted |
| cache_load_failures_total | Failed loads |
| cache_entries | Current entry count |
| cache_estimated_bytes | Estimated memory footprint |
| cache_rejections_total | Requests rejected due to capacity |

Hit ratio:

\[
HitRatio = \frac{Hits}{Hits + Misses}
\]

Track single-flight joins separately. A request joining an in-flight future is not a hit on a completed entry, yet it still saves a loader call.

### 12.1. Value Saved

Estimated computations avoided:

\[
AvoidedLoads \approx Requests - LoaderCalls
\]

With a single-flight cache, this includes both hits and requests coalesced into in-flight loads. Define metrics consistently so events are not double-counted.

### 12.2. Before and After Comparison

Compare end-to-end p50/p95/p99, loader throughput and dependency QPS, CPU time, cache lookup duration, heap usage, GC pauses, eviction rate, cache churn, and error/rejection rates.

If dependency QPS drops while p99, memory, and GC worsen, the cache may not be yielding a net benefit.

## 13. Java 17 Example: Bounded Async Cache with Single-Flight

The following example demonstrates:

- An LRU cache bounding entry count.
- At most one active loader per key at a time.
- Same-key requests receiving copies of the same internal future.
- Evicting only completed entries.
- Removing failed or null loads from the cache.
- Rejecting new keys with RejectedExecutionException when the cache is full of in-flight loads.
- Keys containing tenant, customer, and profile version.
- Sharing one profile across both risk and offer branches.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public class IntermediateReuseDemo {
    record ProfileKey(
            String tenantId,
            String customerId,
            long profileVersion) {
        ProfileKey {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(customerId);
        }
    }

    record CustomerProfile(
            String customerId,
            String segment,
            String riskTier) {}

    record OrderEvent(
            String orderId,
            String tenantId,
            String customerId,
            String sku,
            long profileVersion) {}

    record NormalizedOrder(
            String orderId,
            String customerId,
            String sku) {}

    record RiskResult(String orderId, String riskTier) {}
    record OfferResult(String orderId, String offerCode) {}
    record Decision(RiskResult risk, OfferResult offer) {}

    static final class BoundedAsyncCache<K, V> {
        private final int maxEntries;
        private final Function<K, ? extends CompletionStage<V>> loader;
        private final LinkedHashMap<K, CompletableFuture<V>> entries =
                new LinkedHashMap<>(16, 0.75f, true);

        BoundedAsyncCache(
                int maxEntries,
                Function<K, ? extends CompletionStage<V>> loader) {
            if (maxEntries <= 0) {
                throw new IllegalArgumentException(
                        "maxEntries must be positive");
            }
            this.maxEntries = maxEntries;
            this.loader = Objects.requireNonNull(loader);
        }

        CompletionStage<V> get(K key) {
            Objects.requireNonNull(key);
            CompletableFuture<V> created;

            synchronized (entries) {
                CompletableFuture<V> cached = entries.get(key);
                if (cached != null) {
                    // A copy prevents callers from completing the shared cache future.
                    return cached.copy();
                }

                if (entries.size() >= maxEntries) {
                    Iterator<Map.Entry<K, CompletableFuture<V>>> iterator =
                            entries.entrySet().iterator();
                    while (iterator.hasNext()) {
                        Map.Entry<K, CompletableFuture<V>> entry =
                                iterator.next();
                        if (entry.getValue().isDone()) {
                            iterator.remove();
                            break;
                        }
                    }
                }

                if (entries.size() >= maxEntries) {
                    return CompletableFuture.<V>failedFuture(
                            new RejectedExecutionException(
                                    "Cache is full of in-flight loads"));
                }

                created = new CompletableFuture<>();
                entries.put(key, created);
            }

            startLoad(key, created);
            return created.copy();
        }

        private void startLoad(K key, CompletableFuture<V> target) {
            try {
                CompletionStage<V> stage =
                        Objects.requireNonNull(
                                loader.apply(key),
                                "loader returned null stage");

                stage.whenComplete((value, error) -> {
                    if (error != null) {
                        removeIfSame(key, target);
                        target.completeExceptionally(unwrap(error));
                    } else if (value == null) {
                        removeIfSame(key, target);
                        target.completeExceptionally(
                                new NullPointerException(
                                        "Cache loader returned null value"));
                    } else {
                        target.complete(value);
                    }
                });
            } catch (RuntimeException error) {
                removeIfSame(key, target);
                target.completeExceptionally(error);
            }
        }

        private void removeIfSame(K key, CompletableFuture<V> expected) {
            synchronized (entries) {
                if (entries.get(key) == expected) {
                    entries.remove(key);
                }
            }
        }

        int size() {
            synchronized (entries) {
                return entries.size();
            }
        }
    }

    static Throwable unwrap(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static void pause(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new CompletionException(error);
        }
    }

    static CompletionStage<Decision> process(
            OrderEvent event,
            BoundedAsyncCache<ProfileKey, CustomerProfile> profileCache,
            ExecutorService cpuExecutor) {
        String customerId = Objects.requireNonNull(event.customerId())
                .strip().toUpperCase(Locale.ROOT);
        ProfileKey key = new ProfileKey(
                event.tenantId(),
                customerId,
                event.profileVersion());
        CompletionStage<CustomerProfile> profile = profileCache.get(key);

        // Do not schedule normalization if cache admission failed.
        return profile.thenCompose(customer -> {
            CompletableFuture<NormalizedOrder> normalized =
                    CompletableFuture.supplyAsync(
                            () -> new NormalizedOrder(
                                    event.orderId().strip().toUpperCase(Locale.ROOT),
                                    customerId,
                                    event.sku().strip().toUpperCase(Locale.ROOT)),
                            cpuExecutor);

            // Both branches reuse the same normalized result and profile value.
            CompletableFuture<RiskResult> risk =
                    normalized.thenApplyAsync(
                            order -> new RiskResult(
                                    order.orderId(), customer.riskTier()),
                            cpuExecutor);

            CompletableFuture<OfferResult> offer =
                    normalized.thenApplyAsync(
                            order -> new OfferResult(
                                    order.orderId(),
                                    customer.segment() + "-" + order.sku()),
                            cpuExecutor);

            return risk.thenCombine(offer, Decision::new);
        });
    }

    static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);
        AtomicInteger profileLoads = new AtomicInteger();

        BoundedAsyncCache<ProfileKey, CustomerProfile> profileCache =
                new BoundedAsyncCache<>(
                        64,
                        key -> CompletableFuture.supplyAsync(() -> {
                            profileLoads.incrementAndGet();
                            pause(40); // Simulate a database/service lookup.
                            return new CustomerProfile(
                                    key.customerId(),
                                    "GOLD",
                                    "LOW");
                        }, ioExecutor));

        try {
            List<OrderEvent> events = List.of(
                    new OrderEvent(
                            "o-101", "tenant-a", "customer-7",
                            "sku-1", 12),
                    new OrderEvent(
                            "o-102", "tenant-a", "customer-7",
                            "sku-2", 12),
                    new OrderEvent(
                            "o-103", "tenant-a", "customer-7",
                            "sku-3", 12)
            );

            List<CompletableFuture<Decision>> decisions =
                    new ArrayList<>();
            for (OrderEvent event : events) {
                decisions.add(
                        process(event, profileCache, cpuExecutor)
                                .toCompletableFuture());
            }

            CompletableFuture.allOf(
                    decisions.toArray(CompletableFuture<?>[]::new)).join();

            for (CompletableFuture<Decision> decision : decisions) {
                System.out.println(decision.join());
            }

            System.out.println("profileLoads=" + profileLoads.get());
            System.out.println("cacheEntries=" + profileCache.size());
        } finally {
            shutdown(cpuExecutor);
            shutdown(ioExecutor);
        }
    }
}
```

Save as IntermediateReuseDemo.java, compile, and run with JDK 17+:

```text
javac IntermediateReuseDemo.java
java IntermediateReuseDemo
```

Expected output:

```text
Decision[risk=RiskResult[orderId=O-101, riskTier=LOW], offer=OfferResult[orderId=O-101, offerCode=GOLD-SKU-1]]
Decision[risk=RiskResult[orderId=O-102, riskTier=LOW], offer=OfferResult[orderId=O-102, offerCode=GOLD-SKU-2]]
Decision[risk=RiskResult[orderId=O-103, riskTier=LOW], offer=OfferResult[orderId=O-103, offerCode=GOLD-SKU-3]]
profileLoads=1
cacheEntries=1
```

Print order matches input event order because the program waits for all futures and iterates over the list in input order. Callbacks can still execute concurrently.

### 13.1. Analyzing the Example

- BoundedAsyncCache holds at most 64 entries.
- Access-ordered LinkedHashMap provides a simple LRU.
- Same ProfileKey receives the same internal future so three orders trigger only one profile load.
- copy() returns an isolated future to callers, preventing callers from completing the cache's shared future; cancelling a copy also does not cancel the shared load.
- Only completed entries are eligible for eviction.
- When all slots hold incomplete loads, new keys are rejected rather than growing an unbounded pending map.
- Failed or null loads are removed from the cache so later calls can retry.
- NormalizedOrder is computed once per order and shared across both risk and offer branches.
- ProfileKey contains tenant, customer, and profile version to isolate scope and freshness.

### 13.2. Intentional Limitations of the Demo

The example cache lacks TTL, byte-size accounting, background refresh, or distributed invalidation. Freshness is represented via profileVersion in the key. Production code needs appropriate TTL/version policies and loader concurrency limits.

When the cache is full because all entries are loading, the demo returns RejectedExecutionException. Callers should handle this per admission/backpressure policy; do not retry immediately in a tight loop.

## 14. Testing Caches and Intermediate Reuse

A cache can have a high hit ratio while returning wrong data. Test both performance and correctness.

### 14.1. Single-Flight Tests

- Send multiple concurrent requests for the same key.
- Count loader invocations.
- Verify all callers receive the same value.
- Verify the loader executes only once during the in-flight window.

### 14.2. Key Isolation Tests

- Same customer across different tenants must yield distinct keys.
- Same tenant/customer across different profile versions must yield distinct keys.
- Different locales/models/policies must be separated if they affect output.

### 14.3. Failure Tests

- Loader throws synchronously.
- Loader returns a failed future.
- Loader returns a null stage or null value.
- Failed load is removed.
- Subsequent call can invoke a fresh loader.

### 14.4. Capacity and Eviction Tests

- Cache never exceeds max entries.
- Oldest completed entry is evicted when a slot is needed.
- In-flight entries are never evicted.
- Cache full of in-flight entries rejects new keys.
- Once a load fails and frees its slot, another key can be admitted.

### 14.5. Caller Isolation Tests

Callers cannot mutate a shared future to alter another caller's result. If payloads are mutable, test defensive copies or migrate to immutable types.

### 14.6. Freshness Tests

- Same version can hit.
- New version causes a miss and loads a fresh snapshot.
- Expired TTL refreshes per policy.
- Invalidation must not accidentally clear another tenant's keys.

## 15. Common Reuse Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Caching trivial computations | Lookup/eviction costs more than compute | Benchmark and remove cache if unhelpful |
| Keys missing tenant/version/locale | Serves wrong results | Use complete, immutable value keys |
| Caching mutable objects | Callers mutate shared data | Immutable results or defensive copies |
| Caching side effects | Mistaking caches for exactly-once | Idempotency and transactional mechanisms |
| Missing TTL/invalidation | Serves stale data | Versions, TTLs, or invalidation |
| Unbounded caches | Heap grows, GC pressure climbs | Entry/byte limits and eviction |
| Evicting in-flight entries | Same key loaded multiple times | Evict only completed entries |
| No single-flight | Cache stampedes | Share futures per key |
| Caching errors indefinitely | One failure breaks all future requests | Remove failures, apply bounded retries |
| Bypassing indefinitely on full cache | Downstream dependency overloaded | Reject/backpressure or bounded loaders |
| Measuring only hit ratio | Ignores latency, memory, and churn | Measure saved load, p95, GC, bytes, evictions |
| Using local caches for strict consistency | Instances return diverging versions | Source of truth or distributed consistency |

## 16. Decision Checklist for Result Reuse

Before adding a reuse mechanism:

1. Is there evidence of repeated computation or I/O?
2. Does recomputation cost exceed lookup/storage/maintenance cost?
3. Can a stage simply be shared within the same DAG without a cache?
4. Is the result deterministic and free of side effects?
5. Does the key capture tenant, version, locale, and policy completely?
6. Is the payload immutable or safely copied?
7. Does freshness have a TTL/version/invalidation policy?
8. Does the cache enforce entry/byte bounds and eviction?
9. Do concurrent misses use single-flight?
10. Is loader concurrency bounded?
11. Does a full cache enforce backpressure/rejection policies?
12. Are failure and cancellation semantics clear?
13. Do metrics track hits, misses, loads, evictions, rejections, and latency?
14. Do benchmarks compare end-to-end latency, memory, and GC?
15. Are tenant isolation, version changes, and stale data tested?

## 17. Summary

Reusing intermediate results pays off when it eliminates redundant computation or I/O for less than the caching and maintenance overhead. Within one graph, prefer sharing a node or future across branches. Across events, use caches with complete keys, explicit freshness, finite capacity, and single-flight. Across runs, use durable materialization/checkpoints with versioning and commit protocols.

Caches do not guarantee fresh data automatically, do not replace idempotency for side effects, and do not create backpressure on their own. When capacity fills, bound admission; when sources change, apply versions/TTLs/invalidation; when loaders fail, evict failed entries and retry per policy.

A sound reuse mechanism must prove two things: **results remain valid for the current context, and total processing cost genuinely drops**. Measure end-to-end latency, dependency load, memory, evictions, and failures before keeping a cache in the graph.