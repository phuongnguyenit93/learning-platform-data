# Keyspace Design and Serialization Formats

## Learning Objectives

In the **Redis for Caching** chapter of the **DATA_CACHING** module, this lesson focuses on two decisions that directly impact distributed cache performance and correctness: **naming Redis keys to accurately identify data** and **choosing byte/value formats so application versions read and write compatibly, safely, and operably**.

After this lesson, you can:

- Design Redis keys including **application, environment, domain, data type, tenant, business parameters, and key schema version** without mixing scopes.
- Canonicalize key components, avoiding **key collisions**, overly long keys, sensitive data leaks, and uncontrolled cardinality.
- Choose **String, Hash, Set, Sorted Set** organizations suited to read, update, and expiration needs; understand atomicity limits across multiple keys.
- Use **hash tags in Redis Cluster** appropriately and avoid funneling all traffic into one hash slot.
- Compare **JSON, binary codecs (Protocol Buffers/MessagePack/CBOR), and primitive strings** by size, latency, compatibility, and debuggability.
- Design payload envelopes carrying **schemaVersion, sourceVersion, freshness metadata, and data status**; establish migration rules for rolling deploys.
- Implement examples using **Java, Spring Data Redis, StringRedisTemplate, Spring Cache, and Caffeine L1** with controlled keys/serializers.
- Build tests covering key stability, serializer round-trips, TTLs, decode errors, tenant isolation, invalidation, and multi-version compatibility.
- Measure **key length, payload bytes, memory/evictions, serialization latency, origin QPS, Redis p95/p99**, and correctness for optimization.

## 1. Why are key schemas and serialization a contract?

Redis stores **keys as byte sequences**, while values depend on the Redis data type. Redis does not inherently know that these two keys refer to the same product:

```text
product:123
catalog:prod:tenant-42:product:123
```

Nor does Redis inherently know that these two JSON byte sequences represent different versions of the same DTO:

```json
{"price": 1090000}
{"priceMinor": 1090000, "currency": "VND", "schemaVersion": 3}
```

When multiple pods, services, or application versions share Redis:

- Two codebases can **overwrite the same key** using incompatible value formats.
- A cache key missing tenant/locale can **serve wrong data** across users.
- A new serializer may fail to read payloads from older deployments.
- Key names containing emails or tokens can **leak sensitive data** through logs/monitoring.
- Filter/search keys built from arbitrary parameter order create duplicate cache entries for the same query.
- Overly long keys and large payloads increase RAM, network, latency, and cost.
- Invalidation using wrong prefixes or versions leaves stale entries behind.

Therefore, two contracts must be designed together:

1. **Key contract:** *what* exact entity is identified, in which scope, and under which schema version?
2. **Value contract:** *what* data do the bytes at that key represent, from which source version, encoded with which codec, and valid until when?

```mermaid
flowchart LR
    A[Normalized request] --> B[Versioned key builder]
    B --> C[Redis key bytes]
    D[Source snapshot and metadata] --> E[Versioned serializer/codec]
    E --> F[Redis value bytes]
    C --> G[(Redis cache)]
    F --> G
    G --> H[Deserialization and validation]
    H --> I[Serve or handle miss/error]
```

**No single key naming convention or serializer fits every system.** Design must align with data sensitivity, tenant scope, query needs, lifetimes, Redis Cluster, cache capacity, and independent deployability.

## 2. From logical identity to physical Redis key

A logical identity might look like:

```text
Application: catalog
Environment: prod
Data kind: product-detail
Tenant: tenant-42
Product code: SKU-123
Key schema version: k3
```

Illustrative Redis key:

```text
catalog:prod:product:detail:k3:tenant-42:SKU-123
```

A commonly useful convention:

```text
<application>:<environment>:<domain>:<resource>:<keySchemaVersion>:<scope>:<identity>
```

The `:` character is merely a **team-chosen delimiter**; Redis does not parse keys into meaningful segments. Other delimiters work, provided they are **stable, unambiguous, and consistent across writers, readers, and invalidators**.

### 2.1. Role of each component

| Component | Example | Why is it needed? |
| --- | --- | --- |
| Application/service | `catalog` | Prevents collisions across services sharing Redis |
| Environment | `prod` / `staging` | Prevents mixing test and production caches |
| Domain | `product` / `price` | Separates lifecycles and value types |
| Resource/view | `detail` / `search` | Distinguishes single-record caches from query results |
| Key schema version | `k3` | Allows key structure changes on contract updates |
| Tenant/scope | `tenant-42` | Isolates data and permissions by scope |
| Logical identity | `SKU-123` | Concrete identifier canonicalized per domain |

**Never treat prefixes as an access control mechanism.** Redis ACLs, network access, application authentication/authorization, and key isolation still require dedicated configuration. Prefixes only reduce collisions and ease administration.

### 2.2. A domain key suite

```text
catalog:prod:product:detail:k3:tenant-42:SKU-123
catalog:prod:product:stock:k2:tenant-42:SKU-123
catalog:prod:price:by-sku:k4:tenant-42:SKU-123:VND
catalog:prod:search:result:k5:tenant-42:6e2f...digest
catalog:prod:category:list:k3:tenant-42:electronics:page-1
```

These keys may need different TTLs, invalidation rules, and serializers. Do not share one cache name/value type merely because all relate to products.

### 2.3. Keys are byte sequences, not directories

Redis has no real directory tree at `catalog:prod:product`. Running `DEL catalog:prod:product` **does not delete child keys**. Redis deletes only that exact matching byte key if present.

Prefix searches use `SCAN MATCH` within appropriate bounds, which is an **enumeration tool**, not a transactional operation for bulk invalidation.

## 3. Collision-free key design: canonicalization

Directly concatenating user inputs:

```text
key = tenantId + ":" + productId
```

becomes ambiguous when `:` appears inside components:

```text
tenantId="a:b", productId="c"  -> a:b:c
tenantId="a",   productId="b:c" -> a:b:c
```

When components are unconstrained, **two distinct identities can map to the same key**.

A key builder must specify:

1. **Unicode/case policy:** are SKUs case-sensitive? Is tenant ID a normalized UUID?
2. **Delimiter/escaping:** allow `:` inside segments or encode segments reversibly?
3. **Null/empty:** does `null` differ from empty string?
4. **Length:** bound input and key length; reject multi-MiB keys from requests.
5. **Ordering:** for filters/searches, identical parameter sets must yield identical keys regardless of input order.
6. **Versioning:** if canonicalization logic changes, must key schema version bump?

### 3.1. Two segment-encoding strategies

**Strategy A: validate against a restricted character set**

If tenant/SKU may only contain `[A-Za-z0-9_-]`:

```text
tenant-42
SKU_123
```

reject segments containing characters outside contract. This is human-readable and optimal when IDs genuinely follow such formats.

**Strategy B: length-prefixed encoding**

If IDs are arbitrary UTF-8 strings, a delimiter-safe encoding is:

```text
len_utf8 + "_" + base64url(utf8_bytes)
```

For instance, encode each segment separately rather than splitting raw input by `:`. **Base64 does not secure data**; it only ensures stable byte representation.

### 3.2. Java code for a validating key builder

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class RedisKey {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");

    private RedisKey() {}

    private static String segment(String input) {
        Objects.requireNonNull(input, "segment");
        if (!ID.matcher(input).matches()) {
            throw new IllegalArgumentException("invalid key segment");
        }
        return input;
    }

    public static String productDetail(
            String environment, String tenantId, String sku) {
        return "catalog:" + segment(environment)
                + ":product:detail:k3:"
                + segment(tenantId) + ":"
                + segment(sku);
    }
}
```

Example:

```java
String redisKey = RedisKey.productDetail(
        "prod", "tenant-42", "SKU-123");
// catalog:prod:product:detail:k3:tenant-42:SKU-123
```

This code is for **strictly formatted IDs**. If real SKUs contain `:`, spaces, or Unicode, never silently strip characters, as doing so can collapse two distinct IDs into one. Update the contract or use explicit encoding.

### 3.3. Canonicalization does not always mean lowercasing

If the source distinguishes `SKU-A` from `sku-a`, forcing all SKUs to lowercase causes **key collisions** and returns wrong data. Normalize case only when the domain confirms identifiers are case-insensitive.

Similarly, Unicode NFC/NFKC, whitespace trimming, or URL normalization can alter ID semantics. Canonicalization must match the **source's identity contract**, not an arbitrary set of rules.

## 4. Tenant, locale, permissions, and display version scopes

A cache key cannot carry only the record ID. It must reflect every input influencing the **returned result**.

For example, a product detail response may depend on:

- Tenant and tenant's inventory warehouse.
- Content locale/language.
- Currency and price rounding policy.
- Role/permission group or visibility scope.
- API/transform version if response schemas differ.
- Experiment/feature flag variants if they alter output.

A key might look like:

```text
catalog:prod:product:view:k5:tenant-42:SKU-123:vi-VN:VND:public
```

If responses are personalized or per-user restricted, **never** replace `public` with a shared value when content depends on the user. You can:

1. Put a **normalized permission scope** in the key if cardinality is controllable.
2. Cache **public data portions** and apply per-user permissions after reading cache.
3. Skip caching sensitive results in shared tiers if isolation is hard to guarantee.

### 4.1. Tenant leakage risk

```text
product:SKU-123
```

causes bugs if tenant A and tenant B share an SKU with different prices/policies. Redis does not know `tenantId` from the request; readers must build proper keys and deserialization validation should verify scope.

**Never place raw access tokens, session cookies, emails, phone numbers, or sensitive data into keys.** Keys can appear in logs, traces, memory diagnostics, SCAN, monitor, and backups according to system access rights.

### 4.2. Hashing does not automatically hide PII

With small/guessable input sets, `SHA-256(email)` or `SHA-256(phone)` can still be dictionary-attacked. If mapping a sensitive identity to a key is truly required, consider **managed-secret HMAC**, key rotation, and audit policies; better yet, use source-issued **opaque IDs**.

Do not confuse a digest used to shorten query keys with a data anonymization mechanism.

## 5. Keys for queries, filters, searches, and pagination

When a query result depends on many parameters, concatenating raw query strings easily produces unstable keys.

These two requests may be equivalent:

```text
?category=phone&sort=price_asc&page=1&brand=A&brand=B
?brand=B&brand=A&page=1&sort=price_asc&category=phone
```

If brand order carries **no business meaning**, canonicalization should map them to the same representation. Conversely, if filter order matters, never sort automatically.

A logical query identity should capture:

```json
{
  "tenantId": "tenant-42",
  "categoryId": "phone",
  "brandIds": ["A", "B"],
  "sort": ["price", "asc"],
  "page": 1,
  "pageSize": 20,
  "locale": "vi-VN",
  "currency": "VND",
  "visibility": "public",
  "searchIndexVersion": 17
}
```

Before hashing:

1. Select all fields affecting output; include every one.
2. Normalize data types: numbers, booleans, nulls, strings, and timezones.
3. Sort **field names** deterministically.
4. Sort sets **only when order is meaningless**.
5. Normalize default values, pagination, and cursors.
6. Serialize the canonical form with a deterministic UTF-8 encoder.
7. Compute the digest and combine with the key schema version.

Example physical key:

```text
catalog:prod:search:result:k5:tenant-42:sha256-9f3a...
```

Digesting canonical queries **shortens keys and avoids special characters**, rather than replacing collision checks or security policies. With full SHA-256, accidental collision probability is negligible; if truncating digests, calculate sufficient length for expected key count and acceptable risk.

### 5.1. Java example computing a digest from canonical bytes

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class QueryKeyDigest {
    public static String sha256Hex(String canonicalJson) {
        try {
            byte[] input = canonicalJson.getBytes(StandardCharsets.UTF_8);
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(input);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
```

`HexFormat` requires a supporting Java version (such as Java 17). This method **does not automatically produce canonical JSON**; if input JSON varies in field order or encoding, digests still differ. Canonicalize structured data before calling.

### 5.2. Key cardinality and "what to cache?"

Free-text search queries, hundreds of filters, and endless pages/cursors can generate millions of one-hit-wonder keys. Even with great serialization, low hit rates waste RAM and evict hot keys.

You should:

- Cap maximum page numbers, page sizes, lifetimes, and result sizes.
- Skip caching rare queries or oversized results lacking clear benefit.
- Use `maximumSize` in Caffeine L1 and proper eviction policies in Redis L2.
- Track distinct keys, hit rates by query class, and memory/evictions.
- Invalidate by group/generation when query membership/ranking changes instead of pattern-deleting individual keys.

## 6. Redis Cluster: hash tags and atomicity boundaries

Redis Cluster partitions keys into hash slots. For multi-key commands or Lua scripts needing atomic access across **multiple keys**, related keys generally must map to the **same hash slot**.

Redis uses the substring inside the first valid `{...}` pair as the **hash tag** when computing slots. Example for a product aggregate:

```text
catalog:prod:product:{tenant-42:SKU-123}:data
catalog:prod:product:{tenant-42:SKU-123}:meta
catalog:prod:product:{tenant-42:SKU-123}:lock
```

These keys share tag `tenant-42:SKU-123`, placing them in the same slot per Redis Cluster rules. This supports scripts checking `sourceVersion` in metadata before updating data in the same slot.

### 6.1. When should hash tags be used?

- A group of keys genuinely needs atomic reads/updates as **one aggregate**.
- A Redis script must verify generation and payload across keys of one entity.
- Multi-key operations contracted to run within one slot.
- Clearly scoping coordinated resources.

### 6.2. Never funnel all keys into one global hash tag

```text
catalog:prod:{all}:product:SKU-1
catalog:prod:{all}:product:SKU-2
catalog:prod:{all}:product:SKU-999999
```

