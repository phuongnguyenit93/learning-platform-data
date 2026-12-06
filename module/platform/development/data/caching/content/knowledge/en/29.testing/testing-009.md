# Testing Serialization and Cross-Version Compatibility

> **Chapter:** Testing  
> **Module:** DATA_CACHING  
> **Focus:** Verifying cached data across object ↔ bytes conversions and when multiple application versions read/write concurrently in Caffeine, Redis, Spring Cache, or distributed cache tiers. Ensuring reduced latency and source load without sacrificing correctness, freshness, access control, or deploy/rollback safety.

## Learning Objectives

After this lesson, you will be able to:

1. Identify serialization boundaries across L1/Caffeine, Redis L2, Spring Cache, and HTTP/CDN caches, distinguishing wire formats from in-JVM objects.
2. Explain **backward compatibility**, **forward compatibility**, and the old/new reader–writer matrix during rolling deployments.
3. Design cache envelopes explicitly tracking schema version, projection, tenant scope, source revision, generation, lifetime, and payload.
4. Test adding/removing/renaming fields, type changes, enums, nullability, defaults, timestamps, large numbers, binary formats, and schema versions.
5. Use **golden fixtures** so every active application reader parses valid payloads produced by active writers.
6. Practice unit/contract tests with Jackson/Java, raw Redis bytes, and Spring Boot integration tests—not merely round-tripping within one version.
7. Design migration/rollback strategies: schema-in-value, key namespace versioning, dual-read, shadow-read, bounded dual-write, and legacy cleanup.
8. Verify invalidation, TTL/eviction, concurrent loaders, source revisions, and old writers not regressing caches after a new release.
9. Evaluate failure modes: corrupt payloads, new enums, unknown subtypes, serializer mismatches, class renames, deserialization security, and cache poisoning.
10. Measure decode error rates, source fallbacks, cache hit/miss per schema, Redis memory/p99, startup warmups, and DB QPS under mixed-version traffic.
11. Build release gates, runbooks, and checklists for safely deploying cache schema changes.

## 1. Why Is Serialization Part of Cache Correctness?

In a Java application, an object lives on the heap as `ProductSummary`. Redis does not store Java objects the way Caffeine does: it stores bytes (or Redis data types backed by byte representations). The app must **encode** objects into a wire representation and **decode** them back into types business code expects.

```mermaid
flowchart LR
    A["Spring service V1/V2"] --> B["Caffeine L1 object"]
    A --> E["Codec / serializer"]
    E --> R[("Redis L2 bytes")]
    R --> D["Codec / deserializer"]
    D --> C["DTO + validate + source revision"]
    C --> A
```

A cache hit helps only if bytes decode into the **right type and right meaning**.

For example, writer V1 stores `priceCents=129900` (integer cents), and writer V2 changes it to `price=1299.00` (currency units). If V2 reads V1 bytes and interprets `129900` as whole currency units, the codec may report no error while displaying prices 100× too high.

**Successful serialization does not prove data correctness.** Tests must verify byte shapes, semantics, and post-decode business invariants.

## 2. Which Cache Paths and Boundaries Must Be Tested?

| Tier | Common value form | Compatibility boundary |
| --- | --- | --- |
| Caffeine L1 | Heap Java object | Class/immutability/thread safety, loaders, and schema during pod lifetime |
| Redis L2 | JSON/CBOR/Protobuf/Java bytes | Between writers/readers across pods or languages |
| Spring Cache abstraction | Depends on `CacheManager` and provider | Caching proxy, key/value serializers, null handling, store semantics |
| Local disk/persistent cache | File/snapshot bytes | Across process restarts and versions |
| CDN/HTTP cache | Status, headers, body/representation | `Content-Type`, `ETag`, `Vary`, schema/API version |
| Async invalidation/events | Message bytes | Event schema compatibility, ordering/generation |
| DB/source | Authoritative schema and revision | Business migrations, read replica lag |

### Does Caffeine "Need No Serialization Testing"?

Caffeine stores references to key/value objects directly inside one JVM without requiring a JSON/byte codec. However:

- L1 can be populated from Redis decoding.
- Mutable objects modified by another thread corrupt cached values.
- Value types can change during rolling deploys; different pods run different class versions.
- Caffeine loaders/async refreshes can read newer/different DB schemas.
- L1 must be cleared or version-switched on incompatible schema changes.
- Custom value transforms/serializers/persistence add a byte boundary to L1.

**Never infer Redis wire compatibility from a Caffeine in-memory HIT unit test.**

## 3. A Realistic Schema Evolution Example

Initial public catalog DTO V1:

```java
public record ProductV1(
    String productId,
    String title,
    long priceCents
) {}
```

Writer V1 stores Redis JSON:

```json
{
  "productId": "p17",
  "title": "Keyboard",
  "priceCents": 129900
}
```

In V2, the team adds currency and purchasability:

```java
public record ProductV2(
    String productId,
    String title,
    long priceCents,
    String currency,
    boolean purchasable
) {}
```

If V2 readers accept missing `currency`/`purchasable` with safe defaults, they **can** read V1. Yet is defaulting `purchasable=false` right? If the product is actually for sale, a primitive `false` default blocks purchases. Defaulting `true` risks letting discontinued items be bought.

Tests must ask:

1. Does it decode?
2. Are defaults for missing fields business-valid?
3. Is schema version tracked to migrate or reject?
4. Did DB revision change while old Redis values still have remaining TTL?
5. Can old pods read V2 bytes upon rollback?

## 4. Backward Compatibility and Forward Compatibility

Defined by **reader–writer** pairs:

- **Backward-compatible reader:** new reader decodes payloads written by an old writer.
- **Forward-compatible reader:** old reader decodes payloads written by a new writer within contract bounds.
- **Full compatibility:** both directions work for permitted changes.

Compatibility matrix:

| Writer bytes | Old reader V1 | New reader V2 |
| --- | --- | --- |
| Writer V1 | **V1→V1:** must work | **V1→V2:** backward |
| Writer V2 | **V2→V1:** forward | **V2→V2:** must work |

A single round-trip:

```text
V2 encode -> V2 decode -> same object
```

tests only the bottom-right cell—**not** backward or forward compatibility. Rolling deploys usually require both V1→V2 and V2→V1 while old and new pods coexist.

### Syntactic vs Semantic Compatibility

A JSON reader can ignore unknown properties so V1 parses V2 syntax. Yet if V2 changes `visibility` from `PUBLIC`/`PRIVATE` to `PUBLIC`/`TEAM`/`PRIVATE`, V1 might misinterpret `TEAM` as `PUBLIC` or throw. **Syntactic compatibility does not equal policy/security compatibility.**

## 5. What Flows Does a Rolling Deployment Actually Create?

Suppose 10 Spring Boot pods run V1. A V2 deployment begins:

```text
t0: 10 pods V1; Redis holds V1 values.
t1: 7 pods V1 + 3 pods V2.
t2: V2 writer populates Redis V2 payloads.
t3: A V1 reader gets a Redis V2 HIT.
t4: Deployment rolls back to 10 pods V1.
t5: Redis still holds V2 bytes until TTL or purge.
```

Even if V2 reads V1 values at t1, rollback at t4 fails if V1 cannot handle V2.

### Three Compatibility Paths

1. **Mixed traffic:** old readers must handle new values if sharing keys.
2. **Rollback:** redeployed old binaries must handle cache bytes left behind by the new release.
3. **Delayed work:** old async workers, consumers, or loaders may still write the old format after API pods upgrade.

**Deploying "100% V2" does not mean all V1 writers vanished**: batch jobs, retry queues, scheduled tasks, and long-lived workers can linger.

## 6. Schema-Version-in-Value-Envelope Strategy

Illustrative cache envelope:

```json
{
  "envelopeVersion": 1,
  "payloadSchemaVersion": 2,
  "projectionType": "PRODUCT_SUMMARY",
  "tenantScope": "t42",
  "entityId": "p17",
  "sourceRevision": 248,
  "cacheGeneration": 6,
  "producedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:05:00Z",
  "payload": {
    "productId": "p17",
    "title": "Keyboard",
    "priceCents": 129900,
    "currency": "VND",
    "purchasable": true
  }
}
```

Each field guards a distinct concern:

| Field | What it protects |
| --- | --- |
| `envelopeVersion` | Envelope metadata structure |
| `payloadSchemaVersion` | Payload format/semantics |
| `projectionType` | Prevents decoding a product into a private/user DTO |
| `tenantScope` | Prevents reusing entries across tenants |
| `entityId` | Value/key identity guard |
| `sourceRevision` | Prevents serving or writing stale source state |
| `cacheGeneration` | Namespace/invalidation epoch |
| `producedAt` | Debugging/age if clock is trusted |
| `validUntil` | Hard expiry per policy |
| `payload` | Allowlisted DTO, never a JPA entity |

**The envelope does not authorize access**; readers still enforce authorization, consistency/version floors, and key scopes from trusted authorities. Redis bytes may be corrupt or forged—validate rather than trusting blindly.

## 7. Version in Key vs Version in Value Do Not Replace Each Other

Namespaced key example:

```text
cache:prod:t42:productSummary:schemaV2:p17
```

Pros:

- V1 and V2 bytes never collide on incompatible formats.
- V2 can canary without breaking V1.
- Easy rollback to V1 while V1 namespace remains intact.
- Legacy keys expire naturally via TTL.

Cons:

- Key cardinality and memory grow during dual-version windows.
- New namespaces start cold → DB QPS rises.
- V1 data can still go stale despite separate keys; does not solve invalidation alone.
- Many versions/tenants/regions lengthen keys and inflate entry counts.

Keeping schema version in the value remains useful for payload validation. Conversely, **putting versions only inside values** on shared keys lets old readers crash before even reading the version field.

### Decision Guidance

- **Two-way compatible changes:** may share keys once verified by tests.
- **Incompatible changes:** use separate key namespaces or a strict migration protocol.
- **Permission/visibility changes:** require separate authorization/source-revision policies, never repurposing schema version as security revision.

## 8. Classifying Schema Changes for Test Authoring

| Change | Risk | Test category |
| --- | --- | --- |
| Add optional field | Old reader ignores; new reader sees missing | Forward/backward + defaults |
| Add required field | New reader cannot use old payload | Migration/compatibility |
| Remove field | Old reader depends on missing field | Forward compatibility |
| Rename field | Equivalent to delete + add without alias | Migration/golden fixtures |
| Change `long` to `String` | Type mismatch | Negative + semantic tests |
| Change units `cents` → `money` | Decodes cleanly yet wrong amount | Domain invariants |
| Add enum value | Old reader throws or defaults wrongly | Unknown enum tests |
| Add union/subtype | Old polymorphic reader fails | Rejection/compatibility tests |
| Null becomes valid | NPE / unexpected logic | Nullability matrix |
| Missing primitive field | `0`/`false` defaults change meaning | Explicit default tests |
| Change timestamp millis ↔ seconds | Valid integer yet off by 1,000× | Unit/boundary tests |
| Switch JSON → Protobuf | Old reader cannot parse bytes | Versioned namespace rollout |
| Change serializer config | Cache holds legacy bytes | Binary fixtures/rolling deploy |
| Change key codec | Old/new pods miss or collide | Key contract tests |
| Add private field | Dynamic serializer accidentally leaks it | Projection/security tests |

**Classify every change by both decodability and semantic accuracy**, not merely "JSON still parses".

## 9. DTO Design Rules for Durable Compatibility

