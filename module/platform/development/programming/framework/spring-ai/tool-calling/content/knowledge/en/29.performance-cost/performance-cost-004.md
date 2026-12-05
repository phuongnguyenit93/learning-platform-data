# Caching Read-Only Results by Data, Identity, and TTL

A Spring AI tool can be called multiple times by the model to read the same order, product details, or business rules. Each repeated call can cost a database query, an HTTP request, external service latency, and operational expense. Caching can reduce this cost, but if you use an overly simple cache key like `orderId`, one tenant's result could be returned to another tenant; if there is no expiration, the model might rely on stale data to advise or make wrong decisions.

The central principle of this lesson:

> **Cache only genuinely read-only results; keys must capture every piece of data and identity scope determining the result; caches must have appropriate TTLs and invalidation mechanisms; authorization must still be checked on a cache hit.**

This lesson belongs to the *Performance and Cost* chapter of Spring AI Tool Calling. Examples use Spring AI 2.1.0 together with Spring Cache, Caffeine, and Spring Data Redis. The goal is not to cache every model answer, but to optimize `@Tool` / `ToolCallback` calls that retrieve business data while preserving access control and data freshness.

## 1. Where Does Caching Sit in a Tool-Calling Loop?

When using `ChatClient` with `ToolCallingAdvisor`, the model proposes a tool name and JSON arguments. Spring AI locates the `ToolCallback`, runs application code, and appends the tool result to history so the model can generate the next response. `ToolContext` carries internal data such as tenant, actor, and request scope without sending those values to the model.

A favorable place to cache is the **read service**, positioned after authorization checks and before an expensive query:

~~~mermaid
flowchart TD
    A[User request] --> B[ChatClient + ToolCallingAdvisor]
    B --> C[Model selects read-only tool]
    C --> D[ToolCallback + JSON arguments]
    E[ToolContext tenant / actor] --> D
    D --> F[Validate input + check current permissions]
    F --> G[Cache key: data + identity + variant]
    G --> H{Cache hit and still valid?}
    H -- Yes --> I[Read-only snapshot]
    H -- No --> J[Authorized read service / API]
    J --> K[Build snapshot + cache with TTL]
    K --> I
    I --> L[Tool result]
    L --> M[Model generates answer]
~~~

Returning a cached `OrderSnapshot` does not mean the model stops generating tokens. The tool result is still fed back to the model through the normal orchestration loop; the direct benefits are lower latency, fewer downstream requests, API rate-limit relief, or reduced data-access cost. Model tokens decrease only if you also shorten the tool result, reduce tool calls, or change prompting strategy.

### Distinguishing Cache Layers

| Layer | Cached value | Advantages | What must be protected |
|---|---|---|---|
| Service-read cache | DTO/snapshot from database or API | Easy to define keys, authorization, TTL, and invalidation | Must invoke via Spring proxy and check permissions before cache lookup |
| ToolCallback-result cache | Serialized `String` returned by the tool | Can reuse formatter or tool output repeatedly | Hard to govern context, version, and sensitive outputs if keys are too coarse |
| HTTP/client cache | Downstream responses with `ETag`/`Cache-Control` | Leverages upstream caching capabilities | Must still respect tenant, credentials, `Vary`, and access permissions |
| Model response cache | Natural-language model answer | Can avoid model calls on very stable problems | Hard to guarantee prompt/context, freshness, and permissions; does not replace tool data cache |
| Conversation memory | Chat history | Preserves context for the model | Not an up-to-date source of truth and has no default business TTL semantics |

In the rest of this lesson, we primarily cache read-only DTOs in the application service. This keeps permission and data boundaries independent of whether the model uses `call()` or `stream()`.

## 2. Which Tools Should Be Cached?

Not every method named `get...` is read-only, nor can every read query tolerate stale data. Classify the true side effects of each tool and its business freshness requirements.

| Example tool | Cache? | Reason |
|---|---|---|
| `getProductCategory` | Usually yes | Slowly changing, low-sensitivity data |
| `getOrderStatus` | Conditionally | Must isolate tenant/actor and bound status staleness |
| `getPublicExchangeRate` | Conditionally | TTL depends on quote source and market timing |
| `getInventoryAvailability` | Very short or no | Inventory changes rapidly; never use stale snapshots to confirm reservations |
| `getMyAccountBalance` | Usually no or ultra-short TTL | Sensitive financial data requiring high consistency |
| `listMyRecentOrders` | Conditionally | Personalized results; pagination/sort/filters must be part of the key |
| `getRefundEligibility` | Needs care | Conditions change; must revalidate when actually executing a refund |
| `reserveInventory` | No | Has side effects |
| `capturePayment` | No | Mutates state; needs idempotency, not a read cache |
| `sendEmail` | No | Resending or skipping cannot be decided by a response cache |

Never cache side-effecting commands to avoid duplicate execution. For commands, use an **idempotency key + operation ledger** to know whether a previous run committed. A cached string saying "succeeded" does not prove the current operation is authorized, committed, or represents the same business operation.

### Minimum Conditions to Cache a Result

1. The tool has no side effects or performs only an explicitly read-only query.
2. The return value is uniquely determined by input data, principal/permissions, time, and data version.
3. The business domain has a clear staleness tolerance.
4. A refresh or invalidation strategy exists when data or permissions change.
5. Appropriate storage/serialization is used so live objects like JPA entities or credentials are never stored.
6. Tests prove there is no cross-tenant, cross-actor, or cross-privilege leakage.

## 3. Cache Keys Must Reflect Data, Identity, and Variants

A cache key is not just the arguments produced by the model. Suppose the model calls `getOrderStatus` with `orderId` `ORD-100`. Two users could submit the same `orderId` yet must not see the same data.

