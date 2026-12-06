# Distinguishing Shared Data from User-Specific Data

## 1. Why Does Data Scope Matter in Cache Design?

Caching reduces latency and load on the data source by reusing computed or retrieved results. However, reusing a result is only safe when the current request is authorized to receive that result and the result genuinely matches the current context. If a cache mixes data from two users or two organizations, the application can return private information to the wrong party even though the cache lookup itself succeeded.

Consider a product detail page. The public product name and description may be identical for all shoppers. Yet the selling price may depend on a customer's contract, the shopping cart belongs to one user, and available stock may depend on a warehouse or delivery region. These parts of the page do not share the same usage scope.

In this lesson:

- **Shared data** is data for which multiple users or user scopes are permitted to receive the same result because the output is identical within that shared context.
- **User-specific data** is data tied to an individual user's identity, account, permissions, behavior, or choices; it may only be reused within that authorized boundary.
- **Data scope** is the set of users or contexts allowed to receive the exact same cached value.

Scope does not necessarily align one-to-one with database tables. A `product` table may hold public fields, tenant-only fields, and personalized fields. Classify by **what the application returns**, not merely by table name or endpoint name.

## 2. Common Scopes

| Scope | Who Can Share It? | Example | Identifiers Typically Needed in Key |
| --- | --- | --- | --- |
| System-wide (global) | Anyone allowed to view the same output | Country list, public config, general product catalog | Data type, object ID, version, and variants like locale |
| By region or market | Users in the same region seeing identical output | List price by market, regional shipping methods | Region/market, currency, object ID |
| By organization or tenant | Authorized users belonging to the same organization | Tenant configuration, company contract pricing | Tenant ID, data type, object ID |
| By group or permission | Users sharing the same authorization context for identical output | Feature catalog by plan tier, role-gated content | Tenant, group/role, or policy version |
| By user | Only one specific account or principal | Profile, cart, view history, unread notifications | Tenant if applicable, user ID, and data type |
| By session or request | Valid only for one specific session or request | Stateful temporary results, data carrying session tokens | Session ID or request context; consider not caching if lifetime is too short |

These are common scope levels, not a fixed access-control hierarchy. Group-scoped data can only be shared when members truly receive identical representations and hold identical permissions. Two users with the same role may still differ due to record ownership or resource-level policies.

### Business Classification Examples

| Data | Sensible Scope | Reason |
| --- | --- | --- |
| Public product name and description | System-wide or by market/locale | Content is identical within the same market and language |
| Enterprise contract pricing | By tenant or by contract/customer | Pricing depends on bespoke agreements |
| Shopping cart | By user | Each user has separate items and quantities |
| Inventory quantity | By warehouse, region, or sales channel | Result depends on fulfillment location and allocation rules |
| Admin dashboard | By tenant and access permissions | Aggregated data can expose internal organizational metrics |
| Personalized product recommendations | By user or personalization profile | Output is derived from individual history and preferences |

One important nuance: data can shift scope depending on parameters. Product price is shared data if everyone in a market gets the same list price; that same field becomes customer-specific if contract discounts apply. Never label "product price is always public" or "product data is always private" without checking business rules.

## 3. Determining Scope from the Returned Result

Before choosing a cache key, identify every factor that can alter the output or eligibility to receive it. Ask in sequence:

1. **Is the output identical for everyone?** If yes, the data may be shared-scope once you confirm there are no hidden variants.
2. **Does the output depend on organization/tenant?** E.g., tenants have separate price tables, configs, datasets, or rules.
3. **Does the output depend on user or permissions?** E.g., profile, cart, record ownership, role, subscription tier, or explicit grants.
4. **Does the output depend on request context?** Language, currency, region, timezone, sales channel, API version, A/B experiments, and filters can all change results.
5. **Can permission policies change while the cache is live?** If yes, you need a corresponding refresh or invalidation mechanism; TTL alone may not suffice.

Every factor that changes returned content must be represented in the key, or held constant by cache scope and access path. Every factor determining whether a caller may receive the result must be enforced by authorization. **Cache keys partition data; cache keys do not replace authentication and authorization.**

### Scope Decision Flowchart