- Use **allowlisted immutable DTOs**, never cache dynamic JPA entities.
- Keep field names and units stable within a schema version.
- Use explicit logical IDs rather than Java class/package names.
- Declare nullability/default rules; distinguish missing from explicit null.
- Specify timezone/epoch units explicitly, preferring ISO-8601 or schema-defined epoch millis.
- For money: use integer minor units plus currency/scale, never ambiguous binary floats.
- Never reuse Protobuf field numbers for new meanings.
- Decouple wire enum names from Java ordinals.
- Never change a list to an object or an object to a scalar within the same version.
- Never dump full entities carrying passwords/PII just because auto-serialization handles them.

A syntactically valid JSON payload can still **violate business contracts**. Post-deserialization validators must check tenant, entity, revision, projection, required fields, ranges, and `schemaVersion`.

## 10. Record Producer Version for Diagnostics, Never for Authorization

Some teams embed:

```json
{
  "producerAppVersion": "catalog-api-2.7.0",
  "schemaVersion": 2,
  "sourceRevision": 248
}
```

Producer app version helps debug rolling deployments, yet:

- Readers must not branch on app semver instead of the schema contract.
- A binary hotfix keeps the schema unchanged.
- Two services may emit the same schema version from different builds.
- Never use raw build hashes as per-request Prometheus labels.
- Headers inside cached bytes are not security proofs.
- When `sourceRevision` is stale, a matching schema must still be rejected.

**Schema version describes format; source revision describes freshness; policy generation describes permissions/scope.** Never overload one number for all three.

## 11. Java/Jackson: Why Round-Trip Tests Are Insufficient

A common unit test:

```java
ProductV2 original = new ProductV2(
    "p17", "Keyboard", 129900L, "VND", true);

byte[] bytes = mapper.writeValueAsBytes(original);
ProductV2 restored = mapper.readValue(bytes, ProductV2.class);

assertEquals(original, restored);
```

This catches basic V2 codec bugs, yet verifies only **writer V2 → reader V2**. It misses:

- Can V2 readers decode historical V1 bytes in Redis?
- Can V1 readers still running during rollout decode V2 bytes?
- Do new fields have safe defaults?
- Does V2 encoding expose newly added sensitive fields?
- What happens on truncated bytes or cross-region values?
- Does the real Redis serializer match the unit test's Jackson config?
- Do consumers in other languages interpret numbers and timestamps identically?
- What if the schema matches while `sourceRevision` or tenant is wrong?

Combine **round-trips, golden fixtures, cross-version matrices, and domain correctness assertions**.

## 12. Golden Fixtures: Fixed Byte Samples, Never Re-Generated by the Current Encoder

A **golden fixture** is a payload captured from or approved for a specific producer version and frozen in tests to represent real wire bytes.

Example V1 fixture:

```json
{
  "schemaVersion": 1,
  "payload": {
    "productId": "p17",
    "title": "Keyboard",
    "priceCents": 129900
  }
}
```

V2:

```json
{
  "schemaVersion": 2,
  "payload": {
    "productId": "p17",
    "title": "Keyboard",
    "priceCents": 129900,
    "currency": "VND",
    "purchasable": true
  }
}
```

Tests decode the **V1 fixture with the V2 decoder** and assert domain values. Never run `encodeV1` inside the same test to generate fixtures on the fly, because a shared bug in both encoder and decoder will keep round-trips green.

### Manage Version Fixtures as Contracts

- Track provenance: generated by producer V1.8, serializer/config, and schema.
- Checksum and review intentional updates.
- Include fixtures for optional, missing, null, unknown fields, and edge cases.
- Exclude PII, tokens, secrets, and unapproved production cache dumps.
- Never silently rewrite a golden fixture to match new code when new code was meant to stay backward-compatible.
- Align fixture expiry/deprecation policies with how long V1 bytes remain readable.
- For binary formats, store raw bytes rather than pretty-printed JSON alone.

**A failing golden test signals a compatibility contract review**, not merely a snapshot to blindly "approve all".

## 13. Designing a Decoder With Explicit Schema-Version Checks

A decoder should:

1. Identify container/wire format and envelope schema.
2. Validate metadata before touching the payload.
3. Accept only versions with explicit supported decoders/migrations.
4. Normalize into the canonical DTO expected by business logic.
5. Validate business invariants.
6. Return typed cache decode outcomes instead of `null` for every error.
7. Never dynamically load unknown classes/types from payloads.
8. Never equate successful decoding with valid authorization.

```text
Redis GET bytes
  -> parse wire representation
  -> read supported schemaVersion
  -> validate region + tenant + entity + projection
  -> decode schema-specific payload
  -> normalize into current DTO
  -> validate domain invariants
  -> check sourceRevision / policyGeneration
  -> allow caller to use value
```

If decoder V2 supports V1, translate V1→canonical V2 via reviewed rules. Never invent defaults for currency or permissions when historical contracts forbid guessing.

## 14. Java Example: Codec Reading V1/V2 Without Guessing Data

Illustrative Java 17 code using Jackson's tree API. In **V1**, the system supported VND only (documented in the historical contract). V2 adds a `currency` field.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Objects;

record CanonicalPrice(
    String productId, long minorUnits, String currency
) {
    public CanonicalPrice {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("missing product ID");
        }
        if (minorUnits < 0 || minorUnits > 100_000_000_000L) {
            throw new IllegalArgumentException("out-of-range price");
        }
        if (!"VND".equals(currency) && !"USD".equals(currency)) {
            throw new IllegalArgumentException("unsupported currency");
        }
    }
}

public final class PriceCacheCodec {
    private final ObjectMapper json = new ObjectMapper();

    public CanonicalPrice decode(byte[] bytes) throws IOException {
        Objects.requireNonNull(bytes, "bytes");
        JsonNode root = json.readTree(bytes);
        if (root == null || !root.isObject()) {
            throw new IOException("expected JSON object");
        }

        JsonNode version = root.get("schemaVersion");
        JsonNode payload = root.get("payload");
        if (version == null || !version.isInt()
                || payload == null || !payload.isObject()) {
            throw new IOException("invalid envelope");
        }

        JsonNode idNode = payload.get("productId");
        JsonNode amount = payload.get("priceCents");
        if (idNode == null || !idNode.isTextual()
                || amount == null || !amount.isIntegralNumber()
                || !amount.canConvertToLong()) {
            throw new IOException("required fields invalid");
        }

        String currency;
        if (version.intValue() == 1) {
            // Safe ONLY because V1 contract strictly guaranteed VND.
            currency = "VND";
        } else if (version.intValue() == 2) {
            JsonNode c = payload.get("currency");
            if (c == null || !c.isTextual()) {
                throw new IOException("currency required in V2");
            }
            currency = c.textValue();
        } else {
            throw new IOException("unsupported schema version");
        }

        return new CanonicalPrice(
            idNode.textValue(), amount.longValue(), currency);
    }
}
```

This minimal example covers **payload conversion** only—omitting `tenantScope`, source revisions, full envelope checks, size limits, auth, and Redis timeouts. Production codecs should emit **typed error results/codes** and reject oversized payloads. Verify historical V1 contracts before defaulting VND; if V1 supported multiple currencies, V1→V2 must reload from source instead of guessing.

### Explicit Typed Alternative

Use `@JsonCreator`/per-version typed DTOs and map to canonical types. This makes JSON contracts explicit; still test `ObjectMapper` settings, nullability, and unknown properties rather than letting lenient global config mask errors.

## 15. Unit Test Decoding a V1 Fixture With a V2 Decoder

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

final class PriceCacheCodecTest {
    private final PriceCacheCodec codec = new PriceCacheCodec();

    @Test
    void readsHistoricalV1FixtureWithDocumentedCurrency() throws Exception {
        String oldJson = """
            {
              "schemaVersion": 1,
              "payload": {
                "productId": "p17",
                "priceCents": 129900
              }
            }
            """;

        CanonicalPrice actual = codec.decode(
            oldJson.getBytes(StandardCharsets.UTF_8));

        assertEquals("p17", actual.productId());
        assertEquals(129900L, actual.minorUnits());
        assertEquals("VND", actual.currency());
    }

    @Test
    void rejectsUnknownFutureVersion() {
        byte[] bytes = """
            {"schemaVersion": 999,
             "payload": {"productId": "p17", "priceCents": 5}}
            """.getBytes(StandardCharsets.UTF_8);

        assertThrows(java.io.IOException.class,
                     () -> codec.decode(bytes));
    }

    @Test
    void rejectsMissingPriceInsteadOfSilentlyUsingZero() {
        byte[] bytes = """
            {"schemaVersion": 1,
             "payload": {"productId": "p17"}}
            """.getBytes(StandardCharsets.UTF_8);

        assertThrows(java.io.IOException.class,
                     () -> codec.decode(bytes));
    }
}
```

Assumes JUnit 5, Java 17, and matching Jackson dependencies. In real projects, store golden fixtures under test resources captured from prior writer releases rather than inline strings alone.

### Why Test Missing Prices?

`payload.path("priceCents").asLong()` silently returns `0` if the field is missing or unconvertible. A cache hit "succeeds" while pricing items for free. Type-checking and validating fields prevents silent corruption.

## 16. Can Writer V2 Maintain Forward Compatibility?

If writer V2 emits:

```json
{
  "productId": "p17",
  "priceCents": 129900,
  "currency": "VND"
}
```

Old reader V1 has two possibilities:

- **Strict unknown fields:** throws on unfamiliar `currency`.
- **Ignore unknown fields:** parses successfully if legacy fields retain their meaning.

