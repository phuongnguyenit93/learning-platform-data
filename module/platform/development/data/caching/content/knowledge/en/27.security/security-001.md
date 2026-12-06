# Classifying Sensitive Data Before Caching

## Learning Objectives

In the **Security** chapter of the **DATA_CACHING** module, the first question is not "should we use Redis or Caffeine?" but **"can this data be stored in a cache, at what scope, for how long, and who is authorized to read it?"**. Caching reduces latency and origin load, but it also creates additional copies of data across browsers, CDNs, JVM heaps, Redis, backups, logs, and observability system memory. A wrong decision can turn a performance optimization into an information leak, reuse of revoked permissions, or an inability to fulfill data deletion requests.

The DATA_CACHING module focuses on designing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching; applying Caffeine, Redis, and Spring Cache; and measuring operational behavior. This lesson places **data classification and security boundaries** ahead of those techniques. The overarching principle: **cache only the minimum necessary data, within the allowed sharing scope, and never let a cache HIT bypass mandatory checks**.

After this lesson, you will be able to:

- Classify data as **public, internal, confidential, or restricted** according to organizational policy, at both the field level and the representation level.
- Identify sensitive data such as **PII (personally identifiable information), financial data, health data, credentials, access/refresh tokens, secrets, authorization information**, metadata, and inferred data.
- Build a **copy inventory**: browser/private HTTP cache, CDN/shared cache, Caffeine/JVM, Redis, logs/traces/metrics, backups, dumps, and operational devices.
- Evaluate when **not to cache**, when to cache only a reduced-sensitivity projection, and when to use tenant-scoped/user-scoped caching.
- Design keys based on **tenant, principal/visibility scope, resource, locale, and query version** without exposing raw tokens/emails/PII in keys and logs.
- Distinguish between **plain hashing, HMAC, encryption, pseudonymization, and anonymization**; avoid treating SHA-256 as sufficient anonymization for guessable data.
- Avoid pitfalls where `@Cacheable` bypasses authorization, a shared CDN stores private responses, negative caching masks FORBIDDEN, or stale permissions persist after revocation.
- Choose **TTL, hard deadlines, event invalidation, generation, sourceVersion, and deletion handling** based on sensitivity and freshness SLAs.
- Organize **TLS, ACLs, secrets management, log redaction, and backup lifecycle** for cache backends.
- Write Java/Spring examples ensuring permissions are always checked and HTTP responses are appropriate.
- Design tests for cross-tenant, cross-user, logout/revocation, HTTP headers, rolling deployments, Redis failures, and incident response.

## 1. Why Is Classification Before Caching a Design Step?

An application may fetch data from a database and store it across multiple layers:

```mermaid
flowchart LR
    A[(Data source)] --> B[Domain/Query service]
    B --> C[Caffeine cache]
    B --> D[(Redis shared)]
    B --> E[HTTP response]
    E --> F[CDN shared]
    F --> G[Browser private]
    B -.-> H[Logs / traces / metrics]
    D -.-> I[Snapshots / backups / dumps]
```

Not every path exists in every application. What matters is that **data is replicated further**, and each copy has a different owner, read permissions, TTL, and deletion mechanism.

For example, `CustomerEntity` contains:

```text
customerId
publicDisplayName
email
mobilePhone
billingAddress
passwordHash
passwordResetToken
paymentMethodReference
internalRiskFlags
lastLoginAt
```

An API only needs `publicDisplayName` to render a member list. If the entire entity is cached:

- Unnecessary data persists across multiple pods/Redis.
- Serializers or debug logs may emit private fields.
- Data is read out of scope via keys missing a tenant.
- Information deletion or secret rotation paths become more complex.
- Retaining old values after a permission change can cause business-logic errors.

**Proper practice:** classify **field by field**, then build an **immutable, minimal, purpose-specific DTO** for caching. The sensitivity level of the whole object must at least reflect the most sensitive field that has not been removed.

### 1.1. Questions to Answer Before `@Cacheable`

1. Who creates/maintains the data? Which source is authoritative?
2. Which fields will actually be stored after serialization?
3. Which users may see them, and under what conditions?
4. Can the cache be shared across tenants, accounts, roles, or services?
5. If permissions are revoked, can old values still be reused?
6. Are there copies in browsers/CDNs/logs/backups outside Redis/Caffeine?
7. Do TTL and event invalidation satisfy retention/deletion obligations and freshness?
8. If the cache fails, does the fallback leak data or skip permission checks?

If a safe scope cannot be proven, **do not cache that value in a shared tier**.

## 2. Distinguishing Confidentiality, Integrity, and Availability

A cache is evaluated against at least three goals:

| Goal | Question | Failure Example |
| --- | --- | --- |
| **Confidentiality** | Who can obtain this copy? | User B receives User A's profile response from a CDN |
| **Integrity** | Is the value still faithful to the source, scope, and version? | A cached old entitlement grants a revoked permission |
| **Availability** | Does a cache failure bring down the whole system? | A Redis timeout sends all requests flooding to the DB |

Cache security is not just "encrypting Redis". A well-encrypted value whose **key lacks a tenant** can still be returned to the wrong person after the application decrypts it. An HTTP response with `no-store` where the controller **does not check permissions** is still a severe vulnerability.

### 2.1. Parts Beyond the Value Are Also Sensitive

- **Key names** containing email, phone number, record ID, token, or customer code.
- **TTL and key existence** can reveal user activity or state.
- **Query ID lists** can reveal membership of a private group.
- **Hit/miss timing** can create an inference side-channel if an attacker controls multiple requests.
- **Traces/logs** may contain raw cache keys, serialized payloads, or exception messages.
- **Cache snapshots/backups** may retain data already deleted in the application.

Therefore, classify **value, key, metadata, access patterns, and operational paths**.

## 3. Illustrative Four-Level Classification Model

Each organization has its own taxonomy. The four levels below form a **teaching framework**, not mandatory legal terminology everywhere.

| Level | Meaning | Examples | Default Caching Guidance |
| --- | --- | --- | --- |
| **PUBLIC** | Openly available to all appropriate audiences | Public docs, logos, public catalog | May use browser/CDN/Caffeine/Redis when the representation is truly shareable |
| **INTERNAL** | Permitted only for internal people/systems | Internal config codes without secrets, operational taxonomy | No public shared CDN; server cache scoped by service/tenant/role with TTL |
| **CONFIDENTIAL** | Private organizational or user information | Email, customer profile, contracts, customer-specific pricing | Prefer minimal projection, mandatory auth; consider tight server-side scoping and private/no-store HTTP |
| **RESTRICTED** | Secrets or high-impact data if leaked/corrupted | Access/refresh tokens, OTPs, secrets, cryptographic keys, sensitive health/financial data | Do not use general performance caches by default; store only in dedicated systems if required and separately controlled |

**Important notes:**

- Actual classification **is determined by policy, purpose, and context**; the same field may belong to different levels across two products.
- Financial/health data may be subject to additional industry or regional regulations; do not assume a single TTL or header automatically satisfies legal compliance.
- `RESTRICTED` does not mean "ban all storage": a session store or vault may need to store sensitive state under a specialized design. However, that is not a reason to put data into a cache indiscriminately.
- **PUBLIC applies only when the representation is genuinely public**; a catalog-like URL endpoint that adds personalized pricing is no longer PUBLIC.

### 3.1. Classification of the Representation

A `Customer` record has many kinds of fields; however, a response:

```json
{
  "customerId": "opaque-id-123",
  "displayName": "User 123"
}
```

may be less sensitive than the source record **if the ID/display name does not reveal identity outside policy**. Conversely, a body containing only `customerId` can still be sensitive if the ID is a private record number and others can infer existence.

**Do not infer sensitivity solely from field names or field count.**

## 4. Inventory Table of Common Data

| Data | Notable Risks | Starting Policy to Evaluate |
| --- | --- | --- |
| Hash-URL JS/CSS/images | Low privacy risk if truly public | Browser/CDN, long TTL and versioned URLs |
| Public product catalog | Stale price/stock, personalized variants | Public HTTP/server cache with TTL and purge |
| Internal documents | Content leak via wrong shared cache/key | Internal cache with authorization/scope, not `public` |
| Email, phone, address | PII, identity linkage | Minimize fields; short private/scoped cache if policy allows |
| Personal profile | Cross-account/browser/CDN leak | Auth on every request; `private` or `no-store` by sensitivity |
| Invoices, bank accounts | Leakage and business-logic errors | Usually `no-store` HTTP; server cache only with strict justification |
| Lab/medical test results | Sensitive, high harm risk | Do not cache broadly by default; strict access/retention policy |
| Access token/refresh token | Account takeover if leaked | Do not cache raw tokens like ordinary performance data |
| Password/OTP/recovery code | Authentication secrets | Do not put in response/read DTO caches; use dedicated service if storing verification state |
| Password hash | Vulnerable to offline attack if leaked | Do not serialize in cached profiles, logs, or HTTP |
| API key/private key | Full system compromise if leaked | Secret manager; avoid unnecessary shared caching |
| Entitlement/permission decision | Stale permissions after revocation | Very short TTL/strong revocation; auth must not be skipped |
| Account-specific discount | Price leakage and incorrect pricing | Scoped key + auth, no public CDN |
| Search results containing private group IDs | Membership/existence leakage | Scope query by permissions; do not cache a single shared ID list |
| Negative result `NOT_FOUND` | Existence inference, stale after CREATE | Short TTL, never confuse with `FORBIDDEN` |
| Precise geolocation/behavior | User activity inference | Reduce precision/aggregate per policy or do not cache |
| Telemetry/trace logs | Identity tracking, secrets from tags | Redaction/sampling, do not log raw keys/payloads |

