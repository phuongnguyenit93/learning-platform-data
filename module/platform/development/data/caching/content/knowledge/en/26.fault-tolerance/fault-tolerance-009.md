# Handling Corrupted or Undecodable Cache Data

## 1. A Cache HIT Whose Data Is Unusable: The Real Problem

In the **Fault Tolerance** chapter of **DATA_CACHING**, caching aims to cut latency and data-source load, yet that goal only holds when **correctness, freshness, and capacity** are controlled. Cached data is not always readable: a Redis key may hold truncated JSON, a DTO from an older schema, undecryptable ciphertext, or a syntactically valid payload for the wrong tenant. Inside the JVM, a cached object can also be the wrong type or get mutated unexpectedly.

Suppose an application is rolling out a new version:

~~~text
JVM A running v1:
  SET productCard::t17:42 = {"id":42,"price":129000}

JVM B running v2:
  expects {"id":42,"priceMinorUnits":129000,"currency":"VND"}

JVM B GETs old Redis key:
  GET -> bytes exist
  deserialize -> fails due to missing field / incompatible type/schema
~~~

As far as Redis is concerned, this is a **successful GET**; at the application layer, it is an **unusable cache entry**. If code keeps retrying GET or treats the exception as a DB failure, the API may return 500s continuously. If code catches all exceptions and returns null, the data error gets hidden; if it automatically runs `DEL` on every failing key, a slow process can **delete a valid entry that another process just repaired**.

Another flow:

~~~text
Redis GET key -> bytes present
Decode/decrypt -> FAIL
Application marks CACHE_CORRUPT
Only attempts safe repair, with version/identity guard
May fall back to authoritative source within budget
Re-caches only if source data is fresh enough and write is safe
If unverifiable: return explicit error or fail closed
~~~

**Principle:** a cache is only a reconstructible copy if the business has confirmed it as such; corrupted data must never be "fixed" by guessing content or returning it to users. Separate cache errors from authoritative-source errors and security errors.

### 1.1. Learning Outcomes

After this lesson, you can:

1. Classify cache MISS, expiration, stale, malformed bytes, schema mismatch, deserialize/decrypt failure, Redis transport error, and access-control incidents.
2. Design value formats with appropriate `schemaVersion`, `typeId`, timestamps, tenant scope, and checksum/authentication metadata.
3. Handle cache GET errors in **Spring Cache, Redis, and Caffeine** without masking business method errors.
4. Recover caches via targeted invalidation, source reloading, bounded quotas, and **compare-and-delete** to avoid deleting fresh entries.
5. Plan rolling deploys and serializer/schema migrations without causing all hot keys to MISS simultaneously.
6. Ensure unexpected payloads never lead to deserialization gadgets, decompression bombs, cross-tenant leaks, or cryptographic failures.
7. Test corruption, key rotation, concurrent writers, stale-fills, Redis outages, and DB/source outages.
8. Measure cache errors separately by region/codec, DB load, p95/p99, stale-reads, and recovery time.

## 2. Classify the Phenomenon Correctly Before Deciding How to Handle It

### 2.1. Six Distinct Read States

| State | Redis/Cache Response | Meaning | Basic Reaction |
| --- | --- | --- | --- |
| `HIT_VALID` | Value present, decode/validation passes | Usable if freshness and scope hold | Return value |
| `MISS` | No key/entry | Never cached, evicted, deleted, or expired | Bounded source load |
| `HIT_STALE` | Valid value yet past business deadline | Old data, **not malformed** | Revalidate/reload; stale fallback only when permitted |
| `HIT_CORRUPT` | Bytes present yet parse, decrypt, checksum, or schema validation fails | Untrusted or unusable entry | Quarantine/repair, never return directly |
| `CACHE_IO_ERROR` | Redis timeout, auth/TLS/network/connection error | Unknown whether key exists | Circuit breaker, bounded fallback/fail |
| `SOURCE_ERROR` | Cache MISS/corrupt then DB/vendor fails | Authoritative source unavailable | Fail/fallback per contract; never fabricate data |

`HIT_STALE` and `HIT_CORRUPT` can coexist, yet must not be merged. A stale value may be served under `stale-if-error` if valid and safe enough; **an undecodable value has no trustworthy content to serve stale**.

### 2.2. Diagnostic Table by Failure Layer

| Layer | Symptom | Example | Verification |
| --- | --- | --- | --- |
| Storage bytes | Truncated/overwritten/invalid bytes | JSON missing closing brace | Controlled raw byte inspection, compare checksum |
| Serialization | Wrong data format | New app reads old Java native blob as JSON | Check `serializerId`, content type, schema |
| DTO/schema | Field/enum/type changed | `price` became `priceMinorUnits` | Check version, validator, migration |
| Compression | Codec or compressed stream error | Truncated gzip stream | Decompress with size/ratio limits |
| Encryption | Wrong `keyId`, tag, nonce, or ciphertext | AES-GCM authentication fail | Verify KMS/key rotation, AAD; never return plaintext |
| Semantic | Bytes parse yet violate business rules | Negative price, empty currency, too-old revision | Validate invariants, scope, and freshness |
| Cache key | Key points to another context's value | Tenant t17 receives t18's data | Check prefixes/key dimensions, open security incident |
| Transport | Communication error, not value | Redis timeout, TLS handshake fail | Connection/client/Redis metrics |
| Concurrency | Old loader writes after invalidation | Rev10 resurrects after rev11 | Trace generation/revision and CAS |
| Runtime/JVM | Caffeine holds wrong type or mutable value | `ClassCastException` at consumer | Generic/type contracts, defensive copies |

A deserializer exception **does not prove** bytes were "physically corrupted": they may conform cleanly to **another schema**, a key collision, a misconfigured codec on one JVM, or version skew during deployment. Investigate root cause before broad purging.

### 2.3. Errors That Must Not Be Equated

~~~text
Redis GET returns nil:
    MISS, no payload to parse.

Redis GET returns bytes:
    Entry exists; check byte length, codec, version, decrypt,
    deserialize, validate tenant/revision/freshness.

Redis GET timeout:
    Inconclusive HIT/MISS; do not DEL by default.

Spring method body throws BusinessException:
    Business/source error, do not label as cache value error.

Caffeine GET returns wrong object type:
    Type/access contract bug, not serialization corruption by default.
~~~

An overly broad handler like `catch (Exception e) { return null; }` can turn **authorization, schema, or source errors** into fake cache MISSes, driving continuous DB calls and masking the cause.

### 2.4. Value Corruption Differs from Losing the Entire Redis Cache

- **One key failing:** targeted repair or conditional eviction for that exact key.
- **One cache region failing:** likely a serializer/schema change or skewed version rollout.
- **Every key failing:** suspect **shared config, dependency upgrade, key management, encryption layer, or client deployment**, rather than wiping all of Redis immediately.
- **Redis server unresponsive:** an availability/transport issue, no evidence of corrupted payloads.
- **Signs of unauthorized tampering:** classify as a **security incident**, isolate and investigate before auto-heal destroys evidence.

## 3. Design Policies by Data Correctness Criticality

### 3.1. Reconstructible Copies vs Irreplaceable State

| Stored Value | Discardable and Reloadable? | If Decode Fails | Notes |
| --- | --- | --- | --- |
| Public product card | Usually yes | Skip cache, reload within budget | Never return wrong-locale info |
| Search result/list DTO | Yes, with authoritative source | Reload and targeted repair | Must match tenant/filter |
| Translations or reference data | Conditionally | Reload by version and TTL | Bounded staleness possible |
| Authorization decision | Never arbitrarily serve stale | Fail closed or verify source | Recent revocations must apply |
| Checkout price/inventory hold | Never trust cache alone | Call authoritative source/fail | Never use corrupted or stale |
| Session/idempotency marker | **Cannot** be treated as auxiliary cache | Incident, fail per contract | Deleting can cause duplicate business execution |
| One-time token/crypto state | Never "repair" by guessing | Fail closed, investigate | Retain/preserve forensics if needed |

**Crucial difference:** for display-only `ProductCard`, reloading from DB may be sensible; for an idempotency record, "delete broken key and retry" can make a payment execute **twice**.
When external sources return `Cache-Control: no-store` or contracts forbid caching data, never treat a broken payload as an excuse to override policy and write content back to cache; verify caching permission and retention before repairing.

### 3.2. Error Handling Rules by Data, Not by Single Exception Class

Example for display products:

~~~text
GET Redis -> deserialize fail
    -> log redacted error and CACHE_CORRUPT metric
    -> enqueue conditional repair / quarantine per policy
    -> load authoritative ProductCard if within budget
    -> validate fetched revision/tenant/schema
    -> guarded repopulate if no newer writer exists
    -> return DTO if contract permits

If DB also fails:
    -> never return corrupted bytes
    -> consider fallback from another verified stored copy
       still within stale bound; if none, return error
~~~

Example for access permissions:

~~~text
GET cached authorization -> decode fail
    -> never treat as ALLOW
    -> verify permission from authoritative source
    -> if unverifiable: fail closed
    -> never cache guessed ALLOW permissions
~~~

### 3.3. Three Distinct Bounds Must Be Separated

1. **Freshness limit:** how recent data must be relative to source commits/updates.
2. **Cache residency:** how long data may live in RAM/Redis and backups.
3. **Failure fallback bound:** when the source fails, how much longer an **already verified and permitted** stale copy may serve.

A value failing authentication tag, checksum, or tenant validation **can never become stale-allowed** just because it was cached 3 seconds ago.

### 3.4. Operational Severity Classification

- `P0/P1`: cross-tenant leaks, authorization bypasses, tampered data, corrupted payment/idempotency state.
- `P1/P2`: mass deserialization failures across regions, DB/source overload from fallbacks, high 5xx rates.
- `P2/P3`: a few public DTO keys with bad schema, bounded reloads without freshness violations.
- `Informational`: old entries legitimately rejected during rolling migration with zero user/SLO impact.

