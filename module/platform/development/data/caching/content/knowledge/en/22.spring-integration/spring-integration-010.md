# Placing Cache Logic at the Appropriate Service Boundary

## Learning Objectives

In the **Spring Integration** chapter of the **DATA_CACHING** module, this lesson focuses on an architectural decision often more consequential than picking `expireAfterWrite` or `maximumSize`: **where in the processing flow should cache logic sit to accelerate reads without bypassing authorization, hiding business errors, or breaking data contracts**.

A system can configure Caffeine, Redis, and Spring Cache cleanly yet still be fatally flawed if `@Cacheable` sits on a method that both checks permissions and queries the database: **a cache hit skips the entire method body**. Conversely, scattering key construction, TTLs, and invalidation across every controller causes duplication, hinders provider swaps, and makes missing dependent invalidations easy.

After this lesson, you will be able to:

- Separate responsibilities across **controller/transport, application service, domain service, query service, repository, and cache adapter**.
- Choose cache boundaries based on the **reusable unit of data**, correctness owner, freshness, tenant/permission scope, key stability, and miss cost.
- Keep **authorization running on every call**, even when snapshot reads hit cache.
- Avoid mistakenly caching full HTTP responses containing request-specific data, tokens, user context, or personal info.
- Place `@Cacheable`, `@CachePut`, and `@CacheEvict` on services intercepted by Spring proxies; know when an explicit **cache-aside adapter** is better.
- Design **cache identity, immutable DTOs/read models, `sourceVersion`, TTLs, and invalidation** fitting the chosen boundary.
- Handle **write transactions, post-commit invalidation, distributed L1/L2, stale refills, cache stampedes, and failure fallbacks**.
- Write tests through the Spring context verifying origin call counts, key isolation, authorization, rollbacks, and cache errors.
- Use **hit/miss, origin QPS, p95/p99, memory/GC, stale served, and invalidation lag** metrics to evaluate cache boundaries.

## 1. Caching Optimizes a Read Contract, Not Arbitrary Business Logic

Suppose a product API exposes:

```text
GET /tenants/{tenantId}/products/{sku}?locale=vi-VN
```

Handling the request may involve:

1. Authenticating the caller.
2. Checking permission to view the product in that tenant.
3. Reading the authoritative record or snapshot.
4. Formatting into the requested locale.
5. Applying user-specific pricing or visibility rules.
6. Returning the HTTP response with request ID and `Cache-Control` headers.

Not all steps belong behind the same cache:

- A **public product snapshot within a tenant** can be shared across many users.
- **Authorization decisions** change independently and obey separate security contracts.
- **Request IDs** are unique per call and must never come from a cached snapshot.
- **Personalized prices** depend on user/segment; keying by SKU alone is wrong.
- **HTTP formatting/headers** need not share the same lifecycle as domain data.

Therefore, the right question is not "Where does `@Cacheable` save the most code?", but rather:

> **Which value can be safely reused across calls sharing the same identity within an allowed freshness bound?**

### 1.1. A Practical Invariant

For every cache entry, you should be able to state:

```text
Cache key K uniquely identifies a logical result R
for a scope S, at a source version V or freshness deadline D.

On a cache HIT, we may skip only the work that produces R,
and NEVER skip checks that must still run for the current request.
```

If you cannot clearly state **R, S, V/D** and which steps *must never be skipped*, the cache boundary is likely misplaced.

### 1.2. Multiple Cache Layers Need One Contract Owner

A system may employ:

- HTTP/CDN caches for public representations.
- Application/query caches for read models.
- Repository/data-access caches for slowly changing data.
- Redis as a shared cross-pod cache.
- Caffeine as per-JVM L1.

**Multiple cache tiers are not inherently wrong**; trouble starts when layers disagree on who owns keys, TTLs, invalidation, versioning, and data safety.

## 2. Boundary Map in a Spring Application

```mermaid
flowchart TD
    HTTP["HTTP Controller"] --> AuthN["Authentication + input validation"]
    AuthN --> App["Application use case / authorization"]
    App --> Query["Query service or read facade"]
    Query --> Boundary{"Appropriate cache boundary"}
    Boundary -->|HIT| Snap["Immutable query snapshot"]
    Boundary -->|MISS| Source["Data source adapter / repository"]
    Source --> Store[("Database / Redis L2 / Origin API")]
    Store --> Snap
    Snap --> Map["Per-request projection, privacy, response"]
    Map --> Resp["HTTP response"]
    Cmd["Command use case"] --> Dom["Domain rules + DB transaction"]
    Dom --> Outbox["After-commit event / outbox"]
    Outbox --> Inv["Cache invalidation / generation"]
    Inv --> Boundary
```

A solid baseline for many CRUD/read-heavy applications:

- **Controller:** transport routing, input validation, HTTP mapping.
- **Application service / use case:** orchestration, authorization, and per-request constraints.
- **Query service / read facade:** builds a stable read snapshot **eligible for caching** by logical key.
- **Domain service:** enforces business invariants regardless of cache hits or misses.
- **Repository / source adapter:** accesses authoritative origin stores.
- **Cache adapter:** enforces key encoding, TTL, serialization, providers, metrics, and conditional publishing if needed.

This is a reference layout, not a rigid rule for every codebase. Smaller services may merge layers, yet **must never merge steps with conflicting skip semantics**.

## 3. Comparing Cache Placement Locations

| Boundary | What Gets Cached? | Pros | Primary Risk |
| --- | --- | --- | --- |
| **HTTP/CDN** | Public response by URL/headers | Cuts requests before hitting the app | Caching wrong identity/cookies/auth; awkward HTTP invalidation |
| **Controller** | Transport-near DTO/response | Convenient for fixed endpoints | Easy to cache request IDs, user context; duplicated logic |
| **Application service** | Read use-case output | Close to business contract and dependencies | Cache hit skips authorization if placed on the wrong method |
| **Query service / read facade** | Read snapshot with clear logical identity | Cleanly separates auth/per-request work from data loads | Requires careful scope and caller contracts |
| **Domain service** | Pure deterministic calculations | Great for CPU-heavy side-effect-free math | Easy to overlook time/state rules; may not need framework caching |
| **Repository / data access** | Low-level row/entity/query results | Reusable across multiple use cases | Hard to invalidate aggregates; hides ORM/transaction state |
| **Dedicated cache adapter** | Read model + policy behind clear port | Cleanly supports L1/L2, versioning, negative TTL | More boilerplate than simple annotations |

**A strong default:** cache **read models at the query service/adapter**, keeping authorization checks and command transactions outside the cache boundary. Lower-level caching or public HTTP caching can still fit when explicitly evaluated.

### 3.1. Higher Is Not Always Better

Caching whole HTTP responses skips mapping and formatting, yet:

- Per-request fields make keys unstable.
- Personalized data explodes key cardinality.
- Headers, user entitlements, and session context follow separate lifecycles.
- Small domain edits force invalidating many representations.

### 3.2. Lower Is Not Always Better

Caching single repository rows aids reuse across use cases, yet:

- A use case spanning multiple tables/services still queries siblings on single-row hits.
- ORM entities carry lazy associations and mutable state.
- Read models vary by UI version, locale, and permissions.
- A read inside a write flow can observe stale pre-commit data if local caches hold old snapshots.