**These examples are classification guidelines**, not fixed policies replacing an organization's security assessment.

## 5. Field-Level Classification, Transformations, and Final Response

Suppose a service builds a "user card":

```java
public record CustomerRecord(
        String tenantId,
        String customerId,
        String displayName,
        String email,
        String mobilePhone,
        String passwordHash,
        String resetToken,
        String billingAddress,
        String internalFlags) {}
```

The UI only needs:

```java
public record CustomerCard(
        String customerId,
        String displayName) {}
```

Do not cache `CustomerRecord` and strip sensitive fields only when returning the response, because **those fields are already sitting in the cache**. Instead:

```text
Database row / CustomerRecord
    |
    |  authorization + data minimization
    v
CustomerCard (immutable safe projection)
    |
    v
Appropriately scoped cache entry if policy permits
```

### 5.1. Questions for Each Transformation

- Is the ID opaque or does it encode personal information?
- Is the display name allowed to be shown to every tenant member?
- Are any fields visible only to certain roles?
- Is the cache entry shared between users with different permissions?
- Is a single DTO assembled from multiple tables with different retention/permission rules?
- After permissions change, is the projection still valid?

Calling a DTO "public" in code **does not make it genuinely public**. A class name is merely descriptive and does not replace a security review.

### 5.2. Aggregation Does Not Automatically Anonymize

For example:

```json
{"department":"RareTeam","activeUsers":1,"salaryAverage":90000000}
```

Even without an email address, an aggregate over a single-person group can reveal salary. "Aggregated" does not automatically mean **non-sensitive**; you must evaluate group size, joinability with other sources, repeated queries, and suppression/noise rules if a real application requires them.

## 6. Inferred Data: Combining Seemingly Harmless Fields

Individual fields may not directly identify someone:

```text
postalCode
ageBand
lastPurchaseTime
productCategory
officeLocation
```

Yet together they can form **quasi-identifiers** or allow inferring a specific individual. A query result containing:

```text
tenantId + membership IDs + rare condition + timestamp
```

can also reveal who belongs to a sensitive group.

### 6.1. Sensitivity Inheritance Rules

- A cached value containing multiple fields: use a minimum level **no lower than the most sensitive field**.
- An aggregate: assess re-identification and inference risk; do not automatically downgrade sensitivity.
- A list of IDs: classify according to **membership meaning** and permission boundaries.
- A cache key: classify according to linkability and queryability from the key.
- A cached negative result: may confirm the existence or non-existence of an object in the system.

When unclear, choose **the more restrictive policy** until evidence and approval are obtained.

## 7. Threat Model: Which Actors Can Access Each Copy?

Not every cache is "internal and therefore safe". Identify the actors:

- Users of the current browser/profile and users sharing a device.
- Other users served by the same CDN PoP.
- Services/pods holding Redis credentials.
- Operations staff with access to cache servers, monitoring, and logs.
- Attackers able to invoke authenticated or unauthenticated endpoints.
- Anyone authorized to read backups/snapshots, heap dumps, or trace exports.
- Buggy programs, debug scripts, or third-party observability integrations.

### 7.1. Minimum Threat-Model Questions

1. If an attacker knows a cache key, can they read the value directly or only through the API?
2. If an attacker is another user in the same tenant, does authorization run on a HIT?
3. If another tenant uses the same ID, do keys collide?
4. If one service's Redis credential leaks, can that service read another domain's data?
5. If a CDN is configured to ignore query parameters/`Vary`, who can receive the response?
6. If an operator captures a heap dump or Redis RDB, does sensitive data appear?
7. If someone logs out or revokes a token, is the old stored value still used?
8. If someone measures HIT/MISS timing repeatedly, can they infer resource existence?

The more concrete the threat model, the better grounded cache placement decisions become.

## 8. Storage Tiers Have Different Security Boundaries

| Tier | Where Can It Be Stored? | Notable Threats | Controls to Review |
| --- | --- | --- | --- |
| Browser HTTP cache | Browser memory/disk | Shared devices, logout, persisted copies | `private`/`no-store`, login sessions, lifecycle |
| CDN/shared proxy | Edge nodes, multiple users | Cross-user/tenant leak, key confusion | `Cache-Control`, `Vary`, cache key, purge, edge auth |
| Caffeine JVM | Heap inside a single pod | Mutable data, heap dumps, per-pod staleness | Bounded cache, immutable DTOs, auth outside HIT, dump controls |
| Redis | Network service/cluster, replication | Credential misuse, key enumeration, stale data | ACLs, TLS, namespaces, TTL, encryption/backup access |
| Search/query cache | Page IDs, counts, facets | Membership/filter leakage, stale permissions | Scoping, revisions, invalidation |
| Logs/metrics/traces | Observability systems | Raw keys/PII/tokens outliving TTL | Redaction, limited labels, retention/access |
| Backups/snapshots | RDB/AOF/snapshots, filesystem | Data surviving after cache keys expire | Backup policy, retention, deletion procedures |

**Changing a TTL in Redis does not change browser/CDN TTLs**, and deleting a value from Redis does not automatically remove it from an earlier heap dump or backup.

## 9. Decision Framework Before Choosing a Provider

A caching policy should be reviewed along a sequence:

```mermaid
flowchart TD
    A[Proposed data/response to cache] --> B{Contains secret/token/OTP or disallowed data?}
    B -->|Yes| C[Do not use general performance cache; choose dedicated store or do not store]
    B -->|No| D[Classify fields + derived data + scope]
    D --> E{Can a more minimal projection be created?}
    E -->|Yes| F[Cache only the data-minimized projection]
    E -->|No| G[Evaluate raw value and risks]
    F --> H{Does auth/revocation/visibility depend on caller?}
    G --> H
    H -->|Yes| I[Run auth on every request; scope key or do not cache]
    H -->|No| J[Choose private/shared based on shareability]
    I --> J
    J --> K[TTL + sourceVersion + invalidation + deletion]
    K --> L[Security tests + operations + performance measurement]
    L --> M{Risk within policy and benefit large enough?}
    M -->|Yes| N[Monitored rollout]
    M -->|No| O[Do not cache or choose a more restricted tier]
```

This is a pedagogical workflow and **does not replace an organization's formal security/compliance approval process**.

### 9.1. One-Line Decision Sheet

Each proposal should take a structured form:

```text
DATA: ProductCard(tenantId, sku, publicTitle, publicPrice)
CLASSIFICATION: PUBLIC within tenant t1, non-personalized
PURPOSE: reduce DB queries for catalog
CONSUMERS: catalog reader service
CACHE: Redis L2 + Caffeine L1, HTTP CDN only if response is truly public
KEY: env + tenant + sku + projectionSchema
TTL: <= source freshness budget; event invalidate on price change
AUTH: run before cached query; separate edge rules
DELETION: invalidate ID and query group; purge CDN when needed
TEST: cross-tenant, price change, stale refill, key leak, Redis error
```

If you cannot fill in `CLASSIFICATION` or `AUTH`, there is not yet enough basis to enable caching.

## 10. Scope: Public, Tenant, User, Role, and Request

A key can be shared at different levels:

| Scope | Example | Condition |
| --- | --- | --- |
| Global-public | Logo, public documentation | Identical representation for everyone |
| Tenant | Category mapping within a tenant | All authorized callers in the tenant see the same content |
| Role/entitlement | Role-based report | Every caller with the same role/version genuinely sees the same view |
| User/account | User preferences | Cache key includes account scope; auth always runs |
| Session/request | Temporary per-session/token data | Usually unsuitable for shared performance cache; requires security state contract |

### 10.1. Tenant ID Is Necessary, Not Sufficient

Suppose tenant t1 has roles `ADMIN` and `MEMBER`. If the two roles see different fields, yet the key is only:

```text
profile:t1:customer-123
```

then a MEMBER user may receive a DTO produced by an earlier ADMIN read.

There are two approaches:

1. **Cache a safe common projection** for all callers already authorized to access the resource, then transform private fields per request outside the cache.
2. **Cache by full visibility/permission scope**, with revocation/versioning and permission checks on every call.

Approach 1 is usually simpler, but only works if the common projection genuinely exposes no high-role-only fields.

### 10.2. Scope Cannot Rely on Unauthenticated Client Input

Do not trust raw `tenantId`, `userId`, or `role` in query parameters as a permission decision. The security context/server-side policy must confirm the caller is permitted to act within that scope before building the cache key.

### 10.3. Cache Must Not Bypass API Authorization

Even when the Redis key has the right tenant, the request must still verify permission to access the resource. Never treat an existing key as "already authorized" for every requester.

## 11. Designing Cache Keys Without Exposing Private Information