A key model might look like:

~~~text
CacheKey =
  namespace + contractVersion
  + tenantId
  + principalScope / actorId / visibilityProfile
  + canonicalBusinessArguments
  + locale / currency / timeZone / filters / pagination
  + optionalDataVersion
~~~

Depending on the domain, some fields may be unnecessary. However, **every field that can cause the result to differ must appear in the key or be controlled by an equivalent mechanism**.

| Key component | Why it matters | Example |
|---|---|---|
| Tool/service namespace | Avoids collisions across tools or MCP servers | `orders:v2:status` |
| Tenant ID | Multi-tenant data isolation | `tenant-acme` |
| Actor or permission projection | Results may differ by permissions or identity | `actor-42` or verified visibility scope |
| Business arguments | Identifies the resource and query | `orderId=ORD-100` |
| Query variant | Filters, page size, sort, currency, locale, timezone | `locale=vi-VN` |
| Data/policy version | Prevents serving stale results after updates | `orderVersion=17` |
| Schema/contract version | Prevents returning old DTOs after format changes | `snapshot:v3` |

Example of an **unsafe** key:

~~~java
@Cacheable(cacheNames = "orderSnapshots", key = "#orderId")
public OrderSnapshot find(String orderId, String tenantId, String actorId) {
    // tenantId/actorId are missing from the cache key!
}
~~~

Even if the method body checks permissions, a cache hit at the proxy skips executing the method body. If another caller passes the same `orderId`, Spring can return the first caller's data without running the authorization check inside the method.

### Two Valid Ways to Partition Identity

- **Partition by actor:** include `actorId` in the key when the DTO holds personalized data or permissions may vary per user. The cost is that cache entries grow with user count.
- **Partition by stable permission/visibility set:** use only when proven that every actor in the same scope receives the exact same projection and there is a way to invalidate when permissions change. For example, `tenant + orderId + publicSummaryScope`; authorization must still be checked per request.

Never treat a role string like `ADMIN` or `USER` as a full permission guarantee. Two users with the same role can still own different resources. If results depend on the specific user, cache by actor or separate shared data from personalized fields.

### Keep Secrets and Unstable Data Out of Keys

Never put access tokens, cookies, raw JWTs, passwords, or API keys in cache keys. Redis keys, logs, and metrics can expose key strings. Use normalized internal identifiers or HMAC/opaque keys when keys contain sensitive info; do not use unkeyed hashes to mask small-domain secrets.

Maps with differing iteration orders, JSON with differing key orders, or randomly generated timestamps turn identical queries into different keys. Normalize arguments before building keys, but do not normalize away meaning:

- Trim/normalize case for codes only if the domain is genuinely case-insensitive.
- Sort filter sets **only when** order does not affect results.
- Include timezone in the key if business-day logic or formatting depends on timezone.
- Include sort order, page number, and cursor in the key if list results vary with them.
- Exclude `runId`, trace ID, or current timestamp from the key if they do not change the data; otherwise they destroy hit rate.

## 4. ToolContext Is the Execution Source, Not Model JSON

Spring AI's `ToolContext` lets the application pass tenant, user, and request scope directly to the tool callback. This data is not sent to the model with tool definitions. The model generates only business arguments, such as `orderId`.

~~~java
String answer = chatClient.prompt()
        .user(userQuestion)
        .tools(orderTools)
        .toolContext(Map.of(
                "tenantId", authenticatedPrincipal.tenantId(),
                "actorId", authenticatedPrincipal.userId(),
                "locale", "vi-VN"
        ))
        .call()
        .content();
~~~

Never read `tenantId` or `actorId` from model-generated `@ToolParam` values to determine security keys. Nor should you trust a raw `tenantId` from an unauthenticated HTTP request; attach these values only after the server verifies the principal.

If the application calls `ToolCallback` directly, it must still construct `ToolContext` from a trusted identity. A test passing an arbitrary `ToolContext` only proves the callback reads values properly, not that production callers authenticate them.

## 5. Spring Cache + Caffeine Example: Service Cache After Authorization

Suppose a user asks for an order status. Every request must pass authorization, even when the snapshot is cached. Therefore, place the permission check in the `@Tool` adapter before calling **a separate cached bean**.

~~~java
public record OrderSnapshot(
        String orderId,
        String status,
        String trackingCode,
        Instant lastUpdatedAt) {
}

@Component
public class OrderTools {

    private final OrderAccessPolicy accessPolicy;
    private final CachedOrderReader cachedReader;

    public OrderTools(
            OrderAccessPolicy accessPolicy,
            CachedOrderReader cachedReader) {
        this.accessPolicy = accessPolicy;
        this.cachedReader = cachedReader;
    }

    @Tool(description = "Read-only lookup of current order status by order ID")
    public OrderSnapshot getOrderStatus(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }

        String tenantId = requireTrustedContext(toolContext, "tenantId");
        String actorId = requireTrustedContext(toolContext, "actorId");
        String locale = requireTrustedContext(toolContext, "locale");

        // Must run on EVERY request, before cache hit/miss.
        accessPolicy.requireCanReadOrder(tenantId, actorId, orderId);

        // Call to a separate bean goes through the Spring caching proxy.
        return cachedReader.load(tenantId, actorId, orderId, locale);
    }

    private static String requireTrustedContext(
            ToolContext context, String key) {
        if (context == null) {
            throw new IllegalArgumentException("Missing tool context");
        }
        Object value = context.getContext().get(key);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException("Missing context: " + key);
        }
        return s;
    }
}
~~~

`CachedOrderReader`:

~~~java
@Service
public class CachedOrderReader {