**Choose boundaries by unit of reuse, not by "closest to the database".**

## 4. Choosing the Cache Unit: Row, Aggregate, Projection, or Response?

One SKU takes four forms across the stack:

```text
Product row:        id, tenant, base_price, category, sourceVersion
Product aggregate:  product + attributes + variants
Product view:       name, priceMinor, currency, stockLabel, locale
HTTP response:      view + links + requestId + user-specific flags
```

These four differ in:

- Load and serialization cost.
- Who may safely share them.
- TTL and freshness limits.
- Invalidation triggers.
- Memory footprint.
- Reuse across endpoints.

**Decision example:** if 90% of traffic reads public product details and 10% needs member-specific pricing, cache the **public product snapshot** and apply membership discounts afterward rather than caching full personalized responses per SKU.

### 4.1. When Caching a Read Model Fits Well

- Domain-aggregated read model free of per-request fields.
- Key derived cleanly from stable inputs.
- Owner knows exactly which domain events invalidate the snapshot.
- Immutable DTO detached from any JPA persistence context.
- Reliable origin path to rebuild on misses/errors.

### 4.2. When Caching Pure Computations Fits Well

A deterministic calculation:

```text
shippingTableVersion + country + sizeClass -> shippingFee
```

With zero side effects and every input captured in the key, results cache cleanly—provided you include the **rate-table version**, not just arguments.

By contrast, functions reading `now()`, randomness, feature flags, user context, or external services need explicit strategy, versioning, and TTL rules before caching.

## 5. Mandatory Boundary: Authorization Must Run Even on Cache HITs

Misplacing this boundary causes **data leaks**.

### 5.1. Misplaced @Cacheable

```java
@Cacheable(cacheNames = "productView", key = "#p0")
public ProductView readProduct(String sku, Principal principal) {
    authorization.checkCanRead(principal, sku);
    return repository.loadProductView(sku);
}
```

If User A populates `SKU-123`, User B requesting the same SKU **hits the cache before the method body runs**. When Spring serves the hit, `authorization.checkCanRead(...)` inside the body **is skipped**.

Furthermore, keying solely by `sku` conflates tenants and visibility scopes. Shrinking TTL from 5 minutes to 5 seconds never fixes this vulnerability.

### 5.2. Separate Authorization Use Cases from Cached Readers

```text
GET request
    |
    v
ProductQueryUseCase.getProduct(caller, tenantId, sku)
    |
    +-- authorization.assertCanRead(...)   <-- always executes
    |
    v
CachedProductSnapshotReader.read(tenantId, sku)
    |
    +-- Caffeine/Redis HIT: return snapshot
    +-- MISS: read origin and cache
    |
    v
Response mapper / personalization
```

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as Query use case
    participant Z as Authorization
    participant C as Cached snapshot reader
    participant D as Source
    U->>A: getProduct(caller, tenant, sku)
    A->>Z: assertCanRead(caller, tenant, sku)
    Z-->>A: ALLOW
    A->>C: read(tenant, sku)
    alt Cache HIT
        C-->>A: Public/tenant snapshot
    else Cache MISS
        C->>D: load snapshot
        D-->>C: snapshot + sourceVersion
        C-->>A: snapshot
    end
    A-->>U: Response after per-request mapping
```

If authorization returns DENY, the cached reader **is never called**. When payloads genuinely vary by role/user, **keep private fields separate or include the exact scope in the key**.

### 5.3. Never Assume HTTP Security Filters Cover All Call Paths

Use cases can also be invoked from:

- Message consumers.
- Scheduled jobs.
- GraphQL resolvers.
- Internal CLIs/APIs.
- Tests and background integrations.

Place authorization at a boundary enforced for **every authorized entry point**, not merely one HTTP controller. Never leave the sole permission check inside a method body skipped by cache hits.

## 6. Java Example: QueryUseCase Always Runs; Cached Reader Only Loads Snapshots

Assuming Java 17+, Spring Cache enabled, and snapshots safely shareable **within the same tenant**. Interfaces below illustrate domain types.

### 6.1. DTO, Source Port, and Policy

```java
public record ProductSnapshot(
        String tenantId,
        String sku,
        String title,
        long sourceVersion,
        long sourceUpdatedAtEpochMillis
) {}

public interface ProductSource {
    ProductSnapshot loadSnapshot(String tenantId, String sku);
}

public interface AccessPolicy {
    void assertCanRead(String actorId, String tenantId, String sku);
}
```

`ProductSnapshot` holds only fields shareable tenant-wide once scope checks pass. If `title` is personalized or view visibility depends on user roles, this record **is unsafe as a tenant-shared snapshot** until private parts are separated.

### 6.2. Cached Query Reader as a Separate Bean

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductSource source;

    public CachedProductReader(ProductSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "productSnapshot",
        keyGenerator = "productCacheKeyGenerator",
        unless = "#result == null"
    )
    public ProductSnapshot read(String tenantId, String sku) {
        return source.loadSnapshot(tenantId, sku);
    }
}
```

`CachedProductReader.read` performs **only the skippable work** on cache hits: loading the snapshot from the origin. Never embed authorization or business writes inside it.

### 6.3. Use Case Invoked on Every Request

```java
import org.springframework.stereotype.Service;

@Service
public class ProductQueryUseCase {
    private final AccessPolicy accessPolicy;
    private final CachedProductReader cachedReader;

    public ProductQueryUseCase(
            AccessPolicy accessPolicy,
            CachedProductReader cachedReader) {
        this.accessPolicy = accessPolicy;
        this.cachedReader = cachedReader;
    }

    public ProductSnapshot getProduct(
            String actorId, String tenantId, String sku) {

        accessPolicy.assertCanRead(actorId, tenantId, sku);
        return cachedReader.read(tenantId, sku);
    }
}
```

Because `ProductQueryUseCase` and `CachedProductReader` are **two separate Spring beans**, `cachedReader.read(...)` goes through the Spring proxy and uses the cache.

**Safety conditions:**

- `AccessPolicy` does not read stale cached decisions through an unguarded loop back into this reader.
- The origin returns snapshots matching the exact tenant + SKU; adapters can assert this.
- When snapshots are tenant-public, `tenant + SKU` suffices for *identity*; if locale/currency/version change values, add them too.
- Controllers must never bypass the authorization use case to call `CachedProductReader` directly.
- Other beans must likewise be prevented (via package/module visibility or interfaces) from calling the raw cached reader on sensitive data.

### 6.4. Verifiable Behavioral Difference

Two calls by the same user:

```text
Request 1:
  AccessPolicy check      : 1 call
  ProductSource load      : 1 call (MISS)

Request 2:
  AccessPolicy check      : +1 call
  ProductSource load      : 0 extra calls (HIT)
```

**That is the target invariant:** skip *origin loading*, **never skip authorization**.

## 7. Key Design at Service Boundaries: Complete Identity Without Bloat

If a snapshot depends on:

```text
tenantId, sku, locale, currency, visibility
```

keying on `sku` alone is broken. Conversely, if a snapshot truly **does not** depend on locale, currency, or user, putting per-request attributes in the key fragments the cache, lowers hit rates, and wastes RAM.

Rule of thumb:

> **Include in the key exactly the inputs that alter the cached value; enforce non-skippable checks separately.**

