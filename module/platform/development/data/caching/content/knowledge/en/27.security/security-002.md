# Do Not Put Unnecessary Secrets and Personal Data in Cache Keys

## 1. Why Are Cache Key Names Also a Security Concern?

In the **DATA_CACHING** module, we design caches to reduce latency and data-source load while controlling correctness, freshness, and capacity. **Security** is an inseparable requirement: a cache key not only determines which entry is read from **Caffeine, Redis, or Spring Cache**, but can also appear in logs, traces, dashboards, memory, backups, and operational tools.

An error-prone design:

~~~text
user:alice@example.com:profile
session:Bearer eyJhbGciOi...
search:tenant-7:keyword=sensitive-medical-condition:page=0
reset-password:otp=123456
~~~

These strings look like "just keys", yet they copy **emails, access tokens, private search queries, or OTPs** into a second system. Anyone permitted to observe cache keys can view that information, even if the value is encrypted or the endpoint uses TLS.

**Core principle:**

> A cache key should contain only **technical identifiers and the dimensions needed to distinguish results**, in the least revealing form. Do not put passwords, tokens, secrets, OTPs, or raw personal data into keys. Minimizing key data **must not compromise tenant/permission isolation**.

This lesson explains how to design safe keys, build a Java/Spring Cache example with **HMAC-SHA-256**, consider Redis/Caffeine trade-offs, and test so data exposure is reduced while preserving HIT rates and correctness.

## 2. Key, Value, and Metadata Are Three Surfaces to Protect

An entry has this conceptual structure:

~~~text
cache namespace + key -> cached value
                          + TTL
                          + operational metadata
~~~

Scope of protection:

| Component | Example | Risk |
| --- | --- | --- |
| **Key name** | `user:alice@example.com` | Exposes subject or query history |
| **Value** | Account JSON, cart, permissions | Exposes business payload on reads/backups |
| **Metadata** | TTL, HIT timestamp, read count, size | Enables activity/behavior inference |
| **Cache name** | `medicalUserDiagnosis` | Reveals data type or system structure |
| **Trace/log label** | Raw key, `userId`, query keyword | Replicates sensitive data to observability platforms |

Focusing this lesson on **keys** does not mean values and metadata can store secrets unchecked. If caching private values, you still need **authorization, retention, encryption/transport/access controls, TTL, and invalidation** for the entire entry.

**TLS protects data in transit, not against sensitive data inside key names.** Redis ACLs restrict access permissions, and likewise do not make raw email/token keys harmless.

## 3. Where Can Keys Leak?

~~~mermaid
flowchart TD
    R["Spring service builds cache key"] --> C[("Redis keyspace / Caffeine heap")]
    R --> L["Application logs / exception messages"]
    R --> T["Distributed tracing / APM"]
    C --> O["Redis CLI / SCAN / MONITOR when permitted"]
    C --> B["RDB / AOF / snapshots / backups"]
    C --> M["Replicas, failover, migration"]
    C --> H["Heap dumps / profilers / debuggers"]
    O --> X["Operators and observability systems"]
    L --> X
    T --> X
    B --> X
    H --> X
    M --> X
~~~

Real leakage paths:

1. **Redis keyspace:** keys reside in memory and can be listed with appropriate tools/permissions.
2. **RDB/AOF or backups:** keys/values may be written to disk or backed up per configuration; a short TTL does not mean old backups were erased.
3. **Application logs:** developers often log `cacheKey` on misses, timeouts, or evictions.
4. **Trace/APM:** an interceptor may attach raw keys to span attributes or exceptions.
5. **Metrics:** turning every key into a label both leaks data and triggers **cardinality explosion**.
6. **Caffeine heap dumps:** local caches do not send keys over the network, yet Java objects still appear in heap dumps or debuggers.
7. **Redis monitoring/debugging:** high-privilege observation commands can expose keys and command arguments; never run them casually in production.
8. **Support tickets/screenshots:** operators paste raw keys into tickets, chats, or dashboards without realizing they contain personal data.

**Threat model:** it is not just about stopping hackers from reading Redis; it is also about minimizing sensitive data exposed to staff, monitoring services, backup systems, and operational partners.

## 4. Classify Before Choosing Key Components

| Information Type | Example | Should Raw Text Go in Key? | Safer Choice |
| --- | --- | --- | --- |
| **Auth secrets** | Password, API secret, access/refresh token | **No** | Do not use as key; authenticate then derive trusted scope |
| **One-time codes** | OTP, password-reset token | **No** | Use a separate state/token verifier with tight permissions and retention |
| **Direct personal data** | Email, phone number, name, address | Avoid | Internal opaque subject reference or HMAC |
| **Indirect personal IDs** | Customer ID, account number, device ID | Treat as sensitive per context | Pseudonymous scope ID, appropriate HMAC/namespace |
| **Search queries** | Medical treatment keywords, purchase history | Avoid raw form | Secret-keyed fingerprint or bypass cache |
| **Network/location data** | IP, GPS, precise geolocation | Avoid unless truly needed | Permitted coarse region, or do not cache |
| **Low-sensitivity business dimensions** | `page=0`, `sort=price:asc` | Yes | Validated canonical enum/number |
| **Schema/policy version** | `v3`, `public-catalog` | Usually yes | Short, stable prefix |
| **Tenant boundary** | Tenant ID, namespace | Must reflect if it affects output | Opaque `tenantRef` or trusted fingerprint |
| **Authorization scope** | Permission fingerprint/version | Must reflect if output varies | Server-derived scope with invalidation on permission change |

**How personal a value is depends on context.** Some identifiers look like "technical IDs" yet still link back to a person, account, or organization. Do not assume UUIDs, order numbers, or account IDs are automatically non-personal.

## 5. Anti-Pattern: Using an Access Token or Session ID as the Key

An application might try to cache user-dependent API results like this:

~~~java
@Cacheable(cacheNames = "profile", key = "#accessToken")
public Profile getProfile(String accessToken) {
    return profileClient.load(accessToken);
}
~~~

This design has several flaws:

- An access token is a **bearer credential**; anyone seeing it in Redis keys or logs can use it while valid.
- Every token refresh creates a new key even though the user and permissions did not change, lowering HIT rates and increasing memory usage.
- Tokens may carry easily decoded JWT claims/payloads, increasing information exposure.
- Keys can persist in backups/traces after the token expires.
- When permissions are revoked, cached results do not automatically know access changed.

**Redesign:** validate the token at the security boundary, produce a **trusted identity and authorization scope/version**, and decide whether the result should be cached at all. If so, the key contains only the **minimal scope fingerprint** and representation-determining dimensions. Never pass the token into the key generator.