Actual severity levels depend on the organization. Never trigger broad auto-purges before knowing whether doing so destroys data recoverability or forensic evidence.

## 4. Common Root Causes and Investigation Principles

### 4.1. Unsynchronized Schema Rollouts Between App and Cache

```mermaid
sequenceDiagram
    participant A as Spring App v1
    participant C as Redis
    participant B as Spring App v2
    A->>C: SET key with v1 DTO bytes
    B->>C: GET same key
    C-->>B: Bytes v1
    B->>B: Decode with v2 DTO/schema
    Note over B: Failed required field / incompatible enum
```

When v1/v2 share one key, "v2 deserialize fail" may be a **version compatibility** issue. Deleting all keys may pause errors briefly while creating a cache MISS storm; if v1 is still serving, it can keep writing old bytes into the same namespace.

### 4.2. Same Key Yet Different Serializers

One JVM uses Java native serialization, another uses Jackson JSON, or one writes gzip while another reads plaintext JSON:

~~~text
Key namespace = svc:cache:productCard::42
Writer A serializer = Java binary
Reader B serializer = JSON
Result = decode failure despite Redis GET success
~~~

Verify **cache name, prefix, schema version, key serializer, and value serializer** across every instance. Both sides connecting to the same Redis host is not enough.

### 4.3. Bad Bytes from Manual Operations or Infrastructure

You may hit accidental CLI writes, manual repairs, pipeline bugs, truncated payloads during framing, another write path accidentally overwriting the value, or very rare storage faults. Redis `GET` does not validate whether a value is valid JSON. Cross-check writer IDs/traces/write paths before blaming Redis for corrupting bytes.

### 4.4. Key Management and Cryptographic Mismatches

If payloads are application-encrypted, errors may stem from:

- `keyId` pointing to a revoked/deleted KMS key or one not yet provisioned on new nodes.
- Invalid AEAD authentication tag from ciphertext/AAD/nonce mismatch.
- Two JVMs using different encryption contexts or tenant AAD.
- Key rotation leaving new apps unable to read old-key ciphertexts.
- Decompression/parsing happening in the wrong order on encrypted-compressed bodies.

**Authentication failures** must be treated as untrusted data or key/context mismatches; never "fall back to weaker decryption," ignore tags, or return partial bytes.

### 4.5. Value Parses Yet Violates Business Semantics

~~~json
{
  "tenantId": "t18",
  "productId": 42,
  "currency": "VND",
  "priceMinorUnits": -1,
  "revision": 10
}
~~~

If the caller is in tenant t17, the JSON is valid yet **unsafe**. Validate business invariants such as positive/valid amounts, enum allowlists, monotonic revisions, tenant/account IDs, timezone/locale, schema version, and output shape after decoding. Classify these as `CACHE_INVALID_SEMANTIC` or security breaches as appropriate, never merely "cache hit."

### 4.6. Do Not Immediately Label a ClassCastException as Corruption

In Caffeine, wrong generic types or key collisions can cause consumer cast errors; the data may still be a valid object from another module. Inspect cache key types, cache names, and loader paths before deleting keys. In Hibernate, entity/collection cache regions follow `SessionFactory`/RegionFactory protocols; never run manual JSON repairs on internal Hibernate cache entries.

## 5. Designing Value Envelopes: Versioning, Codecs, and Integrity Checks

### 5.1. Values Need an Explicit Format Contract

For simple DTOs, typed JSON serializers and versioned namespaces may suffice. When multiple JVMs/versions read/write concurrently, or encryption/compression is used, define a **cache value envelope** carrying type ID, schema version, scope, source metadata, and codec info.

Illustrative logical structure:

~~~json
{
  "format": "json",
  "schemaVersion": 4,
  "typeId": "ProductCard",
  "tenantScope": "t17",
  "resourceId": "product:42",
  "sourceRevision": 11,
  "fetchedAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:01:00Z",
  "payload": {
    "productId": 42,
    "name": "Keyboard",
    "currency": "VND",
    "priceMinorUnits": 129000
  }
}
~~~

This structure is illustrative. For binary payloads, envelopes may contain magic bytes, `codecId`, `schemaVersion`, length, `keyId`, nonce, authentication tag, and body. All writers and readers must agree on the format contract; never pick a deserializer from an arbitrary type name supplied inside untrusted payloads.

### 5.2. Distinguishing Schema, Data, and Encryption Key Versions

| Field | Means | Does Not Mean |
| --- | --- | --- |
| `schemaVersion` | DTO/cache entry representation version | Latest data |
| `sourceRevision` | Authoritative source-confirmed version | Codec version |
| `typeId` | Allowed value type in region | Arbitrarily loadable class name |
| `tenantScope` | Scope checked after decode | Sole authorization source |
| `fetchedAt` | Source fetch timestamp | Guarantee source has not changed |
| `freshUntil` | Limit for serving value as fresh | Mandatory physical retention TTL |
| `codecId` | JSON/CBOR/Protobuf + compression | Business schema |
| `keyId` | Key used for encryption/authentication | Caller's OAuth token |
| `checksum/tag` | Detects byte alteration or authenticates | Permission to use data |

**Schema version is not business revision.** A schema v4 DTO can contain stale Product rev10, while a v3 DTO can hold newer rev11.

### 5.3. Never Trust `tenantScope` in Payloads as Access Control

To prevent cross-tenant data leaks:

1. Authenticate request, extract **trusted tenant ID** from security context.
2. Construct canonical key with tenant, resource, projection, locale/currency as needed.
3. Read raw bytes, verify envelope, and decode via codec allowlist.
4. Validate `tenantScope`/resource/key semantics and business invariants.
5. Return value only when **authorization, schema, and freshness** all pass.

When using AEAD encryption, include tenant, key namespace, and schema context in **associated authenticated data (AAD)**. Never trust unauthenticated plaintext metadata for access decisions.

### 5.4. Checksums Differ from Anti-Tamper Authentication

Unkeyed checksums or hashes detect **accidental corruption** if stored and checked properly, yet anyone able to modify the payload can recompute the checksum. Data needing tamper protection requires AEAD/HMAC with proper key management.

**An AEAD authentication tag failure means the data cannot be decrypted reliably**; never bypass the tag and attempt partial plaintext parsing. Never invent custom cryptographic schemes; use vetted libraries managing nonces, key rotation, AAD, and failure criteria.

### 5.5. Encryption/Decoding Pipeline Order

If the writer executes:

~~~text
Typed domain DTO
   -> JSON serialize
   -> compression (if permitted)
   -> AEAD encryption (if required)
   -> Redis bytes
~~~

then the reader executes:

~~~text
Redis bytes
   -> size/format/magic/version/codec allowlist
   -> decrypt and verify AEAD tag (if encrypted)
   -> bounded decompress
   -> bounded typed JSON parse
   -> business/tenant/revision validation
   -> Validated domain DTO
~~~

Never decompress ciphertext, never deserialize before authentication if encrypted, and never auto-downgrade to weaker codecs on decryption failure. Sensitive metadata must follow matching encryption/redaction policies.

### 5.6. Enforce Resource Limits Before Parsing

A tiny compressed value can expand to gigabytes. JSON can contain deep recursion or arrays of millions of elements. Therefore bound:

~~~text
maxRawBytes          = 256 KiB (illustrative)
maxDecompressedBytes = 1 MiB (illustrative)
maxCompressionRatio  = 32x (illustrative)
maxJsonDepth         = per DTO and parser
maxArrayElements     = per DTO
maxStringLength      = per DTO
decodeCpuBudget      = per request latency budget
~~~

Thresholds are educational, not production defaults. Redis `maxmemory` does not protect an application request deserializing a massive value from heap pressure or decompression bombs.

### 5.7. Classify Failures Explicitly Instead of Generic "Deserialize Exception"

~~~text
CACHE_UNSUPPORTED_SCHEMA
CACHE_UNKNOWN_CODEC_OR_TYPE
CACHE_MALFORMED_BYTES
CACHE_CHECKSUM_MISMATCH
CACHE_DECRYPT_OR_AUTHENTICATION_FAILED
CACHE_SCHEMA_INVALID
CACHE_TENANT_SCOPE_VIOLATION
CACHE_REVISION_TOO_OLD
CACHE_VALUE_SIZE_LIMIT
~~~

These names are **application failure categories**, not Redis error codes. Separating them helps select repairs, alerts, key rotation, or security incident workflows. Never automatically delete every entry with a higher `schemaVersion` than the reader: it may be a valid entry just written by a newer JVM during a rolling deploy.

## 6. Safe Read Flows and Reload Policies

### 6.1. Flow from Cache to Authoritative Source

```mermaid
flowchart TD
    R["Authenticated request"] --> K["Canonical key + trusted scope"]
    K --> G{"Cache GET"}
    G -- MISS --> S["Source load within budget"]
    G -- "I/O ERROR" --> E["Circuit breaker / bounded bypass or fail"]
    G -- "Bytes present" --> D{"Decode + validate"}
    D -- "HIT_VALID" --> H["Return sufficiently fresh value"]
    D -- "HIT_STALE" --> F["Revalidate or stale-policy"]
    D -- "HIT_CORRUPT" --> Q["Emit metric, conditional quarantine/repair"]
    Q --> S
    S --> V{"Source valid, fresh enough, right scope?"}
    V -- Yes --> P["Guarded repopulate"]
    P --> A["Return value per contract"]
    V -- No --> X["Return error/fail closed"]
```

**Never turn `CACHE_IO_ERROR` into a cache MISS**, because on a Redis timeout you do not know whether the key exists. And **never turn `HIT_CORRUPT` into valid stale**: there is no validated DTO to return.

### 6.2. Use Explicit Result Types