With a Jackson DTO:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record ProductWireV1(
    String productId,
    long priceCents
) {}
```

The annotation ignores unknown JSON fields **on that type**, yet never teaches V1 about non-VND currencies. If V2 writes USD items while V1 defaults everything to VND, forward compatibility **breaks semantically** even though deserialization succeeds.

### Safer Ways to Change Semantics

- Use a `schemaV2` namespace isolated from V1 readers.
- Or run V2 producers in "compatibility mode" omitting semantics V1 misunderstands while V1 pods remain live.
- Or roll out V1-compat readers first, then toggle V2 writers via a feature flag.
- Always prepare a rollback plan for any V2 bytes already written.

**Never treat `ignoreUnknown=true` as a blanket guarantee of forward compatibility.**

## 17. Unknown Enums, Aliases, and String vs Ordinal Differences

V1:

```java
enum AvailabilityV1 { ACTIVE, INACTIVE }
```

V2:

```java
enum AvailabilityV2 { ACTIVE, PAUSED, INACTIVE }
```

If V1 receives `"PAUSED"`, default decoders throw. Options:

- Reject cached entry + reload from source within budget, never returning a wrong default.
- Map to an `UNKNOWN` sentinel only when every consumer handles it fail-safely (e.g., blocking checkout).
- Split key schema versions when old readers lack support.
- Deploy compatibility readers before writers emit the new enum value.

**Never serialize enums by ordinal**, since inserting or reordering constants silently changes meanings without errors.

### What to Test

1. V1 reader encountering new enum values from V2 writer.
2. V2 reader handling legacy and deprecated enum values.
3. Missing/null enum converting into a dangerous default.
4. Unexpected casing, whitespace, and locale effects.
5. Permission/visibility enums failing closed rather than defaulting to `PUBLIC`/`ALLOW`.
6. Source fallback behavior so encountering a new enum across many keys does not explode source QPS.

## 18. Null vs Missing vs Empty: Three Distinct States

In JSON:

```json
{}
```

differs from:

```json
{"phoneNumber": null}
```

and:

```json
{"phoneNumber": ""}
```

Depending on domain:

- **Missing:** older producer did not emit the field.
- **Null:** producer knows the field yet has no value.
- **Empty string:** may be invalid data or a valid contract value.

When DTOs span public and private fields, careless `null` handling can trigger fallback queries returning fields outside scope. Test per data class, not just generic null parsing.

### Java Records and Primitive Defaults

A record constructor taking `boolean isVisible` can receive `false` when the JSON field is absent depending on Jackson config. Whenever `false` or `true` impacts security or availability, use presence-aware decoding or boxed wrapper types with explicit validation.

**Unknown must never silently default to `ALLOW`, `PUBLIC`, or `FREE`.**

## 19. Testing Large Numbers, Currencies, and Time Units

JSON numbers can exceed JavaScript `Number`'s safe integer range ($2^{53}-1$). Languages and clients interpret integers and decimals differently. Failure modes:

| Data | Conversion bug | Test |
| --- | --- | --- |
| 64-bit entity ID | JS precision loss | Cross-language golden fixtures |
| Decimal price | Floating-point rounding | Minor units/`BigDecimal` validation |
| `priceCents` → `priceDollars` | 100× unit mismatch | Domain invariants/semantic migration |
| Epoch seconds ↔ millis | 1,000× time shift | Unit/clock-boundary tests |
| UTC timestamp ↔ local time | DST/timezone mismatch | Timezone matrix |
| Negative/zero TTL | Expires immediately or stored wrongly | Boundary handling |
| `validUntil` | Skewed producer clocks | Clock-skew/max-staleness tests |
| `NaN`/`Infinity` | Non-standard JSON numbers | Reject malformed values |
| Negative price/overflow | Business corruption | Range/overflow tests |

### Timestamp Example

```text
createdAtEpochSeconds = 1796439600
createdAtEpochMillis  = 1796439600000
```

Both are valid integers. Without unit enforcement from the schema, timestamps shift by decades. These numbers are illustrative examples, not fixed real-time milestones.

## 20. Binary Formats: Protobuf, Avro, CBOR, and Java Native Serialization

| Format | Pros | Risks/what to test |
| --- | --- | --- |
| JSON | Easy inspection, multi-language | Field names/defaults/number precision, payload size |
| CBOR | Compact binary, JSON-like data model | Codec/config/versions; not human-readable text |
| Protobuf | Field tags, schema tooling, compact | Tag reuse, unknown fields/enums, presence semantics |
| Avro | Strong writer/reader schema resolution | Schema registry/writer schema availability, defaults |
| MessagePack | Compact, wide ecosystem | App-dependent schema governance, type/cross-language quirks |
| Java native serialization | Easy for legacy Java graphs | Gadget/deserialization risks, `serialVersionUID`, class evolution |
| Kryo/FST or bespoke binary | Fast and compact | Fragile class registration/ordering/schema migration |
| Redis hashes | Field-level reads/updates | Field types, atomicity/TTL, and schema consistency |

### Never Choose a Format Solely for Small Payload Size

A 1.2 KiB JSON payload may be plenty, whereas a 0.8 KiB custom binary format can break rollbacks if registration order shifts. Weigh bandwidth/CPU, memory, schema governance, compatibility, and security together.

### Protobuf

- Never reuse field numbers for new semantics.
- Never make incompatible wire-type changes.
- Test unknown fields, presence, unknown enums, and repeated/singular changes.
- Across Java/Go/JS, test numeric and presence semantics.
- Use `reserved` tags/names to prevent accidental reuse.

### Avro

- Test with **real V1 writer schema and V2 reader schema**, and the reverse when rolling requires it.
- Verify default values and field renames/aliases follow schema resolution semantics.
- If decoding needs a schema ID from the envelope, registry outages or pruned schemas can break cache hits.
- Never make blocking network registry calls on hot cache reads without local schema caches, timeouts, and failure policies.

### Java Serialization

Never pass untrusted payloads or arbitrary shared Redis data into `ObjectInputStream`. Native Java serialization carries gadget-execution risks over object graphs and couples tightly to class names/`serialVersionUID`; matching UIDs **do not guarantee** semantic compatibility or safety. Prefer allowlisted DTOs and explicitly schema-governed codecs.

## 21. Spring Cache: The Real Serializer Depends on `CacheManager`

Declaring:

```java
@Cacheable(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
public ProductSummary load(String tenantId, String id) {
    return repository.read(tenantId, id);
}
```

does not specify how Redis bytes are encoded. Spring Cache is an abstraction; the underlying provider governs storage, key serialization, value serialization, null caching, and TTL.

In Spring apps:

- `CaffeineCacheManager` typically stores in-JVM objects.
- `RedisCacheManager` encodes keys/values using configured serializers.
- A separate `RedisTemplate` may use different serializers from `RedisCacheManager`.
- Two clients sharing a Redis namespace with mismatched value serializers fail or misread types.
- Spring Cache proxy advice returns cached values **without running the method body** on HIT.
- Changing a Java method's return type in V2 can return instances of the old type from the provider during rolling states.

### Document These Contract Details

1. Active `CacheManager`/provider per environment.
2. Key prefix policy and effective key serializer.
3. Value serializer (typed JSON/binary/class metadata).
4. Null-value support and negative-cache semantics.
5. TTL, expiry-at, compression/encryption.
6. Cache region names and entity key strategies.
7. Unknown type/version handling.
8. `CacheErrorHandler` exception handling and source fallbacks.

**Never infer wire behavior from annotation names alone.** Integration tests must use the actual production-configured beans—never spin up `new ObjectMapper()` and assume it matches `RedisCacheManager`.

## 22. Key Serialization Must Also Be Compatible

Suppose V1 key logic produces:

```text
cache:prod:productSummary::t42:p17
```

V2 changes key encoding to:

```text
cache:prod:productSummary::ProductKey[tenant=t42,id=p17]
```

The same business entity now maps to two keys, duplicating storage and causing cold misses. Worse, a `toString()` changing field order or hitting delimiter collisions causes two entities to share one key.

### Key Codec Checks

- Canonical tenant/entity pairs encode deterministically across V1/V2 when shared.
- Never depend on random object identity/`hashCode`/`toString()`.
- Delimiter escaping/canonicalization prevents collisions.
- Case sensitivity and Unicode normalization (NFC/NFD) are defined.
- Tenant/locale/currency/projection/version dimensions are complete.
- No unnecessary tokens/emails/PII in raw Redis keys.
- Spring Cache prefixes do not shift unexpectedly across providers/versions.
- Check key lengths and Redis command overhead when schema prefixes grow.

Key-byte snapshot tests complement golden **value-byte** tests. When intentionally changing key formats, treat it as a migration/cold-start event and budget DB QPS accordingly.

## 23. Raw Redis Bytes Integration Tests: Never Round-Trip Through One Codec

An integration test should prove:

1. Writer produces bytes.
2. Real Redis stores those bytes under the expected key.
3. A different-version reader fetches **the exact bytes returned by Redis**.
4. Data passes schema, business-semantics, and source-revision validation.
5. TTL/eviction behavior obeys the contract.

Java + Spring Data Redis skeleton inspecting raw bytes:

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class CacheWireCompatibilityIT {
    @Autowired StringRedisTemplate redis;

    @Test
    void oldFixtureCanBeReadFromRedisByNewCodec() {
        String key = "test:catalog:v1:p17";
        byte[] payload = """
            {"schemaVersion":1,
             "payload":{"productId":"p17","priceCents":129900}}
            """.getBytes(StandardCharsets.UTF_8);
        byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);

        redis.execute((RedisCallback<Void>) connection -> {
            connection.stringCommands().set(keyBytes, payload);
            return null;
        });

        byte[] fetched = redis.execute((RedisCallback<byte[]>)
            connection -> connection.stringCommands().get(keyBytes));

        assertArrayEquals(payload, fetched);
        // Deserialize fetched via separately tested V2 decoder;
        // assert expected canonical DTO and business invariants.
    }
}
```

**This is an integration test skeleton**: the Spring context must point to an isolated test Redis (e.g., Testcontainers). It verifies stored bytes, not that `CacheManager` shares the exact same serializer/prefix. Never run `test:*` keys on production Redis.

### Why Raw Redis Bytes?

Calling `redis.opsForValue().set(key, object)` and `get(key)` with the same template/serializer can pass even when the wire format differs from `CacheManager` or older writer releases.

## 24. Testcontainers: Real Redis Yet Bounded Scope of Proof

Illustrative setup:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class RedisCompatibilityIT {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                     () -> redis.getMappedPort(6379));
    }

    @Test
    void readsGoldenFixturesAndPreservesTtl() {
        // Inject actual CacheManager/codec.
        // Preload V1 fixture as raw bytes in isolated Redis.
        // Exercise V2 service through Spring proxy.
        // Assert canonical DTO, region/key bytes, TTL and source load count.
    }
}
```

This is a **test skeleton** omitting assertions, fixture loaders, Spring-version properties, and Redis TLS/ACL. Requirements:

- Pin image/version per CI policy.
- Never share a Redis instance containing production data.
- Test the actual `RedisCacheManager` configuration when using Spring Cache.
- If production uses Redis Cluster, Sentinel, replica routing, or compression, a standalone container **cannot** reproduce all failure modes.
- Inspect raw bytes and TTL directly on the Redis connection when needed.
- Never generate golden fixtures via V2's encoder in the same test.
- Cover cache HIT, cache MISS, expiry, and deserialization failure.

## 25. Verifying the Real `CacheManager` and Spring AOP

A `@Cacheable` test calling directly:

```java
ProductService service = new ProductService(repository);
service.load("t42", "p17");
```

does not run caching advice. In default Spring proxy mode, self-invocation `this.load(...)` also bypasses advice.

### Required Integration Steps

1. Retrieve the `ProductService` bean from the Spring context.
2. Call methods through the bean/proxy using the real `CacheManager` config.
3. Read raw Redis key bytes to verify actual serializer and prefix.
4. Invoke a second time to verify HIT (not merely that the method returned a value).
5. Seed V1 fixtures directly; V2 service must decode and validate accurately.
6. Seed incompatible fixtures; error handler must not create a "silent good HIT".
7. Test `@CacheEvict` after updates and check source revisions.
8. Test return-type changes from V1→V2 for cast/provider errors.
9. Test rolling contexts separating serializers/configs.
10. Assert source-load metrics do not spike unboundedly on decode failures.

**Never treat direct POJO unit tests as proof that Spring caching proxies run in production.**

## 26. Two Spring Cache Providers Do Not Automatically Cascade

Having both Caffeine and Redis `CacheManager` beans does not make `@Cacheable` automatically read L1→L2. `CompositeCacheManager` selects the first matching region per semantics; it does not implement version-checked multi-tier read-through/put-through.

With an explicit L1/L2 coordinator:

```text
authorizedRead()
  -> L1 getIfPresent(key)
  -> validate schema/revision/tenant
  -> L2 Redis GET raw bytes
  -> decode/validate
  -> populate L1 if valid
  -> source load on MISS or unusable value with budgets
  -> encode V2 / conditional Redis put