    private final OrderDataGateway orderDataGateway;

    public CachedOrderReader(OrderDataGateway orderDataGateway) {
        this.orderDataGateway = orderDataGateway;
    }

    @Cacheable(cacheNames = "orderSnapshots", sync = true)
    public OrderSnapshot load(
            String tenantId,
            String actorId,
            String orderId,
            String locale) {

        return orderDataGateway.loadAuthorizedSnapshot(
                tenantId, actorId, orderId, locale);
    }
}
~~~

With Spring Cache's default key generator, the combination of **all method parameters** becomes the key. Thus `tenantId`, `actorId`, `orderId`, and `locale` all participate in identifying a cached result. A Spring proxy executes `@Cacheable` before invoking the method body; authorization in `OrderTools` still runs every time prior to cache lookup.

`loadAuthorizedSnapshot` can add data-access-layer security checks (defense in depth), though on a cache hit that code does not run. Keeping `accessPolicy.requireCanReadOrder` uncached and backed by sufficiently fresh permission state is therefore a crucial invariant.

### Enabling Spring Cache and Caffeine

In Maven, add dependencies managed by the project's BOM:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-cache</artifactId>
</dependency>
<dependency>
    <groupId>com.github.ben-manes.caffeine</groupId>
    <artifactId>caffeine</artifactId>
</dependency>
~~~

Enable annotation-driven caching:

~~~java
@Configuration
@EnableCaching
class CacheConfiguration {
}
~~~

In `application.properties`:

~~~properties
spring.cache.type=caffeine
spring.cache.cache-names=orderSnapshots
spring.cache.caffeine.spec=maximumSize=20000,expireAfterWrite=30s,recordStats
~~~

`expireAfterWrite=30s` sets the TTL from write/refresh time and does not extend expiration just because someone reads it. `maximumSize=20000` caps entry count according to cache policy, not 20,000 bytes. `recordStats` helps observe hits/misses at the provider when metrics integration is enabled.

**A 30-second TTL is only an example.** A payment, inventory, or order-confirmation system may require different bounds or forbid caching altogether. Base the decision on business consistency requirements rather than a generic constant.

### Notes on Spring Proxies

Spring caching uses an AOP interceptor. If a class calls `this.load(...)` on itself, the call bypasses the proxy in default proxy mode, so `@Cacheable` may not trigger. Place the cached method on a separate bean and inject that bean into the tool adapter as shown.

`@EnableCaching` must be active in the application context holding the bean. Do not instantiate `new CachedOrderReader(...)` and expect annotations to work. If data loading and caching occur inside a long-running write transaction, cache hits/misses and invalidation can observe unintended states; prefer short read transactions and post-commit invalidation events.

### Limitations of `sync=true`

`@Cacheable(sync = true)` asks the provider to compute only one value when multiple threads miss the same key concurrently. It is a hint that requires cache-implementation support. In return:

- `unless` cannot be used with `sync=true`.
- Only a single cache can be specified.
- Other cache operations cannot be combined on the same method.
- Caffeine synchronization in a single JVM **does not mean** distributed locking across multiple instances.

If you need to avoid caching `null` or special results, design the loader to return an appropriate type, distinguish not-found per policy, or use `@Cacheable` without `sync` and `unless = "#result == null"` where appropriate. Never default to caching network errors, permission denials, exceptions, or unverified results.

## 6. Choosing Caffeine or Redis?

Spring Cache is an abstraction; the cache provider determines entry storage, eviction, TTL, serialization, and concurrency behavior. Both Caffeine and Redis work well for read-only tool results, but they solve different problems.

| Characteristic | Caffeine | Redis |
|---|---|---|
| Data location | In-process memory per JVM | Out-of-process cache shared across instances |
| Latency | Very low, no network hop | Network hop, but hit sharing across the cluster |
| Data across pods | Each pod has its own cache | Pods share a common cache |
| Restart impact | Entries vanish on JVM restart | Entries may persist depending on Redis config |
| Invalidation | Each node must evict locally | One evict command affects shared store; watch topology/near-cache |
| Memory | Bounded by heap and `maximumSize` | Bounded by Redis memory, eviction policy, and config |
| Serialization | Can store JVM objects directly | Must serialize key/value, manage schemas and security |
| Infrastructure failure | App keeps running given enough heap | Needs policy when Redis is unreachable |
| Best suited for | Single node, hot data, short TTL | Multiple pods needing shared cache and central TTL |

Do not use a single cache for every tool. For example, a public catalog can have a long TTL and low sensitivity; order snapshots require tenant/actor keys and short TTLs; access permissions should be verified against an authoritative source.

### `RedisCacheManager` Example with TTL

Spring Data Redis supports per-cache TTL configuration via `RedisCacheConfiguration.entryTtl` and can disable null caching:

~~~java
@Configuration
@EnableCaching
class RedisCacheConfigurationApp {

    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(30))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .build();
    }
}
~~~

This example illustrates TTL, not a complete production security/serialization setup. `RedisCacheConfiguration` includes a cache-name key prefix by default; do not disable the prefix carelessly as key collisions across caches can occur. Choose serializers aligned with your DTOs and schema versions, avoid native Java serialization on untrusted data, and secure Redis connections with proper credentials/TLS/network controls.

By default, Redis TTL is set/reset on entry write and is not automatically renewed on a regular `GET`. If you want time-to-idle, Spring Data Redis supports `enableTimeToIdle` under specific conditions, with a compatible Redis version and all readers consistently using `GETEX`. **Time-to-idle is not equivalent to a maximum-age cap**: hot data can live longer than desired. For business data requiring a strict lifetime, prefer write-based TTL and explicit freshness checks.