### 7.1. Key Object for In-JVM Caffeine

```java
public record ProductKey(String tenantId, String sku) {
    public ProductKey {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("missing tenant");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("missing sku");
        }
    }
}
```

Shared `KeyGenerator` for the cached reader:

```java
import java.lang.reflect.Method;
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;

@Bean("productCacheKeyGenerator")
KeyGenerator productCacheKeyGenerator() {
    return (Object target, Method method, Object... args) -> {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "expected tenantId and sku");
        }
        return new ProductKey(
                (String) args[0],
                (String) args[1]);
    };
}
```

`ProductKey` uses component-based `equals/hashCode`, fitting **local Caffeine keys**. To store the same key in Redis, define an **explicit canonical byte/string encoding** rather than relying casually on `ProductKey.toString()`.

### 7.2. Keys Do Not Replace Authorization

Two users in the same tenant may hold different permissions. Even when `tenant + SKU` uniquely identifies the data, **`AccessPolicy` must still execute**.

If Users A and B see **different payloads** due to entitlements:

- Cache the common public snapshot and apply entitlements post-cache; **or**
- Partition the cache by stable permission scope; **or**
- Do not store personalized payloads in shared memory unless isolation is proven.

**Never place raw tokens, cookies, emails, or PII into keys.** Keys appear in logs, metrics, Redis diagnostics, and heap dumps.

### 7.3. Key Mismatch Across Read/Write/Evict

A read method takes 2 args while an update takes 3 args:

```text
read(tenantId, sku)               -> SimpleKey(tenantId, sku)
update(tenantId, sku, newPrice)   -> SimpleKey(tenantId, sku, newPrice)
```

Omitting explicit keys causes `@CachePut` to update a **different entry** from `@Cacheable`. Share one logical identity or one contract-bound `KeyGenerator`. Test that read, write, and evict touch the **exact same key**.

## 8. Cache Data Snapshots, Never Active Transactions or Live Entities

A repository/JPA entity may carry:

- Unloaded lazy associations.
- Mutable collections and dirty-tracking proxies.
- References to a persistence session.
- Object graphs far larger than the API needs.
- Sensitive internal fields that must not be shared.
- Fields mutated outside cache APIs.

Caching entities directly causes:

```text
Cache HIT -> returns shared object reference (local Caffeine)
         -> caller mutates value
         -> other requests observe unversioned state mutations
```

Instead, use **immutable DTOs/read models** built after the origin provides a consistent snapshot.

### 8.1. Load Data Within an Appropriate Read Consistency Boundary

When a snapshot combines Product + Category + Price:

- The source adapter must construct the snapshot per consistency requirements.
- If reading three tables separately causes read skew, use proper transaction isolation, snapshot versioning, or versioned aggregate queries.
- Caching never turns inconsistent source reads into consistent ones.

### 8.2. Never Put Side Effects Inside Cacheable Bodies

Anti-pattern:

```java
@Cacheable(cacheNames = "productSnapshot", key = "#p0")
public ProductSnapshot load(String sku) {
    auditRequiredBusinessEvent(sku);
    chargeQuota(sku);
    return repository.find(sku);
}
```

On cache hits, the entire body—including auditing and quota charging—is skipped. Actions **required on every request** must sit **outside the cache boundary** or run unconditionally regardless of hit/miss.

This includes not only authorization, but also rate accounting, compliance audits, fraud checks, and per-request consent checks.

### 8.3. Negative Results Can Be Cached When Modeled Explicitly

```java
public enum LookupStatus {
    FOUND, NOT_FOUND
}

public record ProductLookup(
        LookupStatus status,
        ProductSnapshot product,
        long sourceVersion
) {}
```

Store `NOT_FOUND` only when **the origin confirms absence**, never on timeouts, permission denials, or query failures. Negative markers usually need shorter TTLs than `FOUND` and invalidation on `CREATE`/`RESTORE`. With Caffeine, use a separate cache name or status-driven variable `Expiry`.

## 9. Cache at Query Boundaries, Never Command Boundaries

Command use cases carry mandatory actions:

```text
PATCH product price:
    validate command
    authorize write
    enforce optimistic locking
    update database
    append outbox event
    commit transaction
    return authoritative result
```

**Never place `@Cacheable` on command methods**; a hit would skip the mutation, validation, and side effects.

Commands may use `@CachePut` or `@CacheEvict` **when appropriate**, purely as **secondary steps following source-of-truth writes**.

### 9.1. Why Many Systems Prefer Evict Over Put

If an update returns `boolean`, `void`, or a command receipt, it carries no new snapshot:

```java
@CachePut(cacheNames = "productSnapshot", key = "#p0")
public boolean changePrice(String sku, long newPrice) {
    return repository.changePrice(sku, newPrice);
}
```

Here `@CachePut` writes a `boolean` into a cache expecting `ProductSnapshot`. Instead:

- Return the authoritative typed snapshot post-update and put conditionally; **or**
- Evict the exact key and let the query service reload on the next read.

### 9.2. One Write Does Not Auto-Invalidate Dependent Read Models

Changing a price can invalidate:

- `productSnapshot[SKU]`.
- `categoryList[category, page]`.
- `searchResult[filters, sort]`.
- `topProducts[category]`.
- `priceSummary[category]`.

When query boundaries cache aggregates and lists, each cache owner must know **which domain events invalidate it**. Placing caching at domain-clear query services makes this far easier to govern than scattering cache annotations on raw repository methods.

## 10. Spring AOP: Pick Boundaries Proxies Actually Intercept

Spring Cache normally uses **proxy-based AOP**. Annotations take effect only when calls cross a Spring-managed bean proxy's interceptor.

### 10.1. Self-Invocation Bypasses Caching

```java
@Service
public class ProductService {
    @Cacheable(cacheNames = "productSnapshot", key = "#p0")
    public ProductSnapshot load(String sku) {
        return repository.find(sku);
    }

    public ProductSnapshot getInside(String sku) {
        return this.load(sku);
    }
}
```

In common proxy mode, `this.load(sku)` bypasses the proxy, repeatedly hitting the repository without caching.

**Extracting the cached reader into its own bean** as in Section 6 both clarifies boundaries and eliminates self-invocation bugs.

### 10.2. Real Configuration Checks

- Is `@EnableCaching` active?
- Was the bean instantiated by Spring rather than `new`?
- Is the method interceptable under the active proxy mode (`private`/`final`/non-overridable risks)?
- Could multiple `CacheManager`/`CacheResolver` beans pick the wrong provider?
- Are annotations placed on classes/interfaces recognized by the proxy setup?
- Is the method synchronous, `CompletableFuture`, or reactive? Async/resolved-value caching semantics depend on Spring version.

**Never verify caching simply by spotting `@Cacheable` in code.** Write integration tests booting a Spring context and counting origin calls.

## 11. When to Use Annotations vs. a Cache Adapter

### 11.1. `@Cacheable` Fits When

- The read method is **pure-ish** relative to inputs and origin snapshots.
- Keys are stable and well-scoped.
- Fixed per-cache-name TTLs and capacities suffice.
- Method bodies contain no mandatory per-request side effects.
- A single provider/local cache meets the contract.
- Miss/error and null policies are simple.