```

Test that:

- V1 Caffeine L1 objects are no longer used after schema-changing deploys.
- L2 V1→V2 decoding yields canonical types.
- L1 never caches unvalidated Redis bytes/values.
- Invalid Redis V2 payloads never turn into source-confirmed `NOT_FOUND`.
- Old workers never write raw V1 bytes into V2 namespaces.
- L2 invalidation is not overwritten backward by stale L1 entries.

**Multi-tier caching needs behavioral contract tests**, not just L2 object-mapper tests.

## 27. Negative Caching and Null Serialization

A cache entry state can be:

- Key absent: `MISS`.
- Key holding a serialized null marker: `NEGATIVE_HIT` or `NULL_VALUE` per provider.
- Key holding business `NOT_FOUND` with expiry.
- Key holding an empty object: data exists with empty fields.
- Key holding corrupt payload: `INVALID_PAYLOAD`.

If V1 uses `null` for "does not exist" while V2 uses `Optional.empty()` or `NotFoundEnvelope`, compatibility is not automatic.

### Tests Needed

1. Absent Redis key is `MISS`, never `NOT_FOUND`.
2. Source-confirmed `NOT_FOUND` caches within the right tenant/visibility scope.
3. Can V2 readers recognize null markers from older Spring Cache providers?
4. Did null/value serializer configs shift across Spring Data Redis upgrades?
5. Source/Redis timeouts are never stored in negative caches.
6. Entity `CREATE`/`RESTORE` invalidates negative entries.
7. Authorization 404s are never shared as global existence caches.
8. Short negative TTLs have dedicated policies without sliding resets on read.

**Conflating null/negative markers with decode failures produces false 404s and corrupts business behavior.**

## 28. Checking TTL and Expiry Across Codec Changes

Suppose a Redis V1 key has 20 minutes of TTL remaining. V2 changes payload schema on a shared key:

- If V2 only reads V1 and converts in memory, Redis key TTL remains unchanged per Redis semantics.
- If V2 performs read-repair via plain `SET` without expiry options, TTL can vanish or reset depending on command/config.
- When migrating to a distinct V2 key, set new TTL per policy rather than blindly copying 20 minutes without checking source revision.
- When payloads embed `validUntil` differing from Redis `PTTL`, the read path must enforce the stricter hard expiry.
- Skewed producer clocks make `producedAt` inconsistent.
- With short TTLs and slow deploys, old keys may expire naturally before all readers upgrade—yet never assume this if TTL resets on access.

### Test Table

| Scenario | Expected |
| --- | --- |
| V1 key `PTTL=900s`, V2 read-only decode | Never extend TTL just from reading |
| V2 migration write | Preserve remaining TTL / hard deadline per contract |
| Key expires between `GET` and `PTTL` | Race handled without null-pointer errors |
| Missing TTL (`PTTL=-1`) | Detected and handled per policy; never retain PII forever |
| Absent key (`PTTL=-2`) | Proper `MISS` |
| V2 read-repair `TTL=0` | Never create an immortal local object |
| Clock skew across producers | Hard expiry cannot be bypassed |
| Rolling mixed readers | V1/V2 never reset TTL endlessly for each other |

**TTL bounds capacity and stale windows, yet never guarantees authorization revocation or source freshness.**

## 29. Migration Options: Decode-Compatible, Key-Version, Dual-Read

Three primary strategies:

| Strategy | Best fit | Risks |
| --- | --- | --- |
| New reader decodes V1, writer stays V1 | Preparatory phase | Cannot emit V2 features yet |
| Shared key + two-way read/write compat | Verified bidirectional contract | Old readers misread new semantics |
| V2 key namespace, read V2 only | Breaking format | Cold cache/DB refill; old namespace lingers |
| V2 key with V1 read fallback | Safe V1 contract + source revision check | Stale V1 repopulates V2 or duplicate reads |
| Dual-write V1/V2 | Both regions warm during rolling/rollback | Write amplification, consistency races |
| Shadow-read V2 | Compare decoders/semantics silently | Extra network/CPU/source load, privacy bounds |
| Read-repair V1→V2 | Lazy migration on read | TTL resets, write races, bottlenecks |
| Prewarm/batch migrate | Known hot set, bounded capacity | Source QPS/Redis write spikes |

**Never choose a migration purely because bytes decode.** Factor in memory headroom, cold-start DB budgets, rollbacks, privacy/source revisions, and how long old writers remain live.

## 30. Expand–Migrate–Contract Rollout Strategy

A safe rollout sequence for breaking schemas:

**Phase A — Expand readers**

1. Deploy V1-compatible readers handling new optional fields/unknown values per policy.
2. Add metrics by `schemaVersion`, decode failures, and fallbacks.
3. Freeze golden fixtures and verify mixed reads.
4. Keep V2 writers/semantics disabled.

**Phase B — Migrate writers**

1. Enable V2 writers via canary/feature gate once V1 readers are protected.
2. For breaking formats, write into a V2 namespace separate from V1.
3. Monitor source load, Redis memory, p99, and cache hits.
4. Run bounded shadow-read/dual-read comparing canonical values.
5. Keep a tested rollback path ready.

**Phase C — Contract**

1. Confirm zero active V1 writers remain, including cron jobs and consumers.
2. Wait out TTL/retention or run bounded cleanup.
3. Verify legacy-key reads decay to zero over the window.
4. Remove compatibility code in a separate release covered by alerts.
5. Never remove legacy decoders before the rollback horizon expires.

**Deploying new binaries does not mean flipping the new schema immediately.** Use feature flags to decouple code rollout from wire-format switches.

## 31. Release Compatibility Test Matrix

A test plan should include at minimum:

| Reader | Value writer | Cache key | Expectation |
| --- | --- | --- | --- |
| V1 | V1 | Shared/V1 | Baseline success |
| V2 | V1 | Shared/V1 | Backward decode + valid semantics |
| V1 | V2 | Shared | Forward decode or explicitly isolated |
| V2 | V2 | V2/shared | New schema success |
| V1 after rollback | V2 remaining in Redis | Shared | No crash / no wrong values |
| V2 | Malformed V1 | V1 | Reject + bounded source fallback |
| V1 | V2 key namespace | V2 | V1 never reads wrong region |
| V2 | Legacy null/negative marker | Old region | Accurate `NOT_FOUND`/`MISS` |
| V2 | Bytes from wrong service/tenant | Wrong-scope key | Reject/alert; never return payload |
| V2 | Unsupported new enum | V2 | Reject or safe handling per contract |

**Some matrix cells can have expected failures** when versions isolate namespaces. What matters is that failures **never impact users**, mix types, or overload the DB.

### Three Evaluation Layers

1. **Wire:** do bytes parse and is schema version recognized?
2. **Semantic:** does the DTO obey domain rules, fields, units, and permissions?
3. **Operational:** when decoding fails, do error/fallback paths stay within SLO and source budgets without retry storms?

Passing only one layer is insufficient to sign off a deployment.

## 32. Two-Process V1/V2 Integration Testing With Shared Redis

To catch real rolling bugs, run an integration suite launching:

- V1 writer service and V2 reader service.
- V2 writer service and V1 reader service.
- Shared isolated Redis container/namespace.
- API endpoints carrying authenticated test principals/tenants when payloads are sensitive.
- Fake/test source DB with current revisions.
- Interleaved traffic across both readers and writers.
- A simulated rollback step to V1 readers/writers.

Scenario:

```text
1. Start isolated Redis.
2. V1 writer populates key p17.
3. V2 reader hits key p17; assert semantic DTO.
4. V2 writer updates value p17 (if shared-key compatible).
5. V1 reader hits key p17; assert semantics or safe rejection.
6. Abort V2 rollout; V1 remains.
7. Assert old reader handles all live keys until TTL/cleanup.
8. Verify source QPS and zero PII leakage.
```

**Never run two decoders inside one JVM alone** when production has distinct Spring Boot configs, Java packages, serializers, auth contexts, or network settings. Single-JVM unit suites are fast, while cross-process tests catch real rolling interactions.

## 33. CI Compatibility Gates Before Deployment

Split pipeline gates into:

**Contract gate**

- Validate schema changes against compatibility policy.
- Check field tags/names/defaults and reserved identifiers.
- Decode goldens from all supported producer versions.
- Round-trip current codecs and negative fixtures.
- Check payload/region classifications.

**Integration gate**

- Raw Redis bytes/TTL/key prefixes.
- Real Spring `CacheManager` + proxy.
- Mixed V1/V2 readers and writers.
- Cross-language codecs if applicable.
- Source revision/invalidation races.
- Error-handling/fallback budgets.

**Performance gate**

- Serialized payload byte sizes.
- Encode/decode CPU and allocation profiles.
- Cache hit p95/p99 under load.
- Redis memory impact and network bytes/s.
- Source QPS during namespace switches/cold caches.

**Release gate**

- Default feature-flag state.
- Staged rollout/rollback runbooks.
- Monitoring for `schemaVersion`/decode failures.
- Explicit retirement plan for old writers.
- TTL/cleanup horizons and rollback durations.

**Never treat "tests green on HEAD" as proof for bytes written by older deployed releases.** Pin goldens to every active production version and lingering cache format.

## 34. Compatibility Tests for Forward-Unknown Fields

Many V2 JSON payloads add fields ignored by V1 readers. Test:

```json
{
  "schemaVersion": 1,
  "payload": {
    "productId": "p17",
    "priceCents": 129900,
    "newDescription": "Mechanical keyboard",
    "newNonSensitiveMetadata": {
      "site": "shop",
      "features": ["usb-c", "rgb"]
    }
  }
}
```

V1 readers may ignore unknown fields when permitted by contract. Still verify:

- `ObjectMapper` `FAIL_ON_UNKNOWN_PROPERTIES` per DTO.
- Nested field names do not collide with domain properties.
- Payload size/memory limits when unknown fields grow large.
- Unknown properties cannot instantiate arbitrary polymorphic subtypes.
- Unknown fields never alter required-field semantics.
- Sensitive unknown attributes are never passed through/echoed to HTTP responses.
- V1 writers do not read-modify-write and **strip** V2-only fields.

### Read–Modify–Write Data Loss

A V1 service reads V2 JSON, drops `discountRules`, re-serializes its V1 DTO, and writes back to the same key—erasing the new field. In cache-aside, entries can reload from DB, yet still cause stale or wrong behavior.

**Ignoring unknown fields on read does not mean writers preserve them on round-trip.** Test mixed read-modify-write, or keep old writers off shared keys once V2 writes begin.

## 35. Rollback Game Day: V2 Has Written, V1 Must Survive

Test scenario:

```text
T0: All pods V1, Redis holds 10k V1 values.
T1: Canary V2 writes V2 values (schema v2).
T2: 50% pods V1, 50% V2.
T3: V2 bug discovered; roll back all pods to V1.
T4: Redis retains V2 bytes for up to 3 hours TTL.
T5: User traffic hits Redis predominantly rather than DB.
```

Prove one of:

- V1 already received compatibility-reader upgrades before V2 writes started.
- V2 uses an isolated namespace that V1 never looks up.
- V1 has safe read-time fallback for unsupported V2 entries with sufficient source budget.
- Valid cleanup/migration transitions payloads without causing a DB burst.

### Rollback Does Not Mean Purge-All

Switching off V2 keys via feature flag/pointer can work for public catalogs yet fail for revoked policy revisions. Purging an entire shared Redis instance to fix one schema bug inflicts a DB avalanche on unrelated services.

**Size the rollback horizon to at least the lifetime of incompatible bytes**, accounting for TTL/sliding expiry, queues, and restorable backups.

## 36. Cache Key Versioning and Anti-Stale Races

Suppose V1 loader loads source revision 41:

```text
t0 V1 loader starts for p17 rev41.
t1 DB commits p17 rev42.
t2 Invalidation switches active namespace to g5.
t3 V2 loader populates g5 rev42.
t4 V1 loader finishes and puts rev41 into old g4.
```

If V2 reads only `g5`, putting into `g4` causes no direct staleness. Yet if V2 falls back to `g4` on a `g5` miss, it can read rev41 at t5 and promote rev41 into `g5`.

### Dual-Read Invariants

1. When reading legacy formats, validate source revisions/generation floors.
2. Never write low-revision V1 copies into V2 keys.
3. Enforce conditional publication or immutable versioned keys.
4. If floors/tombstones are evicted, old-loader protection vanishes—keep floors in reliable storage.
5. Never fence solely by source timestamps under clock skew.
6. Retire legacy read fallbacks once the measured migration horizon passes.
7. During rollback, never resurrect revoked permissions or older policies.

**Key versions prevent byte collisions; source revision fencing prevents stale content resurrection.** These are two orthogonal axes.

## 37. Testing Concurrent Writer Races With `CountDownLatch`

A deterministic test orchestrates:

```text
Thread A: read source rev41; pause before cache put.
Thread B: DB COMMIT rev42 + generation switch.
Thread B: write V2 rev42 and invalidate old generation.
Thread A: resume and attempt write rev41.
Thread C: read current generation, must not see rev41.
```

Java pseudo-harness:

```java
CountDownLatch oldSnapshotLoaded = new CountDownLatch(1);
CountDownLatch releaseOldWriter = new CountDownLatch(1);