Do not switch to `sha256(accessToken)` as a "silver bullet": a token should not be the cache identity if the result actually depends on principal/permissions, and a plain hash handles neither lifecycle nor query linkability.

## 6. Anti-Pattern: Keys Containing Email, Phone, or Address

~~~text
customer:email=lan.nguyen@example.org:orders:page=0
customer:phone=+84901234567:profile
delivery:address=12-street-name:shipping-quote
~~~

Even though these fields are not passwords, they can be **personal data**. They may be copied into backups, exposed to operators, or retained longer than originally intended.

Replacements:

~~~text
orders:v4:<HMAC of tenantRef + subjectRef + filter + page>
profile:v2:<HMAC of tenantRef + subjectRef + projection>
shipping-quote:v3:<HMAC of approved region + quote-input>
~~~

Distinguish carefully:

- `subjectRef` can be a server-managed **opaque internal reference**; do not use raw email as the lookup key unless truly required.
- If email is the user lookup input, the backend may need it to query the origin; **that does not mean the cache key must hold the raw email**.
- HMAC only transforms the key representation; it **does not replace** authorization checks for the cached value.
- Exact addresses are sometimes needed to compute shipping fees. If cached, constrain scope/lifetime and consider **bypassing** if data is too sensitive or reuse is low.

**Data minimization:** if the result depends only on a validated `zoneCode` derived from the address, the key should use `zoneCode`, not the entire address. However, never merge two addresses with different zones/business conditions if results differ.

## 7. Keep Tenant Isolation Even When Hiding Identifiers

Omitting raw personal data from keys **does not mean dropping tenant/user dimensions**.

Flawed example:

~~~java
@Cacheable(cacheNames = "orderList", key = "#filter + ':' + #page")
public OrderPage orders(TrustedTenant tenant, Filter filter, int page) {
    return repository.findOrders(tenant, filter, page);
}
~~~

Two tenants with the same filter/page could receive the same cached result, leaking orders.

A better contract:

~~~text
key identity =
  trusted tenant scope
  + trusted visibility/permission policy version
  + canonical filter
  + ordered sort
  + page/size or cursor
  + projection/schema version
~~~

Then convert the whole tuple into an opaque key, e.g. `order-page:v5:<HMAC-digest>`. The HMAC input must include tenant scope, not just the filter.

**Using HMAC does not make a cache key "authorized".** Every request must still be properly authorized before returning a cache HIT. If a token is revoked, a user changes roles, or row-level visibility changes, you need **permission-version/invalidation** or bypass—not just a static `subjectRef`.

## 8. Omit User ID from Keys When Results Are Truly Public

Conversely, **adding subject/user to every key** is also suboptimal: it duplicates a public catalog across millions of users.

For example, a genuinely non-personalized result:

~~~http
GET /api/public/products?category=books&page=0&size=20
~~~

If the backend applies the same market/locale/visibility for everyone, the key can be based on:

~~~text
public-catalog:v6:<HMAC or safe digest of
 market + locale + category + sort + page + size + policyVersion>
~~~

Do not put user ID/token into the key merely because the request carries an `Authorization` header, **if** the request uses the exact same public representation and policy permits it. However, if pricing/visibility varies by customer tier, country, or AB test, the key must reflect those dimensions.

| Question | If "Yes" | Design |
| --- | --- | --- |
| Does result vary by user? | Yes | Per-user scope or bypass cache |
| Does result vary by tenant/market? | Yes | Trusted tenant/market dimension |
| Does result vary by role/entitlement? | Yes | Server-derived visibility policy/version |
| Only differs by token, same public data? | Yes | **No** token/user needed in key |
| Can permissions be revoked immediately? | Yes | Version check, invalidation, or bypass |
| Long-tail query with low reuse? | Yes | Consider not caching to reduce footprint |

**Key minimization improves both security and performance** when removing dimensions that do not affect the result, but data separation must never be sacrificed.

## 9. Plain Hashing Does Not Hide Guessable Data

A common way to "hide email":

~~~text
key = sha256(lowercase(email))
~~~

SHA-256 is a strong cryptographic hash for collision resistance, **not encryption or guaranteed anonymization**. When the input space is small or guessable, an observer of keys can hash common emails, phone numbers, statuses, or keywords and compare digests.

Example:

~~~text
input candidates:
  alice@example.org
  bob@example.org
  carol@example.org

sha256(candidate) == observed-digest?
~~~

On a match, an attacker deduces the input. For phone numbers or enum statuses, dictionary search is even easier.

Additionally:

- The same input always yields the same digest, enabling **linkability** across logs/regions.
- Changing casing can produce different hashes if normalization is unclear.
- Hashing only the email and concatenating raw tenant/name still leaks data.
- A digest does not prove the query is authorized or the value is safe.
- A fixed public salt increases precomputed-table cost in some scenarios, **but does not stop an attacker from guessing candidates** if they know the salt and can guess inputs.

**Never claim "PII is anonymized because of SHA-256".** Plain hashed data can still be personal/pseudonymous depending on linkability and governance context.

## 10. HMAC-SHA-256: Secret-Keyed Fingerprinting

**HMAC-SHA-256** uses a secret key to compute a stable digest:

\[
K_{\mathrm{cache}}
=\mathrm{prefix}\ \Vert\
\mathrm{hex}\bigl(\mathrm{HMAC}_{\mathrm{SHA256}}(
\mathrm{secret},\mathrm{canonicalInput})\bigr).
\]

A key observer **without the secret** cannot directly hash a candidate to compare as with unkeyed SHA-256. This is a major benefit when `canonicalInput` contains guessable emails, `subjectRef`s, or keywords.

However:

1. HMAC **does not encrypt** the value or protect memory/backups from anyone permitted to read values.
2. Observers still see **two requests sharing the same digest**, usage timing, TTL, and frequency: that is **linkability and metadata**.
3. If the secret leaks, candidate guessing becomes feasible again.
4. Avoid sharing the same secret across all environments/purposes when policy allows separation.
5. Secrets must come from a **secret manager/managed configuration** with least-privilege read access; never hardcode in repos, sample YAML, or logs.
6. Rotation changes digests and causes mass cache MISSes; versioned namespaces/rollouts are needed.
7. Do not turn HMAC into an authorization decision: it is solely a cache identifier representation.

**For data that can be severely abused, the best option may be not caching** or using short-lived private state rather than simply swapping SHA for HMAC.

## 11. Canonicalization and HMAC Must Share the Same Query Contract

