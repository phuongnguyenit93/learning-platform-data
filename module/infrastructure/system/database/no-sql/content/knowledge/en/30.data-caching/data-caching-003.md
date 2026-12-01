# Cache Keys, Tenant Scope, and Value Format Versioning in NoSQL

## 1. Introduction: A Cache Hit Can Return Someone Else's Data

A Java application serves hundreds of businesses (*tenants*) on the same NoSQL cluster. Within each tenant, order IDs can restart from `1001`.

A developer sets up a Redis cache:

```text
GET /api/orders/1001
cache key = order:1001
```

Tenant A's request arrives first:

```text
Tenant A -> order:1001 -> Redis MISS
         -> DB tenant A, order 1001 -> "Order of A"
         -> SET order:1001 = "Order of A"
```

Later, Tenant B requests the order with the same ID:

```text
Tenant B -> order:1001 -> Redis HIT
         -> "Order of A" (!!)
```

This is not merely a stale cache bug. It is a **multi-tenant data isolation breach** that can cause severe information leakage. The database may enforce authorization properly, yet the cache hit **bypassed the entire tenant-filtered query**.

Another bug appears when the application changes its JSON structure:

```text
Release R1 caches:
  {"id":"1001","total":500000}

Release R2 expects:
  {"orderId":"1001","totalMinorUnits":500000,"currency":"VND"}
```

If both releases share the key `order:1001` and R2 reads R1's value, the application may decode it incorrectly, display the wrong currency unit, fall back to invalid defaults, or throw exceptions. During a rolling deployment, R1 and R2 can also **overwrite each other's values** repeatedly.

Therefore, NoSQL cache design must answer three questions simultaneously:

1. **What exact data does the cache key identify?** Does it include every dimension that alters the result?
2. **Where are tenant scope and access permissions bound?** Who is allowed to share the cached result?
3. **How is the value format version represented and migrated?** Can old and new readers safely coexist?

This lesson belongs to the **Data Caching** chapter and focuses on designing **key schemas, tenant isolation, and value schema evolution** across Redis, local caches, distributed caches, and read models backed by NoSQL.

## 2. Learning Objectives

After this lesson, you should be able to:

- Design **structured, deterministic cache keys** that never collide across resources, tenants, environments, or result variants.
- Distinguish **tenant-scoped, user-scoped, public/global**, and role/policy-filtered data.
- Canonicalize keys by parameter ordering, Unicode, data types, and query filters.
- Distinguish **key schema version**, **value format version**, **entity revision**, **authorization epoch**, and **cache generation**.
- Use a **value envelope** to detect stale cache entries, decode errors, and scope mismatches.
- Design rolling deployments, conditional dual-reads, deprecation of legacy values, and invalidation strategies.
- Handle TTLs, negative caching, stale refill races, out-of-order events, Redis Cluster hash slots, and L1/L2 caches.
- Prevent leaking PII/secrets via keys, logs, metrics, query strings, and cache admin tools.
- Write a Java 17 cache key builder and cache-aside service with clear authorization and source-of-truth boundaries.

## 3. A Cache Key Is Not Simply a Document ID

A cache key must distinguish **cases that yield different results**.

A NoSQL lookup may depend on:

```text
Resource type        order / customer / profile / product
Environment          prod / staging / development
Tenant               tenant-A / tenant-B
Resource identity    orderId=1001
Projection           summary / detail / price-only
Locale               vi-VN / en-US
Currency             VND / USD
Authorization scope  public / tenant / user / permissions epoch
Business variant     includeDeleted / activeOnly
Cache schema         key layout and value representation
```

**Not every key needs all of these dimensions.** Include only the dimensions that actually affect the output or security boundary. If the database returns a language-independent raw record, adding locale to the key needlessly explodes entry counts. However, if the response is translated/localized, omitting locale can return the wrong language.

### A Key with Clear Meaning

```text
shop:prod:k3:t:<tenant-token>:order:by-id:<order-token>:rv2
|    |    |  | |              |     |     |             |
|    |    |  | |              |     |     |             +-- representation v2
|    |    |  | |              |     |     +---------------- encoded resource ID
|    |    |  | |              |     +---------------------- access pattern
|    |    |  | |              +---------------------------- resource type
|    |    |  | +------------------------------------------- encoded tenant ID
|    |    |  +--------------------------------------------- scope: tenant
|    |    +------------------------------------------------ key schema
|    +----------------------------------------------------- environment
+---------------------------------------------------------- application
```

URL-safe Base64 or HMAC tokens only illustrate segment separation; **Base64 is not security encryption**. Avoid putting sensitive information directly into cache keys if people allowed to view logs or Redis monitoring should not see it.

### A Key Must Be a Contract

A well-designed cache key states:

> This is representation `rv2` of order `1001` belonging to authenticated tenant A, in the `prod` environment, under key layout `k3`.

Not a hastily concatenated string of whichever parameters the current code happened to remember.

## 4. Key Design Formula

A template:

```text
<application>:<environment>:<keySchemaVersion>:
<scopeType>:<scopeIdentity>:
<resourceType>:<accessPattern>:<resourceIdentity>:
<representationVersion>[:<variantDimensions>]
```

Examples:

```text
shop:prod:k3:t:tenantA:order:by-id:1001:rv2
shop:prod:k3:t:tenantA:orders:by-status:PAID:sort-newest:rv2
shop:prod:k3:u:user42:profile:summary:self:rv1
shop:prod:k3:global:catalog:public:sku8:rv4
```

In real implementations, dynamic segments must be encoded/canonicalized rather than concatenating unchecked raw input. The template can be shortened with a hash of the canonical query, yet **scope semantics must never be dropped**.

### Which Fields Are Mandatory?

| Component | Required when | Why |
|---|---|---|
| Application namespace | Multiple apps share the same cache | Avoid cross-app key collisions |
| Environment | Prod/staging/dev share a backend | Avoid cross-environment overwrites and leaks |
| Key schema version | Key layout/semantics may evolve | Prevent old and new readers from misinterpreting |
| Scope type | Public/tenant/user data coexists | Prevent global keys for private data |
| Scope identity | Output depends on tenant/user | Isolate tenants/principals |
| Resource/access pattern | Multiple record/query types exist | Prevent `order:1` colliding with `user:1` |
| Resource identity | Lookup by ID/key | Uniquely identify the target object |
| Representation version | Incompatible payload/schema changes | Prevent readers from mis-decoding |
| Locale/currency/timezone | Output varies by variant | Ensure cache hits match the right representation |
| Authorization generation | Output depends on changing permissions | Reduce risk of stale over-privileged cache hits |

Do not embed the **build number** in every key just because each deployment has a new version. That causes a full cold cache, wastes memory, and does not guarantee proper invalidation. Bump a version only when the **key/value contract actually changes** or during an intentional rollover.

## 5. Tenant Isolation: Boundaries Must Precede Cache Lookup

NoSQL can organize multi-tenancy as:

1. **A shared database**, where each document contains `tenantId`.
2. **One collection/table/keyspace per tenant**.
3. **One database or cluster per tenant**.
4. **A hybrid model**, where large tenants get dedicated storage.

Even when the database is physically separated, if the Redis cache is shared, **the cache key must still express the exact security scope**, or the client/backend must enforce sufficiently strong physical isolation.

### Wrong: Using Only the Document ID

```java
String key = "order:" + orderId;
```

If `orderId` is only unique **within a tenant**, that key is not unique in a shared cache.

### Better: Tenant from the Authenticated Principal

```java
String tenantId = authenticatedPrincipal.tenantId();
String key = CacheKeys.orderById(tenantId, orderId);
```

Key principles:

- Never take `tenantId` directly from a query string/body **and trust it blindly**.
- The server must authenticate the principal and verify the principal is authorized to act in the selected tenant.
- Cache lookup happens after determining the **permitted scope**.
- The database query on a MISS must also filter/route by that same tenant.
- A cache HIT must never bypass required authorization checks.

### Tenant-Scoped Keys Do Not Replace Authorization

Knowing a tenant ID and guessing a key **does not grant access**. The application must control who can call the cache API or expose data. A proper key pattern is an auxiliary isolation layer—it does not replace IAM/RBAC/ABAC, network policies, or Redis/database permissions.

## 6. Choosing the Right Scope Level: Global, Tenant, User, Permission

### Public/Global

For example, a public SKU catalog identical for every tenant:

```text
shop:prod:k3:global:catalog:sku:SKU-8:rv2
```

Use global only if **both the data and visibility policy are truly shared**. If product pricing varies by tenant, currency, region, or contract, a global key can return another customer's price.

