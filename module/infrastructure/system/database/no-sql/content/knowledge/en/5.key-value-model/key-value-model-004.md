# Key Design for Login Sessions, Configuration, and Lookup Data

The **key–value model** stores a value under a specific key. Once the application knows the key, retrieving the value is typically straightforward: `GET key`, `SET key value`, or the equivalent operation in the chosen DBMS. Yet this strength brings a design responsibility: **the application must define which key represents which object, over what scope the key is unique, how long it lives, and what to do when the value changes or disappears**.

Three very common use cases are:

- **Login sessions:** looking up authentication state from a random token, with expiration and revocation support.
- **Configuration:** reading application settings by environment, service, and customer; knowing which layer takes precedence and when changes take effect.
- **Lookup data:** resolving a code, normalized name, or external key into an internal ID or frequently used data; controlling staleness and consistency with the authoritative source.

Even though all three follow `key -> value`, they have **different rules for identity, lifetime, updates, security, and reliability**. You cannot apply one generic `"user:" + id` pattern with a single TTL to all three.

This lesson uses Redis in examples because its key syntax is clear and it supports TTLs, conditional commands, and multiple value types. These naming, partitioning, and lifecycle principles also apply to many other key–value stores, though details of atomicity, durability, consistency, and TTL handling always depend on the specific product.

## 1. Start from the Access Pattern, Not the Key Name

In a key–value model, first identify **what information the application uses to access the data**.

| Use Case | What Does the App Know at Read Time? | What Must It Retrieve? | Typical Desired Lifetime |
|---|---|---|---|
| Session validation | Token from cookie or request | User ID, tenant, status, and expiration timestamp | Short, with controlled renewal |
| Service-wide configuration | Environment, service name | Shared settings or a versioned snapshot | Longer; updated by version |
| Tenant-specific configuration | Authenticated tenant, feature | Override values or effective configuration | Per update and caching policy |
| SKU lookup | Tenant and normalized SKU | Product ID or product snapshot | TTL aligned with change rate |
| Partner code lookup | Feed source, partner account, external code | Internal ID | May require durable storage depending on business rules |
| Low-churn catalog lookup | Category code | Display labels, metadata | Longer; needs an invalidation mechanism |

The core difference does not lie in key length. It lies in **result correctness under concurrent access, value updates, key expiration, and key–value store unavailability**.

For example, a cache miss on an SKU can query the primary database and recover. By contrast, a vanished session forces users to log in again. A payment setting read for the wrong tenant can cause severe impact even though the `GET` took only a few milliseconds.

## 2. A Good Key Must Clearly Express Scope and Meaning

A useful naming convention can consist of these parts:

~~~text
<group>:<key-version>:<environment>:<service>:<scope>:<identifier>
~~~

Not every key needs all of these segments. The pattern can be shorter when environments are already isolated by separate clusters or databases. What matters is that **keys of the same shape always carry the same semantics**.

Illustrative examples:

~~~text
auth:session:v1:prod:7f83b1657ff1fc53...
cfg:v2:prod:checkout:global
cfg:v2:prod:checkout:tenant:shop-17
lookup:product-sku:v1:prod:shop-17:SP-001
lookup:category:v1:prod:vi-VN:ACCESSORY
rate:login:v1:prod:account-284
~~~

For every pattern, answer:

1. **What is the namespace?** Does this key belong to sessions, configuration, lookups, or rate limiting?
2. **Is a version needed in the name?** If the value format or key-generation rule changes, how do you migrate incrementally?
3. **What is the uniqueness scope?** System-wide, per tenant, per service, per locale, or per environment?
4. **Where does the identifier come from?** Has it been authenticated and normalized?
5. **Who creates, updates, and deletes the key?** A single service or multiple producers?
6. **Are TTL and eviction permitted?** What is the business impact if a key is lost?
7. **Who can observe the key name?** Does the key contain secrets or personal data?

### 2.1. Delimiting and Encoding Key Components

Naive string concatenation easily causes collisions:

~~~text
tenant = "a:b", code = "c"  -> lookup:a:b:c
tenant = "a",   code = "b:c" -> lookup:a:b:c
~~~

Two distinct input pairs produce the exact same key.

This can be solved with a **predefined format**: validate each component's allowed character set, length-prefix segments, percent-encode under a uniform rule, or use a prefixed hash. Never let arbitrary user input inject delimiters and assume unambiguous reverse splitting.

For example, if an SKU allows only uppercase ASCII letters, digits, and hyphens, the application can normalize it to `skuKey` before joining. System-generated tenant IDs should also enforce a valid ID format. If free-form text or Unicode is unavoidable, use a deterministic encoder and test special characters, whitespace, and casing.

### 2.2. Keep Sensitive Data Out of Key Names

Never place raw passwords, access tokens, session tokens, one-time codes, or sensitive personal data directly inside key names. Key names frequently appear in logs, monitoring tools, traces, and operational dumps.

Instead of:

~~~text
session:raw-token-from-user
~~~

derive the key from a **one-way digest** of a high-entropy token—such as SHA-256 or an HMAC with a server-managed secret key, depending on the threat model:

~~~text
auth:session:v1:prod:<token-digest>
~~~

The digest remains a technical identifier that should still be protected in logs and operational tooling. Avoid logging either raw tokens or digests unless explicitly required and approved for diagnostics.

## 3. Session Design: Token, Key, and Value Have Distinct Roles