```mermaid
flowchart TD
    A["Identify result to cache"] --> B{"Do all eligible users receive the exact same result?"}
    B -->|Yes| C["Shared cache"]
    B -->|No| D{"Does result depend on organization or tenant?"}
    D -->|Yes| E["Tenant-scoped cache"]
    D -->|No| F{"Does result depend on individual identity/permissions?"}
    F -->|Yes| G["User- or permission-scoped cache"]
    F -->|No| H["Request-context cache or re-evaluate cacheability"]
    C --> I["Include all output variants in key"]
    E --> I
    G --> I
    H --> I
    I --> J["Check permissions before returning data"]
```

When the answer is ambiguous, choose the narrower scope until business rules are confirmed. Narrowing sharing scope may reduce hit rate, whereas sharing across the wrong scope can leak data.

## 4. Designing Scope-Aware Cache Keys

A cache key must identify both the **target object** and the **context that alters the result**. Prefixes help make scope explicit:

```text
# Public data
catalog:product:v2:market=VN:locale=vi:sku=SKU-42

# Data shared within a tenant
tenant:acme:pricing-policy:v1:segment=enterprise

# User-specific data
tenant:acme:user:usr-8f31:cart:v1
```

In these examples:

- The `catalog` key has no user ID because content is determined by market, locale, and SKU, and all eligible callers in that context get the same output.
- The `tenant` key includes tenant ID so one organization's data never collides with another's.
- The cart key includes both tenant and user ID to isolate each account within each organization.

If user IDs are only unique within a tenant, omitting tenant ID risks cross-organization collisions. Even when user IDs are globally unique, including tenant ID makes business boundaries explicit and protects against future ID-generation changes.

### Never Omit Result-Altering Dimensions

Suppose pricing depends on product, market, currency, and customer contract. A key with just product SKU is insufficient:

```text
# Insufficient context when price varies by customer
price:SKU-42

# Example key including all result-affecting dimensions
price:v3:tenant=acme:customer=C-17:market=VN:currency=VND:sku=SKU-42
```

Omitting `tenant`, `customer`, `market`, or `currency` when they affect price can serve another customer's or market's price. Likewise, if output varies by language and the key omits `locale`, a Vietnamese request might receive English content.

Conversely, avoid stuffing every caller attribute into every key. Adding user ID to a public catalog cache creates separate copies per person, hurting reuse and inflating memory. Include a dimension in the key only when it changes the result or reuse boundary.

### Key Construction Rules

- Use a consistent format with data-type prefixes and a version segment for schema changes.
- Separate or encode components unambiguously so two distinct parameter sets cannot produce the same string.
- Normalize values before building keys: casing, currency codes, locales, defaults, and parameter order.
- Never put passwords, access tokens, session secrets, or raw PII into keys. Keys appear in logs, monitoring tools, and cache admin UIs. Use internal/opaque IDs; if reducing guessability is needed, hash identifiers—noting that hashing never replaces access control.
- When data semantics or serialization formats change, increment the key version to avoid reading incompatible legacy entries.

## 5. Separating Shared and Private Data on the Same Screen

An API or screen often combines parts with different scopes. For example, a product page displays public name/description, customer-specific contract price, and the user's favorite status. Storing the combined object under one shared key leaks private fields; storing everything under user ID duplicates public data for every user.

A cleaner design caches parts by their respective scopes and assembles the response after checking permissions:

```text
catalog:product:v2:locale=vi:sku=SKU-42
    -> public name, description, and images

tenant:acme:customer-price:v1:customer=C-17:sku=SKU-42
    -> customer contract price

tenant:acme:user:usr-8f31:favorite:sku=SKU-42
    -> user's favorite status
```

When building the response, the app reads the public portion, resolves tenant and user from the authenticated context, verifies permission for contract pricing, and fetches the private portion. This separation lets each piece have independent TTLs, invalidation policies, and access controls.

You do not always need three separate caches. If the private portion is tiny, changes constantly, or is rarely reused, reading it directly from the origin can be simpler and safer. Base the choice on measured benefit, size, and freshness requirements.

## 6. Infrastructure Sharing Does Not Mean Data Sharing

Two concepts are frequently conflated:

- **Shared cache infrastructure:** Multiple application servers access a single cache service, such as Redis.
- **Shared data scope:** Multiple users are allowed to receive the exact same cached value.

One shared Redis cluster can hold public catalogs, per-tenant configs, and per-user carts—each still requires isolated keys and access rules. Conversely, Caffeine living inside a single process's memory can still cache private data for multiple users handled by that process; private data still needs properly scoped keys.

