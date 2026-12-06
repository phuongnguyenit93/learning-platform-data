# Avoiding Mutable Reference Escape

## 1. A Cache Hit Can Return the Right Object with the Wrong Data

In an **in-JVM** cache such as Caffeine, a cached value is usually **a reference to a Java object** sitting in the heap, not a fresh copy created on every `get`. This makes reads fast and avoids serialization cost, yet introduces a hazard: any code holding that reference can **directly mutate data shared across the cache**.

For instance, a product loader returns an object containing a list of tags and stores it in Caffeine. Later, another service retrieves the object from cache and appends a request-specific tag. If that list is mutable, **every subsequent request reading the same cache entry sees the newly added tag**, even with no database update, no `cache.put`, and no invalidation call.

This bug is **mutable reference escape** (*reference aliasing*). It is often misdiagnosed as a TTL or distributed consistency bug, when the root cause is **memory ownership and mutating shared state through an aliased reference**.

This lesson belongs to the **Caching in the JVM** chapter of the **DATA_CACHING** module. The module's goal is lowering latency and source load while controlling correctness, freshness, and capacity; a fast cache that lets callers corrupt shared values still fails that standard.

After this lesson, you should be able to:

1. Understand why local cache `getIfPresent`, `get`, and `put` **do not protect an object's internal contents**.
2. Spot reference escape paths: `put` inputs, `get` outputs, nested collections/arrays, and cache keys.
3. Design appropriate **immutable snapshots**, **defensive copies**, and **copy-on-write** updates.
4. Distinguish **cache container safety** from **concurrent safety of stored objects**.
5. Apply these patterns with Caffeine, Spring Cache, JPA entities, and Caffeine L1 + Redis L2.
6. Test and benchmark costs so you fix aliasing without blindly copying everything.

## 2. Mechanics: One Reference, Many Owners

Suppose a cache maps `K → Product`. Multiple variables across the application can point to the exact same object:

```mermaid
flowchart TD
    A["Loader creates Product P"] --> C["Caffeine holds reference to P"]
    A --> L["Loader local variable also holds P"]
    C --> B["Request B receives reference P"]
    C --> D["Request C receives reference P"]
    B --> M["B mutates P.tags"]
    M --> N["P's contents change for loader, B, C, and cache"]
```

These arrows represent **aliases to the same heap object**. Calling `cache.getIfPresent(K)` neither clones the object nor checks whether the caller will mutate it.

### 2.1. Minimal Example Reproducing the Bug

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.ArrayList;
import java.util.List;

record UnsafeProduct(String sku, List<String> tags) {}

Cache<String, UnsafeProduct> cache = Caffeine.newBuilder()
    .maximumSize(1_000)
    .build();

List<String> originalTags = new ArrayList<>(List.of("new"));
UnsafeProduct product = new UnsafeProduct("SKU-42", originalTags);
cache.put("SKU-42", product);

// Bug from loader side: still retains an alias to the cached collection.
originalTags.add("request-only");

// Bug from reader side: get returns the same object with a mutable collection.
UnsafeProduct fromCache = cache.getIfPresent("SKU-42");
fromCache.tags().add("temporary");

System.out.println(cache.getIfPresent("SKU-42").tags());
// [new, request-only, temporary]
```

**Key observations:**

- `UnsafeProduct` is a **record**, yet `List<String> tags` still references a mutable `ArrayList`. A record only makes the **field reference** final; it does not make the referenced object immutable.
- `originalTags.add` mutates cached data through the **input** side.
- `fromCache.tags().add` mutates cached data through the **output** side.
- No second `cache.put` occurred. The cache keeps pointing to the mutated object.
- TTL, cache statistics, and eviction policies remain completely unaware of this list mutation.

**Never treat this snippet as an implementation pattern.** It demonstrates the bug and is unsafe when multiple threads read and write `ArrayList` concurrently.

## 3. Four Common Reference Escape Paths

| Escape Path | Situation | Consequence |
| --- | --- | --- |
| **Mutating after `put`** | Loader keeps `List`/`Map` and modifies it later | Cache changes unexpectedly outside update APIs |
| **Mutating after `get`** | Reader adds fields, sorts lists, or attaches request state | Other requests observe mutated results |
| **Nested mutable reference** | Outer object is a `record` holding `List<MutableLine>` or `byte[]` | Calling the getter exposes an internal mutable target |
| **Mutable cache key** | Key's `equals/hashCode` depends on mutable fields | Erratic lookup/invalidation; orphaned entries retain RAM |

Types needing special care: `ArrayList`, `HashMap`, `HashSet`, arrays (`byte[]`, `int[]`), `StringBuilder`, `java.util.Date`, mutable DTOs, `AtomicReference`, Jackson `ObjectNode`/`ArrayNode`, Hibernate/JPA entities, and multi-object graphs.

**Not every referenced object is dangerous.** `String`, `BigDecimal`, `LocalDate`, most enums, and immutable value objects are great snapshot building blocks. Audit the **entire reachable object graph** exposed to callers, not just the top-level class.

## 4. Why Is This Bug More Dangerous Than an Expired TTL?

### 4.1. Cache Data Changes Without Any Business Event

Suppose the official product price is 1,590,000 VND. One request retrieves the DTO from L1 and runs:

```text
request A:
    cachedProduct.price = 1_490_000  // temporary personalized price for A

request B:
    reads the same cachedProduct
    receives 1_490_000 even though the database still stores 1_590_000