Server-side login sessions typically use an **opaque session token** generated by the server after successful authentication. The browser holds the token in a cookie; each request sends it back so the server can locate the corresponding session.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as Application
    participant KV as Key–value store

    U->>A: Log in with credentials
    A->>A: Authenticate and generate random token
    A->>A: Compute digest(token)
    A->>KV: SET session:<digest> -> state, TTL
    KV-->>A: Write succeeded
    A-->>U: Set-Cookie session=<token>
    U->>A: Request with cookie
    A->>A: Compute digest(token)
    A->>KV: GET session:<digest>
    KV-->>A: User ID + expiration + metadata
    A->>A: Check status and permissions
    A-->>U: Authorized response
~~~

The **token** is proof of session possession; the **key** is the lookup address; the **value** describes the user and session lifecycle. Never treat the token as a user ID, and never use an email or phone number as a session key. Multiple devices or multiple logins for the same person must be able to exist as independent sessions.

Example value:

~~~json
{
  "userId": "u-2048",
  "tenantId": "shop-17",
  "createdAt": "2026-11-14T08:00:00Z",
  "lastSeenAt": "2026-11-14T08:03:00Z",
  "absoluteExpiresAt": "2026-11-21T08:00:00Z",
  "authLevel": "PASSWORD_MFA",
  "sessionVersion": 2
}
~~~

This is illustrative data. Store only attributes genuinely needed for session handling, authorization, or administration. Attributes that can change unexpectedly—such as user roles, tenant access, and account status—require a **refresh and revocation policy**. Caching roles indefinitely inside a session can leave stale privileges active after access is revoked.

### 3.1. Generating Sufficiently Strong Tokens