```java
@Cacheable(
    cacheNames = "productSnapshot",
    keyGenerator = "productCacheKeyGenerator",
    unless = "#result == null"
)
public ProductSnapshot read(String tenantId, String sku) {
    return source.loadSnapshot(tenantId, sku);
}
```

### 11.2. A Cache Adapter Fits When

- You need Caffeine L1 → Redis L2 → DB sharing one TTL/version contract.
- You need **remaining hard TTL** derived from origin metadata rather than full TTL from fill time.
- You need conditional writes keyed on `sourceVersion`/generation to block stale refills.
- You need nuanced negative caching, single-flight, timeouts, circuit breakers, and fallbacks.
- You want separate metrics for L1 hits, L2 conditional hits, origin loads, and errors.
- Strict read-after-write, authorization consistency, or cross-pod invalidation is required.

Application port example:

```java
public interface ProductSnapshotQuery {
    ProductSnapshot getSnapshot(String tenantId, String sku);
}
```

Implementations may coordinate Caffeine and Redis internally while **domain use cases stay provider-agnostic**.

### 11.3. Never Force CompositeCacheManager Into an L1/L2 Protocol

`CompositeCacheManager` **selects one `CacheManager` returning a matching cache name**; it does not orchestrate:

```text
L1 miss -> L2 read -> origin load -> populate L2 and L1
```

If the first manager dynamically creates cache names, it always returns local caches and hides Redis completely. Real two-tier caching requires an adapter explicitly defining **read ordering, write/invalidation propagation, fallbacks, TTLs, and versioning**.

## 12. Designing Caffeine L1 and Redis L2 at the Right Boundary

```mermaid
flowchart TD
    U[ProductQueryUseCase: auth always runs] --> Q[ProductSnapshotQuery port]
    Q --> A{Caffeine L1 valid?}
    A -->|HIT| R[Immutable snapshot]
    A -->|MISS| B{Redis L2 value valid?}
    B -->|HIT| C[Populate L1 with remaining freshness]
    C --> R
    B -->|MISS| D[Single-flight / origin limiter]
    D --> E[(Authoritative source)]
    E --> F[Snapshot + sourceVersion + deadline]
    F --> G[Conditional publish to L2 and L1]
    G --> R
    R --> V[Per-request projection/response]
```

Keep **multi-tier orchestration** inside the adapter/query boundary, never inside controllers.

### 12.1. Generalized Read Flow

```text
readSnapshot(tenantId, sku):
    identity = canonicalize(tenantId, sku)

    l1 = caffeine.getIfPresent(identity)
    if freshAndValid(l1):
        return l1

    l2 = redis.get(identity)
    if freshAndValid(l2):
        populateL1WithRemainingLifetime(identity, l2)
        return l2

    return singleFlight(identity, () -> {
        budget = originLimiter.acquireWithinDeadline()
        if !budget:
            return allowedFallbackOrError()

        snapshot = source.loadAuthoritative(identity)
        validateIdentityVersionDeadline(snapshot)

        publishL2Conditionally(identity, snapshot)
        populateL1WithRemainingLifetime(identity, snapshot)
        return snapshot
    })
```

**This is pseudocode**, not a built-in `populateL1WithRemainingLifetime` API in Spring or Caffeine. Implement variable TTL/`Expiry` checks and real concurrency controls explicitly.

### 12.2. L1 and L2 Have Separate Memory Scopes

| Caffeine L1 | Redis L2 |
| --- | --- |
| Inside one JVM/process | Network-shared across pods |
| Extremely fast hits | Incurs network latency |
| Memory multiplies per pod | Centralized / sharded per deployment |
| Lost on pod restart | Governed by Redis topology/persistence |
| Local `invalidate` | Redis `DEL` does not auto-clear L1s |
| Caffeine `maximumSize`/`Expiry` | Redis `maxmemory`/`EXPIRE` |

An update on Pod A does not auto-invalidate Pod B's Caffeine cache. If Redis holds v42 while Pod B retains L1 v41, B keeps serving stale entries **without ever checking Redis**. That is a multi-instance coherence challenge, never fixed by moving annotations to controllers.

## 13. TTL and Freshness Tie to the Origin, Not Cache Placement

Suppose:

```text
T0    Redis L2 caches product v41 from origin, hard deadline T0+5m
T+4m  New pod reads Redis and writes to Caffeine L1
T+5m  Per origin contract, v41 is no longer valid
```

If L1 applies `expireAfterWrite(5m)` starting at T+4m, it can keep serving v41 until T+9m **unless deadline checks or invalidations stop it**.

Distinguish:

- **Local entry TTL:** age since Caffeine write.
- **Redis key TTL:** Redis expiration, which may already be partially elapsed before L1 reads it.
- **Source freshness deadline:** contract limit from authoritative origin validation.
- **Business version:** authoritative update sequence.

### 13.1. Remaining TTL Rule

```text
remainingHardTtl =
    max(0, sourceDeadline - authoritativeClockNow)

l1EffectiveTtl =
    min(l1ConfiguredMaxTtl, remainingHardTtl)
```

Caffeine `expireAfter(Expiry)` calculates durations from entry metadata. When fixed TTLs prevent per-entry durations, **enforce hard deadlines on reads** or pick a more capable adapter.

Never subtract `System.nanoTime()` directly from Unix epoch millis: Caffeine `Ticker` uses arbitrary monotonic nanoseconds while epoch deadlines use wall-clock time with units and time zones.

### 13.2. TTL Does Not Replace Invalidation

If the database commits v42 at T+1m while cached v41 expires at T+5m, surfacing new prices sooner requires invalidation events or version revalidation.

**An unexpired cache entry is not proof of accuracy.**

## 14. Command Transaction Boundaries and Post-Commit Invalidation

A clean command layout:

```text
ProductCommandUseCase
    |
    +-- authorize write / validate domain
    +-- update authoritative database in transaction
    +-- insert durable outbox event in same transaction
    +-- commit
              |
              v
     Event dispatcher / consumer
              |
              +-- invalidate productSnapshot tenant+sku
              +-- invalidate dependent list/search caches
              +-- propagate to L1 instances / Redis
```

### 14.1. Why Caching Inside a DB Transaction Is Unsafe by Default

If cache puts execute **before commit**, rollbacks leave unaccepted values cached. If commits succeed and cache writes fail, DB and cache diverge. If two writers finish out of order, unconditional puts regress versions.

| Timeline | Possible Outcome |
| --- | --- |
| Cache put v42 → DB rolls back | Cache holds v42 while origin stays v41 |
| DB commits v42 → crash before evict | Cache stays at v41 |
| DB commits v43 → put v43 → late put v42 | Cache reverts to v42 |
| DB commits v42 → event delayed/lost | Some pods keep serving v41 |

`@Transactional` and `@CachePut` **do not form a shared ACID transaction** across the database and Redis/Caffeine.

### 14.2. TransactionAwareCacheManagerProxy Helps Partially

Spring's `TransactionAwareCacheManagerProxy` integrates supported `put`/`evict` calls with transaction synchronization to **defer until after commit** when a Spring transaction is active.

This prevents rolled-back transactions from polluting caches, yet **does not make DB + cache updates atomic**, lacks durable crash retries, does not notify sibling JVMs, and does not stop out-of-order stale refills.

### 14.3. Durable Outbox When Distributed Delivery Is Mandatory

When invalidation events must survive crashes:

1. Persist **domain mutation + outbox record in one DB transaction**.
2. Dispatcher/CDC emits events post-commit with retries and monitoring.
3. Consumers handle duplicate deliveries idempotently.
4. Invalidate L1/L2 by key, group, `sourceVersion`, or generation.
5. Readers validate hard freshness when required by the domain.

`@TransactionalEventListener(phase = AFTER_COMMIT)` works well for in-process post-commit callbacks, yet **does not equal a durable outbox**. Smaller systems accepting eventual consistency and short TTLs may choose simpler options per SLA.

## 15. Invalidation Boundary: Who Owns Dependent Caches?

The **domain owner** must understand an event's full blast radius:

```text
ProductPriceChanged(tenant, sku, oldCategory, newCategory, sourceVersion)
    |
    +-- Product detail cache: invalidate tenant+sku
    +-- Category lists: invalidate affected groups
    +-- Search queries: advance generation / index revision
    +-- Aggregates: invalidate price summaries / rankings
    +-- Per-pod L1: notify and enforce version guard
```

Never scatter `cacheManager.getCache(...).evict(...)` across controllers. Controllers know only single HTTP calls; domain changes also originate from batch imports, message consumers, and admin tools.

### 15.1. When Simple @CacheEvict Fits

```java
@CacheEvict(
    cacheNames = "productSnapshot",
    keyGenerator = "productCacheKeyGenerator"
)
public void invalidate(String tenantId, String sku) {
    // Local/provider invalidation when called via Spring proxy.
}
```

Suitable for single-key caches mutated inside the same service when local/TTL semantics suffice.

**Never mistake** this annotation for a cluster-wide broadcast or a database transaction.

### 15.2. When Generation/Versioned Keys Are Needed

Search results span millions of filter/page combinations whose exact keys are hard to enumerate. A domain/category/index generation bumps readers to a fresh namespace, letting old-generation keys expire naturally.

Generations still require consistent reads: losing control keys or letting stale writers populate new namespaces requires version/fencing controls. Never scan `KEYS pattern*` on large production Redis as a default invalidation strategy.

### 15.3. Preventing Stale Refills

```text
T1 Loader A reads origin v41, runs slowly
T2 Origin commits v42 + invalidates cache
T3 Loader B reads and publishes v42
T4 Loader A finishes, tries putting v41
```

Evicting at T2 is insufficient if A can put v41 at T4. When version regression is forbidden, enforce **conditional publishing by `sourceVersion`**, generations/tombstones, or origin revalidation. Dedicated cache adapters enforce such invariants far more cleanly than scattered `cache.put` calls.

## 16. Cache Boundaries and Cache Stampedes

Misses incur more than single-read costs: when hot keys expire or L1/L2 clear together, concurrent requests surge to the origin.

### 16.1. @Cacheable(sync=true) Within One JVM

```java
@Cacheable(
    cacheNames = "productSnapshot",
    keyGenerator = "productCacheKeyGenerator",
    sync = true
)
public ProductSnapshot read(String tenantId, String sku) {
    return source.loadSnapshot(tenantId, sku);
}
```

When supported via `Cache.get(key, Callable)`, Caffeine lets concurrent threads for the same key **share one computation within that cache/JVM**.

Caveats:

- `sync=true` does not provide **distributed single-flight** across pods.
- Does not bound loader counts when **distinct keys** miss simultaneously.
- Carries annotation limits (e.g., incompatible with `unless` or multi-cache ops); verify per Spring version.
- Loading once does not guarantee the origin returned the newest version.
- Failing/timed-out loaders still need fallbacks and backpressure.

### 16.2. Origin Protection Inside the Cache Adapter

Pair with:

- **Per-key single-flight** at the appropriate scope.
- **Global concurrency limits** shielding the origin.
- **Rate limits** by QPS, tenant, or upstream service.
- **Bounded queues**, deadlines, and circuit breakers.
- TTL jitter staying **within freshness budgets**.
- Rate-limited hot-key prewarming after deploys or Redis restarts.
- Jittered retries/backoff without endless loops on failing origins.

If 10,000 distinct keys miss together, per-key single-flight **eliminates zero of those 10,000 loads**; you still need origin budgets.

### 16.3. Never Put Business Locks Inside @Cacheable Bodies

If every request needs a quota check or transactional lock, keep it outside skippable code. Loader coalescing locks belong inside the cache adapter; business locks belong to domain/application invariants.

## 17. Designing Fail-Open vs. Fail-Closed Per Read Path

Caching is an optimization; when failures strike:

```text
Caffeine HIT:
    return valid snapshot

Caffeine MISS, Redis TIMEOUT:
    fall back to authoritative source (if allowed and within budget)
    or return controlled error

Redis HIT with decode error or invalid sourceVersion:
    reject cache candidate, emit telemetry, reload or fail safe

Authoritative source TIMEOUT:
    never cache as NOT_FOUND
    serve stale only if domain contract allows
```

### 17.1. Redis Error Is Not Cache Miss

- **MISS:** key absent or expired.
- **ERROR:** Redis unreachable, corrupted codec, network timeout, or ACL failure.
- **STALE:** payload present yet fails hard freshness or version checks.

Lumping all three into one `miss` counter makes outage dashboards look normal. Fallback logic differs too: Redis errors trigger circuit breakers, whereas genuine misses invoke origin loaders.

### 17.2. Authorization Must Fail Safe

When the authorization provider fails, never serve private snapshots merely because a cache hit succeeded. Permission caches need their own identity, TTL, and revocation semantics. High-security or financial decisions require authoritative checks or guarantees stronger than TTL.

### 17.3. Never Emit Critical Business Events from Removal Listeners

Caffeine removal listeners help telemetry, not durable transaction logging. Never rely on eviction/expiration callbacks to "emit a business event reliably once". Business events belong at the command/outbox boundary.

## 18. Scoping Caches for Tenant, Locale, and Personalization

Data layering model:

```text
Shared product snapshot (tenant + SKU + sourceVersion)
        |
        +-- localized presentation (locale)
        +-- personalized price (customer segment)
        +-- authorization/visibility (caller)
        +-- requestId/tracing headers (request)
```

Architectural options:

**Option A — Cache shared core:** store only the non-personalized snapshot, applying locale, pricing, and visibility at an always-executed boundary.

**Option B — Cache scoped projections:** key by `tenant + sku + locale + currency + visibilityGroup` when those inputs fully determine output and combinatorial cardinality stays bounded.

**Option C — Do not cache sensitive presentation:** when data is highly personal, rapidly changing, or permissions cannot be safely encoded in keys.

### 18.1. Cardinality Explosion Cost

Suppose:

```text
10,000 SKUs × 10 locales × 3 currencies × 20 segments
= 6,000,000 key combinations
```

That is a **hypothetical combinatorial ceiling**, not necessarily live active keys. Caching every combination fragments hit rates and balloons memory.

Caching the shared core and personalizing afterward works far better **provided** the shared core is safe and authorization never gets bypassed.

### 18.2. Keep Cache Identity Consistent Across All Paths

For permission-related data:

- Never normalize tenant/SKU in ways that introduce collisions.
- Never use raw `Principal.toString()` or access tokens as keys.
- Never attach PII to metric labels or raw key logs.
- Ensure refresh, update, and invalidation share the exact identity contract.
- Handle permission revocation across cached copies on all pods.