```

This is pseudocode. A price meant solely for A **leaked to B**. If the object holds tenant, user, or permission info, this becomes a security vulnerability rather than a mere display glitch.

### 4.2. TTL Does Not Reset Controlledly

Under `expireAfterWrite(5 minutes)`, mutating `product.tags` deeply is not a `cache.put`; TTL does not reset per write policy. A corrupted value can stay served **until expiry, eviction, or invalidation**.

If the app uses `expireAfterAccess`, hits can even prolong its life. That does not make the data any more accurate; it simply keeps a heavily read corrupted object alive longer.

### 4.3. Violating Business-State Atomicity

Suppose an updater mutates sequentially:

```text
P.price = 1_690_000
P.currency = "VND"
P.discountPercent = 15
```

A concurrent reader can observe a half-written mix that **was never a valid state**. Even a `ConcurrentHashMap` cache layer cannot turn three separate field assignments into an atomic transaction.

### 4.4. Capacity and Eviction Accounting Becomes Wrong

A cache with `maximumWeight` usually computes weight **when an entry is added or updated via cache APIs**. If a `List` inside a cached value quietly grows from 100 to 100,000 elements, the cache is never notified to re-weigh it. Actual heap usage can exceed expectations.

**Container thread safety does not mean the inner object graph is thread-safe, immutable, or re-measured when mutated in-place.**

## 5. Distinguishing Cache Safety from Data Safety

| Property | What Caffeine/`ConcurrentHashMap` Helps With | What It Does Not Help With |
| --- | --- | --- |
| Concurrent lookup/insert/delete | Well-defined container concurrency semantics | Preventing callers from mutating value fields |
| `cache.get(K, loader)` | Per-key load coordination to reduce duplicates | Making a mutable loader return immutable |
| `asMap().compute` | Atomic per-key **entry reference** replacement | Locking mutations performed through previously handed-out aliases |
| Publishing newly built objects | Concurrent map mechanics publish references safely across threads | Fixing **continued mutation** of an object after publication |
| Eviction/expiration | Removing entries per configured policies | Controlling deep field mutations via setters/collections |

### Java Memory Model: Safe Publication Is Not Immutability

If thread A finishes constructing an object and puts it into a concurrent cache, and thread B fetches it via `get`, the container's synchronization **safely publishes the constructed state** within its contract. However:

- If A mutates a `List` after `put`, A and B suffer **data races** without extra synchronization.
- Marking a reference `volatile` helps visibility for that reference and related edges; it **does not freeze** mutable inner fields.
- Wrapping with `Collections.synchronizedList` synchronizes individual list calls without creating a multi-field or whole-graph consistent snapshot.
- Even a thread-safe class **intentionally permits mutations**; if those mutations let one request's data bleed into another request, **ownership** is still broken.

Therefore, when caching shared values, the clearest approach is **inserting an immutable snapshot** and replacing the whole snapshot whenever source data changes.

## 6. Deep Immutability Differs from “No Setters”

Consider:

```java
record ProductView(String sku, List<String> tags) {}

List<String> mutable = new ArrayList<>(List.of("featured"));
ProductView view = new ProductView("SKU-42", mutable);
mutable.add("vip-only");       // view.tags() changes too
view.tags().clear();           // caller can still mutate inner data
```

The record prevents reassigning `view.tags`, yet this record **is not deeply immutable**.

### 6.1. Patterns That Look Safe but Still Leak Aliases

```java
List<String> src = new ArrayList<>(List.of("new"));

List<String> a = java.util.Collections.unmodifiableList(src);
src.add("changed");             // a also sees "changed"

List<String> b = new ArrayList<>(src);
// b is a copied collection, yet callers can still call b.add("request-only").

List<String> c = List.copyOf(src);
// Rejects add/remove via c; String elements are immutable, so this works.
```

**Distinctions:**

- `Collections.unmodifiableList(src)` is a **read-only view** wrapping `src`, not a copy. Anyone holding `src` can mutate it and mutate the view.
- `new ArrayList<>(src)` is a **shallow copy**: it detaches list structure, while elements can still be shared mutable objects.
- `List.copyOf(src)` builds an **unmodifiable** collection snapshot isolated from structural changes to `src`. Yet it **does not deep-copy elements**.
- `List.copyOf` and `Map.copyOf` forbid nulls per contract; handle null source data accordingly.

### 6.2. Shallow Copy Fails If Elements Remain Mutable

```java
class MutableLine {
    String sku;
    int quantity;
}

List<MutableLine> sourceLines = /* loaded from source */;
List<MutableLine> copy = List.copyOf(sourceLines);

// Cannot call copy.add(...), yet you can still do:
copy.get(0).quantity = 999;
```

Because `sourceLines` and `copy` point to the same `MutableLine` objects, mutating an element affects both. Content immutability requires converting every element into an **immutable value object** or deep-copying all mutable components.

## 7. Preferred Approach: Immutable Snapshots for Caching

Designing cached values as **immutable snapshots** eliminates per-hit copying and clarifies ownership.

Java example:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record PriceTier(String code, BigDecimal amountVnd) {}

record ProductSnapshot(
    String sku,
    BigDecimal priceVnd,
    long dataRevision,
    List<PriceTier> tiers,
    Map<String, String> labels
) {
    ProductSnapshot {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(priceVnd);
        tiers = List.copyOf(tiers);
        labels = Map.copyOf(labels);
    }
}
```