Tokens must be generated using a cryptographically secure pseudorandom number generator (CSPRNG) with enough entropy to resist guessing—for example, 32 random bytes encoded with unpadded base64url:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class SessionTokens {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SessionTokens() {}

    public static String newToken() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

This snippet demonstrates token generation only; it omits full login handling, cookie management, in-memory secret hygiene, and session persistence. Never use standard `Random`, timestamps, or `userId + currentTimeMillis` as security tokens.

For a high-entropy random token, a deterministic SHA-256 digest can serve as the lookup key; an HMAC with a server-side secret adds an extra defense layer when required by the design. Either way, **the raw token must remain secret**, and full authentication/authorization checks must still be enforced.

### 3.2. Session Cookies

Example header:

~~~http
Set-Cookie: __Host-session=<opaque-token>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Key attributes:

- `Secure`: the browser sends the cookie only over HTTPS.
- `HttpOnly`: page JavaScript cannot directly read the cookie.
- `SameSite`: mitigates certain cross-site request scenarios; application-appropriate CSRF protection is still required.
- `__Host-` prefix: when supported by the browser, enforces `Secure`, `Path=/`, and no `Domain` attribute to reduce domain-level cookie overwrite risks.

Never put session tokens in URLs, where they leak into browser history, server logs, or referrer headers. TLS and origin/cookie policies are part of session design, but they do not replace service-side authorization checks.

## 4. Session TTL: Idle Expiration and Absolute Expiration

Sessions typically involve at least two lifetime concepts:

- **Idle timeout:** the session expires if no qualifying activity occurs within the configured window.
- **Absolute timeout:** the session expires no later than a fixed deadline, even if the user remains continuously active.

Example:

~~~text
Login time:               08:00, Nov 14
Idle timeout:             15 minutes
Absolute timeout:         7 days
Qualifying activity at:   08:03, 08:10, 08:20
Absolute deadline:        08:00, Nov 21
~~~

In Redis, a session can be created with an initial TTL:

~~~redis
SET auth:session:v1:prod:<tokenDigest> '{"userId":"u-2048","absoluteExpiresAt":"2026-11-21T08:00:00Z"}' EX 900 NX
~~~

Here:

- `EX 900` sets a 900-second expiration.
- `NX` writes only if the key does not already exist, which is useful when creating a new session.
- Ordinary `GET` or `HGETALL` calls **do not extend TTL automatically**.
- `EXPIRE key seconds` can update TTL after verifying the session is still valid.

When implementing a sliding idle timeout, do not blindly call `EXPIRE 900` on every request and forget the absolute deadline. The new remaining lifetime should be capped:

\[
TTL_{\text{new}} = \min(T_{\text{idle}},\ T_{\text{absolute}} - T_{\text{now}})
\]

If `T_absolute <= T_now`, the session must be rejected and can be deleted. Checking the token, status, and renewal must account for concurrency and logout/revocation; if multiple commands must form an atomic state transition, use an atomic mechanism supported by the DBMS.

### 4.1. TTL Is Not a Millisecond-Exact Guarantee

TTL is a storage and cleanup mechanism; the DBMS may reclaim memory asynchronously, while access-blocking timing depends on how the engine checks expiration. For sessions, the application should keep **an explicit expiration timestamp in the state contract** and check it whenever strict guarantees are required.

Never treat "key still exists" as the complete authentication check if the user account has been locked, the session revoked, or the absolute deadline passed.

### 4.2. Sliding Expiration Should Not Renew on Every Background Request

Static assets, polling endpoints, or background APIs can keep a session from ever reaching its idle timeout even after the user has walked away. Define **what counts as qualifying activity**, perhaps renewing only on interactive actions or throttling `lastSeenAt` updates so every read does not turn into a Redis write.

## 5. Logout, Revocation, and Multi-Session Management

If each session has an independent key, logging out on one device is straightforward:

~~~redis
DEL auth:session:v1:prod:<tokenDigest>
~~~

However, "log out of all devices" is harder. Never run `KEYS auth:session:*` to scan the entire keyspace in large systems.

One approach is maintaining a secondary index:

~~~text
auth:user-sessions:v1:prod:u-2048 -> set of session digests/IDs
~~~

On session creation, add the session to the set; on revocation, delete the session and update the set. **The secondary set can drift** if sessions expire on their own without removing set members, or if one of several writes fails. Design appropriate cleanup and synchronization mechanisms.

Another approach is **session generation/version**:

~~~text
user:u-2048:sessionGeneration = 8
session value: sessionGeneration = 8
~~~

When an admin revokes all sessions, increment the generation via a consistent operation; every request compares the session's version against the current version. This design requires a reliable store for the generation value, a clear caching policy, and fallback handling if the check store is unavailable.

The right choice depends on product requirements:

- Revoke a single session or all sessions?
- Must revocation take effect immediately, or is a short delay acceptable?
- Must the system list currently logged-in devices?
- Must logins remain functional while a replica lags?
- Are unexpected logouts acceptable if the cache/session store loses data?

If revocation requirements are strict, do not rely solely on an eventually consistent cache replica without bounding the staleness window.

### 5.1. Session Rotation

After login, privilege elevation, or a critical security event, generate a new session token and invalidate the old one to mitigate session fixation risks. During rotation, guard against two concurrent requests using the old session and inadvertently restoring revoked state. Use transactions, scripts/atomic commands, or versioning appropriate for your topology.

### 5.2. Server-Side Sessions vs. Self-Contained JWTs

A signed, self-contained JWT with claims can be verified without querying a session store on every request. However, **immediate revocation** or per-device tracking often still requires revocation lists, versioning, or a backing session store. Conversely, stateful opaque sessions on the server are easy to revoke by deleting a key, at the cost of depending on session-store availability.

Neither option is "always better"; choose based on security requirements, traffic profile, lifetime, availability, and operational complexity.

## 6. Key Design for Configuration: Global, Environment, and Tenant

Configuration differs from sessions in that many requests read the same values, **writes are infrequent**, auditing is required, and you must know which source currently takes precedence.

For example, a checkout service has settings:

~~~json
{
  "currency": "VND",
  "maxCartItems": 50,
  "reservationMinutes": 15,
  "enableVoucherStacking": false
}
~~~

An application may layer:

- Defaults packaged in code.
- Environment settings for `dev`, `staging`, `prod`.
- Region or deployment-cluster settings.
- Per-tenant or customer-tier overrides.
- Feature flags targeting authorized user segments.

Avoid creating an ambiguous `config:checkout` key that obscures which environment it belongs to. A clearer convention:

~~~text
cfg:v1:prod:checkout:global
cfg:v1:prod:checkout:region:ap-southeast
cfg:v1:prod:checkout:tenant:shop-17
cfg:v1:prod:checkout:tenant:shop-42
~~~

Each key can hold an object grouping related properties:

~~~json
{
  "revision": 12,
  "updatedAt": "2026-11-14T08:00:00Z",
  "updatedBy": "config-service",
  "data": {
    "maxCartItems": 80,
    "enableVoucherStacking": true
  }
}
~~~

`updatedBy` in this example should be a service identifier or non-secret audit metadata. In serious configuration systems, change history and edit permissions are normally stored in a controlled authoritative system rather than relying solely on cached values.

## 7. Precedence Order and Configuration Merging

If both global and tenant levels define `maxCartItems`, the application must enforce an **explicitly documented precedence order**.

Example policy:

~~~text
Code defaults
  -> Environment-wide global
  -> Region overrides
  -> Tenant overrides
  -> Explicitly defined special feature rules
~~~

Later layers override earlier layers. Still, rules for **deep object merging**, **whole-array replacement**, **null handling**, and **clearing an override** must be clearly defined.

Example:

~~~json
// Global
{
  "maxCartItems": 50,
  "reservationMinutes": 15,
  "enableVoucherStacking": false
}
~~~

~~~json
// Tenant shop-17 specifies only the overridden field
{
  "maxCartItems": 80
}
~~~

Desired result under field-level merging:

~~~json
{
  "maxCartItems": 80,
  "reservationMinutes": 15,
  "enableVoucherStacking": false
}
~~~

Conversely, if code treats an override as **replacing the entire object**, the other two fields vanish. This is a major configuration-contract distinction, not a minor implementation detail.

### 7.1. Three States That Must Be Distinguished

- **No override present:** inherit the value from the prior layer.
- **Override with `false` or `0`:** valid values that must never be treated as "missing."
- **Override with `null`:** must be explicitly defined as delete, disable, revert to default, or invalid.

A common bug:

~~~javascript
// Wrong if 0 or false are valid override values.
const effectiveValue = tenantValue || globalValue;
~~~

If `tenantValue = false` or `0`, this code falls back to global. For single fields, use explicit existence checks or nullish coalescing **only when `null` explicitly means "no override."** For multi-field merging, use a merge function with an explicit contract and validation.

### 7.2. Type and Domain Validation

Configuration records should be validated just like business data:

- `maxCartItems` must be a positive integer within an allowed range.
- `reservationMinutes` must be bounded to prevent locking inventory indefinitely.
- `enableVoucherStacking` must be a Boolean.
- Critical settings must have safe defaults and a defined policy when config cannot be loaded.
- Avoid letting arbitrary config toggles bypass invariants that belong in the domain layer.

Bad configuration can trigger widespread service outages. Approval workflows, access control, versioning, pre-rollout validation, and rollback capability are especially critical for settings affecting payments, security, or data integrity.

## 8. Consistent Configuration Updates Across Concurrent Readers

Suppose a configuration change must update two fields together:

~~~json
{
  "reservationMinutes": 20,
  "enableVoucherStacking": true
}
~~~

If written to two independent keys, an instance could read the new field from the first key while still reading the old field from the second. For properties that must change together, consider a **configuration snapshot**:

~~~text
cfg:v1:prod:checkout:snapshot:rev-12 -> full object for revision 12
cfg:v1:prod:checkout:snapshot:rev-13 -> full object for revision 13
cfg:v1:prod:checkout:current -> rev-13
~~~

A rollout workflow:

1. Create and validate the complete `rev-13` snapshot.
2. Ensure the snapshot is readable.
3. Flip the `current` pointer to `rev-13` via an appropriate operation.
4. Readers fetch the current revision first, then load that exact snapshot.
5. Retain older snapshots long enough for in-flight readers; clean them up later per policy.
6. To roll back, point `current` back to a previously validated revision.

Note: when readers read the pointer and then the snapshot, the system must ensure the snapshot has not been deleted or mutated mid-flight. Redis provides atomicity for many single commands; not every `GET`-then-`SET` sequence or multi-key update is automatically a full transaction. When revision comparison and conditional updates are needed, use `WATCH/MULTI/EXEC` or scripts compatible with Redis and your cluster topology.

### 8.1. Configuration TTLs Differ from Session TTLs

Do not blindly apply a 15-minute TTL to all configuration keys just because sessions use 15 minutes. For configuration, distinguish:

- **Source of truth:** the configuration management system or durable database.
- **Cached config copy:** may have a TTL, revision, and invalidation mechanism.
- **Acceptable staleness window:** perhaps a few seconds for feature flags, yet very short or zero for certain security policies.
- **Behavior on cache miss:** reload from source; if the source is also down, serve last-known-good or fail closed? Decide based on risk.

If a Redis key is the **sole source** of critical configuration, eviction or data loss can alter system-wide behavior. Establish appropriate backup, recovery, auditing, and write-access controls.

### 8.2. Secrets Are Not Arbitrary Config Values

Database passwords, private keys, and third-party access tokens should be managed through a dedicated secrets manager and access-control system with proper encryption, rotation, and auditing. Never mix secrets into configuration values that get cached or logged alongside ordinary metadata.

## 9. Lookup Data: From Business Keys to Stable IDs

A common requirement:

> A merchant enters SKU `"sp-001"`. The system must find the product belonging to the right tenant.

In the authoritative database, products may use a stable technical `productId` and a unique index on `(tenantId, skuKey)`. The key–value layer stores a lookup mapping:

~~~text
lookup:product-sku:v1:prod:shop-17:SP-001 -> p-101
~~~

Here:

- `shop-17` scopes the tenant.
- `SP-001` is the SKU normalized using the exact same rules as the primary store.
- `p-101` is the stable product identifier.
- `v1` denotes the key/value contract version.
- `prod` separates environments when sharing storage infrastructure.

This layout lets two tenants use the same SKU `SP-001` without colliding.

### 9.1. A Lookup Key Is Not a Business Unique Constraint

Having a cache key containing `(tenantId, skuKey)` **does not mean the primary database enforces SKU uniqueness**. A cache can be cleared, expire, or be overwritten. If SKUs must be unique within a tenant, the authoritative store needs a unique index, conditional write, transaction, or equivalent DBMS consistency mechanism.

Treat a lookup store as an **acceleration index**, unless the architecture explicitly designed it as the source of truth and verified the required durability and consistency properties.

### 9.2. Cache-Aside for Lookup Data

A typical read flow:

~~~mermaid
flowchart TD
    A["Receive authenticated tenant and SKU"] --> B["Normalize SKU"]
    B --> C["Build lookup key"]
    C --> D["Read cache"]
    D --> E{"Valid value present?"}
    E -->|Yes| F["Return Product ID / data"]
    E -->|No| G["Query primary source"]
    G --> H{"Found?"}
    H -->|Yes| I["Cache value with TTL"]
    I --> F
    H -->|No| J["Return Not Found and apply negative-cache policy"]
~~~

Pseudocode:

~~~python
def lookup_product_id(tenant_id, raw_sku):
    # tenant_id comes from the authenticated context.
    sku_key = normalize_sku(raw_sku)
    cache_key = build_key("lookup", "product-sku", "v1",
                          "prod", tenant_id, sku_key)

    cached = cache.get(cache_key)
    if cached is not None:
        if cached == "NOT_FOUND":
            return None
        return cached

    product = product_repository.find_by_tenant_and_sku(
        tenant_id, sku_key
    )
    if product is None:
        cache.set(cache_key, "NOT_FOUND", ttl_seconds=15)
        return None

    cache.set(cache_key, product.id, ttl_seconds=300)
    return product.id
~~~

This is pseudocode; `build_key` and the other helpers are mechanisms you must implement. The `"NOT_FOUND"` sentinel must be encoded distinctly from any valid ID. The 15- and 300-second TTLs are **illustrative assumptions**, not universal parameters for every system.

### 9.3. Negative Caching and Newly Created Data

When an SKU does not exist, caching a negative result briefly can absorb repeated lookup storms. Yet if a user immediately creates a product with that SKU, a lingering negative cache entry will falsely return "not found" for a window.

Mitigate this via cache invalidation on the product-creation path, very short negative TTLs, or strong primary reads for sensitive operations. Never keep negative entries alive too long for data that can be created at any moment.

## 10. Lookups Can Become Stale After Data Changes

Suppose a merchant renames `p-101`'s SKU from `SP-001` to `KB-001`.

Authoritative source after update:

~~~text
(tenantId = shop-17, skuKey = KB-001) -> productId = p-101
~~~

Pre-update cache may still hold:

~~~text
lookup:product-sku:v1:prod:shop-17:SP-001 -> p-101
~~~

Meanwhile, the new lookup entry may not exist yet. If the application updates the database without accounting for the cache, users may still resolve the old code or fail to find the new one.

A basic invalidation flow requires:

1. Normalize and write the new SKU in the primary source, subject to its unique constraint.
2. Once the primary change commits, invalidate the old lookup key.
3. Invalidate the new lookup key or write the new mapping per cache policy.
4. Handle concurrent in-flight requests and cache-deletion failures.
5. If multiple cached views exist by locale, tenant, or variant, identify all dependent keys.

### 10.1. Why Deleting the Cache Does Not Guarantee Zero Staleness

A classic race condition:

~~~text
Request A hits a cache miss
Request A reads the old value from the database

Request B updates the database to the new value
Request B deletes the cache key

Request A writes the old value into the cache after B's delete
~~~

Now the cache holds stale data even though the write path performed invalidation. TTL bounds the staleness window; if the business cannot tolerate stale reads, implement **versioning, revision checks on read, conditional cache updates, or another synchronization strategy**.

Common approaches:

- **Bounded TTL:** simple, suitable when bounded staleness is acceptable.
- **Event-driven invalidation:** shrinks staleness, though it depends on event delivery and consumer reliability.
- **Version inside cache value:** readers verify revisions against the source or a trusted token when needed.
- **Versioned/epoch keys:** bumping the version steers readers away from old keys; requires version management and cleanup of old keys.
- **Bypass cache for critical reads:** query the authoritative source whenever strict freshness is required.

No "single cache delete" replaces a consistency model aligned with business contracts.

## 11. Should the Lookup Value Be an ID or the Full Document?

Two strategies:

~~~text
lookup:product-sku:...:SP-001 -> p-101
~~~

or

~~~json
{
  "productId": "p-101",
  "name": "Mechanical Keyboard",
  "priceMinor": 450000,
  "revision": 18
}
~~~

### Storing Only the ID

Advantages: compact value, minimal stale data, clean resource identification. Disadvantage: after resolving the ID, the caller may still need to fetch the product from the primary store or another cache.

### Storing a Product Snapshot

Advantages: saves queries on hot read paths. Disadvantage: prices, availability, or visibility rules can go stale. Define which fields may be cached, for how long, and whether the authoritative source must be rechecked before actions with business consequences.

For example, category display names can tolerate a few minutes of staleness. Checkout pricing, stock counts, quotas, or access permissions should generally not rely solely on a stale snapshot without consistency checks at write time.

### Durable Lookup Data Differs from Cache

A mapping table `(provider, externalOrderId) -> internalOrderId` may be **long-lived business data requiring uniqueness**. If losing the mapping would cause duplicate orders or misattribution, do not treat it as an evictable cache. Use a key–value database with proper durability, conditional writes, and backups—or persist the mapping in a transactional authoritative store and cache lookup results.

## 12. Distinguishing Missing Keys, Empty Values, and System Errors

In a key–value model, these states must be handled distinctly:

| Condition | Meaning | Recommended Handling |
|---|---|---|
| **Key does not exist** | Not cached yet, TTL expired, or record genuinely absent | Query primary source if acting as cache; otherwise run source-of-truth not-found flow |
| **Key exists with empty/`null` value** | Could be valid state or corrupted payload | Define value schema explicitly; never guess |
| **Connection error / timeout** | Unknown whether the key exists | Follow data-specific fail-open/fail-closed policy with observability and bounded retries |
| **Unsupported value version** | Reader and writer are incompatible | Bypass cache and reload/adapt, or fail per policy |
| **Expired key** | No longer valid per TTL | Sessions typically reject; caches reload |
| **Wrong value type** | Write, deployment, or migration bug | Do not coerce silently; log and fix the writer |

**Never treat a Redis timeout as "session not found, let the user through anyway."** For authentication, if a session cannot be verified, enforce a defined safe behavior—typically denying access or requiring re-authentication.

For non-security lookup caches, cache errors can be treated as cache misses falling back to the primary source, while accounting for load spikes hitting the source if the cache fails. For configuration, error handling depends on criticality: validated last-known-good settings may be acceptable for some configs, whereas security settings should never silently weaken via unsafe defaults.

## 13. TTL, Eviction, and Retention: Avoid One-Size-Fits-All Policies

In Redis, TTL governs key lifetime; the **eviction policy** dictates how the server reacts when hitting memory limits. These are two distinct mechanisms.

Example:

~~~redis
SET lookup:category:v1:prod:vi-VN:ACCESSORY '{"label":"Accessories"}' EX 3600
TTL lookup:category:v1:prod:vi-VN:ACCESSORY
DEL lookup:category:v1:prod:vi-VN:ACCESSORY
~~~

Notes:

- `TTL` returns remaining seconds, or special codes if the key is missing or has no expiry.
- `GET` does not automatically extend expiration.
- Value-updating commands may alter or clear TTL depending on syntax; pass the appropriate option to preserve TTL if needed.
- Uniform TTLs can cause synchronized waves of cache misses. Add **jitter** to cache TTLs to spread expiration times.
- Handle premature key eviction explicitly; having a TTL does not guarantee a key survives until `TTL == 0`.

Comparison:

| Data Group | TTL | Eviction Acceptable? | Behavior on Loss |
|---|---|---|---|
| Login sessions | Idle + absolute, enforced in logic | Usually restricted/tightly controlled | Users must re-authenticate; never bypass checks |
| Config cache | Per update/revision policy | Only with fallback source and recovery logic | Reload from source or controlled last-known-good |
| Lookup cache | Per acceptable staleness | Usually yes, if backed by source of truth | Cache miss and reload |
| Business key registry | Per business lifecycle | Not arbitrarily | Loss can break uniqueness/consistency invariants |
| Rate-limit counters | Per rate-limit window | Evaluate impact on protection rules | Losing counters may reset quotas |

Never rely on eviction as a guaranteed business deletion mechanism. For durable data or critical identifiers, evaluate persistence, replication, failover, backups, and recovery according to the store's guarantees.

## 14. High Load: Hot Keys, Memory, and Cache Stampedes

Key design also governs scalability. A single hot key can create a bottleneck even when total key count is large.

### 14.1. Hot Keys

Example:

~~~text
cfg:v1:prod:checkout:global
~~~

If every checkout request hits the same key without local caching, it can become a hot spot at the Redis/network tier. You do not necessarily need to shard that key manually across copies; for read-heavy, write-rare configuration, in-process application caching with short TTLs or push/refresh notifications often works well.

Similarly, a key like `lookup:trending-product:...` may absorb tens of thousands of requests per second. Consider local caches, CDNs for public data, request coalescing, and the DBMS's read-scaling capabilities.

### 14.2. Cache Stampedes

When a popular key expires, thousands of concurrent requests miss simultaneously and stampede the primary database. Mitigations:

- **TTL jitter** so keys do not expire in lockstep.
- **Single-flight / request coalescing** per instance, or distributed if truly needed.
- **Stale-while-revalidate** when business rules tolerate serving slightly stale data during refresh.
- **Controlled cache warmup** for critical keys ahead of traffic spikes.
- **Concurrency limits toward the primary source** with explicit errors when capacity is exceeded.

If using a Redis lock via `SET lock:key token NX PX ...` to coordinate refreshes, release it only after verifying ownership of the token—typically via an atomic script; never call `DEL lock:key` unconditionally, as it could delete another process's lock after an earlier lock expired. For operations requiring strict fencing, a simple lock alone is still insufficient.

### 14.3. Many Small Keys Are Not Always Cheaper Than One Large Key

Every key carries metadata and memory-allocator overhead. Millions of tiny keys can consume far more RAM than the sum of their value bytes. Conversely, an oversized JSON value forces every read/write to transmit and parse large payloads.

Estimate carefully:

- Concurrent active sessions and average session size.
- Tenant count × config types × retained versions.
- Lookup key count, hit/miss ratio, TTL, and hot-item skew.
- Per-engine metadata, index, replication, fragmentation, and backup overhead.
- Key creation/deletion rates and expiration bursts.
- Connection counts, network I/O, command latency, and hottest keys.

Never estimate capacity simply as `key count × JSON string length`. Measure actual memory usage with representative data on the target store.

## 15. Multi-Key Operations: Atomicity and Consistency

A single `SET` has clear semantics. Business workflows, however, often require **mutating multiple keys together**:

- Creating a session and adding it to the user's session set.
- Changing an SKU: removing the old lookup, creating the new lookup.
- Publishing config: saving a snapshot and updating the pointer.
- Reserving an identifier: creating a mapping and writing the primary object.

Key–value stores differ in atomicity boundaries. In Redis, individual commands execute atomically; `MULTI/EXEC`, `WATCH`, and scripts support certain coordinated patterns. In Redis Cluster, multi-key commands/scripts/transactions impose hash-slot constraints; do not assume arbitrary key combinations behave as they do on a single instance.

### 15.1. Avoid Letting Secondary Keys Become Sources of Conflict

If primary product data lives in database A while lookup cache lives in Redis B, no default distributed transaction updates both simultaneously. A common pattern is:

1. Update the primary source within its own local transaction.
2. Record an outbox/event in that same transaction boundary if reliable event delivery is needed.
3. Consumers receive the event and invalidate/update the cache idempotently.
4. Set a TTL to bound impact if the event pipeline temporarily fails.
5. Read directly from the primary source when business rules demand fresh or strictly consistent data.

An asynchronously updated lookup cache works well for catalog browsing, but should not solely govern order placement or resource authorization where strict consistency is required.

### 15.2. Designing Keys with Grouping Operations in Mind

Some applications want multiple keys for the same tenant or entity to land in the same slot for multi-key operations. Redis Cluster supports **hash tags** in key syntax, for example:

~~~text
session:{u-2048}:s-01
session:{u-2048}:s-02
user-session-index:{u-2048}
~~~

The substring inside `{...}` determines the Redis Cluster hash slot, allowing keys sharing a tag to colocate in the same slot. This illustrates the key-grouping mechanism only—it is not a recommendation to expose user IDs in session keys or pin all user data into one partition at every scale.

**Trade-off:** forcing many keys into one slot can create hot spots. Use hash tags only when coordinated multi-key operations genuinely require them, and bound load per tagged group. Never add hash tags everywhere merely for cosmetic naming.

## 16. Monitoring and Operating a Key–Value Store

Unlike relational databases with explicit tables and schemas, a key–value store often holds diverse key families written by different teams. Without ownership, lifetime, and metric conventions, operations quickly become unmanageable.

A minimal operational contract per namespace:

| Property | Session | Configuration | Lookup |
|---|---|---|---|
| Owner | Auth service | Config service | Product/read service |
| Key pattern | `auth:session:v1:...` | `cfg:v1:...` | `lookup:product-sku:v1:...` |
| Value | Session state, expiration | Versioned snapshot | ID / snapshot / sentinel |
| Source of truth | Designated session store | Audited config source | Product DB |
| TTL | Idle + absolute | Per cache/revision policy | Per freshness target |
| On miss | Reject session / re-login | Load source or last-known-good per policy | Query database |
| On store failure | Never bypass auth | Depends on setting criticality | Bounded fallback possible |
| Metrics | Active sessions, logouts, expirations, lookup latency | Active revision, propagation lag | Hit/miss, staleness, fallback latency |

Beyond latency and throughput, monitor:

- Key count and memory usage per namespace.
- Cache hit/miss rates, negative-cache hits, and invalidation failures.
- Session creations, expirations, revocations, and expired-session access attempts.
- Propagation lag from config publication to instance adoption.
- Key evictions, anomalous TTLs, timeouts, failovers, and connection saturation.
- Top hot keys or key groups **using bounded aggregation**, avoiding unbounded user ID or SKU labels in metrics.
- Database fallback counts and primary-source load spikes during cache degradation.

Never run full-keyspace scans like `KEYS *` on large datasets just to count keys or debug. Redis provides incremental `SCAN`, though usage must still be rate-limited and you must remember scan results are not a consistent point-in-time snapshot of a mutating keyspace.

## 17. End-to-End Implementation Scenario

Suppose a multi-tenant inventory SaaS platform requires login authentication, per-store configuration, and SKU lookups. Incoming API requests follow this sequence:

~~~mermaid
flowchart TD
    A["Request with cookie and SKU"] --> B["Hash token, look up session"]
    B --> C{"Session valid and unexpired?"}
    C -->|No| D["401 or appropriate auth flow"]
    C -->|Yes| E["Extract authenticated tenant/identity"]
    E --> F["Read tenant effective config"]
    F --> G{"Config valid?"}
    G -->|No| H["Handle per config-failure policy"]
    G -->|Yes| I["Normalize SKU, build tenant lookup key"]
    I --> J{"Value in cache?"}
    J -->|Yes| K["Use scoped result"]
    J -->|No| L["Query product source"]
    L --> M["Cache per TTL policy"]
    M --> K
    K --> N["Verify permissions and business rules"]
    N --> O["Return response"]
~~~

Throughout this flow, preserve these invariants:

- **Session tokens** neither reveal identity nor serve as user IDs.
- **Tenant identity** comes from the authenticated/authorized context, never trusting a caller-supplied tenant blindly.
- **Configuration** resolves via documented precedence, versioning, and safe failure policies.
- **SKUs** are normalized before key construction; identical SKUs across two tenants never collide.
- **Lookups** accelerate resolution only; strong business invariants remain enforced at the authoritative source.
- **Expiration, misses, and store errors** follow distinct handling paths per data category.

### Scenario Key Table

| Sample Key | Sample Value | Lifecycle / Rules |
|---|---|---|
| `auth:session:v1:prod:<digest>` | `{userId, tenantId, absoluteExpiresAt}` | Idle TTL capped at absolute deadline; delete on logout |
| `cfg:v1:prod:inventory:global` | `{revision: 18, data: {...}}` | Versioned; updated via release policy |
| `cfg:v1:prod:inventory:tenant:shop-17` | `{revision: 4, data: {...}}` | Validated overrides, audited |
| `lookup:product-sku:v1:prod:shop-17:SP-001` | `p-101` | Cache-aside; TTL and invalidation on SKU change |
| `lookup:product-sku:v1:prod:shop-17:NOT-EXIST` | Not-found sentinel | Short negative cache |
| `rate:login:v1:prod:ip:<digest>` | Counter | TTL per rate-limit window; dedicated policy |

This table illustrates **key/value relationships**, not an actual Redis schema definition. `<digest>` placeholders are symbolic; production keys must compute digests from tokens or appropriate identifiers.

## 18. Redis CLI Examples by Use Case

The examples below focus on command behavior. They assume a test Redis instance, and `<...>` placeholders denote application-generated values.

### 18.1. Session: Create, Read, and Delete

~~~redis
SET auth:session:v1:prod:<digest> '{"userId":"u-2048","absoluteExpiresAt":"2026-11-21T08:00:00Z"}' EX 900 NX

GET auth:session:v1:prod:<digest>

TTL auth:session:v1:prod:<digest>

DEL auth:session:v1:prod:<digest>
~~~

In production, the server must validate tokens and never trust client-supplied session payloads. Actual TTL must be recomputed on renewal alongside revocation and store-failure policies.

### 18.2. Configuration: Versioned Snapshot

~~~redis
SET cfg:v1:prod:checkout:snapshot:rev-12 '{"revision":12,"maxCartItems":50,"enableVoucherStacking":false}'

SET cfg:v1:prod:checkout:current rev-12

GET cfg:v1:prod:checkout:current

GET cfg:v1:prod:checkout:snapshot:rev-12
~~~

When publishing a new revision, verify the new snapshot exists and passes validation before switching the pointer. If multiple editors can publish concurrently, add optimistic concurrency so a late writer never overwrites a newer revision.

### 18.3. Lookup: Caching Resolution Results

~~~redis
SET lookup:product-sku:v1:prod:shop-17:SP-001 p-101 EX 300

GET lookup:product-sku:v1:prod:shop-17:SP-001

DEL lookup:product-sku:v1:prod:shop-17:SP-001
~~~

This `SET` command does not enforce uniqueness in the product database. It merely stores or updates **one lookup mapping in Redis**. Another source record with the same SKU can still exist if the primary database lacks a unique constraint.

## 19. Design Mistakes to Avoid

**"Use `session:<userId>` to store logins."** One person can log in across multiple devices; each session needs its own identifier, lifecycle, and revocation capability. A user ID is not a session token.

**"If the session key exists, it is definitely valid."** Verify status, absolute expiration, permissions, and revocation rules. Never rely on Redis TTL expiration as the sole validity check.

**"If Redis fails, skip session checks and let users through."** Auth store failures must follow a safe security policy; never grant access just because the store did not respond.

**"Putting all settings under `config` is enough."** Environments, tenants, revisions, and edit permissions quickly collide. Define clear namespaces, scopes, and precedence rules.

**"Configuration with a TTL is automatically consistent."** TTL only governs key lifetime; it does not ensure instances read the same revision or replace auditing and staged rollouts.

**"Combining `tenant + sku` guarantees uniqueness."** Naive concatenation can collide, and a cache creates no unique constraint in the primary database. Normalize, encode safely, and enforce invariants at the write source.

**"Deleting cache after updates prevents stale data."** Concurrent reads can repopulate stale values right after deletion. TTLs, versioning, or stronger consistency strategies remain essential.

**"Once TTL hits zero, the key is physically deleted instantaneously."** Never rely on background memory reclamation timing to enforce transaction or session validity.

**"Lookup keys can store prices and inventory as the source of truth."** Caches go stale and get evicted. Decisions with business consequences require data with matching consistency guarantees.

**"Redis Cluster distributes every key evenly."** Hash tags, hot keys, and skewed access patterns can overload a single slot. Key design must consider traffic distribution.

**"Running `KEYS *` tells us everything about business keys."** Full-keyspace scans generate heavy load and cannot tell you ownership or intended TTLs. Maintain namespace metrics and bounded admin tooling.

**"More prefixes mean better security."** Long, complex key names do not protect data on their own. Enforce store access control, TLS, key normalization, and keep secrets out of keys.

## 20. Design Exercises

### Exercise A — One User Logged In on Three Devices

User `u-2048` is logged in on a laptop, phone, and tablet. The product requires both "log out phone only" and "log out all devices."

**Question:** Should you use a single `session:u-2048` key?

**Reasoning direction:** No. Each session needs its own token/key plus a strategy to revoke either one or all sessions—such as a session index or generation counter. If using a secondary index, account for expirations and concurrent mutations.

### Exercise B — Tenant Feature Toggles

Global sets `enableVoucherStacking = true`, while tenant `shop-17` wants `false`. Current code runs `tenantValue || globalValue`.

**Question:** Why is the result wrong?

**Reasoning direction:** `false` is a valid override, yet `||` treats it as falsy and falls back to `true`. Distinguish missing fields, `null`, and explicit Boolean values, and define explicit merge semantics.

### Exercise C — Changing an SKU Under Heavy Read Traffic

Product `p-101` changes SKU from `SP-001` to `KB-001` while many requests continue querying `SP-001`.

**Question:** Is deleting the old key sufficient?

**Reasoning direction:** A concurrent request can read the old value and repopulate the cache after deletion. You need appropriate TTLs, versioning/invalidation, and—most importantly—the primary source must enforce per-tenant uniqueness; critical operations can read the source directly.

### Exercise D — Designing Keys by Locale and Environment

A catalog service supports `vi-VN` and `en-US` across `staging` and `prod`.

**Question:** Is `category:BOOK` sufficient?

**Reasoning direction:** On a shared store, omitting environment and locale causes overwrites across environments and languages. A key like `lookup:category:v1:prod:vi-VN:BOOK` makes scope explicit. If environments already run on isolated clusters, the environment prefix may be omitted per agreed contract.

### Exercise E — Complete Cache Wipe During a Flash Sale

The lookup cache flushes unexpectedly; 15,000 concurrent requests query the same 20 SKUs.

**Question:** What is the risk, and how should you prepare?

**Reasoning direction:** The primary source faces a cache stampede. Prepare request coalescing, DB query concurrency caps, cache warmup, TTL jitter, scaling/monitoring, and clear degradation rules. Price and inventory protections must still reside in a store with suitable consistency.

## 21. Contract Template for the Three Key Groups

To align design and operations, document a technical specification such as:

~~~yaml
keyContracts:
  session:
    pattern: "auth:session:v1:{environment}:{tokenDigest}"
    owner: "auth-service"
    identity: "cryptographically random opaque token"
    value: "userId, tenantId, createdAt, absoluteExpiresAt, auth metadata"
    ttl: "idle timeout capped by absolute expiration"
    mutation: "create, verify, renew, revoke"
    failureBehavior: "deny unverifiable session"
    sensitiveData: "never put raw token in key or logs"

  config:
    pattern: "cfg:v1:{environment}:{service}:{scope}"
    owner: "config-service"
    identity: "environment + service + scope/revision"
    value: "validated settings and revision"
    ttl: "according to authoritative source and cache policy"
    mutation: "authorized versioned publish and rollback"
    failureBehavior: "per-setting fallback or fail closed"

  lookup:
    pattern: "lookup:product-sku:v1:{environment}:{tenantId}:{skuKey}"
    owner: "product-service"
    identity: "tenantId + normalized SKU"
    value: "stable productId or explicit negative sentinel"
    ttl: "short bounded cache lifetime"
    mutation: "invalidate on source change"
    failureBehavior: "fallback to authoritative product database"
~~~

The strings above are a **documentation convention**, not runnable Redis configuration. Production implementation requires building key encoders/decoders, value serializers, validation, access control, TTL logic, error handling, and observability.

The core mindset of key–value design is: **keys must identify the exact entity and scope; values must follow an explicit contract; lifecycles and consistency must match business needs**. For sessions, prioritize secure authentication, unpredictable tokens, and exact revocation. For configuration, prioritize revisions, override precedence, and controlled rollouts. For lookups, prioritize read speed while managing stale caches and keeping data constraints in the source of truth. When these three groups are designed distinctly around their responsibilities, even a simple storage model can safely power complex, scalable NoSQL applications.