Avoid keys like:

```text
profile:customer-email:person@example.test
session:Bearer-eyJ...
reset-token:raw-secret-value
medical:patient-national-id:...
```

Such strings can be stored in:

- Redis key enumeration/monitoring.
- APM traces/cache diagnostics.
- Debug logs/exception messages.
- Dashboards/exports.
- Heap snapshots.
- Operator shell history.

Instead:

```text
app:prod:profile:summary:k3:tenant-<opaqueId>:<opaqueResourceId>

or:

app:prod:profile:summary:k3:<keyed-digest>
```

### 11.1. Namespace and Schema

A sensible key should specify:

- App/environment.
- Domain/resource/projection.
- Key schema version.
- Verified scope (tenant/visibility).
- Logical resource ID or digest of a canonical query.

```text
catalog:prod:customer:card:k3:t-opaque123:c-opaque456
catalog:prod:search:restricted:k7:<hmac-of-canonical-query>
```

Do not let two applications read the same Redis db while assuming different structures/TTLs under a shared prefix.

### 11.2. Raw Identifiers and Opaque Identifiers

A random UUID reveals less than an email, yet it is still an **identifier** and can be personal data when linkable to an account. Using an opaque ID is not automatic anonymization; access controls and log exposure must still be assessed.

## 12. Plain Hashing Differs from HMAC and Encryption

Some systems compute:

```text
SHA-256(email)
```

and claim personal information is no longer present. That is false: emails/phone numbers can be **dictionary-attacked** if an attacker knows the guessable input space.

| Mechanism | What It Provides | What It Does Not Provide |
| --- | --- | --- |
| Unkeyed SHA-256 | Stable digest, shorter key | Does not hide guessable data from dictionary attacks |
| HMAC-SHA-256 with secret | Keyed digest, hard to guess without secret | Does not encrypt value; still allows correlation within systems holding the key |
| Authenticated encryption (AEAD) | Confidentiality and tamper detection if key is well protected | Does not solve auth, key scoping, or TTL/revocation by itself |
| Pseudonymization | Reduces direct linkage when mapping is protected | Not necessarily anonymization |
| Anonymization | Aims to prevent identifying individuals under an appropriate threat model | Hard to prove, especially for datasets subject to joins/inference |

### 12.1. When to Use HMAC for Keys?

HMAC fits when a logical key contains a sensitive identifier yet needs deterministic lookup:

```text
canonical identity: tenant + recordId + projectionVersion
digest = HMAC-SHA256(secret, canonical identity)
Redis key = prefix + digest
```

Notes:

- Manage the secret via a secret manager/KMS; **never hardcode it**.
- Rotate HMAC secrets using `keyVersion` and an appropriate migration/TTL plan.
- A keyed digest does not replace authorization: anyone who knows the key or has Redis ACL access can still read the value if allowed.
- Do not use a raw access token as a cache key even after HMAC unless there is a specialized reason; credentials still require separate lifecycle/revocation handling.
- Choose an unambiguous canonical representation; preserve tenant/role/resource semantics accurately.
- At high volume, HMAC incurs CPU cost; benchmark and use opaque IDs if policy already deems them sufficiently protective.

## 13. Java: Generating an HMAC Key from a Canonicalized Identity

A Java 17+ example using `javax.crypto.Mac`, receiving the secret key via dependency injection; no secret is hardcoded.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SensitiveCacheKeyFactory {
    private final byte[] hmacKey;
    private final String keyVersion;

    public SensitiveCacheKeyFactory(
            byte[] hmacKey, String keyVersion) {
        if (hmacKey == null || hmacKey.length < 32) {
            throw new IllegalArgumentException(
                    "require strong 256-bit HMAC secret");
        }
        this.hmacKey = hmacKey.clone();
        this.keyVersion = Objects.requireNonNull(keyVersion);
    }

    public String profileKey(String tenantId, String profileId) {
        String canonical = pack(tenantId)
                + pack(profileId)
                + pack("profile-summary-v3");

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));
            return "app:prod:profile:summary:" + keyVersion
                    + ":" + HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                    "HMAC unavailable", ex);
        }
    }

    // Length prefix avoids collisions from arbitrary delimiter concatenation.
    private static String pack(String value) {
        Objects.requireNonNull(value);
        return value.length() + ":" + value;
    }
}
```

This is an **illustrative pattern**, not a complete secrets solution. `hmacKey` has a heap lifetime, and the constructor must receive the key from a suitable secrets management mechanism. Java `String` has an immutable GC lifetime; if it holds sensitive data, consider limiting key material and memory exposure. Never print `canonical`, the secret, or the value in exceptions/debug logs.

### 13.1. Notes on Length-Prefixing and Canonicalization

`String.length()` counts UTF-16 code units, not UTF-8 bytes. In the example, both producer and consumer build the canonical string in **the same Java representation**, so there is no ambiguity if the contract is preserved. If multiple languages generate keys, define cross-language canonical bytes—such as length-prefixing by **UTF-8 byte count** or canonical CBOR/JSON with a fixed schema—and write golden tests.

### 13.2. When Rotating an HMAC Key

Changing the key version means old entries can no longer be looked up with the new key:

```text
k3:<old digest> -> TTL expires or is purged on schedule
k4:<new digest> -> new entries
```

Plan migration, cleanup, hit-rate metrics, and access control for the old key; do not automatically dual-read from an invalidated secret scope.

## 14. Data Minimization: Cache a Projection Instead of the Whole Entity

A scenario:

```text
CustomerEntity:
  id, name, email, passwordHash, resetToken,
  billingAddress, creditLimit, internalNotes

ProductReviewList needs:
  displayName + avatarPublicUrl
```

Instead of caching the full `CustomerEntity`:

```java
public record PublicReviewerCard(
        String opaqueUserId,
        String displayName,
        String avatarPublicUrl,
        long sourceVersion) {}
```

Verify whether `displayName` and `avatarPublicUrl` are genuinely allowed to be public under consent/product policy. A profile marked as a "private account" may disallow public reuse even if the fields look harmless.

### 14.1. Immutable DTOs Prevent Leaks via Mutable References

When Caffeine holds Java object references directly:

```text
Request A retrieves CachedCustomerSummary and mutates a field on the object
Request B HITs the same object -> may see modified data
```

Use immutable records/copy-on-write and collection copies when needed. A `record` only makes field references final; **it does not make a mutable `List` inside it immutable**—use `List.copyOf` and immutable nested DTOs.

### 14.2. Do Not Cache JPA Managed Entities Indiscriminately

A JPA entity can carry lazy-loading proxies, a persistence context, dirty tracking, an object graph containing sensitive fields, and transaction lifecycle ties. Shared Redis values should be **explicit-schema read DTOs**, not managed entities casually serialized via Java native serialization.

## 15. Do Not Cache Credentials, OTPs, and Secrets in General Read Caches

The following values require extreme caution:

- Raw passwords, recovery passwords, password reset tokens.
- Access tokens, refresh tokens, OAuth authorization codes.
- OTPs / one-time verification codes.
- API keys/private keys, signing keys, HMAC/JWT secrets.
- Session bearer secrets and cookie session identifiers.
- Database credentials and connection strings containing passwords.

### 15.1. Why a "30-Second TTL" Is Still Not Enough

A secret living for 30 seconds in Redis can:

- Enter Redis AOF/RDB, replicas, or backups.
- Be read during that TTL window by an overly privileged service/operator.
- Appear in exceptions/traces/key logs.
- Remain in a heap dump or snapshot even after the entry expires.
- Be recreated from other write paths.

TTL narrows the window, **but does not eliminate copies outside the keyspace**.

### 15.2. Session Stores Are a Different Problem

A system may need session state in Redis. If so:

- Define Redis as a **security/session store with its own contract**, not a best-effort cache that can be evicted arbitrarily.
- Store the minimum needed; consider storing only a session identifier digest/metadata if the design allows.
- TTL, logout/invalidation, and revocation must be reliable per security requirements.
- Redis ACL/network/TLS/encryption/backup/lifecycle must be reviewed.
- Do not treat a session token still present in cache as proof the session is valid if the security authority has revoked it.

**Redis session storage is not unconditionally forbidden**, but avoid putting raw credentials into generic `@Cacheable` methods merely to raise hit rates.

## 16. Do Not Let `@Cacheable` Bypass Authorization

A common mistake:

```java
// ANTI-PATTERN: authorization lives inside the @Cacheable method.
@Cacheable(
    cacheNames = "customerProfiles",
    key = "#p0"
)
public CustomerProfileView getProfile(
        String customerId, Principal caller) {
    authorization.assertCanRead(caller, customerId);
    return repository.loadProfile(customerId);
}
```

When `customerId` has an entry, Spring Cache can return a HIT **without executing the method body**. The permission check is skipped; the key also lacks tenant and visibility scope.

### 16.1. A Safer Boundary

```java
@Service
public class CustomerProfileUseCase {
    private final AuthorizationService authorization;
    private final CachedProfileReader cachedReader;

    public CustomerProfileUseCase(
            AuthorizationService authorization,
            CachedProfileReader cachedReader) {
        this.authorization = authorization;
        this.cachedReader = cachedReader;
    }