**Why does this pattern work well?**

- Record fields cannot be reassigned via setters.
- `String` and `BigDecimal` are immutable under normal API usage.
- `PriceTier` itself contains only `String` and `BigDecimal`.
- `List.copyOf` and `Map.copyOf` block caller structural mutations and decouple from source collection mutations post-construction.
- All elements/values in both collections are restricted to immutable types, leaving **no deep mutation path**.
- `dataRevision` ties the snapshot to a source version; it **does not replace** invalidation or stale-fill prevention.

**Precondition:** `PriceTier` and all nested types must remain truly immutable. If a future change adds `List<MutableRule>` to `PriceTier`, re-audit the entire graph. Safety comes from graph properties, not the `record` keyword alone.

### 7.1. Map Entities into Snapshots; Never Cache Live Entities

Suppose a repository returns an entity with mutable collections:

```java
ProductSnapshot toSnapshot(ProductEntity entity) {
    List<PriceTier> tiers = entity.getTiers().stream()
        .map(t -> new PriceTier(t.getCode(), t.getAmountVnd()))
        .toList();

    return new ProductSnapshot(
        entity.getSku(),
        entity.getPriceVnd(),
        entity.getRevision(),
        tiers,
        Map.copyOf(entity.getLabels())
    );
}
```

Here `ProductEntity`, `getTiers()`, and getters are assumed domain APIs. The `tiers` list holds **newly constructed records**, never retaining mutable `PriceTierEntity` instances from a persistence context. `labels` maps `String` to `String`, so shallow map copying suffices.

**Timing note:** perform this mapping while the entity still resides inside a valid transaction/persistence context if lazy associations must be loaded. Afterward, the cached snapshot has zero ties to Hibernate session lifecycles.

## 8. Tricky Types: Arrays, ByteBuffers, Dates, and Stateful Objects

These types need extra care:

| Type | Risk | Reference Protection |
| --- | --- | --- |
| `byte[]`, `int[]` | Exposed arrays can be mutated; source array is also an alias | `clone()` or `Arrays.copyOf` on both input and output |
| `java.util.Date` | `setTime` mutates state | Prefer `Instant`, or `new Date(date.getTime())` on both sides |
| `ByteBuffer` | Read-only views can still share backing memory if writer retains it | Copy bytes for independent ownership; expose read-only views only when no writer remains |
| `Map<String, Object>` | Values may be maps, lists, arrays, or mutable DTOs | Define concrete value schemas and validated deep copies |
| `JsonNode` (`ObjectNode`/`ArrayNode`) | Exposes add/remove field/element methods | Convert to immutable DTOs or snapshot/deep-copy |
| Entity/ORM proxy | Lazy loading, dirty checking, session lifecycle | Map into immutable DTO after loading from source |
| `AtomicReference<T>` | Pointer can be swapped | Do not expose mutable holders in read-only APIs without explicit contracts |

### 8.1. Records Holding Arrays Must Copy Both Ways

```java
import java.util.Objects;

record BinarySnapshot(String id, byte[] content) {
    BinarySnapshot {
        Objects.requireNonNull(id);
        content = content == null ? null : content.clone();
    }

    @Override
    public byte[] content() {
        return content == null ? null : content.clone();
    }
}
```

Explanation:

1. In the compact constructor, `content.clone()` copies the input array; later mutations to the caller's source array leave the snapshot intact.
2. The `content()` accessor returns a fresh copy; mutating the returned array leaves the record's internal field intact.
3. Copying **only on construction** while returning the raw array still leaks a mutable reference.
4. Copying **only on access** while keeping the input array still allows the original writer to corrupt the snapshot.

The cost is `O(n)` byte allocation and copying on every accessor call. For huge payloads or ultra-high hit rates, consider alternative representations, exclusively owned byte wrappers, bounded streaming/read-only views, or specialized APIs; **never optimize performance by accidentally returning a mutable backing array**.

## 9. When Immutable Values Are Impossible: Two-Way Defensive Copying

Some libraries require mutable DTOs, or consumers must modify data locally. Use this discipline:

**Copy-on-write into cache:** on every load/`put`, store a copy **detached** from any object the loader still holds.

**Copy-on-read from cache:** on every `get`, return a **detached** copy so callers can mutate freely without affecting the cached entry.

```mermaid
flowchart LR
    A["Mutable DTO from repository"] --> B["Deep-copy at put boundary"]
    B --> C["Internal copy owned solely by cache"]
    C --> D["Deep-copy at get boundary"]
    D --> E["Caller's private mutable DTO"]
    E --> F["Caller mutates freely"]
    F -. "No effect" .-> C
```

### 9.1. Ownership Pseudocode

```text
writeCache(key, sourceDto):
    ownedSnapshot = deepCopyByKnownSchema(sourceDto)
    cache.put(key, ownedSnapshot)

readCache(key):
    cached = cache.getIfPresent(key)
    if cached == null:
        return MISS
    return deepCopyByKnownSchema(cached)
```

**Never assume** a `clone()` method deep-copies an entire graph. In Java, `Object.clone()` and naive copy constructors often perform shallow copies, leaving nested objects aliased.

Write schema-aware copy routines or use serializers/deserializers tested for correctness. Serialization-based cloning works in some cases, yet adds CPU cost, allocations, schema compatibility concerns, and failures on non-serializable types. Never treat blind serialization as a comprehensive security boundary.

