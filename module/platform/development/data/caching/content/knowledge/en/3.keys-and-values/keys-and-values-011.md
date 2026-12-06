# Avoiding Mutable Objects After Caching

## 1. Objectives and Real-World Problem

In the **Keys and Values** chapter of the **DATA_CACHING** module, cache design does not stop at finding the right key. The **value** placed in a cache must also keep stable meaning throughout its reuse lifetime. If an object is modified after being cached, another request can receive data that the source of truth never confirmed.

Consider an API returning a product's tag list. One flow loads the list from the database, puts it into Caffeine, and returns it to the client. To customize the response, other code appends `"Gợi ý"` to the list retrieved from the cache. Because that list is the exact same object sitting in the cache, every subsequent request sees the added tag even though the database never changed. This is a **shared-reference and unintended-mutation bug**, not a valid cache update mechanism.

By the end of this lesson, you will be able to:

1. Explain the difference between **values stored by reference** and **values serialized as copies**.
2. Recognize mutation paths: mutating before/after `put`, mutating `get` results, mutating nested elements, and mutating **keys** with mutable fields.
3. Design **immutable snapshots**, apply defensive copies in the right places, and avoid misconceptions around `record`, `final`, `List.copyOf`, or unmodifiable views.
4. Apply these principles properly with **Caffeine**, **Redis**, **Spring Cache**, and ORM entities.
5. Verify correctness via concurrency tests, aliasing checks, source-of-truth updates, and operational metrics.

The overarching goal of DATA_CACHING is reducing latency and origin load **while controlling correctness, freshness, and capacity**. A fast cache hit returning data arbitrarily mutated by another request is a correctness failure.

## 2. Root Cause: Caches May Hold the Same Reference Code Uses

With an in-process cache like Caffeine, the cached entry typically holds a **reference to the same Java object** rather than automatically deep-copying the object graph.

~~~mermaid
flowchart LR
    W["Loader thread"] -->|"put(key, value)"| E["Entry in Caffeine"]
    E -->|"holds reference"| O["Single MutableProductDto in heap"]
    A["Request A"] -->|"get(key): same reference"| O
    B["Request B"] -->|"get(key): same reference"| O
    T["Background task still holding value"] -->|"mutates property"| O
~~~

Direct Java illustration:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.ArrayList;
import java.util.List;

Cache<String, List<String>> cache = Caffeine.newBuilder()
    .maximumSize(100)
    .build();

List<String> source = new ArrayList<>(List.of("new", "sale"));
cache.put("product:123:tags", source);

source.add("internal"); // Mutates the exact object held by the cache.

List<String> firstHit = cache.getIfPresent("product:123:tags");
// firstHit contains ["new", "sale", "internal"].
firstHit.clear();        // Caller receiving data can also mutate the cache.

List<String> secondHit = cache.getIfPresent("product:123:tags");
// secondHit is now an empty list.
~~~

**No new `cache.put` occurred** after those edits. That is the danger: cached values silently changed through **aliasing** (multiple variables pointing to the same data), leaving cache write logs, TTLs, and invalidation events blind to the corruption.

A mutable object can change through setters, collection `add/remove/clear`, array element writes, nested field edits, or indirectly via libraries receiving a reference. Developers do not need to write an explicit "update cache" for this bug to strike.

### Common Consequences

| Symptom | Cause | Impact |
| --- | --- | --- |
| Request B sees edits Request A made to its response | Two requests share one mutable object | Cross-request state leakage; potential data leak if responses personalize |
| Value changes before TTL expires | Other code mutates a shared reference | Impossible to reason about freshness from `put` time |
| Cache holds half-updated object state | Multiple threads mutate separate fields | Can serve inconsistent field combinations or throw runtime errors |
| L1 Caffeine diverges from L2 Redis | L1 object mutated in place | Two tiers hold different data under the same key |
| Valid cache hit differs from database | Mutable object edited outside business flow | High hit ratio masks correctness bugs |

**Distinguish two concepts:** *stale data* is a previously valid snapshot that has not caught up with the source of truth; *unintentionally mutated data* may never have existed as a valid state at the source. Short TTLs bound stale lifetimes, yet never make shared-reference mutation valid.