A custom cache adapter API can return:

~~~java
public sealed interface CacheLookup<T>
    permits CacheHit, CacheMiss, CacheCorrupt, CacheUnavailable {}

public record CacheHit<T>(
    T value, long revision, Instant freshUntil
) implements CacheLookup<T> {}

public record CacheMiss<T>() implements CacheLookup<T> {}

public record CacheCorrupt<T>(
    CacheCorruptionKind kind, String redactedKeyFingerprint
) implements CacheLookup<T> {}

public record CacheUnavailable<T>(
    CacheAccessFailureKind kind
) implements CacheLookup<T> {}
~~~

This is an **illustrative contract**, not a built-in Spring Cache API. Never include raw payloads or exception messages containing PII/secrets in metrics, logs, and tracing labels.

### 6.3. Anti-Pattern: Catch-All Then Query DB

~~~java
try {
    return cache.get(key, ProductCard.class);
} catch (Exception ignored) {
    return repository.load(productId);
}
~~~

This hides authorization/business logic bugs, turns Redis outages into DB stampedes, and leaves corrupted keys sitting in cache forever. Instead, classify errors at the **GET/codec boundary**, falling back only when the source has budget and freshness/security contracts permit.

### 6.4. Repair as a State Machine

~~~text
CLEAN:
    value readable, valid schema/scope and freshness.

SUSPECT:
    invalid/corrupt cache entry detected; do not serve that value.

REPAIRING:
    an authorized loader repairs within quota, generation-synchronized.

RECOVERED:
    entry validly replaced or key returned to clean MISS.

QUARANTINED:
    suspicious evidence/entry preserved, blocked from automatic reuse.
~~~

You do not need to store every state in a separate Redis key. What matters is **never retrying infinitely on the same bad bytes**, never auto-wiping evidence when tampering is suspected, and never letting an old repair job delete fresh data.

### 6.5. When Must You Fail Instead of Reloading?

- Value is irreplaceable **idempotency/transaction state**.
- Cached copy is suspected of holding another tenant's data or tampering.
- Authoritative source is unavailable or loading exceeds source budget.
- Permissions must be verified yet the security service is failing.
- No way to prove the source revision meets the required minimum.
- Cache contains data under retention/forensic preservation constraints.

In those cases, returning a controlled error, failing closed, or triggering incident workflows is safer than **fabricating a default DTO** for the client.

## 7. Spring Cache, RedisCacheManager, and CacheErrorHandler

### 7.1. Decode Errors Usually Arise During `Cache.get`

```mermaid
sequenceDiagram
    participant API as Controller
    participant PX as Spring cache proxy
    participant RC as RedisCacheManager
    participant SER as Value serializer
    participant DB as Authoritative DB
    API->>PX: Invoke @Cacheable method
    PX->>RC: GET logical key
    RC->>SER: Deserialize Redis bytes
    SER-->>RC: SerializationException
    RC-->>PX: Cache GET failed
    Note over PX: CacheErrorHandler: fail or bypass
    PX->>DB: If bypass allowed: execute method body
    DB-->>PX: Validated DTO
    PX->>RC: Cache.put (may fail)
    PX-->>API: Value or error per policy
```

This is a general model; exact cache interceptor behavior, exception wrapping, and error handler invocation depend on **Spring Framework/Spring Data Redis versions**. If the app calls `Cache.get` **directly** outside annotations or decodes inside the method body, a `CacheErrorHandler` configured for the annotation interceptor **will not automatically catch all of those errors**.

### 7.2. Configuring Serializers per Cache Name/Type

~~~java
@Configuration
@EnableCaching
public class ProductCacheConfiguration {

    @Bean("productCacheManager")
    RedisCacheManager productCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration cfg =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofMinutes(2))
                .computePrefixWith(
                    name -> "shop:cache:v4:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                ProductCard.class)));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productCard", cfg))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Matches Spring Data Redis versions with corresponding constructors/DSLs; add imports, DTOs, and connection configs. **A typed JSON serializer cannot read all legacy bytes just because it knows the new class.** When v3/v4 schemas are incompatible, use migrations, dual readers, or a new namespace. Never enable unrestricted polymorphic deserialization on untrusted data just to silence errors.

### 7.3. `@Cacheable` Can Skip the Entire Method Body on HIT

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "productCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1"
    )
    public ProductCard getCard(String trustedTenant, long productId) {
        return repository.loadCard(trustedTenant, productId);
    }
}
~~~

When Redis GET HIT/deserialization succeeds, `repository.loadCard` never runs. Therefore:

- Authorization must never sit solely inside the method body if cache HITs skip it.
- Product ID and trusted tenant must be separate key components when results are tenant-scoped.
- On cache GET errors, the application must decide bypass vs fail per policy.
- `unless` evaluates only after method execution; it **does not fix already-corrupted cache bytes**.
- Self-invocation inside one bean bypasses the Spring proxy and yields misleading tests.

### 7.4. Configuring `CacheErrorHandler` Selectively

Spring Cache provides `CacheErrorHandler` for `GET`, `PUT`, `EVICT`, and `CLEAR` errors. An illustrative policy:

~~~java
// API skeleton; error classification/repair must be implemented by the app.
@Configuration
@EnableCaching
public class CacheFailureConfiguration implements CachingConfigurer {

    private final CacheRepairScheduler repairScheduler;

    public CacheFailureConfiguration(
            CacheRepairScheduler repairScheduler) {
        this.repairScheduler = repairScheduler;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new SimpleCacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException error, Cache cache, Object key) {

                if (CacheFailures.isRecognizedDecodeFailure(error)) {
                    repairScheduler.scheduleBounded(
                        cache.getName(), key);
                    // Return normally: proxy may load from source,
                    // depending on Spring cache invocation semantics/version.
                    return;
                }

                throw error;
            }

            // Keep default propagation for PUT/EVICT/CLEAR,
            // unless a policy has proven safer.
        };
    }
}
~~~

`CacheRepairScheduler` and `CacheFailures` are **application-implemented components**, not built-in Spring APIs. Add imports and verify `SimpleCacheErrorHandler`/`CachingConfigurer` for your version. For Spring Cache annotation integration, `CachingConfigurer#errorHandler` declares the error handler; do not assume registering an arbitrary bean will always be picked up by the interceptor in every setup.

**Safety notes:**

- Return normally only for recognized GET error types where fallback capacity exists.
- Asynchronous repair submissions can fail; never claim the key is deleted.
- `CacheFailures` must inspect cause chains per client/serializer version rather than catching everything.
- `PUT` errors may be skipped in read-only caches when the source already returned a valid value **and** policy permits, yet default propagation keeps errors visible.
- **Never silently swallow `EVICT`** after DB commits or revokes: users can keep receiving stale values.
- This handler does not replace circuit breakers/source rate limiters across instances sharing the DB.

### 7.5. To Repair Corrupted Bytes, Go Below the Abstraction

When `RedisCache` fails to decode, the high-level Cache API usually just throws an exception without returning **the entry's raw bytes** to callers. Safe compare-and-delete requires reading raw Redis keys/values per serializer config or using a dedicated cache tier managing codecs/envelopes.

`Cache.evict(logicalKey)` helps when the target key is certain and races are handled, yet **unconditional eviction** can wipe a new entry another process just fixed. Where correctness matters, never let an exception handler blindly call `cache.evict(key)` without accounting for concurrency.

### 7.6. Do Not Use One Global Handler Disabling All Controls

If one Spring app has reconstructible ProductCard caches, permission caches, and idempotency state, a handler that "ignores all GET, PUT, EVICT, and CLEAR errors" is dangerous. Tailor policies by **cache name/data class and operation**, or separate managers/adapters when policies diverge.

## 8. Caffeine L1, Redis L2, and Their Distinct Cache Failures

### 8.1. Caffeine Stores JVM Objects, Not Deserializing on Every HIT

With in-process Caffeine:

~~~java
Cache<ProductKey, ProductCard> local = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

ProductCard value = local.getIfPresent(
    new ProductKey("t17", 42L));
~~~

In-process Caffeine holds Java objects, so it performs no JSON deserialization per HIT. Other errors still arise:

- Value mutated after cache put → cached object altered unexpectedly.
- Consumer casts wrongly due to raw types/generics misuse or region collisions.
- Async loader completes with an unvalidated DTO.
- Cached object holds lazy ORM proxies referencing closed Sessions.
- Cache key omits tenant/locale, returning the wrong entity/DTO.
- GC/heap pressure tanks performance despite zero byte corruption.

Use immutable DTOs/records, typed keys, populate-time validation, and avoid caching mutable ORM entities directly. Never treat a `ClassCastException` in business code as proof that Redis bytes are corrupted.

### 8.2. Two Tiers Can Mask Each Other

~~~text
L1 Caffeine HIT:
   Skips Redis L2; a broken Redis key may stay hidden.

L1 MISS -> Redis GET:
   Redis value corrupt -> decoder error.

Redis repaired:
   Other JVMs still keep stale L1 values if invalidation was lost.

Caffeine cleared:
   Multiple JVMs hit Redis/DB together, risking stampede.
~~~

Therefore track metrics **by tier**, enforce coherence gates/invalidation for L1, and design recovery without making all nodes reload from source together.

### 8.3. On L2 Corruption, Do Not Necessarily Clear All L1

If one L2 key is corrupt while L1 holds a **validated, still-fresh DTO**, policy may permit serving L1; check revision/scope and ensure L1 did not miss invalidations. For sensitive keys, bypass both tiers or verify revision watermarks at the authoritative source.

Never serve an old L1 value **solely because** Redis decoding failed: that is stale-if-error, allowed only with absolute stale bounds and verified L1 provenance.

### 8.4. Hibernate L2 Cannot Be Fixed via `RedisCacheManager`