### 9.2. When to Use Immutable Snapshots vs. Copying

| Need | Usually Best Option | Trade-off |
| --- | --- | --- |
| Thousands of hits/sec, mostly read-only | **Immutable snapshot** | Requires designing immutable object graphs |
| External API demands mutable objects | **Copy-on-read** at API boundary | Allocation and CPU cost on every hit |
| Loader keeps mutable source/entity | **Copy-on-write** or snapshot mapping | Cost paid once on load, usually less than per-hit |
| Deep nested graph with cycles | Explicit schema-driven mapper/deep-copy | Harder to verify; needs alias tests |
| Very large payload | Partial-read API or owned byte representation | Complexity; measure memory/latency |
| Callers genuinely update shared state | Explicit synchronization/ownership or atomic replacement | No longer a standard read-only cache |

A high-leverage pattern is **copying once on load into an immutable snapshot and safely sharing reads many times**. Materialize mutable DTOs only at boundaries where mutation is genuinely required.

## 10. Cache Keys Must Also Be Stable: Never Store Mutable Keys

Values are not the only hazard. A **cache key** whose `equals`/`hashCode` depends on mutable fields breaks lookups.

```java
import java.util.Objects;

class MutableProductKey {
    String tenant;
    String sku;

    MutableProductKey(String tenant, String sku) {
        this.tenant = tenant;
        this.sku = sku;
    }

    @Override public boolean equals(Object other) {
        if (!(other instanceof MutableProductKey k)) return false;
        return Objects.equals(tenant, k.tenant)
            && Objects.equals(sku, k.sku);
    }

    @Override public int hashCode() {
        return Objects.hash(tenant, sku);
    }
}
```

If a `MutableProductKey` is inserted into a hash-based cache and then `tenant` or `sku` is mutated, its bucket hash and equality no longer match where it lives; lookups, invalidations, and stats fail unpredictably. In multi-tenant systems, broken keys risk **cross-tenant context leaks**.

Prefer immutable keys:

```java
record ProductKey(String tenantId, String sku, String locale) {}

ProductKey key = new ProductKey("tenant-A", "SKU-42", "vi-VN");
```

`String` components are immutable, keeping hash and equality stable. If a key record contains a `List`, array, or mutable DTO, add defensive copies and value-based equality; the `record` keyword alone does not give arrays value equality or immutability.

**Rule:** keys must capture every parameter that changes cached output (tenant, permissions when needed, locale, currency, version) and never mutate after becoming a key.

## 11. Updating Cache via Copy-on-Write Instead of In-Place Mutation

When a product price moves from revision 41 to 42, avoid:

```text
cached.price = newPrice
cached.revision = 42
cached.tags.add("updated")
```

These lines expose intermediate states and violate ownership contracts. Build a **complete new snapshot** and swap the entry reference atomically in one cache operation.

```java
record OfferSnapshot(long revision, java.math.BigDecimal priceVnd) {}

Cache<String, OfferSnapshot> offers = Caffeine.newBuilder()
    .maximumSize(5_000)
    .build();

OfferSnapshot incoming =
    new OfferSnapshot(42L, new java.math.BigDecimal("1690000"));

offers.asMap().compute("SKU-42", (key, current) -> {
    if (current != null && current.revision() > incoming.revision()) {
        return current;  // Never replace newer revision with an older one.
    }
    return incoming;      // Swap the entire immutable object.
});
```

A reader already holding revision 41 keeps using that object **as an intact, isolated snapshot**, while new readers get revision 42. No thread ever sees “new price + old revision” from sequential field mutations on one object.

**Limitations of `compute` here:**

- It coordinates entry replacement **per key in one JVM**, without turning DB + cache updates into a single transaction.
- When `current == null` after invalidation, a late loader can still insert revision 41. Enforce generation/`floorRevision`/fencing if contracts prohibit **stale fills**.
- `compute` cannot protect mutable objects that already escaped earlier.
- Avoid long I/O or heavy work inside `compute` callbacks without analyzing cache contention.

### Alongside Copy-on-Write, Prefer Post-Commit Invalidation

In cache-aside:

```text
1. Database transaction UPDATEs Product, COMMITs revision 42.
2. Emit controlled invalidation/version update after commit.
3. Subsequent read builds a fresh ProductSnapshot.
4. Publish only if version/generation remains valid.
```

Using immutable values **does not replace** TTL, invalidation, or multi-replica consistency. Immutability stops **alias mutations**; versioning and commit ordering protect **source freshness**.

## 12. Caffeine: Cache-by-Reference Characteristics to Remember

With in-JVM Caffeine:

```java
Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(java.time.Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductSnapshot snapshot = loadDetachedSnapshot("SKU-42");
products.put("SKU-42", snapshot);

ProductSnapshot first = products.getIfPresent("SKU-42");
ProductSnapshot second = products.getIfPresent("SKU-42");

// In a local cache while entry is unchanged, usually the exact same object:
System.out.println(first == second); // true
```

`loadDetachedSnapshot` is an assumed method returning a mapped, verified immutable snapshot. `first == second` illustrates **value identity** preserved in a local cache while the entry stays unreplaced/unevicted—not a guarantee across all backends or cache adapters.

### 12.1. `maximumSize` and `maximumWeight` Do Not Cure Aliasing