### Multi-Tier Caching (L1/L2)

You can place Caffeine as L1 and Redis as L2 to cut latency, but each tier adds a staleness window and invalidation complexity. Do not assume chaining two `CacheManager` instances in Spring Cache yields a true L1/L2 cascade; if implemented, build a composite cache with explicit read/write order, TTLs, and cross-node invalidation broadcast.

For sensitive data or strict accuracy requirements, a simpler architecture with one well-managed cache is usually more reliable than a hard-to-synchronize multi-tier setup.

## 7. TTL Is a Business Policy, Not an Arbitrary Number

Time-to-live (TTL) is the maximum duration an entry stays in the cache under the configured policy. However, TTL never guarantees data is still fresh: the source could change one millisecond after loading. TTL only bounds the window during which a snapshot **may** be reused absent other invalidation.

Separate these concepts:

| Concept | Meaning | Risk if confused |
|---|---|---|
| `expire-after-write` | Expires relative to when the entry was written/refreshed | Suitable for bounding maximum age since load |
| `expire-after-access` / time-to-idle | Expires if not accessed within an interval | Continuously accessed entries can grow very stale |
| Source freshness | Most recent update at the data source | Cache TTL does not replace source version |
| Maximum staleness | Maximum age tolerated by business rules | May be stricter than cache TTL |
| Stale-while-revalidate | Temporarily serve stale data while refreshing | Must disclose and cap staleness; unsuitable for all data |
| Explicit invalidation | Evict entries when data/permissions change | Shrinks stale window but needs reliable event delivery |

### Setting TTL by Volatility and Error Impact

**Illustrative starting levels, not fixed standards:**

| Data type | Initial TTL to test | Special conditions |
|---|---|---|
| Public product catalog | 5–30 minutes | Versioning/eviction on catalog publish |
| Versioned static config tables | 30 minutes or longer | Key includes config version; never cache secrets |
| Order tracking | 10–60 seconds | When the user just updated an order, provide bypass/read-your-writes |
| Available inventory | 1–5 seconds or no cache | Never use to guarantee reservation success |
| Eligibility, remaining quota | No cache or very short | Must re-check when executing write commands |
| ACL/access permissions | Never rely on as sole guarantee | Revocation must take effect within security SLA |

If business logic demands real-time freshness, never serve a cached snapshot just because the TTL is short. Even a 1-second TTL can violate an invariant checking account balance right before payment.

### Record Data Time, Not Just Cache Time

For business-critical snapshots, return `lastUpdatedAt` or `dataVersion` supplied by the source:

~~~java
public record OrderSnapshot(
        String orderId,
        String status,
        Instant lastUpdatedAt,
        long dataVersion) {
}
~~~

Never turn the timestamp created at caching time into the "order updated at" timestamp. On a cache hit, `lastUpdatedAt` remains when the source changed, whereas `cacheHitAt` is a separate observation time. Both UI and model need to distinguish the two if staleness poses a risk.

### Different TTLs by Risk Tier: Implementation

Using a single cache manager with one global TTL makes it easy for different data types to share the wrong TTL. Use distinct cache names such as `productCatalog`, `orderSnapshots`, and `publicRates`, and set per-cache TTLs:

~~~java
RedisCacheConfiguration base =
        RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues();

Map<String, RedisCacheConfiguration> cacheConfigs = Map.of(
        "productCatalog", base.entryTtl(Duration.ofMinutes(15)),
        "orderSnapshots", base.entryTtl(Duration.ofSeconds(30)),
        "publicRates", base.entryTtl(Duration.ofSeconds(20))
);

RedisCacheManager manager = RedisCacheManager
        .builder(connectionFactory)
        .cacheDefaults(base.entryTtl(Duration.ofMinutes(1)))
        .withInitialCacheConfigurations(cacheConfigs)
        .build();
~~~

This is an illustrative configuration fragment; in an application, expose it as a `@Bean` and avoid declaring a competing `CacheManager`. `Duration` values must align with the data source and business requirements.

## 8. Invalidation When Data or Permissions Change

TTL is the fallback safety net, while data-change events are an opportunity to refresh early. For `getOrderStatus`, when `cancelOrder`, `shipOrder`, or `changeDeliveryAddress` succeeds, the old snapshot may no longer be valid.

### Evict After Commit, Not While a Transaction Can Still Roll Back

~~~mermaid
sequenceDiagram
    participant Command as OrderCommandService
    participant DB as Database
    participant Event as After-commit listener
    participant Cache as CacheManager
    Command->>DB: BEGIN + UPDATE order
    DB-->>Command: OK
    Command->>Event: Publish OrderChanged inside transaction
    Note over Event: Register listener for phase AFTER_COMMIT
    Command->>DB: COMMIT
    DB-->>Command: Commit successful
    Event->>Cache: Listener runs and evicts after commit
    Cache-->>Event: Evicted
~~~

The diagram shows the business commit ordering; in practice, the event is typically published inside the transaction and the `AFTER_COMMIT` listener runs only after a successful commit:

~~~java
@Transactional
public void changeOrderStatus(String orderId, String tenantId) {
    orderRepository.changeStatus(orderId, tenantId);
    events.publishEvent(new OrderChanged(tenantId, orderId));
}
~~~

Example listener:

~~~java
@Component
class OrderCacheInvalidator {

    private final CacheManager cacheManager;

    OrderCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderChanged(OrderChanged changed) {
        Cache cache = cacheManager.getCache("orderSnapshots");
        if (cache != null) {
            // Simple but very broad; suitable only for small caches.
            cache.clear();
        }
    }
}
~~~