Everything lands in **one slot**, creating a hot shard and defeating cluster load distribution. Co-locate **only small groups genuinely needing joint operations**, never entire namespaces just for "convenient Lua scripting".

### 6.3. Key schema changes can affect topology

Changing:

```text
product:{tenant-42:SKU-123}:data
```

to:

```text
product:{tenant-42}:SKU-123:data
```

is a major shift: every product of a tenant moves to one slot, risking hotspots. Key naming is not just formatting; it drives **routing, balance, latency, and feasibility of multi-key atomic operations**.

### 6.4. Lua and multiple keys

Scripts must declare accessed keys via `KEYS` per Redis contract; never dynamically build Redis key names from `ARGV` to sneak in cross-slot operations. In Redis Cluster, test key slots and `CROSSSLOT` errors against your actual topology.

Even when Redis executes atomically inside one slot, that is **not a transaction spanning databases, brokers, JVM Caffeine, and Redis**.

## 7. Choosing Redis data types by update pattern

Redis supports multiple structures. Serializers and key schemas must consider **which Redis value type** is stored.

| Redis type | Cache example | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **String** | A complete JSON/Protobuf DTO | Simple `GET`/`SET`, atomic snapshot replace | Modifying one field usually requires re-serializing whole payload |
| **Hash** | Metadata or fields of an aggregate | Per-field `HGET`/`HMGET`/`HSET`, easy separate version check | Disjoint field calls can produce inconsistent snapshots |
| **Set** | Group ID sets or reverse dependencies | `SISMEMBER` membership, union/intersection | Unordered; cardinality/TTL must be controlled |
| **Sorted Set** | Rankings/top-N or priority scores | Range queries by score/rank, score updates | Changing score ordering and freshness needs proper invalidation |
| **List/Stream** | Queues or related event logs | Structured sequence operations | Not a default store for simple snapshot caches |

### 7.1. One JSON String or multiple Hash fields?

**String snapshot**:

```text
SET catalog:prod:product:detail:k3:tenant-42:SKU-123
    <serialized ProductEnvelope>
    EX 300
```

Advantage: one `GET` reads **one snapshot payload**; one `SET` replaces the whole value. Fits when readers usually consume the full DTO.

**Hash**:

```text
HSET catalog:prod:price:{tenant-42:SKU-123}:data
     sourceVersion 42
     priceMinor 1090000
     currency VND
PEXPIRE catalog:prod:price:{tenant-42:SKU-123}:data 300000
```

Advantage: individual field reads, Lua version comparison inside the Hash. Yet if `HSET` and `PEXPIRE` are two separate commands, there is an **intermediate gap** if the client crashes. When atomicity of payload + version + TTL is mandatory, use an appropriate script/transaction.

**TTL note:** a Hash is still one Redis key. Key-level TTL is the simple, common, manageable model; field-level expiration depends on Redis version, so do not assume every environment supports or benefits from field TTLs.

### 7.2. Do not assume Redis Hash always uses less memory than JSON String

A small Hash can use compact internal Redis encodings depending on thresholds/config, yet field names, data types, overhead, and access patterns decide real cost. Benchmark **bytes/value, memory usage, serialization CPU, command counts, and network round trips**.

Pick Redis types by **actual read/write paths**, not just ease of manual inspection in `redis-cli`.

## 8. TTL, eviction, and key lifecycle are part of the key contract

A complete key schema should document:

- **Owner and readers:** which service writes, which only read?
- **Key builder:** identity construction and invalid-input handling.
- **Redis type/serializer:** JSON String, Hash fields, or binary.
- **TTL:** start time, hard freshness deadline, and negative-result handling.
- **Max size/value budget:** are oversized results cached?
- **Invalidation:** which events invalidate the key?
- **Versioning:** how `keySchemaVersion` and payload `schemaVersion` evolve.
- **Observability:** hit/miss, size, staleness, codec errors.
- **Migration:** during new deploys, how are old entries handled?

### 8.1. Writing value with TTL in one operation

With Redis String:

```redis
SET catalog:prod:product:detail:k3:tenant-42:SKU-123 "{\"schemaVersion\":3,\"sourceVersion\":42}" EX 300
```

This illustrates a Redis String command with a **300-second TTL bound to the same SET operation**. In real apps, payloads should be produced by a serializer and passed as parameters rather than string-concatenating/quoting JSON in command text.

If a client calls `SET key value` followed by a separate `EXPIRE key 300` and crashes midway, the key can persist **without a TTL** longer than intended. Prefer atomic-TTL write APIs or appropriate transactions/Lua.

### 8.2. Reads should not accidentally extend source age

A plain `GET` does not reset TTL. If an app uses `GETEX` to read while updating expiry, that is a **TTL extension decision** requiring an explicit contract. Never turn every cache hit into a full-TTL reset when data must expire against a hard freshness bound from source commit.

Similarly, copying a Redis L2 value into Caffeine L1 with a full L1 TTL can extend data age unless source deadlines/versions are carried over.

### 8.3. Capacity eviction is independent of TTL

Redis can evict entries under `maxmemory` policy pressure even with long TTLs remaining. Policy choices like `allkeys-*` or `volatile-*` govern which keys are eviction candidates per configuration; never assume Redis always retains entries until expiry.

When Redis is shared across workloads, one cache namespace can suffer evictions triggered by entries from another namespace sharing the same memory pool.

### 8.4. TTL does not guarantee immediate post-update correctness

Price v41 with 5 minutes of TTL left becomes wrong the instant DB commits v42. You need event invalidation, `sourceVersion`/generation, or revalidation per contract. TTL is an **intended time bound**, not a multi-system consistency protocol.

## 9. Invalidation by namespace, group, and version

Suppose Product `SKU-123` changes price. Beyond the detail key, invalidation may target:

```text
catalog:prod:product:detail:k3:tenant-42:SKU-123
catalog:prod:price:by-sku:k4:tenant-42:SKU-123:VND
catalog:prod:search:result:k5:tenant-42:<digest>
catalog:prod:category:list:k3:tenant-42:electronics:page-1
```

Invalidation paths must know **all cache keys dependent on source data**, not just delete the detail key.

### 9.1. Do not use `KEYS prefix*` as a default invalidation strategy

`KEYS` scans the entire keyspace in a way that can severely impact a busy Redis instance. `SCAN` is better suited for **incremental cursor-based enumeration**, yet:

- `SCAN` does not guarantee a "fixed snapshot" of the keyspace under concurrent writers.
- It can return duplicates; code must tolerate duplicates.
- `COUNT` is a hint, not a guaranteed items-per-call limit.
- Scanning across shards/cluster requires handling topology.
- Enumerating then deleting is not a transaction and does not fix stale refills if old loaders rewrite keys.

Never design correctness mechanisms requiring scanning and deleting millions of keys instantly.

### 9.2. Generation/group namespaces

For query results with many variants:

```text
Control: catalog:prod:search:tenant-42:category-electronics:generation = 18
Data:    catalog:prod:search:k5:tenant-42:category-electronics:g18:<digest>
```

Upon invalidation, bump the generation idempotently; readers only query the new generation. Old-generation keys expire via TTL or get cleaned up safely.

**Limitation:** generation must be read consistently within freshness SLAs; resetting or losing the control key can revert readers to an old generation. Duplicate update events must not `INCR` unboundedly, and races between loaders and invalidation must be guarded.

### 9.3. Key version differs from sourceVersion

Distinguish at least these numbers:

| Field | Example | Definition |
| --- | --- | --- |
| `keySchemaVersion` | `k3` in key name | Version of **key naming/scoping** |
| `payload.schemaVersion` | `3` | Version of **payload/DTO format** |
| `sourceVersion` | `42` | Update order guaranteed by **data source** |
| `generation` | `18` | Cache/group generation for invalidation |

Never use `schemaVersion=3` to claim data is newer than `sourceVersion=42`. A v3 payload can hold very old source data.

## 10. Serialization: Redis stores bytes, the application owns the schema

**Serialization** turns typed application data into byte sequences for Redis. **Deserialization** must verify bytes match the expected type/schema before reaching business logic.

```text
ProductSnapshot (Java)
       |
       v
serialize(codec, schema)
       |
       v
Redis bytes (key-value)
       |
       v
deserialize + validate
       |
       v
ProductSnapshot (Java in another pod or new version)
```

Questions to answer:

1. Will payloads be read by **Java and other languages**?
2. Is direct human debugging in Redis needed?
3. What are the average and p95/p99 value sizes?
4. Will schemas evolve during rolling deployments?
5. When fields are added, renamed, or retyped, what must old parsers do?
6. Is there sensitive data or untrusted objects in the payload?
7. Can the serializer instantiate arbitrary types from input? Are size/depth limits enforced?
8. On decode failures, does the app **skip cache with controlled fallback** or fail closed?

Never choose a serializer just for a short config line. A serializer is an **inter-version communication contract across application releases**.

## 11. Comparing common formats

| Format | Advantages | Limitations/Warnings | Best Fit |
| --- | --- | --- | --- |
| **UTF-8 String** | Very simple; `GET`/`SET` | Insufficient for multi-field aggregates without conventions | Counters, flags, opaque IDs |
| **UTF-8 JSON** | Readable/debuggable, cross-language, flexible schema | Larger than some binary codecs; needs type/precision contracts | General DTO caches |
| **Protocol Buffers** | Clear schema definition, compact, cross-language | Requires `.proto` management, versioning, lower manual debuggability | Large values/high QPS, multi-language |
| **MessagePack/CBOR** | Compact binary representation, structured data support | Must manage codec and library compatibility rules | High-volume payloads prioritizing byte reduction |
| **Redis Hash fields** | Per-field reads/edits, easy direct inspection | Not an arbitrary object serializer; must manage field schema/atomicity | Small aggregates, version metadata |
| **Native Java serialization** | Seems convenient for Java objects | Coupled to Java/classes/`serialVersionUID`, security risks on untrusted bytes | Generally avoid for shared Redis caches |

### 11.1. JSON does not guarantee compatibility automatically

Old payload example:

```json
{"id":"SKU-123","price":1090000}
```

New payload:

```json
{"id":"SKU-123","priceMinor":1090000,"currency":"VND","schemaVersion":3}
```

If a new reader only looks for `priceMinor` without migration/defaults, it misreads old payloads. If an old reader rejects unknown fields or misinterprets unit changes, it fails too.

**Being valid JSON to parse does not mean business semantics are understood.** Changes to units, currencies, nullability, or defaults can be riskier than field renames.

### 11.2. Binary codecs are not automatically version-safe

Protocol Buffers supports schema evolution when respecting field numbers and compatibility rules, yet changing field meanings or reusing field numbers incorrectly still corrupts reader interpretation.

For any codec, maintain **contract tests** across old/new versions and a rollout plan.

### 11.3. JSON vs. binary: choose by workload

If a payload is 500 bytes and Redis network latency is 2 ms, saving 100 bytes may have negligible per-request impact. At 100,000 calls/sec with 100 KiB values, binary codecs/compression can cut network traffic substantially.

Measure **end-to-end serialization CPU, heap allocations, network bytes, Redis memory, p95/p99**, and operational complexity. Never assume binary is always faster in every scenario.

## 12. Versioned payload envelopes with freshness and metadata

One clean pattern separates a **common envelope** from the **business payload**:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:05:00Z",
  "status": "FOUND",
  "payload": {
    "sku": "SKU-123",
    "priceMinor": 1090000,
    "currency": "VND",
    "name": "Mechanical Keyboard"
  }
}
```

Fields should have explicit contracts:

- `schemaVersion`: lets readers parse the payload properly.
- `sourceVersion`: update ordering **per entity and source**.
- `sourceUpdatedAt`: source-emitted timestamp (if trustworthy), not Redis write time.
- `validUntil`: business freshness limit/hard deadline if applicable.
- `status`: FOUND, NOT_FOUND, or another explicit value state.
- `payload`: value matching this type's schema.

### 12.1. NOT_FOUND is neither null nor timeout

Negative cache example:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 55,
  "status": "NOT_FOUND",
  "validUntil": "2026-12-05T03:00:20Z",
  "payload": null
}
```

`NOT_FOUND` is valid only when the source confirms the item does not exist. `SOURCE_TIMEOUT`, `RATE_LIMITED`, `PERMISSION_DENIED` must never silently become NOT_FOUND; doing so returns wrong results and masks source outages.

### 12.2. Monetary, time, and integer types

- **Money:** prefer `priceMinor` as an integer in minor currency units or a fixed-scale decimal string; avoid uncontrolled binary floats for transactional math.
- **Timestamps:** ISO 8601 with timezone, or epoch millis/nanos with explicit unit and UTC.
- **Source version:** if using 64-bit integers, JavaScript readers may lose precision above `2^53-1`; finalize contracts before serializing.
- **Nullables:** distinguish missing fields, null fields, zero, and "unknown" when required.
- **Enums:** when readers see a new enum value, define a fallback or fail-safe contract.
- **Collections:** distinguish ordered lists from unordered sets; never auto-sort business-ordered lists.

### 12.3. Do not use Java class names as a public contract

Payloads embedding full class names like `com.company.internal.ProductPrice$V3` couple caches to Java packages/refactors and pose security risks if parsers permit broad polymorphic type resolution. Prefer **allowlisted schema/type IDs**, or explicitly typed serializers per cache.

## 13. Java: JSON serialization with concrete DTOs and StringRedisTemplate

The Java example below uses Spring Data Redis `StringRedisTemplate` and Jackson `ObjectMapper` for **one fixed value type**. Keys come from a canonical builder; the serializer stores UTF-8 JSON text. This is illustrative code requiring imports/dependencies, exception mapping, timeouts, metrics, and project config verification.