// A:
//   old = source.loadAtRevision(41);
//   oldSnapshotLoaded.countDown();
//   releaseOldWriter.await();
//   cache.publishIfCurrent(old);

// Test:
//   start writer A;
//   assertTrue(oldSnapshotLoaded.await(testDeadline));
//   source.commitRevision(42);
//   generationStore.advance(5);
//   publishV2Revision(42);
//   releaseOldWriter.countDown();
//   awaitACompletion();
//   assertCurrentReaderReturnsRevision(42);
```

This is pseudocode; add imports, harness wiring, and timeouts to avoid CI hangs.

### Tests Must Not Use Random Sleeps

`Thread.sleep(100)` cannot guarantee race ordering. Depending on CI speed, tests fail or miss the bug. Latches, barriers, and controlled fake loaders enforce exact "old writer finishes after invalidation" schedules.

## 38. Testing Compressed Payloads and Wire Headers

To shrink Redis memory/network usage, services may compress JSON with GZIP/Zstd. If V1 stores plain JSON and V2 writes compressed bytes to the same key, old readers fail.

A managed wire header can hold:

```text
magic bytes:   CCH1
codec id:      JSON
compression:   GZIP
schemaVersion: 2
length:        1432
checksum:      <digest>
payload bytes: <compressed JSON>
```

This is an application-defined format concept, not a Redis header. Tests must cover:

- Detecting plain V1 vs compressed V2.
- Rejecting unknown compression/codecs.
- Enforcing compressed and uncompressed length limits.
- Truncation/corruption checks.
- CRC/checksum mismatches (never treating checksums as auth/MAC).
- Zip-bomb / decompression-bomb protection.
- Latency and CPU allocation under load.
- Compatibility when compression is disabled during rollback.
- Encryption/decryption ordering and key rotation where applicable.

### Caution With Checksums

Checksums detect accidental byte corruption, not tampering by an attacker. When tampering is in scope, use authenticated encryption/MAC (AEAD/MAC) with proper key management. Never log cryptographic keys or raw payloads.

## 39. Fuzzing and Property-Based Decoder Tests

Golden fixtures cover expected payloads; fuzz/property-based tests hunt edge cases:

- Random Unicode, combining marks, invalid UTF-8.
- JSON depth exceeding limits, huge arrays, deeply nested objects.
- Missing/null fields, duplicate keys, conflicting values.
- Negative numbers, integer overflows, extreme decimal exponents.
- Invalid dates, weird timezones, clock drift.
- Unknown enums, unexpected subtypes/class names.
- Byte arrays truncated at every offset.
- Random binary prefixes, malformed compression headers.
- Duplicate keys where parsers across languages diverge.
- Min/max TTL and expiry metadata.
- Tenant/projection mismatches.

### Invariants to Assert

1. Decoder never crashes the JVM or hangs infinitely on random bytes.
2. Parse time and memory stay bounded by payload size/depth caps.
3. Invalid payloads are **rejected with typed errors**, never producing dangerous defaults.
4. Decoder never makes network calls or invokes arbitrary classloaders from payloads.
5. Raw inputs are never written verbatim to logs.
6. Whenever decoding succeeds, all domain invariants hold.
7. Canonical round-trips preserve semantics across supported versions.
8. Invalid bytes are never negatively cached as business `NOT_FOUND`.
9. Retries/reloads stay bounded when many keys fail decoding.

**Sanitize and save any failing fuzz input as a regression fixture**, rather than dismissing it as "bad data only".

## 40. Cache Deserialization Is a Security Boundary

Even though Redis is an internal dependency, cached bytes should be treated as **untrusted by default**:

- Credentials may be overly broad across services.
- Key collisions or cross-tenant bugs can surface another region's payload.
- Replication or backup restores can reintroduce stale schemas.
- Insiders or compromised accounts can poison cache entries.
- Client libraries might parse polymorphic type metadata.
- Payloads may retain private fields not meant for the current caller.

### Controls

- Use typed allowlisted DTOs/schemas; never load arbitrary classes named in payloads.
- Avoid Java native deserialization and unsafe Jackson polymorphic default typing on untrusted bytes.
- Cap payload size, nesting depth, decode CPU/time, and decompressed bytes.
- Validate region, tenant, entity, projection, and version.
- Isolate Redis ACLs, TLS, credentials, and scoped key prefixes.
- Never turn deserialization errors into authorization denials or source-confirmed 404s.
- Check current viewer/subject authorization before serving sensitive cache HITs.
- Schema migrations must never default V1 status/visibility to `PUBLIC`/`ALLOW`.
- Redact raw keys/values/tokens in logs and audit incidents.

**A payload that "successfully decodes into `ProductV2`" is still unsafe to return** until tenant, classification, policy revision, and source version all pass.

## 41. Deserialization Failure Is Not a Valid Cache MISS

Suppose Redis GET returns bytes that V2 cannot parse:

```text
Redis GET key p17 -> bytes exist
Decoder -> UnsupportedSchemaVersion(3)
Application catch(Exception) -> return null
Cache-aside sees null -> DB load
Application logs "cache miss"
```

If hundreds of thousands of keys hold schemaVersion 3 before readers deploy, treating decode errors as misses **floods the DB** and hides the root cause.

Use explicit outcomes:

```text
HIT_VALID
MISS
EXPIRED
STALE_REJECTED
UNSUPPORTED_SCHEMA
MALFORMED_PAYLOAD
INTEGRITY_FAILURE
AUTHZ_REJECTED
REDIS_TIMEOUT
CIRCUIT_OPEN
SOURCE_FALLBACK_DENIED
```

**Never collapse all exceptions into `MISS`**, especially when newer formats write to shared keys.

### When Is Source Fallback Allowed?

If the cache is purely an optimization over an authoritative DB/source, an unreadable entry may fall back to source provided you enforce:

- QPS/concurrency budgets.
- Per-key coalescing across concurrent callers.
- Request deadlines and retry budgets.
- Schema-aware negative/repair policies.
- Alerts on decode failures and version distributions.
- Authorization checks before fetching private data.
- Conditional writes so source revisions never regress.
- Quarantine/eviction bounds for invalid keys without wiping all of Redis.

When source headroom is exhausted, return 503/degraded responses rather than unbounded DB queries.

## 42. Poison-Pill Values and Read-Repair Loops

A "poison pill" is a cache entry that fails decoding on every read:

```text
t0 Reader V2 GET key K, gets unsupported V99.
t1 Reader treats failure as MISS, loads DB.
t2 Writer still on V99 writes unsupported bytes back.
t3 Reader V2 GET K, fails again.
t4 Thousands of requests loop DB loads.
```

Blindly running `DEL K` on every error also triggers invalidation storms and races against writers.

### Mitigations

1. Increment `cache_decode_failed_total{schema,errorCategory,region}` (bounded schema enum/version).
2. For invalid byte entries, apply bounded quarantine or targeted eviction per policy.
3. Coalesce repairs per key.
4. Forbid infinite retries; enforce cooldown/backoff.
5. When a schema is unsupported because **an old app still runs**, fix rollout/namespaces instead of looping deletes.
6. Keep source fallbacks inside the global budget.
7. If the entry is a security marker, never blindly delete it and bypass permissions.
8. Audit incidents and save sanitized hashes/metadata of bad values in secure diagnostics—never raw PII.

**Serializer mismatches require fixing the producer/reader contract**, not throwing more Redis RAM at the problem or wiping caches repeatedly.

## 43. Circuit Breakers and Source Budgets Protect Fallbacks

Redis circuit breakers should track **Redis transport health**; malformed values do not mean the Redis server is down.

Architecture:

```mermaid
flowchart TD
    R["Redis GET bytes"] --> C{"Redis transport result"}
    C -->|Timeout/connection| E["Redis breaker records infra error"]
    C -->|Bytes| D["Schema decoder + validation"]
    D -->|Valid| H["Value HIT"]
    D -->|Invalid| Q["Decode anomaly / optional quarantine"]
    C -->|Nil| M["MISS"]
    E --> B["Source fallback policy"]
    Q --> B
    M --> B
    B --> P{"Source permit + authz + deadline"}
    P -->|Allowed| S["Authoritative source load"]
    P -->|Denied| F["Bounded failure / permitted safe stale"]
```

Both `MISS` and invalid payloads may need the source, yet **reasons and alerts** differ. An open Redis breaker does not imply bad codecs; a source breaker protects the DB separately.

### Mandatory Tests

- 100% Redis MISSes never trip the Redis transport breaker.
- Surge of malformed bytes spikes decode alerts while source budgets still prevent DB overload.
- Redis timeouts increment infra metrics without negative caching.
- Invalid payload + unavailable source never returns zero/default prices or stale permissions.
- Once writers are fixed, read repair does not enter a hot loop.

## 44. Cache Encryption and Key Rotation Are Version Compatibility Too

Sensitive entries may be encrypted at the application layer before Redis storage. The wire envelope may need:

```json
{
  "envelopeVersion": 2,
  "encryption": {
    "algorithm": "AES-256-GCM",
    "keyId": "cache-key-2026-q4",
    "nonceEncoding": "base64"
  },
  "schemaVersion": 3,
  "ciphertext": "<base64-bytes>"
}
```

This is a **metadata model**; implement nonces, auth tags, and encodings using vetted crypto libraries—never roll custom production crypto from an illustration.

### Version Cases to Support

- V1 writer encrypted with key A; V2 reader still decrypts A while TTL remains.
- V2 writer switches to key B; can V1 readers decrypt B? If not, separate namespaces or upgrade readers first.
- KMS/key-provider outages: bytes exist yet cannot decrypt.
- Emergency revocation of key A: do not let a V1 rollback keep using compromised key A.
- Expiring old ciphertexts/keys does not automatically complete KMS key rotation.
- Integrity/authentication failures must reject without returning garbage plaintext.
- Re-encrypting ciphertexts must never reset source revisions or extend TTLs improperly.

**Encryption key version, schema version, and source revision are three distinct concepts.** Destroying an old key prematurely renders cached bytes permanently unreadable—account for this in rollout and incident plans.

## 45. HTTP/CDN Serialization and Representation Versions

While the focus is Redis/Caffeine, apps also cache HTTP responses:

```http
GET /api/catalog/p17
Accept: application/json
```

In V2, response fields, `Content-Type`, or representation semantics change.

Test:

- Can older clients parse JSON containing new fields?
- Distinctions between `public` and `private` cache-control headers.
- `Vary`/cache key dimensions include content negotiation, locale, and currency when body changes.
- Does `ETag` change whenever body or schema changes?
- Proper CDN purge or URL versioning.
- Can CDNs refill from V1 origins during mixed deploys and retain stale representations after 100% V2?
- Private responses must never enter shared caches merely because JSON parses cleanly.
- `304 Not Modified` validates `ETag` for the matching variant/version.
- Can offline browser/mobile clients retain old payloads past Redis TTL?

**Redis schema migrations do not refresh CDN or browser caches.** End-to-end tests must check wire boundaries both server-to-cache and server-to-client whenever HTTP caching is enabled.

## 46. Cross-Language Compatibility: Java, Node.js, Go

A Redis value written by Java may be read by Node.js or Go workers.

Common pitfalls:

| Issue | Java | JS/Go | Test |
| --- | --- | --- | --- |
| 64-bit `long` | Exact `long` | JS `Number` precision limit | Large IDs/quantities over JSON |
| Decimal | `BigDecimal` | JS `Number`; Go decimal libs | Cents, rounding |
| Timestamp | `Instant`/`OffsetDateTime` | `Date`/UTC/`time` package | ISO string vs epoch units |
| Empty vs null | `Optional`/null/reference | `undefined`/null; Go pointers | Missing/null tests |
| Map iteration order | Never rely on order | Map/JSON encoder dependent | Canonicalization/hashing |
| Enum | Java `enum` | String union/enum | Unknown values |
| Unicode | UTF-16 Java `String`s | UTF-8 / JS UTF-16 semantics | NFC/NFD/emojis |
| Binary bytes | `byte[]` | `Buffer`/`[]byte` | Compression/headers/length |
| Boolean | `true`/`false` | `true`/`false` | Reject `"true"` strings |
| Field casing | `camelCase`/`snake_case` | Framework config | Aliases/schemas |

### Bidirectional Checks

- Java V1 writer → Node/Go reader.
- Node/Go writer → Java V2 reader.
- Numeric boundaries: $2^{53}-1$, $2^{53}$, `Long.MAX_VALUE`.
- ISO timestamps with non-zero timezone offsets.
- Duplicate JSON keys when writer and reader parsers differ.
- Invalid UTF-8 and Unicode normalization.
- Binary unknown fields and union variants.
- Size limits and truncated byte arrays.
- Permission/projection tenant guards, not parsing alone.

**Cross-language contract tests must exchange identical raw bytes**, never re-encoding fixtures through another parser on either side and masking subtle differences.

## 47. Source-of-Truth Schema Differs From Cache DTO Schema

Adding a DB column should not automatically change cached DTOs:

```text
DB ProductEntity rev42:
  id, title, priceMinor, currency, internalCost, supplierContract