Two semantically identical requests should yield the same digest; two requests that may return different results must yield different digests.

~~~http
GET /products?status=ACTIVE&category=books&page=0&size=20
GET /products?category=books&size=20&page=0&status=ACTIVE
~~~

If the API treats them as equivalent, parse and normalize them to:

~~~json
{
  "schema":"query-key-v4",
  "market":"VN",
  "visibility":"PUBLIC",
  "category":"books",
  "statuses":["ACTIVE"],
  "sort":["createdAt:DESC","id:ASC"],
  "page":0,
  "size":20
}
~~~

Only then compute HMAC over canonical JSON/binary encoding. Rules:

- Sort **filter sets** when semantics are unordered OR; do not alphabetically sort `ORDER BY` fields.
- Distinguish `null`, missing, empty, false, and zero **when the source can return different results**.
- Normalize emails/keywords **only according to query-engine semantics**; do not blindly lowercase or strip Vietnamese diacritics if the source distinguishes them.
- Always include **tenant/ACL/locale/projection/ranking policy** when they affect results.
- Include page index, page size, or cursor/snapshot; never merge page 0 with page 1.
- Pin serialization order, types, charset, and key schema version across app replicas.
- Never use uncontrolled `Map.toString()` or `Object.toString()` to build fingerprints.

**HMAC of a `canonicalInput` missing a tenant is still a data-mixing key.** HMAC prevents guessing; it does not fix modeling bugs.

## 12. Key Design with a Public Part and an Opaque Part

An operationally friendly pattern:

~~~text
<service>:<cache-type>:<key-schema-version>:<hmac-version>:<digest>
~~~

Hypothetical examples:

~~~text
catalog:search:v4:h2:0fbd3ea6...64hex
account:orders:v6:h2:ab72c13d...64hex
authz:policy:v3:h2:5aa6b8e0...64hex
~~~

Where:

- The prefix identifies the **service/cache family** without raw emails/users/tenants.
- `v4` describes **key schema/semantics**, bumped when query defaults/serializers/shapes change.
- `h2` describes the **HMAC key version** for safe secret rotation.
- The digest is fixed-length output that does not directly expose canonical input.
- In Redis Cluster, hash tags `{...}` serve slot routing only; never put raw secrets into hash tags.

There is little benefit to writing:

~~~text
orders:alice@example.org:v4:h2:<digest>
~~~

because **the prefix already exposes the email**, and trailing HMAC cannot undo that. If operational grouping by tenant is truly required, consider an approved **opaque partition ID** or an unlinked non-revealing fingerprint; evaluate entropy, key size, and access controls.

**Do not truncate digests arbitrarily** to save space without calculating collision risk against key counts; and never let prefixes/labels become a secondary leak source.

## 13. Java: Building Structured, Unambiguous HMAC Keys

A key factory should accept **parsed/validated components** from the business layer, not raw HTTP URLs or bearer tokens. The code below uses `HmacSHA256`, encoding each component with a **UTF-8 length prefix** to prevent ambiguous concatenation:

~~~text
["ab", "c"] != ["a", "bc"]

Do not concatenate: "ab" + "c" == "a" + "bc" == "abc"
Encode instead: length(2)+"ab" + length(1)+"c"
             != length(1)+"a" + length(2)+"bc"
~~~

Java example (no real secrets):

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacCacheKeyFactory {
    private final SecretKeySpec hmacKey;
    private final String keyVersion;

    public HmacCacheKeyFactory(byte[] secret, String keyVersion) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                    "HMAC secret must have adequate random strength");
        }
        this.hmacKey = new SecretKeySpec(secret, "HmacSHA256");
        this.keyVersion = Objects.requireNonNull(keyVersion);
    }

    public String fingerprint(String family, String schema,
                              List<String> components) {
        if (!family.matches("[a-z0-9-]+")
                || !schema.matches("v[0-9]+")) {
            throw new IllegalArgumentException("Invalid key namespace");
        }

        ByteArrayOutputStream canonical = new ByteArrayOutputStream();
        // Domain separation: identical inputs do not collide across cache families.
        for (String part : List.of(
                "DATA_CACHING", family, schema, keyVersion)) {
            writeField(canonical, part);
        }
        for (String part : components) {
            writeField(canonical, Objects.requireNonNull(part));
        }

        try {
            // Mac is not thread-safe: create an instance per call.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            byte[] digest = mac.doFinal(canonical.toByteArray());
            return family + ":" + schema + ":" + keyVersion + ":"
                    + HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }

    private static void writeField(ByteArrayOutputStream out, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeBytes(ByteBuffer.allocate(4)
                .putInt(bytes.length).array());
        out.writeBytes(bytes);
    }
}
~~~

**Example limitations:**

- `secret` must be a **high-entropy random key** fetched from a secret manager via dependency injection; never use user passwords or guessable strings as an HMAC secret. Verify **entropy and lifecycle**, not just byte length.
- Each JVM must configure the same secret/version **within the same key namespace** to share Redis entries. Dev/test/prod environments should have separate secrets.
- Do not log `components`, `canonical.toByteArray()`, the secret, or exception context containing raw input.
- `family` and `schema` are **code-defined** values; the regex only constrains naming rather than replacing a business allowlist.
- `components` must already be canonicalized per source semantics, including tenant, permission scope, filters, sort, page, etc., when they affect results.
- This encoding distinguishes strings, while `null`, missing, and empty must be handled upfront per contract. The sample **rejects null** rather than silently treating null as empty string.
- `Mac` is stateful; **never share an unprotected `Mac` instance** across threads.
- Keep the full 256-bit digest to reduce collision risk; do not truncate to 6–8 characters at high key counts.

A stable HMAC digest still tells observers **frequency and repetition** for the same key. It is **pseudonymization**, not an excuse to drop access controls, backup encryption, or retention.

## 14. Java: From `TrustedOrderQuery` to Key, Not From Access Token

The query object must hold the **verified scope** alongside dimensions affecting the result:

~~~java
public record TrustedOrderQuery(
        String tenantRef,
        String subjectRef,
        String permissionVersion,
        String status,
        String orderedSort,
        int pageIndex,
        int pageSize,
        String projectionVersion) {
}
~~~

A factory integrating the HMAC class above can generate keys:

~~~java
public final class OrderCacheKeys {
    private final HmacCacheKeyFactory fingerprint;

    public OrderCacheKeys(HmacCacheKeyFactory fingerprint) {
        this.fingerprint = fingerprint;
    }