| Technology | Storage Location | Scope Implication |
| --- | --- | --- |
| Caffeine | Memory inside one Java process | Each process has its own cache; keys must still isolate tenant/user and output variants |
| Redis | Networked cache service shareable across processes | Easy cross-server reuse; makes namespaces, scoped keys, and access control even more critical |
| Spring Cache | Abstraction inside Spring apps | `CacheManager` and provider determine storage; key expressions must reflect business scope |

A prefix like `tenant:acme:` in a Redis key organizes and scopes lookups, yet **does not create a security boundary by itself**. Control who can call the app, who can connect to Redis, per-tenant authorization, network isolation, and credentials. Never allow clients to read the cache arbitrarily just because they know a key.

## 7. Example with Spring Cache

Suppose an application has one method to fetch public product details and another to fetch a user's shopping cart:

```java
@Service
public class CatalogService {

    @Cacheable(
        cacheNames = "publicProduct",
        key = "#sku + ':' + #locale"
    )
    public ProductView getPublicProduct(String sku, String locale) {
        return productRepository.loadPublicView(sku, locale);
    }
}

@Service
public class CartService {

    @Cacheable(
        cacheNames = "userCart",
        key = "#tenantId + ':' + #userId"
    )
    public CartView getCart(String tenantId, String userId) {
        return cartRepository.loadCart(tenantId, userId);
    }

    @CacheEvict(
        cacheNames = "userCart",
        key = "#tenantId + ':' + #userId"
    )
    public void updateCart(String tenantId, String userId, CartUpdate update) {
        cartRepository.applyUpdate(tenantId, userId, update);
    }
}
```

This is an illustrative example; `ProductView`, `CartView`, repositories, and cache configuration must exist in the actual application. For `publicProduct`, identical SKU and locale share the public output. For `userCart`, the key includes tenant and user so each account gets its own entry. When the cart changes, the stale entry is evicted so the next read reloads fresh data.

In a real application, `tenantId` and `userId` must come from an authenticated context or be authorized at the service layer. Never trust an arbitrary client-supplied `userId` and rely solely on the cache key for access control. If a user can belong to multiple tenants, verify membership in the requested tenant.

String concatenation works when IDs have constrained formats without ambiguous delimiters. If key components can contain delimiters or complex shapes, use a structured key builder, per-component encoding, or a custom `KeyGenerator`. TTL, size limits, serializers, and access permissions belong to provider configuration; `@Cacheable` alone enforces none of these policies.

## 8. Scope-Appropriate Invalidation and Freshness

When origin data changes, identify which cache entries are affected:

| Event | Scope to Evaluate for Invalidation |
| --- | --- |
| Public product description updated | Shared product entry by SKU and affected locale variants |
| Tenant A updates price table | Pricing entries for Tenant A; leave Tenant B untouched if independent |
| User updates cart | Cart entry for that specific tenant and user |
| User's permissions are revoked | Permission-dependent results for that user; ensure new permissions take effect immediately per policy |
| Global policy changes | Policy-dependent entries, potentially across multiple tenants or groups |

TTL caps how long an entry is reused, but does not always satisfy immediate permission revocation or data deletion. If permissions were just revoked, the app may need to check current permissions before returning cached data, actively purge related entries, or embed a permission version in the key so old entries stop matching.

In multi-server deployments, invalidation must reach every location holding a copy. With local Caffeine, evicting in one process does not clear other processes. With shared Redis, deleting the right key updates all consumers of that key, though overly broad deletes should be avoided. Use change events, object-to-key indexes, or versioned namespaces to manage invalidation at scale.

Avoid pattern-scanning the entire keyspace on every update. As key counts grow, full scans and bulk deletes become expensive. Designing keys and invalidation indexes upfront enables targeted, scoped deletion.