## 19. Testing Spring Proxies: Prove Cache Skips Only Origin Loads

This is the single most important boundary test.

### 19.1. Scenarios to Verify

```text
1. User A is authorized for t1/SKU-123.
2. First read calls source.loadSnapshot once.
3. Second read with same key makes ZERO extra source calls.
4. AccessPolicy runs twice: once per request.
5. Unauthorized User B gets DENY even with key warm in cache.
6. Tenant t2 with the same SKU never receives t1's entry.
```

### 19.2. Concise Java/Spring Test Example

Using the types, beans, and `productCacheKeyGenerator` from Sections 6–7:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = ProductQueryBoundaryTest.Config.class)
class ProductQueryBoundaryTest {
    @Configuration
    @EnableCaching
    static class Config {
        @Bean
        ProductSource source() {
            return mock(ProductSource.class);
        }

        @Bean
        AccessPolicy accessPolicy() {
            return mock(AccessPolicy.class);
        }

        @Bean
        CachedProductReader cachedReader(ProductSource source) {
            return new CachedProductReader(source);
        }

        @Bean
        ProductQueryUseCase query(
                AccessPolicy policy, CachedProductReader reader) {
            return new ProductQueryUseCase(policy, reader);
        }

        @Bean
        CacheManager cacheManager() {
            CaffeineCacheManager manager =
                    new CaffeineCacheManager("productSnapshot");
            manager.setCaffeine(Caffeine.newBuilder()
                    .maximumSize(100)
                    .recordStats());
            return manager;
        }

        // Matches key generator bean from Section 7.
        @Bean("productCacheKeyGenerator")
        org.springframework.cache.interceptor.KeyGenerator keyGenerator() {
            return (target, method, args) ->
                    new ProductKey(
                            (String) args[0],
                            (String) args[1]);
        }
    }

    @Autowired ProductQueryUseCase query;
    @Autowired AccessPolicy policy;
    @Autowired ProductSource source;

    @Test
    void authorizationRunsOnHitButSourceDoesNot() {
        ProductSnapshot v42 = new ProductSnapshot(
                "t1", "SKU-123", "Keyboard", 42L, 1000L);

        when(source.loadSnapshot("t1", "SKU-123"))
                .thenReturn(v42);

        assertEquals(v42, query.getProduct("u1", "t1", "SKU-123"));
        assertEquals(v42, query.getProduct("u1", "t1", "SKU-123"));

        verify(policy, times(2))
                .assertCanRead("u1", "t1", "SKU-123");
        verify(source, times(1))
                .loadSnapshot("t1", "SKU-123");
    }
}
```

This illustrates testing with the defined types, Spring Test, Caffeine, and Mockito. In full suites, clear caches and reset mocks—or isolate contexts—between tests.

### 19.3. Test Denied Callers Even with Warm Caches

Stub `AccessPolicy` to throw for a denied user:

```java
doThrow(new SecurityException("denied"))
    .when(policy)
    .assertCanRead("u2", "t1", "SKU-123");

assertThrows(
    SecurityException.class,
    () -> query.getProduct("u2", "t1", "SKU-123"));
```

Crucially, **never invoke the cached reader after DENY**, ensuring warm entries never leak snapshots. Test non-HTTP entry points such as message consumers as well if use cases are shared.

## 20. Boundary and Consistency Test Matrix

| Scenario | Pass Condition |
| --- | --- |
| Same key, same scope, 2 reads | 1 origin load, 2 authorization checks |
| Caller receives DENY on hot key | No cached snapshot disclosed |
| Same SKU, different tenants | Entries remain strictly isolated |
| Locale/currency changes output | Key or post-cache projection matches contract |
| Self-invoked read method | Test catches bypassed proxy |
| Bean instantiated via `new` | Annotations are not assumed active |
| Read/write keys differ in arg counts | Golden tests catch key drift |
| Origin snapshot holds JPA lazy fields | Only valid immutable DTOs cached |
| Null / not-found | Dedicated negative wrapper/TTL; timeouts never cached as `NOT_FOUND` |
| Expired Caffeine entry | Reads never serve expired entries |
| L1 miss, L2 hit | L1 populated with remaining hard TTL |
| DB commit v42 while Pod B holds L1 v41 | Events/versions/TTLs bound staleness within SLA |
| Loader v41 finishes after commit v42 | Conditional publishing blocks version regression |
| DB rollback | No uncommitted data cached per design |
| DB commit, cache put fails | Retries/reconciliation/fallbacks instrumented |
| Price update alters search rankings | Dependent read models invalidated |
| Redis outage | Errors separated from misses; origin protected |
| Concurrent same-key requests | Single-flight coalescing within actual scope |
| 10,000 distinct keys miss | Rate/concurrency limiters uphold origin budget |
| Scale out from 4 to 12 pods | Cold L1 impact and Redis QPS measured |
| Permission revocation | Unauthorized readers never receive cached data |
| Namespace-wide cache clear | Origin burst stays within budget |
| Code changes key/serializer | Version/migration prevents decode failures |
| Metrics taken from one pod | Dashboard never mistakes single-pod stats for fleet hit rate |

### 20.1. Essential Fault Injections

1. Redis timeout after L1 miss.
2. Database query returning stale version from replica lag.
3. DB commit succeeded yet invalidation event delayed or replayed.
4. Updates v42/v43 finishing out of order.
5. Cold-start caches after rolling deploy.
6. Large payloads raising memory/GC pressure.
7. Auth provider DENY and timeouts while cache is warm.

**Evaluate outcomes on both correctness and performance**, never "HTTP returned 200" alone.

## 21. Observing Cache Boundaries Accurately

Multi-tier paths must reveal **which work was skipped**.

Illustrative application-defined metrics:

```text
product_query_requests_total
product_authorization_allow_total
product_authorization_deny_total
product_l1_hit_total
product_l1_miss_total
product_l2_hit_total
product_l2_miss_total
product_l2_error_total
product_origin_load_total
product_origin_load_duration_seconds
product_cache_decode_error_total
product_cache_stale_rejected_total
product_cache_invalidation_lag_seconds
```

Names are **instrumentation suggestions**, not guaranteed out-of-the-box Spring Boot/Caffeine metrics.

### 21.1. Measure Ratios with Exact Denominators

- `L1 hit rate` = L1 hits / (L1 hits + L1 misses) over the same window.
- `L2 conditional hit rate` = L2 hits / (L2 hits + L2 misses) for requests **that reached L2 and received valid responses**.
- `Origin call rate` = actual origin calls after single-flight/retries, never blindly inferred from L1 misses.
- `Authorization check count` must scale with all checked requests, including L1 hits.

When attempt counts are zero, report **N/A** rather than 100% from zero-division bugs.

### 21.2. Additional Measurements

| Metric | What It Proves |
| --- | --- |
| Per-cache Caffeine hit/miss | Is local caching sparing origin loads? |
| Redis L2 QPS/latency | Are L1 misses straining the next tier? |
| Origin QPS + p95/p99 | Is the origin adequately shielded? |
| API p50/p95/p99 latency | Are end users seeing real speedups? |
| Heap/RSS, GC pause p99 | Are memory/GC costs acceptable? |
| Removal causes: SIZE/EXPIRED | Are misses driven by capacity or TTL? |
| Cache entry count/weight | Are size budgets respected? |
| Stale served / version regressions | Is correctness preserved? |
| Invalidation lag | Are pods receiving events promptly? |
| Auth denies on hot caches | Are permissions never skipped? |
| Cold-start time to useful hit rate | How do autoscaling and deploys behave? |

### 21.3. Common Measurement Pitfalls

- Per-JVM Caffeine stats count cache operations, not HTTP requests.
- Never average hit rates across pods with different traffic volumes: sum hits and lookups first, then divide.
- Never use high-cardinality raw keys, tenant IDs, user IDs, or emails as metric labels.
- Never log `cache.put.success` inside a `@Cacheable` method body assuming the interceptor already wrote it; instrument adapters/providers directly.
- Never call a cache "good" purely from hit rate if staleness, PII leaks, or p99/GC breach limits.

## 22. Balancing Performance and Responsibility: Quantitative Example

Suppose an endpoint serves 2,000 requests/s:

```text
Authorization/per-request checks: 1 ms
Read model origin load:          25 ms
Response mapping:                 2 ms
Cache hit lookup:                0.2 ms
Same-scope cache hit ratio:      80%
```

Numbers are **simulated** for illustration, not benchmarks.

With caching placed at the read-model boundary:

```text
Cache HIT:
    auth 1 ms + cache 0.2 ms + mapping 2 ms ≈ 3.2 ms