    public String page(TrustedOrderQuery query) {
        return fingerprint.fingerprint(
                "orders", "v5",
                List.of(
                    query.tenantRef(),
                    query.subjectRef(),
                    query.permissionVersion(),
                    query.status(),
                    query.orderedSort(),
                    Integer.toString(query.pageIndex()),
                    Integer.toString(query.pageSize()),
                    query.projectionVersion()));
    }
}
~~~

`List` is `java.util.List`. `tenantRef` and `subjectRef` should be **opaque internal references**; if they can be linked to individuals, these ingredients remain sensitive in-process. HMAC keeps them out of Redis keys directly, without making the inputs themselves public information.

`orderedSort` must preserve sort-field priority order and ASC/DESC direction. `status` must be normalized; `pageIndex`/`pageSize` validated. Permission version separates caches when permissions change, **but only if the version is actually updated and checked**. Never take version or `subjectRef` as client-supplied claims.

### Avoiding Keys Missing Permission Dimensions

Wrong:

~~~text
orders:v5:<HMAC(subjectRef + pageIndex)>
~~~

because a user can belong to multiple tenants, scopes, or projections. Right means HMAC over **the full business identity**, not just a single cherry-picked field.

### Avoiding Long Keys / Excess Data

If the result depends only on a validated shipping zone, the key can use region/pricing-rule version **without the full street address**. However, if shipping fees truly vary by street, postal code, or coordinates, over-grouping causes wrong quotes. **Minimization must follow source semantics**, not a desire for shorter keys.

## 15. Spring Cache: Always Choose Explicit Keys for Methods with Sensitive Arguments

Spring Cache lets `@Cacheable` use a SpEL `key`. If omitted, default key generation usually relies on **method arguments** via `SimpleKeyGenerator`. That can accidentally include tokens, emails, request DTOs, or objects whose `toString()` leaks data.

A flawed pattern:

~~~java
@Cacheable(cacheNames = "ordersByUser")
public OrderPage listOrders(String accessToken, String email,
                            int pageIndex) {
    return repository.load(accessToken, email, pageIndex);
}
~~~

A service accepting a normalized, verified query can write:

~~~java
@Service
public class CachedOrderQueries {
    private final OrderRepository repository;

    public CachedOrderQueries(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "orderPages",
        cacheManager = "redisCacheManager",
        key = "@orderCacheKeys.page(#p0)",
        unless = "#result == null"
    )
    public OrderPage load(TrustedOrderQuery query) {
        return repository.findAuthorizedOrders(query);
    }
}
~~~

The beans `orderCacheKeys`, `redisCacheManager`, `OrderRepository`, and type `OrderPage` are illustrative components that must be configured properly in the application. What must be verified is that cache GET/PUT actually uses the **HMAC key** rather than `TrustedOrderQuery.toString()`.

**Important with Spring AOP:** the caching interceptor can serve a HIT **without executing the method body**. Therefore, if `repository.findAuthorizedOrders(query)` is the only place checking permissions, a cache HIT bypasses that check. Authorize at a facade/controller/security boundary **before calling a separate caching bean**, passing only a **TrustedOrderQuery** constructed from trusted sources.

~~~mermaid
flowchart TD
    HTTP["HTTP request + credential"] --> AUTH["Authenticate + authorize"]
    AUTH --> BUILD["Create TrustedOrderQuery"]
    BUILD --> KEY["HMAC safe key factory"]
    KEY --> CACHE{"Redis/Caffeine cache"}
    CACHE -->|"HIT"| RES["Return scoped value"]
    CACHE -->|"MISS"| DB["Repository with verified scope"]
    DB --> CACHE
    DB --> RES
~~~

Do not rely on accidental ordering between two AOP advices `@PreAuthorize` and `@Cacheable` on **the same method** without understanding and testing it thoroughly. Separating the security facade from the cached service makes the boundary explicit.

## 16. Never Use a Cache Key as an Authorization Mechanism

Even an unguessable HMAC key **is not an access permission**. If an attacker guesses a key or induces the application to generate the same key, the system must still verify **who is permitted to request that content**.

Invariants:

1. Authentication must establish a trusted principal before querying.
2. Authorization must verify tenant, resource ownership, and row-level visibility.
3. The cache key must reflect **permission factors that change the result**.
4. When permissions change, old cache keys must be invalidated/versioned or never served.
5. Cached values must not contain more sensitive fields than the representation needs to return.
6. Clients must not supply `tenantRef`, `permissionVersion`, or `isAdmin` via query params as trusted values.
7. A `@Cacheable` HIT is not proof that the repository checked permissions during the current request.

For instance, an account granted order-read access today may be revoked moments later. If cached solely by unchanged `subjectRef` and `permissionVersion`, the cached page could still be returned within TTL. When **immediate revocation** is required, check permissions against an authoritative source or use a sufficiently reliable version/revocation mechanism. A short TTL **only bounds staleness** when policy permits.

If permission invalidation relies on asynchronous events after origin writes, identify **delay windows and event-loss risks**. For durable delivery, a **transactional outbox** and idempotent consumers/reconciliation can help; however, outbox only prevents losing synchronization intent—**it does not guarantee every cache is erased immediately**. For instant-effect revocation, the HIT path must still verify permission policy or a trusted minimum permission version before returning a value.

## 17. Caching Search Results: Keywords Can Be Sensitive Information

An internal search system might receive keywords:

~~~http
GET /search?q=internal-project-name&page=0
GET /search?q=health-symptoms&page=0
GET /search?q=phone-number&page=0
~~~

Even if responses contain only documents public within the tenant, **the keyword** can reveal user interests, activities, or sensitive information. Do not put raw keywords into Redis keys or logs:

~~~text
search:t7:q=health-symptoms:page=0
~~~

Use a canonical fingerprint instead:

~~~text
search:v5:h2:<HMAC(tenantScope + allowedVisibility
                    + canonicalKeyword + filters + sort
                    + page + locale + rankingVersion)>
~~~

Notes:

- The canonical keyword must match the search analyzer. Arbitrary accent stripping, lowercasing, or spell-correction can **corrupt the query key**.
- Long, random, or single-user search keywords have **low HIT rates**; **bypass caching** rather than retaining sensitive queries in Redis.
- If search results have per-document permissions, keys need appropriate scoping; HMAC only hides the keyword and does not prevent cross-user leaks.
- Never use raw keywords as trace span names, metric labels, exception messages, Redis hash tags, or HTTP query logs.
- Even an HMAC key reveals two searches for the exact same query; access metadata still needs protection.

## 18. HMAC Does Not Make Everything Else in the Key Harmless

Suppose an application constructs:

~~~text
tenant:t7:user:alice@example.org:search:h2:<HMAC(keyword)>
~~~

Only `keyword` is HMACed while the email remains plaintext. Or:

~~~text
customer:h2:<HMAC(email)>:phone=+84901234567
~~~

the phone number is still exposed. **Every component concatenated into the physical Redis key must be audited**, including:

- Cache name from `RedisCacheManager`.
- Prefix `cacheName::`.
- Tenant namespaces/grouping tags.
- Spring `KeyGenerator` or SpEL `key`.
- Customized `RedisCacheConfiguration.computePrefixWith(...)`.
- Redis key serializer.
- `CaffeineCache` key fields and `toString()` during debugging.

Never treat a key as protected simply because a digest appears at the end. When displaying cache keys to operators in dashboards, prefer **cache family, key version, TTL bucket, hit/miss** rather than canonical payloads or personal identifiers.

## 19. Redis: ACL, Network, and Persistence Policies Remain Necessary

HMAC key design reduces raw data, yet Redis itself must still be secured:

| Measure | Purpose | Does Not Replace |
| --- | --- | --- |
| Least-privilege Redis ACLs | Restrict commands/key patterns by role | Does not make raw keys safe |
| Network isolation + TLS | Reduce eavesdropping/unauthorized connections | Does not protect keys in memory/backups |
| Restrict dangerous commands | Prevent app accounts from arbitrary monitor/config/admin | Does not replace logging redaction |
| Encryption at rest/backups | Protect backups/stored snapshots | Does not erase metadata already logged elsewhere |
| TTL/eviction | Bound lifetime and memory of active entries | Does not immediately remove copies in logs/AOF/backups |
| Secret rotation plan | Limit damage during HMAC secret incidents | Does not fix mis-scoped cached values |
| Observability redaction | Reduce leaks via telemetry | Does not fix apps storing raw keys |

In Redis Cluster, multi-key commands have hash-slot constraints. Redis key tags `{...}` can create **hot slots** if too many keys are grouped; never put raw user IDs or emails into tags for grouping convenience.

**Operational and backup permissions must account for keys.** Encrypting cache values while leaving emails/keywords exposed in keys is an incomplete control.

## 20. Caffeine: Local Caches Still Carry Sensitive Information Risks

A Caffeine cache lives inside the JVM and thus has no Redis `SCAN`, yet keys can leak via:

- `LoadingCache` loader logs calling `key.toString()`.
- Exception traces recording raw inputs.
- Heap dumps, profilers, debuggers, support diagnostics.
- Application-created `Map` snapshots or cache statistics handlers.
- Instrumentation code attaching keys as metric labels.
- Thread-local/request contexts retaining raw keys too long.

A record `QueryKey(String email, String token)` is still a structure holding secrets even when cached locally. HMAC or opaque references reduce key exposure, while **values can still contain PII**.

Set TTL and `maximumSize`/`maximumWeight`, avoid exposing cache internals, and consider **bypassing** sensitive or low-reuse data. When using Caffeine L1 + Redis L2, both tiers must share the same **scope semantics**; never let an L1 key omit tenant while L2 includes tenant, as an L1 HIT would bypass Redis and return wrong data.

## 21. Key Rotation: Changing HMAC Versions Must Not Mis-Reuse Old Data

When rotating an HMAC secret:

~~~text
Before: orders:v5:h1:<old-digest>
After:  orders:v5:h2:<new-digest>
~~~

The safe rollout is usually a **new versioned namespace**:

1. Provision secret `h2` in the secret manager; grant replicas appropriate scoped access.
2. Roll out code/config in a planned way; avoid two replicas using **the same prefix `h2` with different secrets**.
3. New requests generate keys with `h2`, causing natural cache MISSes and reloading from origin.
4. If transition is needed, evaluate **whether to read `h1` at all**. During a secret-exposure incident or permission/query-semantics change, **do not fall back to `h1`** to avoid bringing old/untrusted data into the new flow.
5. TTL/capacity gradually retires `h1` entries; controlled cleanup of the old namespace may be performed without arbitrary full-Redis scans/deletes.
6. Audit logs/backups and traces retain old keys per retention policy; key rotation **does not erase history**.
7. Monitor origin QPS and cache hits during rollout since cold-start misses can trigger a **stampede**.

If rotating simultaneously with a `queryPolicyVersion` change, track **key-schema version**, **HMAC key version**, and **business source version** distinctly: three concepts with different purposes—never merge them into one ambiguous number.

## 22. When to Bypass Caching Instead of Hiding Keys

For some workloads, **privacy/consistency costs outweigh caching benefits**:

- Password reset requests, OTPs, ultra-short-lived auth permissions.
- Sensitive keyword searches that almost never repeat.
- Data that must reflect revocation accurately on every request.
- Queries with so many personal dimensions that key count approaches request count.
- Values stored for only a few seconds whose leakage risk in backups/logs lasts far longer.
- Small queries on fast origins where HMAC/serialization/Redis network costs exceed calling the origin.
- Data subject to scheduled retention/consent deletion where cache/backup copies are hard to track.

A safe cache key **does not have to exist**. Alternatives include reading the origin directly, caching **non-personalized public** datasets, precomputing de-identified aggregates, or using private ephemeral memory with strict lifecycle management.

## 23. Logs and Tracing: Do Not Recreate Leaks in Observability

An HMAC key is safer than raw email/token, yet logging full keys into logs/traces still enables **activity correlation**, extends retention, and sends data out of scope.

Avoid:

~~~java
log.info("cache lookup key={} query={}", key, rawQuery);
span.setAttribute("cache.key", key);
meterRegistry.counter("cache.hit", "key", key).increment();
~~~

The last line also creates one metric label per key, exploding **cardinality**. Use non-identifying metadata instead:

~~~java
log.debug("cache lookup family={} outcome={} hmacVersion={}",
        "orders", "MISS", "h2");

meterRegistry.counter(
        "cache.lookup",
        "family", "orders",
        "operation", "GET",
        "outcome", "MISS").increment();
~~~

This is illustrative code. In real code, use enums/constants to bound label values; never use `tenantId`, `subjectRef`, raw keywords, emails, tokens, or individual **HMAC digests** as metric labels.

Subtle leakage paths:

- Deserialization errors and Redis timeouts putting keys into exception messages.
- DTO `toString()` printing emails or claims.
- HTTP middleware logging raw URLs with `?q=...` or `?token=...`.
- `MDC`, trace baggage, and APMs propagating PII across multiple services.
- Profilers/debug endpoints capturing method arguments.
- Support tickets/screenshots retaining raw keys longer than TTL.