### Tenant-Scoped

For example, an order belongs to tenant A, though **not every member of the tenant** is allowed to view everything:

```text
shop:prod:k3:t:<tenant>:order:by-id:<order>:rv2
```

This key separates tenant A and B, yet if the data contains admin-only fields, the cache **must not be treated as satisfying authorization for all users in the tenant**.

### User-Scoped

For example, a personal dashboard:

```text
shop:prod:k3:t:<tenant>:u:<user>:dashboard:home:rv1
```

Include both tenant and user if user IDs can collide across tenants or the same user holds different roles/units per tenant.

### Authorization-Dependent

For example, a response includes or hides fields based on role, group membership, or policy:

```text
scope = tenant + user + permissionRevision
```

However, **adding `permissionRevision` to the key is not enough** if an instance still holds an old revision or a stale token. When immediate permission revocation is required, check at the authority or use a sufficiently strong invalidation/fencing protocol. Never rely on cache TTL to uphold security invariants.

## 7. Same Tenant, Different Permissions

One endpoint:

```text
GET /api/orders/1001
```

returns:

**Sales representative:**

```json
{"orderId":"1001","totalMinor":500000,"status":"PAID"}
```

**Finance staff:**

```json
{
  "orderId":"1001",
  "totalMinor":500000,
  "status":"PAID",
  "paymentReference":"PAY-778",
  "internalRiskScore":72
}
```

If both responses are cached under the **same tenant/order key**, a sales representative could receive the finance payload cached by someone else.

### Two Strategies

**A. Cache internal data protected by tight access controls, then project the response after authz:**

```text
Cache internal OrderSnapshot
    |
    v
Authorize current user
    |
    v
Project allowed response fields
```

Requires the cache and source holding the data to sit inside an appropriate backend security domain; **never send the full snapshot with sensitive fields down to the browser**.

**B. Cache responses already projected per security scope:**

```text
tenant + user/role/policy revision + response variant
```

Trade-off: higher key cardinality, more complex invalidation, and a need to guard against stale authorization decisions.

### Role Alone Is Not Enough with ABAC

Permissions may depend on ownership, department, region, project, time, or order state. A key with `role=MANAGER` may not uniquely identify the viewable dataset. When all authorization dimensions cannot be represented stably, **do not cache permission-filtered results under an overly broad key**.

## 8. User-Scoped Caching When a User Belongs to Multiple Tenants

A user `U10` may belong to both Tenant A and Tenant B:

```text
Principal U10:
  member of Tenant A, role ADMIN
  member of Tenant B, role VIEWER
```

Key:

```text
profile:U10
```

fails to distinguish tenant context when profiles, permissions, or branding differ.

Use instead:

```text
tenant:<A>:user:<U10>:dashboard:rv2
tenant:<B>:user:<U10>:dashboard:rv2
```

When the user switches active tenants, the **request-local tenant scope** must be updated per request—never store a mutable `currentTenantId` in a singleton cache service or an uncleaned `ThreadLocal`.

### Stable Tenant IDs

Never use a **mutable tenant name** such as `acme-company` as the sole identifier if the business allows renaming. Use an immutable internal tenant ID, keeping slug/name as display attributes.

If a tenant is deleted and its ID could be reused, add a generation/incarnation to prevent a previous tenant's cache keys from being served to a later tenant.

## 9. Key Collisions from Delimiter Concatenation

Suppose the code does:

```java
String key = tenant + ":" + resourceId;
```

Two input pairs:

```text
(tenant="a:b", resourceId="c") -> a:b:c
(tenant="a", resourceId="b:c") -> a:b:c
```

Different identities, yet the **exact same key**.

### How to Avoid

- Encode each segment with URL-safe Base64 or standardized percent-encoding.
- Or use an unambiguous length-prefixed representation.
- Or build a canonical serialized representation and hash it with a suitable algorithm.
- Avoid concatenating raw JSON/user input without escaping.

Length-prefixed example:

```text
3:a:b1:c
1:a3:b:c
```

Length-prefix notation is illustrative only; any parser must follow a formal spec rather than splitting on ambiguous delimiters.

### Encoding Is Not Security

`Base64("secret@example.com")` can still be decoded. If identifiers contain PII/secrets or have low entropy, consider **secret-keyed HMAC** instead of plain SHA or Base64, while still securing cache servers, logs, and metrics.

## 10. Canonicalization: Equivalent Queries Must Produce the Same Key

Two equivalent requests:

```text
/orders?status=PAID&sort=createdAt&limit=20
/orders?limit=20&sort=createdAt&status=PAID
```

If the cache key uses the raw query string, the system creates two entries for identical results. Conversely, if the key uses only `status` and drops `limit`, it can return the wrong number of results.

### Dimensions to Canonicalize

| Input | Example rule | Warning |
|---|---|---|
| Query parameter order | Sort by parameter name | Only when parameter order carries no meaning |
| Repeated filters | Sort as a set if order-independent | Never sort a meaningful sequence |
| Integer | Normalize `01` to `1` if API treats them as equal | String IDs like `"001"` must not lose leading zeros |
| Decimal | Consistent scale when business treats them as equal | Monetary decimals carry scale/currency |
| Boolean | Canonical `true/false` | Do not mix with string `"false"` |
| Missing vs. null | Distinct codes | Do not equate absent field with `null` |
| Empty string | Distinct code | Do not merge with missing |
| Locale | BCP 47 / canonical locale policy | Locale fallback affects representation |
| Timezone | IANA zone or UTC instant | Calendar dates differ from UTC instants |
| Unicode | NFC if domain allows | Do not arbitrarily lowercase names/IDs |
| Case | Case-fold if identifier is case-insensitive | Preserve case if key is case-sensitive |
| Sort order | Include field, direction, tie-breaker | Query pagination depends on it |
| Page cursor | Preserve stable cursor verbatim | Never mix page 1 with page 2 |

### Java `HashMap` Iteration Trap

Never serialize a `HashMap` assuming iteration order is stable. For map-like parameters, sort keys and serialize in a **versioned canonical format**.

### Incomplete Query Filters

If the result depends on:

```text
tenantId, status, createdAfter, createdBefore,
sort, includeDeleted, locale, currency, permission scope
```

and the key only contains `tenantId:status`, a cache hit can return records outside the date range or deleted records. That is a **semantic collision**, not a cryptographic hash collision.

## 11. Hashing Canonical Queries: Avoiding Oversized Keys

A complex filter can be several KB of JSON. Putting the entire JSON into a Redis key adds overhead:

- Wastes memory since the key is stored alongside the value.
- Hard to inspect/read in logs.
- May contain PII or sensitive search terms.
- Harder to manage key naming.

A structured pattern:

```text
logical components:
  app=shop
  env=prod
  keySchema=k3
  tenant=T01
  resource=orderSearch
  canonicalFilter={...}
  repr=rv2

cache key:
  shop:prod:k3:t:<tenantToken>:orders:search:<digest>:rv2
```

The digest is computed from the **canonical payload**. When inputs have low entropy or contain PII, use **HMAC-SHA-256 with an appropriate secret** so outsiders cannot brute-force the hash with a simple dictionary. A plain hash (SHA-256) of an email is easily guessed against candidate email lists.

### Never Treat a Digest as Identity Validation

Store the necessary version/scope fields inside the value envelope for verification on read. Full cryptographic digests have negligible collision probability when used properly, yet **they cannot rescue you from omitting tenant/status/permissions from the canonical input**.

### Secret Rotation

Rotating an HMAC key changes the digest for the same input. Include a key identifier/version for the HMAC namespace or a rollout plan; never let old and new writers accidentally share keys under different secrets without an invalidation plan.

## 12. Java 17: Typed Cache Key Builder with Safe Segments