### 13.1. Immutable DTO for cache

```java
public record ProductCacheValue(
        int schemaVersion,
        long sourceVersion,
        String tenantId,
        String sku,
        long priceMinor,
        String currency,
        long validUntilEpochMillis
) {}
```

This avoids storing arbitrary ORM object graphs. `priceMinor` and `validUntilEpochMillis` have explicit types/units; before caching, verify the DTO combines **payload + version from the same source snapshot**.

### 13.2. Read/write adapter

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductRedisCache {
    private static final int SCHEMA = 3;

    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final Clock clock;

    public ProductRedisCache(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            Clock clock) {
        this.redis = redis;
        this.mapper = mapper;
        this.clock = clock;
    }

    public Optional<ProductCacheValue> read(
            String environment, String tenantId, String sku) {
        String key = RedisKey.productDetail(
                environment, tenantId, sku);
        String json = redis.opsForValue().get(key);

        if (json == null) {
            return Optional.empty();
        }

        try {
            ProductCacheValue value = mapper.readValue(
                    json, ProductCacheValue.class);

            if (value.schemaVersion() != SCHEMA
                    || !tenantId.equals(value.tenantId())
                    || !sku.equals(value.sku())
                    || value.validUntilEpochMillis() <= clock.millis()) {
                return Optional.empty();
            }
            return Optional.of(value);
        } catch (JsonProcessingException | IllegalArgumentException error) {
            // Metric decode_error; fall back to source per policy.
            // Do not blindly DEL because a new writer may have just updated it.
            return Optional.empty();
        }
    }

    public boolean write(
            String environment, ProductCacheValue value)
            throws JsonProcessingException {

        if (value.schemaVersion() != SCHEMA) {
            throw new IllegalArgumentException("unsupported schema");
        }

        long remainingMs = value.validUntilEpochMillis() - clock.millis();
        if (remainingMs <= 0) {
            return false;
        }

        long ttlMs = Math.min(300_000L, remainingMs);
        String key = RedisKey.productDetail(
                environment, value.tenantId(), value.sku());

        String json = mapper.writeValueAsString(value);
        redis.opsForValue().set(key, json, Duration.ofMillis(ttlMs));
        return true;
    }
}
```

**What this example protects:**

- Keys carry schema version, tenant, and SKU.
- Reader parses a specific DTO, verifying schema, identity, and hard deadline.
- Redis TTL never exceeds remaining hard deadline (max 5 minutes in example).
- Decode errors are not auto-treated as NOT_FOUND; adapter reports miss/fallback for upper layers to decide.
- Avoids blind entry deletion on parse error because another writer may have just written a newer entry.

**What this example does not yet protect:**

- `write` currently performs an **unconditional SET without comparing `sourceVersion`**. A v41 loader finishing after v42 can still regress the cache under concurrent writers. Conditional publishing/Lua/versioned keys are needed if stale-refill prevention is required.
- `read` maps JSON decode failures to empty for fallback illustration, whereas production needs metrics/alerts and may choose fail-closed for sensitive data.
- No limits on JSON size, depth, or cache key count; admission limits must be added.
- Redis timeouts/connection failures are not `JsonProcessingException` and must be classified and handled separately by callers.
- If data is personalized by role/locale/currency, those scopes must appear in the key and/or be validated on read.
- Code assumes Java record support and Jackson record deserialization; verify actual versions. `ObjectMapper` must be configured consistently and never mutated across threads at runtime.

### 13.3. When must versions be compared atomically?

When writers on the same key can load source snapshots out of order:

```text
T1 Loader A reads v41, stalls
T2 Source commits v42
T3 Loader B reads and SETs v42
T4 Loader A SETs v41
```

Unconditional `SET` lets v41 replace v42. With a Redis Hash holding `sourceVersion` and `payload`, Lua can atomically **compare versions before writing**. Once a key is DELeted or evicted, however, the `sourceVersion` inside the data key vanishes; preventing stale refills post-invalidation requires a separate reliable generation/tombstone/watermark.

Serialization and key contracts **do not replace a consistency protocol**.

## 14. Spring Cache and RedisCacheManager: explicit serializer control

`@Cacheable` can be used with Redis, yet the actual key prefix and value serializer are governed by `CacheManager`.

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductCacheValue find(String tenantId, String sku) {
    return repository.loadProductCacheValue(tenantId, sku);
}
```

If services share a cache name with differing key generators, multiple code versions can read/write mismatched namespaces. **Test the actual generated physical keys** instead of guessing from annotations.