Cache MISS:
    auth 1 ms + cache 0.2 ms + origin 25 ms + mapping 2 ms ≈ 28.2 ms

Estimated mean:
    0.8 × 3.2 + 0.2 × 28.2 ≈ 8.2 ms
```

This omits queuing, serialization, GC, network hops, and variance, yet shows **you can cut most origin-load latency without caching authorization**.

Wrapping the whole use case including authorization might shave another millisecond on hits while **skipping permission checks**—an unacceptable optimization.

### 22.1. Latency Is Not the Only Goal

Quadrupling cache size to gain 3 percentage points of hit rate while hurting p99 via GC and widening stale reads via longer TTLs is a bad trade-off.

Multi-objective priority:

```text
Correctness and security invariants -> mandatory
Freshness SLO                       -> mandatory
Origin/resource budgets             -> constraints
User latency p95/p99                -> target
Cache hit rate                      -> intermediate signal
```

## 23. Refactoring Code Caching at the Wrong Layer

Common flawed pattern:

```java
@RestController
class ProductController {
    @Cacheable(cacheNames = "productResponse", key = "#sku")
    @GetMapping("/products/{sku}")
    ProductResponse get(
            @PathVariable String sku,
            Principal principal) {

        accessPolicy.assertCanRead(principal.getName(), sku);
        ProductEntity entity = repository.find(sku);
        return mapper.toResponse(entity, principal);
    }
}
```

**Problems:**

- Annotation wraps authorization.
- Key lacks tenant/scope.
- Response may be personalized per principal.
- Controller couples directly to repository.
- Entity likely loads extra fields needed elsewhere.
- Invalidation gets tied to HTTP endpoints instead of domain owners.

### 23.1. Refactored Design

```text
ProductController
  -> ProductQueryUseCase.getProduct(actor, tenant, sku)
       -> AccessPolicy.assertCanRead(actor, tenant, sku)
       -> CachedProductReader.read(tenant, sku)
            -> ProductSource.loadSnapshot(tenant, sku) on MISS
       -> PresentationService.toResponse(snapshot, actor, locale)