    public ProfileSummary view(
            Principal caller, String tenantId, String profileId) {
        authorization.assertCanRead(
                caller, tenantId, profileId);
        return cachedReader.readSafeSummary(
                tenantId, profileId);
    }
}
```

```java
@Service
public class CachedProfileReader {
    private final ProfileRepository repository;

    public CachedProfileReader(ProfileRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "safeProfileSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProfileSummary readSafeSummary(
            String tenantId, String profileId) {
        return repository.loadSafeSummary(
                tenantId, profileId);
    }
}
```

The types `AuthorizationService`, `ProfileRepository`, and `ProfileSummary` are illustrative application components. The delimiter-concatenated key above is only suitable when `tenantId/profileId` are validated opaque IDs from an alphabet without the delimiter; production should use a typed key factory.

### 16.2. When This Design Is Still Not Enough

If `ProfileSummary` has a field visible to ADMIN but not to MEMBER, yet the key only includes tenant/profile:

- `assertCanRead` may only check permission to view the profile, **not permission to view every field**.
- You need a common DTO safe for all authorized callers, or per-permission field transformation outside the cache.
- If caching per role/per user, the key must include visibility/entitlement scope, with versioning and revocation.
- Never cache an "ADMIN view" and return it to a MEMBER after a minimal permission check.

### 16.3. Spring Proxies and Self-Invocation

In standard proxy mode, an internal `this.cachedMethod()` call can bypass `@Cacheable`. This can make performance differ from expectations; worse, it is dangerous if security and cache annotations are miscombined. Test call paths through real Spring-managed beans and the security filter chain.

**Do not treat the presence of an annotation as proof that authorization or side effects execute properly.**

## 17. Caching Authorization Decisions: Risks After Revocation

Suppose:

```text
T0 User A is authorized to read document D.
T0 Cache permission(A,D) = ALLOW, TTL=10m.
T+10s Admin revokes A's permission.
T+20s A requests to read D.
```

If the application uses the cached `ALLOW` without invalidation or version checks, A can keep reading despite revoked access.

### 17.1. Classify Permission Decisions as Integrity-Sensitive Data

An `ALLOW/DENY` value may be tiny in bytes yet have high impact on correctness. Being a boolean does not make a value low-sensitivity.

Policy must consider:

- Where is the permission authority?
- How quickly must a revocation take effect?
- Can ALLOW values be cached by principal/resource/action/tenant?
- How do permission graphs, ownership, and role versions change?
- Are revocation events durable, idempotent, and fast enough?
- If the authorization backend times out, should it fail-open or fail-closed based on risk?

### 17.2. Options

1. **Do not cache ALLOW** for high-risk actions or those requiring immediate revocation.
2. Very short cache with an SLA accepting eventual consistency, if product/legal policy permits.
3. Cache keyed by `permissionEpoch`/`policyVersion`, with authoritative validation.
4. Use versioned signed capabilities with clear expiration and revocation semantics where the architecture fits.
5. Separate per-request policy checks from cached content data.

**TTL does not equal revocation assurance**: a 30-second TTL still leaves a 30-second window if there is no invalidation event.

## 18. Tenant Isolation and User Isolation in Redis

A shared Redis holds data for many services and pods. A flawed key:

```text
customer:123 -> ProfileSummary(tenant=t1)
```

can be read in a tenant t2 request if customer IDs are unique only within a tenant.

A key needs at least:

```text
env + domain + projection + tenantScope + entityId + schemaVersion
```

When a value holds tenant data, verify identity inside the payload:

```java
public record CachedProfileEnvelope(
        int schemaVersion,
        String tenantId,
        String profileId,
        long sourceVersion,
        long validUntilEpochMillis,
        ProfileSummary value) {}
```

On reading from Redis:

```text
requestedTenant == envelope.tenantId
requestedProfile == envelope.profileId
schemaVersion is supported
now < validUntil
permission check passed for this caller
```

**Do not treat the key and Redis GET as an authorization layer.** Value validation helps guard against cache pollution/misrouting, but does not replace policy checks.

### 18.1. Namespace Is Not an ACL

A Redis prefix `tenant-t1:*` organizes keys, but a Redis credential with keyspace-wide access can still read tenant t2. Redis ACLs can constrain key patterns/commands per user, yet multi-tenant deployments must evaluate:

- Should a shared app credential be allowed to read all tenants under service authority?
- Are separate Redis instances/logical isolation needed for different tenants or risk classes?
- Do key pattern policies cover aliases, Lua scripts, transactions, and scans?
- Are credential rotation and revocation managed?
- Does the service account have least privilege?

Never claim "adding tenant to the key achieves infrastructure isolation".

## 19. HTTP Cache: `no-store`, `no-cache`, `private`, and `public`

An HTTP response can be stored in a browser, proxy, or CDN even if the application never uses Redis.

| Response Directive | May Caches Store It? | Scope / Conditions |
| --- | --- | --- |
| `no-store` | HTTP caches must not store per standard semantics | Appropriate when policy forbids storing HTTP responses |
| `no-cache` | May store | Must successfully revalidate with origin before reuse |
| `private` | Private/browser caches may store | Shared caches like CDNs must not store the response |
| `public` | Allows shared caching if other rules permit | Does not mean every caller is authorized to view it |
| `max-age=N` | Specifies freshness lifetime | Does not prevent storage; stale windows must be evaluated |
| `s-maxage=N` | Freshness specifically for shared caches | Needs review if responses involve Authorization |
| `ETag`/`Last-Modified` | Validators | Supports `304`, does not forbid storage |
| `Vary` | Distinguishes request variants | Does not replace authorization |

**Critical mistake:** using `Cache-Control: no-cache` thinking it prevents storing health data. In reality, caches may store the body and only require revalidation. If policy forbids HTTP storage, use `no-store`.

### 19.1. `private` Does Not Mean "Not Stored in the Browser"

`Cache-Control: private, max-age=60` lets the browser retain the response within the freshness window. If a user logs out or uses a shared device, review browser/session behavior and storage policy. For responses with secrets or sensitive data that must not be persisted, `private` is not enough.

### 19.2. `public` Does Not Mean "No Authorization Needed"

An API requiring login that returns the same data to authorized users may still need **edge auth/quota enforcement** before serving a CDN HIT. If a CDN sits in front of the authorization gateway and serves cached responses without checking entitlements, policy can be bypassed.

### 19.3. Authorization and Set-Cookie Are Not Simple Guarantees

HTTP shared caches have special rules for requests containing `Authorization`; response directives such as `public`/`s-maxage` can enable shared caching under certain conditions. Nor should `Set-Cookie` be treated as a "standard shield" forcing every CDN not to cache.

**Do not enable `public` on private responses and expect the CDN to guess correctly.** You must design keys, cache bypass, header forwarding, edge auth, and test thoroughly.

## 20. Spring MVC: Policies for Sensitive APIs

Example of an API returning private billing information:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.security.Principal;

@RestController
public class BillingController {
    private final BillingService service;

    public BillingController(BillingService service) {
        this.service = service;
    }

    @GetMapping("/me/billing")
    public ResponseEntity<BillingView> read(Principal caller) {
        BillingView view = service.loadAuthorized(caller);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
```

`BillingService` is an illustrative business service that **must perform real permission checks**. Intended response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

`no-store` governs HTTP caches; it does not automatically erase records in:

- Backend Redis/Caffeine.
- Server logs or APM traces.
- Browser runtime/current page.
- Service worker storage depending on how the app stores data itself.
- Backups, snapshots, and copies outside the HTTP cache.

### 20.1. When Policy Allows Browser Private Storage

```java
@GetMapping("/me/preferences")
public ResponseEntity<PreferencesView> preferences(
        Principal caller) {
    PreferencesView view = service.preferencesFor(caller);
    return ResponseEntity.ok()
            .cacheControl(
                    CacheControl.maxAge(
                            java.time.Duration.ofSeconds(30))
                            .cachePrivate())
            .body(view);
}
```

Condition: the data is genuinely permitted in a private browser cache for that duration, contains no secrets, and matches logout/revocation policy.

### 20.2. Test on the Final Wire Response

Spring Security filters, reverse proxies, and CDNs may add or override headers. Verify **the final response reaching the client**, not just a unit test invoking the controller method.

## 21. `Vary` and Shared Cache Keys: Avoiding Variant Mixing

Suppose a public catalog returns different prices by `currency`:

```http
GET /catalog?currency=VND
GET /catalog?currency=USD
```

If the CDN cache key only includes the path and drops the currency query parameter, users can receive wrong prices. For language via headers:

```http
Vary: Accept-Language
```

helps HTTP caches distinguish variants. However, for per-user/per-role responses, `Vary: Authorization` or `Vary: Cookie` **is not a universal authorization solution**; CDN policies vary, cardinality explodes, and permission scoping remains complex.

### 21.1. Short Case Study

```text
GET /me/orders
User A -> 200, Cache-Control: public, max-age=600
CDN key = path only
User B -> GET /me/orders
CDN HIT -> A's body
```

Required actions:

1. Disable shared caching on private endpoints with appropriate `private`/`no-store` and CDN bypass.
2. Check whether edge configuration overrides origin headers.
3. Purge wrongly stored objects, not just fix future responses.
4. Investigate the leak and handle it as a security incident.
5. Test with two accounts on the same CDN route and with a warm cache.

## 22. Local Caffeine: Fast, but Data Still Lives in the Heap

Caffeine is an in-JVM cache: very fast on a HIT, yet operators and debugging tools can access the heap if they have machine/process privileges.

### 22.1. Risks to Account For

- Heap dumps/OOM dumps may contain cached PII.
- Debuggers/profilers can inspect objects.
- `toString()` logs on records may print every field.
- Mutable values can be altered via shared references.
- A pod may have lost access to a tenant while L1 still holds old entries.
- GC/memory pressure can retain too many copies across pods.
- Crash dumps and artifacts have different retention than Redis TTLs.

### 22.2. Mitigating Risks

- Prefer minimal, immutable DTOs.
- Set `maximumSize` or `maximumWeight` with clear budgets; use short TTLs per policy.
- Do not put raw tokens/secrets into keys or values.
- Protect permissions for creating/reading heap dumps, storage locations, and retention.
- Do not print payloads in default diagnostics.
- Propagate invalidation/`sourceVersion` when permissions or visibility change.
- Test L1 HITs after logout/revocation and across multiple pods.

**Per-pod Caffeine does not synchronize automatically**; updating Redis does not delete an entry on Pod B without an explicit protocol.

## 23. Redis: Secure Access, Connections, and Storage

A shared Redis cache can hold data for multiple tenants. Layers of control to evaluate:

| Layer | Practical Question |
| --- | --- |
| Network | Is Redis on a private network with firewall/segmentation and closed to public access? |
| TLS | Are app-to-Redis connections protected per policy? |
| Authentication | How are service account credentials provisioned, rotated, and revoked? |
| ACL | Are commands and key patterns minimal as needed? |
| Namespaces | Do key prefixes properly separate env/domain/schema/tenant? |
| Value handling | Safe codecs, fixed DTO schemas, no arbitrary native object deserialization? |
| Memory | Are `maxmemory`/eviction policies suitable for the data classes and control state? |
| Replication/persistence | Do RDB/AOF/replicas contain copies of sensitive data? |
| Backups | Encryption, access, retention, and deletion protocols? |
| Observability | Could Redis `MONITOR`/`SCAN`/debug logs expose keys/values? |
| Operations | Least privilege and auditing of administrative commands? |
| Incident | If credentials or keyspace leak, how do you revoke/purge/rotate? |

### 23.1. TLS and Encryption at Rest Do Not Solve Application Authorization

A TLS connection protects data in transit, yet an application service with broad Redis credentials can still read the wrong tenant. Encryption at rest protects media/backups per configuration, yet the Redis process or an authorized client can still decrypt to serve reads.

**Transport security, storage security, and authorization are three complementary controls—not substitutes for one another.**

### 23.2. Redis Eviction Can Affect Correctness

If a key holds a **permission epoch or monotonic generation** to block stale values and gets evicted, a reader could mistake an older epoch for current. Control state critical to correctness should not be treated as an arbitrarily droppable cache entry; use durable authority or safe "unknown ⇒ bypass/rebuild" semantics.

### 23.3. Do Not Use Redis Database Index as a Security Boundary

Choosing different Redis logical databases 0/1 does not inherently guarantee service A cannot access service B's data. Proper ACLs, credentials, network/instance isolation, and auditing are required.

## 24. Payload Encryption: When to Use It and Its Limits

For CONFIDENTIAL data permitted in Redis where backend/storage access carries high risk, consider **application-level authenticated encryption** based on the threat model.

Conceptual payload envelope:

```json
{
  "schemaVersion": 3,
  "cryptoKeyVersion": "v7",
  "nonce": "<random unique nonce encoded>",
  "ciphertext": "<AEAD encrypted bytes>",
  "expiresAt": "2026-12-05T03:05:00Z"
}
```

### 24.1. Non-Negotiable Requirements

- Use standard AEAD algorithms such as AES-GCM via trusted libraries; never reuse a nonce under the same key per algorithm requirements.
- Keys come from KMS/secret manager; rotate and audit them.
- Authenticate associated data where appropriate: tenant, projection/schema, key identity/version.
- Do not log plaintext, ciphertext alongside overly sensitive metadata, or key material.
- Do not deserialize untrusted payloads before verifying cryptography/types.
- Plan for key rotation and key loss; if keys are lost, a true cache must be able to rebuild from the source.
- Measure CPU, byte overhead, key retrieval, and p95/p99 before enabling.
- Do not treat encryption as an excuse to skip permission checks, tenant-scoped keys, or TTLs.

### 24.2. Encryption Does Not Make Data "Allowed to Cache"

If policy forbids storing raw tokens or sensitive records in a performance cache, encrypting them does not make it compliant. Encryption is an **additional control for data already permitted to be stored**.

### 24.3. When to Separate Redis Instances?

When data groups have:

- Significantly different risk tiers.
- Different security admin teams or data residency/backup requirements.
- Different ACL/rotation/monitoring needs.
- Too large a blast radius on a shared instance.
- Control state that must not be evicted by unrelated high-cardinality workloads.

Separate instances increase operational cost, yet may be a necessary isolation measure. Not every tenant needs a dedicated instance; decide based on threat model and scale.

## 25. TTL, Expiry, and Retention Are Three Different Concepts

- **TTL/freshness:** how long a response/value is allowed to be reused.
- **Eviction:** the cache actively dropping entries to reclaim capacity, possibly before TTL.
- **Deletion/retention:** data and copies must be erased or expire according to business/legal requirements.

A Redis key with `EX 60` does not guarantee every byte has vanished from RAM, dumps, replicas, and backups at T+60s. Nor does `no-store` delete HTTP cached objects stored **before** the policy changed.

### 25.1. Lifecycle of a Sensitive Value

```text
CREATE in source
  -> classify and cache minimal projection
  -> READ while authorized + fresh
  -> UPDATE (sourceVersion grows)
  -> INVALIDATE old cache copies
  -> REVOKE right / DELETE record
  -> PURGE relevant keys/edge
  -> retention/backup deletion lifecycle
  -> audit completion
```

### 25.2. Hard Freshness Deadline

Suppose Redis L2 holds a snapshot valid until T+60. Pod B reads it at T+55 and copies it into Caffeine with a fresh 60-second TTL: it could hold the value until T+115, **exceeding the source deadline**.

```text
remainingHardTtl = max(0, validUntil - now)

l1Ttl = min(localMaxTtl, remainingHardTtl)
```

For sensitive data, check `validUntil` on every read or use reliable per-entry expiry instead of relying solely on `expireAfterAccess` to extend lifetime indefinitely.

### 25.3. Permission Revocation Overrides TTL

If a user is revoked at T+10s and policy demands immediate revocation, `TTL=30s` is still too long. Use authoritative permission checks, revocation epochs, or a consistency protocol meeting the SLA.

## 26. Data Deletion and Copies: Defining a Clear "Purge Scope"

An event:

```json
{
  "eventType": "CustomerDataDeleted",
  "tenantId": "t1",
  "subjectId": "opaque-customer-123",
  "sourceVersion": 94,
  "committedAt": "2026-12-05T03:00:00Z"
}
```

may affect these copies:

- Identity cache by customer ID in Redis.
- Caffeine L1 across multiple pods.
- Query results/list memberships containing the customer ID.
- Stale public HTTP CDN responses, if any existed earlier.
- Browser caches under previous policies.
- Backups, snapshots, and logs per retention procedures.

### 26.1. Why Deleting One Key Is Not Enough

```text
DEL customer:t1:123
```

affects only one Redis key. Search page caches may still contain ID 123; Caffeine on Pod C may still hold the DTO; backups still retain old versions; a loader started before deletion may **rewrite the entry**.

The design must include:

- Post-commit events with retry/ack/lag monitoring.
- Scope inventory: identity keys, dependent queries, public edges.
- `sourceVersion`/generation/tombstone if needed to prevent stale resurrection.
- Data deletion mechanisms outside active caches per policy.
- Audit evidence that relevant systems processed the request within SLA.

### 26.2. Transactional Outbox

If the DB commits a deletion and the process crashes before publishing the event, cache deletion can be missed. A common pattern is writing an **outbox record in the same DB transaction**, then having a dispatcher emit the event after commit with idempotent consumers/retries.

Outbox reduces event-loss risk **but does not turn DB + Redis/CDN into an ACID transaction**; an eventual consistency window remains. If deletion/revocation must take effect before any further reads, an authoritative read barrier may be required.

## 27. Negative Caching and "Non-Existence" Information

Suppose the source returns:

```text
FOUND
NOT_FOUND
FORBIDDEN
TIMEOUT
```

Each outcome has a distinct meaning:

| Outcome | Cacheable? | Risk |
| --- | --- | --- |
| FOUND | Per policy, scope, and TTL | Staleness, data leak |
| NOT_FOUND | May negative-cache with short TTL | Stale after CREATE, existence inference |
| FORBIDDEN | Do not store as a global NOT_FOUND | Permissions differ by caller |
| TIMEOUT/ERROR | Do not cache as a confirmed source result | Masks outages, returns wrong results |
| STALE | Do not treat as a fresh hit | Exceeds deadline/revocation |
| OVERLOADED | Do not turn into an EMPTY result | Infrastructure error mistaken for valid data |