Hibernate second-level caches have their own `SessionFactory`/RegionFactory formats and concurrency contracts, separate from Spring `RedisCacheManager`. If Hibernate entity regions suffer version-rollout incompatibilities, use **provider migration/eviction APIs** and transaction semantics rather than manually parsing Redis keys like Spring JSON ProductCards.

### 8.5. Protect the Source When L1/L2 Fail Together

A shared serializer bug in Redis can affect every JVM, driving thousands of requests to fall back onto the DB together. Mitigate with:

- Global/source concurrency limits, admission control, and request deadlines.
- Per-JVM single-flight per key and distributed coordination when warranted.
- Never caching corruption markers infinitely or negative-caching 5xx to hide failures.
- Never bulk-preloading all keys to repair fast before checking source headroom.
- Read-path fallbacks with circuit breakers and fail-fast when the source overloads.

A **short Spring Cache configuration** does not replace these operational controls.

## 9. Safe Targeted Repair: Avoiding Deleting Newer Entries

### 9.1. GET Error Then DEL Can Delete Valid Data

```mermaid
sequenceDiagram
    participant A as JVM A sees bad X
    participant C as Redis
    participant B as JVM B repairs
    A->>C: GET key -> corrupt bytes X
    B->>C: SET key = valid rev12 bytes Y
    A->>C: Unconditional DEL key
    Note over C: Valid copy Y accidentally deleted
```

A reader only knows bytes X were corrupt **at GET time**, with no proof the key still holds X later. Redis `DEL` does not check current content, so a slow recovery job can wipe a fresh entry repaired by another node.

### 9.2. Atomic Compare-and-Delete in Redis

Illustrative Lua script:

~~~lua
-- KEYS[1]: physical Redis key
-- ARGV[1]: exact raw bytes of the corrupt entry just read
local current = redis.call('GET', KEYS[1])

if current and current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end

return 0
~~~

Deletes only if the key still holds **exact bytes X**. If another node replaced it with Y, the script leaves it untouched. Redis runs scripts atomically relative to other commands on the key's node.

Notes:

- `ARGV[1]` must preserve **lossless raw binary bytes**, not exception messages, reserialized JSON text, or altered UTF-8 decodings.
- Returning 0 if the key already hit TTL expiry is normal.
- If the key is a non-string Redis type, `GET` returns `WRONGTYPE`; handle distinctly rather than treating it as repaired corruption.
- Never log raw bytes/PII/credentials for comparison.
- Single-key Lua is simple; multi-key compare/versioning in Redis Cluster must honor hash-slot constraints.

### 9.3. Comparing Values Is Not Writer Generation Identity

In an X→Y→X sequence, comparing bytes X at the end still matches. If X is truly corrupt, deleting it can be valid for performance caches. Yet to know **which writer generation wrote an entry**, you need explicit generations/epochs or meaningful atomically updated versions.

Passing huge payloads back for CAS-delete costs bandwidth/memory. You can compare an opaque token/revision stored atomically alongside the value, keeping in mind **unkeyed checksums are not tamper-proof authentication**. Avoid digests when collision/downgrade protection is needed without evaluating the contract.

### 9.4. Deleting Bad Data and Reloading Source Are Two Distinct Responsibilities

~~~text
1. Redis GET returns bytes X; decoder confirms corrupt.
2. Emit metric, enqueue bounded repair; do not return X.
3. CAS-DEL if current still == X.
4. Load authoritative source within quota/deadline.
5. Validate tenant, schema, freshness, revision.
6. Guarded PUT if cache generation was not changed by a writer.
7. If put is rejected, re-read/revalidate and choose response.
8. Never retry infinitely when both cache and source fail.
~~~

**CAS-DEL protects deletion**, not an old loader writing `rev10` after a writer committed `rev11`. Therefore cache PUT needs its own guard.

### 9.5. Generation- and Revision-Guarded Put

~~~text
product:{t17:42}:generation = 8
product:{t17:42}:requiredRevision = 11
product:{t17:42}:value = ProductCard rev11
~~~

The loader reads `generation=8` before calling DB/source. If an invalidation event bumps generation to 9, the loader may put only if generation is still 8 **and** the loaded revision meets the required revision. Check and PUT must be atomic at the shared store (e.g., script respecting key/hash slots in Redis Cluster).

~~~text
observedGeneration = readGeneration(resourceKey)
loaded = loadFromAuthoritativeSource()

atomic:
    if generation == observedGeneration
       and loaded.revision >= minimumRequiredRevision:
        cache.value = loaded
        ACCEPT
    else:
        REJECT
~~~

Revisions must follow a reliable ordering per source contract. DB replicas can lag and return rev10 after rev11 commits; even loaders starting after an event must check source revision.

### 9.6. A Rejected Put Does Not Guarantee the Response Is Fresh

A loader may have received rev10; guarded PUT rejects it, yet the rev10 Java object remains in memory and the API could return rev10. If the endpoint **disallows staleness**, revalidate/refetch or fail per policy **before returning to the caller**.

### 9.7. Cases Where Auto-Delete Should Be Avoided

- Invalid AEAD tag, suspected payload tampering/key compromise.
- Irreplaceable transaction/idempotency/session state.
- Old readers failing on a new schema actively used by newer writers.
- Unverified physical key, cache region, or namespace.
- Evidence preservation needed for security/compliance investigation.
- Source recovery could trigger severe overload without a phased plan.

Depending on the situation, **quarantine/temporary bypass, rolling back readers, or disabling cache usage** is safer than deleting keys en masse.

## 10. Rolling Deploys and Schema Migrations Without Deserialization Storms

### 10.1. Shared Keys Can Experience Write Contention Between Versions

~~~text
Deployment:
  30% JVMs run ProductCard schema v3
  70% JVMs run ProductCard schema v4
  Redis still holds key productCard::t17:42
~~~

Writer v4 writes schema v4 payload; reader v3 fails to decode it and deletes the key; writer v3 writes schema v3 back, and reader v4 fails next. Two JVM cohorts endlessly delete/overwrite the same key. This is a **compatibility protocol bug**, not evidence Redis corrupted storage.

### 10.2. Option A: Versioned Namespaces

~~~text
shop:cache:v3:productCard::t17:42
shop:cache:v4:productCard::t17:42
~~~

Pros:

- v3 readers/writers never collide with v4 format.
- Easy rollback: v3 retains its own cache region.
- Retire v3 via TTL, retention, or scheduled cleanup.

Trade-offs:

- Cold MISS/warmup upon switching namespaces.
- Extra temporary RAM while v3/v4 coexist.
- DB writers must invalidate **all active namespaces** or rely on trusted revision policies.
- Needs source concurrency/rate budgets for cache warming.

**Versioned namespaces only separate formats**; they do not make business data fresher by themselves.
This is a controlled **schema migration** option: split cache keyspaces by codec/schema version and coordinate readers, writers, and invalidations together.

### 10.3. Option B: Dual Readers with a Finite Decoder Registry

~~~text
Reader v4:
    schema v4 -> decode v4.
    schema v3 -> decode v3, migrate to v4 DTO with validation.
    unknown version -> UNSUPPORTED_SCHEMA, never guess.
~~~

When reliable mapping exists, new readers can consume old-schema entries. Still:

- Enforce **codec allowlists** and size limits per version.
- Never drop meaningful fields or invent defaults that break business logic.
- Never deserialize arbitrary classes from payload type metadata.
- Never delete unknown **future schemas** still needed by newer nodes.
- Set a sunset date for v3 support and test rollbacks.
- Emit `decode_version{schema,region}` metrics with finite labels.

### 10.4. Option C: Read Old, Write New, and Migrate Gradually

Reader v4 reads v3, then writes migrated results into the **v4 namespace** within budget—never overwriting v3 while v3 JVMs still need it.

~~~text
GET v4 key
    HIT valid -> use
    MISS -> try read v3
        v3 valid and compatible -> migrate to v4, return
        v3 missing/unsupported -> source load, put v4
~~~

Migrations must avoid stale-fills: if the DB already committed a newer revision, never reuse the v3 snapshot even if it decodes cleanly. Avoid dual-writing every key without invalidating both namespaces and verifying provider compatibility.

### 10.5. Deployment Matrix

| Reader | v3 Bytes | v4 Bytes | Action |
| --- | --- | --- | --- |
| v3 | Valid | May be unreadable | Isolate in v3 namespace |
| v4 reading v4 only | Unreadable | Valid | Separate v4 namespace or migrate |
| v4 dual-reader | Migratable | Valid | Validate revision/schema/scope |
| Future v5 | Design-dependent | Design-dependent | Never auto-delete unknown bytes |

Track `CACHE_UNSUPPORTED_SCHEMA` by app release, serializer version, and cache region. If errors appear only on old apps, **rolling back/rerouting traffic/upgrading readers** often beats wiping the cache.

### 10.6. Pre-Deployment Preparation

- Test the **writer version × reader version** matrix.
- Test `null`/negative markers/enums/optional fields and defaults.
- Pin dependency-compatible `ObjectMapper`, modules, and value serializer settings.
- Check encrypted envelope schemas/versions and supported `keyId`s.
- Check namespace versions and key prefixes across Redis/Caffeine.
- Measure source headroom when part of the v4 keyspace starts cold.
- Cap refreshes/prewarms to prevent stampedes and unbudgeted Redis memory doubling.
- Test commits/invalidations across both v3/v4, plus rollbacks reading legacy keys.
- Plan legacy-region retention and cleanup per storage and security policies.

**Never treat unknown schemas as corrupt and DEL immediately across all JVMs:** that triggers eviction storms between app releases.

## 11. Encrypting Cache Values, Key Rotation, and Deserialization Safety

### 11.1. Not Every Cache Needs Application-Layer Encryption