### 14.1. Example configuring a typed cache value

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Bean
RedisCacheManager redisCacheManager(
        RedisConnectionFactory connectionFactory) {

    RedisCacheConfiguration productConfig =
            RedisCacheConfiguration.defaultCacheConfig()
            .computePrefixWith(name -> "catalog:prod:"
                    + name + ":k3:")
            .serializeKeysWith(
                    RedisSerializationContext.SerializationPair
                    .fromSerializer(new StringRedisSerializer()))
            .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                    .fromSerializer(
                        new Jackson2JsonRedisSerializer<>(
                            ProductCacheValue.class)))
            .entryTtl(Duration.ofMinutes(5));

    return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                    Map.of("product-detail", productConfig))
            .build();
}
```

This is a **configuration-guidance example**, dependent on your exact Spring Data Redis/Jackson API versions. Real code needs `@Configuration`, Redis connection setup, key conversion, and verification of generated keys.

**Points to verify:**

- The custom prefix combines with **cache name** and Spring-generated key; it does not match `RedisKey.productDetail` above unless intentionally aligned.
- The `ProductCacheValue` serializer is specifically typed; **never apply that global serializer to all cache types**. Query/list caches may need separate serializers.
- `entryTtl(5m)` starts **when the Redis entry is written**, not automatically preserving remaining hard freshness if the source value was already old. If per-entry TTL is needed, consider custom write paths or supported mechanisms.
- During rolling deploys, old readers may fail to understand new payloads; coordinate prefix/key schema versions and migration with serializers.
- Do not assume configuring multiple cache names creates **L1 Caffeine → L2 Redis**. Spring Cache abstraction needs dedicated adapters/coordinators for multi-tier caching.
- With Spring proxies, self-invocation bypasses the interceptor, causing unexpected cache hit/miss behavior.

### 14.2. Why avoid native Java deserialization for shared caches?

Java object serialization-based serializers:

- Bind bytes to class names, `serialVersionUID`s, and internal Java layouts.
- Are unreadable from other languages and hard to debug across multi-version deploys.
- Carry security risks when deserializing untrusted data, especially with arbitrary class instantiation.

Prefer clear DTO/value schemas, type-allowlisted serializers, and restricted polymorphism. **Never enable broad Jackson default typing** just to parse a multi-class cache without assessing security risks.

### 14.3. When one cache holds multiple value types

Some teams store product details, prices, lists, and error markers under one cache name. This easily causes type and schema errors. Instead:

- Split cache names by domain/type and TTL policy.
- Use an envelope with an allowlisted `typeId` and `schemaVersion` if multiple types are genuinely required.
- Never deserialize into `Object.class` trusting a `@class` field supplied by Redis bytes.
- For multi-language codecs, establish clear schema registries/contract tests.

## 15. Managing schema evolution and rolling deployments

Suppose `k2` is running with JSON schema v2 and you want to move to `k3` and schema v3. During rolling deploys, old and new pods coexist.

### 15.1. Types of changes

| Change | Potentially compatible? | Strategy |
| --- | --- | --- |
| Adding optional JSON field | Yes, if old readers ignore unknown fields | Test old/new readers and defaults |
| Renaming `price` to `priceMinor` | Not by default | New version, explicit migration/dual-read |
| Changing unit from VND to cents | Dangerous without version/unit | Change schema, new contract |
| Changing type String to Hash | No | New key namespace version |
| Changing key delimiter/canonicalization | No | New `keySchemaVersion` |
| Changing view/query TTL | Yes, though old entries keep prior TTL | Invalidation/transition plan |
| Upgrading Protobuf schema | Yes, per compatibility rules | Golden samples and compatibility tests |
| Changing tenant scope | Isolation risk | New namespace; never reuse old keys blindly |

### 15.2. Controlled namespace switching

```text
Phase A: old pods -> read/write k2
Phase B: new pods -> read/write k3 (initial cold cache)
Phase C: rolling deploy finishes
Phase D: k2 expires via TTL or is safely cleaned up
```

Advantage: old pods never misread new value types. Drawback: k3 starts cold and can spike origin QPS; ensure single-flight, rate limiters, controlled prewarming, and Redis capacity headroom.

### 15.3. Conditional dual-read

A new application can try k3 then fall back to k2 to reduce cold starts **only if** the k2 reader is compatible and data satisfies freshness/tenant/permission rules. When upgrading k2 to k3:

1. Decode the old payload using a **well-defined old codec**.
2. Verify schema/`sourceVersion` and hard deadline.
3. Transform to the new DTO in a controlled step.
4. Write k3 with **remaining TTL**, never granting fresh source age.
5. Never regress a newer k3 value that may have appeared concurrently.

Never dual-read blindly across price-unit, access-permission, or key-scope changes; when compatibility cannot be proven, accept bounded cold misses.

### 15.4. Do not let old keys live forever

After migration, old namespaces need TTLs and cleanup plans. Never run `KEYS k2:*` on large production systems for uncontrolled mass deletion. For background cleanup, use rate-limited batched SCAN with safety policies, or let old keys expire naturally.

Monitor memory and old-key counts so migrations do not push Redis past `maxmemory`.

## 16. Serializing large payloads: compression and allocation

Some caches hold long search results. When values are large, codecs and compression affect:

- **Redis used memory:** value bytes + key/data-structure overhead.
- **Network bytes:** transfer between pods and Redis.
- **CPU:** serialization, deserialization, compression, decompression.
- **Heap allocations:** byte arrays, JSON strings, DTO objects.
- **p95/p99:** tail latency under GC, network, or CPU saturation.

### 16.1. Compression strategy

Payloads above a threshold (e.g., several KiB) can be compressed when benefits are measured. However, include an explicit **format marker/codec version** so decoders know how to decompress.

```text
value bytes:
  magic + codecVersion + compressionFlag + compressedPayload
```

Never guess the entire contract from "bytes look like gzip". When codecs change, old readers must handle them or switch namespaces.

### 16.2. Size traps and zip bombs

Never decompress untrusted bytes without output size/depth limits. A tiny compressed payload can expand enormously and cause OOM. Enforce:

- Raw value byte limits prior to deserialization.
- Decompressed byte limits.
- JSON depth, collection length, and string size limits.
- Decoder timeouts/CPU budgets.
- `decode_error` metrics and circuit breakers.

### 16.3. A rough size estimate

Suppose 500,000 entries; average key 75 bytes:

```text
Average JSON payload    = 350 bytes
Raw key+value/entry     = 75 + 350 = 425 bytes
500,000 × 425           = 212,500,000 bytes ≈ 212.5 MB
```

If binary payload drops to 160 bytes:

```text
Raw key+value/entry     = 75 + 160 = 235 bytes
500,000 × 235           = 117,500,000 bytes ≈ 117.5 MB

Raw bytes saved         = 95 MB, roughly 44.7% reduction
```

**This calculates raw key/value bytes only**, omitting Redis object overhead, allocator fragmentation, expiry metadata, replication buffers, persistence, TCP, and auxiliary structures. Never use 117.5 MB as an exact `used_memory` forecast. Measure under real workloads.

## 17. Data security and access control

Key/value design cannot be separated from security.

### 17.1. Never put secrets inside key names

Avoid:

```text
catalog:prod:user:alice@example.com:token:eyJhbGci...
```

Keys easily leak in:

- Debug/error logs, messages, and traces.
- `SCAN`, monitor, or operational support tools.
- Backups, snapshots, and Redis access scopes.
- High-cardinality metrics if mis-logged.

Use opaque resource IDs and standard scopes. Even when Redis sits in a private network, enforce ACLs/permissions and retention policies.

### 17.2. Values are also data requiring protection

If payloads contain PII, sessions, or entitlements, control:

- Appropriate Redis ACLs/TLS/network isolation.
- Per-service/tenant read/write permissions and data minimization.
- TTLs and purge policies upon personal data deletion.
- Encryption of sensitive data if threat models require it; contracted key encryption/rotation.
- Never log full payloads on deserialization failures.
- Never embed sensitive info in exception messages or metric labels.

Binary serialization or base64 **is not encryption**.

### 17.3. Decoders must accept only known schemas

A cache payload must never select arbitrary Java classes to instantiate based on user-controlled fields. Use fixed DTO serializers, type allowlists, and validation. On unsupported versions/schemas, treat entries as contract errors or controlled misses, never guessing or silently converting sensitive values.

## 18. Redis observability for namespaces and serializers

Design metrics alongside the key schema:

| Metric | Question |
| --- | --- |
| **Cache hit/miss by domain/key schema** | Are new keys achieving target hit rates? |
| **Redis `keyspace_hits`/`misses`** | How is the server serving lookups (Redis-wide)? |
| **Serialized value bytes p50/p95/p99** | Which payloads are oversized? |
| **Key length bytes p95/max** | Is canonicalization creating overly long keys? |
| **Serialize/deserialize duration** | Is the codec consuming excessive CPU/p99? |
| **Decode/schema mismatch errors** | Are new/old readers incompatible? |
| **Unknown-version errors** | Are old payloads or deployment mismatches present? |
| **Redis GET/SET latency** | Is network/Redis adding response latency? |
| **Redis `used_memory` / `evicted_keys`** | Are key/value sizes exceeding budget? |
| **Expired keys / TTL distribution** | Are values living for intended lifetimes? |
| **Origin calls/s and single-flight duplicate loads** | Are migrations/evictions pushing load to source? |
| **Invalidation lag and stale served** | Is the new namespace maintaining consistency? |
| **Per-shard/slot load and hot keys** | Are hash tags creating cluster hotspots? |
| **Old-key namespace bytes** | Are migrations bloating memory long-term? |

### 18.1. Redis INFO reflects the server, not an app's isolated hit rate

`INFO stats` reports Redis-wide `keyspace_hits`/`keyspace_misses`. These counters span multiple services, command types, and metadata lookups.

To measure the **catalog cache**'s `L2 conditional hit rate`, instrument the Redis adapter per logical lookup:

```text
l2_attempts = l2_hits + l2_misses + l2_errors
l2_hit_rate_among_successful = l2_hits / (l2_hits + l2_misses)
l2_error_rate = l2_errors / l2_attempts
```

If there are zero L2 attempts in a window, the rate is **N/A**, never defaulting to 100%. Never treat Redis server INFO as one cache name's isolated hit metric on shared Redis.

### 18.2. Low-cardinality labels

Attach:

```text
cache_name, domain, environment, tier, codec, schema_version, outcome
```

with bounded value sets. **Never** put individual `cacheKey`, `tenantId`, `userId`, query digests, or emails into high-cardinality metric labels. When debugging one key, use sampled logs/traces with redaction and proper access control.

### 18.3. Inspecting a key directly during incidents

```redis
TYPE catalog:prod:product:detail:k3:tenant-42:SKU-123
TTL catalog:prod:product:detail:k3:tenant-42:SKU-123
MEMORY USAGE catalog:prod:product:detail:k3:tenant-42:SKU-123
```

These illustrate inspecting one key with proper authorization. `MEMORY USAGE` estimates Redis memory for the key per command/config semantics, not raw payload bytes alone. Never run `KEYS *` on large production systems just to count keys.

Prefix-scoped `SCAN` with throttling/rate limits can support sampling analysis, while avoiding frequent full-keyspace scans under high Redis load.

## 19. Testing key builders and serializers with golden samples

A key/value contract is stable when **multiple application versions produce identical keys and read payloads per agreed policy**.

### 19.1. Golden tests for keys

```text
Input:
  environment = prod
  tenantId    = tenant-42
  sku         = SKU-123