The following example prevents delimiter collisions and forces callers to supply tenant scope explicitly.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class CacheKeys {
    private static final Base64.Encoder ENCODER =
        Base64.getUrlEncoder().withoutPadding();

    private CacheKeys() {}

    private static String segment(String value) {
        Objects.requireNonNull(value, "cache key segment");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Empty key segment");
        }
        return ENCODER.encodeToString(
            value.getBytes(StandardCharsets.UTF_8)
        );
    }

    public static String orderById(
            String tenantId,
            String orderId) {
        return String.join(":",
            "shop", "prod", "k3",
            "tenant", segment(tenantId),
            "order", "by-id", segment(orderId),
            "rv2"
        );
    }

    public static String localizedProduct(
            String tenantId,
            String sku,
            String locale,
            String currency) {
        return String.join(":",
            "shop", "prod", "k3",
            "tenant", segment(tenantId),
            "product", "detail", segment(sku),
            "locale", segment(locale),
            "currency", segment(currency),
            "rv4"
        );
    }
}
```

This is a **structural example**—it does not yet handle HMAC for PII, multi-environment configuration, or key-length optimization. Do not hardcode `"prod"` in a library shared across environments: production must configure the environment from a trusted source, **never accepting environment from HTTP input**.

### Obtaining Tenant from the Security Context

```java
String tenantId = verifiedPrincipal.activeTenantId();
authorization.requireOrderRead(verifiedPrincipal, tenantId, orderId);
String key = CacheKeys.orderById(tenantId, orderId);
```

`verifiedPrincipal` and `authorization` are illustrative abstractions. A real system must verify user/tenant membership and ensure the post-MISS database query uses that exact tenant.

### Collision Testing

```text
tenant="a:b", order="c"
tenant="a",   order="b:c"
=> keys must differ

tenant="T01", order="1001"
tenant="T02", order="1001"
=> keys must differ
```

## 13. Java 17: HMAC for Sensitive Segments

For emails, phone numbers, or guessable tokens, avoid placing raw values in keys. An illustrative HMAC helper:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class KeyDigest {
    private KeyDigest() {}

    public static String hmacSha256(
            SecretKey secret,
            String canonicalInput) {
        try {
            // New Mac per call. Mac instances are mutable
            // and should not be shared unsafely between threads.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secret);
            byte[] digest = mac.doFinal(
                canonicalInput.getBytes(StandardCharsets.UTF_8)
            );
            return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}
```

### Usage Requirements

- Secrets must be stored and rotated via a secret manager or secure configuration; never hardcode them in a repo.
- Canonical inputs must include **type/scope/version**, not just a bare email if the same digest utility is shared across object types.
- HMAC does not replace encrypting sensitive data inside the **value**.
- Never log the canonical input prior to hashing.
- HMAC reduces key-guessing risk, yet anyone with cache-read access can still read payloads; enforce ACLs, TLS, network isolation, and auditing.
- If the secret is compromised, attackers can test low-entropy values; have a rotation and incident plan.

## 14. Versioning: It Is Not Just One `v2` Number

NoSQL caches typically involve **multiple independent versions**:

| Version | Example | What it protects |
|---|---|---|
| Key schema version | `k3` | Key structure, scope boundaries/canonicalization |
| Value schema version | `valueSchema=2` / `rv2` | JSON/CBOR/Protobuf format and field semantics |
| Entity revision | `orderRevision=87` | Update order of the order at the source |
| Authorization revision | `policyEpoch=14` | Principal's permission/role version |
| Cache generation | `tenantCacheGen=9` | Bulk invalidation of a logical entry set |
| API version | `v1/v2` | Public response contract |
| Deployment version | `build-2026...` | Running binary build, not a cache version by default |
| Serializer version | `codec=protobuf3` | Specific encoding/decoding format |

### Why Separate Them?

If you rename field `total` to `totalMinorUnits`, bump the **value schema version**, even though the order revision in the database did not change.

If you change a cache key from `order:1001` to `tenant:T01:order:1001`, you changed the **key schema and security scope**; the JSON payload might stay unchanged.

If a user's permissions are revoked, the **authorization epoch** changes while the cache key layout and value format remain the same.

If an order moves from revision 87 to 88 due to an update, that is a **business data version**; do not bump the key schema version for every mutation.

### Ambiguous `"v2"` Causes Bugs

```text
order:v2:1001
```

Nobody knows whether `v2` means API v2, JSON v2, tenant policy v2, or cache generation 2. Name and document explicitly:

```text
shop:prod:k3:tenant:<t>:order:<id>:rv2
```

and record `entityRevision` inside the envelope.

## 15. Value Envelope: Turning Cache Values into Contractual Data

A bare payload:

```json
{"orderId":"1001","total":500000}
```

lacks context about which schema, tenant, source revision, or code version produced it.

An **envelope**:

```json
{
  "valueSchema": 2,
  "resourceType": "order",
  "tenantScope": "T01",
  "resourceId": "1001",
  "sourceRevision": 87,
  "cachedAt": "2026-11-14T09:10:00Z",
  "expiresAt": "2026-11-14T09:15:00Z",
  "payload": {
    "orderId": "1001",
    "totalMinorUnits": 500000,
    "currency": "VND",
    "state": "PAID"
  }
}
```

**Not every entry needs raw tenant IDs stored in the value.** If log/Redis read exposure is a concern, use a scope token/HMAC or suitable metadata. Either way, the reader must be able to verify that the entry belongs to the request scope without trusting untrusted input.

### Checks on Read

1. Is `valueSchema` among the versions supported by this reader?
2. Does `resourceType` match the expected type?
3. Does tenant scope match the authenticated tenant?
4. Do `resourceId` and representation variant match?
5. Are `expiresAt`/TTL/epoch still valid under policy?
6. Does the JSON/Protobuf contain required fields and exact units?
7. If source revision or permission revision is present, does it satisfy required constraints?

If any check fails: **treat as a cache miss or fail closed depending on security semantics**—never substitute a default tenant or zero price.

## 16. Schema Version in the Key or in the Value?

Three common approaches:

### A. Version Only in the Key

```text
order:T01:1001:rv2 -> JSON v2
order:T01:1001:rv3 -> JSON v3
```

Pros: v3 readers never misread v2 keys. Cons: both key sets coexist until TTL expiration, temporarily increasing memory usage.

### B. Version Only in the Envelope

```text
order:T01:1001 -> {"valueSchema":2,...}
```

The reader reads the value and picks a decoder. Works when all clients carry a **dual-decoder** and writers do not mix incompatible semantics. Risk: an old writer overwrites v1 onto the key just written with v2 by a new writer, causing cache thrashing if new readers dropped v1 support.

### C. Version in Both

```text
shop:prod:k3:tenant:T01:order:1001:rv3
    -> {"valueSchema":3,...}
```

This is typically the most controllable option for **breaking changes**, while the envelope still catches corrupted or mis-scoped data.

### Selection Matrix

| Change | Key version | Envelope version |
|---|---|---|
| Add optional field with safe default, ignored by old reader | Can keep | Can keep or bump per policy |
| Change monetary unit | Should separate representation | **Must distinguish clearly** |
| Change tenant scoping in key | **Must change key schema/namespace** | Should include scope check |
| Switch JSON to Protobuf | Should change representation/codec namespace | Decoder must distinguish |
| Rename field with migration decoder | Depends on strategy | Bump or dual-read |
| Entity state updates v87 to v88 | Not needed | Keep schema, update `sourceRevision` |
| User permission revoked | Depends on scoped key policy | Policy epoch/separate check |

## 17. Rolling Deployment: When R1 and R2 Share the Cache

A rollout runs multiple application instances concurrently:

```text
               Load balancer
                /        \
             R1           R2
         writer rv1    reader/writer rv2
                \        /
                 Shared Redis
```

If both use the same key `order:T01:1001`:

```text
R2 writes JSON rv2
R1 overwrites same key with rv1
R2 decode fails or misinterprets rv1
R2 rehydrates rv2
R1 overwrites rv1 again
```

This is **cache thrashing caused by schema collision**.

### Safe Pattern: Separate Namespaces per Representation

```text
R1 uses ...:rv1
R2 uses ...:rv2
```

R2 misses initially, loads from the authoritative source, and creates the new entry. R1 keeps using the old entry until all R1 instances are gone or TTL expires.

### If Dual-Read Is Desired

R2 can try `rv2` first; on miss, fall back to `rv1` **only if**:

- The old key already carries the proper tenant/security scope.
- The old format converts accurately.
- No mandatory fields are missing or units misconverted.
- No stale/revoked data enters sensitive paths.
- There is a sunset plan and fallback metrics for old reads.

If the old key **omitted tenant ID**, **never fall back** to that shared legacy key to "warm the cache": that is a data-leakage vulnerability.

### Conceptual Rollout Sequence

1. Define the new schema and reader/writer compatibility.
2. Deploy code supporting the new schema (and legacy decoding only if genuinely safe).
3. Begin writing to the new key namespace.
4. Measure misses, hits, and errors per version.
5. Retire old writers.
6. Remove legacy fallback/readers once criteria are met.
7. Let old keys expire via TTL or clean up within exact scope.

Never run `FLUSHALL` just to change a schema; that affects the whole system and triggers stampedes.

## 18. Schema Evolution: Optional, Required, Rename, Type, Units

Types of changes:

| Change | Example | Risk |
|---|---|---|
| Add optional field | `couponCode` | Old decoder may ignore it |
| Add required field | `currency` | Missing in old cache; wrong default |
| Rename | `id` -> `orderId` | New decoder fails to find field |
| Type change | `total` number -> string | Cast/exception/wrong semantics |
| Unit change | dong -> another minor unit | Subtle financial bugs |
| Enum change | `PAID` -> `SETTLED` | Old reader rejects value |
| Nested path change | `customer.name` -> `customer.profile.name` | Data loss |
| Time semantics | local time -> UTC instant | Time shift |
| Serialization codec | JSON -> protobuf/CBOR | Cannot parse old raw bytes |
| Redaction policy | Strip sensitive field from response | Stale cache can leak field |

### Avoid Dangerous Defaults

For instance, an rv2 reader sees rv1 missing `currency` and defaults to `"USD"`, while the actual order used VND. Decoding "succeeds" yet is **business-incorrect**.

If reliable conversion info is unavailable from the source, trigger a **cache miss + authoritative reload** rather than guessing.

### Compatibility Matrix

| Writer | Reader | Acceptable? |
|---|---|---|
| rv1 | rv1 | Yes |
| rv2 | rv2 | Yes |
| rv1 | rv2 with safe decoder | Conditionally |
| rv2 | rv1 understanding only rv1 | Should not share key |
| rv2 | rv2 with mismatched tenant scope | **No** |
| rv1 missing mandatory currency | rv2 | No, unless reliably derivable |

## 19. Do Not Use Key Schema Version as Entity Revision

An order transitions state:

```text
Order O1 revision 87: DRAFT
Order O1 revision 88: PAID
```

Both share **value schema rv2**.

Storing only `rv2` leaves readers unable to tell which payload is newer. You need invalidation/TTL or revision metadata:

```json
{
  "valueSchema": 2,
  "sourceRevision": 88,
  "payload": {"orderId":"O1","state":"PAID"}
}
```

### Revisions Must Be Comparable Within Scope

A `revision` should increase monotonically for the **same aggregate/source authority**. Never take two local offsets from different shards and compare them as a global timeline unless the engine guarantees it. With distributed version vectors, conditional version semantics are more involved than a single integer.

### Timestamps Alone Cannot Stop Stale Overwrites

Clock skew and out-of-order responses can give an older payload a newer timestamp than a fresher payload. For version guards, prefer a **source-issued revision** with clear semantics rather than just an application-computed `cachedAt`.

## 20. Cache-Aside: Simple Flow and Safety Boundaries

Cache-aside flow:

```text
GET order
   |
   v
Construct key with authenticated tenant and rv2
   |
   v
Cache GET
   | HIT + valid envelope
   +-----------------------> Return allowed projection
   |
   | MISS / invalid / unsupported format
   v
Authoritative NoSQL query with tenant filter
   |
   +--> Not found (handle negative caching policy)
   |
   v
Serialize correct rv2 envelope
   |
   v
Cache SET with TTL
   |
   v
Return source result
```

**Important:** cache-aside does not automatically synchronize updates. A `SET` after a DB read can write stale data if an update runs concurrently; invalidation, versioning, and guards (covered next) are required.

## 21. Java 17: Tenant- and Schema-Aware Cache-Aside Abstraction

The example below emphasizes responsibility boundaries. `CacheCodec` and `CacheBackend` are interfaces requiring real implementations; the code does not by itself create an end-to-end transactional cache.

```java
import java.time.Duration;
import java.util.Optional;

record OrderSnapshot(
    String tenantId,
    String orderId,
    long revision,
    String state,
    long totalMinorUnits,
    String currency
) {}

record OrderCacheEnvelope(
    int valueSchema,
    String tenantId,
    String orderId,
    long sourceRevision,
    OrderSnapshot payload
) {}

interface CacheBackend {
    Optional<String> get(String key);
    void put(String key, String serializedValue, Duration ttl);
}

interface CacheCodec {
    Optional<OrderCacheEnvelope> decode(String raw);
    String encode(OrderCacheEnvelope value);
}

interface OrderSource {
    Optional<OrderSnapshot> findAuthoritative(
        String tenantId, String orderId
    );
}

interface OrderAuthorizer {
    void requireRead(String principalId, String tenantId, String orderId);
}

public final class OrderCacheService {
    private static final int VALUE_SCHEMA = 2;
    private static final Duration TTL = Duration.ofMinutes(3);

    private final CacheBackend cache;
    private final CacheCodec codec;
    private final OrderSource source;
    private final OrderAuthorizer authorizer;

    public OrderCacheService(
        CacheBackend cache,
        CacheCodec codec,
        OrderSource source,
        OrderAuthorizer authorizer
    ) {
        this.cache = cache;
        this.codec = codec;
        this.source = source;
        this.authorizer = authorizer;
    }

    public Optional<OrderSnapshot> find(
        String authenticatedPrincipalId,
        String verifiedTenantId,
        String orderId
    ) {
        // Authorization must apply even when Redis has a HIT.
        authorizer.requireRead(
            authenticatedPrincipalId, verifiedTenantId, orderId
        );

        String key = CacheKeys.orderById(
            verifiedTenantId, orderId
        );

        Optional<String> raw = cache.get(key);
        if (raw.isPresent()) {
            Optional<OrderCacheEnvelope> parsed =
                codec.decode(raw.get());

            if (parsed.isPresent()) {
                OrderCacheEnvelope e = parsed.get();
                if (e.valueSchema() == VALUE_SCHEMA
                        && verifiedTenantId.equals(e.tenantId())
                        && orderId.equals(e.orderId())
                        && e.payload() != null
                        && verifiedTenantId.equals(
                            e.payload().tenantId())
                        && orderId.equals(
                            e.payload().orderId())
                        && e.sourceRevision()
                            == e.payload().revision()) {
                    return Optional.of(e.payload());
                }
            }
        }

        Optional<OrderSnapshot> fromDb =
            source.findAuthoritative(verifiedTenantId, orderId);

        fromDb.ifPresent(item -> {
            if (!verifiedTenantId.equals(item.tenantId())
                    || !orderId.equals(item.orderId())) {
                throw new IllegalStateException(
                    "Source returned a mismatched scope");
            }

            OrderCacheEnvelope envelope =
                new OrderCacheEnvelope(
                    VALUE_SCHEMA,
                    verifiedTenantId,
                    orderId,
                    item.revision(),
                    item
                );

            cache.put(key, codec.encode(envelope), TTL);
        });

        return fromDb;
    }
}
```

### Limitations to Understand

1. The caller must pass a `verifiedTenantId` derived from authentication/tenant membership; this method cannot prove that on its own.
2. `authorizer.requireRead` must verify **current permissions**, not just compare roles from a stale cache if immediate revocation is required.
3. `CacheBackend` requires timeouts, metrics, and resilience, and the codec must bound sizes/field types.
4. This code **does not yet handle stale refill races**, concurrent source updates, authorization policy epochs, negative caching, or failover. Later sections address these.
5. Cache availability must not compromise source data consistency. Depending on the application, Redis unavailability may fall back to the source, but sensitive read paths must never silently skip authz.
6. `CacheCodec.decode` should classify malformed/unsupported payloads and never enable unsafe dynamic deserialization on untrusted bytes.
7. Never cache full sensitive payloads unless the cache backend enforces matching security controls.

## 22. Redis with Java Lettuce: Putting TTL and Resource Lifecycle

An illustrative `CacheBackend` implementation using Lettuce; assumes the connection is created once at application startup:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;
import java.util.Optional;