Redis may sit on a private network with TLS/ACL and infrastructure storage encryption. When applications encrypt payloads due to threat models/PII/tenant isolation, build **codecs with `keyId` and rotation policies**. Never add encryption haphazardly only to lock out reads after deploys.

### 11.2. Safe Key Rotation with Long-TTL Values

~~~text
T0: Writer v1 encrypts with keyId=k1.
T1: Writer v2 starts using keyId=k2 for new entries.
T2: Readers keep both k1 and k2 (with proper permissions) to read old entries.
T3: Gradually re-encrypt or let k1 entries expire.
T4: Retire k1 only after verifying no readable data remains
    per retention/backup/rolling deploy policies.
~~~

If KMS key k1 is **compromised** or must be revoked immediately, keeping k1 alive just for cache hit rates is unsafe. Prioritize security response, invalidation, and fail-closed per policy. For reconstructible caches, **discarding old encrypted entries and fetching from authoritative sources** is safer than clinging to a revoked key.

### 11.3. Decryption Errors Are Not Always Tampering

Causes include:

- Wrong encryption key from environment/tenant mapping bugs.
- `keyId` not yet provisioned on a newly deployed node.
- KMS timeout/unavailable—**not invalid ciphertext**.
- AEAD tag mismatch due to differing AAD, altered raw ciphertext, or wrong key.
- Truncated ciphertext, missing nonce/format.
- Old app lacking new algorithm/provider support.

Classify `KEY_UNAVAILABLE`, `KMS_IO_ERROR`, and `UNSUPPORTED_KEY_ID` separately from `AUTHENTICATION_TAG_FAILED`. **Never delete keys on KMS timeouts**; once KMS recovers, existing entries remain readable.

### 11.4. AEAD Tags Must Be Verified Before Using Plaintext

With AES-GCM or equivalent AEAD, use plaintext only after decryption and tag verification both succeed. Never parse partial plaintext into DTOs on tag failures, and never downgrade to "legacy unencrypted" when bytes declare an encrypted format yet fail.

When building AAD, derive dimensions like tenant, region, schema version, and key identity from **trusted context**, never from arbitrary caller headers. Encryption does not replace authorization; callers still need permissions checked before cache HITs.

### 11.5. Deserializing from Cache Is Also a Trust Boundary

A shared Redis endpoint across services, ACL misconfigurations, or manual writes can feed unexpected bytes into the JVM. Safeguards:

- Avoid Java native deserialization on untrusted bytes.
- Never enable Jackson open default typing across arbitrary subtypes/classes.
- Use typed DTOs/records and deserializers with **allowlisted types**—never resolve classes via `Class.forName` from payloads.
- Bound JSON depth, string/array sizes, and byte lengths.
- Validate enums, currencies, tenants, resources, revisions, and business invariants.
- Never log tokens/PII inside exception messages or raw payloads.
- Partition Redis/ACLs per application when multiple writers exist.
- Enforce retention and RBAC on quarantined raw samples so they do not become unbounded PII stores.
- If repair/fallback calls back to sources, never extract URLs or hosts from untrusted cache bytes: that risks **SSRF**; use configured allowlisted endpoints.

### 11.6. "Decodable" Can Still Be Poisoned

A payload like:

~~~json
{
  "tenantId": "t18",
  "productId": 42,
  "currency": "USD",
  "priceMinorUnits": 999,
  "revision": 11
}
~~~

is valid JSON, yet must never be returned to tenant t17. Validate **semantic scope** and resource identity after deserializing. On mismatch, treat as a security incident rather than just deleting the key and assuming access control is fixed.

### 11.7. KMS/Key Failures Can Cause False Cache-Miss Storms

If all Redis values are encrypted and KMS slows down or goes down, thousands of GETs fail decryption. If code treats every error as corrupt and triggers DELETE + reload, it destroys healthy caches and overloads DB/sources.

Proper policy: circuit breaker on KMS, separate `KMS_UNAVAILABLE` from `AUTH_TAG_INVALID`, do not delete during outages, bounded authoritative fallback/fail closed, and a clean recovery path once the key service returns.

## 12. Fallbacks and Source Protection During Widespread Cache Corruption

### 12.1. Do Not Let One Serializer Bug Take Down the DB

~~~text
T0: 20 JVMs, 10,000 GET requests/second, 95% Redis HIT.
T1: A deployment pushes an incompatible serializer.
T2: 80% of Redis GETs return bytes yet fail decoding.
T3: Every failing request hits DB unboundedly.
T4: DB connection pool exhausts, API p99 and 5xx spike.
~~~

Systems can fail worse *with* a cache than without one because **all callers hit the source simultaneously**. A `CacheErrorHandler` set to "ignore GET decode errors" only **permits proceeding**—it does not protect availability. Pair it with **source bulkheads, rate limiters, circuit breakers, and deadlines**.

### 12.2. Separating Systemic Errors from Single-Key Corruption

| Signal | Hypothesis | First Step |
| --- | --- | --- |
| One key malformed, others normal | Manual bad write or isolated payload | Targeted repair after validation |
| All keys in one region fail post-deploy | Codec/schema incompatibility | Rollback/isolate namespace, avoid mass purge |
| Errors concentrated on one JVM | Node config/serializer/KMS drift | Isolate node, diff versions/secrets/configs |
| All regions on all JVMs fail | KMS/Redis outage or shared config | Investigate infra, limit fallbacks |
| One tenant fails, others normal | Auth scope/keyId/tenant serializer mismatch | Protect tenant isolation |
| Errors only on newly written values | Writer serialization/format bug | Stop bad writer, versioned rollback |
| Key repeatedly corrupts, CAS repair fails | Concurrent writer producing bad bytes | Fix writer, stop retry-deleting |
| DB QPS spikes after cache clear | Stampede/cold-start | Stop broad purges, enforce source limiter |

Hypotheses are not conclusions. Combine traces, app versions, error histograms, and source revisions to steer investigation.

### 12.3. Bound Source Load at All Three Levels

1. **Per-key single-flight:** threads in the same JVM/key await one loader instead of duplicating loads.
2. **Per-service/per-tenant concurrency limit:** bounds total keys concurrently loading from the source in one JVM.
3. **Global quota/shared limiter:** when multiple JVMs share one DB pool or vendor quota, stop each JVM from spending the entire budget.
When many concurrent requests reload a hot key or broken cache region, that is a **cache stampede**. Single-flight per key fails when thousands of distinct keys error together; a global source budget is also required.

~~~text
if cache corrupt:
    attempt repair scheduling once/key/fingerprint

if sourceLimiter.acquireBeforeDeadline():
    sourceResult = load()
    validate + guarded put
else:
    return controlled error / valid stale fallback if permitted

always:
    release permit in finally
    do not cache timeout or 5xx as a valid ProductCard
~~~

Pseudocode is not a built-in Spring API. If rate limiters fail-open across all JVMs during an outage, they stop protecting the DB; define limiter failure behavior per business rules.

### 12.4. Deadlines Must Encompass Cache, Decoding, and Source

Example request with a 200 ms budget:

~~~text
Request total budget: 200 ms
  Redis GET + network: <= 15 ms
  Decode/validate: <= 10 ms
  Repair scheduling: nonblocking, <= 2 ms
  DB/source load: <= 120 ms if budget remains
  Response serialization: remainder
~~~

Milestones are illustrative, not universal config defaults. Never retry Redis GET 5 times × 300 ms and then query DB for 1 second in an API with a 200 ms p99 SLO. Queue waits, fallbacks, retries, source connection acquisition, and response serialization all spend the deadline.

### 12.5. Stale-If-Error Applies Only to Verified Values

~~~text
Copy A: valid decode, sourceRevision=10, freshUntil passed,
        staleUntil still valid, endpoint allows stale.
        -> usable after source failure per policy.

Copy B: JSON parse failed or AEAD tag failed.
        -> no validated domain value to serve stale.

Copy C: valid schema yet tenant t18, caller tenant t17.
        -> security violation; never serve.

Copy D: previously validated in L1, still matching scope,
        yet mandatory revoke/revision webhook arrived.
        -> do not serve if required revision is unmet.
~~~

Never create "error fast-paths" skipping authorization or extending stale windows infinitely. When endpoints need official prices/current permissions, fail closed or read authoritative sources.

### 12.6. Repair Queues Must Be Bounded and Idempotent

Options:

~~~text
Repair job identity:
    cacheName + canonicalKeyFingerprint + observedBytesFingerprint
    + schemaVersion + detectionWindow

Queue policy:
    dedupe per key
    max backlog + backpressure
    retry with exponential backoff and jitter
    bounded attempts + dead-letter/reconciliation
    no concurrent repair storm for same key
    checkpoint only after durable required steps
~~~

If a job stores raw values for compare-and-delete, treat them as **sensitive data** with appropriate retention/ACL/encryption. An older job can execute after the key was already fixed; it must inspect current state before deleting/putting rather than assuming events arrive in order.

### 12.7. Never Negative-Cache Decoder Errors as NOT_FOUND

A corrupted cache entry does not prove a resource is absent. Never store a `NOT_FOUND` marker for 5 minutes just because a deserializer failed or the DB timed out. Negative caching applies strictly to **business conclusions from trusted sources**, with separate TTLs and scopes—never as error handling.

### 12.8. Unavailable Redis and Corrupted Values Need Separate Circuit Breakers/Metrics

When Redis connections time out, opening a cache circuit breaker cuts futile commands. When Redis GETs succeed quickly yet v4 payloads fail to decode on v3 JVMs, a Redis network breaker **does not fix compatibility**.

Separate counters and actions:

~~~text
cache_io_error -> connectivity, timeouts, Redis availability
cache_decode_error -> serializers, payload bytes
cache_schema_unsupported -> reader/writer compatibility
cache_scope_violation -> security
source_fallback_rejected -> capacity protection
source_failure -> authoritative DB/vendor
~~~