## 3. Paths That Mutate Values After Caching

### 3.1. Retaining a Reference From Before `put`

~~~java
List<String> tags = new ArrayList<>(List.of("public"));
cache.put("tags:123", tags);

// Another task still holds the tags variable:
tags.add("temporary");
~~~

The cached object changes even when the mutating code has no access to the cache instance. Therefore, "merely forbidding callers from mutating `get` results" is insufficient: you must **sever links to source data upon insertion**.

### 3.2. Mutating Results of `get` or `@Cacheable`

~~~java
List<String> cachedTags = cache.getIfPresent("tags:123");
cachedTags.add("selected-for-this-request");
~~~

If a controller adds a user-specific field onto an object fetched from the cache, the next request can see the previous user's data. The risk grows when keys do not partition by tenant, user, permissions, or response-affecting conditions.

API boundary principle: **cached values are read-only data**. If a response needs request-specific fields, construct a **new response object** from the snapshot instead of mutating the snapshot.

### 3.3. Mutating Nested Objects When the Outer Collection Is Locked

~~~java
class MutableTag {
    String label;
    MutableTag(String label) { this.label = label; }
    void rename(String newLabel) { this.label = newLabel; }
}

List<MutableTag> raw = new ArrayList<>();
raw.add(new MutableTag("public"));

List<MutableTag> snapshot = List.copyOf(raw);
snapshot.add(new MutableTag("other")); // UnsupportedOperationException

snapshot.get(0).rename("private");     // STILL mutates the element!
~~~

`List.copyOf` creates a structurally unmodifiable list capturing element references; it **does not deep-copy elements**. If elements remain mutable, nested mutation paths survive. The example intentionally illustrates two independent operations: `add` throws an exception and halts execution there if uncaught; `rename` illustrates another operation that still succeeds.

### 3.4. "Mutating in Place to Update Cache" Without Version Control

~~~java
MutableProduct p = cache.getIfPresent("product:123");
p.setPrice(newPrice);
p.setStock(newStock);
~~~

This is not a transaction. Another thread can read **the new price with the old stock**. Across multiple instances, only the mutating instance's cache changes; Redis or Caffeine on other instances do not sync automatically. If the database write fails, the cache already contains uncommitted state.

Instead, update the **source of truth** first, then **evict** or **replace with a new snapshot** per your consistency strategy.

## 4. Distinguishing Levels of "Immutability" in Java

Declaring a class `final` or using a Java `record` does not guarantee deeply immutable data.

| Technique | What It Prevents | What It Does Not Guarantee |
| --- | --- | --- |
| `final` on a reference field | Field cannot be reassigned after construction | The referenced object can still be mutated |
| `record Product(String id, List<Tag> tags)` | No standard setters, reference fields are final | Callers can retain and mutate the passed list; accessor returns the same list |
| `Collections.unmodifiableList(source)` | Prevents mutation through the wrapper | If `source` is mutated elsewhere, the wrapper reflects the change |
| `List.copyOf(source)` | Disallows list edits, isolates list from source structural changes | Does not deep-copy mutable elements inside the list |
| `new ArrayList<>(source)` | Snapshots list structure at one point in time | New list itself is mutable; elements remain shared references |
| Immutable DTO + immutable nested fields + defensive copies | Cuts mutation paths after snapshot creation | Does not auto-sync when the database changes |
| Redis serialize/deserialize | Usually separates JVM objects from bytes stored in Redis | Does not replace schemas, TTL/invalidation, or concurrency control |

Good Java types for building snapshots include `String`, `BigDecimal`, `Instant`, `LocalDate`, enums, primitives, and records composed solely of them. Types requiring caution include legacy `Date`, `Calendar`, `StringBuilder`, `byte[]`, `ByteBuffer`, `ArrayList`, `HashMap`, JPA entities, and mutable JSON trees like Jackson's `ObjectNode`.

Note: "immutable" refers to application-side object structure, not eternal validity at the source system. An immutable `ProductSnapshot` can still become stale once product prices change in the database.

## 5. Preferred Approach: Build Immutable Snapshots Before Caching

### 5.1. Design DTOs Holding Only Stable Values