### 27.1. Negative Caches Can Expose Private Resources

A system with different latencies between `NOT_FOUND` and `FORBIDDEN` can allow an attacker to infer resource existence via timing or response shape, even when HTTP status codes are intentionally unified.

Mitigations depending on threat model:

- Perform authorization checks before data lookup where the contract allows.
- Do not share negative caches between principals with different scopes.
- Rate-limit enumeration and log security events appropriately.
- Make response semantics and timing less revealing where required.
- Avoid putting raw sensitive IDs into `NOT_FOUND` keys.

**Do not solve timing channels by promising "all responses will have identical latency"**; that is a hard problem requiring empirical evaluation and multi-layered controls.

## 28. Query-Result Caches: Permissions Also Change Membership

A query:

```text
GET /documents?team=finance&sort=updated_desc&page=0
```

returns IDs:

```json
{
  "ids": ["doc-A", "doc-B", "doc-C"],
  "total": 24
}
```

If user A can see 24 documents while user B can see only 8, keying the cache solely by `team=finance` is wrong, even when **document bodies are not cached**.

### 28.1. Scope Must Cover Permission Filters

Query identity may depend on:

- Tenant, team, and resource ownership.
- Principal/role/permission graph version.
- Policy version/entitlement epoch.
- Filter/sort/page/cursor.
- Locale, query schema, and index revision.
- Time-dependent visibility and sharing configuration.

### 28.2. Separating "Shared Candidates" and "Authorized Results"

One approach:

```text
Shared index cache:
  public-in-tenant candidate IDs (excluding private membership)
      |
Per-request authorization filter
      |
Authorized response
```

However, verify:

- Does the candidate list itself leak the existence of restricted documents?
- After filtering, are `totalCount`/facets/pages accurate?
- Does pagination end up short of items after filtering?
- Authorization filtering must run before the response and must not be skipped by a cache interceptor.
- If exact permission-aware paging/counts are required, filter inside the authoritative query/index rather than patching pages afterward.

**Never use a shared query ID cache assuming every user has the same membership.**

## 29. Stampede Prevention Must Not Weaken Security

Single-flight, distributed locks, and refresh-ahead reduce origin load. However:

- Coalescing two requests on the same key is safe only if they **are allowed to share the result**.
- "Serve stale" fallbacks are valid only while the value remains within security/freshness grace windows.
- A Redis timeout is never a reason to skip authorization.
- Reading from a lagging replica can return a revoked permission state.
- An older-version loader finishing after a write can resurrect deleted data.

### 29.1. Illustrative Race

```mermaid
sequenceDiagram
    participant A as Loader A
    participant S as Source
    participant W as Writer / revoke
    participant C as Cache
    A->>S: Read authorized snapshot v41
    S-->>A: v41
    Note over A: Loader processes slowly
    W->>S: Commit revoke/data v42
    W->>C: Evict or publish v42
    A->>C: Late Put v41 completes
    Note over C: With unconditional put, v41 can resurrect
```

Use conditional publish/generation/tombstone when the consistency contract cannot tolerate version regression. **Bulkheads, TTLs, and encryption do not prevent stale refills on their own.**

### 29.2. Protect the Origin During Outages

When Redis fails, unbounded fail-open "cache error → DB" can crash the database. Use origin bulkheads/concurrency limits, bounded queues, timeouts, circuit breakers, and retry budgets. When permissions or freshness cannot be confirmed, choose **fail-safe behavior per domain policy**, not unconditional serving of cached private data.

## 30. Logging, Tracing, and Metrics: Do Not Create Another PII Cache

Unsafe log examples:

```text
DEBUG Redis GET profile:email:person@example.test
ERROR Unable to deserialize {"resetToken":"...", "phone":"..."}
TRACE cache.miss key=session:Bearer <token>
```

Even when a Redis key lives only 30 seconds, logs can persist for weeks.

### 30.1. Safer Instrumentation

```text
cache_name = "safeProfileSummary"
cache_tier = "redis_l2"
outcome = "MISS"
classification = "CONFIDENTIAL"
query_class = "profile_by_id"
tenant_class = "enterprise"
duration_ms = 4.2
```

These are **suggested labels**; they are not emitted automatically by Micrometer/Spring Cache.

- Never use `rawCacheKey`, email, token, customer ID, or HMAC digest as ultra-high-cardinality metric labels.
- For correlation, use an opaque request ID/trace ID managed with appropriate retention and access.
- Redact exception messages and serialized values; never log payloads by default.
- Trace attributes may be sent to third parties; review data processing agreements.
- Restrict log access and retention according to data classification.
- A key digest can still act as an indirect identifier; do not assume "safe to log because it is hashed".

### 30.2. Metrics to Measure

| Group | Metric/Check |
| --- | --- |
| Cache tiers | Separate L1/L2/CDN HIT, MISS, STALE, ERROR |
| Correctness | SourceVersion regressions, stale served, invalidation lag |
| Security | Cross-tenant/cross-user denial tests, cache policy violations |
| Data lifecycle | Delete/purge pending, event retry/lag, backup retention progress |
| Access | Redis ACL denials, unusual key scan/read patterns |
| Performance | Origin QPS, cache latency p95/p99, heap/GC, Redis memory |
| Privacy | Log redaction findings, PII field inventory drift |
| Capacity | Evictions, payload bytes, query key cardinality |

Do not include granular principal/tenant IDs in metrics just for "better observability"; detail must balance privacy and cardinality.

## 31. Spring/Redis: Reading and Writing Fixed DTOs with Scope Checks

Example using `StringRedisTemplate` with a fixed-DTO codec; the goal is to emphasize **caching only safe projections** and **checking the value on HIT**. All application-dependent types are explicitly defined in the example.

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class SafeProfileCache {
    private final StringRedisTemplate redis;
    private final ProfileCodec codec;
    private final SensitiveCacheKeyFactory keys;

    public SafeProfileCache(
            StringRedisTemplate redis,
            ProfileCodec codec,
            SensitiveCacheKeyFactory keys) {
        this.redis = redis;
        this.codec = codec;
        this.keys = keys;
    }

    public ProfileSummary find(
            String tenantId, String profileId, long nowMillis) {

        String key = keys.profileKey(tenantId, profileId);
        String serialized = redis.opsForValue().get(key);
        if (serialized == null) {
            return null; // MISS, not NOT_FOUND.
        }

        ProfileEnvelope value = codec.decode(serialized);
        if (value.schemaVersion() != 3
                || !tenantId.equals(value.tenantId())
                || !profileId.equals(value.profileId())
                || nowMillis >= value.validUntilEpochMillis()) {
            // Do not reuse wrong identity/version/deadline.
            // Controlled async eviction if appropriate.
            return null;
        }
        return value.summary();
    }

    public void put(
            String tenantId, String profileId,
            ProfileEnvelope value, Duration ttl) {

        if (!tenantId.equals(value.tenantId())
                || !profileId.equals(value.profileId())
                || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("invalid cache value");
        }
        String key = keys.profileKey(tenantId, profileId);
        redis.opsForValue().set(key, codec.encode(value), ttl);
    }

    public record ProfileEnvelope(
            int schemaVersion,
            String tenantId,
            String profileId,
            long sourceVersion,
            long validUntilEpochMillis,
            ProfileSummary summary) {}

    public record ProfileSummary(
            String publicDisplayName,
            String publicAvatarUrl) {}

    public interface ProfileCodec {
        ProfileEnvelope decode(String json);
        String encode(ProfileEnvelope value);
    }
}
```

### 31.1. What This Example Does Not Yet Do

- `ProfileCodec` must be implemented with a **fixed-schema** serializer, not arbitrary polymorphic deserialization.
- `find` **does not authorize the caller**; authorization is mandatory in the use case before calling it.
- `put` does not check `validUntilEpochMillis - now`; production must use **remaining hard TTL** and never cache already-expired values.
- `put` does not prevent a **stale writer v41 overwriting v42**; conditional compare-and-publish/epoch is needed.
- Redis exceptions must distinguish ERROR from MISS; do not catch and silently return `null`.
- Distributed invalidation, Caffeine L1, and CDN purging are omitted.
- `ProfileSummary` is only an example when both fields are safely shareable within the scope; if displayName/avatar are not public within the tenant, change the projection/key/policy.

### 31.2. Why Not Use `@Cacheable` for the Entire Policy

Annotations are convenient for simple reads, but when you need per-request auth, HMAC keys, schema validation, encryption, `sourceVersion` gating, and multi-tier TTLs, an **explicit cache adapter** is easier to inspect and test. Spring Cache can still be used inside an adapter when the contract is simple enough.

## 32. Testing: Verify Security on Cache HIT, Not Just MISS

A minimum test suite:

| Scenario | PASS Criterion |
| --- | --- |
| Authorized User A, cache MISS | Returns correct scoped safe DTO |
| Unauthorized User B, cache warmed by A | B is DENIED, sees no cached value |
| Tenants t1/t2 with same profile ID | No key collision/no cross-tenant return |
| ADMIN/MEMBER differing field visibility | Privileged DTO is not shared |
| Logout/permission revocation | No unauthorized access from old HIT |
| Access token rotated | No raw token in keys/values/logs |
| Redis cache keys enumerated | Contain no email/phone/national ID/secrets |
| Redis value decodes with wrong schema/tenant | Rejected, data not returned |
| Redis timeout | ERROR distinct from MISS; no bad fallback cached |
| DB returns NOT_FOUND | Scoped negative marker, short TTL if policy allows |
| DB returns FORBIDDEN | Not turned into global NOT_FOUND or existence leak |
| Source UPDATE v42, late loader v41 | Stale sensitive snapshot not resurrected |
| Data deletion | Redis/L1/dependent queries/edges purged per scope |
| CDN public key path collision | No mixing of currencies/locales/users |
| HTTP private billing | Final response has `no-store` |
| HTTP private profile with TTL | CDN does not cache; logout/risk policy met |
| Caffeine heap dump operational test | No accidental storage of raw credentials |
| Backup/retention policy review | Backup copies have controlled access/lifecycle |
| Rolling deploy schema change | No wrong type deserialization or new-field leak |
| Pod B Caffeine L1 stale | Does not exceed hard freshness/revocation SLA |

### 32.1. Practical Two-Account Testing

1. Use **test accounts A and B** across two tenants or two roles.
2. Warm the cache with an authorized request from A.
3. Send a request from unauthorized B with the same resource ID.
4. Assert the response contains no A-only fields.
5. Change A's permissions; request again while the cache still HITs.
6. Test both direct origin routes and routes through the CDN/reverse proxy.
7. Test Redis unavailable and warm/cold L1.
8. Verify logs/traces contain no raw IDs/tokens/PII.
9. Verify deletion/invalidation per data lifecycle requirements.

### 32.2. MockMvc Test for `no-store`

Skeleton integration test with an appropriate Spring Security context:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.http.HttpHeaders;

@Test
void billingIsNotHttpCacheable() throws Exception {
    mockMvc.perform(get("/me/billing")
            .principal(() -> "test-user"))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")));
}
```