Clearing the entire cache is only appropriate to illustrate "evict after commit", or when a cache is small and updates are rare. When a cache holds thousands of tenants/actors, clearing everything causes stampedes and wipes unrelated entries. Use targeted eviction or version-based keying to invalidate only affected data.

### Why Evicting by `orderId` Is Non-Trivial

If keys consist of `tenantId + actorId + orderId + locale`, one change to `orderId` must invalidate multiple keys across different actors and locales. You cannot call `evict(orderId)` and expect Spring Cache to find every key containing `orderId`.

Design approaches:

1. **Versioned key:** if each request can cheaply obtain a reliably fresh `dataVersion`, embed the version in the key. After an update, the version increments and new reads stop matching old keys; old entries expire via TTL.
2. **Reverse index:** store a `tenant/order -> set of cache keys` mapping. Ensure the reverse index stays updated and cleaned up on eviction/expiration.
3. **Provider-specific tags/namespaces:** use cache provider key-management features with scoped deletion controls.
4. **Partition-level invalidation:** at small scale, clear only the specific tenant's or partition's cache instead of the whole system.
5. **Shorten TTL or skip caching:** when exact invalidation is too complex or data must always be fresh.

Version-based keys are not magic: if the source version itself comes from another stale cache, stale entries can still be reused. Versions must come from a source meeting the freshness contract.

### Race Between Load and Eviction

Consider this sequence:

1. Thread A has a cache miss and reads the old status from the database.
2. Thread B updates the new status and evicts the entry.
3. Thread A finishes its slow load and writes the old status into the cache.

The cache can hold stale data **even after eviction**. This is a stale-fill race. Mitigations include versioned keys, fenced/sequenced invalidation, or bypassing caching for data requiring immediate consistency. TTL alone only bounds how long the stale data lingers.

### Distributed Invalidation Is Not Atomic with DB Commit

If the DB commits and the process crashes before sending invalidation over Redis/pubsub, the cache can stay stale until TTL expires. When strong consistency is required, never hinge correctness on a best-effort after-commit event. You can store an outbox event in the same DB transaction and deliver invalidations via a durable relay, though outbox delivery still has lag and consumers must be idempotent. Always keep TTL as a final backstop and support cache bypass for immediate post-write reads.

## 9. When Access Permissions Change, TTL Is Not Enough

Caching by `actorId` stops user A's data from being served via user B's key, but does not guarantee user A is still permitted to read it. A user may lose permission between the first load and a later read. Therefore, verify current permissions **before calling the cached service**.

~~~text
Request 1: actor A has permission -> authz PASS -> cache miss -> store snapshot
Permission update: actor A's permission is revoked
Request 2: actor A requests again -> authz DENY -> do not read snapshot
~~~

If authorization itself is cached with a 5-minute TTL, promises of immediate revocation will break. Design a clear SLA: re-check against the policy store, role version, or reliable revocation events, or disable caching for sensitive permissions. Never assume a result is safe solely because `actorId` is in the key.

Never cache permission-denied responses under a shared key like `orderId`: actor A's denial could wrongly deny actor B; conversely, actor A's cached success could leak data to B. For denied results, the safe default is not to cache them.

### Read-Your-Writes and Immediate Post-Write Actions

A user just updated a shipping address and immediately asks about it again. If the cache still returns the old snapshot, it feels like the update failed.

Options:

- Evict after commit and report success only once the status read path reflects the update per SLA.
- Return the committed result directly from the command response rather than forcing the model to re-read via cache.
- Add a **server-supplied `bypassCache` flag in `ToolContext`** for workflows requiring a fresh read; never let the model set this flag from arguments.
- Use `dataVersion` returned by the command to query a snapshot at least at that version.

For strict latest-data requirements, bypass the cache and read the authoritative source. Do not try to "fix" it by shrinking a 30-second TTL down to 1 second if a business invariant demands immediate freshness.

## 10. Versioned Cache Keys and Intentional Bypass

For sources with a monotonically increasing version, you can separate a lightweight version lookup from an expensive snapshot query. The cached method takes the version as an explicit parameter:

~~~java
@Service
class VersionedOrderReader {

    private final OrderDataGateway gateway;

    VersionedOrderReader(OrderDataGateway gateway) {
        this.gateway = gateway;
    }

    @Cacheable(cacheNames = "versionedOrderSnapshots", sync = true)
    public OrderSnapshot load(
            String tenantId,
            String actorId,
            String orderId,
            String locale,
            long authoritativeVersion) {

        return gateway.loadSnapshotAtLeastVersion(
                tenantId, actorId, orderId, locale, authoritativeVersion);
    }
}
~~~

The adapter calls `gateway.currentVersion(...)` against a sufficiently fresh source before calling the bean above. Clearly specify `loadSnapshotAtLeastVersion`: if a read replica only has an older version, it must retry within budget, fall back to primary, or error—never return stale data and cache it under the newer version key.

Pros: when the version increments, the new key no longer matches old entries. Cons: every request still reads the version, cache entries grow across versions, and replica-lag races can still occur. Choose this only if measurements prove it saves cost compared to reading the full snapshot.

### Safe Bypass

Cache bypass requires an explicit code path, such as the adapter choosing `cachedReader.load(...)` vs. `orderDataGateway.loadAuthorizedSnapshot(...)` after authorization. Never call `this.load(...)` inside the same cached bean hoping Spring will reliably "skip the proxy".

~~~java
boolean requireFresh =
        Boolean.TRUE.equals(toolContext.getContext().get("requireFresh"));

accessPolicy.requireCanReadOrder(tenantId, actorId, orderId);