**Rule:** log **cache family, operation, outcome, error class, latency, and a random trace ID**. Never log canonical HMAC input, secrets, raw tokens, or PII in standard telemetry.

## 24. Do Not Use Individual Keys or Digests as Metric Labels

~~~text
Wrong:
  cache_hit{key="orders:person@example.invalid:page=0"} 1
  redis_error{token="Bearer ..."} 1
  trace span name="GET /search?q=private-term"

Better:
  cache_lookup_total{cache="orders", outcome="HIT"} 1
  cache_failure_total{cache="orders", operation="GET",
                      class="timeout"} 1
  trace span name="cache.get orders"
~~~

An HMAC digest hides plaintext, yet **each digest is still a unique label**. HMAC does not reduce metric cardinality.

Useful labels: cache family, Redis/Caffeine backend, GET/PUT/EVICT, HIT/MISS/ERROR, policy version, endpoint group. If hot-key analysis is needed, use controlled sampling/aggregation rather than emitting every key into general dashboards.

Additional metrics to track:

- Count of invalid keys rejected before lookup.
- Cache get/evict errors, origin fallbacks, and stale reads.
- Rate of synthetic PII detected in logs/traces during tests.
- Cross-tenant/cache-authorization failures.
- Number of old keys by HMAC namespace after rotation.

## 25. HMAC Still Has Access-Pattern Side Channels

Even without knowing the HMAC secret, a keyspace observer sees:

~~~text
orders:v5:h2:ABC...   accessed 500 times/day
orders:v5:h2:DEF...   accessed 1 time/month
~~~

From frequency, TTL, and HIT timestamps, one can infer **activity levels and repetition**, especially when combined with other data sources.

1. Never claim HMAC provides complete anonymity.
2. Restrict who can view the keyspace, key counts, timings, and traces.
3. Never expose HIT/MISS reporting endpoints to unauthenticated users.
4. Evaluate **timing side-channels** when endpoints could be probed for account existence.
5. Separate HMAC secrets by purpose/environment and bound retention.
6. Ultra-sensitive data may require cache bypass or private state rather than shared Redis.

An existing email hitting a fast cache while non-existent emails always hit a slow DB query can let an attacker **enumerate accounts**. This risk exists independently of who can view the keys.

## 26. Negative Caching: "Not Found" Can Also Leak Information

An account-lookup system may cache:

~~~text
subject lookup -> FOUND(user)
subject lookup -> NOT_FOUND
~~~

Even with HMAC keys, status codes, latency, or messages can reveal account existence.

Required controls:

- Proper authentication, authorization, and rate limiting **before querying**.
- Create `NOT_FOUND` only from a **successful authoritative lookup**, never from a Redis timeout or unavailable DB.
- Give negative results short TTLs and invalidate when an account is created or permissions change.
- Never store `PERMISSION_DENIED` as a cross-scope `NOT_FOUND`; an authorized user could HIT another user's negative result.
- For sensitive login/password-reset endpoints, consider **not caching** and adopting anti-enumeration response policies.
- Never treat Redis `nil` as authoritative proof an account does not exist.

Unguessable keys do not solve **observable response differences**.

## 27. Unit Tests: Keys Hide Input While Preserving Scope Separation

Minimum properties:

| Property | Expectation |
| --- | --- |
| Input with fake email/phone | Key contains no plaintext |
| Fake token outside canonical query | Excluded from key |
| Same canonical query + secret/version | Same key |
| Different tenant or subject for private data | Different key |
| Different permission version | Different key when permissions affect result |
| Different filter/sort/page | Different key |
| Reordered yet equivalent URL params | Same key |
| Different family/schema/HMAC version | Different namespace/key |
| Null/empty with different semantics | Different key or rejected |
| Multiple threads | Factory does not share mutable `Mac` |
| Key format | Correct prefix/version and full-length digest |
| Unauthorized request | Cached service is not invoked |

JUnit 5 example with synthetic test data:

~~~java
@Test
void keyDoesNotExposeRawPersonalInput() {
    byte[] secretForTest = new byte[32];
    new SecureRandom().nextBytes(secretForTest);

    HmacCacheKeyFactory keys =
            new HmacCacheKeyFactory(secretForTest, "h2");
    String key = keys.fingerprint(
            "orders", "v5",
            List.of("tenant-t7", "person@example.invalid",
                    "permission-v4", "page=0", "size=20"));

    assertFalse(key.contains("person@example.invalid"));
    assertTrue(key.startsWith("orders:v5:h2:"));
    assertEquals(64,
            key.substring(key.lastIndexOf(':') + 1).length());
}
~~~

JUnit 5, `SecureRandom`, and `List` imports are omitted. `person@example.invalid` is **test-only data**, representing no real person. In real systems, prefer a trusted internal `subjectRef` over email before HMAC if business logic does not depend on email.

**Do not stop at "the key doesn't contain email":** a key missing tenant also contains no email, yet can return shared data across two users. Test both semantic equality and inequality.

## 28. Integration Tests: Physical Redis Keys, Logs, and Multiple Replicas

Use a **dedicated test Redis**, synthetic inputs, and approved inspection access:

1. Call the API with fake email, phone, keyword, and token.
2. Verify Spring Cache actually invokes the safe key factory rather than silently falling back to a default key.
3. Inspect physical Redis keys **including cache prefixes**, confirming no raw synthetic PII/tokens appear.
4. Check that test application logs/traces contain none of the synthetic inputs.
5. Test that tenant t7 cannot read t8's cache with the same filter/page.
6. Test that permission revocation/version bumps do not return out-of-scope cached values.
7. Two Spring replicas sharing the same HMAC secret/version produce identical keys for the same trusted query.
8. Intentionally mismatch secrets under the same version in a test: detect misconfiguration and avoid misleading HIT-rate drops.
9. Rotate h1→h2 and confirm old namespaces are not reused if policy forbids it.
10. Test Redis backup/retention policies and access controls.
11. Generate many unique queries and confirm metrics have no per-key/per-user labels.
12. Inject a Redis timeout: neither return wrong-scope cached values nor log raw keys in exceptions.

**Never enable `MONITOR` or run `KEYS *` casually on production Redis** to test; those are sensitive operational actions that can impact the system. Keep fault/security tests in isolated environments.

## 29. Testing Correctness Alongside Privacy

A key that hides PII can still **return wrong data** if it lacks tenant, permission scope, or business version.

Suppose the test dataset is:

~~~text
Tenant t7 / User A -> Orders [A-1, A-2]
Tenant t7 / User B -> Orders [B-1]
Tenant t8 / User A -> Orders [X-1]