`mockMvc` and service/security fixtures must be created/injected in the test. This checks a single controller path; **wire tests through the gateway/CDN** and a review of security filters are also needed because intermediaries may alter headers.

### 32.3. Do Not Test with Real Sensitive Data

Use synthetic test records and fake tokens. Never put real health or banking records into CI logs or artifacts to prove the system is "secure".

## 33. Security Review Process Before Enabling Caching

A proposal should be reviewed as a concise document covering:

### 33.1. Data Inventory

```text
Name: CustomerProfileSafeSummary
Purpose: DISPLAY WITHIN TENANT
Source authority: Customer DB
Fields cached: opaqueUserId, displayName
Excluded: email, phone, passwordHash, resetToken, address
Classification: INTERNAL / CONFIDENTIAL per policy
Visibility: scoped tenant + resource authorization
```

### 33.2. Data Flow and Access

```text
Entry points:   REST API / service method
Readers:        catalog-query-service
Writers:        event-driven refresh after commit
Cache tiers:    Caffeine L1 + Redis L2
HTTP policy:    private/no-store depending on response
Secrets:        none in cache value or key
Redis access:   service ACL + TLS
Logs:           no raw keys/payloads
```

### 33.3. Lifecycle and Safety Gates

```text
Key:         versioned, canonical, tenant-scoped
Value:       fixed-schema immutable DTO
TTL:         within freshness/retention budget
Invalidation: update, revoke, delete, permission change
Failure:     Redis ERROR != MISS; auth must run
Deletion:    Redis/L1/query/edge + backup lifecycle
Testing:     cross-tenant, auth-hit, revoke, stale refill
Metrics:     stale served, invalidation lag, access violations
Rollback:    disable cache, read authoritative source
```

Only once risks and controls are proven should hit rate, memory, or longer TTLs be optimized.

## 34. Incident Response When Sensitive Data Has Been Wrongly Cached

Example: `/me/orders` accidentally sends `public, max-age=600` and the CDN caches User A's response.

Response steps within organizational capabilities:

1. **Stop further spread:** disable shared caching for the route and fix origin/edge policy.
2. **Purge bad cache:** affected CDN keys/PoPs and relevant server cache keys.
3. **Collect evidence safely:** start time, paths, cache headers, affected user/tenant scope, edge logs (avoid copying extra sensitive data into tickets).
4. **Find root cause:** key missing user/tenant, `public` header, authorization bypass, or middleware override?
5. **Review credentials:** if tokens/secrets leaked, revoke/rotate per incident procedure.
6. **Assess copies outside active caches:** backups/logs/browser copies do not vanish just because the CDN was purged.
7. **Notify/escalate** per security/privacy procedures and applicable requirements; do not guess legal obligations on your own.
8. **Add regression tests and monitoring** to prevent recurrence.
9. **Maintain an audit trail**, avoiding PII payloads in widely shared reports.
10. **Evaluate rollback and containment** to minimize downtime without serving wrong private responses.

**Sending a new header does not retroactively delete objects already stored by shared caches.** When a real leak occurs, it is a security incident, not merely a "TTL too high" bug.

## 35. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Redis is internal so we can cache any PII" | An internal network does not replace auth, ACLs, retention, or data minimization |
| "Hashing email provides full anonymization" | Guessable data is vulnerable to dictionary attacks and linkability |
| "An HMAC key means no authorization is needed" | HMAC prevents key guessing; it does not grant permissions |
| "Encrypting Redis values makes data allowed to cache" | Storage permissions and policy must still be evaluated |
| "`private` means the browser won't store it" | Private HTTP caches are allowed to store it |
| "`no-cache` means do not store" | It may store, but must revalidate |
| "`no-store` deletes all old copies" | It does not retroactively erase CDNs/browsers/backups |
| "`public` means logged-in user" | Public caching can bypass edge authorization if misconfigured |
| "`Set-Cookie` definitely stops CDNs from caching" | Cannot be relied upon as a guarantee across all providers |
| "Tenant in the URL is enough to isolate cache" | Tenant must be authorized, key must match, and data must be properly scoped |
| "Cache key has tenant so anyone in the tenant can view it" | Role/resource-level permissions can still differ |
| "`@Cacheable` keeps the auth check inside the method" | A HIT can skip the method body |
| "Permission ALLOW is just a boolean, so long TTL is fine" | Stale ALLOW after revocation has severe consequences |
| "`NOT_FOUND` and `FORBIDDEN` can share a negative key" | Can leak existence or return the wrong scope |
| "Redis TTL is the backup retention limit" | Backups/logs/snapshots have separate lifecycles |
| "`DEL key` removes data at every tier" | L1/CDN/queries/backups may still retain copies |
| "Redis `SET v42` automatically clears Pod B Caffeine v41" | Local Caffeine does not automatically notice changes |
| "Encryption solves key collisions" | No; a decrypted value can still be returned to the wrong party |
| "Cached query IDs contain no PII so they are public" | Membership and counts can reveal sensitive data |
| "Fast cache HIT means safe" | Timing, auth, and freshness all require testing |
| "No raw PII in values means logs don't need review" | Keys/traces/metrics can contain identifiers |
| "Sessions in Redis are just like a catalog cache" | Security state needs dedicated durability/revocation policies |
| "Fresh `sourceVersion` guarantees a query page is right" | Membership/order/counts have their own query revisions |
| "Stale fallback is safe during a Redis outage" | Only when permissions and freshness contracts permit |
| "Security QA only needs unit tests" | Must test proxies, multiple pods, edge, lifecycle, and fault cases |

## 36. Pre-Caching Approval Checklist

1. **Are the data owner and source authority** identified?
2. **Have all fields and derived data** been classified?
3. **Are any fields forbidden from storage** by policy?
4. **Has a minimal projection** been created?
5. **Does the cache key contain raw PII/secrets** or easily inferred identifiers?
6. **Does the key include env/tenant/resource/projection/version/scope** accurately?
7. **Does user/role/permission scope** affect the output?
8. **Does authorization always run on a HIT** at the proper boundary?
9. **Under what SLA are permission revocation/logout** handled?
10. **Are HTTP `private`/`public`/`no-cache`/`no-store` directives** semantically accurate?
11. **Have CDN keys/`Vary`/edge auth** been tested with two accounts?
12. **Does Caffeine** pose mutable PII or heap-dump risks?
13. **Does Redis** have proper TLS/ACL/credential rotation/namespaces?
14. **Is encryption** needed and how are keys managed?
15. **Does the serializer** use a fixed schema with no native polymorphic deserialization?
16. **Are TTL/freshness** within business and retention policies?
17. **Does the hard deadline on L2→L1** preserve source age?
18. **Are UPDATE/DELETE/revoke events** durable, idempotent, and monitored?
19. **Are stale refills/generations** controlled when loaders arrive late?
20. **Are `NOT_FOUND`/`FORBIDDEN`/`TIMEOUT`** cleanly separated?
21. **Do query page IDs/facets/counts** leak group membership?
22. **Do backups/logs/traces/metrics** follow classification-appropriate data lifecycles?
23. **Do Redis outage/fallbacks** preserve authorization, source budgets, and data correctness?
24. **Have cross-tenant/user/role security tests** been run with warm caches?
25. **Does a purge/incident runbook** exist if a data leak is detected?
26. **Are measured gains** large enough to justify additional security costs?
27. **Can caching be disabled and reads fall back to origin** while keeping business logic correct?