Public cache ProductSummary V2:
  id, title, priceMinor, currency
```

Serializing JPA entities directly inflates Redis payloads and leaks private fields on DB changes. Instead:

- Use explicit DTO projections/allowlists.
- Snapshot-test the serialized field set.
- Assert fixtures exclude `internalCost` and `supplierContract`.
- Verify new entity columns never leak into cached JSON.
- Check custom `ObjectMapper` modules/mixins for hidden property leakage.
- Measure payload bytes before/after releases.
- Plan DB migrations and cache schema migrations separately.

### Field-Level Privacy Compatibility

Suppose a V1 cached projection contains a field forbidden by V2 policy. The V2 decoder **must not** treat the V1 payload as valid merely because it parses. Require projection/policy generations or reload from source to strip forbidden fields.

**Backward decoding must never grant backward authorization.**

## 48. Delete/Recreate With the Same ID: Incarnations and Tombstones

Entity `p17` is deleted and recreated with the same logical ID. If cache stores only:

```text
key = product:p17
revision = 7
```

an old loader from the previous "incarnation" can refill the deleted payload. Source revisions may reset in the new incarnation, making `7 > 1` yield wrong conclusions.

### Verify

- Stable entity incarnations/generations or globally monotonic source versions across identity lifetimes.
- Deletion tombstones/revisions on delete.
- Old loaders cannot resurrect pre-delete records.
- Negative `NOT_FOUND` caches invalidate on recreate.
- V1/V2 serializers preserve incarnation markers.
- Rollbacks never resurrect pre-delete payloads.
- Tombstone TTLs outlive delayed workers per contract.
- Include incarnation in key namespaces where appropriate.

**Schema compatibility does not imply identity-lifecycle compatibility.** In distributed caching, a type-valid value can still belong to a replaced entity.

## 49. Measuring Decode Errors and Active Schema Versions

Suggested metrics:

| Metric | What to watch |
| --- | --- |
| `cache_deserialize_total{region,schema,outcome}` | Success/unsupported/malformed/integrity |
| `cache_serialize_total{region,schema,outcome}` | Writer errors and version split |
| `cache_legacy_read_total{region,schema}` | When V1 readers can retire |
| `cache_schema_version_mismatch_total{region}` | V1/V2 read collisions |
| `cache_repair_attempt_total{reason,outcome}` | Poison-pill loops and bounded fallbacks |
| `cache_fallback_source_total{reason,outcome}` | DB QPS driven by decode failures |
| `cache_value_size_bytes{region,schema}` | Memory/network footprint |
| `cache_decode_duration_seconds{region,schema}` | CPU/p99 |
| `cache_valid_revision_rejected_total{region}` | Stale data guard |
| `cache_invalid_projection_rejected_total{region}` | Tenant/security schema mismatch |
| `cache_migration_inflight{region}` | Dual-read/repair rollout |
| `cache_redis_hit_ratio_conditional` | Cache efficiency with right denominator |
| `source_budget_denied_total{reason}` | Source overload protection |

These are logical metric names, not Spring/Micrometer defaults. Keep version labels to bounded enums (`V1`/`V2`/`V3`/`OTHER`), never arbitrary user strings. Never put raw cache keys, user IDs, tenant IDs, or producer build SHAs into high-cardinality labels.

### Alert Severity

- Security/projection violations: top incident-policy priority.
- Decode errors spiking while user SLOs/source loads degrade: page.
- Legacy reads declining slowly: ticket.
- Unknown schema on a few keys with bounded source fallback: warning and targeted investigation.
- Post-release decode latency/byte growth with healthy SLOs: performance review.

## 50. Benchmarking Encode/Decode, Capacity, and DB Impact

Assume:

- 500,000 hot cache entries.
- Average serialized V1 payload: 1.2 KiB.
- Average serialized V2 payload: 1.8 KiB.
- Rolling migration retains both namespaces.
- Replication multiplies memory per replica; excluding Redis overhead.
- 20,000 eligible requests/s.
- Overall cache hit ratio drops from 98% to 70% on namespace switch.
- Each source miss equals one DB load in the simplified model.

V1 payload footprint:

$$
M_{V1}=500{,}000\times1.2\ \mathrm{KiB}
\approx585.94\ \mathrm{MiB}
$$

V2 payload footprint:

$$
M_{V2}=500{,}000\times1.8\ \mathrm{KiB}
\approx878.91\ \mathrm{MiB}
$$

Holding both V1 and V2 simultaneously:

$$
M_{\text{dual,payload}}\approx1{,}464.85\ \mathrm{MiB}
\approx1.43\ \mathrm{GiB}
$$

This covers **serialized payloads only**—excluding Redis key metadata, allocator fragmentation, replication, persistence buffers, connection buffers, and headroom. Do not multiply replicas when quoting **single-instance** memory; total fleet memory depends on topology.

Normal DB loads:

$$
Q_{\mathrm{DB,normal}}=20{,}000(1-0.98)=400/s
$$

During cold migration:

$$
Q_{\mathrm{DB,cold}}=20{,}000(1-0.70)=6{,}000/s
$$

Delta = **5,600 extra DB reads/s** over baseline, before single-flight and source limits. A "format-valid" migration can still cause a DB outage if cold misses and dual-write overhead are ignored.

### Load Tests to Run

1. Payload size distribution (p50/p95/p99 bytes), not just average.
2. Encode/decode throughput and CPU allocations.
3. Redis GET/SET RTT and network bytes/s.
4. Caffeine L1 heap/GC pressure from V2 DTOs.
5. Redis `maxmemory`/eviction/cold-start dynamics.
6. DB source QPS and permit denials.
7. API request p95/p99 and error rates.
8. Violation rates for source revisions and permissions.
9. Mixed V1/V2 rollout and rollback behavior.
10. Hot-key vs long-tail distributions, never uniform random alone.

## 51. Case Study A: Changing Spring Cache Serializer During Rolling Deployment

Hypothetical context:

- 12 Spring Boot pods using `RedisCacheManager`.
- V1 serialized `ProductSummary` with Java class metadata.
- V2 switches to a stable JSON DTO schema without class metadata.
- Redis region `productSummary` initially uses a shared key prefix.
- V2 canary serves 20% traffic while V1 pods remain live.
- Cached values have up to 2 hours TTL remaining.
- Rollback must complete within minutes.

### Incident

```text
V1 Redis SET: {"@class":"com.shop.ProductSummary","id":"p17",...}
V2 Redis SET: {"schemaVersion":2,"payload":{"id":"p17",...}}