The template below uses Java 17+:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record TagSnapshot(String code, String displayName) {
    TagSnapshot {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(displayName, "displayName");
    }
}

record ProductSnapshot(
    String id,
    BigDecimal price,
    List<TagSnapshot> tags,
    Instant updatedAt
) {
    ProductSnapshot {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(price, "price");
        Objects.requireNonNull(updatedAt, "updatedAt");
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

In this contract:

- `String`, `BigDecimal`, and `Instant` are all immutable types.
- `TagSnapshot` contains only two `String`s, so elements themselves are immutable.
- `List.copyOf(tags)` detaches the container from the original list and returns an unmodifiable list. Because every element is also immutable, **all public access paths in this object graph are read-only**.
- The constructor rejects `null` for required fields. If business rules genuinely allow null values, encode and handle them explicitly; never skip nulls merely to make `List.copyOf` succeed.

In this example, tags preserve display order. If business rules define tags as a set, sort/deduplicate when building the snapshot—that is a data-semantics choice rather than an immutability requirement.

### 5.2. Detach from Mutable Entities/DTOs at the Load Boundary

Suppose a repository returns an entity with a mutable tag list. Rather than caching the raw entity, map each field into a snapshot:

~~~java
ProductEntity product = repository.findById(productId).orElseThrow();

ProductSnapshot snapshot = new ProductSnapshot(
    product.getId(),
    product.getPrice(),
    product.getTags().stream()
        .map(t -> new TagSnapshot(t.getCode(), t.getDisplayName()))
        .toList(),
    product.getUpdatedAt()
);

cache.put(cacheKey, snapshot);
~~~

This snippet illustrates code inside a service with `repository`, `cache`, `productId`, and `cacheKey` already defined. The critical point is **retaining no references to `ProductEntity` or `MutableTag`**. If the repository returns an entity attached to a persistence context, build the snapshot while fields remain accessible under appropriate transaction/data-version controls.

Another option is querying directly into an immutable projection DTO; this cuts entity hydration overhead and avoids lazy associations. Cache only fields genuinely needed, avoiding copying large graphs with uncontrolled relationships.

### 5.3. Using Snapshots in Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();

// Accepts an immutable snapshot built from the source of truth:
cache.put("product:v2:tenant:42:id:123", snapshot);

ProductSnapshot hit =
    cache.getIfPresent("product:v2:tenant:42:id:123");

// hit.tags().add(new TagSnapshot("x", "X")); // Rejected.
~~~

The key above is **illustrative**: include locale, price tier, permissions, or variants affecting output if required by business rules. TTL and `maximumSize` are example values that must be sized by staleness tolerance, memory footprint, and real metrics.

Because the object graph is immutable, Caffeine returning **the exact same reference** is safe against controlled mutation paths in Java: no need to deep-copy the entire value on every cache hit. This protects correctness while preserving local-cache latency gains.

### 5.4. Per-Request Responses: Construct a New Object

If an API adds a per-user "liked" flag, never write `likedByCurrentUser` onto a shared `ProductSnapshot`:

~~~java
record ProductResponse(
    String id, BigDecimal price, List<TagSnapshot> tags, boolean liked
) {}

ProductResponse response = new ProductResponse(
    snapshot.id(),
    snapshot.price(),
    snapshot.tags(),
    userLikeService.hasLiked(userId, snapshot.id())
);
~~~

`ProductResponse` in this example is also safely immutable when built from `ProductSnapshot` and the types shown. Per-user `liked` state lives on the **new response** without altering the product snapshot. If a response needs a mutable collection for downstream processing, copy it into request-private data ensuring no shared mutable references remain.

## 6. Defensive Copies: Copy on Input, Output, and Every Nested Layer

Not all data fits plain `String`s or immutable records. When designing an object that accepts and returns mutable data, consider **both directions**.

### 6.1. Copying Only in the Constructor May Not Suffice

~~~java
record BinarySnapshot(byte[] payload) {
    public BinarySnapshot {
        payload = payload.clone(); // Sever caller alias on construction.
    }

    public byte[] payload() {
        return payload.clone();    // Prevent caller from mutating internal array.
    }
}
~~~

Omitting the constructor copy lets the creator mutate the array after caching. Omitting the accessor copy lets readers calling `payload()` mutate bytes inside the snapshot. This pattern protects bytes on both paths, though holding `byte[]` inside a `record` requires separate attention to `equals`/`hashCode` (arrays compare by reference by default).

Depending on requirements, simpler alternatives are converting small payloads to immutable value types, or exposing a read-only API that never leaks backing storage.

### 6.2. An Unmodifiable View Is Not a Defensive Snapshot

~~~java
List<String> original = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(original);
List<String> copy = List.copyOf(original);

original.add("B");

// view now contains "A", "B"; copy still contains only "A".
~~~

`Collections.unmodifiableList(original)` only forbids mutations **through the view**. In contrast, `List.copyOf(original)` takes a structural snapshot and keeps it unmodifiable. Yet neither deep-copies mutable elements.

### 6.3. Multi-Layered Object Graphs

Suppose a value has the shape:

~~~text
CatalogSnapshot
└── categories: List<Category>
    ├── Category(id, labels: Map<Locale, String>)
    └── Category(id, images: List<Image>)
                                └── Image(width, content: byte[])
~~~

To make the snapshot genuinely immutable:

- Create `CategorySnapshot` and `ImageSnapshot` with immutable fields.
- Copy containers at every nested list/map; do not copy only the outermost list.
- Clone `byte[]` at both input and output accessors, or store bytes in a model that exposes no mutable references.
- Audit shared references across the graph, callbacks/getters, builders, or framework-provided objects.
- Specify clear rules for `null`, recursive objects, cyclic graphs, payload sizes, and collection ordering.

Arbitrary deep-copying via JSON serialization/deserialization also costs CPU and allocations, and can drop types/metadata or fail on lazy proxies. Prefer **explicit mapping to compact snapshot DTOs** with clear schemas and fields.

## 7. Cache Keys Must Not Depend on Mutable Objects Either

Here the focus is values, yet mutating a **key** makes cache behavior even less predictable. Many hash structures rely on a key's `equals` and `hashCode` at insertion and lookup time. When hash-participating fields change, accessing stored entries can fail or misbehave.

~~~java
record SearchKey(String tenant, List<String> brands) {}

List<String> brands = new ArrayList<>(List.of("A"));
SearchKey key = new SearchKey("42", brands);
cache.put(key, result);

brands.add("B"); // key.hashCode() may have changed because list contents changed.

// Cannot assume cache.getIfPresent(key) still locates the old entry.
~~~

The snippet above assumes a cache declared for `SearchKey` and an appropriate `result` value. A `record` alone does not protect the list. Safer approaches build keys from **parsed/normalized** parameters and use an immutable `String`, or:

~~~java
record StableSearchKey(String tenant, List<String> brands) {
    StableSearchKey {
        brands = List.copyOf(brands);
    }
}
~~~

This is safe when `tenant` and every `brands` element are immutable `String`s and list order matches semantics. If `brands` is a **set**, sort and deduplicate per business contract before creating the key. For ordered parameters, preserve order. If multiple instances/languages generate Redis keys, also enforce consistent canonical serialization rules.

**Do not "fix" this by caching `hashCode` once on a still-mutable key.** When contents change while the hash stays fixed, `equals` and identity semantics contradict each other; key meaning still changed after caching. The real fix is preventing keys from mutating.

## 8. Comparing Caffeine, Redis, and Spring Cache Specifically

These three tools do not share identical object-sharing behavior:

| Case | In-JVM Caffeine Cache | Redis Cache via Serializer | Spring Cache Abstraction |
| --- | --- | --- | --- |
| `put(value)` with mutable Java object | Usually holds **same object reference** | Usually serializes to bytes on write | Depends on provider selected by `CacheManager` |
| Mutate original object after `put` | Can immediately change cached value | Usually **does not** alter stored bytes; requires rewriting/`SET` | Like Caffeine for local, like Redis for Redis |
| `get` then mutate result | Can mutate the exact value seen by other requests | Usually mutates only the freshly deserialized object in current JVM | Depends on provider and configuration |
| Multiple app instances | Each instance holds its own objects | Can share bytes/values stored in Redis | API layer only; does not sync across instances |
| Invalidation / freshness | Per-instance TTL/evict | TTL/DEL/update on Redis | Annotations and provider govern ops; must coordinate with transactions and tiers |

**"Usually" is intentional:** exact behavior depends on serializers, cache adapters, how code retains references, and whether an L1 local cache sits in front. A setup can cache Java objects at L1 and bytes at L2 simultaneously; tests must exercise the **exact execution paths** of the real system.

### 8.1. Caffeine: Guard Values Before `put` and After `get`

With Caffeine, if callers directly receive a mutable `List`, `Map`, or entity, never treat "cache has a TTL" as protection. Enforce at the data-type API: cache immutable `ProductSnapshot`s, or return independent copies on every read.

When caching via a loader:

~~~java
ProductSnapshot product = productCache.get(
    "product:v2:tenant:42:id:123",
    key -> loadImmutableProductSnapshotFromDb(key)
);
~~~

The loader must build a safe snapshot **before** publishing it. `Cache.get(key, mappingFunction)` coordinates computation per key within one instance per Caffeine's contract, yet that **does not make mutable values thread-safe** and does not coordinate across JVMs.

### 8.2. Redis: Serialization Separates References, Snapshots Still Matter

Typical workflow:

~~~text
Service A:
  productMutable -> serialize -> Redis SET "product:123" (bytes) EX 120

Service B:
  Redis GET -> deserialize -> productCopyInServiceB
~~~

When Service A mutates `productMutable` **after serialization completes**, bytes in Redis normally keep the written value. Mutating `productCopyInServiceB` also normally leaves Redis untouched without another write.

Still avoid:

- **Mutating an object while the serializer reads it:** can yield inconsistent payloads or exceptions.
- Adding a mutable L1 layer: even when Redis bytes are isolated, L1 still suffers aliasing.
- Using serializers/adapters that share references or auxiliary object caches without verification.
- Serializing unstable entities/proxies, oversized object graphs, sensitive fields, or types lacking clear schema contracts.
- Treating cached bytes as the source of truth: when the database changes, Redis values still require invalidation/refresh.

Configure TTL and eviction separately to bound freshness and capacity; keep value schemas compatible during new code rollouts. Reference separation from serialization never replaces business consistency rules.

### 8.3. Spring Cache: `@Cacheable` Does Not Make Objects Immutable

Example service returning a snapshot:

~~~java
@Service
class ProductQueryService {
    @Cacheable(
        cacheNames = "productSnapshots",
        key = "'v2:tenant:' + #tenantId + ':product:' + #productId"
    )
    public ProductSnapshot getProduct(
        String tenantId, String productId
    ) {
        return productRepository.loadSnapshot(tenantId, productId);
    }
}
~~~

This is condensed; `productRepository.loadSnapshot` must return a genuinely immutable object graph, and the application must have `@EnableCaching` and a configured `CacheManager`. If returning `MutableProductDto` instead of `ProductSnapshot`:

- With local providers like Caffeine, `@Cacheable` can return the **exact same object** across requests. The method body skips execution on hits, so copying *only inside the method* will not protect against callers mutating the returned object later.
- With typical Redis providers, values are serialized/deserialized; mutating the returned object may not alter Redis, yet can corrupt objects held in other local layers.
- `@CachePut` writes the method result to cache without deep-copying local values. If the caller keeps mutating the returned object, it can mutate the cached copy too.
- `@CacheEvict` merely asks the provider to evict by key; it does not automatically clear other local tiers or resolve transaction races.
- Self-invocation inside the same bean bypasses proxies and skips annotation behavior.

**Implementation rule:** prefer defining cached method contracts to return **immutable DTOs**, rather than expecting every consumer to "remember not to mutate". On update paths, commit to the source of truth first; trigger invalidation or snapshot replacement post-commit per your design.

## 9. Mutable ORM Data: Never Cache Managed Entities Directly

JPA/Hibernate objects typically have setters, mutable relations, lazy collections, and state bound to a persistence context. Putting an entity directly into an application cache introduces extra hazards:

- Business logic can mutate the entity inside the current transaction; a local cache holding the same reference sees changes **before commit**, even if the transaction later rolls back.
- Lazy collections or proxies can fail once the session closes, or fire hidden queries during serialization.
- Bidirectional relations create cyclic object graphs that are hard to copy or serialize safely.
- Fields containing internal or personal data can leak into shared caches unintentionally.
- Hibernate first-level/second-level caches have their own mechanisms and scopes; **do not equate** them with manually caching entity references in Caffeine/Spring Cache.

A sound alternative is querying/projecting into **immutable snapshot DTOs** at the repository/service boundary, selecting only needed fields. When a multi-field snapshot must be mutually consistent, mind transaction isolation, record versions, and read timing; copying an object mid-mutation **does not magically make it a consistent snapshot**.

For cached values carrying prices, stock, balances, or permissions: never rely on cached objects for transactional decisions requiring strict correctness. Use transactions, optimistic/pessimistic locks, constraints, or authoritative sources at decision points.

## 10. Updating Data: Copy-on-Write, Eviction, and Concurrency

### 10.1. Replace the Entire Snapshot Instead of Mutating Fields

Avoid:

~~~java
MutableProduct p = localCache.getIfPresent(key);
p.setPrice(newPrice);
p.getTags().clear();
p.getTags().addAll(newTags);
~~~

Those operations expose intermediate states to concurrent readers. Instead, build **a new snapshot** and replace the cache value via a single `put`:

~~~java
ProductSnapshot next = new ProductSnapshot(
    productId, newPrice, newTagSnapshots, committedUpdatedAt
);
localCache.put(key, next);
~~~

Readers obtain a **reference to a complete snapshot** when entry replacement is atomic per key in the provider. Readers still holding the previous snapshot keep a valid, immutable older object. Note that replacing a local entry **does not** guarantee ordering across concurrent writers, multiple nodes, or multiple event sources.

### 10.2. Commit Timing and Event Ordering Matter

A typical flow:

~~~mermaid
sequenceDiagram
    participant W as Write service
    participant D as Database
    participant E as Event / invalidation
    participant C as Cache
    participant R as Read service
    W->>D: Update product in transaction
    D-->>W: Commit succeeds
    W->>E: Emit invalidation after commit
    E->>C: Evict affected key
    R->>C: Read
    alt Cache hit
        C-->>R: Immutable snapshot still valid per policy
    else Cache miss
        R->>D: Read committed version
        D-->>R: Data
        R->>C: Put new snapshot
    end
~~~

This is a **conceptual flow**, not an absolute consistency guarantee. Races remain: a request reading the database pre-commit can write back stale data after eviction; events can arrive late, duplicated, or out of order. For stronger requirements, consider revisions/versions in values and keys, version checks on writes, transactional outboxes, or blocking reads that cannot tolerate staleness.

### 10.3. Immutability Does Not Replace System-Wide Thread Safety

Immutable snapshots let multiple threads **read the same value** without locking to prevent edits. Still:

- Loading snapshots must rely on valid source data and publish safely via appropriate cache APIs.
- Concurrent misses still cause **cache stampedes**; apply single-flight, load throttling, TTL jitter, or suitable mitigations.
- Across multi-layer Caffeine + Redis, tiers can differ in TTL and invalidation, so identical keys need not hold identical revisions.
- Memory-pressure evictions can happen before TTL; replacing individual entries does not substitute for capacity bounding.

Verify these properties separately: **value immutability, freshness, consistency, thread safety, fault tolerance, and performance**.

## 11. Quick Fixes That Are Usually Insufficient

| Approach | Why It Falls Short | When It May Suffice |
| --- | --- | --- |
| "Add `final` to fields" | Freezes only the reference; nested lists/maps/DTOs remain mutable | When the referenced type itself is also immutable |
| "Switch to `record`" | Records can hold mutable lists, arrays, or entities | When constructors/accessors and all fields enforce deep immutability |
| "Wrap with `Collections.unmodifiableList`" | Source list can still be mutated via another alias | When guaranteed no path can mutate the backing list; snapshot copy is still safer for caches |
| "Copy the outer list" | Nested elements or collections remain shared | When elements are immutable, e.g., `List<String>` |
| "Lock with `synchronized`" | Protects only if **every** read/write uses the same lock; solves neither multi-instance nor staleness | For internal mutable state with a strict sync protocol; rarely right for cached snapshots |
| "Set a 1-second TTL" | Wrong reads/writes still happen within that 1 second; causes extra misses and origin load | When tiny staleness is allowed and aliasing is already eliminated |
| "Turn on Redis and call it done" | Serialization detaches references, yet L1/callers remain mutable and refresh/invalidation are still needed | When Redis fits sharing, latency, and operational needs |
| "Serialize/deserialize on every get for deep copy" | Burns CPU/GC and may break types/schemas/proxies; does not replace proper data modeling | When callers genuinely need private mutable copies and cost is measured |
| "Never return objects outside the service" | Works only if no getter/callback leaks mutable references | When ownership boundaries and read APIs are strictly designed and verified |

**Practical priority:** fewer mutable objects, clearer ownership, and read-only APIs at cache boundaries are usually cheaper than adding locks, deep-copying every hit, or layering workarounds.

## 12. Testing Immutability and Cache Behavior

Before placing a value type in cache, test at least three mutation paths:

1. **After caching:** mutate the original mutable input; cached snapshot must remain unchanged.
2. **After `get`:** caller attempts to mutate the result; cache must remain unchanged via immutable API or independent copy.
3. **Nested mutation:** attempt to mutate nested lists, maps, elements, arrays, and deep accessors; snapshot must remain unchanged.

### Sample JUnit 5 Unit Test

This test uses `ProductSnapshot`, `TagSnapshot` defined above, and a Caffeine cache configured in test setup:

~~~java
@Test
void snapshotIsDetachedFromInputAndCannotBeMutatedByReader() {
    List<TagSnapshot> original = new ArrayList<>(
        List.of(new TagSnapshot("new", "Hàng mới"))
    );
    ProductSnapshot snapshot = new ProductSnapshot(
        "123", new BigDecimal("199000"), original, Instant.now()
    );
    cache.put("product:123", snapshot);

    original.clear(); // Must not affect the list inside the snapshot.
    ProductSnapshot hit = cache.getIfPresent("product:123");

    assertEquals(1, hit.tags().size());
    assertThrows(
        UnsupportedOperationException.class,
        () -> hit.tags().add(new TagSnapshot("x", "X"))
    );
    assertEquals("new", cache.getIfPresent("product:123").tags().get(0).code());
}
~~~

This illustrates the testing method; supply `@Test`, assertions, Java types, and cache setup. Because `TagSnapshot` holds only immutable `String`s, mutating element contents via its API is impossible. For richer value types, write dedicated tests for nested maps, arrays, and custom classes.

### Provider-Specific Integration Tests

| Test | Expectation to Verify |
| --- | --- |
| Caffeine: mutate source object after `put` | With immutable snapshots, cache hits stay unchanged |
| Caffeine: two requests read the same key | Neither request can alter data seen by the other |
| Redis: mutate freshly deserialized DTO without writing back | Normal subsequent `GET` reads original bytes; verify actual serializer |
| Spring Cache: call via proxy and hit cache | Result is immutable type; method body skips execution on hit |
| Spring Cache: `@CachePut` with mutable DTO | Catches risk of post-put value mutation under local providers |
| Edit database, emit invalidation | Cache tiers reflect freshness policy; uncommitted data is never cached |
| Concurrent threads updating/reading | No partial states returned, no concurrent collection modification errors |
| Read/write during rolling deployment | Key/value schema versions and events do not misinterpret data |

Do not rely solely on "no exceptions thrown": a silently mutated object can easily serialize and return HTTP 200. Assert contents against revisions/business invariants, especially for prices, permissions, and tenants.

### Property-Based and Contract Tests

When models hold multiple collections, generate randomized inputs and mutate **every mutable origin** after building the snapshot; snapshot contents must stay intact. Also test key hashing/equality if values serve as keys elsewhere, and verify Redis serialization round-trips. For complex DTOs, enforce "no mutable references escape" via code review and tests.

## 13. Performance and Operations: Immutability Paired with Measured Optimization

Immutable snapshots pay object-creation and container-copy costs **once upon load or refresh**, while avoiding deep copies on every cache hit. To choose a balanced design, compare:

| Metric | Question |
| --- | --- |
| Cache hit ratio per tier | Are snapshots reused often enough to amortize creation cost? |
| API and lookup p50/p95/p99 | Does tail latency improve under high load? |
| Snapshot build time and serialization time | Does multi-layer mapping or deep copying burn too much CPU? |
| JVM heap/GC, Caffeine estimated size, eviction count | Are object graphs too large or duplicated across too many instances? |
| Redis value size, memory, network throughput | Does serializing a large graph waste bandwidth/memory? |
| Database QPS/CPU, miss duration | Does caching genuinely reduce origin load? |
| Non-write-path value changes | Are mutation leaks or revision mismatches detected? |
| Stale reads after update/invalidation | Does freshness meet business tolerances? |

**Capacity limits remain mandatory.** Even immutable snapshots will exhaust heap or trigger long GC pauses if millions accumulate. Caffeine needs `maximumSize` or `maximumWeight`; Redis needs `maxmemory` and eviction monitoring. TTL manages freshness while eviction manages capacity—two distinct mechanisms.

Practical optimization tips before resorting to deep copies:

- Cache small DTOs tailored to common read paths; avoid retaining huge entity graphs.
- Build immutable snapshots on miss/refresh; return references to safe snapshots on hits.
- When consumers need edits, copy **only the part being edited** into a new request object rather than deep-copying all fields unconditionally.
- Measure under realistic read/write mixes and value sizes, including cold caches, evictions, and concurrent multi-instance traffic.
- Verify correctness using revisions/versions and post-update checks; high hit ratio alone does not prove success.

## 14. Hands-On Exercise: Fixing a State-Leaking Product Cache

A Spring Boot service runs Caffeine L1 and Redis L2. Its product lookup returns a `ProductDto` containing:

~~~text
ProductDto
├── id: String
├── price: BigDecimal
├── tags: ArrayList<MutableTag>
├── photos: ArrayList<byte[]>
└── updatedAt: Date
~~~

The controller calls `getProduct(tenantId, id)` and then:

1. Adds tag `"Đang quan tâm"` to `tags` when the user has bookmarked the product.
2. Marks the first photo for the current request by modifying an element inside `photos`.
3. Returns the DTO, while a background worker later updates the price directly on a DTO fetched from the cache.

**Practice requirements:**

1. Pinpoint every aliasing path that can mutate the cache: outer list, nested `MutableTag`, byte array, `Date`, and original repository object.
2. Design `ProductSnapshot` with immutable field types handling all nested collections cleanly; explain where defensive copies belong in constructors and accessors.
3. Refactor the controller to build a fresh `ProductResponse` per request, separating "bookmarked" state from the shared snapshot.
4. Replace direct price mutation with a database update followed by post-commit eviction/snapshot replacement; describe races and staleness acceptance criteria.
5. Test with two requests from two users, two concurrent threads, price updates, and L1/L2 revision differences; measure hit ratio, p95, DB QPS, and heap/serialization overhead.

**Design hint:** replace `Date` with `Instant`; turn tags into records with immutable fields; for `byte[]` photos, either cache immutable asset URLs/versions or clone bytes on every entry/exit path. Separate shared business snapshots from personalized responses. If prices or permissions vary by tenant, reflect that in keys and authorization checks.

### Self-Check Questions

1. Why is `record Product(List<MutableTag> tags)` not yet an immutable object?
2. Why is `Collections.unmodifiableList(original)` insufficient if a background task still holds `original`?
3. With Caffeine caching, how can mutating an object returned from `@Cacheable` affect another request?
4. Why does mutating a DTO freshly deserialized from Redis usually leave stored bytes unchanged, yet the app should still use immutable snapshots?
5. If a snapshot is completely immutable, does it guarantee product prices stay fresh after a database commit?

**Completion criteria:** every cache-value read path sees **a single complete state that cannot be accidentally mutated**, and every valid update flows through the source of truth with explicit replacement/invalidation. With this achieved, caching reduces latency and database load across Caffeine, Redis, and Spring Cache while maintaining correctness, freshness, and capacity as designed in **DATA_CACHING**.