A/t7 GET page=0 -> MISS, returns [A-1,A-2].
B/t7 GET page=0 -> MUST NOT HIT A's entry.
A/t8 GET page=0 -> MUST NOT HIT A/t7's entry.
A/t7 GET again  -> HITs correctly [A-1,A-2].
~~~

Additional tests:

- User A loses permissions: subsequent requests must not receive stale-permission cached values per the consistency contract.
- User A changes email while keeping internal `subjectRef` and scope: **must not** require a new key if results do not depend on email.
- Two users with the same keyword but different document permissions: **must not** share a cached search result.
- Two URLs with different parameter order but identical semantics: same key within **the same scope**.
- `sort=asc` and `sort=desc`, `page=0` and `page=1`: different keys.
- Cache MISS/ERROR still hits repository queries with valid tenant/ACL filters.
- `@Cacheable` methods are actually invoked through the Spring proxy; self-invocation can bypass the interceptor.

Use **query-equivalence tests** with controlled datasets to compare membership, ordering, page metadata, and permissions; checking hash equality alone does not prove two results are equivalent.

## 30. Data Lifecycle: TTL Does Not Delete All Copies of a Key

Removing a Redis key by TTL, DEL, or eviction **does not mean**:

- All earlier RDB snapshots or AOF backups have vanished.
- Redis replicas, restore copies, or debug environments no longer hold the key.
- Application logs, tracing/APM, and support tickets have deleted it.
- Heap dumps, profiler captures, and analytics events have expired.
- An older client stops generating raw keys after a new code rollout.

**Data retention** must govern every copy location and its access controls. Putting raw PII in a key with a 60-second TTL is not a guarantee personal data disappears from all systems after 60 seconds.

HMAC reduces raw data in the keyspace **but does not erase raw keys logged earlier**; cached values containing PII still require separate protection/deletion. Data-erasure requests may require reviewing backups and retention policies under organizational procedures.

## 31. Responding When Keys Already Exposed Secrets or PII

If an old namespace used `session:<token>` or `profile:<email>`, handle it as a data incident, not just a string prefix change:

1. **Stop new writes:** replace the key factory and remove raw keys from logs/traces.
2. **Assess scope:** Redis keyspace, replicas, backups, APM, heap dumps, support exports.
3. **If bearer tokens may be exposed**, evaluate revoking/rotating tokens per incident procedures; merely DELing keys does not invalidate credentials.
4. **Tighten access** to affected systems and preserve evidence under controlled procedures.
5. **Purge the old namespace deliberately**, without running `FLUSHALL` casually and causing outages or deleting unrelated data.
6. **Handle copies outside Redis** per organizational retention/deletion obligations.
7. **Rotate the HMAC secret** if compromised; publish the new version and monitor cache cold starts.
8. **Add release-gate tests** for leaks across keys, serializers, tracing, logging, and metrics.
9. **Monitor HIT rate/origin QPS** after purging so remediation does not cause a cache stampede.
10. **Never attach leaked raw keys** to broad reports or tickets; use incident identifiers and masked summaries.

Changing the Redis password or enabling TLS alone does not fix emails/tokens already written to logs. Those are **distinct risk surfaces** requiring separate remediation.

## 32. Performance and Memory Cost of Safe Keys

HMAC-SHA-256 adds computation per lookup. This cost is usually small compared to Redis network roundtrips or DB queries in many use cases, yet should be **measured at actual QPS** rather than assumed zero.

The form:

~~~text
orders:v5:h2:<64-hex-character-digest>
~~~

has fixed length, is easy to bound, and does not directly reveal canonical input. However, every Redis key carries object metadata/allocator overhead alongside key bytes, value bytes, and replication cost.

Suppose **100,000 keys**: the **64 ASCII hex characters** alone represent:

\[
100{,}000\times64=6{,}400{,}000\ \text{bytes}
\approx6.4\ \text{MB}
\]

before prefixes, metadata, and Redis memory overhead. This is an **illustrative digest-size calculation**, not a measurement of `used_memory` or total cache footprint. At tens of millions of keys, key length can matter; if shortening digests, analyze **collision probability and threat model** rather than truncating arbitrarily.

Three axes to optimize together:

1. **Security:** no plaintext leaks and controlled metadata/linkability.
2. **Correctness:** tenant/scope/filter/page/version accurately separated.
3. **Performance:** canonicalization drives reuse, long-tail churn is avoided, and TTL/capacity/HMAC costs are measured.

If a user sends a million non-repeating search queries, HMAC still produces a million keys; you need admission control/rate limiting/bypass, not just a different hash algorithm.

## 33. Case Study: SaaS Orders Migrating from Raw Email Keys to HMAC

A SaaS application runs 12 Spring Boot replicas, a Redis shared cache, and local Caffeine for configuration. During a latency investigation, the team discovers keys like:

~~~text
order-list:t7:email=person@example.invalid:status=PAID:page=0
order-list:t7:email=person@example.invalid:status=PAID:page=1
~~~

An exception handler also logged the full cache key on Redis timeouts, putting emails into APM. Redis ACLs and TLS were already configured, yet **did not prevent log leakage**.

### Redesign

1. **Classification:** order lists are private per tenant, subject, and permission; email is not a result-determining dimension when a trusted internal `subjectRef` exists.
2. **Permission boundary:** a facade authenticates principal/tenant before calling the cached service.
3. **Trusted DTO:** build `TrustedOrderQuery` with `tenantRef`, `subjectRef`, `permissionVersion`, `status`, `orderedSort`, page/size, and projection.
4. **Canonicalization:** repository and key generator share the same normalized DTO.
5. **HMAC:** generate `orders:v5:h2:<digest>`, secret from secret manager, domain-separated and versioned.
6. **Redis/TTL:** entry values protected, TTL bounded; never rely on TTL to scrub logs/backups.
7. **Permission changes:** revocation or a new policy version blocks serving old out-of-scope cached values.
8. **Logs/APM:** log family/outcome/latency/error class instead of emails/tokens/digests.
9. **Rollout:** deploy `h2` and avoid reusing old namespaces if raw data/keys leaked earlier; forecast cold misses to protect the DB.
10. **Cleanup:** handle old keys, backups, telemetry, and access permissions per plan.
11. **Tests:** cross-tenant, permission changes, two-replica key equivalence, physical key inspection, and synthetic PII log scanning.
12. **Observability:** measure Redis HIT/MISS, DB QPS, p95/p99, memory/capacity, and leak regressions.

### Success Criteria