V1 reader sees V2 bytes -> missing type metadata/serializer mismatch.
V2 reader sees V1 bytes -> missing schemaVersion.
Both treat decode errors as MISS -> DB QPS surges.
Interleaved cache REFILLs flip value bytes back and forth.
```

### Design and Testing

1. Never let incompatible V1 and V2 writers contend on the same Redis key.
2. Introduce a `productSummary:v2` namespace for new writers.
3. V2 readers may do bounded reads of legacy V1 **only when** a migration decoder is reviewed and source revisions match.
4. V1 readers look up V1 namespace only and never touch V2 bytes.
5. Separate feature flags for enabling V2 codec vs V2 reader.
6. Test both versions' real `RedisCacheManager` prefixes/serializers, not isolated `ObjectMapper`s.
7. Test 20% canary and 100% V1 rollback while Redis holds both V1 and V2 entries.
8. Test source QPS/cold refills, Redis memory, and overlapping TTLs.
9. Test source rev260 updates while old loader rev259 runs; conditional publication prevents staleness.
10. Once legacy readers/writers are gone, let V1 keys age out via TTL/horizon instead of `FLUSHALL`.

**Takeaway:** changing a serializer can be a **breaking wire contract** even when method names and business DTOs stay identical.

## 52. Case Study B: Adding an Enum Status Causes Business-Wrong Cache Hits

Context:

- Catalog V1 uses `ACTIVE` and `DISCONTINUED`.
- V2 adds `PAUSED`: temporarily unpurchasable yet still visible.
- Old V1 reader falls back unknown enums to `ACTIVE`.
- V2 writes `PAUSED` into the shared Redis namespace.

V1 readers do not throw—they return `ACTIVE` and checkout permits purchases. The system suffers **silent semantic corruption**.

### Mandatory Tests

- Golden V2 fixture containing `PAUSED`.
- V1 readers must reject or map to **safe non-purchasable** semantics per contract, never `ACTIVE`.
- V2 readers accept V1 `ACTIVE`/`DISCONTINUED` accurately.
- Mixed V1/V2 writer/reader tests forbid checking out `PAUSED` items.
- V1 rollback while Redis holds `PAUSED`: fail closed or isolate schema namespaces.
- Source fallbacks on rejection stay within budget.
- If V1 responses are cached in a CDN, test `ETag`/representations for new semantics.
- Metrics distinguish `UNKNOWN_ENUM` from Redis transport timeouts.

**Lesson:** tests checking only that deserialization throws no exception can be more dangerous than failing tests. Assert the **expected business outcome**.

## 53. Case Study C: Cached User Profiles and Policy Changes

A V1 profile cache stores:

```json
{
  "schemaVersion": 1,
  "payload": {
    "userId": "u17",
    "displayName": "An",
    "workEmail": "an@example.test",
    "personalPhone": "<redacted>"
  }
}
```

V2 policy removes `personalPhone` visibility for `DIRECTORY` viewers, and V2 DTO drops that field.

### Risks

- Jackson V2 ignores unknown `personalPhone` and parses cleanly, yet generic map serializers might pass private attributes through to HTTP responses.
- Lingering V1 pods may re-cache full profiles.
- Redis V1 keys still HIT; V2 skips viewer/current policy revision checks.
- A V2 rollback can re-expose forbidden fields.

### Security Tests

1. Seed a full V1 profile fixture while the viewer holds only `DIRECTORY` scope.
2. V2 endpoint returns **allowlisted fields only**, never echoing unknown/private attributes.
3. If privacy policy tightens after revocation, current authorization blocks V1 cached private projections.
4. V1 pod's Caffeine L1 must not refresh full data for unauthorized viewers.
5. Cross-tenant users cannot read another tenant's V1 payload despite matching `entityId`.
6. If the policy service is unavailable, never honor stale `ALLOW`s just because the decoder succeeded.
7. Track `policy_generation_mismatch` and security canaries.
8. Never log raw `personalPhone` fixtures into CI artifacts or production logs.

**Backward decoding does not grant legacy permissions.** Privacy-sensitive migrations require policy/projection sign-off, not serializer approval alone.

## 54. Case Study D: 1% Corrupt Cache Causes 100% DB Load

Context:

- A batch of V2 records accidentally serialized `priceCents` as a JSON string.
- Strict V2 decoder rejects 1% of keys.
- 100,000 API requests/s, with 90% hitting the top 1% hot keys.
- Redis GET succeeds (2 ms latency).
- Error handler treats deserialization failures as `MISS` and queries DB per request.

**1% broken keys understates request impact.** Because hot keys carry most traffic, source QPS jumps near 90,000/s without single-flight and DB budgets.

### Right Remediation Path

1. Measure cohorts by **requests/retries/keys**, not affected key % alone.
2. Tag decode errors `SCHEMA_TYPE_MISMATCH`, distinct from Redis transport failures.
3. Coalesce per-key repairs and enforce source permits.
4. Target-invalidate/quarantine bad entries by key scope.
5. Fix the V2 writer serialization bug rather than simply purging Redis.
6. Enforce current source revisions in read repairs.
7. Stress-test repeated poison-pill requests confirming DB QPS never breaches cap.
8. Watch API p99, denied fallbacks, and cache recovery.
9. Test whether rolling back V1 can decode affected keys before deciding to roll back.
10. Never run `FLUSHALL` on a shared Redis instance for 1% broken keys.

**A handful of hot keys can trigger massive load amplification** under traffic skew.

## 55. Case Study E: Protobuf V2 Java Producer and Go V1 Consumer

A Java producer uses Protobuf schema V2:

```proto
message Product {
  string product_id = 1;
  int64 price_minor = 2;
  string currency = 3;
  bool purchasable = 4;
}
```

A Go consumer uses schema V1 containing fields 1–2 only.

### Conditionally Safe Case

When V2 preserves fields 1–2 with identical wire types and semantics, Go V1 parses known fields and skips unknown ones—**only if Go V1 business logic does not depend on `currency`/`purchasable`**.

If V2 begins writing multiple currencies while Go V1 assumes VND, parsing "succeeds" with wrong prices. If Go V1 performs binary read-modify-write, preserving unknown fields depends on the runtime/serialization path; mapping into domain DTOs strips them.

### Tests Needed

- Real V1 descriptor/reader compiled from the prior release schema, never regenerated from V2.
- Binary V2 fixture produced by the Java producer.
- Go V1 decode + domain assertions.
- Go V1 re-encode after modification: does V2 still see required fields?
- Test `int64` boundaries, unknown enums, proto presence, and optional fields.
- Test `reserved` field numbers when V1 dropped fields.
- When semantics diverge, switch to a V2 key namespace/topic or upgrade readers first.
- Compare Redis payload size and CPU against JSON.

**Protobuf assists schema evolution; it never replaces business compatibility tests.**

## 56. Hands-On Exercise: Planning a Schema V1 → V2 Test Suite

A `DATA_CACHING` system has:

- Spring Boot/Java 17, Caffeine L1, and Redis L2.
- 30 API pods, with up to 10 V1 pods remaining active during V2 canary.
- Redis V1 TTL is 4 hours; V1 writers can refresh and reset TTL.
- Shared Redis key: `cache:prod:t42:productSummary:p17`.
- V1 JSON holds `productId`, `priceCents`, `status` = `ACTIVE`/`INACTIVE`.
- V2 adds `currency` and status `PAUSED`; USD becomes possible.
- V1 defaults missing currency to `VND` and unknown status to `ACTIVE`.
- Average Redis payload: V1 = 1 KiB, V2 = 1.6 KiB.
- 300,000 hot entries.
- Request rate 25,000/s; pre-rollout effective valid hit = 98%.
- Enabling a new V2 key namespace yields initial expected valid hit = 75%.
- Source DB safe additional capacity = 1,000 reads/s.
- A separate user-profile region in the same Redis holds private data that must remain untouched.
- A V2 writer may finish after DB revision changes.
- Rollback must succeed even with V2 bytes lingering in Redis.

### Questions

1. Is sharing the Redis key safe if V1 readers cannot handle `PAUSED`/`USD`?
2. Why is a V2 round-trip test insufficient?
3. Which cells of the V1/V2 reader–writer matrix are required during simultaneous canary traffic?
4. If V1 ignores unknown `currency` and defaults to VND, is it business forward-compatible?
5. What should a V2 reader do on a V1 payload lacking currency if historical V1 was VND-only vs if V1 also supported USD?
6. What are the pros and cons of using a `schemaV2` key namespace?
7. On V1 rollback while Redis holds V2 keys, is `FLUSHALL` necessary?
8. V1 TTL is 4 hours while old writers keep refreshing: when can V1 decoders be retired?
9. If source revision increments while an old V1 loader runs, what prevents backward overwrites?
10. Is Redis `GET nil` equivalent to a JSON decode failure?
11. When V2 decoding fails with `UNKNOWN_ENUM`, may it negatively cache `NOT_FOUND`?
12. How do you test raw binary bytes via Redis without writer and reader sharing the same codec?
13. Why does a unit test on `new ProductService(...)` fail to prove `@Cacheable` works?
14. Compute payload memory separately for 300,000 V1 values and 300,000 V2 values (excluding overhead).
15. Compute total payload if holding the full V1 and V2 hot sets simultaneously.
16. Compute pre-rollout DB reads/s at 98% effective hit rate.
17. Compute DB demand right after namespace switch at 75% hit rate.
18. Is 1,000/s additional safe DB capacity enough for an instant full switch?
19. A cached V1 user profile contains a phone field newly banned by V2 policy: is valid JSON parsing enough to return it?
20. A corrupt compressed entry has a valid checksum yet no authentication: does the checksum prove no tampering occurred?
21. If V2 writers encrypt with key B and rollback V1 lacks access to B, what is needed for rollback?
22. List the top metrics and 5 highest-priority tests before enabling V2 writers.

## 57. Answers and Reasoning

**1. Not safe on a shared key.** V1 can read V2 bytes and interpret `PAUSED` as `ACTIVE` and `USD` as `VND`, corrupting purchasability or pricing. Separate formats/namespaces or upgrade V1 readers to handle them safely before enabling V2 writers.

**2. V2 round-trip checks V2→V2 only.** Rolling deployments also exercise V1→V2, V2→V1, V1 rollback over V2 bytes, malformed bytes, semantics, and provider serializers.

**3. Matrix:** V1 writer/V1 reader baseline; V1 writer/V2 reader backward; V2 writer/V1 reader forward or explicitly isolated; V2 writer/V2 reader; plus V1 rollback while Redis holds V2 values.

**4. No.** Syntax parses yet currency semantics break, risking wrong prices and checkouts.

**5.** If historical V1 strictly guaranteed VND, V2 may map `currency=VND` and validate. If V1 ever wrote USD without metadata, never guess: reload from source/verify version or run an explicit migration.

**6.** `schemaV2` isolates old readers from new formats and eases rollbacks, at the cost of extra memory and cold caches requiring source budgets/warmups.

**7. No by default.** V1 returns to its known V1 namespace while V2 bytes expire/clean up separately. Running `FLUSHALL` on shared Redis wipes unrelated private/profile caches and causes a source avalanche.

**8. Never just wait 4 hours from deploy time.** Old writers refresh TTLs; verify the last old writer stopped, then wait max TTL/retention (or run safe targeted cleanup) and confirm zero legacy reads.

**9.** Source revision/epoch fencing, conditional writes/versioned keys, revision floors/tombstones—never `DEL` alone.

**10. No.** Nil is a normal cache `MISS`; decode errors mean an entry exists with bad format/semantics and must be instrumented separately.

**11. No.** `UNKNOWN_ENUM` does not prove the product is absent. Reject and fall back to source within budget; never cache fake `NOT_FOUND`.

**12.** Freeze fixture bytes emitted by a V1 writer release; seed raw bytes into test Redis; have the real V2 reader decode and validate (and reverse if shared-key); inspect bytes, TTL, prefixes, and provider configs.

**13.** Spring caching advice runs via proxy. Direct instantiation skips `CacheInterceptor`. Integration tests must invoke the Spring bean through the real context/proxy.

**14. V1 payload memory:**

$$
300{,}000\times1\ \mathrm{KiB}=300{,}000\ \mathrm{KiB}
\approx292.97\ \mathrm{MiB}
$$

V2:

$$
300{,}000\times1.6\ \mathrm{KiB}=480{,}000\ \mathrm{KiB}
\approx468.75\ \mathrm{MiB}
$$

**15. Total dual-format payload:**

$$
M_{\mathrm{dual}}\approx292.97+468.75
=761.72\ \mathrm{MiB}
$$

Excludes Redis metadata, keys, fragmentation, replication, and persistence; real RAM is higher.

**16. Pre-rollout DB demand:**

$$
Q_{\mathrm{DB,normal}}=25{,}000(1-0.98)=500/s
$$

**17. Post-namespace-switch DB demand:**

$$
Q_{\mathrm{DB,cold}}=25{,}000(1-0.75)=6{,}250/s
$$

**18. Insufficient.** Additional demand $6{,}250 - 500 = 5{,}750/\text{s}$ exceeds the 1,000/s safe headroom. Use canarying, per-key single-flight, source QPS/bulkheads, controlled prewarming, TTL/capacity planning, and load shedding when no safe fallback exists.

**19. No.** Authorization and field-level policies must run on cache HITs too. V2 DTOs must allowlist fields and verify current policy revisions and tenant scopes. Ignoring unknown fields does not validate projections.

**20. No.** Checksums catch random corruption; an attacker modifying data can recompute the checksum. Use cryptographic integrity/authentication if tampering is in the threat model.

**21.** Grant rollback V1 readers decryption access to key B per policy, or isolate V2 ciphertexts into a separate namespace. Never re-enable a revoked key A solely for rollback convenience.

**22. Metrics:** decode errors by schema/error, legacy reads, source fallbacks/denials, Redis L2 conditional hits, value bytes, decode p99, source revision mismatches, security policy mismatches, DB QPS/latency/API SLOs. **Tests:** V1 fixture→V2 reader; V2 fixture→V1 reader or isolation; raw Redis/Spring proxy; unknown enum + currency correctness; bad Redis payload + bounded fallback. Add old-loader races, TTL, encryption rotation, and rollback game-day tests.

## 58. Runbook When a Release Triggers Cache Deserialization Errors

### Phase A — Scope the Incident

1. Identify affected routes/regions and whether failures occur on V1 or V2 pods.
2. Check `schemaVersion` distribution, decode error types, and source fallbacks.
3. Confirm whether Redis `GET` returned bytes or timed out—two completely different failures.
4. Correlate against deployment timeline and V2 writer/feature-flag toggles.
5. Monitor DB pools/QPS and API p95/p99 to prevent fallback avalanches.
6. Check for any privacy/authorization violations.
7. Identify exact key codecs, prefixes, and serializers of every active writer and reader.
8. Check remaining Redis TTLs and whether legacy writer jobs are still refreshing TTLs.

### Phase B — Containment

1. Pause V2 writers or feature flags emitting incompatible formats.
2. Keep source fallback budgets active—never disable rate limiters just to "cut 503s".
3. Never run `FLUSHALL` when only one cache region is broken.
4. If shared keys already contain mixed formats, consider a versioned namespace switch within capacity budgets.
5. Target-evict/quarantine corrupted keys when data classification allows.
6. On permission/private regions, fail closed and never serve stale `ALLOW` or private projections.
7. Fence writes from lingering old consumers or stop them per release plan.
8. Audit actions, affected versions, and decisions.

### Phase C — Diagnosis & Fix

1. Capture **exact raw bytes** in a safe test environment from a sanitized failed key.
2. Inspect headers, magic bytes, `schemaVersion`, encryption, compression, and configs.
3. Run V1/V2 golden fixtures through V1/V2 readers.
4. Check newly required fields, nulls, enums, class types, and units.
5. Compare business canonical values against DB source revisions.
6. Check if `CacheErrorHandler` swallows exceptions into `MISS`.
7. Check whether source fallbacks cause repair loops or hot-key storms.
8. Fix codecs, namespaces, or producer gates, and add a regression fixture.
9. Run mixed-version integration and rollback tests.
10. Once verified, canary against an isolated keyspace with full metrics.

### Phase D — Recovery & Verification

1. Confirm invalid/unsupported decode errors drop.
2. Confirm DB QPS and pool waits return within headroom.
3. Confirm conditional cache HITs climb without serving improper stale copies.
4. Confirm source revision, tenant, and policy guards still enforce on HIT.
5. Confirm zero old incompatible writers remain past cutoff.
6. Confirm Redis memory and key counts fit within dual-namespace capacity.
7. Confirm rollback was genuinely tested, not just documented.
8. Record post-incident root cause, added tests/contracts, and cleanup schedules.

**Never declare an incident resolved merely because deserialize errors hit zero if the app shifted every read onto DB fallback and the DB is now redlining.**

## 59. Anti-Patterns in Cache Compatibility Testing

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Testing only `encodeV2→decodeV2` | Misses old/new compatibility | Golden fixtures V1/V2 |
| Regenerating fixtures from current encoder every run | Shared encoder/decoder bugs stay green | Freeze bytes from released writers |
| JSON parse success = pass | Silent semantic corruption | Assert domain invariants |
| `ignoreUnknown=true` on every DTO as sufficient | Critical/sensitive unknowns silently dropped | Field-level compatibility review |
| Missing `long` price → `0` | Wrong free price without exceptions | Required fields/validation |
| Unknown enum → `ACTIVE`/`PUBLIC`/`ALLOW` | Wrong business/permission decisions | Safe rejection/explicit sentinel |
| Old reader writes V2 value after ignoring unknowns | Drops V2 fields | Cross-version read-modify-write tests |
| Serializing Java enum ordinals | Reordering corrupts values | Stable wire names/IDs |
| Using Java `ObjectInputStream` for Redis bytes | Gadget/class coupling | Typed allowlisted serialization |
| Changing serializer config on shared key | Mixed bytes fail continuously | Versioned namespace/migration plan |
| Assuming `@Cacheable` uses JSON without checking `CacheManager` | Prod format differs from tests | Real provider integration |
| Calling POJOs directly and assuming caching works | Spring proxy never exercised | Spring context/proxy tests |
| Testing Caffeine only without raw Redis bytes | Misses network codec boundary | Testcontainers/Redis byte fixtures |
| Skipping null/negative marker migrations | False 404s and empty values | Typed outcomes/negative scope tests |
| Treating Redis decode errors as `MISS` | DB avalanche and masked errors | Typed decode errors + bounded fallback |
| Catching exceptions and returning default Product/price | Silent corruption | Reject + authoritative source |
| Counting Redis `GET nil` as serialization error | False alerts/circuit trips | Track `MISS` separately |
| Deleting on decode fail and retrying endlessly | Poison-pill/repair storm | Per-key cooldown/budget |
| Not testing V1/V2 pods side by side | Unexpected rolling deploy breakage | Mixed-process integration |
| Not testing rollback over V2 bytes | Old readers crash on rollback | Rollback game day |
| Equating `schemaVersion` with `sourceRevision` | Conflates format with freshness | Separate all three version domains |
| Resetting TTL on every migration | Stale data lives forever | Preserve absolute deadlines |
| Letting old loaders write after invalidation | Old revisions resurrect | Conditional version fencing |
| Forgetting DELETE/RESTORE incarnations | Deleted entities reappear | Tombstone/incarnation tests |
| Caching and auto-serializing full JPA entities | PII/lazy proxies/schema drift | Immutable allowlisted DTOs |
| Not testing compressed/encrypted variants | Readers fail decoding post-rollout | Header/rotation fixtures |
| Treating checksums as authentication | Cache tampering goes undetected | AEAD/MAC per threat model |
| Unbounded payload/decompression sizes | DoS/memory spikes | Size/depth/CPU bounds |
| Ignoring value size/Redis memory | Dual schemas trigger eviction | Capacity/load tests |
| Purging entire Redis for schema fixes | Service-wide DB avalanche | Targeted versioned cleanup |
| Tracking decode failures without source denials | User failures masked | SLO + source budget metrics |
| Removing legacy readers before old writers stop | Old bytes keep arriving | Active writer inventory + TTL horizon |
| Treating CDN HIT as fresh Redis value | Edge holds stale representations | End-to-end version/`ETag` tests |
| Logging raw failed payloads and tokens | Exposes sensitive data | Redacted metadata/correlation |
| Testing on production Redis | Corrupts live data/throughput | Isolated Testcontainers/staging |

## 60. Acceptance Checklist for Serialization and Version Compatibility

### Wire Contract and Schema

- [ ] Identified exact Redis provider, key serializer, value serializer, and prefix.
- [ ] Defined `schemaVersion` or versioned namespaces for breaking changes.
- [ ] Kept schema version separate from source revision and authorization policy generation.
- [ ] Used immutable DTO schemas; never serialize JPA entities directly.
- [ ] Defined explicit semantics for enum, nullable, missing, and default fields.
- [ ] Tested changes to field types, units, currencies, and timestamps.
- [ ] Accounted for cross-language integer precision, decimals, UTF-8, and timezones.
- [ ] Confirmed unknown fields never pass sensitive attributes into responses.
- [ ] Verified integrity, size/depth limits, and resilience to malicious bytes.
- [ ] Defined compression/encryption header formats and key-rotation policies if used.
- [ ] Eliminated unsafe dynamic polymorphism and native deserialization.
- [ ] Enforced projection/tenant/entity/schema guards before using cached values.

### Compatibility and Migration

- [ ] Frozen golden fixtures from older writer releases.
- [ ] Built a V1/V2 reader–writer matrix matching actual deployment overlap.
- [ ] Verified new readers decode old writer bytes or follow a clear migration path.
- [ ] Verified old readers handle new writer bytes or use isolated namespaces.
- [ ] Asserted business semantics, not parse success alone.
- [ ] Tested read-modify-write for critical unknown fields.
- [ ] Ran mixed-process integration tests against a shared Redis test namespace.
- [ ] Tested rollback while V2 bytes remain in Redis.
- [ ] Inventoried and scheduled retirement for legacy background workers/consumers.
- [ ] Retained legacy readers past old-writer cutoff + TTL/retention horizon.
- [ ] Budgeted cold-warmup/source QPS for namespace changes.
- [ ] Bounded dual-write, dual-read, and shadow-read by rate, size, and freshness.
- [ ] Passed cache key codec determinism and collision tests.
- [ ] Avoided `FLUSHALL` as a routine migration step.

### Spring/Caffeine/Redis Runtime

- [ ] Tested the actual Spring `CacheManager`/Redis serializer from the application context.
- [ ] Tested calls through the proxy, not just self-invocations/POJOs.
- [ ] Tested Caffeine L1 HIT/MISS and Redis L2 raw-byte paths separately.
- [ ] Tested TTL/`PTTL` across read-repair, migration, and expiry boundaries.
- [ ] Tested negative-cache markers/null formats and `CREATE`/`RESTORE` invalidations.
- [ ] Classified decode failures separately from `MISS` and Redis timeouts.
- [ ] Prevented unsupported schemas from turning into fake `NOT_FOUND`.
- [ ] Protected cache invalidation against stale-revision refills from old loaders.
- [ ] Preserved tombstones/incarnations across delete/recreate lifecycles.
- [ ] Tested cross-tenant and permission revocation using authenticated identities.
- [ ] Tested Redis Cluster/Sentinel/replica routing if used in production.
- [ ] Isolated test Redis containers/namespaces from production credentials.

### Security and Correctness

- [ ] Cache HITs still execute current authorization checks where required.
- [ ] DTOs never auto-expose new private fields from source schemas.
- [ ] Older schemas never resurrect revoked permissions or cached `ALLOW`s.
- [ ] Invalid payloads never decode into default zero/free/public/allow values.
- [ ] Source revisions and policy generations are verified per freshness contract.
- [ ] Decompression bombs, invalid UTF-8, oversized, and deeply nested payloads are rejected.
- [ ] Raw cached values, PII-bearing Redis keys, tokens, and secrets stay out of logs.
- [ ] Retries/fallbacks enforce global source budgets and single-flight.
- [ ] Security-sensitive schema/invalidation incidents have audit trails.

### Metrics, Rollout, and Runbooks

- [ ] Decode error counters tracked by schema, region, and error category.
- [ ] Legacy-read/writer distributions and migration completion criteria tracked.
- [ ] Redis value sizes, encode/decode p99, and memory/eviction trends tracked.
- [ ] Source fallback attempts/denials, DB QPS/pool wait, and API SLOs tracked.
- [ ] Source revision mismatch and invalid projection counters tracked.
- [ ] Canary/feature gates decouple codec readers from writer semantics.
- [ ] Conducted rollout/rollback game days with mixed versions.
- [ ] Alerts set for poison-pill repair loops and hot-key source amplification.
- [ ] Targeted cleanup/legacy TTL plans and capacity headroom in place.
- [ ] Deterministic concurrent update/invalidation tests avoid sleep.
- [ ] Contract, integration, load, and security pipelines pass before production.
- [ ] Every decode incident has a runbook: identify bytes, contain, fix, verify.
- [ ] STEP 4 outputs are not mistaken for STEP 6 Content QA.

## 61. Conclusion

**Testing serialization and cross-version compatibility verifies cache correctness as objects, bytes, and applications evolve together.** Single-version serialize–deserialize unit tests prove only that the current codec reads its own output, never that rolling deployments or rollbacks are safe.

In `DATA_CACHING`, treat **wire schema/key versions, source revisions, and policy generations as independent dimensions**; pair **V1/V2 golden fixtures, reader–writer matrices, raw-byte Redis integration, Spring Cache proxies, mixed-process/rollback tests, domain invariants, and security checks**. When encountering incompatible payloads, **never flatten them into cache `MISS`/404**, never let retries/fallbacks trigger stampedes, and never serve stale or unauthorized data.

A trustworthy release proves three things together: **bytes decode**, **values carry the right meaning and scope**, and **the system keeps SLOs and source loads within bounds through rolling upgrades, rollbacks, and cleanup**. Only then does caching genuinely cut latency and cost while preserving correctness, freshness, and capacity as intended by the module.