public final class LettuceCacheBackend
        implements CacheBackend, AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    public LettuceCacheBackend(String redisUri) {
        this.client = RedisClient.create(redisUri);
        this.connection = client.connect();
    }

    @Override
    public Optional<String> get(String key) {
        return Optional.ofNullable(connection.sync().get(key));
    }

    @Override
    public void put(String key, String value, Duration ttl) {
        long seconds = ttl.getSeconds();
        if (seconds <= 0) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        connection.sync().set(
            key, value, SetArgs.Builder.ex(seconds)
        );
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
```

**Note:** Exact APIs vary by Lettuce version; this is a simple synchronous example. Never instantiate `RedisClient` per request. Configure TLS/auth, timeouts, Redis Cluster/Sentinel topology, retry budgets, and monitor pool/command latency. A `SET` like the one above is a **blind write** and does not solve stale overwrites; add version guards/invalidation as required for correctness.

### Backend TTL vs. `expiresAt` in the Envelope

Redis key expiry is the backend's physical/logical eviction mechanism. `expiresAt` in the envelope can enforce logical freshness when needed:

- Avoid serving expired entries before the cache backend evicts them.
- Distinguish soft TTL from hard TTL.
- Audit during cache migrations.

However, two clocks can drift; define **which clock is authoritative** and avoid discrepancies between Redis expiration and application checks.

## 23. Negative Caching: "Not Found" Also Has a Tenant Scope

If an order does not exist, cache-aside can store a negative entry to avoid hitting the DB repeatedly:

```json
{
  "valueSchema": 2,
  "state": "NOT_FOUND",
  "tenantScope": "T01",
  "resourceType": "order",
  "resourceId": "1001"
}
```

Yet you must distinguish:

1. **Does not exist in tenant T01.**
2. **The user is not authorized to know whether it exists.**
3. **The database temporarily timed out or was unavailable.**
4. **A replica/query index has not caught up to a recent write.**
5. **The order exists but is soft-deleted under policy.**

**Do not cache all of these as `NOT_FOUND`.**

### Security Risk

If a `403/permission denied` is cached as `order:T01:1001 = NOT_FOUND` **without principal scope**, a lower-privileged user could cause an authorized user afterward to wrongly receive 404.

If negative caching is used for authorization, it must incorporate principal/role/revision policies and proper invalidation; for sensitive authorization paths, keep it separate from resource caching and query the authority.

### Risk of Create After Negative Cache

```text
T0 GET order 1001 -> NOT_FOUND cached for 5min
T1 CREATE order 1001 -> COMMITTED
T2 GET order 1001 -> negative cache HIT
```

If read-your-writes is required, negative entries must be invalidated on creation, or use short TTLs, strong reads, or version guards. Never give negative entries the same long TTL as stable records.

### State Representation Recommendation

Store negative results in an **explicitly typed envelope**, never as an empty string or `null` that can be confused with valid JSON.

## 24. TTL: Freshness, Memory, Stampedes, and Simultaneous Expiry

TTL bounds entry age, yet does not automatically synchronize with the source.

| Data type | Illustrative starter TTL | Required conditions |
|---|---|---|
| Relatively stable public catalog | A few minutes | Invalidate when prices/products change |
| Order status | Short or versioned | Read-after-write/status SLA |
| Negative `NOT_FOUND` | Short | Invalidate on creation |
| Personalized dashboard | Per tolerated staleness | User-scoped, permission checks |
| Authorization decision | Very cautious; consider not caching | Strong revocation semantics |
| Generated report | Can be long | Immutable per report version/content hash |

**There is no universal default TTL for every business case.** The values in this table illustrate how to reason, not SLAs.

### TTL Jitter

If 10,000 entries all expire at 12:00 sharp:

```text
All keys expire
  -> simultaneous misses
  -> database thundering herd
```

You can apply jitter:

```text
baseTTL = 300s
jitter = random 0..60s
actualTTL = 300s + jitter
```

Respect maximum staleness limits. If hard freshness is ≤300s, **never add positive jitter** past the contract; choose a TTL distribution that stays within the hard ceiling.

### Soft TTL and Hard TTL

An entry can carry:

```text
softExpiresAt: 12:05
hardExpiresAt: 12:10
```

After soft TTL, requests may receive stale data **if the API allows it** while a background refresh runs. After hard TTL, it must not be served and must reload or return unavailable.

For authorization/revocation or payment status requiring strong freshness, **stale-while-revalidate may be inappropriate**.

## 25. Cache-Aside and the "Stale Refill" Race After Invalidation

Even when updates delete the cache after commit, a race remains:

```text
Reader A                       Writer B
--------                       --------
GET cache -> MISS
Read old DB version=7
                               Update DB -> version=8
                               DEL cache key
SET cache version=7
GET cache by C -> stale v7
```

B's `DEL` ran **before** A's `SET`. Old data was **reloaded after invalidation**.

### Why TTL Doesn't Fix It Immediately

TTL eventually removes the stale entry. During that TTL window, however, the API can violate read-your-writes or serve revoked state.

### Options Depending on Contract

1. **Versioned value + conditional cache write**: accept only entries with source revision ≥ currently stored revision, compared atomically at the cache backend.
2. **Version/fence marker** on invalidation: when DB updates to v8, retain a minimum v8 marker long enough to reject v7 refills.
3. **Versioned keys** whose generation/revision is resolved via the authority; readers only query the active namespace.
4. **Read barrier / authoritative DB read** for requests needing strong freshness.
5. **Short TTL + event invalidation** when eventual consistency suffices.

### Caution: CAS on Existing Value Fails When Key Is Absent

If B deletes the key completely via `DEL` after an update, A sees an empty key and calls `SET v7`; a cache CAS comparing only against an existing value **has no v8 to block A**. Stopping this requires a marker/version floor, namespace generation, or another fencing mechanism persisting across the race window.

### Delayed Invalidation Events

```text
DB v8 -> event invalidate v8
DB v9 -> event invalidate v9
Consumer receives v9 first, then v8
```

If the handler blindly overwrites the cache from v8 after v9, stale data wins. Event pipelines need event IDs, source revisions, idempotency/out-of-order handling, and well-defined invalidation/publish semantics.

## 26. Revision Guards and CAS: Preventing Old Results from Overwriting New Ones

A value envelope carries `sourceRevision`.

Pseudocode:

```text
cachePutIfNewer(key, incoming):
    atomically read cached revision and mutation fence
    if incoming.tenantScope != expected tenant: reject
    if incoming.valueSchema not supported: reject
    if incoming.revision < minimumAcceptedRevision: reject
    if cached exists and incoming.revision < cached.revision: reject
    else write incoming + TTL
```

"Atomically" can be implemented via Redis Lua/scripts or cache-supported transactions/conditional operations **spanning the relevant key/fence**. A `GET` followed by a `SET` across two network round trips from Java **is not CAS**.

### Fences Must Share the Same Authority

If fence v8 exists only in app instance A, instance B using separate local memory can still write v7. With distributed caches, synchronize generations/revisions or fall back to authoritative reads.

### Revision Alone Does Not Guarantee Authorization

Order v100 may contain fields the user is not allowed to see. Even a high-revision cache entry still needs authz and representation scoping; **latest does not mean permitted**.

### When Should You Drop Caching Instead of Building Complex Protocols?

Often. For monetary balances, unique seat allocations, or strict permission revocations, if freshness cannot be guaranteed through caching without excessive complexity, reading directly from a strong source or caching only non-sensitive fields is the right choice.

## 27. Invalidation by Tenant Generation

A tenant has millions of keys:

```text
shop:prod:k3:tenant:T01:g8:orders:...
shop:prod:k3:tenant:T01:g8:dashboard:...
```

On broad data-model or policy changes, you can bump:

```text
tenantCacheGeneration T01: 8 -> 9
```

New keys:

```text
shop:prod:k3:tenant:T01:g9:orders:...
```

g8 entries become **unreachable to new readers** and expire naturally.

### Generations Also Need Consistency

If app A uses g9 while app B still caches generation g8 in RAM, B continues reading g8 data. To enforce "all new requests must follow g9," you need **version/authority synchronization or fail-closed policies**; incrementing an integer in one place does not make every app instance see it instantaneously.

### Putting Generations in Every Key Has Costs

- Requires metadata lookups or a local generation cache.
- Old generations occupy memory until TTL expiration.
- Can trigger mass misses and stampedes.
- Bumping generations too often negates caching benefits.

Use generations for **well-scoped bulk invalidations**, not as a substitute for per-entity invalidation when a single order changes.

## 28. Cache Key Namespaces and Deployment Environments

If staging and production share a Redis endpoint:

```text
order:T01:1001
```

test data risks overwriting production. Namespaces:

```text
shop:prod:...
shop:staging:...
```

reduce collision risk, yet **never treat a prefix as the sole security boundary**. Production and staging should ideally have separate accounts/ACLs, network controls, quotas, connections, and policies matched to sensitivity.

### Application IDs Also Need Namespaces

If systems A and B both use `profile:U1` with different semantics, collisions happen even within one environment. Use specific application/service namespaces.

### Wrong Environment Connectivity Is More Dangerous Than Bad Keys

If staging is granted permission to read the production cache, prefixed keys can still be read or deleted by wildcard commands. Network, IAM, and ACLs must protect boundaries beyond naming conventions.

## 29. Redis Cluster Hash Tags and Tenant Scope

Redis Cluster partitions keys across hash slots. When multi-key operations need keys in the **same slot**, one mechanism is hash tags:

```text
{tenant-T01}:cart:C1
{tenant-T01}:cart-items:C1
```

This illustrates hash tags. Matching text inside braces routes keys to the same Redis Cluster slot.

### Pitfall

If **every key for a large tenant** shares the hash tag `{tenant-T01}`, all of them land on one slot/node, creating a **hotspot** and defeating sharding.

Better practices:

- Colocate only keys that **genuinely require multi-key atomic operations**.
- Scope hash tags to small entities/aggregates, e.g., `{cart-T01-C1}` when needed.
- Avoid putting raw sensitive tenant IDs in hash tags if disallowed by security policy.
- Understand Redis Cluster limits on multi-key commands, transactions, and slot migrations.
- Routing hash tags **never** enforce tenant authorization; clients still need authentication/authorization.

### Never Accept Arbitrary Hash Tags from User Input

If users control raw brace contents, they can manipulate slot placement or induce hot keys. Encode/validate segments and build keys solely through a shared builder.

## 30. Local L1 Cache and Distributed L2 Cache

A Java service may use:

```text
HTTP request
    |
    v
L1 local cache (e.g., Caffeine, per JVM)
    |
    +-- hit
    |
    v
L2 Redis distributed cache
    |
    +-- hit -> populate L1
    |
    v
NoSQL source
    |
    +--> populate L2/L1
```

### Key Schemas Must Be Consistent Across Both Tiers

If the L1 key contains only `orderId` while the L2 key includes `tenantId`, the application can still leak data across tenants right at L1 **before touching Redis**.

If L1 uses value schema v1 while L2 has moved to v2, reads can fail even when Redis is cleanly versioned.

### Multi-Tier Invalidation

```text
DB update
   -> invalidate Redis L2
   -> broadcast invalidation to all L1 instances
```

An app instance that misses a broadcast continues serving stale L1 data. You need TTLs, generations, event versions, and policies for missed invalidations/restarts.

### Caffeine Cache Keys

A Java object key can use a record:

```java
record LocalOrderKey(
    String tenantId,
    String orderId,
    int representationVersion
) {}
```

A `record` provides field-based `equals/hashCode`, yet callers must still supply a **verified `tenantId`** and all result-affecting dimensions. Never put mutable `Map` instances without hash stability into cache keys.

## 31. Negative Caching and Soft Deletes in NoSQL

A document may look like:

```json
{
  "_id": "1001",
  "tenantId": "T01",
  "state": "DELETED",
  "deletedAt": "2026-11-14T09:00:00Z",
  "revision": 93
}
```

Default queries exclude `DELETED` state; an admin endpoint may pass `includeDeleted=true`.

These two results **must never share a key**:

```text
...:order:1001:mode:activeOnly:rv2
...:order:1001:mode:includeDeleted:rv2
```

The admin path must verify current permissions before returning deleted records.

### Tombstones Differ from `NOT_FOUND`

`NOT_FOUND` may mean never existed; `DELETED at revision 93` provides proof of deletion to stop stale caches or late events from resurrecting data. In CDC pipelines, tombstones/versions may be needed to handle out-of-order events.

### Data Retention Rules

Caches can retain bytes of a deleted document until TTL expiry unless invalidated. When deletion or access revocation is mandated, distinguish:

- Logical delete in NoSQL.
- L1/L2 invalidation.
- Search projection deletion.
- Log/backup retention.
- Cache read access and admin permissions.

A proper key schema does not perform system-wide physical deletion on its own.

## 32. Cache Stampedes and Properly Scoped Single-Flight

When a hot key's TTL expires, 500 concurrent requests see MISS:

```text
500 requests -> Redis MISS
             -> 500 NoSQL queries
             -> same key SET many times
```

Techniques:

- **Single-flight/coalescing** within a JVM keyed by the **exact canonical scoped key**.
- Distributed refresh locks/leases if the workload warrants it.
- TTL jitter, proactive refresh, or stale-while-revalidate where permitted.
- Bounded DB fallback concurrency.
- Controlled cache warming.

### Tenant-Scoped Single-Flight

If the single-flight key is only `orderId`, requests from Tenant A and Tenant B can **share the same Future result**, even if the Redis key is properly scoped! The coalescing map must also use the exact **canonical safe key**.

### Locks Do Not Replace Authorization

A distributed lock keyed as `lock:order:1001` can let Tenant B contend with Tenant A, creating an availability leak or cache poisoning if workers fail to verify scope. Lock keys need tenant/resource scope plus proper TTLs/fencing.

### Refresh Locks Do Not Strictly Prevent Stale Writers

When a lease expires, an old worker may keep querying and call `SET`. Enforce generation/fencing or version guards at the cache write point; never run `SETNX lock` and assume stalled workers stopped.

## 33. Cache Poisoning and Untrusted Data

Cache poisoning occurs when an attacker or unchecked request causes the cache to store an invalid value under an identity used by others.

Examples:

- Forged tenant input is trusted, writing an entry under another tenant.
- A query key omits a critical filter.
- `Accept-Language` header is omitted from a translated response key.
- Cache keys incorporate unverified raw `Host`/`X-Forwarded-*` headers.
- Users inject matching prefix/segment strings or Redis hash tags.
- Cached HTML/JSON includes private data under a global key.
- Old `valueSchema` parsers accept missing fields with unsafe defaults.

### Defense Layers

1. Derive tenant/principal identity **from the security context**.
2. Centralize a canonical key builder rather than concatenating ad hoc in controllers.
3. Include every output-varying dimension in the key.
4. Validate type, scope, and version on the value envelope.
5. Never cache unauthorized responses as public data.
6. Govern TTLs, invalidation, and cache namespace rotation.
7. Bound value sizes and allowed decoded types.
8. Forbid unsafe dynamic deserialization so mappers never instantiate arbitrary classes from untrusted JSON.
9. Enforce Redis ACLs/TLS, private networks, monitoring, and audits.
10. Write targeted cross-tenant and query-equivalence tests.

### Avoid "Security by Obscurity"

HMAC-hashing cache keys hides identifiers from key names, yet **grants zero authorization**. Weak Redis credentials or skipped API auth checks still expose payloads.

## 34. Event-Driven Invalidation: Outbox, CDC, and Event Ordering

When a NoSQL document changes:

```text
Service writes Order v88 to source
   |
   +--> Outbox/CDC event OrderChanged(v88)
               |
               v
        Cache invalidator
               |
               v
        DEL/advance version fence for scoped key
```

### What Must Be Guaranteed

- Events carry **tenant scope**, resource type/ID, and source revision.
- Consumers build keys using the exact same format as the Java service.
- Duplicate events are handled idempotently.
- Out-of-order events never revert state backward.
- Checkpointing/replay and reconciliation handle consumer downtime.
- Cache invalidation takes effect only when **the DB write has committed per source contract**.

### Event Payloads and Security

You do not always need to publish the full sensitive document for invalidation; often you only need:

```json
{
  "eventId": "EV-88",
  "tenantId": "T01",
  "resourceType": "order",
  "resourceId": "1001",
  "sourceRevision": 88,
  "eventType": "OrderChanged"
}
```

Event consumers need proper authorization; tenant IDs and order IDs may themselves be sensitive depending on the domain.

### Invalidation Is Not Always Atomic with Commit

If the code does:

```text
DB commit -> Redis DEL
```

a process crash between the two steps leaves a stale cache. Outbox/CDC can relay intent durably per system guarantees, yet **the cache still has a staleness window**. If the API cannot tolerate that window, use strong source reads, version barriers, or a different transaction/authority design.

## 35. Cache Keys and Source Data Consistency

A NoSQL source may have a primary, read replicas, and materialized views:

```text
Primary Order v88
Replica  Order v87
Search   Order v86
```

A cache loader reads replica v87 and writes it into Redis. Now **Redis keeps a stale copy even longer** if its TTL is long.

### Design Must Specify the Source Read

- For eventual product catalogs, reading from replicas may be fine.
- For order status right after an update, require read-your-writes/causal sessions or authoritative reads per API.
- For permissions, use a source guaranteed not to serve stale allows under contract.
- For idempotency/unique claims, cache hits/misses never replace conditional writes at the source.

### Caching Does Not Improve Consistency by Default

If the DB is eventual, ordinary cache-aside **does not upgrade it to strongly consistent**; it can preserve staleness longer. Even if MISSes use strong DB reads, unconditionally returning stale HITs removes strong consistency from the endpoint.

### What Does Version Checking Cost?

If every cache hit must query `sourceRevision` from a strong database, performance gains shrink. Weigh freshness targets, version tokens, event invalidation, or skip caching on unsuitable paths.

## 36. Redis Namespaces and Data Governance

Bulk operations like:

```redis
KEYS shop:prod:*
FLUSHALL
```

should not be routine production invalidation strategies. `KEYS` can cause unacceptable load/blocking on large datasets; `FLUSHALL` affects the entire database/cache backend.

### Situational Alternatives

- Prefer **exact key deletes** for single entities.
- Use tenant generations for large namespace invalidations.
- For controlled cleanup, use scoped `SCAN` with rate limiting and awareness of Redis Cluster multi-node topology.
- Never treat `SCAN` as a transaction/snapshot: keys can change during iteration.
- Give legacy keys TTLs so they expire naturally instead of requiring hot-path cleanup.

### Set Memory Limits and Eviction Policies

Coexisting old and new namespace versions increase memory usage. Under memory pressure, evictions can sharply drop hit ratios and spike NoSQL load. Monitor memory/evictions closely after migrations.

### Assign Key Contract Ownership

Document the specification:

```yaml
keySpec:
  namespace: shop:prod
  keySchema: k3
  scope: tenant
  resource: order
  identity: encoded(tenantId, orderId)
  representation: rv2
  ttl: 180s
  source: authoritative-orders-store
  invalidation: OrderChanged event + explicit exact-key deletion
  owner: order-service
```

This is illustrative documentation YAML, not executable Redis configuration.

## 37. Cross-Language Caches: Java, Node.js, and Python Must Share One Spec

If Java builds key:

```text
tenant:T01:order:0001
```

while Node.js coerces order ID to integer `1`:

```text
tenant:T01:order:1
```

two services either generate two distinct keys for the same object or—worse—merge distinct IDs `0001` and `1`.

### A Language-Independent Spec Is Required

- UTF-8 encoding.
- Per-field Unicode normalization.
- Distinction among numbers, strings, missing, and `null`.
- Segment escaping/encoding rules.
- Canonical query representation and sort order.
- Hash algorithm / HMAC key identifier.
- Resource scope and versioning.
- Timezone/locale/currency rules.
- Value codec/envelope and unknown-fields policy.
- Error handling when a decoder encounters an unsupported version.

### Golden Vectors

Create canonical input/output test vectors so every SDK behaves identically:

```json
{
  "input": {
    "environment": "prod",
    "tenantId": "a:b",
    "orderId": "0001",
    "representationVersion": 2
  },
  "expectedKey": "the-canonical-key-generated-by-spec"
}
```

`expectedKey` here is a placeholder for the output generated by the reference spec/implementation, not a literal key to copy. Golden vectors should cover Unicode, delimiters, leading-zero IDs, `null`, empty strings, and varied tenant names.

## 38. Testing Tenant Isolation and Security Scope

A minimum test suite:

### Test A — Same ID, Different Tenants

```text
Tenant A, orderId=1001 -> payload A
Tenant B, orderId=1001 -> payload B
Expected: different keys and distinct outputs
```

Verify across both local L1 and Redis L2.

### Test B — Same Tenant, Different User Rights

Admin and viewer both request an order containing sensitive fields. A viewer's cache hit must never expose admin-only fields.

### Test C — Role Change Within Tenant

User demoted from ADMIN to VIEWER. Test permission revision/invalidation and responses during rollout; never rely solely on TTL if revocation requires immediate effect.

### Test D — Delimiter Collision

Pairs `("a:b","c")` and `("a","b:c")` must produce distinct keys.

### Test E — Null / Missing / Empty

Queries with `filter missing`, `filter=null`, and `filter=""` must differ if the API assigns distinct semantics.

### Test F — Equivalent Queries

Two queries with different parameter ordering but identical filters must yield the same canonical key if specified. Queries with different sort/limit must yield distinct keys.

### Test G — Locale / Currency

`vi-VN/VND` and `en-US/USD` must never share a formatted-response key.

### Test H — Value `rv1`/`rv2`

Deploy R1 and R2 concurrently; verify R2 does not decode rv1 as rv2, never applies wrong currency defaults, and never overwrites R1 when namespaces are separated.

## 39. Testing Stale Data, Invalidation, and Races

### Test I — Stale Refill

1. Reader A hits a cache MISS and reads DB version 7, then pauses before `SET`.
2. Writer B commits version 8 and invalidates the key.
3. Let Reader A run `SET` version 7.
4. Verify the policy blocks stale refills or the endpoint explicitly commits only to eventual consistency with a clear TTL.

### Test J — Out-of-Order Invalidation

Deliver event v9 before v8; the consumer must never revert the cache to v8 or drop the version fence.

### Test K — Negative Cache

GET order 1001 returns `NOT_FOUND` and caches it. Then CREATE order 1001. Read-after-write must observe the order if required by contract.

### Test L — Tenant Generation

Bump g8→g9 while one app instance still holds g8. Verify whether stale generations are accepted or rejected per policy.

### Test M — L1 Missed Event

One app instance misses an invalidation subscription and keeps stale L1. Verify TTL, policy epoch, and reconnect reconciliation.

### Test N — Cache Backend Outage

Redis times out. Public catalog endpoints may fall back to DB; authorization paths must never return allows from untrusted stale cache state.

### Test O — Rolling Deploy Rollback

R2 already wrote rv2 while some R1 instances remain. On rolling back to R1, rv1 keys keep working without misreading rv2; memory/TTL remain planned.

### Test P — Key Poisoning

Send raw inputs containing `:`, braces, Unicode combining marks, URL encodings, very long strings, and missing query filters. Verify the builder produces valid keys without exceeding resource or scope bounds.

All tests must use synthetic lab/staging data and valid test permissions—never attempt to trigger tenant leaks in production.

## 40. Metrics to Monitor

| Suggested metric | Helps answer |
|---|---|
| `cache_hit_total` / `cache_miss_total` | Hit rate per resource/representation |
| `cache_lookup_latency` | Is Redis/L1 becoming a bottleneck? |
| `cache_decode_error_total` | Corrupted values or unsupported formats? |
| `cache_schema_fallback_total` | How many reads fall back to rv1? |
| `cache_scope_mismatch_total` | Any entries with mismatched tenant/resource? |
| `cache_authz_recheck_denied_total` | How often does authorization block a cache hit? |
| `cache_negative_hit_total` | Is negative caching causing staleness? |
| `cache_invalidation_lag_seconds` | How long after commit is the cache processed? |
| `cache_stale_refill_detected_total` | Are stale loaders blocked by version guards? |
| `cache_evictions_total` | Memory pressure or namespace migration impact? |
| `cache_generation_current` | Which generation is active? |
| `cache_backend_errors_total` | Cache timeouts/outages |
| `db_fallback_rate` | Are misses/stampedes overloading the DB? |
| `cache_value_bytes` / `cache_key_bytes` | Memory footprint by representation |
| `cache_refresh_inflight` | Are single-flight/refreshes working effectively? |

These are **suggested instrumentation names**, not built-in metrics provided verbatim by every SDK.

### Avoid High-Cardinality Metric Labels

Never attach hundreds of thousands of `email`, `orderId`, or `tenantId` values as metric labels. Use resource type, key schema, value version, service, environment, and error class. For per-tenant analysis of enterprise tenants, use access-controlled logging/tracing or safe aggregation.

### High Hit Rates Do Not Prove Correctness

A cache with a 99.9% hit rate could still be leaking Tenant A's data to Tenant B. Correctness requires **security scope tests, schema decode validation, and freshness contracts**, not just hit ratios.

## 41. Runbook When Detecting Wrong-Tenant or Wrong-Schema Cache Responses

### Step 1 — Classify Severity

If Tenant A is reading Tenant B's data, treat it as a **data security incident**, not a "normal cache miss." Isolate the affected serving path and follow incident policy.

### Step 2 — Identify the Key Origin

Collect:

```text
requestId
verified tenant/principal scope
cache layer (L1/L2)
key schema version
resource type/id (redacted when needed)
value schema version
source entity revision
application release
```

Never dump raw secrets or PII into public logs.

### Step 3 — Stop Bad Lookups

Temporarily bypass the cache for the affected endpoint/scope or bump to a safe key namespace/schema if needed. Ensure the fallback still **authenticates and queries the source for the correct tenant**.

### Step 4 — Never Fall Back to Legacy Tenantless Keys

If the incident stemmed from a v1 key lacking tenant ID, **do not dual-read v1** to boost hit ratios. Shut down old readers/writers and isolate/decommission the v1 namespace.

### Step 5 — Handle Incompatible Values

Payloads with mismatched schemas or unsafe unit changes must be treated as misses and regenerated from the source. Never guess default fields.

### Step 6 — Investigate Invalidation

Inspect DB writes, outbox/CDC events, cache deletes, stale refills, L1 propagation, and generations. Never assume running `DEL` means a stale `SET` couldn't happen afterward.

### Step 7 — Control Cold-Cache Load

Large-scale bypasses or invalidations can trigger stampedes. Apply rate limits, bounded fallbacks, TTL jitter, and controlled warm-up where appropriate.

### Step 8 — Reconcile and Prevent Recurrence

Identify potentially impacted tenants/users via traces/audits, update the shared key builder, tests, and policies; close the incident only after cache/scope/decoder/invalidation are verified and data impact is remediated.

## 42. Practice Exercises

### Exercise 1 — Cross-Tenant Collision

Tenants A and B both have order ID `1001`. What is wrong with key `order:1001`? Design a new key including namespace, tenant ID, and representation version.

### Exercise 2 — Tenant from Request

A controller takes `tenantId` straight from the query string and uses it to build a Redis key. Why is this not safe tenant isolation? Write the authentication/authorization flow prior to lookup.

### Exercise 3 — Permission Scope

Admins and viewers in the same tenant receive different JSON. Compare caching the raw backend model and projecting after authz vs. caching responses per user/policy scope. State trade-offs.

### Exercise 4 — Delimiter Collision

Given `tenant + ":" + resourceId`, find two distinct input pairs yielding the same key. Propose URL-safe Base64, length prefixes, or canonical hashes.

### Exercise 5 — Canonical Queries

Two URLs have parameters in different orders with the same filters. Design canonicalization, and explain when repeated parameters **must not be sorted**.

### Exercise 6 — Locale and Currency

Product price responses are formatted by locale and currency. What goes wrong if the key is only `product:SKU8`?

### Exercise 7 — Key Schema vs. Value Schema

Distinguish `k3`, `rv2`, `sourceRevision=87`, `authzEpoch=14`, and `tenantCacheGen=9`. Which changes when an order transitions to PAID? Which changes when JSON renames a field?

### Exercise 8 — Breaking Schema

Release R1 stores `total` in dong; R2 requires `totalMinorUnits` and `currency`. Design a rollout so R1 and R2 run concurrently without misreading each other or causing dual-writer cache thrashing.

### Exercise 9 — Value Envelope

Write an envelope for an order containing tenant, resource ID, schema, revision, expiry, and payload. Propose read-time checks; what should happen on a tenant mismatch?

### Exercise 10 — Legacy Key Without Tenant

R2 wants to fall back to R1 to warm the cache, yet R1 used tenantless `order:1001`. Is fallback allowed? Why or why not?

### Exercise 11 — HMAC

A team uses `SHA-256(email)` as a Redis key. What is the dictionary-attack risk? What does HMAC help with, and what does it not solve? Outline a secret rotation plan.

### Exercise 12 — Negative Cache

`GET order` returns `NOT_FOUND` and caches for 10 minutes, then the order is CREATED. How can read-after-write fail? Describe invalidation, short TTL, and authority options.

### Exercise 13 — Stale Refill Race

Reader A reads DB v7 and pauses; Writer B commits v8 and DELs the cache; then A SETs v7. Why is "DB write then DEL" insufficient? Propose a version floor, generation, or authority strategy.

### Exercise 14 — CAS Missing Marker

A cache only compares the incoming revision against an existing value. The writer invalidates via DEL, then an old loader SETs v7 onto an empty key. Why didn't CAS block it? What additional evidence must be retained?

### Exercise 15 — Out-of-Order Events

A cache invalidator receives Order v9 before v8. How do you avoid reverting the value to v8 or triggering duplicate side effects?

### Exercise 16 — Redis Cluster

A team puts every key of a large tenant inside `{tenant-T01}` for colocation. What happens to slots/hotspots? When should hash tags be scoped to a single cart rather than the whole tenant?

### Exercise 17 — L1/L2

An app uses Caffeine L1 and Redis L2. The L2 key contains tenant, yet the L1 key only has `orderId`. Identify the vulnerability and design an invalidation/rollout fix.

### Exercise 18 — Soft Delete

User endpoints exclude deleted orders by default; admin endpoints pass `includeDeleted=true`. Design keys, authz, negative caching, and tombstone handling.

### Exercise 19 — Cache Stampede

10,000 tenant-scoped keys share the same TTL and expire together. Describe bounded fallback, tenant-scoped single-flight, jitter, and soft vs. hard TTL.

### Exercise 20 — Java Synthesis

Design `CacheKeys`, `OrderCacheEnvelope`, `CacheBackend`, and `OrderCacheService` for a NoSQL source + Redis, enforcing tenant, schema, and read-after-write policies. List tests for collisions, tenant isolation, rv1/rv2 rollouts, and stale refills.

## 43. Pre-Production Cache Checklist

1. Is this cache entry **public, tenant-scoped, user-scoped, or permission-scoped**?
2. Is the tenant ID derived from an authenticated identity and verified tenant membership?
3. Does a cache hit bypass any critical authorization check?
4. Are resource IDs globally unique or only unique within a tenant?
5. Does the key include an **application/environment namespace** and semantic key version?
6. Are dynamic segments encoded, distinguishing null/missing/empty, and canonicalized?
7. Does a query key include all filters, sorting, page cursors, locale, currency, and delete visibility?
8. Do hashes/digests use canonical input and include full scope bindings?
9. Is any PII/secret exposed in keys or logs? Are HMAC/ACLs/TLS needed?
10. Does the value carry a **schema version**, and do decoders handle unknown versions safely?
11. Does the reader verify type, resource ID, tenant scope, and source revision?
12. Does a value format change require a new representation namespace?
13. Will a rolling deployment have old and new writers sharing the same key?
14. Does dual-reading legacy keys risk tenant leaks or wrong unit conversions?
15. Do TTLs satisfy freshness/SLOs and limit stampedes?
16. Does negative caching distinguish `NOT_FOUND`, `FORBIDDEN`, and `UNAVAILABLE`?
17. Is there a post-DB-commit invalidation strategy covering crashes and event lag?
18. Are stale refill races prevented or explicitly accepted in the SLA?
19. Do L1/L2 and single-flight/lock keys share the exact same scope?
20. Do Redis Cluster hash tags create hotspots for large tenants?
21. Are metrics tracked for decode errors, scope mismatches, version fallbacks, invalidation lag, and DB fallbacks?
22. Are there tests for cross-tenant access, rolling deploys, failovers, soft deletes, authz revocations, and stale fills?
23. If millions of keys must be invalidated, is there a generation/rollout mechanism instead of `FLUSHALL`?
24. Is there a runbook for wrong-tenant data incidents and a safe way to bypass the cache temporarily?

## 44. Conclusion

In multi-tenant NoSQL systems, **the cache key is part of the data correctness boundary**. A key missing tenant scope can leak data; a key missing locale/permission variants can return wrong results; a value missing versioning can decode incorrectly during rolling deployments.

Core principles:

1. **Identify accurately before optimizing speed.** Keys must capture resource identity, every result-altering dimension, and required security scope.
2. **Verify tenant scope before cache lookup.** Never treat a client-supplied raw tenant ID as proof of access; key naming does not replace authorization.
3. **Separate version types.** Key schema, value schema, source revision, authz epoch, and cache generation solve distinct problems.
4. **Use a value envelope when contract verification is needed.** Format, scope, resource, revision, and expiry can all be validated before returning a cache hit.
5. **Rolling deployments must avoid old/new writer conflicts.** Use per-representation namespaces, conditional dual-reads, and forbid falling back to tenantless legacy keys.
6. **Canonicalization must be language-independent.** Raw concatenation, unstable `Map` iteration, and ad hoc ID normalization cause semantic/key collisions.
7. **Never let cache keys disclose sensitive information.** Encoding is not security; combine HMAC, secret rotation, ACLs, TLS, and log hygiene.
8. **TTLs and DEL alone do not guarantee freshness.** Stale refills, out-of-order events, replica lag, and L1 invalidation must match the API's consistency contract.
9. **Redis Cluster hash tags and cache generations involve trade-offs.** Overly broad colocation creates hotspots; frequent namespace changes cause cold caches.
10. **Measure correctness alongside performance.** A 99.9% hit rate that leaks data across tenants is a critically broken system.

Before placing a NoSQL result into a cache, ask:

> **"Which tenant and permissions does this value belong to, which parameters uniquely identify it, which format version does it use, and when data or policies change, what guarantees a stale cache hit will not return a wrong result?"**

Answering these questions clearly lets Java applications and NoSQL stores leverage caching for lower latency **without sacrificing correctness, multi-version deployability, or multi-tenant data safety**.