Expected key:
  catalog:prod:product:detail:k3:tenant-42:SKU-123
```

Cases to test:

- SKU with disallowed characters: **intentionally reject**, do not silently normalize.
- Empty/null `tenantId`: reject.
- Two distinct IDs must never produce the same key.
- Key builders across Java service A and service B yield identical output.
- Keys across different environments must differ.
- Keys across different tenants must differ.
- Keys differing in locale/currency/visibility when affecting responses must differ.
- Key schema versions k2/k3 must differ.
- Very long inputs must not generate unbounded keys.

### 19.2. Serializer round-trips

```text
DTO v3 -> serialize -> bytes -> deserialize -> DTO v3
```

Verify:

- Monetary integers/decimals retain full precision.
- Timezone/epoch units are preserved.
- Vietnamese Unicode strings suffer no encoding corruption.
- null/absent/default fields stay distinct per contract.
- Collections keep ordered/unordered semantics.
- Unknown `schemaVersion` is handled fail-safely.
- Corrupt bytes and oversized payloads do not trigger OOM.
- Negative NOT_FOUND is never mistaken for source timeout.
- No unsafe Java polymorphic typing exists.

### 19.3. Compatibility matrix

| Writer | Reader | Expected |
| --- | --- | --- |
| v2 JSON | v2 app | Reads correctly |
| v2 JSON | v3 app | Reads via migration/adapter or intentional miss |
| v3 JSON | v2 app | Read only if contract permits; otherwise separate k3 namespace |
| k2 physical key | k3 app | Dual-read only after verifying schema, freshness, tenant |
| New binary codec | Old JSON reader | Never write new bytes into old key while old reader cannot decode |
| Corrupt Redis value | Any reader | Decode error counted; fail-safe/fallback, never treat as NOT_FOUND |

### 19.4. Testing real Redis and Redis Cluster

Java unit tests cannot replace integration tests:

- `SET` commands include TTL; keys are never accidentally immortal.
- Generated keys match prefix and `StringRedisSerializer` produces identical bytes.
- Redis Hash/JSON serializers round-trip properly.
- Hash tags on keys needing multi-key atomicity actually land in the same slot.
- Cross-slot operations are rejected or follow designed fallbacks.
- Redis timeouts: application separates ERROR from MISS.
- Eviction/expiration: source loads remain bounded.
- Rolling deploy: old and new pods do not overwrite incompatible serializers.

## 20. Common mistakes and how to avoid them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing `product:123` across services | Key collisions across apps/environments | Namespace by app/env/domain |
| Missing tenant/locale in key | Data leaks/mixups or wrong language/price | Scope all inputs affecting output |
| Concatenating raw segments with delimiters | Two identities can collide on same key | Unambiguous validation/encoding |
| Auto-lowercasing all IDs | Collisions if source is case-sensitive | Follow identity contract |
| Putting emails/tokens into keys | Data leakage via logs/SCAN/backups | Opaque IDs, data minimization |
| Hashing un-canonicalized queries | High miss rates for identical queries | Deterministic canonical JSON before digest |
| Caching all arbitrary queries | Cardinality, RAM/eviction spikes | Admission, TTL, size limits |
| Hash tag `{all}` for all keys | Redis Cluster hot slot | Tag per aggregate needing atomicity |
| Online invalidation via `KEYS prefix*` | Blocking/high-load risk | Events/group generations, rate-limited SCAN if appropriate |
| Mixing String/Hash on the same key | WRONGTYPE or decode failures | Explicit Redis type and schema version |
| Separate `SET` then `EXPIRE` | Crash between commands leaves immortal key | SET with EX/PX or atomic script |
| Reader grants full TTL on every L2 hit | Extends source data age | Remaining hard TTL/`validUntil` |
| Versioning keys without payloads | Reader mis-parses when DTO changes | Payload `schemaVersion` and tests |
| Versioning payloads without keys | Old pods misread new bytes | Separate k2/k3 namespaces when incompatible |
| Storing native Java serialized objects | Class coupling and deserialization risks | Explicit DTO codecs, restricted types |
| Broad Jackson polymorphic typing | Unsafe deserialization | Fixed types/allowlists |
| Unbounded compressed output | OOM risk | Size/depth limits |
| Unspecified double money in JSON | Precision/unit errors | Integer minor units or decimal schema |
| Comparing `sourceVersion` inside evicted data | Old refreshes can resurrect | Separate generation/watermark/tombstone |
| Judging JSON fast/slow by intuition | Optimizing the wrong bottleneck | Benchmark actual bytes/CPU/latency |
| Raw cache keys in metric labels | Extreme cardinality explosion | Low-cardinality labels |
| Ignoring Redis errors in hit rate | Artificially rosy dashboards | Track error rates and fallbacks separately |

## 21. Namespace and codec design checklist before deployment

1. **Define cache contract:** logical value, owner, readers, sensitivity, and freshness SLA.
2. **Choose namespace:** app, environment, domain, view, and stable key schema version.
3. **Include full scope:** tenant/locale/currency/permissions or separate public vs. private data.
4. **Canonicalize identity:** validation, escaping, canonicalization, null handling, length limits.
5. **Choose Redis type:** String snapshots, Hash fields, Set/Sorted Set for dependencies or rankings.
6. **Account for Cluster:** key hash slots and hash tags **only when** multi-key atomicity is needed.
7. **Choose serializer:** JSON/Protobuf/MessagePack/CBOR by multi-language needs, throughput, debugging, and memory.
8. **Define payload schema:** `schemaVersion`, value type, `sourceVersion`, timestamps, status, units.
9. **Select TTLs:** SET with expiry, hard deadlines, positive/negative TTLs, and `maxmemory` policy.
10. **Design consistency:** event invalidation, stale refills, `sourceVersion`/generation, L1/L2 readers.
11. **Plan migration:** k2→k3, rolling deploys, safe dual-reads, old-key retention.
12. **Harden security:** no PII in keys, safe deserializers, ACL/TLS, limits.
13. **Add observability:** key bytes, value bytes, encode/decode times, hit/miss/errors, Redis memory.
14. **Write golden/compat tests:** same identity→same key and cross-version payloads.
15. **Load test:** cold cache, hot keys, scan/query churn, Redis failover, eviction, slow source.
16. **Verify outcomes:** p95/p99 latency, origin QPS, stale violations, and cost before release.

## 22. Case Study Exercise

An e-commerce platform runs **6 Java pods**, Caffeine L1 on each pod and shared Redis L2, with Redis potentially moving to **Redis Cluster**. The catalog service serves multiple tenants; a search API filters by brand, price, stock status, pagination, and sort.

The team currently uses:

```text
Key:
  product:<sku>
  search:<raw-query-string>