Dashboards lumping everything into `cache_miss` obscure root causes and tempt wrong fixes like raising TTLs or adding Redis RAM.

## 13. Observability, Triage, and Metrics to Track Together

### 13.1. Measurement Matrix

| Group | Useful Metrics | Bounds to Enforce |
| --- | --- | --- |
| Cache GET | HIT/MISS/IO_ERROR/DECODE_ERROR by cache name | Never use raw keys as labels |
| Codec | Decode failures by `codecId`/schema version | Finite version set |
| Corruption | Checksum/tag/schema/scope failures | Never log raw ciphertext/plaintext |
| Recovery | Repair attempts, successes, CAS mismatches, retries | Distinguish targeted vs broad |
| Runtime | Redis GET/SET/DEL latency and timeouts | Client-side and Redis server |
| App response | HTTP 5xx, p50/p95/p99, deadline exceeded | Include errored requests |
| Source | DB queries/s, pool waits, p99 | Detect fallback storms |
| Cache memory | Redis `used_memory`/RSS, evictions/expirations | Do not blame memory for all decode failures |
| Caffeine | L1 HIT/MISS, heap usage, GC pauses | Per-JVM |
| Freshness | Revision mismatches, age-at-serve, stale violations | Measure against authoritative source when signaled |
| Security | Tenant/scope mismatches, `keyId` anomalies | Prioritize as incident |
| Deploy | Reader/writer builds and codec versions | Track regressions by release |
| Reconciliation | Queue backlog, oldest corrupt age, repair lag | Track incident length |

If Redis reports high `keyspace_hits` while Spring fails deserializing, **Redis server HIT differs from application-valid HIT**. Measure separately:
- Raw Redis GET hits.
- Application decode/validation successes.
- Valid results meeting freshness/security and actually returned.

### 13.2. Meaningful Hit Rate Formulas

~~~text
valid_cache_hit_rate
   = number_of_valid_and_accepted_cache_hits
     / number_of_cache_lookup_attempts

corrupt_hit_rate
   = number_of_gets_returning_invalid_payload
     / number_of_gets_returning_bytes

source_fallback_rate
   = source_loads_triggered_by_cache_issue
     / overall_source_loads
~~~

Formulas work only when counters share consistent **scopes/outcomes and windows**, without double-counting retried requests. Multi-tier Redis + Caffeine setups should measure per tier. A byte HIT that fails decoding **must never count as a successful business cache HIT**.

### 13.3. PII-Free Error Fingerprints

Instead of logging:

~~~text
ERROR corrupt key=customer:nguyenvana@example.test
value={"token":"secret","address":"..."}
~~~

log:

~~~text
WARN cache_decode_failure
  cacheName=productCard
  codecVersion=4
  errorKind=CACHE_SCHEMA_INVALID
  keyFingerprint=HMAC_digest_truncated
  appBuild=release-2026-12
  payloadSizeBytes=812
  retryDecision=bounded_source_fallback
~~~

`keyFingerprint` must avoid exposing PII via dictionary attacks; for low-entropy/sensitive keys, HMAC with a properly managed secret beats unsalted hashes. Never put full fingerprints into unbounded-cardinality Prometheus labels; keep them in access-controlled traces/logs if permitted.

### 13.4. Alert by Impact Rather Than Single Exceptions

Useful alerts:

- Sharp decode failure rate spike post-deploy, especially > one cache region.
- New app fails while old app still reads the same keyspace.
- KMS key unavailable or AEAD tag failures rising.
- Targeted repair CAS failures rising, indicating concurrent writer mismatch.
- Frequent bounded source fallback rejections, rising DB pool wait or QPS.
- API p99/5xx error budgets degrading on decode paths.
- Stale-read violations, security scope mismatches, or corruption in irreplaceable state.
- Growing repair queue lag, oldest corrupted key age past operational thresholds.

Never treat **0 decode errors** as the sole sign of recovery: skipping cache completely drops decode errors while spiking DB QPS and latency. Verify correctness, source load, and API availability together.

### 13.5. Distinguishing Mass Errors Caused by Rollouts

Correlate across:

~~~text
Cache region: productCard
Writer appBuild: v4
Reader appBuild: v3
Schema in envelope: 4
Reader maximum supported schema: 3
First failure: exact start of canary rollout
Redis GET latency: normal
DB/source QPS: rising due to fallback
~~~

Most likely an **incompatible reader**, not a Redis network error. Actions may be rolling readers forward, splitting namespaces, or halting the new writer; **increasing Redis memory** will not fix the mismatch.

### 13.6. Do Not Average p99 Across JVMs

One node with a codec mismatch can suffer terrible p99 while 19 others look fine. Averaging per-node p99 masks the overall request distribution tail. Use raw histograms/observations across identical routes/statuses/workloads, surfacing affected nodes/builds and failed requests distinctly.

### 13.7. Bounding Investigation Data

Retaining raw corrupted bytes for forensics helps yet creates PII/secret/licensing risks. If necessary:

- Quarantine in encrypted, access-controlled storage.
- Keep minimal samples, short TTL retention, and data-owner approval.
- Never send payloads to public telemetry or paste into insecure tickets.
- Audit access to evidence and enforce deletion policies.
- For suspected tampering, preserve evidence before broad cleanup per incident procedures.

**Automated repair and security investigation are not the same process**; never design auto-heal to erase traces of a potential attack.

## 14. Integration Testing: Injecting Corrupt Data and Forcing Races

### 14.1. Codec Unit Tests Differ from Cache Integration Tests

| Test Layer | Verifies | Does Not Prove Alone |
| --- | --- | --- |
| `CacheValueCodec` unit test | Version/format/schema/scope/limits/decrypt handling | Redis key prefixes, Spring proxies |
| Spring `@Cacheable` integration | `CacheErrorHandler`, GET/PUT, source load | Redis networking/Cluster if mocked |
| Redis/Testcontainers | Raw value corruption, TTL, wrong types, serialization | Multi-JVM concurrency if single context |
| Two-process integration | Shared Redis, CAS-delete, and guarded put | Full production load |
| Staging fault/chaos | Redis outage, KMS outage, source failure, rolling deploys | Production SLOs if traffic unrepresentative |
| Security tests | Cross-tenant, malformed payloads, untrusted type metadata | Authorization policy if everything mocked |

Never rely on an in-memory `MapCache` fake to claim Redis Lua scripts are atomic or Redis Cluster multi-key operations are safe. Conversely, codec unit tests can run cleanly with crafted bytes without Redis to catch mapping bugs cheaply and deterministically.

### 14.2. Codec Tests Should Cover Happy and Failure Paths

~~~text
valid v4 JSON -> decodes ProductCard v4 cleanly.
valid v3 JSON + explicit migration -> valid v4 mapping.
unknown schema v5 -> UNSUPPORTED_SCHEMA, no auto-DEL.
truncated JSON -> MALFORMED_BYTES.
missing required currency -> SCHEMA_INVALID.
invalid enum or negative price -> SEMANTIC_INVALID.
t18 payload under trusted tenant t17 -> SCOPE_VIOLATION.
wrong typeId in productCard region -> TYPE_MISMATCH.
raw bytes > maxRawBytes -> RESOURCE_LIMIT.
compressed payload expands > maxDecompressedBytes -> RESOURCE_LIMIT.
invalid AEAD tag -> AUTHENTICATION_FAILED, no partial plaintext.
KMS timeout -> KMS_UNAVAILABLE, do not assume corrupted ciphertext.
valid old keyId within rotation window -> decodes cleanly.
revoked keyId -> fail closed or specialized policy.
~~~

Decoders must treat **all bytes** from cache as potentially invalid input. Test CPU/heap/nesting bounds using small amplification payloads; avoid real PII or real secrets in test fixtures.

### 14.3. Testcontainers Redis: Seeding a Key with Broken JSON

Skeleton example with Redis Testcontainers and Spring Boot; requires imports, `ProductQueryService` bean, mock/fake repository, and configured `CacheErrorHandler` policy.

~~~java
@Testcontainers
@SpringBootTest
class CorruptRedisCacheIntegrationTest {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate rawRedis;
    @Autowired ProductQueryService query;

    @Test
    void corruptJsonDoesNotBecomeSuccessfulCacheHit() {
        String physicalKey =
            "shop:cache:v4:productCard::t17:42";

        // Isolated test Redis, NOT production Redis.
        rawRedis.opsForValue().set(
            physicalKey, "{broken-json",
            Duration.ofSeconds(30));

        // Policy 1 (strict): expect decode exception.
        // Policy 2 (explicit fallback): expect source load,
        // then valid cached result. Pick ONE policy per design.
        // Assert outcome, source call count, and corrupt metric.
    }
}
~~~

The image tag illustrates a pinned test Redis version, not a claim of latest release. `StringRedisTemplate` injects UTF-8 bytes through its string serializer; for binary/encrypted blobs, use a byte-oriented test writer to avoid mangling payloads. Real tests must include **concrete assertions** matching the chosen policy rather than leaving comment skeletons.

### 14.4. Testing `@Cacheable` and `CacheErrorHandler` Through Spring Proxies

Standard scenario:

~~~text
1. Seed productCard::t17:42 with malformed bytes.
2. Reset repository read counter and cache error metrics.
3. Call ProductQueryService via Spring bean, not `new`.
4. If policy ignores GET decode errors:
     repository called exactly once, no flood;
     response holds validated source DTO;
     repair queue holds job or entry safely fixed.
5. Call again after repair:
     HIT valid; repository counter stays flat.
6. If policy is strict:
     proper exception propagated with zero data leaks.
7. Verify GET error count differs from MISS count.
~~~

Test `CacheErrorHandler` separately on PUT, EVICT, and CLEAR errors. Especially verify **post-commit EVICT failures** are never silently marked successful when strict freshness is required.

### 14.5. Testing Compare-and-Delete When Another Writer Fixed the Key