- `maximumSize` caps entry count.
- `maximumWeight` pairs with `weigher` to estimate entry weights during cache-managed writes/updates.
- TTL/expiry caps lifetime per policy.
- `recordStats` reports useful hit/miss/load/eviction counters.

**Nothing detects** callers mutating an inner `ArrayList` behind the cache's back. If mutable values grow silently without going through entry updates, size/weight assumptions break down.

### 12.2. `LoadingCache` Does Not Make Results Immutable Automatically

```java
import com.github.benmanes.caffeine.cache.LoadingCache;

// Illustrated inside a class defining loadDetachedSnapshot:
// Loader must return a snapshot detached from live entities.
LoadingCache<String, ProductSnapshot> products =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .build(this::loadDetachedSnapshot);

ProductSnapshot view = products.get("SKU-42");
```

Caffeine synchronizes same-key loads per its API contract, yet if the loader returns a mutable object, callers can still retain and mutate it. **Single-flight handles duplicate loads, not aliasing.**

## 13. Spring Cache: Watch `@Cacheable` Return Types

A Spring service returning an entity directly:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductEntity findProduct(String sku) {
    return repository.findBySku(sku);
}
```

When backed by Caffeine, that mutable `ProductEntity` reference is shared across calls. Another service calling `findProduct(sku).setPrice(...)` mutates the cached object **without touching the database**, blurring transaction and cache state.

Separate entities from cached DTOs:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class ProductReadService {
    private final ProductRepository repository;
    private final ProductMapper mapper;

    ProductReadService(ProductRepository repository, ProductMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Cacheable(cacheNames = "productSnapshots", key = "#sku")
    public ProductSnapshot findSnapshot(String sku) {
        ProductEntity entity = repository.findBySku(sku);
        return mapper.toImmutableSnapshot(entity);
    }
}
```

`ProductRepository`, `ProductMapper`, `ProductEntity`, and `ProductSnapshot` are assumed application types; reading and mapping lazy associations must happen inside an appropriate persistence boundary.

### 13.1. Common Annotation Misconceptions

1. `@Cacheable` wires cache read/write per provider; **it does not clone values on every hit**.
2. `@CachePut` stores the returned object directly; if mutable, aliasing occurs post-call.
3. `@CacheEvict` removes entries by key/region; **it cannot stop callers from mutating objects already obtained** beforehand.
4. `@Cacheable(sync = true)` synchronizes concurrent same-key loads when supported; it does not make an object holding an `ArrayList` thread-safe or immutable.
5. Calling `this.findSnapshot(sku)` within the same bean in default Spring proxy mode bypasses the cache interceptor.
6. With Redis, deserialization creates a new instance per read, giving different reference semantics than Caffeine. **Never rely on a single provider's behavior** when switching cache managers or adding L1 is possible.

If an API layer needs a mutable presentation DTO, map **from the immutable snapshot to a fresh response DTO** after cache retrieval. That protects the cached snapshot even when responses are edited further.

## 14. Why Never Cache Live JPA/Hibernate Entities?

An entity is far more than plain data. It can:

- Have mutable setters and mutable association collections;
- Remain bound to a persistence context and dirty checking;
- Hold proxies or lazy associations requiring a live session/transaction;
- Contain framework-managed state unsafe for cross-thread sharing;
- Exhibit `equals/hashCode` semantics that shift across ID generation;
- Reference related entities susceptible to deep mutation.

Example:

```text
Transaction A:
    entity = repository.findById(42)
    cache.put(42, entity)       // object still participates in domain/persistence lifecycle
    entity.setStatus("PENDING")

Request B:
    cached = cache.getIfPresent(42)
    sees status PENDING even without an explicit commit.
```

That directly leaks uncommitted state across shared heap. While managed by a persistence context, mutations can also trigger unexpected dirty writes or lazy-initialization failures outside a session.

**Right approach:** load the entity inside a proper transaction boundary, map it to an immutable DTO/value object, and cache only the snapshot. On source commits, use invalidation or versioned snapshot updates.

**Do not confuse:** Hibernate's first-level cache (persistence context) and ORM second-level cache have dedicated contracts; they do not make manually putting Java entities into Caffeine safe.

## 15. Caffeine L1 and Redis L2: Different Reference Semantics

In a multi-tier setup:

```mermaid
flowchart LR
    A["App A"] --> L1A["Caffeine L1 A: Java reference"]
    B["App B"] --> L1B["Caffeine L1 B: Java reference"]
    L1A --> R["Redis L2: serialized data"]
    L1B --> R
    R --> DB["Database"]
```

**Redis stores a serialized representation**, not a live Java object on App A's heap. When App A reads Redis and deserializes, it constructs a separate Java object. Thus mutating a DTO in App A **does not directly alter Redis bytes**.

However:

- If App A puts that deserialized object into Caffeine L1 and returns the same reference to callers, **L1 aliasing bugs still happen**.
- If the app later writes the mutated object back into Redis, corruption propagates to L2.
- Deserializers **do not automatically produce immutable graphs**; a deserialized `ArrayList` is still mutable.
- When App B reads Redis, it gets a distinct object from App A, so local mutations can make **two replicas return diverging data** despite reading the exact same version.
- This cache-by-reference vs. copy-by-value difference means the exact same `@Cacheable` test can pass on Redis yet fail on Caffeine.

### 15.1. Contracts Must Be Provider-Independent