```

**Scope caveat:** if `PresentationService` fetches other sensitive or cacheable data, it needs its own contract too; overall authorization still runs unconditionally.

### 23.2. Safe Refactoring Steps

1. **Inventory** every response field: public, tenant-scoped, per-user, or ephemeral.
2. Identify mandatory per-request steps: auth, quota, audit, consent.
3. Extract an **immutable read model** for reusable data.
4. Define canonical keys, cache names, and authoritative origins.
5. Place `@Cacheable` on a dedicated query reader bean or explicit cache adapter.
6. Keep authorization in the use case **outside the cacheable method**.
7. Move invalidation to domain event/command owners.
8. Add unit/integration tests for keys/permissions, hits/misses, and origin calls.
9. Roll out shadow metrics or feature flags where needed to compare correctness and latency.
10. Monitor staleness, cache errors, heap/GC, QPS, and p99 after rollout.

Avoid changing key schemas, TTLs, serializers, and topology all at once without staged tests and rollback; otherwise debugging staleness or overload becomes guesswork.

## 24. Common Boundary-Design Bugs

| Bug | Consequence | Fix |
| --- | --- | --- |
| `@Cacheable` wraps authorization | Hits skip permission checks | Split always-run use case from cached reader |
| Caching per-user HTTP responses by SKU | Personalized data leaks/corrupts | Cache shared snapshot; personalize per request |
| Caching commands/updates with `@Cacheable` | Hits skip business writes | Cache reads only; pair writes with safe evict/put |
| Scattering cache logic in controllers | Duplicated keys/TTLs/invalidation | Centralize in query service or cache adapter |
| Caching mutable JPA entities | Lazy/mutable races, bloated graphs | Use immutable DTO snapshots |
| Read/update use different keys | Updates never refresh reads | Share one logical key contract |
| Missing tenant/locale/visibility in key | Wrong data scope served | Include all payload-affecting dimensions |
| Cramming excess user fields into keys | High cardinality, low hit rate | Separate shared data from per-request fields |
| Calling `this.cachedMethod()` | Spring proxy bypassed | Separate beans or explicit adapter |
| Expecting `@CacheEvict` on Pod A to clear Pod B | Local Caffeine falls out of sync | Cross-pod events, versions, or generations |
| Using `CompositeCacheManager` as L1/L2 | Selects one manager by cache name | Explicit multi-tier read/write adapter |
| Resetting full TTL when copying L2→L1 | Extends origin staleness | Apply remaining hard freshness TTL |
| Treating `@Transactional` + `@CachePut` as atomic | Cache diverges from DB | After-commit/outbox, TTL, reconciliation |
| Putting snapshot v41 after v42 | Version regression | Conditional publish via `sourceVersion` |
| Invalidating detail only | Lists, searches, rankings stay stale | Dependency invalidation |
| Single-JVM single-flight only | Multi-pod/distinct-key bursts overload origin | Global source rate/concurrency limits |
| Treating Redis ERROR as MISS | Masks outages, amplifies retries | Classify HIT/MISS/ERROR/STALE |
| Using null for `NOT_FOUND` and timeouts | Caches false absences | Explicit status wrapper + negative TTL |
| Measuring hit rate alone | Misses security/stale/GC issues | Track correctness + latency + resources |
| Emitting business events from removal listeners | Events drop or lag | Command/outbox boundary emits domain events |

## 25. Boundary-Placement Decision Checklist

Before adding annotations or cache clients, answer:

1. **Who owns the data?** Where is the source of truth, and which events change snapshots?
2. **What is the cache unit?** Row, aggregate, query DTO, response, or pure calculation?
3. **Which steps must run on every request?** Authentication, authorization, quota, audit, tracing?
4. **Do values hold personalized or sensitive fields?** Can the shared part be separated?
5. **Do keys capture complete identity?** Tenant, locale, currency, visibility, version, and filters?
6. **Is there a reliable `sourceVersion`/deadline?** Does TTL stay within the freshness SLO?
7. **Does the cached method body have side effects?** Extract them if so.
8. **Will Spring proxies intercept all calls?** Check self-invocation, visibility, async, and managers.
9. **Are there multiple tiers or pods?** Who publishes and invalidates each tier?
10. **How do write transactions interact on commit/rollback?** Is after-commit or outbox needed?
11. **Are there dependent lists or search results?** Who computes invalidation dependencies?
12. **Can concurrent stale loaders overwrite newer versions?** Is fencing/generation needed?
13. **How are misses and outages handled?** Are fallbacks, limiters, and circuit breakers ready?
14. **At 10× pod scale, how does fleet L1 RAM grow?** What is the cold-start origin budget?
15. **Do tests prove key invariants?** Hits never skip auth, cross-tenant isolation, rollbacks, staleness?
16. **Do metrics prove net value?** Origin QPS, p99, heap/GC, staleness, and error outcomes?
17. **Are migration and rollback plans ready?** Key schemas, TTLs, providers, configs?
18. **If caching were removed completely, would business logic still be correct?** If not, verify whether this is really an optimization cache rather than a required state store.

A sound boundary **minimizes skippable work cleanly** while keeping mandatory checks and data ownership in the right hands.

## 26. Case-Study Exercise

An e-commerce platform runs **12 Spring Boot pods**, each with Caffeine L1 sharing Redis L2, backed by a catalog database. A controller method currently looks like:

```java
@Cacheable(cacheNames = "productResponse", key = "#sku")
public ProductResponse getProduct(
        String sku, UserPrincipal user, String tenantId, String locale) {

    accessPolicy.assertCanView(user, tenantId, sku);
    ProductEntity product = productRepository.load(tenantId, sku);
    return productMapper.toResponse(product, user, locale);
}
```

Observed issues:

- User B occasionally receives responses cached from User A's request.
- Same SKU exists in two tenants with different content.
- Methods succeed on MISS, yet on HIT certain business checks vanish.
- Price updates from batch imports do not trigger controller invalidation.
- Redis L2 holds v43 while one pod keeps returning Caffeine L1 v41.
- A slow v42 loader finishes after v43 was published.
- Newly deployed pods with cold L1s spike origin QPS.
- The team looks only at a 95% hit rate and declares caching "great".

### 26.1. Questions

1. In the current method, which steps get skipped on a `@Cacheable` HIT, and why is that dangerous?
2. Why is keying only by `sku` broken with multiple tenants and per-user responses?
3. Should we cache **`ProductEntity`**, an **immutable `ProductSnapshot`**, or the entire **`ProductResponse`**? State the criteria.
4. Design a two-bean boundary (`ProductQueryUseCase` and `CachedProductReader`) so authorization always runs.
5. If snapshot DTOs depend on `locale` but not `user`, what belongs in the key and what stays per-request?
6. If two users have permission to see the exact same snapshot, should `userId` still be put in the key?
7. Why might `this.cachedMethod(...)` inside the same bean disable caching?
8. When does `@Cacheable` suffice vs. needing an explicit cache adapter?
9. Why does `CompositeCacheManager` not automatically orchestrate Caffeine L1 → Redis L2?
10. If Redis L2 holds snapshot v41 aged 4 out of 5 allowed minutes, what maximum TTL may L1 receive?
11. When batch imports commit v43, should invalidation hang off controllers or domain-owner events?
12. Beyond product detail, what other caches likely need invalidation on price changes?
13. If Loader A (v42) completes after B publishes v43, what prevents regression?
14. On Redis TIMEOUT, may we count it as a cache MISS and report normal hit metrics?
15. What does `@Cacheable(sync=true)` protect—and fail to protect—across 12 pods?
16. Why is caching immutable snapshots safer than caching mutable JPA entities?
17. If `accessPolicy` returns DENY on a hot key, how many origin loads should run, and may the cached HIT be returned?
18. Propose three integration tests covering authorization, key isolation, and Spring proxies.
19. Propose four fault/race tests covering DB commit/invalidation, Redis errors, stale refills, and cold starts.
20. List at least eight metrics covering both correctness and performance.

### 26.2. Reference Solutions

1. On HITs, Spring skips **the entire method body**, including authorization and response mapping—a security flaw.
2. `sku` omits tenant; per-user and locale variants must be keyed or personalized outside the cache.
3. Usually cache an immutable, clearly scoped snapshot; cache full responses only if genuinely shareable, keyed/varied properly, and free of request-only fields.
4. The use case always calls `accessPolicy.assertCanView` first, then calls the proxied cached reader bean only to load snapshots on MISS.
5. Include `locale` in the snapshot key if cached content varies by locale; otherwise map locale post-cache. Always apply user-specific fields after auth.
6. No—when payloads are identical and auth always runs, adding `userId` fragments the cache needlessly.
7. Self-invocation bypasses proxies in standard proxy mode; extract beans or use explicit adapters.
8. Annotations fit simple reads; adapters fit L1/L2, per-entry TTLs, version CAS, conditional publishing, and complex fallbacks.
9. Composite picks one `Cache` by name from managers without implementing per-key multi-tier read-through.
10. **At most ~1 minute** per the source hard deadline; never reset to a fresh 5 minutes upon copying.
11. Domain events/outbox after commit, independent of which HTTP controller received traffic.
12. Category lists, search results, rankings, price summaries, and dependent facets/aggregates.
13. Conditional publishing by `sourceVersion`/generation/fencing, or authoritative reads/reconciliation per policy.
14. No. `ERROR` differs from `MISS`; track separate metrics and apply fallback limiters.
15. Coalesces same-key misses within one supporting JVM/provider; does not coordinate across 12 pods or cap 50,000 distinct keys.
16. Immutable snapshots avoid out-of-band mutations, simplify versioning/serialization, and drop lazy entity graphs.
17. Zero origin loads because DENY runs before the reader; never return cached payloads to unauthorized callers.
18. Two HITs still invoke auth twice; identical SKU across tenants stays isolated; `ApplicationContext` tests expose proxy vs. self-invocation.
19. Delayed/replayed events, Redis timeouts, v42 finishing after v43, rolling deploy cold L1 + origin limiters.
20. Auth denies, L1/L2 hits/misses/errors, origin loads, origin p99, API p95/p99, heap/GC, stale served/version regressions, invalidation lag, TTL/deadline breaches, and cache put/evict errors.

## Remember

**Placing cache logic at the right service boundary means skipping only genuinely reusable work.** In many Spring apps, the best fit is a **query service or cache adapter owning immutable read models**, while application use cases enforce **authorization, quotas, audits, and per-request checks** on every invocation. Because `@Cacheable` skips the entire method body on HITs, never trap mandatory checks inside that body. Combine **stable scoped keys**, Spring proxy tests, origin versions/deadlines, and domain-owned invalidation. With Caffeine L1 and Redis L2, build explicit read-through, remaining-TTL capping, distributed invalidation, and stale-refill guards—`CompositeCacheManager` and bare annotations do not create distributed consistency. Judge cache boundaries by **correctness and security first**, then hit rates, origin QPS, p95/p99, heap/GC, and operational cost—never trading away accurate data just to save one origin call.