~~~text
Initial: Redis key = corrupt bytes X.

Thread A:
    GET X; decoder confirms corrupt.
    signal seenCorrupt.
    wait continueRepair.

Thread B:
    wait seenCorrupt.
    SET same key = valid bytes Y (rev12).
    signal continueRepair.

Thread A:
    execute compare-and-delete(key, expected=X).

Expected:
    result == 0.
    GET key still holds Y, decodes cleanly.
~~~

Control case:

~~~text
Initial: Redis key = corrupt bytes X.
No other writer.
compare-and-delete(key, expected=X) -> result == 1.
Redis GET key -> nil.
~~~

Use `CountDownLatch`/barriers with timeouts rather than random `Thread.sleep`. Unconditional `DEL` in the first case fails the test—precisely catching the race. Scripts must compare exact raw binary bytes, not reserialized JSON.

### 14.6. Testing Stale-Fill with Generation Guards

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

// Pseudocode in test adapter:
long epoch = coordinator.readGeneration("t17", 42L);

ProductCard rev10 = fakeSource.loadRevision(42L, 10);
loadedOld.countDown();

if (!allowPut.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}

boolean stored = coordinator.putIfGenerationMatches(
    "t17", 42L, epoch, rev10);
~~~

The coordinating thread waits on `loadedOld`, commits rev11 and advances generation, then opens `allowPut`. Expect `stored=false` and subsequent reads not serving rev10 outside freshness contracts. `coordinator` is a custom abstraction, **not a built-in `RedisCacheManager` API**. If policy demands fresh responses, assert the loader does not return rev10 when its put is rejected.

### 14.7. Component Fault Injection

| Incident | How to Test | Expected |
| --- | --- | --- |
| Redis GET timeout | Test network proxy blocks connection | CACHE_IO_ERROR, bounded fallback/fail |
| Redis SET OOM | Test Redis `noeviction` + memory pressure | No false put success |
| Wrong Redis key type | Seed list/hash at expected string key | WRONGTYPE classified, never blind DELETE |
| JSON v3 vs reader v4 | Seed legacy payload / two-client rollout | Migration or namespace isolation |
| Unknown future schema | Seed v5, reader v4 | Never delete valid future-version entries |
| KMS unavailable | Fake KMS timeout | Never treat ciphertext as corrupted |
| AEAD tag mismatch | Flip a bit in test ciphertext | Integrity fails, no plaintext returned |
| Decompression bomb | Small bounded compressed payload | Blocked before OOM |
| DB down + corrupt value | Fake source timeout | Never return corrupt or placeholder values |
| Source replica lag | Loader reads rev10, required rev11 | Never repopulate rev10 |
| 20 JVMs fail decoding together | Multi-process load | DB/source QPS stays in budget |
| Expired key | Wait out test TTL with timeout | MISS, never counted as corrupt |
| Cached null/negative marker | Seed valid marker | Never confuse 404 with decode failure |
| Tenant mismatch | Seed t18 under t17 key | Never return value, security metric |
| Post-commit EVICT error | Simulate Redis write failure | Durable retry/incident per policy |

Never inject `FLUSHALL`, `CONFIG SET maxmemory`, network partitions, or malformed critical states into production or shared Redis environments. Use sandboxes with fake secrets, controlled traffic, and rollbacks.

### 14.8. Two-Instance and Rolling Schema Compatibility Tests

A test with two independent JVMs:

~~~text
JVM A (v3) and JVM B (v4) share Redis:
    A writes ProductCard v3.
    B reads with migration policy or v4 prefix.
    A must not delete B's v4 keys.
    B rolls back/forwards per plan without key thrashing.

After a key corrupts:
    both JVMs detect it within a short window.
    only repair attempts within budget execute.
    CAS-delete never wipes the value fixed by the other node.
    source fallback QPS remains stable.
~~~

A single `@SpringBootTest` with two threads in one JVM **does not** prove multi-process behavior, especially with Caffeine L1 or process-local single-flight. Separate connection factories, Spring contexts/processes, and simulate deployment skew directly.

### 14.9. Evaluating Results Beyond "Tests Passed"

In addition to assertions, record:

- Percentage of requests with `HIT_VALID`/`CACHE_CORRUPT`/`CACHE_IO_ERROR`.
- Peak DB/source load during failure and duplicate load count.
- p95/p99 and 5xx/timeouts before, during, and after the fault.
- Repair queue max lag, CAS-delete success/mismatch rates.
- Stale read/scope violations.
- Redis memory and JVM heap/GC under abnormal payloads.
- Keys needing migration and peak RAM while two namespaces coexist.
- Whether rollback stops faulty writers and recovers caches safely.

A test asserting only `redis.delete(key)==true` is insufficient: it could "pass" while wiping out a newly repaired valid value.

## 15. Runbook: Handling Undecodable Cache Data Incidents

### 15.1. Step 0 — Protect Data and Access Controls

When detecting `CACHE_SCOPE_VIOLATION`, abnormal AEAD tag failures, or corrupted idempotency/payment/authorization state:

1. Stop serving suspicious values; fail closed if policy dictates.
2. Isolate suspected writers/readers or throttle affected cache paths.
3. Preserve evidence in a controlled investigation channel.
4. Audit Redis ACLs, key management, codec configs, and app permissions.
5. Never auto-purge all keys before determining incident/security scope.

Never trade security for cache hit rates. For reconstructible public ProductCards, handling can be lighter while still honoring authoritative sources and access scopes.

### 15.2. Step 1 — Identify Which Layer Failed

```mermaid
flowchart TD
    A["API error or wrong value"] --> B{"Which tier failed?"}
    B -- "Caffeine L1" --> C["Key/type/mutable object/local loader"]
    B -- "Redis/Spring Cache" --> D{"Did Redis GET return bytes?"}
    B -- "Hibernate L2" --> H["RegionFactory/provider-specific diagnostics"]
    D -- "No, timeout" --> I["Network/Redis/KMS availability; do not delete key"]
    D -- "Yes, decode failed" --> F["Codec/schema/version/authentication"]
    F --> V{"Incompatible reader or corrupted value?"}
    V -- "Reader version" --> R["Fix release or namespace"]
    V -- "Single corrupted key" --> P["CAS-targeted repair"]
    V -- "Many keys/security" --> Q["Incident/quarantine, stop bad writer"]
```

A Spring `@Cacheable` HIT skips ORM; a Caffeine L1 HIT skips Redis. Never start with `FLUSHALL` before knowing which tier holds bad data.

### 15.3. Step 2 — Investigate Scope and Timeline

- Is the failure on one key, one cache name, one tenant, one JVM, or cluster-wide?
- Did Redis GET succeed, time out, or return `WRONGTYPE`?
- Is the failure JSON schema, binary codec, unknown enum, KMS timeout, or invalid AEAD tag?
- Did a serializer/schema rollout or encryption key rotation happen right when errors started?
- Do writers/readers on every JVM share `codecId`, key prefix, DTO type, and serializer config?
- Is the source DB/vendor available and permitted to supply sufficiently fresh reads?
- Do errors occur only on old readers while new writers write a new schema?
- Do cache keys include full tenant, locale, currency, and permission scope?
- Are repair jobs duplicating, exceeding source QPS, or overwriting newer values?
- Must raw bytes be preserved for forensics under retention/PII constraints?

### 15.4. Step 3 — Mitigate Impact Before Restoring

1. Throttle/roll back writers producing bad values; keep readers compatible with stored keys.
2. During KMS outages, never delete valid ciphertexts; apply breakers/valid fallbacks.
3. For Redis transport errors, fix network/connections instead of serializer repairs.
4. Bound source fallbacks, retries, cache warming, and in-flight repair jobs.
5. Avoid clearing entire namespaces; broad operations can trigger DB stampedes.
6. For irreplaceable state, follow business recovery/ledger/incident workflows.
7. Enforce explicit timeouts and source budgets per endpoint; never retry infinitely.

### 15.5. Step 4 — Choose the Fix Matching the Root Cause

| Cause | Resolution | What to Avoid |
| --- | --- | --- |
| Single truncated JSON value | CAS-delete exact raw bytes, bounded reload | Blind DEL after stale GET |
| New schema incompatible with old readers | Route readers by version, v4 namespace | Old readers deleting v4 keys |
| One node has wrong serializer | Fix config, isolate writer node | Purging Redis to mask config drift |
| Missing KMS `keyId` | Provision/rotate per policy | Bypassing AEAD tag |
| KMS timeout | Fail or bounded fallback; keep ciphertext | Treating all encrypted entries as corrupt |
| Tenant mismatch | Security incident, fix key/auth, targeted invalidate | Serving cross-tenant values |
| Bad writer keeps writing bad bytes | Stop writer, roll back | Infinite delete-and-warm loops |
| Redis OOM/evictions | Capacity/admission limits | Extending stale TTLs indefinitely |
| DB revision newer than cache | Guarded refresh from fresh-enough source | Returning stale data just because it decodes |
| Corrupted idempotency record | Audited business recovery | Deleting record and re-running transaction |

### 15.6. Step 5 — Verify Recovery

- Previously failing keys now return HIT_VALID or clean MISS.
- v3/v4 readers in rolling deploys honor compatibility contracts.
- `CACHE_VALUE_DECODE` drops while **DB/source QPS stays within budget**.
- API p95/p99, 5xx, timeouts, and rate limits return to SLO.
- Repair queue backlog/lag clears, and CAS mismatches are accounted for.
- Zero stale reads beyond freshness bounds or cross-tenant violations.
- Old/new KMS `keyId`s operate within rotation windows; no invalid tags bypassed.
- Tested that new writer commits and old loaders do not stale-fill after repair.
- Wait through at least one relevant TTL/refresh cycle before closing incidents when appropriate.