Never rely on “Redis deserializes so we get a fresh copy” to justify mutating cached objects. Adding Caffeine L1 later breaks that assumption immediately. **Design APIs to return immutable snapshots or copy at caller boundaries**, regardless of current backend.

### 15.2. Invalidation Does Not Recall Already-Issued Objects

Even after `cache.invalidate(K)`, requests already holding reference `P` can still mutate `P` in memory. Invalidation drops **the cache mapping**, never “recalling” issued Java references. Protecting ownership upfront with snapshots remains essential.

## 16. Race Conditions: Mutation and Version Updates Are Distinct Problems

Suppose the cache holds `revision=41` while a writer commits `revision=42`.

```mermaid
sequenceDiagram
    participant A as Request A
    participant C as Caffeine L1
    participant W as Writer
    participant DB as Database
    participant B as Request B
    A->>C: GET K => reference P (revision 41)
    A->>A: P.tags.add("temporary")
    B->>C: GET K
    C-->>B: P already mutated by A even though revision is still 41
    W->>DB: COMMIT revision 42
    W->>C: INVALIDATE K
    Note over C: Old entry removed, yet A/B still hold P
```

There are **two problem classes**:

1. **Aliasing/mutation:** revision 41 gets mutated illegally while still labeled revision 41.
2. **Freshness/invalidation:** revision 41 becomes stale after commit 42; an old loader could even re-insert revision 41 post-invalidation.

Immutable snapshots solve (1). Version/generation fences, post-commit invalidation, and reload rules solve (2). Keeping a mutable DTO and bumping its revision on edit still lets any caller corrupt versions in cache; **cached values must never permit mutating their own revision**.

### 16.1. `volatile` or `synchronized` Alone Is Insufficient

Suppose a value's fields are `volatile` and all mutations are synchronized. You avoid JVM-level **data races**, yet you still fail to stop one request from attaching request-specific attributes that leak to other requests.

**Thread safety** and **logical ownership** are distinct. When the goal is a shared read snapshot, **forbidding mutation** is far simpler than allowing mutation and locking every access.

## 17. Testing to Catch Aliasing Bugs Before Production

The tests below assume `ProductSnapshot` and `BinarySnapshot` from Sections 7–8, using JUnit 5 and matching AssertJ/JUnit assertions.

### 17.1. Mutating the Source List Does Not Leak into the Snapshot

```java
@Test
void sourceListMutationDoesNotEscapeIntoSnapshot() {
    List<PriceTier> tiers = new ArrayList<>();
    tiers.add(new PriceTier("base", new BigDecimal("1590000")));

    ProductSnapshot snapshot = new ProductSnapshot(
        "SKU-42",
        new BigDecimal("1590000"),
        41,
        tiers,
        Map.of("locale", "vi-VN")
    );

    tiers.clear();  // Mutate source collection after creating snapshot.

    assertEquals(1, snapshot.tiers().size());
    assertThrows(UnsupportedOperationException.class,
        () -> snapshot.tiers().clear());
}
```

### 17.2. Arrays Must Be Copied on Both Input and Output

```java
@Test
void binaryArrayIsDefensivelyCopiedBothWays() {
    byte[] source = {1, 2, 3};
    BinarySnapshot snapshot = new BinarySnapshot("img-42", source);

    source[0] = 99;                // Mutate input array.
    byte[] exposed = snapshot.content();
    exposed[1] = 88;               // Mutate array returned by getter.

    assertEquals(1, snapshot.content()[0]);
    assertEquals(2, snapshot.content()[1]);
}
```

### 17.3. Cached Values Expose No Mutation Paths via Getters

```text
1. Insert ProductSnapshot into Caffeine.
2. Two concurrent requests retrieve the same entry.
3. Attempt to invoke collection/nested-value mutating APIs from request A.
4. Assert snapshot contents cannot be modified.
5. Assert request B always sees data matching the exact revision and schema.
```

You do not need to assert `== false` across two reads; **sharing the same reference to an immutable object is desirable**. The true test is that **nothing can mutate contents through the returned reference**, including nested layers.

### 17.4. Concurrent Load, Invalidation, and Replacement

```text
Cache currently holds snapshot revision 41.
R1 fetches snapshot 41 and retains its reference.
Writer commits revision 42 and invalidates.
R2 loads and puts snapshot 42 under version guard.

Assert:
  R1 still holds a complete, unmutated snapshot 41;
  R2 receives snapshot 42;
  No entry mixes fields from 41 and 42;
  A late loader for revision 41 cannot overwrite 42 when fenced.
```

### 17.5. Swapping Cache Backends

Run a behavioral test suite against both **Caffeine** and, if in your architecture, **Redis**:

- `@Cacheable` methods return identical immutable contents per key;
- Callers cannot mutate nested collections;
- No data leaks across tenants/locales;
- Serializers read/write schemas and versions cleanly;
- Refresh/invalidation paths produce new snapshots;
- Cache errors are never swallowed to return mutated state as source truth.

The goal is not forcing identical Java object identity across backends, but preserving **an identical correctness contract from the caller's viewpoint**.

## 18. Trade-offs in Performance, Allocation, and Memory

Within DATA_CACHING, solutions must balance **reference safety** against **load/latency reduction**.