return requireFresh
        ? orderDataGateway.loadAuthorizedSnapshot(
                tenantId, actorId, orderId, locale)
        : cachedReader.load(tenantId, actorId, orderId, locale);
~~~

In real code, `orderDataGateway` is injected into the adapter like other dependencies. The `requireFresh` flag must be issued by the server from an authorized workflow—such as immediately after a committed write—not a boolean provided by the model to alter business policy.

## 11. Negative Caching and Error Results

A cache miss can lead to several outcomes:

- Resource exists and is viewable: snapshot may be cached.
- Resource does not exist: a very short negative-cache TTL may be considered if the key is safely partitioned.
- Resource exists but is not authorized: **do not cache as a data result**; handle authorization first.
- Downstream returns timeout, 429, 503, or network failure: never store error responses as successful results.
- Partially populated DTO: do not store as a full snapshot if callers expect complete data.

Negative caching helps when the system is repeatedly queried with nonexistent IDs, but can cause wrong answers right after a resource is created. When creating a new `orderId`, evict negative entries or keep the TTL very short. Avoid letting negative entries distinguish "does not exist" from "unauthorized" when the API intentionally hides resource existence.

Example caching successful results while skipping `null` when `sync` is not used:

~~~java
@Cacheable(
        cacheNames = "publicCatalog",
        unless = "#result == null")
public PublicCatalogItem findPublishedItem(String sku) {
    return catalogGateway.findPublished(sku).orElse(null);
}
~~~

This pattern is for public data, not a blanket recommendation to return `null` from every tool. When using `sync=true`, do not combine it with `unless`; use another design or a cache provider with suitable semantics. For results involving sensitive info, negative and error caching must be reviewed separately.

## 12. Stampedes, Hot Keys, and Concurrency

A cache stampede happens when many requests arrive right as a key expires and all load from the source simultaneously. For example, 500 users query a public price list just as its 60-second TTL expires; if every request calls the external API, load spikes sharply.

Techniques:

| Technique | Purpose | Notes |
|---|---|---|
| Single-flight per key | Only one loader runs per key within one JVM | Spring `@Cacheable(sync=true)` is a hint, provider-dependent |
| TTL jitter | Prevents many keys expiring simultaneously | Never exceed committed maximum staleness |
| Refresh ahead | Refreshes hot keys before expiration | Use a budget; do not refresh everything unconditionally |
| Rate limit / concurrency cap | Protects the source service | May require queuing or backpressure |
| Circuit breaker + timeout | Avoids piling up workers on a dead downstream | Never auto-serve stale if business rules forbid it |
| Distributed coordination | Limits duplicate loads across pods | Adds lock/lease overhead; needs fencing and timeouts |

Spring `@Cacheable(sync=true)` can reduce stampedes inside a single JVM with Caffeine, but does not provide cluster-wide distributed locking in Redis. With 20 pods, 20 concurrent loaders can still run for the same key on a simultaneous miss. Measure actual load and use provider-specific coordination when needed.

### Special Notes for Mono/Flux and Reactor Context

In reactive services, never assume `@Cacheable` behaves like synchronous DTO caching. In modern Spring Framework releases, caching for `Mono`/`Flux` adapts to the return type; with `sync=true`, the cache may subscribe to share loading across callers, and a caller's Reactor Context is not necessarily propagated intact to the loader. If the result depends on security context, locale, or tenant in Reactor Context, pass those result-determining values as method parameters and cache keys after authentication—or better yet, build dedicated reactive caching when fine-grained backpressure or cancellation is needed.

Test cache misses, cache hits, and two concurrent subscriptions with distinct Reactor Contexts. Never cache a `Mono`/`Flux` holding request-scoped mutable state and assume it is tenant-safe.

### Simultaneous Expiration Is Not Always Desirable

Giving 100,000 entries populated at deploy time the exact same 30-minute TTL causes them to expire together. For non-sensitive data, adding random jitter of a few percent spreads load. However, if data has a strict staleness deadline, jitter may only shorten the TTL, never extend it past the safe limit.

### Never Cache Mutable Objects Shared Across Requests

With Caffeine, a cache hit can return the exact stored object reference. If a caller mutates a mutable `List`/`Map`/DTO, other requests will observe the mutated object.

Prefer immutable records, unmodifiable collections, or defensive copies. Never cache JPA entities attached to a persistence context, Hibernate proxies, input/output streams, or objects carrying request-scoped security context. If a DTO contains a list, ensure deep immutability rather than just a record wrapper.

## 13. Handling Cache Provider Failures

A cache failure must never cause the application to skip authorization. Read-only cache designs typically allow falling back to the authoritative service when the cache fails, provided load remains within limits and timeouts are controlled.

Distinguish these cases:

| Situation | Appropriate handling |
|---|---|
| Normal cache miss | Load from source; cache if result is valid |
| Cache unavailable, source healthy | Bypass cache, still check permissions; protect source with rate/concurrency limits |
| Cache unavailable and source also failing | Return a controlled error; never fabricate successful data |
| Deserialization error due to DTO change | Evict/skip corrupted entry, reload from source, log safely |
| Only stale entry exists, business requires fresh | Do not return stale; reply unable to verify or fall back |
| Stale entry on public data allowed by policy | May serve stale-while-revalidate while disclosing update timestamp |

Spring Cache lets you configure a `CacheErrorHandler` to handle cache access errors; broadly swallowing errors can hide outages and overload the backend. Use a monitored handler with explicit fallback and load-shedding policies.

Never treat the cache as a primary data store. Entries can be evicted due to memory pressure, TTL, deployments, or infrastructure faults; the application must remain functionally correct when an entry is absent.

## 14. Data Security and Compliance