Value:
  Java native serialized object

Write:
  SET key serializedValue
  EXPIRE key 600

Invalidation:
  KEYS search:* then DEL all on product change
```

A new deployment renames `price` to `priceMinor` and changes price from `double` to integer minor units. During rolling deployment, some old pods keep running. Meanwhile, Redis experiences evictions due to RAM pressure.

**Questions:**

1. List at least four risks of `product:<sku>` across multiple tenants, environments, and services.
2. Propose a key schema for product details with app/env/domain/tenant/key version.
3. Why does `search:<raw-query-string>` yield a low hit rate even when two queries are logically equivalent?
4. Which search parameters must enter the canonical identity?
5. When should a canonical query be hashed? Does SHA-256 of an email automatically hide PII?
6. Why should Redis Cluster hash tags follow aggregates instead of using `{all}`?
7. When renaming `price` to `priceMinor`, is adding `schemaVersion` inside JSON enough for old pods?
8. State two safe migration approaches while old and new pods run concurrently.
9. Why is native Java serialization unsuitable for multi-version/multi-language caches and untrusted data?
10. Compare Redis String JSON envelopes vs. Hash fields for product details; how do you choose by operation type?
11. What risk does crashing after `SET` but before `EXPIRE` create? How do you fix it?
12. If source returns Product v42 and Redis SETs v42, then a slow loader v41 SETs later, do key schemas/serializers stop it automatically?
13. Why is `KEYS search:*` a poor invalidation strategy in large production deployments?
14. Given 500,000 keys, 75 bytes per key, 350-byte JSON values, and 160-byte binary values, calculate raw bytes and estimated savings (excluding Redis overhead).
15. Does having only `@Cacheable(cacheNames="product-detail")` prove the app runs L1 Caffeine → L2 Redis?
16. Name 8 metrics needed to choose between JSON and binary codecs and confirm migration success.

**Reference Guidance:**

- Keys missing tenant mix prices, missing env collide prod/staging, missing domain/service collide across apps, missing version cause old pods to misread incompatible new data.
- Example `catalog:prod:product:detail:k3:tenant-42:SKU-123`; canonicalization must match source.
- Unstable query param/filter ordering, defaults, and encodings create multiple keys per logical query.
- Include tenant, permissions/visibility, filters (category/brand/stock/price), sort/ranking, page/cursor, pageSize, locale/currency, and index version if affecting results.
- Digests keep keys short/stable given canonical inputs; SHA-256 on guessable PII does not truly secure it — consider opaque IDs/HMAC if needed.
- Aggregate hash tags co-locate genuinely related keys in one slot; `{all}` collapses everything into a hot slot.
- No. Old readers may fail on new fields or price units; contract tests and new key namespace versions are needed when incompatible.
- Option A: separate k3, bounded cold start while k2 expires by TTL. Option B: dual-read k2 with validation/transformation/remaining TTL, never reading blindly.
- Native Java serialization couples to class names/Java versions, is hard to debug, and poses security risks on untrusted inputs.
- JSON String fits full-snapshot reads; Hash fits selective field access/atomic version metadata; verify CPU/round-trips and consistency.
- Keys can persist **without TTL**, retaining stale data forever; use atomic `SET ... EX/PX`.
- No. You need compare-and-publish by `sourceVersion`, plus generation/fencing across invalidation/eviction.
- `KEYS` can block/overload Redis, deletes non-atomically, and ignores stale refills; use events/group generations or rate-limited SCAN operationally.
- JSON: `500,000×(75+350)=212.5 MB` raw. Binary: `500,000×(75+160)=117.5 MB`. Savings approx `95 MB`, or `44.7%` raw bytes, before overhead.
- No. Spring Cache annotations depend on the actual `CacheManager` and need multi-tier adapters for an L1→L2 pipeline.
- Monitor key/payload bytes, serialize/deserialize p95, Redis GET/SET p95, schema/decode errors, Redis `used_memory`/evictions, L1/L2 hit rates, origin QPS, old-namespace bytes, stale served, and API p99.

## Key Takeaway

**Redis keys are the identification contract, and serializers are the byte-interpretation contract.** Key names must be stable, unambiguous, and carry the exact application, environment, domain, tenant, output-affecting parameters, and key schema version. For complex queries, **canonicalize before hashing**; avoid raw PII, overly long keys, and unbounded cardinality. In Redis Cluster, **hash tags should bind only same-aggregate keys genuinely needing same-slot operations**, never lumping everything under `{all}`. Choose **JSON String, binary codecs, or Hash fields** based on read/write paths, compatibility, size, and real cost; payloads need clear `schemaVersion`, `sourceVersion`, status, and freshness metadata. Across multi-version deployments, rely on **contract tests, new namespace migrations, and remaining TTL** rather than assuming every reader parses new bytes. Pairing `SET` with TTL, controlled invalidation/generation, safe deserializers, and observability reduces source load **without sacrificing correctness, freshness, or capacity**.