| Approach | CPU per Miss/Put | CPU per Hit/Get | Allocation/GC | Mutation Risk |
| --- | --- | --- | --- | --- |
| Cache mutable object, return alias | Low | Low | Initially low | **High**, hard to contain |
| Deep-copy on `put`, alias on `get` | Medium–high | Low | Extra on load | Readers can still mutate |
| Store mutable in cache, deep-copy on `get` | Low on load | **Potentially high** | Extra on every hit | Loader still retains alias unless copied on put |
| Deep-copy on both `put` and `get` | Higher | Higher | Heavy allocations | Safe if deep-copy covers entire graph |
| Immutable snapshot, copied at creation | Moderate | **Low** | Paid mainly on load/replace | **Low** if graph is genuinely immutable |
| Immutable snapshot + map to mutable DTO only where needed | Moderate | High only at boundaries needing copies | Tunable per endpoint | Clear ownership, minimal wasted copying |

**There are no fixed performance numbers**: actual cost depends on graph size, serializers, hit count, miss ratio, contention, and JVM GC. A 5-field immutable snapshot is tiny; cloning a 20 MB object graph on every hit wipes out most cache benefits.

### 18.1. Simple Cost Model

Suppose an entry is loaded once and read 1,000 times during its lifetime:

```text
Copy-on-put, immutable snapshot:
  ~ 1 mapping/copy on load, then safe shared reads

Copy-on-get:
  ~ 1,000 copies on hit (plus possibly 1 copy on put)
```

This merely **counts hypothetical copies**, not CPU benchmarks. For low-hit workloads or tiny objects, the difference may be negligible. For high-hit caches, immutable snapshots offer strong allocation advantages.

### 18.2. Measure with JMH and Observe Heap/GC

When micro-optimizing copy costs:

- Use **JMH** to benchmark snapshot mapping, deep-copying, and read paths; avoid naive manual loops distorted by JIT optimizations.
- Use a profiler to track allocation rate, retained heap, GC overhead, and per-hit object creation.
- Test p95/p99 under real concurrency and representative payload sizes, not a single `System.nanoTime` measurement.
- Check `maximumSize/maximumWeight`, payload sizes, evictions, and memory pressure after warming data.
- Monitor Redis deserialization cost when using L2; copy-by-value over the network behaves very differently from L1.

**Never remove essential defensive copies just because a microbenchmark runs a few microseconds faster** when the consequence is serving wrong prices/permissions or leaking another request's state.

## 19. Observing Mutation Bugs in Operations

Hit/miss/load/eviction stats usually **fail to detect in-place object mutations**. Add targeted checks:

| Signal / Suggested Metric | What It Detects |
| --- | --- |
| `cache_value_revision_mismatch_total` | Cached value differs from source or expected revision |
| `cache_value_checksum_mismatch_total` | Snapshot meant to be immutable changed checksum in verification sampling |
| `cache_cross_tenant_mismatch_total` | Cache key/value belongs to wrong tenant or data scope |
| `cache_entry_estimated_bytes` / retained heap | Unexpected payload/memory growth outside weight policy |
| `cache_hit_rate`, `load_duration_ms`, `evictions` | Effectiveness and overhead of copy/snapshot strategy |
| `jvm_allocation_rate` / `gc_pause_p99` | Whether hit-path deep-copying drives up allocations |
| `cache_stale_fill_rejected_total` | Stale-revision loaders blocked by version fences |
| `cache_snapshot_build_failures_total` | Entity-mapping/serialization/nested-null errors during snapshot build |

These metric names are **implementation suggestions**, not built-in Caffeine/Spring Cache metrics. Never attach specific cache keys, user IDs, or sensitive payloads as metric labels due to cardinality and security risks.

A useful test/staging diagnostic records a snapshot's checksum upon creation and periodically verifies whether the **same object** still yields the identical checksum. In production, doing this broadly adds overhead and can mask root causes if used instead of immutability; treat it as a **diagnostic probe**, not the primary guarantee.

## 20. Rules for Choosing a Solution

| If... | Then... | Avoid... |
| --- | --- | --- |
| Cache serves concurrent requests/threads per key | Store immutable snapshots and share safely | Returning objects with setters callers can mutate |
| Loader receives JPA entities | Map into immutable/detached DTOs | Putting live entities straight into cache |
| Values hold nested collections | Copy collections and convert elements to immutable values | Wrapping a mutable source with `unmodifiableList` |
| Values hold `byte[]` / `Date` | Defensive-copy at every ownership boundary or switch to immutable types | Handing callers raw mutable backing structures |
| Need per-request response customization | Copy/map from snapshot into a separate response DTO | Mutating request fields onto a shared cached object |
| Source value changes | Build a new revision snapshot and replace/invalidate per contract | Mutating multiple fields in-place without versioning |
| Key depends on tenant/locale | Use immutable keys capturing all context dimensions | Mutable keys or omitting context |
| Using Caffeine L1 + Redis L2 | Enforce immutability at the application contract | Relying on Redis deserialization to mask L1 bugs |
| Need to reduce copy cost | Profile with JMH/GC and trim redundant copies | Dropping ownership safety for faster hits |