## 9. Common Scope Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Omitting tenant ID from tenant-scoped cache keys | Users in one tenant receive another tenant's data | Include tenant in keys and enforce membership/authorization in services |
| Omitting user ID from profile or cart keys | Users see other accounts' data | Key by user, plus tenant where applicable |
| Sharing a cache across differing permission levels | Data leaks or showing unauthorized content | Partition by permission/resource; check permissions before returning |
| Adding user ID to all public caches | Duplicate copies, bloated memory, lower hit rate | Add user ID only when output actually depends on the user |
| Mixing public and private fields in one shared object | Private fields exposed alongside public data | Separate fields by scope and assemble in the application layer |
| Treating TTL as an authorization mechanism | Stale access continues after permissions change | Authenticate/authorize per access; invalidate or version permissions when needed |
| Letting clients pick cache keys or query Redis directly | Attackers can probe or access other principals' data | Build keys server-side from authenticated identity; restrict cache access |

### HTTP Caching, CDNs, and Personalized Responses

Data scope also matters for browser, reverse proxy, and CDN caches. A public response may suit shared caching if policy permits. Responses tied to login or personal data need appropriate directives, such as `Cache-Control: private` to restrict caching to the user's client or `Cache-Control: no-store` when responses must never be stored. Directive choice must match sensitivity and intended client/proxy behavior.

The `Vary` header specifies which request headers alter the response, such as `Accept-Language`. It helps HTTP caches distinguish variants, yet does not replace authentication and authorization. Specifically, never assume `Vary: Authorization` alone protects private responses across every proxy/CDN setup. Inspect actual cache behavior across the entire path and apply proper directives.

## 10. Measuring After Partitioning Caches

Proper partitioning lowers leak risk and clarifies invalidation. However, overly granular keys can inflate entry count and drop hit rates. After changing your design, measure at least:

- **Hits/misses by cache and scope:** Public, tenant, and user caches behave very differently; a blended average hides underperforming scopes.
- **p95/p99 latency:** Compare cached reads against origin loads, including network and deserialization costs when using Redis.
- **Origin read count:** Verify caching genuinely reduces DB queries or service calls.
- **Capacity and evictions:** Per-user keys can multiply entries quickly; monitor size, entry count, and eviction rate.
- **Freshness and correctness:** Test behavior after updates, tenant switches, permission changes, and account logouts/logins.

A high hit rate does not prove partitioning is correct. A mis-scoped shared cache can boast a huge hit rate precisely because many users hit the same key—which is actually a symptom of a data leak. Tests must prove User A can never receive data belonging to User B or Tenant B, even when both requests share the same application server and Redis instance.

## 11. Pre-Production Checklist

- [ ] Documented who is allowed to receive each type of output.
- [ ] Identified data shared at global, regional, tenant, or group levels.
- [ ] Identified data private to user, session, or resource permissions.
- [ ] Cache keys include all result-altering dimensions and required tenant/user boundaries.
- [ ] Keys exclude passwords, tokens, and raw personal info.
- [ ] Public and private data are separated where policies differ.
- [ ] Application authenticates and authorizes before returning cached data.
- [ ] Defined invalidation for changes to data, membership, or permissions.
- [ ] Verified HTTP/CDN cache headers if responses pass through proxies or browsers.
- [ ] Measured hits/misses, latency, origin queries, capacity, and evictions per scope.

## 12. Self-Check

An e-commerce app has three datasets: (a) localized public product names and descriptions; (b) enterprise contract pricing; (c) user shopping carts. The app runs multiple instances sharing Redis.

1. Propose a scope and an example key for each dataset.
2. What could go wrong if the contract-pricing key contained only the product SKU?
3. Why does multiple instances sharing Redis not mean shopping carts are shared across all users?
4. When a user loses permission to view a price list, does waiting for TTL expiration always satisfy the requirement?

**Suggested Answers:**

1. Name/description can be shared by SKU and locale, e.g., `catalog:product:v1:locale=vi:sku=SKU-42`. Contract pricing requires tenant and customer/contract scope, e.g., `tenant:acme:price:v1:contract=C-17:sku=SKU-42`. Cart requires tenant and user, e.g., `tenant:acme:user=usr-8f31:cart:v1`.
2. Prices from different tenants or contracts would collide in the same cache entry.
3. Redis is shared infrastructure; each cart still has its own principal-scoped key and the app must only read the key matching the authenticated user.
4. No. If revocation must take effect immediately, you need live permission checks and proper invalidation/permission versioning; TTL alone can leave stale access open too long.

When designing a cache for a feature, start with **who is permitted to receive the exact same result**. From that answer, derive key scope, storage location, TTL policy, invalidation, and effectiveness metrics. This ensures you gain caching benefits while preserving strict boundaries between users and organizations.