A cached result can contain personal data, payment history, contract pricing, or internal records. Beyond key isolation, secure storage operations as well:

1. Restrict access to Redis and Caffeine metrics; Redis must never be publicly exposed.
2. Encrypt connections and storage where required by policy.
3. Use serializers with type allowlists, schema versioning, and payload limits.
4. Never store access tokens, secrets, credentials, or raw `ToolContext`.
5. Never turn cache keys containing PII into high-cardinality metric labels.
6. Define retention, deletion on request, and cache backup/snapshot policies if enabled.
7. Audit logging/debug endpoints that might expose keys or values.
8. Prevent cache poisoning: never trust model-supplied tenant/actor fields or unvalidated external data.

Caching never replaces authorization, tenant isolation, or database access control. Especially in multi-tenant SaaS, use tenant-scoped keys and test explicitly that a request from tenant A never sees tenant B's snapshot even when both tenants share the same `orderId`.

### Tool Results Can Still Leak Data When Passed Back to the Model

Even with proper cache isolation, tool results still become context for the model to synthesize answers. Return only the projection the user is allowed to see, cap size, and strip internal fields; never pass raw entities, secrets, audit logs, or permission metadata into `ToolCallResultConverter`.

For very large results, return summarized or paginated lists. Caching a small, purpose-built DTO usually saves serialization time, memory, and tokens compared to caching a huge record full of unused fields.

## 15. Measure Effectiveness With Data, Not Just Hit Rate

Metrics to track:

| Metric | Meaning |
|---|---|
| Cache hit ratio | Share of lookups served from cache |
| Miss/load ratio | Share requiring a source read |
| Stale response rate | Share of results considered stale by policy |
| Authorization denial | Permissions denied before cache lookup |
| Eviction/expiration count | Memory pressure, TTL turnover, or invalidations |
| Loader latency p50/p95/p99 | Data-access cost on misses |
| Tool callback latency p95 | Total callback latency including authz and cache |
| Cache memory/entry size | Footprint and scalability |
| Downstream requests per tool turn | Actual reduction in DB/API requests |
| Error/fallback count | Stability during cache degradation |
| Token usage per conversation | Verifies real impact on LLM usage (if any) |

Never use `userId`, raw `orderId`, JWTs, query text, or full JSON arguments as metric labels. Keep low-cardinality tags such as `cacheName`, `toolName`, `hit/miss`, `errorCategory`, and `riskTier`; correlation IDs belong in access-controlled traces/logs.

### Example: Computing Expected Latency Cost

Suppose a source read takes 100 ms, a cache lookup takes 2 ms, hit rate is 80%, and fixed authorization latency is ignored:

~~~text
Average read latency
  ~= 0.80 * 2 ms
   + 0.20 * (2 ms + 100 ms)
  = 22 ms

Reduction vs. uncached
  ~= (100 - 22) / 100
  = 78%
~~~

This is a hypothetical example to show the calculation method, not a benchmark. Real workloads also involve tail-latency distributions, TTL expiration, serialization, model call counts, and authorization check overhead. If hit rate is high yet the backend is already very fast, memory and invalidation overhead can outweigh the benefit.

### Impact on Model Tokens

If the model still receives the same 2,000-token tool result on a cache hit, those 2,000 tokens **still have to be processed** in the next model round. Caching does not automatically shorten a tool's output. To reduce tokens, combine small DTO projections, field filtering, list limits, on-demand lookups, and tool search evaluation to avoid irrelevant tools.

## 16. Testing Caching and Access Control

Keep unit tests for cache keys separate from integration tests with the Spring caching proxy:

| Test case | Expected verification |
|---|---|
| Same tenant/actor/order/locale called twice | Policy runs twice, loader runs once on hit |
| Two tenants with same `orderId` | No cross-tenant data returned |
| Two actors in same tenant/order | No shared snapshot when keyed by actor |
| Actor's permission is revoked | Subsequent call is denied even while entry remains |
| Different locale, currency, page, or filter | Produces distinct keys when data can differ |
| TTL expires | Next read falls back to source |
| Data changes then evicts after commit | New result is read back |
| DB rollback | Does not evict as if write committed |
| Stale-fill race | Old version does not overwrite new version when consistency matters |
| Multiple concurrent readers on same key | Measure actual loader calls and verify `sync`/provider behavior |
| Cache provider unavailable | Authorization is not bypassed; controlled fallback |
| Null/not-found result | Configured negative-caching policy is applied |
| Downstream timeout/503 | Error is not cached as a successful snapshot |
| Cached DTO mutated | Other readers do not see corrupted data |
| Tool called by model with spoofed `tenantId` | Tenant is taken from trusted `ToolContext` |
| Side-effecting tool | Read cache is not used instead of idempotency/transactions |

### Integration Test Example: Hits Do Not Bypass Authorization

~~~java
@SpringBootTest
class OrderToolCacheIT {

    @Autowired OrderTools orderTools;
    @Autowired CacheManager cacheManager;

    // Configure OrderAccessPolicy and OrderDataGateway as test doubles
    // via @TestConfiguration or Spring test bean mocks.
    @Autowired OrderAccessPolicy accessPolicy;
    @Autowired OrderDataGateway dataGateway;

    @BeforeEach
    void clearCache() {
        Cache cache = cacheManager.getCache("orderSnapshots");
        assertThat(cache).isNotNull();
        cache.clear();
    }