- Two users with identical filters/pages but different scopes cannot HIT the same cached order page.
- A user changing their email does not unnecessarily create new keys if data does not depend on email.
- Spring cache HITs never bypass authorization.
- Redis keys, logs, traces, and metric labels contain no raw emails/tokens/search keywords.
- On Redis failure, fallbacks are budgeted and do not overload the database.
- After rotation, `h1` entries deemed untrusted are not read again.
- p99 latency, origin QPS, and hit rates stay within operational budgets.

**The goal is not merely "hiding emails".** It is minimizing personal data across the entire cache path while still returning accurate data to authorized users.

## 34. Design and Implementation Checklist

~~~yaml
# Illustrative checklist, not a runnable Spring/Redis configuration.
service: DATA_CACHING
chapter: Security
topic: Do not put unnecessary secrets and personal data in cache keys
keyPolicy:
  rawCredentials: forbidden
  rawEmailPhoneAddress: avoid
  rawSearchKeywords: avoid
  tenantAndSubjectScope: trusted-if-required
  permission: server-derived-and-checked-before-hit
  canonicalQuery: same-semantics-as-source
  representationVersion: explicit-if-needed
  encoding: opaque-hmac-when-appropriate
crypto:
  algorithm: HMAC-SHA-256
  secretSource: managed-secret
  purposeAndEnvironment: isolated
  keyVersion: explicit
  rotation: versioned-namespace
storage:
  redisAcl: least-privilege
  networkAndTls: enforced
  persistenceBackups: retention-controlled
  caffeineHeapDumps: restricted
  ttl: bounded-not-full-erasure
telemetry:
  logs: no-raw-key-or-sensitive-args
  metrics: no-per-key-or-per-user-labels
  tracing: no-secret-or-personal-query
correctness:
  authorization: before-cache-hit
  tenantIsolation: tested
  permissionRevocation: checked-or-invalidated
  cacheError: distinct-from-not-found
validation:
  - physical-redis-keys-in-isolated-test
  - synthetic-pii-log-scanning
  - deterministic-key-properties
  - cross-tenant-authorization-tests
  - hmac-rotation-and-mixed-replica-tests
  - key-cardinality-and-source-qps
~~~

Before deploying, confirm:

1. Are there raw passwords, access/refresh tokens, session IDs, or OTPs in **keys, cache names, prefixes, or hash tags**?
2. Are emails, phones, addresses, query keywords, and customer IDs truly needed in the key?
3. Where does tenant/user/permission scope come from? Is it verified **before a cache HIT**?
4. Is unkeyed SHA-256 being mistaken for irreversible anonymization?
5. Does the HMAC secret have strong entropy, a secret manager, versioning, and a rotation plan?
6. Does the canonical query include filters, sort, page, locale, and projection when they affect output?
7. Could Spring's default key generator or `toString()` expose raw DTOs?
8. Do logs, traces/APM, or metrics contain raw keys or per-digest labels?
9. Do Redis ACLs/TLS, backups, TTLs, and heap dumps have access/retention policies?
10. Can revoked permissions still be wrongly served from cache?
11. When rotating HMAC secrets, do all replicas agree on the key version/secret?
12. Are physical Redis keys and telemetry tested with **synthetic data**?
13. During incident response, is there a plan to clear a namespace without causing an outage or losing unrelated data?

## 35. Self-Check Questions

1. Why can a Redis key be sensitive data even when the value is encrypted?
2. Besides Redis memory, which systems can retain copies of keys?
3. Why must raw access tokens, session IDs, or OTPs not be placed in cache keys?
4. Email/phone are personal data even if not passwords: what are the consequences of storing them in keys?
5. Is a UUID or account ID always anonymous data? Why or why not?
6. When omitting raw tenant IDs, how do you ensure caches do not mix two tenants?
7. For a public product page identical for every user, is user ID needed in the key?
8. Why does `SHA-256(email)` not protect well against dictionary attacks?
9. What does HMAC improve compared to unkeyed SHA-256?
10. What can an observer of HMAC keys still infer from frequency and timing?
11. How does domain separation help when orders and search share identical inputs?
12. Why is length-prefixed canonical encoding safer than unseparated string concatenation?
13. Which dimensions does a private order key need: tenant, subject, permissions, filter, sort, page?
14. If a user's permissions are revoked, does an HMAC `subjectRef` automatically stop stale HITs?
15. Why can authorization inside a method body be skipped by a `@Cacheable` HIT?
16. How should the boundary between a security facade and a cached service be structured?
17. When a search keyword is sensitive and rarely repeated, should it be cached in shared Redis?
18. If the cache prefix holds raw email while the suffix is HMAC, is the key safe?
19. Do Redis TLS and ACLs eliminate raw PII leaks in application logs?
20. Where can local Caffeine keys leak?
21. How can rotating HMAC secrets from `h1` to `h2` affect origin QPS?
22. Why should `h1` not be read again if secret `h1` leaked or query policy changed?
23. How can negative caching account existence enable user enumeration via status/latency?
24. Why should an HMAC digest not become a per-key metric label?
25. Does Redis `DEL` after 60 seconds prove AOF backups and traces no longer hold the key?
26. Describe unit/integration tests ensuring same query/scope gives same key, different tenants give different keys, and no email leaks.
27. When is it better to bypass caching rather than simply hiding the key harder?
28. If real JWTs ever appeared in keys, what must be done beyond changing the key format?

## 36. Conclusion: Minimize Keys Without Losing Isolation

**Keeping unnecessary secrets and personal data out of keys** is a core security principle in **DATA_CACHING**. Key names can surface in Redis keyspaces, logs, traces, heap dumps, backups, and operational tools; therefore **TLS, Redis ACLs, and TTLs alone are insufficient** if keys contain tokens, emails, phone numbers, or sensitive search terms.

A key should be constructed from **the minimal yet complete business dimensions**: verified tenant and permissions, normalized filters/sort/page, and representation/policy versions when needed. Use **opaque references and HMAC-SHA-256** with managed secrets when guessable fields must be hidden, while recognizing HMAC is **linkable pseudonymization**, not encryption or authorization.

With **Caffeine, Redis, and Spring Cache**, inspect physical key prefixes, Spring key generators, proxies and authorization boundaries, logs/metrics/traces, TTL/invalidation, retention, and secret rotation. Measure HIT/MISS, p95/p99, capacity, and origin QPS **alongside** cross-tenant isolation and information-leak risks.

**A good cache key does more than distinguish results accurately: it avoids recording secrets the system has no need to keep, and never replaces authoritative access-control checks.**