### 15.7. Quick Symptom Lookup Table

| Symptom | Hypothesis | Check |
| --- | --- | --- |
| Redis has bytes yet API 500s | Decode/schema failure | Serializer and byte metadata |
| All keys fail post-deploy | Codec incompatibility | Reader × writer build matrix |
| One tenant fails | Scope/`keyId` mapping bug | Trusted tenant context |
| KMS timeout triggers decoder error | Misclassified error | KMS availability |
| Repaired key corrupts again | Bad writer still active | Trace SET origins/versions |
| PUT fails while source GET works | Redis OOM/serialization | Redis error replies |
| DB queries explode | Unbounded fallback | Loader counts, pool waits |
| Caffeine returns stale | L1 missed invalidation | Coherence state and revisions |
| Repair wipes new copy | TOCTOU without compare-delete | Latch race test |
| DTO parses cleanly yet wrong price | Missing semantic validator | Currency/tenant/revision |
| High HIT yet stale data | Hit metric miscounting | Valid-hit and freshness |
| Logs leak plaintext | Unredacted logging | RBAC/retention controls |

### 15.8. Postmortem Must Evaluate Both Correctness and Performance

~~~text
Timeline:
    rollout, first decode failure, impact, mitigation, recovery.

Root cause:
    writer v4 wrote JSON payloads into reader v3's namespace.

Blast radius:
    affected cache regions, tenants, endpoints, JVM builds.

Customer impact:
    errors, stale responses, authorization/scope risk.

Load impact:
    fallback DB QPS, p99, Redis/KMS behavior, evictions.

Why missed:
    absent codec compatibility tests, no canary metrics.

Recovery:
    namespace isolation, bounded reloads, CAS delete, rollback.

Prevention:
    dual-reader strategy, source limiters, alerts, secure samples.
~~~

A cache incident is resolved not just when deserialization exceptions stop appearing, but when **served data is accurate, sources stay stable, and access-control failures are never hidden**.

## 16. Comprehensive Practice Exercise: Recovering a Corrupted ProductCard Cache

### 16.1. Context

A Spring Boot API runs three JVMs, using optional Caffeine L1 and Redis L2 for product display cards. DB is the authoritative source; data must isolate by tenant. Two application versions run concurrently during a rolling deploy.

~~~text
ProductCard(
    trustedTenantId,
    productId,
    locale,
    currency,
    priceMinorUnits,
    sourceRevision
)

GET   /products/{id}/card?locale=vi-VN&currency=VND
PATCH /products/{id}/price

Redis namespaces:
    shop:cache:v3:productCard::...
    shop:cache:v4:productCard::...
~~~

Some Redis keys contain v3 JSON, some contain v4 DTOs; one key was truncated during a manual write, and one key was encrypted with an old `keyId`. A writer committed Product42 rev11 while a loader on JVM B still holds snapshot rev10.

### 16.2. Business and Operational Constraints

- `ProductCard` is for **display only**, never for final checkout pricing.
- Tenant t17 must never receive t18's value.
- TTLs/freshness must follow explicit contracts; never serve stale indefinitely.
- A broken key may be deleted and reloaded **only once confirmed to be auxiliary cache**.
- Idempotency/payment/permission state must never be auto-deleted under the same policy.
- Redis outages, KMS outages, schema incompatibilities, and malformed bytes must emit distinct metrics.
- Multiple JVMs must not overload DB limits during repairs.
- Codec errors must never silently turn business method exceptions into cache misses.
- During rolling deploys, old readers must never delete valid entries of new readers.

### 16.3. Specific Tasks

1. **Define cache contract:** source of truth, TTL, stale budget, retention, cacheability, and data classes forbidden from auto-repair.
2. **Canonical key:** tenant, product ID, locale, currency, projection, and schema namespace; zero raw access tokens or PII.
3. **Value envelope:** `schemaVersion`, `typeId`, `sourceRevision`, `tenantScope`, `fetchedAt/freshUntil`, codec ID, and optional encryption `keyId`.
4. **Decoder:** typed JSON parser validating required fields, enums, currency, prices, tenant, resource, and revision.
5. **Resource bounds:** raw/decompressed sizes, ratio, nesting, and deadline; write a small compressed payload bomb test.
6. **Spring tier:** configure `RedisCacheManager` typed serializers, versioned prefixes, and `CacheErrorHandler` policies per region/operation.
7. **Error taxonomy:** distinguish MISS, expiry, IO timeout, malformed bytes, unsupported schema, KMS unavailable, auth tag failure, semantic invalidity.
8. **Targeted repair:** use exact raw bytes CAS-delete via Lua; verify entries updated by newer writers are never deleted.
9. **Guarded refill:** combine generation/required revision to reject a rev10 loader writing after rev11 commits.
10. **Response correctness:** if puts are rejected, read paths revalidate or fail instead of blindly returning stale rev10.
11. **Source protection:** rate limiter/bulkhead and per-key single-flight; test 100 requests on one broken key and 100 distinct broken keys.
12. **Key rotation:** test encrypting with k1/k2; KMS timeouts must differ from AEAD authentication tag failures.
13. **Compatibility:** run v3/v4 side by side, verifying namespaces and migrations avoid purge loops.
14. **L1 consistency:** after fixing Redis keys, Caffeine on sibling JVMs does not serve wrong revisions beyond bounds.
15. **Security:** test wrong-tenant payloads, untrusted polymorphic metadata, and ensure zero raw JSON logging.
16. **Fault injection:** Redis timeout, SET OOM, wrong Redis type, corrupted JSON, unknown schema v5, DB outage.
17. **Runbook:** write emergency procedures for a single broken key vs an entire broken region post-deploy.
18. **Report:** prove zero data leaks, zero invalid data served, and DB QPS/latency within budget.

### 16.4. Results Table to Fill with Real Measurements

| Metric | No Cache | Valid Redis HIT | Corrupt Redis + Recovery | Redis + Caffeine L1 |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Measure | Measure | Measure | Measure |
| API errors/timeouts | Measure | Measure | Measure | Measure |
| DB read QPS/p99 | Measure | Measure | Measure | Measure |
| Application-valid HIT | N/A | Measure | Measure | Measure by tier |
| Redis raw GET HIT/MISS | N/A | Measure | Measure | Measure |
| Decode/schema/integrity failures | N/A | Measure | Measure | Measure |
| Cache network/IO errors | N/A | Measure | Measure | Measure |
| Repair attempts/CAS mismatches | N/A | Measure | Measure | Measure |
| Source fallback rejected | N/A | Measure | Measure | Measure |
| Redis memory/evictions | N/A | Measure | Measure | Measure |
| JVM heap/GC | Measure | Measure | Measure | Measure |
| Stale/tenant scope violations | Measure | Measure | Measure | Measure |
| Repair lag/oldest corrupted entry | N/A | Measure | Measure | Measure |

Do not fabricate measurements. Run on isolated Redis and use two processes for multi-JVM concurrency tests. Compare under identical offered load, key distribution, TTLs, and DB capacity; never drop errored requests when computing p99/availability.

### 16.5. Self-Assessment Questions

- How does Redis GET returning bytes that fail deserialization differ from a Redis MISS?
- Do TTL expiration or memory evictions equate to a corrupted entry?
- Is a value that parses into a DTO yet belongs to another tenant a HIT_VALID?
- How can `schemaVersion` and `sourceRevision` differ?
- Why must both raw size and decompressed size be bounded?
- Does an unkeyed checksum guarantee payload authenticity?
- If an AEAD tag fails, can partial plaintext still be parsed?
- Does a KMS timeout prove ciphertext is corrupt and needs DEL?
- Does changing DTO fields/enums in a rolling deploy create "false corruption"?
- Can a typed JSON serializer read every legacy entry?
- Why should unrestricted polymorphic deserialization never be enabled?
- Does Spring `CacheErrorHandler` automatically delete corrupted keys when GET exceptions are ignored?
- Does a `@Cacheable` HIT run the method body or authorization inside it?
- Why should a global error handler never swallow all EVICT errors?
- Do Caffeine local HITs perform JSON deserialization per lookup like Redis?
- Does repairing Redis L2 automatically refresh Caffeine L1 on other JVMs?
- Why is `GET X; DEL key` a racy operation?
- Which exact bytes must Lua compare-and-delete compare against?
- CAS-delete protects key deletion, yet does it stop stale-fills from old loaders?
- When a guarded put is rejected, can the API still return a stale object?
- Why should reader v4 avoid immediately deleting unknown schema v5?
- By what mechanism can a widespread KMS outage become a DB outage?
- What source fallback limits are needed across 20 JVMs?
- Is a corrupted value eligible to serve under `stale-if-error`?
- When the DB is unavailable, what must an access-decision endpoint do?
- Which metric separates Redis raw HITs from application-valid HITs?
- Is a single-JVM `@SpringBootTest` enough to prove distributed repair/race safety?
- What evidence confirms the cache recovered **without sacrificing correctness**?

**Conclusion:** Within **Fault Tolerance**, handling **corrupted or undecodable cache data** begins by separating **MISS, stale, malformed values, schema incompatibilities, cache I/O errors, and source failures**. Values must be verified for version, codec, scope, revision, byte bounds, and cryptographic integrity before serving. For reconstructible caches, targeted repair requires **compare-and-delete** to avoid deleting fresh entries, **generation/revision guarded puts** to block stale-fills, and **bounded source fallbacks** to avoid DB stampedes. Never blindly delete keys, never ignore every exception, and never serve corrupted or cross-tenant ciphertexts. Spring Cache, Caffeine, and Redis supply building blocks yet do not guarantee multi-JVM safety or key rotation by themselves. Track **application-valid HITs, decode failures, source QPS, API p95/p99, repair lag, memory, and freshness** together so DATA_CACHING cuts latency and source load while preserving **correctness, freshness, and capacity**.