## 21. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| “Caffeine is thread-safe, so all values are thread-safe.” | Caffeine protects the cache structure; values inside need their own safety design. |
| “Using `record` prevents data mutation.” | Records only prevent field reassignment; nested `List/Map/array` fields remain mutable. |
| “`Collections.unmodifiableList` is a snapshot.” | It can be a live view over a still-mutable source list. |
| “`List.copyOf` deep-copies all elements.” | It does not clone mutable objects inside the collection. |
| “Copying only on `put` is enough.” | Callers can still mutate values after `get` if the cache retains mutable objects. |
| “Copying only on `get` is enough.” | Loaders can still mutate source objects after `put` if aliases remain. |
| “TTL/invalidation protects against reference mutations.” | Object contents can change silently without any cache update command. |
| “`volatile` protects multi-field object edits.” | It neither creates atomic multi-field snapshots nor enforces ownership. |
| “Redis returns fresh copies, so `@Cacheable` is always safe.” | Caffeine L1 shares Java references; deserialized DTOs can still be mutable. |
| “`asMap().compute` makes everything on the object atomic.” | `compute` protects swapping the mapping, not mutations through existing aliases. |
| “A JPA entity from a repository is a plain DTO.” | Entities have persistence lifecycles, dirty tracking, and proxies/associations. |
| “High hit rate means accurate data.” | A cache can hit fast on an object corrupted by a caller. |

## 22. Self-Check

**Q1.** A `record Product(List<String> tags)` is constructed from an `ArrayList` and put into Caffeine. Is the record deeply immutable? What mutation paths remain?

**Q2.** Why is `Collections.unmodifiableList(source)` insufficient if the loader still holds `source`?

**Q3.** Does `List.copyOf(List<MutableLine>)` make each `MutableLine` immutable? How should the design change?

**Q4.** A record holding `byte[] content` calls `clone()` in its constructor yet returns the raw field from its accessor. What can a caller do?

**Q5.** A caller calls `cache.getIfPresent(K)` and mutates `price` on a mutable object. Why do other requests see the new price even with no `cache.put`?

**Q6.** Why can a cache key with a mutable field used in `hashCode` break lookups and invalidation?

**Q7.** Can we fix data races with `synchronized` and let request A attach request-specific tags onto a shared cached object? Why or why not?

**Q8.** When updating a product from revision 41 to 42, why is constructing a new snapshot and swapping the entry easier to reason about than mutating three fields on the old object?

**Q9.** Redis L2 returns a freshly deserialized DTO, and App A stores it in Caffeine L1. A caller on App A mutates a list inside that DTO. Is Caffeine safe?

**Q10.** If `maximumWeight` is computed on `put` yet a mutable list inside the value later grows 100x, what happens to memory-budget assumptions?

**Q11.** When placing Spring `@Cacheable` on a method returning a JPA entity, what risks arise if the backend is Caffeine?

**Q12.** A system adopts immutable snapshots, yet an old loader can still publish revision 41 after revision 42 was invalidated. Do immutable snapshots solve every freshness issue?

### Suggested Answers

1. **No.** Callers can mutate `tags` via the getter or via the original `ArrayList` if still referenced.
2. Views only block mutations through the view; mutating `source` mutates the view's contents.
3. **No.** List copying is shallow with respect to elements; map elements to immutable value types or deep-copy the graph properly.
4. Callers can mutate the array returned by the getter, directly altering cache contents. Copy on return too.
5. The cache stores a reference to the same object; mutating it affects every alias.
6. Hash/equality change post-insertion, breaking bucket lookup and making entries hard to invalidate.
7. **Insufficient.** Synchronization avoids data races, yet A's tags still leak to B; that is an ownership violation.
8. Replacement ensures readers see a complete snapshot rather than mixed old/new fields, and supports revision checks against stale overwrites.
9. **No.** Once in L1, the DTO is a shared Java reference within that instance; enforce immutability or boundary copies.
10. Recorded cache weight diverges from actual heap, exceeding expected memory without eviction tracking deep changes.
11. Mutable entities, lazy proxies, dirty checking, session lifecycles, and uncommitted state leaks; map entities into immutable DTOs.
12. **No.** Snapshots protect against alias mutations; invalidation and version/generation fences are still needed to block stale fills.

## 23. Production Readiness Checklist

- [ ] Cache keys are built from **immutable, properly scoped** components (tenant, locale, permissions, version).
- [ ] Cache values enforce an explicit ownership contract: **immutable snapshots** or verified **two-way copying**.
- [ ] Live JPA entities/ORM proxies bound to a persistence context are never cached directly.
- [ ] Nested collections hold immutable elements; shallow copies are never mistaken for deep copies.
- [ ] `byte[]`, `Date`, and mutable buffers are defensively copied at necessary ownership boundaries.
- [ ] Request-specific/response DTOs never mutate objects returned from cache.
- [ ] Updates construct new snapshots instead of mutating multiple fields of shared entries in-place.
- [ ] Tests cover post-`put` mutation, post-`get` mutation, nested collections, and arrays.
- [ ] Concurrency, invalidation/revisions, and late loaders are tested independently alongside aliasing.
- [ ] Contracts do not silently depend on whether the current backend is Redis or Caffeine.
- [ ] Allocation/GC and memory impact were measured after introducing copies/snapshots.
- [ ] TTL, eviction, invalidation, and versioning remain configured independently to guard freshness.

**Conclusion:** In **DATA_CACHING**, in-JVM caching is fast because it can immediately return a **reference to an already-stored object**. Yet that exact advantage turns into a bug whenever the object or any nested part remains mutable through another alias. **Converting data to immutable snapshots on load, never exposing mutable backing references, using stable keys, and swapping whole snapshots on updates** is usually the cleanest way to preserve accuracy while minimizing per-hit allocations. Only when memory ownership and version consistency are controlled separately can Caffeine and Spring Cache truly cut latency and source load without sacrificing correctness.