    @Test
    void checksAuthorizationEvenWhenSnapshotIsCached() {
        ToolContext context = new ToolContext(Map.of(
                "tenantId", "tenant-a",
                "actorId", "user-7",
                "locale", "vi-VN"
        ));

        OrderSnapshot first =
                orderTools.getOrderStatus("ORD-100", context);
        OrderSnapshot second =
                orderTools.getOrderStatus("ORD-100", context);

        assertThat(second).isEqualTo(first);
        verify(accessPolicy, times(2)).requireCanReadOrder(
                "tenant-a", "user-7", "ORD-100");
        verify(dataGateway, times(1)).loadAuthorizedSnapshot(
                "tenant-a", "user-7", "ORD-100", "vi-VN");
    }
}
~~~

This test assumes the test doubles are already stubbed to return the same `OrderSnapshot`; otherwise stub the return value explicitly before calling. Never construct `CachedOrderReader` with `new` in an integration test, because `@Cacheable` will not pass through the Spring proxy. Do not wrap the entire test in a single transaction that obscures commit/evict behavior.

### Testing TTL Without Arbitrary `Thread.sleep`

With Caffeine, configure a fake `Ticker` in tests to control time and verify exact expiration instead of `Thread.sleep(30000)`. For Redis integration tests, use a test Redis instance with a sufficiently short TTL or controllable clock and assert real latency within reasonable tolerance. Test Redis key prefixes, serialization, and TTL directly rather than only mocking `CacheManager`.

### Testing Cross-Tenant Race Conditions

To catch a cache key missing tenant isolation, set up two data sources sharing the same `orderId` with different statuses:

~~~text
tenant-a + ORD-100 -> SHIPPING
tenant-b + ORD-100 -> CANCELLED
~~~

Query with `tenant-a` then `tenant-b`; if the cache key only uses `orderId`, the test returns `SHIPPING` for `tenant-b` and catches the bug. Repeat with two actors in the same tenant who have different visibility scopes.

## 17. Practice Exercise

Build an application with three read-only tools:

1. `getOrderStatus(orderId)`: snapshot scoped by tenant/actor, short TTL.
2. `getPublishedProduct(sku)`: public catalog, long TTL.
3. `getPublicRate(pair)`: market data, TTL based on quote source and timestamp.

Requirements:

1. Populate `ToolContext` `tenantId`/`actorId` from the authenticated principal; keep them out of the model's JSON schema.
2. Separate the `@Tool` adapter, policy check, and `@Cacheable` service into distinct beans.
3. Configure Caffeine `expireAfterWrite` and `maximumSize` appropriately for each cache.
4. Measure hits/misses and downstream database/API call reduction using a fake gateway.
5. Test the same `orderId` across two tenants and two actors with different permissions.
6. Revoke permission after an initial cache hit and verify subsequent calls are still denied.
7. Add order updates with `AFTER_COMMIT` invalidation; verify rollbacks do not clear the cache wrongly.
8. Test stale-fill races and evaluate source `dataVersion` keying if needed.
9. Send concurrent requests during a cache miss and measure actual loader invocations.
10. Switch the provider to Redis and verify key prefixes, TTLs, serializers, and connection failures.
11. Compare downstream cost, p95 latency, cache size, and actual token usage.
12. Write a test proving `capturePayment` is never placed in a read cache.

Your exercise results should answer three questions: do cache keys sufficiently partition identity; does data stay fresh and invalidate when required; and do the measured benefits outweigh caching and maintenance costs?

## 18. Pre-Deployment Checklist

- [ ] Cache only tools/read services with no side effects, or data explicitly safe for reuse.
- [ ] Never use a read-result cache to prevent duplicate writes; use idempotency for commands.
- [ ] Keys include business inputs, tenant, actor/visibility, and every variant affecting output.
- [ ] Never store access tokens, raw JWTs, or secrets in keys or values.
- [ ] `ToolContext` derives identity from the authenticated server, never from model arguments.
- [ ] Authorization runs on every request, including cache hits.
- [ ] `@Cacheable` is invoked through a Spring bean proxy with `@EnableCaching` enabled.
- [ ] TTLs are chosen per freshness SLA rather than applying one default lifetime to all data.
- [ ] Never use `expireAfterAccess` when a strict maximum age is required without extra controls.
- [ ] Have a post-commit invalidation strategy and stale-fill race mitigation.
- [ ] Revoked permissions cannot continue reading via cached snapshots.
- [ ] Caffeine sets `maximumSize`; Redis configures TTL, key prefixes, and safe serializers.
- [ ] Account for multi-node cache consistency and the fact that `sync=true` is not a distributed lock.
- [ ] Never cache exceptions, permission errors, or unverified responses as good data.
- [ ] Have explicit policies for null/not-found, stale-while-revalidate, and cache outages.
- [ ] Cached DTOs are lean projections, avoiding mutable shared objects.
- [ ] Metrics contain no PII or high-cardinality labels.
- [ ] Have tests for tenant isolation, permission revocation, TTL, eviction, concurrency, cache failures, and fresh reads.
- [ ] Measured hit ratio, downstream request reduction, p95 latency, and overall cost.

**Conclusion:** caching read-only tool results helps when the application clearly defines what is identical, **who is allowed to see** the result, and **how long the result stays valid**. Spring AI `ToolContext` supplies identity outside the model's control; Spring Cache provides the caching abstraction; the application service remains responsible for authorization, freshness, and invalidation. Measure real gains and always preserve a fresh-read path for operations with strict consistency demands.

## References

- [Spring AI 2.1.0 — Tool Calling and ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor and the execution loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring Framework — Declarative Annotation-based Caching](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html)
- [Spring Framework — Cacheable: key, sync, and unless](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/annotation/Cacheable.html)
- [Spring Boot — Cache Abstraction and Caffeine Configuration](https://docs.spring.io/spring-boot/reference/io/caching.html)
- [Spring Data Redis — RedisCache, TTL, and cache configuration](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html)