## 37. Case Study Exercise: Classifying Data and Choosing Cache Placement

A multi-tenant system uses Spring Boot, Caffeine L1 across 12 pods, Redis L2, and a CDN. The API uses gateway login. The team wants to increase hit rates but lacks clear data classification.

Data/endpoints:

```text
A. /assets/app.7b2f.js - JS with hash in URL, public.
B. /catalog - public catalog, prices vary by currency/locale.
C. /tenants/t1/customers/123 - returns name, email, phone, riskFlag.
D. /me/billing - invoices and payment method reference.
E. /me/profile - displayName and avatar, logged-in user.
F. /auth/refresh - returns a new refresh token.
G. /documents?team=finance - list IDs, count, facets;
   membership differs between ADMIN and MEMBER.
H. /permissions/check - ALLOW/DENY result, admin can revoke.
I. /users/{id}/reset - sends password-reset token.
J. /search?q=... - query whose keyword contains a user's email.
```

Proposed changes:

```text
1. @Cacheable("profiles", key="#customerId") for the entire CustomerEntity.
2. CDN Cache-Control: public, max-age=600 for every GET.
3. Redis key: email:<raw email> for search personalization.
4. Cache permission ALLOW for 30 minutes with no invalidation event.
5. Redis stores the full Customer object with passwordHash/resetToken.
6. On logout: DEL the Redis session key, without checking browser caches.
7. When Redis fails: serve stale cached ALLOW to preserve UX.
8. Cache search result IDs shared by team, without role/epoch.
9. Set TTL to 2 minutes and claim it satisfies deleting all copies.
10. L1 Caffeine copies L2 values with a full new TTL after every GET.
```

### 37.1. Questions

1. Classify A, B, C, D, E, F, G, H, I, J under PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED, noting when context changes classification.
2. Why is caching the entire `CustomerEntity` risky even if the endpoint returns only a few fields?
3. For A, why can a long browser/CDN cache be appropriate?
4. For B, what is needed so USD prices are not returned for a VND request?
5. Why may C require a projection and tenant/role-specific authorization?
6. Which HTTP header should be the conservative choice for D when responses must not be stored?
7. When can E use `private, max-age=30` and when must it use `no-store`?
8. Why should F/I not cache raw tokens in a general performance cache?
9. For G, is storing only IDs truly harmless?
10. For H, what requirement can a 30-minute ALLOW TTL violate upon revocation?
11. Why is a Redis key containing raw email risky even if the value is encrypted?
12. Is SHA-256(email) enough anonymization? What are HMAC's advantages and limits?
13. Why can placing authorization inside a `@Cacheable` method body be wrong?
14. If the key only contains `customerId`, how can users in another tenant be affected?
15. If Admin and Member both read Customer 123 but have different permissions for `riskFlag`, how should the key/DTO be designed?
16. Why does `public` on a GET carrying `Authorization` require serious review?
17. Does `no-cache` replace `no-store` when payment details are present?
18. On logout, does `DEL` of a Redis key remove all browser/CDN/backup copies?
19. When permissions are revoked, what authoritative checks/events/generations are needed?
20. Does a 2-minute Redis key TTL prove backups are erased after 2 minutes?
21. Why cannot an L2 value with 5 seconds of hard TTL remaining be copied into L1 with a full 2-minute TTL?
22. Does caching query IDs by team require a role/permission epoch?
23. On a Redis TIMEOUT, may an empty result be cached or an old ALLOW returned indefinitely?
24. Source loader v41 finishes after deletion v42; how do we prevent stale resurrection?
25. Name five fields/metadata to verify before using a cached profile envelope.
26. In multi-tenant Redis, do key prefixes replace ACL/credential isolation?
27. List at least eight tests/fault cases before rollout.
28. Propose three security metrics, three freshness metrics, and three performance metrics.
29. If you discover a CDN stored User A's response and served it to B, what is the first containment step?
30. Write a sample "cache data classification record" for a public-in-tenant `ProductCard`, including source, fields, scope, TTL, purge, fallback, and tests.

### 37.2. Reference Answers

1. A PUBLIC; B PUBLIC if currency/locale and prices are non-personalized; C CONFIDENTIAL; D CONFIDENTIAL/RESTRICTED per policy; E CONFIDENTIAL/INTERNAL depending on content and consent; F/I RESTRICTED; G can be CONFIDENTIAL due to membership; H integrity-sensitive; J contains PII in the query. Do not treat classifications as absolute without context.
2. The cache holds `passwordHash`/`resetToken`/phone/`riskFlag` even though the response does not use them; creates extra copies and log/dump/leak risks.
3. Content-hashed URLs change when bytes change; use long `public, max-age` and `immutable` if the contract allows, with a separate HTML entrypoint policy.
4. Cache key/`Vary`/URL must include currency and locale when they affect the response; test variants.
5. DTO with only needed fields; tenant+resource+field visibility auth runs on every request.
6. `Cache-Control: no-store`, alongside auth and separate server-cache policies.
7. Use `private` only when the browser is allowed to keep data for 30s and logout/revocation implications are accepted; for data that must not be stored, use `no-store`.
8. They are credentials/secrets; generic caches carry eviction/backup/key-leakage risks and require dedicated security-state handling.
9. No; IDs/counts/facets can disclose the finance group and membership permissions.
10. Revocation may need to take effect immediately or within an SLA shorter than 30 minutes; stale ALLOW is wrong.
11. Keys appear in logs/scans/monitors and can be read/guessed by anyone with Redis access; value encryption does not hide keys.
12. No; vulnerable to brute force/dictionary attacks. An HMAC keyed digest resists guessing if the secret is safe, yet does not replace authorization.
13. HITs skip the method body, including auth/audit; separate auth into a use case that always executes.
14. Customer 123 may exist in another tenant, and key collision causes a leak.
15. Cache a common safe DTO after auth, or cache by controlled visibility scope/version; never share a privileged view.
16. A `public` response can be stored by shared caches; auth/edge security and provider rules must be reviewed.
17. No. `no-cache` allows storage but requires revalidation; `no-store` forbids HTTP cache storage.
18. No; a multi-layer lifecycle, key purges, edge/browser policies, and backup handling are required.
19. Authoritative auth check/revocation epoch/permission version or durable invalidation; fail-safe when unable to verify.
20. No. Backups/logs/snapshots have separate retention schedules.
21. Remaining hard TTL ≤ 5 seconds or validate the deadline on every L1 HIT; never reset source age.
22. Yes when membership differs by role/user; or query authoritatively by permissions without shared caching.
23. No. TIMEOUT is ERROR, not EMPTY; stale ALLOW is permitted only if policy explicitly allows it and still validates safely.
24. Conditional publish/`sourceVersion`/generation/tombstone, especially when keys have been deleted.
25. `tenantId`, `profileId`, `schemaVersion`, `sourceVersion`, `validUntil`, and permission scope/version if needed.
26. No. Prefixes only organize keys; ACL/network/credential separation is still required.
27. Cross-tenant, cross-role, auth on HIT, logout/revoke, Redis timeout, stale source loader, CDN variants, `no-store` headers, log redaction, deletion propagation, HMAC rotation.
28. Security: deny-on-hit violations, cross-scope tests, log PII findings; freshness: stale served, invalidation lag, version regressions; performance: origin QPS, per-tier cache hits, API p95/p99.
29. Stop public caching on the route/edge rule, purge stored objects, determine scope, and follow the incident response process.
30. Example: PUBLIC within tenant, `ProductCard` fields `sku`/`title`/`listPrice`, source Product DB v42, key `tenant+SKU+projectionSchema`, TTL/hard freshness 30s, evict on `ProductChanged` after commit, auth at route, bounded source fallback, tests for cross-tenant/price update/stale loader/edge headers.

## Key Takeaways

**Data classification is a prerequisite of cache design.** Data permitted in a database **does not automatically mean** it is permitted to be replicated to CDNs, browsers, Caffeine, Redis, logs, and backups. Classify **each field, whole representation, cache key, metadata, and inferred values**; prefer minimal DTOs and keys with tenant/visibility scope containing no raw tokens/emails/PII. **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED** is a guiding framework, while real policy depends on purpose, permissions, industry, and organization. `@Cacheable` can skip the method body on a HIT, so authorization must sit at an always-executed boundary; `private` lets browsers store while `no-store` instructs HTTP caches not to store, and `no-cache` does not replace `no-store`. Redis requires ACLs/TLS/secret management/backup lifecycle; HMAC or encryption are supplementary measures that **never replace access control**. TTL, `sourceVersion`, generation, after-commit invalidation, and deletion scope must protect both freshness and revocation; `DEL` on one key does not delete all copies. Security testing must run on **warm cache HITs**, across multiple users/tenants, multiple pods, CDN edges, and failure modes. Performance has value only when it **does not trade away confidentiality, integrity, and privacy**.
