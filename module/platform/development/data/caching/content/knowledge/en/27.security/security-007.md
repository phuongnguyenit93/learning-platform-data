# Reducing Deserialization Risks from Untrusted Data

> **Chapter:** Security  
> **Module:** `DATA_CACHING`

## 1. A Cache Hit Can Become an Execution Point for Malicious Data

A Spring Boot system uses Redis to offload database traffic. The service fetches a product record:

```text
HTTP GET /api/products/P42
    → Spring Cache / Redis lookup
    → Read bytes from Redis
    → Deserialize bytes into an object
    → Return DTO to client
```

Under normal operation, this cuts latency. Yet when a Redis key/value is miswritten by another service, a compromised Redis account, an untrusted admin import, or user-controlled data saved by the app itself, **bytes read from cache were not necessarily produced by current code under the current schema**.

If the deserializer allows reconstructing **arbitrary Java types** from payloads, invokes gadget classes on the classpath, or allocates unbounded resources, a cache hit can cause:

- **Denial of Service (DoS):** CPU-heavy parsing, heap spikes, deep stacks, thread/connection exhaustion.
- **Wrong-type or wrong-context instantiation:** values bypassing validation or carrying invalid prices/roles/tenants.
- **Misread/miswritten data:** poisoned cache payloads treated as authoritative.
- **Code execution or side-effect risks** in deserialization mechanisms that trigger methods on object graphs; exact exploitability depends on runtime, classpath, and configuration.
- **Information leaks:** errors/logs exposing payloads, secrets, or internal class details.

This lesson does **not** aim to craft exploit payloads. We focus on design, code, tests, and operations to **shrink the attack surface and blast radius when cached data is untrusted**.

In **DATA_CACHING**, cache keys, TTL, eviction, invalidation, stampede prevention, Caffeine, Redis, and Spring Cache all reduce latency/origin load while protecting **correctness, freshness, and capacity**. Here we add **integrity and safety when converting bytes ↔ objects**, even when Redis sits inside a private network.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **serialization**, **deserialization**, **data validation**, and **authorization**.
2. Identify every **trust boundary** for cache payloads across multi-service/JVM environments.
3. Explain why `ObjectInputStream` and uncontrolled polymorphic deserialization are risky.
4. Choose concrete DTO/schema formats instead of reconstructing arbitrary object graphs.
5. Bound byte sizes, nesting depth, string lengths, field counts, and processing time.
6. Verify schema versions, tenants, resource identities, business invariants, and freshness after parsing.
7. Use Redis, Caffeine, and Spring Cache without letting cache hits bypass authorization.
8. Know when integrity/authenticity checks via MAC/AEAD are needed and how to protect cryptographic keys.
9. Design cache miss/fallback behavior for invalid payloads while preventing cache poisoning and miss storms.
10. Write defensive JUnit/Spring tests, monitor serializer anomalies, and handle incidents.

## 2. Definitions and Key Distinctions

**Serialization** turns an object/record into a byte sequence or interchange format:

```text
ProductView(id="P42", price=250000, version=8)
         ↓ serialize
{"id":"P42","price":250000,"version":8}
         ↓ UTF-8 encode
Byte array / Redis value
```

**Deserialization** reads bytes and reconstructs data structures:

```text
Redis value bytes
  → UTF-8 decoder / JSON parser
  → typed DTO
  → business validation
  → trusted-enough value for this use case
```

**Validation** checks whether parsed data satisfies schema, business invariants, scope, and freshness. Succeeding at JSON parsing **does not prove data is valid**.

**Authorization** answers whether the caller may perform the action. Even a schema-valid DTO **never grants permissions**; cache hits never replace authentication/authorization.

### 2.1. Comparison Table

| Concern | Question | Appropriate Tool |
| --- | --- | --- |
| Serialization | How is the object encoded? | JSON/CBOR/Protobuf, schema, serializer |
| Deserialization safety | Which types can the parser instantiate, and how much can it allocate? | Typed DTOs, allowlists, resource bounds |
| Integrity | Were bytes altered, mis-namespaced, or corrupted? | ACLs, checksum/MAC, AEAD where needed |
| Schema validation | Are fields/types/limits valid? | Validators, schema versions, constraints |
| Business correctness | Do ID/tenant/price/version match origin and request? | Invariants, `sourceVersion`, domain rules |
| Freshness | Is the entry still valid after DB writes? | TTL, invalidation, version verification |
| Authorization | Is the caller allowed to read/modify the resource? | Spring Security/PEP/PDP |

A safe parser **does not** fix stale `ALLOW` permissions; a valid MAC **does not** turn a v7 price into v8. Each property requires its own control.

### 2.2. "Untrusted" Is a Design Assumption, Not a Claim Redis Was Compromised

We are **not claiming** attackers control Redis. In distributed systems, cached bytes become untrusted to a reader whenever:

- Another service shares Redis while running an older serializer/schema.
- A Redis snapshot/import came from another environment or time.
- The app cached unvalidated payloads from HTTP/Kafka.
- Key collisions cause tenant A to read tenant B's entry.
- Redis ACLs/credentials are overly permissive.
- A buggy deployment writes malformed or gigantic JSON.
- Debug/admin jobs edit keys manually.
- Payloads turn stale or out-of-sync after failover.

**Crossing from "cache we manage" to "bytes eligible to reconstruct objects and serve requests" is always a trust boundary requiring verification.**

## 3. Mapping the Data Flow and Control Points

```mermaid
flowchart TD
    U[Untrusted request / event] --> VALID[Validate & authorize write]
    VALID --> DB[(Authoritative database)]
    DB --> PROJ[Build approved DTO]
    PROJ --> S[Typed serializer]
    S --> REDIS[(Redis value bytes)]
    REDIS --> R[Bounded byte read]
    R --> P[Strict typed deserializer]
    P --> SCHEMA[Schema & domain validation]
    SCHEMA --> SCOPE[Tenant/resource/version check]
    SCOPE --> L1[Caffeine L1 - typed DTO]
    L1 --> AUTH[Authorization at request boundary]
    AUTH --> RESP[Response / business operation]
    REDIS -. Redis ACL / credentials / network controls .-> SEC[Infrastructure controls]
    P -->|Invalid payload| INV[Evict/quarantine + metric + safe fallback]
    SCHEMA -->|Invalid| INV
    SCOPE -->|Invalid| INV
```

This diagram is conceptual. In real implementations, **authorization usually runs before accessing sensitive data**, including on Caffeine hits; do not read the diagram as permission to delay auth until after reading sensitive content. What matters is that **every data-return path** passes appropriate guards and Redis bytes never enter domain objects unchecked.

### 3.1. Trust Boundaries

1. **Request → service:** callers control paths/queries/bodies; never trust `userId`/`tenantId`.
2. **Service → shared Redis:** multiple writers, serializers, namespaces, deployments.
3. **Redis bytes → Java object:** parser/class loading/allocation—the core focus of this lesson.
4. **DTO → business decision:** validate domain rules/freshness/version.
5. **Object cache → caller:** authorization and tenant/action permissions.
6. **Snapshot/backup/import → Redis:** stale or out-of-origin data entering the cache.

Enforcing controls at each boundary beats assuming "bytes in a private network must be safe."

## 4. Threat Model for Redis / Caffeine / Spring Cache

| Data Source | How It Can Be Controlled or Wrong | Key Risk | Core Control |
| --- | --- | --- | --- |
| HTTP input → cache | Caller sends JSON/IDs/filters | Key collision, cache poisoning | Validation, trusted scope, canonical keys |
| DB entity → DTO | DB record has invalid field/old schema | Graph bloat or business inconsistency | Projection, DTO constraints |
| Shared Redis keyspace | Other service writes, edited/imported key | Untrusted bytes, schema mismatch | Namespaces, Redis ACLs, typed parser |
| Redis persisted snapshot | Pre-revocation/migration entry | Stale authorization/values | Versions/invalidation, payload schemas |
| Caffeine L1 | Mutable Java object reused | Cross-request mutation/data leak | Immutable DTOs, no shared mutable entities |
| Spring Cache provider | Unaudited default serializer | Native deserialization/polymorphic typing | Explicit serializer config, tests |
| Pub/Sub/Kafka refresh | Corrupted/spoofed event payload | Cache poisoning via background loader | Authenticate producers, validate schemas |
| Admin scripts | Broad write access | Mass key poisoning | Restricted ops/audits |

**Cached data is untrusted for parsing unless explicitly verified.** Even a payload with a valid MAC can hold the wrong business version or wrong tenant if the signer had a bug.

### 4.1. Assets to Protect

- Application process execution and privileges.
- Backend data/actions (files, networks, DBs) reachable by the process.
- JVM heap, CPU, thread pools, and DB/Redis connections.
- User/tenant confidentiality.
- Correctness of prices, quotas, policies, inventory, and DTO versions.
- Audit trails and recoverability when invalid payloads appear.

### 4.2. Security Objectives

A controlled cache-read failure must become a **miss/fallback or explicit error**, never:

- executing logic from a payload-chosen class type;
- granting permissions from untrusted cached `ALLOW`;
- deserializing an unbounded object graph;
- exhausting resources via retry/quarantine loops;
- returning another tenant's data;
- disguising serializer errors as official `NOT_FOUND`.

## 5. Java Native Serialization: An Especially Risky Surface

Java serializes objects via `Serializable` and `ObjectInputStream`. It has legitimate uses and compatibility semantics, yet **should never serve as an interchange format for untrusted payloads**.

### 5.1. Why Does It Differ from Reading a JSON DTO?

Java native deserialization reconstructs **arbitrary object graphs** across types; during reconstruction, the runtime and classpath classes can invoke hooks such as `readObject`/`readResolve` or related logic. Certain classes/libraries trigger unintended side effects when payloads dictate the object graph.

Depending on classpath and versions, uncontrolled deserialization creates severe risks, **not merely parse errors**.

**You do not need to run a gadget chain to prove the hazard:** letting external bytes choose types/object graphs already crosses the trust boundary.

### 5.2. Pattern Forbidden for Untrusted Data

```java
// ANTI-PATTERN - NEVER use on untrusted Redis / HTTP payloads.
Object object = new ObjectInputStream(inputStream).readObject();
```

Casting after `readObject()` finishes **does not prevent deserialization execution beforehand**:

```java
// Casting does NOT make native deserialization safe:
ProductView value = (ProductView) stream.readObject();
```

A trailing type check happens too late to prevent risks during object reconstruction.

### 5.3. `ObjectInputFilter` Is Only Supplementary Defense

If forced to read **existing legacy Java-serialized data**, the JDK offers `ObjectInputFilter` to cap types, depth, references, and byte/array sizes per configuration. Still, you must:

- **Allowlist strictly needed types** and deny everything else.
- Cap maximum depth/references/bytes/array lengths.
- Test against real object graphs, inheritance, proxies, and collections.
- Update filters whenever libraries/schemas change.
- Verify where the filter applies: per stream, factory, or global JDK config.

**Filters are not a license to deserialize arbitrary untrusted payloads**: misconfiguration, gaps, unexpected types, or resource exhaustion can still occur. Prefer **migrating to explicit, typed data formats**.

### 5.4. Java Class Versions and Cache Compatibility

JDK serialized payloads bind tightly to class identity, `serialVersionUID`/layout, and object graphs. Rolling deploys changing models throw `InvalidClassException`/`ClassNotFoundException`, turning the entire cache into misses and slamming origins.

Caches must handle **schema evolution**; explicit DTO formats (versioned JSON/Protobuf) usually fare far better than storing Java object graphs across deployments.

## 6. Polymorphic JSON: The Danger Is Letting Payloads Pick Types

JSON itself does not execute code. Risk emerges when deserializers **read type metadata from the payload** to instantiate arbitrary Java classes without tight restrictions.

### 6.1. Risky Pattern

```json
{
  "@class": "some.package.TypeSelectedByPayload",
  "field": "value"
}
```

If a generic deserializer trusts external `@class`/type IDs and the classpath holds classes with side effects, payloads can steer object instantiation far beyond "reading a product DTO."

There is no rule that "every `@class` equals instant RCE": actual severity depends on **serializer config, library version, allowed types, and attack surface**. Nevertheless, do not enable broad polymorphism for untrusted data caches.

### 6.2. Configurations to Audit

- Jackson default typing enabled for `Object` or unbounded abstract types.
- `@JsonTypeInfo(use = Id.CLASS)` or type IDs parsed from broad payloads.
- Generic serializers embedding type hints to store heterogeneous objects.
- Deserializers invoking class names from un-allowlisted fields.
- Custom modules constructing types with dangerous constructors/hooks.

**Never copy snippets enabling default typing on the global `ObjectMapper` just so Redis can restore untyped objects.** Each use case needs an explicit target type/schema.

### 6.3. When Polymorphism Is Truly Needed

Suppose a domain event has exactly 3 pre-designed variants. Use:

- An **application-controlled discriminator** (`kind = PRODUCT|CATEGORY|ORDER`) switching into a fixed set of DTOs.
- `JsonTypeInfo` with **logical names** (`Id.NAME`) and a fixed subtype list (`@JsonSubTypes`) where appropriate.
- Strict allowlist `PolymorphicTypeValidator` when unavoidable; never broad allow-all validators.
- Separate readers/cache regions per type rather than one `Object` bucket.

Even with allowlists, DTOs need **constructor/mutability safety**, size limits, and validation. Never roll a custom converter calling `Class.forName(payloadType)`.

### 6.4. Generic Redis Serializers Need Separate Assessment

Some Spring Data Redis versions/configs offer generic Jackson JSON serializers embedding type metadata to read heterogeneous `Object` values. Inspect the actual default typing/type validator behavior of **your deployed version** and cache trust level; never assume **generic JSON = safe** merely because it isn't JDK serialization.

When a cache region holds one clear DTO, prefer a **typed serializer** without Java class metadata in Redis payloads.

## 7. Designing Small, Schema-Bound, Behavior-Free DTOs

Instead of caching domain entities, Hibernate proxies, or arbitrary Java object graphs, cache a small, immutable **value DTO**:

```java
package example.cache;

import java.math.BigDecimal;

public record ProductCacheDto(
    int schemaVersion,
    String tenantId,
    String productId,
    String displayName,
    BigDecimal price,
    long sourceVersion,
    long sourceUpdatedAtEpochMillis
) {}
```

**Fields are pure data—no executable class names, callbacks, expressions/scripts, or Java object graphs.** A Java record alone does not make data trustworthy; it simply fixes the type clearly for validation.

### 7.1. What the Schema Should Express

| Field | Purpose | Validation |
| --- | --- | --- |
| `schemaVersion` | Identifies payload shape | Exact version supported by reader |
| `tenantId` | Data scope | Matches trusted tenant in lookup key |
| `productId` | Identity | Matches resource key, valid format/length |
| `displayName` | Display text | Non-null, bounded length; output encoding |
| `price` | Business data | Within valid range, non-negative if domain requires |
| `sourceVersion` | Prevents stale fills/version mixing | From trusted origin, monotonic per entity |
| `sourceUpdatedAtEpochMillis` | Freshness/audit | Not abnormally in future, within hard age bound |

**Keeping data minimal** shrinks parsing surfaces, Redis memory, network cost, and cache-poisoning impact.

### 7.2. Never Cache JPA Entities Directly

Storing Hibernate entities or lazy collections in Redis leads to:

- Proxy/implementation-specific types and serializer failures.
- Recursive relationship graphs, huge payloads, or infinite recursion.
- Mutable managed/detached state shared outside a unit of work.
- Version staleness and broken tenant isolation.
- Generic polymorphic deserializers forced to accept wider type sets.

Better: map entity → immutable DTO **before caching**; on cache hits, read the DTO back without auto-`merge`ing into a persistence context.

### 7.3. Choosing Formats for Cross-Language Readers

JSON is easy to debug and interoperate; Protobuf/Avro/CBOR offer stronger schemas and compact binary sizes. **No format automatically protects against oversized, out-of-scope, or unverified payloads.** Pair every format with decoder/schema validation and resource bounds.

## 8. Never Parse Unbounded Bytes

Even a typed JSON DTO blocking arbitrary classes can trigger DoS if byte length, strings, nesting, or array element counts are unbounded.

### 8.1. Layered Bounds

```text
Redis maximum value bytes per cache region
  ↓
Parser limits: nesting depth, string length, number length
  ↓
Typed DTO fields and enums
  ↓
Business validation: field length, list count, allowed range
  ↓
Request deadline / memory / concurrency budget
```

**All thresholds are workload-specific.** A 4 KiB product view might cap at 32 KiB; a 2 MiB JSON report needs a different policy rather than an arbitrary global cap.

### 8.2. Bound Raw Bytes Before Parsing

```java
private static final int MAX_CACHE_BYTES = 32 * 1024;

static void checkLength(byte[] raw) {
    if (raw == null || raw.length == 0
            || raw.length > MAX_CACHE_BYTES) {
        throw new InvalidCachePayloadException("invalid payload size");
    }
}
```

This checks bytes **already materialized onto the heap by the Redis client**. It stops oversized object-graph allocation/parsing afterward, yet does not cap initial network bytes or client receive buffers. Strict trust boundaries also bound **upstream writes, Redis max-value sizing policies, connection buffers/deadlines, and request concurrency**.

### 8.3. JSON Depth and Duplicate Fields

Deeply nested payloads stress stacks and CPU. JSON with duplicate keys like `{"role":"viewer","role":"admin"}` can be interpreted differently across parsers/validators; where policy depends on a field, reject duplicates or enforce strict schema/decoder handling.

Bound **depth, array elements, and string lengths** before or during parsing; with Jackson, use `StreamReadConstraints` where supported and test limits in practice. When parsing on HTTP threads, never let malicious payloads stall request threads indefinitely.

## 9. Jackson: Dedicated `ObjectMapper` for Cache DTOs

Use a dedicated `ObjectMapper` for data caches with tighter limits than REST JSON APIs. This path deliberately leaves Jackson default typing **off** and never deserializes to `Object.class`.

Example based on Jackson versions supporting `StreamReadConstraints` (APIs introduced in modern Jackson releases; verify your Spring Boot BOM):

```java
package example.cache;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;

public final class ProductCacheCodec {
    public static final int MAX_BYTES = 32 * 1024;

    private final ObjectMapper mapper;
    private final ObjectReader reader;
    private final ObjectWriter writer;

    public ProductCacheCodec() {
        JsonFactory jsonFactory = JsonFactory.builder()
            .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(16)
                .maxStringLength(16_384)
                .maxNumberLength(64)
                .build())
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        mapper = new ObjectMapper(jsonFactory)
            .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true)
            .configure(
                DeserializationFeature.FAIL_ON_TRAILING_TOKENS, true);

        reader = mapper.readerFor(ProductCacheDto.class);
        writer = mapper.writerFor(ProductCacheDto.class);
    }

    public ProductCacheDto decode(byte[] data) {
        if (data == null || data.length == 0 ||
                data.length > MAX_BYTES) {
            throw new InvalidCachePayloadException(
                "cache bytes outside allowed range");
        }
        try {
            ProductCacheDto dto = reader.readValue(data);
            if (dto == null) {
                throw new InvalidCachePayloadException(
                    "null cache DTO not allowed");
            }
            return dto;
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            throw new InvalidCachePayloadException(
                "invalid product cache JSON", ex);
        } catch (java.io.IOException ex) {
            throw new InvalidCachePayloadException(
                "cannot decode product cache JSON", ex);
        }
    }

    public byte[] encode(ProductCacheDto dto) {
        try {
            byte[] bytes = writer.writeValueAsBytes(dto);
            if (bytes.length > MAX_BYTES) {
                throw new InvalidCachePayloadException(
                    "serialized cache DTO too large");
            }
            return bytes;
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            throw new InvalidCachePayloadException(
                "cannot serialize product DTO", ex);
        }
    }
}
```

In Java, `JsonProcessingException` in certain Jackson versions extends `JacksonException`/`IOException`; verify compiler catch-clause hierarchy against your exact version. Catching `IOException` on read and `JsonProcessingException` on write works cleanly when signatures align. **Always run unit tests against your real BOM**, especially across Jackson major upgrades.

### 9.1. Cache Payload Classification Exception

```java
package example.cache;

public final class InvalidCachePayloadException
        extends RuntimeException {

    public InvalidCachePayloadException(String message) {
        super(message);
    }

    public InvalidCachePayloadException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

Never place **raw JSON, tokens, payload-supplied class names, or PII** into exception messages or metric labels. Logs can record cache region, non-sensitive key hashes, error type, and correlation ID; store forensic payloads only in access-controlled spaces when strictly required.

### 9.2. Why `JsonFactory` Limits Help

- `maxNestingDepth` rejects overly deep JSON.
- `maxStringLength` bounds string content length; check code-unit semantics for your Jackson version.
- `maxNumberLength` bounds numeric token character lengths.
- `STRICT_DUPLICATE_DETECTION` catches duplicate JSON object keys in the parser.
- `FAIL_ON_UNKNOWN_PROPERTIES` stops silently ignoring unexpected fields on fixed DTOs.
- `FAIL_ON_TRAILING_TOKENS` rejects extra tokens trailing valid payloads.

These constraints **do not** limit total bytes buffered by the Redis client, collection counts across domain lists, or concurrent parse tasks. Pair them with raw byte caps, DTO constraints, and bulkheads.

### 9.3. Jackson Default Typing Is Deliberately Off

Decoding uses strictly:

```java
reader = mapper.readerFor(ProductCacheDto.class);
```

Payloads cannot instantiate `java.util.*` or arbitrary classes via a `@class` field. If a DTO contains interface/`Object` fields needing polymorphic decoding, redesign with explicit variants; **never turn on default typing on a global `ObjectMapper`** as a shortcut.

### 9.4. What About Java Time and Custom Modules?

The DTO uses epoch milliseconds for minimal dependencies. Using `Instant`/`OffsetDateTime` directly may require `jackson-datatype-jsr310` and `JavaTimeModule` per your BOM. Register only vetted modules; custom deserializers can introduce side effects or widen constructible types.

## 10. Validate Business Invariants After Parsing

Even a typed record can hold:

```json
{
  "schemaVersion": 3,
  "tenantId": "tenantB",
  "productId": "P42",
  "displayName": "Study Desk",
  "price": -99999999,
  "sourceVersion": -1,
  "sourceUpdatedAtEpochMillis": 4102444800000
}
```

This JSON parses cleanly into the Java record yet is **invalid** for a request scoped to `tenantA`.

### 10.1. Validator Accepting Trusted Lookup Context

```java
package example.cache;

import java.time.Clock;
import java.time.Duration;
import java.util.Objects;

public final class ProductCacheValidator {
    private static final int SUPPORTED_SCHEMA = 3;
    private static final java.math.BigDecimal MAX_DISPLAY_PRICE =
        new java.math.BigDecimal("999999999999.99");
    private static final Duration HARD_AGE = Duration.ofSeconds(30);
    private static final Duration CLOCK_SKEW = Duration.ofSeconds(5);

    private final Clock clock;

    public ProductCacheValidator(Clock clock) {
        this.clock = clock;
    }

    public void validate(ProductCacheDto dto, ProductLookupKey expected) {
        if (dto == null || dto.schemaVersion() != SUPPORTED_SCHEMA) {
            throw new InvalidCachePayloadException("schema not supported");
        }
        if (!Objects.equals(dto.tenantId(), expected.tenantId())
                || !Objects.equals(dto.productId(), expected.productId())) {
            throw new InvalidCachePayloadException("cache scope mismatch");
        }
        if (dto.tenantId() == null || dto.tenantId().isBlank()
                || dto.productId() == null || dto.productId().isBlank()
                || dto.displayName() == null
                || dto.displayName().length() > 256) {
            throw new InvalidCachePayloadException("invalid DTO fields");
        }
        if (dto.price() == null || dto.price().signum() < 0
                || dto.price().compareTo(MAX_DISPLAY_PRICE) > 0
                || dto.price().precision() > 19
                || dto.price().scale() > 2
                || dto.sourceVersion() < 0) {
            throw new InvalidCachePayloadException("invalid numeric fields");
        }

        long now = clock.millis();
        long updated = dto.sourceUpdatedAtEpochMillis();
        if (updated <= 0
                || updated > now + CLOCK_SKEW.toMillis()
                || now - updated > HARD_AGE.toMillis()) {
            throw new InvalidCachePayloadException("cache age invalid");
        }
    }
}
```

`ProductLookupKey`:

```java
package example.cache;

public record ProductLookupKey(
    String tenantId,
    String productId
) {}
```

**The 30-second `HARD_AGE` is merely an example for this data class.** If `sourceUpdatedAt` represents when the product last changed in DB, a stable product unchanged for days should not be rejected simply for having an old `updatedAt`; in that case **distinguish `sourceUpdatedAt` from `validatedAt`/`cacheCreatedAt` and use `sourceVersion`/TTL appropriately**. This sample deliberately demonstrates a strict age limit, not default semantics for every product catalog.

### 10.2. When Are Timestamps Untrusted Input?

`sourceUpdatedAtEpochMillis` inside the payload can be altered by an untrusted writer. Clock-skew checks weed out absurd timestamps **without proving freshness**. A writer holding write access can stamp "now" onto stale data. Use authoritative versions/ACLs or integrity verification per contract.

### 10.3. Non-Negative Price Does Not Mean Correct Price

`price = 250000` is in range yet may differ from the authoritative DB price. Use cache DTOs for **display/read models** when policy allows; checkout/payment actions must verify price/stock/quotas at the authoritative boundary.

### 10.4. Post-Parse Tenant Scoping Is Mandatory

A flawed cache key can return a `tenantB` payload to `tenantA`. Comparing `dto.tenantId` against the **trusted tenant** from the authentication context is strong defense in depth, **though never replaces authorization**: a tenantA user might still lack permission to view P42.

## 11. Redis: Using Byte Serializers and Typed DTO Decoding

To check `byte[]` length **before JSON parsing**, use `RedisTemplate<String, byte[]>` with a pass-through byte value serializer. Spring Data Redis configuration example:

```java
package example.cache;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class TypedProductRedisConfiguration {
    @Bean("productBytesRedisTemplate")
    public RedisTemplate<String, byte[]> productBytesRedisTemplate(
            RedisConnectionFactory connectionFactory) {
        RedisTemplate<String, byte[]> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(RedisSerializer.byteArray());
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setHashValueSerializer(RedisSerializer.byteArray());
        template.afterPropertiesSet();
        return template;
    }
}
```

`RedisSerializer.byteArray()` is available in modern Spring Data Redis versions; verify your project BOM first. For older versions, configure the equivalent raw byte serializer; **never let default value serialization fall back to JDK serialization** out of missing config.

### 11.1. Scoping Namespaces and Versions

```text
productView:v3:tenantA:P42
productView:v3:tenantB:P42
```

Illustrative keys. Production must canonicalize/escape tenant/product IDs to avoid collisions if IDs contain `:` or delimiters; never take client-supplied tenants unverified.

Simple helper:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String encodeSegment(String value) {
    if (value == null || value.isBlank() || value.length() > 128) {
        throw new IllegalArgumentException("invalid cache-key segment");
    }
    return Base64.getUrlEncoder().withoutPadding()
        .encodeToString(value.getBytes(StandardCharsets.UTF_8));
}

static String key(ProductLookupKey lookup) {
    return "productView:v3:"
        + encodeSegment(lookup.tenantId()) + ":"
        + encodeSegment(lookup.productId());
}
```

This creates **unambiguous segments**, not cryptographic hiding. Base64URL decodes trivially, so never place secrets in keys. For Unicode IDs, writers and readers must agree on normalization/canonical form.

### 11.2. Read Path Through Codec and Validator

```java
package example.cache;

import java.time.Duration;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductRedisCache {
    private final RedisTemplate<String, byte[]> redis;
    private final ProductCacheCodec codec;
    private final ProductCacheValidator validator;

    public ProductRedisCache(
            @Qualifier("productBytesRedisTemplate")
            RedisTemplate<String, byte[]> redis,
            ProductCacheCodec codec,
            ProductCacheValidator validator) {
        this.redis = redis;
        this.codec = codec;
        this.validator = validator;
    }

    public Optional<ProductCacheDto> get(ProductLookupKey lookup) {
        byte[] bytes = redis.opsForValue().get(key(lookup));
        if (bytes == null) {
            return Optional.empty();
        }
        try {
            ProductCacheDto dto = codec.decode(bytes);
            validator.validate(dto, lookup);
            return Optional.of(dto);
        } catch (InvalidCachePayloadException bad) {
            // Metric + safe eviction/quarantine (with concurrency guard).
            // NEVER return the DTO that failed validation.
            return Optional.empty();
        }
    }

    public void put(ProductLookupKey lookup, ProductCacheDto dto) {
        validator.validate(dto, lookup);
        byte[] bytes = codec.encode(dto);
        redis.opsForValue().set(key(lookup), bytes, Duration.ofSeconds(30));
    }
}
```

**Code scope note:** `key(lookup)` is the helper above (place in an appropriate class/utility). The sample omits auto-evict so it does not race and delete a freshly written good value; Section 17 covers atomic eviction. Register `ProductCacheCodec` and `ProductCacheValidator` as Spring beans or inject via configuration.

### 11.3. Never Catch All Errors and Pretend It Was a Cache Miss

Here, only `InvalidCachePayloadException` maps to a miss. Redis timeouts/connection failures **propagate** so callers apply source-budget and security fallback policies. Never write:

```java
// ANTI-PATTERN: turns all failures into cache misses and spams DB.
catch (Exception ignored) {
    return Optional.empty();
}
```

A retry storm of misses during a Redis outage can take down the database. Distinguish:

- Legitimate cache miss.
- Invalid/corrupted payload.
- Incompatible serializer.
- Redis transport timeout.
- Origin DB error.
- Authorization failure.

Each demands distinct handling, metrics, and retry policies.

### 11.4. `Optional.empty()` Is Not Origin `NOT_FOUND`

When a cached value is corrupted, returning empty means **cache lookup miss**, not proof the product does not exist. The next loader queries the authoritative source when allowed; **never negative-cache 404** merely because JSON parsing failed.

## 12. Spring Cache: Check the Default Serializer and Advice Ordering

When using `RedisCacheManager` with Spring Cache, check the **actual value serialization**. Depending on version and config, Redis cache defaults may use **JDK serialization for values**; never assume "Spring Cache means safe JSON."

### 12.1. Two Layers Not to Conflate

```text
@Cacheable("productViews")
   → Spring Cache abstraction
   → CacheManager / cache region
   → Redis value serializer or Caffeine object reference
```

`@Cacheable` governs when a method runs. It **does not automatically** bound payload bytes, disable polymorphic typing, validate tenant/schema, or handle cache corruption.

### 12.2. Each Region Should Have an Explicit Type/Schema

With:

```text
productView:v3    → ProductCacheDto
categoryView:v2   → CategoryCacheDto
searchSummary:v4  → SearchResultDto
```

Separating serializers/cache regions eliminates needing a generic serializer to instantiate `Object`. If one shared `CacheManager` uses a generic serializer, audit its type metadata, default typing, allowlists, and exposure to other writers.

**Practical option:** for tightly controlled data, use a dedicated repository/`RedisTemplate` with an explicit **typed codec + validation** as in Section 11; use Spring Cache `@Cacheable` only when serializers, validation, and error handlers guarantee every boundary.

### 12.3. Method Caching Can Skip In-Body Authorization

```java
// ANTI-PATTERN:
@Cacheable(cacheNames = "productView", key = "#p0")
public ProductCacheDto read(String productId) {
    checkCurrentUserCanRead(productId); // Cache hits can skip the method body.
    return repository.load(productId);
}
```

Place authentication/authorization at a boundary running on **every request**, outside the data-cache lookup, and test cache hits with unauthorized users. Even a schema-valid DTO can hold another tenant's sensitive data.

### 12.4. Note on Spring AOP Ordering

Combining `@PreAuthorize` and `@Cacheable` on one method makes execution dependent on advisor ordering and proxy configuration; **never assume permission checks run on cache hits** without testing. Separate the protected method outside the cached method, or enforce permissions explicitly.

## 13. Caffeine: No Byte Deserialization, Yet Still a Trust Boundary

Local Caffeine caches hold **Java values already constructed inside the JVM**, performing no Redis byte deserialization on hits. That removes one risk class **without making Caffeine automatically safe**.

### 13.1. Validate Caffeine Values Before Admission

```text
Redis raw bytes
    → validate typed JSON
    → ProductCacheDto
    → Caffeine.put(key, dto)
```

If a loader puts an unvalidated object into Caffeine before checking tenant/price/schema, subsequent hits skip validation. Always **validate before filling**, and if Redis entries carry signatures/versions, verify before promoting to L1.

### 13.2. Never Cache Mutable Java Objects Shared Across Requests

```java
record ProductView(String id, String name, long version) {}
```

Immutable DTOs resist accidental cross-thread state mutation far better than `Map<String,Object>` or mutable domain entities. Remember a record still leaks mutability if it holds a mutable `List`/`Map` without defensive copying.

### 13.3. Serialization Happens on Warm/Refresh Paths

Caffeine `AsyncLoadingCache` or background refreshes can call Redis/origin and parse payloads on executor threads; errors and resource budgets still need limits. Use bounded executors and bulkheads so a batch of bad entries cannot exhaust worker threads or heap.

## 14. Both Write-Time and Read-Time Validation Are Necessary

### 14.1. Write-Time Validation

When a service reads a DB row, maps to a DTO, and caches:

```text
Database record / event
    → business mapping
    → validate DTO
    → typed serialize
    → enforce max value bytes
    → Redis SET with bounded TTL
```

This prevents self-poisoning. Still, other services might write bypassing you or Redis may retain older entries, so **reader-side validation remains mandatory**.

### 14.2. Read-Time Validation

```text
Redis GET
    → check bytes
    → constrained typed parse
    → schema/domain/scope verification
    → freshness/version if required
    → optional L1 fill
```

When a Caffeine L1 hit was validated upon entry, re-parsing is unnecessary, yet **freshness/authorization** must still follow current contracts; a recently revoked user must never gain access from a cached body hit.

### 14.3. TOCTOU

Entry `P42 v7` may be valid at parse time while the DB commits v8 immediately after. Validation at `t1` does not guarantee data stays current at `t2`. For payment/stock/security-critical actions, verify origin/transactions near execution time rather than trusting cache validation alone.

### 14.4. Boundaries Should Return Semantically Validated Types

Never let services receive raw `Object`/`Map` from Redis and cast casually:

```java
Object value = redisCache.get(key);
ProductCacheDto dto = (ProductCacheDto) value;
```

For controlled use cases, endpoints should receive `ValidatedProductView` or a typed DTO only after passing codec and validator checks. Invalid cache results are **MISS/INVALID**, never an unchecked cast instance.

## 15. Integrity and Authenticity: When Are MAC or AEAD Needed?

A cached payload can be well-typed and schema-valid yet modified by an **unauthorized writer**. Redis ACLs, TLS, network segmentation, and app auth are the first defense; certain threat models also require verifying **who issued the payload**.

### 15.1. Checksums Are Not Authentication

| Mechanism | What It Checks | What It Does Not Guarantee |
| --- | --- | --- |
| CRC/checksum | Random bit errors/corruption | Does not prevent intentional tampering |
| Unkeyed SHA-256 hash | Whether payload matches stored hash | Attackers can modify both hash and payload |
| Keyed **HMAC** | Authenticity/integrity against parties without the key | Does not encrypt content; does not stop replays |
| **AEAD** (authenticated encryption) | Confidentiality and integrity with proper nonces/keys | Does not prove business version freshness |
| Redis ACL/TLS | Access control and wire protection | Does not verify every payload from a valid writer is valid |

Do not blindly attach HMAC to every cache entry: it adds key management, rotation, byte, and CPU overhead. Use it when **your threat model includes actors/apps able to alter cache entries without authority to publish data to readers**, and ACLs/auth alone are insufficient.

### 15.2. MAC Must Cover Full Context

Illustrative envelope:

```text
header:
  schemaVersion=3
  namespace=productView
  tenant=tenantA
  cacheKey=productView:v3:tenantA:P42
  keyId=active-2026-12
payload:
  {typed ProductCacheDto JSON}
tag:
  HMAC-SHA256(secret, canonical(header || payload))
```

**Canonical encoding** is critical here: if apps A and B serialize field orders or Unicode escapes differently, valid payloads fail verification. Or use a length-prefixed binary envelope to eliminate ambiguity. Never concatenate strings with `:` if segments can contain delimiters.

Before using the payload:

1. Check **raw envelope size cap**.
2. Resolve `keyId` strictly from an allowlisted key set—never let payloads specify file paths or URLs to load keys.
3. Verify the MAC using constant-time comparison.
4. Bind cache namespace/tenant/key from the **trusted lookup context** against those inside the MAC.
5. Decode the typed DTO and validate schema, domain rules, freshness, and `sourceVersion`.

**Replay defense:** a valid HMAC for v7 stays valid after DB commits v8. You still need revisions/epochs, hard age bounds, and invalidation/origin checks when freshness matters.

### 15.3. AEAD When Cache Contents Need Confidentiality

If Redis is operated by a separate team or snapshots are stored where plaintext exposure must be minimized, use envelope encryption/AEAD ensuring:

- Nonce uniqueness per algorithm/key constraints.
- Authenticated associated data (AAD) binding scope/namespace/schema/key ID.
- Keys in KMS/secrets management, never hardcoded in source.
- Key rotation supporting old-key reads during a migration window.
- Never reusing AES-GCM nonces or inventing custom crypto primitives.

Encryption does not replace authorization: end users must never read `tenantB` even though the backend holds valid decryption keys.

### 15.4. Valid Writers Can Still Produce Wrong Payloads

A service with Redis write rights and the HMAC key can still write `tenantA/P42` with a stale price or broken schema. A valid MAC proves **a keyholder** emitted the payload, not business correctness. Type/schema/domain/version validation and writer tests remain essential.

## 16. Redis ACLs, Network, Key Namespaces, and Blast Radius

Never treat Redis as "private so automatically trusted." In shared clusters, multiple services/teams share databases or clusters.

### 16.1. Principle of Least Privilege

An app reading product DTOs does not need rights to:

- `FLUSHALL`/`FLUSHDB` the instance.
- Modify ACLs/CONFIG or manage replication.
- Write into other tenants' namespaces.
- Run unnecessary Lua/functions/admin commands.

On Redis versions supporting ACL key patterns and command rules, scope accounts per service/namespace/command group; verify behavior on your exact Redis version, Cluster topology, and automation.

### 16.2. Prefixes Alone Are Not Security

`productView:v3:tenantA:P42` is a logical namespace, **not isolation**. Restrict Redis permissions via server ACLs/networking, and build keys from trusted tenants:

```text
Authenticated tenant = tenantA
HTTP request says tenantB
→ Reject cross-tenant request
→ Never query Redis key for tenantB
```

If an admin backend holds broad Redis read access, application guards are even more critical to keep clients from choosing namespaces via parameters.

### 16.3. Shared Redis Cluster, Different Serializers

One service uses a JDK serializer under `product:`, while another uses JSON under `product:`: key collisions make readers parse incompatible types. **Schema/namespace versions belong in the contract**; never rely on runtime class names inside payloads.

### 16.4. Write Privileges Are a Security Surface

A service allowed to Redis `SET` into an authorization-decision namespace can accidentally or maliciously inject `ALLOW`. Partition Redis privileges across:

- Public data caches.
- Tenant/user-scoped data caches.
- Session/token/revocation state.
- Authorization decisions/policy facts.

Never put raw secrets/tokens in keys or observability labels; operational tools with varying privileges often inspect key names.

### 16.5. TLS and Secret Rotation

TLS protects in-transit data where topology requires; Redis AUTH/ACLs govern client permissions; both need secret rotation, connection timeouts, and auditing. Never ship default or hardcoded credentials in YAML samples or training material.

## 17. Corrupted Payloads: How to Evict Without Deleting Newer Good Data

Suppose request A reads bad bytes v3. While A parses:

```text
t1  A GET key → malformed payload X
t2  Writer B SET key → valid payload Y
t3  A catches exception and DELs key
```

**An unconditional DEL wipes valid Y** just written by B. Naive "self-healing cache poisoning" causes miss storms and hurts reliability.

### 17.1. Safer Options

- **Record/count invalid** and ignore the payload for the current request without necessarily deleting immediately.
- If eviction is needed, **delete conditionally** only if current value/version/etag still matches observed bytes; compare-and-delete must be atomic per Redis semantics.
- Switch to a new key generation (schema v4) instead of mass deletions.
- Rate-limit invalidations and use bounded repair workers.
- Quarantine minimal metadata with ACLs/retention—never copy raw secrets into logs.

### 17.2. Illustrative Atomic Compare-and-Delete

```lua
-- KEYS[1] = exact Redis cache key
-- ARGV[1] = raw value originally observed (bounded size)
-- Use only for small, bounded Redis STRING values.
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

For large payloads, echoing bad bytes back in `ARGV` costs network/buffers; use version/etag/generation or controlled hashes where threat model permits. In Redis Cluster, Lua keys must map to the declared slot; never assume cross-slot cluster atomicity.

**Limitation:** compare-and-delete stops deleting a replaced value, **yet cannot prevent ABA** if Y happens to equal X's exact bytes, nor fix a poisoned origin. Security/payment caches still need separate validation/version gates.

### 17.3. Quarantine Must Not Become a Public "Malicious Payload Dump"

If preserving samples for forensics, store them in access-controlled, encrypted, retention-bounded, quota-capped buckets with redaction. Never dump full Redis payloads into `WARN` logs, APM spans, or Slack alerts—they can contain personal data or byte sequences that trip downstream parsers/tools.

### 17.4. Never Let Requests Infinite-Loop Repairing Redis

If N requests simultaneously hit a corrupted entry, they must not all loop:

```text
GET invalid
DEL
GET
DB fallback
SET
GET invalid again
...
```

Keep repair side effects idempotent, per-key single-flight, and dependency-bounded; runaway "self-healing" is another form of cache stampede.

## 18. Cache-Miss Fallbacks Must Not Trigger Origin Overload

If millions of keys fail decoding after a v3 serializer deploy and all readers map "decode error → miss → DB query," the origin collapses even while Redis stays UP.

### 18.1. Count Miss Causes Separately

```text
MISS_ABSENT:           key does not exist
MISS_EXPIRED:          TTL expired (if observable)
MISS_SCHEMA:           legacy/unsupported schema payload
MISS_CORRUPT:          malformed/size/depth error
MISS_SCOPE:            tenant/resource mismatch
MISS_VERSION:          stale sourceVersion
ERROR_TRANSPORT:       Redis timeout/network failure
ERROR_POLICY:          unable to verify permissions
```

Public APIs do not expose these internal codes; internal metrics/logs separate root causes for targeted response.

### 18.2. Bulkheads and Retry Budgets

A cache miss from a corrupted payload should query the origin only when **deadline and capacity remain**. When budget runs out:

- Return a controlled error per API contract.
- Never spawn unbounded threads.
- Never nest Redis/DB retries.
- Never serve stale for security-critical data.
- Never negative-cache `NOT_FOUND` on parse or timeout errors.

Structured flow:

```text
Cache read
  ├─ HIT_VALID             → return DTO
  ├─ MISS / INVALID        → try acquire source bulkhead
  │                          ├─ success: authoritative read → validate → fill
  │                          └─ reject/timeout: controlled error
  └─ REDIS_TRANSPORT_ERROR → circuit/fallback per dependency policy
```

### 18.3. Limit Retries on the Same Bad Key

If a serializer mismatch breaks decoding, that key fails repeatedly until migrated or expired. Use:

- Per-key bounded failure counters with short TTLs.
- Rate-limited quarantine/skip-and-repair queues.
- Schema-versioned namespace migrations.
- Fault flags to halt reads from a corrupted region systematically.

Never store unbounded mutable Java objects holding bad payloads in Caffeine as a "failure cache"—that bloats heaps and risks leaks.

## 19. Schema Evolution: Rolling Out v2 → v3 Without a Deserialization Storm

A deployment runs v2 and v3 readers concurrently. If v3 alters the DTO shape while reusing the same key, v2 pods fail to decode or misread fields.

### 19.1. Illustrative Versioned Namespaces

```text
productView:v2:tenantA:P42
productView:v3:tenantA:P42
```

Rollout plan:

1. Deploy v3 readers/writers on namespace v3 while maintaining bounded authoritative origin reads.
2. Stagger rollouts to avoid simultaneous cold misses.
3. Warm a **controlled hot subset** into v3 under DB quotas.
4. Keep older pods reading/writing namespace v2 during compatibility windows.
5. Watch v3 parse failures, hit rates, and origin QPS.
6. Once stable and past rollback needs, let v2 expire or clean up within budget.

**Never** run `FLUSHALL` or preload every key en masse merely to align serializers.

### 19.2. Multi-Version Readers?

Sometimes explicit migration helps:

```text
switch schemaVersion:
  2 → decode V2 DTO, validate V2, map to V3
  3 → decode V3 DTO, validate V3
  other → invalid/unsupported
```

Still parse envelopes under **bounded bytes/fields/depth** before picking a codec; never turn `schemaVersion` into a Java class name. Maintain separate validators and migration tests per version.

### 19.3. Never Decode "Leniently and Cast Blindly"

`FAIL_ON_UNKNOWN_PROPERTIES=false` can be intentional for forward-compatible payloads, yet on security-sensitive data it can **silently drop critical fields**. Allowing unknown fields requires an explicit schema justification—never blanket leniency just to silence deploy errors.

### 19.4. Plan Rollbacks Ahead of Time

If v3 writes into v2 keys that v2 readers cannot understand, rolling back the app triggers widespread cache corruption. Versioned namespaces/schemas and canary traffic isolate deployments; budget Redis memory for v2 and v3 coexisting temporarily.

## 20. Compression, Decompression Bombs, and Resource Bounds

Redis payloads may be compressed to save bytes. However, **1 KiB compressed does not mean 1 KiB decompressed**.

### 20.1. Do Not Bound Compressed Bytes Alone

```text
Redis bytes (compressed):  20 KiB
Decompressed JSON:        100 MiB
Parser working memory:    even larger
```

When using compression:

- Bound compressed input bytes.
- Bound **decompressed output bytes** inside the stream.
- Bound expansion ratios where appropriate.
- Enforce decompression deadlines and concurrency caps.
- Apply JSON depth/field/DTO validation after decompression.

Never decompress into an unbounded `ByteArrayOutputStream` and check size afterward—the heap can already be exhausted before the check runs.

### 20.2. Redis Server Limits Differ from Application Limits

Redis imposes its own technical limits by version/data type, yet **Redis's max STRING size is not a sensible quota for a 4 KiB DTO**. Enforce much tighter per-use-case caps in the application and prevent callers from pumping arbitrary large keys/values.

### 20.3. Do Not Overlook Collection Cardinality

JSON containing a 1,000,000-element array of small items slips right past string-length and nesting-depth caps. Typed DTOs need logical `maxItems` checks or streaming parsers aborting past limits; unbounded `List<?>` causes OOMs.

### 20.4. Throughput Memory Budgets

Suppose:

```text
1,000 concurrent requests parsing 32 KiB payloads
→ At least ~31.25 MiB in raw payload buffers,
   excluding Java objects, strings, and Redis client buffers
```

Factor in parser allocations, GC, and thread stacks, and peak memory climbs fast. Cap **parse concurrency**, cache stampedes, and inbound rates; per-item byte caps alone do not protect the heap under unbounded concurrency.

## 21. Invalidation and TTL: Schema-Valid Payloads Can Still Be Stale

Cache risks span at least three independent dimensions:

1. **Unsafe deserialization:** parsers/types/object graphs exploited or causing DoS.
2. **Cache poisoning:** wrong business/tenant/key values written into cache.
3. **Staleness:** previously valid data rendered invalid by writes or revocations.

Example:

```text
Cached ProductCacheDto tenantA/P42 v7
Origin DB commits tenantA/P42 v8
JSON v7 is schema-valid with a valid HMAC
→ Yet the response is still stale
```

### 21.1. Versioned Fills and Race Conditions

```mermaid
sequenceDiagram
    participant R as Cache loader
    participant C as Redis
    participant DB as DB
    participant W as Writer
    R->>DB: Load P42 v7
    DB-->>R: DTO v7
    W->>DB: Commit P42 v8
    W->>C: Invalidate P42
    R->>C: Put DTO v7 after invalidation
    Note over C: Typed JSON, still stale!
```

Add `sourceVersion`, generation/key revisions, and atomic conditional writes to reject older writers once the floor rises. **If keys can be evicted and the floor lost**, keep revisions in a higher-durability store or query DB directly. Safe serialization **cannot** fix this race.

### 21.2. Hard Upper TTL Bounds

Redis/Caffeine TTLs must respect freshness SLAs. With a 30s freshness limit, an app reading a 5-minute L1 cache serves stale DTOs when tiers are uncoordinated. Never let a longer-lived tier override a hard freshness bound.

### 21.3. Access Rights Are a Special Case

An `ALLOW` cached before revocation remains completely valid, signed JSON. That **never permits** skipping current authorization revision/session epoch checks on new requests. Sensitive operations may still need online/origin checks at execution time.

## 22. Unit Testing a Typed Codec with JUnit 5

When building a bounded decoder, tests must prove **proper rejection**, not merely that valid JSON decodes. The examples below test `ProductCacheCodec` and `ProductCacheDto` from Sections 7–9.

### 22.1. Typed Round-Trip

```java
package example.cache;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ProductCacheCodecTest {
    private final ProductCacheCodec codec = new ProductCacheCodec();

    @Test
    void roundTripFixedDtoWithoutRuntimeClassMetadata() {
        ProductCacheDto input = new ProductCacheDto(
            3, "tenantA", "P42", "Study Desk",
            new BigDecimal("250000.00"), 8, 1781511000000L);

        byte[] encoded = codec.encode(input);
        ProductCacheDto decoded = codec.decode(encoded);

        assertEquals(input, decoded);
        String json = new String(encoded,
            java.nio.charset.StandardCharsets.UTF_8);
        assertFalse(json.contains("@class"));
    }
}
```

**What this proves:** normal payloads reconstruct the immutable DTO without storing Java class names in JSON. It **does not** prove all malicious inputs are harmless or schemas are tamper-proof; add the tests below.

**How to place the next snippets:** `@Test` methods in 22.2–22.6 are **additional methods inside `ProductCacheCodecTest`**, sharing the `codec` field and imports from 22.1 rather than sitting standalone outside a class.

### 22.2. Rejecting Oversized Bytes

```java
@Test
void rejectOversizedBytesBeforeJsonParsing() {
    byte[] tooLarge = new byte[ProductCacheCodec.MAX_BYTES + 1];
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(tooLarge));
}
```

This test does not craft an exploit payload; it verifies **buffers exceeding quota never enter the parser**. Because the Redis client may already materialize buffers onto the heap, outer memory/network budgets remain necessary.

### 22.3. Rejecting Duplicate Fields

```java
@Test
void rejectDuplicateJsonKeys() {
    String json = """
        {"schemaVersion":3,"schemaVersion":4,
         "tenantId":"tenantA","productId":"P42"}
        """;

    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(json.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

Checks that `STRICT_DUPLICATE_DETECTION` is active. Duplicate JSON keys can resolve as "first wins" or "last wins" across parsers; security-relevant data must never allow two layers to disagree.

### 22.4. Rejecting Unknown Fields

```java
@Test
void rejectUnexpectedJsonField() {
    String json = """
        {"schemaVersion":3,"tenantId":"tenantA",
         "productId":"P42","displayName":"Study Desk",
         "price":250000,"sourceVersion":8,
         "sourceUpdatedAtEpochMillis":1781511000000,
         "unexpectedFlag":true}
        """;
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(json.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

When forward compatibility is required, replace blanket unknown-field rejection with an **explicit schema evolution policy**, rather than disabling all validation.

### 22.5. Rejecting Non-JSON and Trailing Tokens

```java
@Test
void rejectMalformedAndTrailingPayloads() {
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode("{not-json".getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));

    String trailing = """
        {"schemaVersion":3,"tenantId":"tenantA",
         "productId":"P42","displayName":"X",
         "price":1,"sourceVersion":1,
         "sourceUpdatedAtEpochMillis":1781511000000} true
        """;
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(trailing.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

### 22.6. Overly Deep Nesting Test

No massive strings or exploit payloads needed:

```java
@Test
void rejectOverlyDeepJson() {
    String deep = "[".repeat(25) + "1" + "]".repeat(25);
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(deep.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

Checks the parser's `maxNestingDepth=16` cap. It may also fail because the top-level DTO expects an object, yet the goal is confirming **the parser refuses structures beyond threshold**; assert the exception cause/class or run a parser-specific unit test to prove the depth constraint itself triggered.

## 23. Testing the Validator: Parsed Payloads Must Still Be Rejected When Invalid

Test tenant mismatch using an otherwise completely type-valid Java DTO:

```java
package example.cache;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ProductCacheValidatorTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-12-05T10:00:00Z"), ZoneOffset.UTC);
    private final ProductCacheValidator validator =
        new ProductCacheValidator(clock);

    private ProductCacheDto dto(String tenant, String product, long version) {
        return new ProductCacheDto(
            3, tenant, product, "Study Desk",
            new BigDecimal("250000.00"), version,
            clock.millis() - 1_000L);
    }

    @Test
    void rejectCrossTenantCacheEntry() {
        ProductCacheDto fromTenantB = dto("tenantB", "P42", 8);
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                fromTenantB, new ProductLookupKey("tenantA", "P42")));
    }

    @Test
    void rejectWrongResourceIdentity() {
        ProductCacheDto fromP43 = dto("tenantA", "P43", 8);
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                fromP43, new ProductLookupKey("tenantA", "P42")));
    }

    @Test
    void rejectUnsupportedSchemaVersion() {
        ProductCacheDto wrong = new ProductCacheDto(
            999, "tenantA", "P42", "Study Desk",
            new BigDecimal("250000.00"), 8, clock.millis());
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                wrong, new ProductLookupKey("tenantA", "P42")));
    }

    @Test
    void rejectNegativeBusinessValue() {
        ProductCacheDto negativePrice = new ProductCacheDto(
            3, "tenantA", "P42", "Study Desk",
            new BigDecimal("-1.00"), 8, clock.millis());
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                negativePrice, new ProductLookupKey("tenantA", "P42")));
    }
}
```

### 23.1. Fixed `Clock` Tests

Injecting `Clock` makes hard-age and future-skew tests deterministic, eliminating `Thread.sleep` and CI time drift.

```java
@Test
void rejectExpiredValidationTimestamp() {
    ProductCacheDto old = new ProductCacheDto(
        3, "tenantA", "P42", "Study Desk",
        new BigDecimal("250000.00"), 8,
        clock.millis() - java.time.Duration.ofMinutes(2).toMillis());

    assertThrows(InvalidCachePayloadException.class,
        () -> validator.validate(
            old, new ProductLookupKey("tenantA", "P42")));
}
```

In production, measure cache age via `validatedAt` or `cacheEntryCreatedAt` when that matches your contract; `sourceUpdatedAt` can be old for infrequently modified records. Never cite this test to reject every product unedited in the past 30 seconds.

### 23.2. Do Not Forget "Semantic Schema" Edge Cases

Tests worth adding:

- Large/negative/`sourceVersion` regressions after restarts/failovers.
- `price` with excessive digits/scale or downstream overflow.
- Long `displayName`, Unicode edge cases, and output escaping.
- Unsupported enum values; `null` in required fields.
- Distinct resource IDs colliding under faulty canonicalization.
- Identical tenant ID while callers hold different roles/actions.
- Fields added or altered across schema versions.
- Future timestamps or clock skew.

Do not just assert `JsonParseException`; assert **the application never consumes invalid results**.

## 24. Redis/Spring Cache Integration Tests: Controlled Corrupted-Byte Injection

An isolated test Redis environment can simulate:

```text
1. Cache valid DTO v3 under tenantA/P42.
2. Reader decodes + validates → HIT_VALID.
3. Test writer overwrites same key with malformed JSON bytes.
4. Reader returns MISS_INVALID and records metric.
5. Source fallback reads authoritative P42 under quota.
6. Reader does not return prior malformed data as Product DTO.
7. Cache repair does not delete a newer good value concurrently.
```

### 24.1. Never Run Against Shared Production Redis

Injecting invalid payloads can trigger outages if pointed at the wrong namespace. Use Testcontainers/dedicated test Redis or isolated namespaces, scoped credentials, and synthetic test data.

### 24.2. Test That Spring Wiring Actually Uses the Right Value Serializer

If `RedisCacheManager` silently defaults to JDK serialization while the team thinks it uses typed JSON, unit tests calling `ProductCacheCodec` directly **will not catch it**. Integration tests must verify:

- Spring context wires the expected `CacheManager`/`RedisTemplate` beans.
- Physical Redis bytes match the expected format.
- Legacy Java-serialized bytes do not pass through typed parsers as valid objects.
- Unexpected type metadata cannot instantiate arbitrary types.
- Error paths never return `ALLOW` on sensitive endpoints.
- PII never leaks into logs on decode failures.

### 24.3. Cache Hits Must Enforce Authorization

Two-user test:

```text
User A is authorized to read D42
→ First GET D42 populates cached body

User B is NOT authorized to read D42
→ GET D42 hits cached body
→ MUST DENY per policy
```

This is a **Spring cache advice/authorization boundary** concern, not merely parsing. A schema-valid DTO never grants B permission.

### 24.4. Same-Key Poisoning Test

```text
tenantA / P42: valid payload for tenantA
tenantB / P42: valid payload for tenantB
```

Verify:

- Keys differ by trusted tenant.
- Deliberately injecting tenantB bytes under tenantA's key causes validator rejection.
- Caller-supplied tenant headers cannot bypass scope.
- Errors never log full payloads.
- Origin fallbacks query the right tenant without leaking.

## 25. Security and Stability Test Matrix

| Scenario | Test Path | Expected Outcome |
| --- | --- | --- |
| Normal typed DTO | Encode/decode roundtrip | Exact types and fields |
| Null/empty raw bytes | Cache read | MISS_INVALID, not parsed |
| Buffer over cap | Decode | Rejected before parser |
| Malformed JSON syntax | Decode | Rejected, invalid metric incremented |
| Duplicate JSON keys | Strict parser | Rejected, no "first/last wins" ambiguity |
| Unknown field | Strict typed DTO | Rejected or handled by explicit version policy |
| Extra trailing JSON token | Strict parser | Rejected |
| Deeply nested JSON | Parse constraints | Rejected within bounds |
| Extremely long string | Parser/validator | Rejected, avoids memory explosion |
| Huge array | Domain max-items | Rejected, no OOM |
| Huge number length | Parse constraints | Rejected |
| Polymorphic `@class` | Typed DTO reader | Does not instantiate arbitrary Java classes |
| JDK serialized bytes | Typed JSON cache | Rejected, never invokes `ObjectInputStream` |
| Wrong tenant in value | Validator | Rejected, no cross-tenant leak |
| Wrong resource ID | Validator | Rejected, never returns wrong object |
| Unsupported schema version | Validator | MISS_SCHEMA / controlled migration |
| Negative price/version | Business constraints | Rejected |
| Stale value after origin update | Version/freshness check | Stale value never treated as valid |
| Auth revoked between cache hits | Security guard | DENY even while body remains cached |
| Redis timeout | Redis client | Classified as transport error; never blind ALLOW |
| 1,000 simultaneous invalid keys | Bulkhead/load test | Origin QPS stays within budget |
| Key overwritten during invalid delete | Compare-delete | Does not delete newer valid value |
| Legacy snapshot import | Migration | Never deserializes native object graphs |
| 2 app versions reading same key | Staged rollout | Namespace/schema prevents conflicts |
| Caffeine L1 holding stale DTO | Version/TTL enforcement | Never exceeds freshness SLA |
| Cross-JVM cache invalidation | Concurrent writes | No stale overwrites |
| Redis ACL user test | Least privilege | Cannot write outside namespace |
| Replay old signed payload | Version check | Valid MAC yet stale rejected |
| Abnormal compression ratio | Streaming decompressor | Caps output bytes/CPU |
| Secrets in cache keys/errors | Log inspection | Zero tokens/PII leaked |
| Serializer rollback | Mixed-reader test | No miss storm exceeding origin capacity |

### 25.1. Define Measurable Acceptance Criteria

Avoid vague statements like "deserialize safely." Specify targets such as:

```text
Product DTO encoded bytes:            <= 32 KiB
JSON nesting depth:                   <= 16
Known schema versions:                3 (or explicit migration)
Invalid payload to backend:           never yields a used value
Cross-tenant mismatch:                0 cache hits served
Unbounded retry on invalid payload:   none
Data cache hit bypassing authz:       none
Origin calls on a cold region:        within source bulkhead/quota
```

These are **illustrative lab criteria**. Production limits must come from legitimate payload distributions, load tests, and risk assessments.

### 25.2. Fuzz / Property-Based Testing

Generate bounded random inputs:

- Random UTF-8 bytes, truncated JSON.
- Null, duplicate, unknown, out-of-range fields.
- Deep nesting right at the allowed threshold.
- List lengths around boundaries: `MAX_ITEMS-1`, `MAX_ITEMS`, `MAX_ITEMS+1`.
- Schema/version combinations.

Keep fuzzers **time- and memory-bounded without real attack payloads**. Assert decoders never hang indefinitely, never leak raw bytes in exceptions, never return unvalidated values, and release resources cleanly.

## 26. Observability: Separating Serializer Failures from Ordinary Cache Misses

### 26.1. Suggested Metrics

```text
cache_deserialize_total{cache_name,outcome=ok|invalid|error}
cache_payload_bytes{cache_name}
cache_schema_unsupported_total{cache_name,schema_version}
cache_scope_mismatch_total{cache_name}
cache_integrity_verify_total{cache_name,outcome}
cache_payload_repair_total{cache_name,outcome}
cache_read_transport_error_total{cache_name}
cache_fallback_total{dependency,reason}
cache_fallback_rejected_total{dependency,reason}
cache_source_load_duration_seconds{dependency}
cache_source_inflight{dependency}
cache_source_bulkhead_rejected_total{dependency}
cache_hit_total{cache_name,tier}
cache_eviction_total{cache_name,reason}
cache_stale_reject_total{cache_name}
cache_cache_poisoning_alert_total{region}
api_request_duration_seconds{route}
```

These are **suggested custom metric names**, not automatically emitted by Spring/Redis. Keep label cardinality low; **never** tag with raw Redis keys, sensitive tenant/user IDs, access tokens, or JSON payloads.

### 26.2. Rate- and Impact-Based Alerts

| Signal | Possible Meaning | First Action |
| --- | --- | --- |
| Sudden spike in deserialize invalid | Schema mismatch, poisoning, or bad rollout | Check region/version/release |
| Scope mismatch | Key collision, routing bug, cross-tenant attempt | Treat as security incident |
| Parser p99 spike | Huge payloads, CPU/heap pressure | Throttle, inspect caps and worker pools |
| Cache miss + DB QPS jump | Serializer rollout creating cold region | Enable origin gates, pause warming |
| Rising unknown schema in one region | Mixed app versions or legacy data | Namespace migration/rollback |
| Redis ACL denied commands | Misconfigured client rights or suspicious activity | Inspect credentials and audit logs |
| Valid HMAC with stale version | Replay/cache race or invalidation lag | Origin/version reconciliation |
| Excessive invalidations | Competing repair loops | Rate-limit/quarantine |

### 26.3. Structured Logging Without Exposing Payloads

```text
event=cache_deserialize_rejected
cache_region=productView_v3
reason=SCHEMA_UNSUPPORTED
safe_key_fingerprint=...
correlation_id=...
payload_bytes=...
release_version=...
```

Compute `safe_key_fingerprint` from a keyed HMAC/opaque identifier when keys contain sensitive data; unkeyed hashes of guessable IDs can be brute-forced. Never log payload-supplied Java class names as unescaped strings into dashboards.

### 26.4. Never Treat "Zero Errors" as Proof of Safety

Seeing zero `deserialize_invalid_total` can simply mean another `RedisTemplate` path lacks instrumentation, a Spring Cache interceptor swallowed exceptions, or bad payloads have not arrived yet. Test every cache region/serializer and audit permissions per version.

## 27. Cache-Poisoning Incident: 12-Step Runbook

**Step 1 — Determine blast radius.** Which region/namespace, Redis instance, app versions, tenants/resources/actions are affected?

**Step 2 — Classify impact.** Signs of RCE/DoS, cross-tenant leak, unauthorized ALLOW, or simply a buggy schema migration? Never label every parse error "an attack."

**Step 3 — Protect permissions and data.** For sensitive actions, switch to authoritative verification/fail-closed per policy and block using unverified cache regions.

**Step 4 — Cap origin load.** Bypassing cache drives origin QPS up sharply. Enable bulkheads, request deadlines, load shedding, pause prewarming, and restrict retries.

**Step 5 — Block bad writers.** Revoke/rotate compromised Redis credentials, lock down write paths, or disable buggy deployments/features per incident processes.

**Step 6 — Preserve evidence safely.** Capture metrics/logs/safe fingerprints/correlation IDs; restrict forensic payload access and avoid deserializing malicious bytes with unsafe tools.

**Step 7 — Inspect real serializers.** What do Spring Cache/`RedisTemplate` actually run? Is `ObjectInputStream`, default typing, or a custom type resolver enabled?

**Step 8 — Verify origin data.** Check DB/origin facts and `sourceVersion`; never refill from untrusted cache copies.

**Step 9 — Isolate cache keys.** Conditionally delete or switch namespace generations; never run `FLUSHALL` on shared Redis without a load plan.

**Step 10 — Recover in waves.** Roll out typed codecs, bounds, validation, canaries, and bounded warm-up; compare invalid rates, origin QPS, p99, and schema mismatches.

**Step 11 — Security review.** If evidence shows payloads led to unauthorized access/execution, trigger security incident response, credential rotation, and related-system audits.

**Step 12 — Prevent recurrence.** Add unit/integration regression tests, serializer contract tests, Redis ACLs, schema versions, code ownership, and per-region alerts.

### 27.1. Why Not Wipe Cache and Open All Traffic Immediately?

Emptying a huge region causes thousands of origin misses/sec; if the origin buckles, "fixing the serializer" triggers a second outage. Recover via **staged rollouts, bounded loaders, and hot-set warming** only after fixing the data contract.

### 27.2. Corrupted Entries May Be Intrusion Evidence

Do not overwrite every key before triaging if attacker Redis writes are suspected. Equally, never leave malicious payloads live in production serving paths. Separate **forensic preservation** under proper access controls from **operational quarantine/eviction**.

## 28. Hands-On Exercise: Migrating a Java Object Cache to Typed DTOs

### 28.1. Context

An app runs:

```text
Spring Boot API
Spring Cache + shared Redis
Caffeine local cache
ProductView read model
Multi-tenant data
PostgreSQL origin
```

The legacy app caches Java entities using a generic serializer without schema versions, without payload tenant checks, and catches all Redis exceptions as `cache miss`. During deploys or byte corruption, DB load spikes.

Goal: build a **typed cache region v3** with explicit validation and controlled recovery.

### 28.2. Implementation Steps

1. **Inventory real writers/readers:** endpoints, scheduled jobs, Spring Cache, `RedisTemplate`, manual scripts, running versions.
2. **Design a fixed DTO:** `ProductCacheDto` with minimal fields; never store JPA proxies/domain entities.
3. **Version the schema:** namespace `productView:v3`; document compatibility/rollback.
4. **Define trust boundaries:** where request inputs touch keys/values; where trusted tenant originates.
5. **Configure typed Jackson codec:** no default typing, cap bytes/depth/strings/numbers, reject unknown properties.
6. **Configure `RedisTemplate` byte values:** avoid falling back to default JDK serialization.
7. **Write validators:** schema, price, `productId`, `tenantId`, `sourceVersion`, and domain-accurate hard age.
8. **Enforce authorization guards:** cache hits never bypass user permissions.
9. **Separate error taxonomy:** MISS, INVALID, TIMEOUT, SOURCE_ERROR, DENY.
10. **Bulkhead origin reads:** keep decode failures from causing a DB stampede.
11. **Cache writers:** validate before put; enforce byte cap and TTL on encode.
12. **Prevent stale fills:** use `sourceVersion`/min generation and atomic compare/write where needed.
13. **Verify Redis ACLs:** app accounts cannot touch unrelated namespaces/sessions/admin commands.
14. **Use dedicated test Redis:** inject malformed JSON, oversized payloads, tenant mismatches, and legacy bytes.
15. **Canary rollout:** avoid flipping all pods/caches at once; monitor Redis errors/p99 and origin QPS.
16. **Verify rollback:** v2 and v3 never collide on keys and break decoding.
17. **Create incident playbook:** region kill switch, quarantine, and bounded recovery.

### 28.3. Acceptance Criteria

| Item | Pass Condition |
| --- | --- |
| Typed reader | Never instantiates Java classes from payload type IDs |
| Resource bounds | Bytes/depth/strings/collection counts capped |
| Schema | Unsupported versions rejected or explicitly migrated |
| Scope | Wrong-tenant/wrong-resource DTOs never returned |
| Business rules | Price/version/timestamps valid per domain |
| Authorization | Unauthorized users denied despite data cache hits |
| Error handling | Parse errors distinct from Redis timeouts; never auto-ALLOW |
| Load control | 1,000 corrupted keys stay within origin quota |
| Concurrency | Repair never deletes a newer valid value |
| Redis security | Least privilege, TLS/secrets, namespace isolation |
| Observability | Invalid causes, origin fallbacks, p99, and staleness tracked |
| Rollout | Canaries and mixed versions obey contract |
| Recovery | Kill switch, staged warming, and incident audit ready |

### 28.4. Reasoning Exercise

Suppose:

```text
Incoming requests:           3,000/s
Normal cache hit:            96%
Origin read budget:          500/s
Deploy changes serializer:
  60% of cache entries fail to decode
```

Ignoring cache-layer nuances, pre-rollout origin reads:

\[
3{,}000 \times (1 - 0.96) = 120 \text{ reads/s}
\]

Post-deploy, **you cannot simply multiply 60% of requests blindly into origin reads**: you need to know whether bad keys sit in the 96% hit set, their repeat frequency, how fast repair succeeds, and whether single-flight coalesces. Still, if most hot hits turn invalid simultaneously, origin demand can **exceed 500/s**, so plan staged rollout/bulkheads upfront.

**Question:** If the code uses `catch(Exception) -> cache miss`, what happens if Redis suffers network timeouts across all 12 instances?

*Guided answer:* requests flood the DB simultaneously, retries amplify load, and origin overload ensues; separate transport errors from invalid payloads, enforce circuit breakers/bulkheads, retry budgets, and controlled errors.

### 28.5. Do Not Mix Correctness Tests with Security Exploit Payloads

To verify the data path is safe, **never build gadget-chain/RCE exploit payloads**. Instead:

- Prove decoders **do not** use unbounded native deserialization.
- Verify `ObjectMapper` uses typed DTOs with no arbitrary type selection.
- Fuzz malformed/deep/oversized payloads against resource limits.
- Integration-test Redis/Spring/cache-hit/authz boundaries.
- Maintain dependency inventories and monitor security advisories in QA.

Advanced pentesting belongs solely in authorized security programs inside isolated environments—never against production Redis.

## 29. Pre-Production Redis Cache Safety Checklist

- [ ] **Trust boundaries:** Identified all writers, readers, and byte sources per cache region.
- [ ] **Serializer inventory:** Zero uncontrolled JDK native deserialization on untrusted Redis paths.
- [ ] **Polymorphism:** Zero Jackson default typing/unbounded `Object.class` reading payload type IDs.
- [ ] **DTOs:** Regions use fixed schemas/DTOs, never arbitrary JPA entities/proxies.
- [ ] **Bounds:** Enforced max bytes, nesting depth, string/number lengths, collection counts, and parse concurrency.
- [ ] **Validation:** Checked fields, enums, business ranges, `schemaVersion`, and canonical IDs.
- [ ] **Tenant:** Cache keys and DTOs verified against trusted tenant/resource/request scope.
- [ ] **Authz:** Cache hits pass permission guards outside cached method bodies.
- [ ] **Freshness:** TTL, `sourceVersion`, invalidation, and hard stale bounds align with policy.
- [ ] **Integrity:** Where threat model requires HMAC/AEAD, key management and replay controls are designed.
- [ ] **Redis access:** ACLs/credentials/network/TLS restricted by service and namespace.
- [ ] **Error taxonomy:** Invalid payloads, Redis timeouts, origin unavailability, and business NOT_FOUND stay separate.
- [ ] **Fallbacks:** Origin bulkheads, timeouts, single-flight, and retry budgets configured.
- [ ] **Repair:** Conditional delete/quarantine never races to wipe newer valid values.
- [ ] **Migration:** Schema-versioned namespaces, canaries, rollbacks, and origin capacity planned.
- [ ] **Tests:** JUnit typed codec, validator, Redis integration, cross-tenant, and cache-hit authz tests pass.
- [ ] **Observability:** Counters/alerts track invalid payloads, schema mismatches, scope mismatches, and origin QPS.
- [ ] **Secrets:** Payloads, raw tokens, and PII omitted from logs, metric labels, and enumerable Redis keys.
- [ ] **Operations:** Incident runbooks and switches ready to halt/shed poisoned cache regions.
- [ ] **Review:** Dependency/parser/JDK versions monitored and patched per security processes.

**Checklists do not replace code reviews or security assessments.** A typed JSON DTO and 32 KiB cap are solid starting points for this product example, not an absolute guarantee against all parser/provider flaws.

## 30. Common Mistakes

**Mistake 1: "Redis is inside the VPC so all bytes are trustworthy."** Internal jobs, shared services, credentials, imports, and bugs still produce unexpected payloads.

**Mistake 2: "Reading `ObjectInputStream` and casting to DTO is safe."** Deserialization side effects execute before the cast.

**Mistake 3: "`Serializable` means Redis-ready."** Java native serialization carries object-graph/class-compatibility hazards and security risks.

**Mistake 4: "`ObjectInputFilter` makes deserializing internet inputs safe."** Filters are defense in depth; prefer typed DTO/schemas.

**Mistake 5: "JSON can never cause security bugs."** JSON parsers and polymorphic type resolution can still cause DoS or unintended class instantiation.

**Mistake 6: "Enabling default typing on the global `ObjectMapper` is the easiest Redis deserialization fix."** Payload type IDs expand the attack surface; never allow arbitrary types.

**Mistake 7: "Any `@class` in JSON automatically means RCE."** Actual impact depends on config/classpath; eliminate unbounded type selection without exaggerating unproven claims.

**Mistake 8: "`GenericJackson2JsonRedisSerializer` is always safe (or always dangerous)."** Audit its exact version, type metadata, validators, and trust boundaries.

**Mistake 9: "An immutable record means the payload is validated."** Records can still carry negative prices, wrong tenants, future timestamps, or nulls.

**Mistake 10: "JSON parsed cleanly so business data is right."** Type parsing differs from schema/domain/origin validation.

**Mistake 11: "Validate only on cache put, skip on get."** Redis has multiple writers and legacy/corrupt entries.

**Mistake 12: "Validate only after JSON parsing, no byte cap needed."** Huge payloads burn parser memory and CPU first.

**Mistake 13: "A 32 KiB byte cap prevents JVM OOM."** High concurrency, compressed expansion, and object allocations still grow heaps.

**Mistake 14: "A depth cap of 16 bounds array lengths."** Nesting depth and collection cardinality are orthogonal.

**Mistake 15: "Duplicate JSON fields do not matter."** Different parsers pick first vs. last, causing policy mismatches.

**Mistake 16: "Disabling unknown-field rejection is the safest migration trick everywhere."** Unsupported fields require explicit compatibility rules.

**Mistake 17: "Valid HMAC on Redis values guarantees freshness."** Old signed payloads can be replayed after DB writes.

**Mistake 18: "Unkeyed SHA-256 proves nobody tampered with the payload."** Anyone able to write the value can update the hash too.

**Mistake 19: "Cache encryption removes the need for app authorization."** Backends must still enforce scope/action/tenant on reads.

**Mistake 20: "Redis key prefixes provide complete security isolation."** Key names are not ACLs; trusted authz and Redis permissions remain essential.

**Mistake 21: "An unconfigured `RedisTemplate` surely uses JSON."** Defaults depend on API/version/config; verify the active serializer.

**Mistake 22: "`@Cacheable` checks JSON schemas and access permissions."** Cache abstractions do not replace validators or security guards.

**Mistake 23: "Permission checks inside `@Cacheable` bodies always run."** Cache hits can skip the method body.

**Mistake 24: "On bad keys, run `DEL` immediately without checking current value."** Races can delete newer valid values written concurrently.

**Mistake 25: "Cache decode error = resource `NOT_FOUND`."** Parse errors never prove origin absence; never negative-cache 404.

**Mistake 26: "`catch(Exception)` falling back to DB always boosts availability."** Mass invalid entries or Redis outages overload origins.

**Mistake 27: "Reuse the same old key version during schema migrations."** Mixed deployments misread bytes, causing decode errors and mass misses.

**Mistake 28: "Importing an old Redis snapshot refreshes the origin."** Stale values/versions resurrect past revocations/writes.

**Mistake 29: "Any invalid payload proves an attacker."** Bad rollouts, serializer mismatches, or corruption can cause them; investigate with evidence.

**Mistake 30: "Without logging raw payloads, debugging is impossible."** Typed failure codes, safe fingerprints, release/schema versions, and correlation IDs suffice.

**Mistake 31: "Rotating Redis credentials is enough while code still deserializes generic object graphs."** Secret rotation closes one vector; also shrink parser/type surfaces.

**Mistake 32: "Longer TTLs reduce deserialization risk."** They reduce parse frequency while retaining bad/stale payloads longer; never a substitute for safe decoders.

**Mistake 33: "Caffeine completely avoids deserialization risk."** Whenever L1 loaders ingest untrusted Redis/origin payloads before `put`, the trust boundary remains.

**Mistake 34: "Payload HMAC key IDs can serve as URLs to fetch keys."** Resolve keys strictly from allowlists/KMS policies; never turn key metadata into SSRF.

**Mistake 35: "Unit-testing the codec makes Spring wiring tests unnecessary."** Another `CacheManager` may still run JDK serialization; integration tests remain vital.

## 31. Self-Check Questions

**Question 1.** Why must Redis bytes be treated as data requiring validation even on a private network?

*Suggested answer:* Multiple writers, mixed deploy versions, imports/snapshots, bugs, misconfigured ACLs, and compromised credentials can introduce invalid or malicious payloads.

**Question 2.** How do serialization and deserialization differ?

*Suggested answer:* Serialization encodes values into bytes/formats; deserialization reads bytes to reconstruct data/objects.

**Question 3.** Why does casting after `ObjectInputStream.readObject()` fail to prevent unsafe deserialization?

*Suggested answer:* Object graphs and lifecycle hooks execute before the cast, making post-hoc type checks too late.

**Question 4.** What role does `ObjectInputFilter` play, and why is it not a standalone solution?

*Suggested answer:* It restricts classes/depth/refs/bytes when legacy native serialization is unavoidable; misconfigurations and side effects remain possible, making typed DTOs preferable.

**Question 5.** Can JSON carry deserialization risks despite not being a native Java format?

*Suggested answer:* Yes, under unbounded polymorphic type selection, unsafe custom deserializers, or weak parser/resource limits.

**Question 6.** What is the risk of Jackson default typing trusting `@class` from payloads?

*Suggested answer:* Payloads can choose which Java classes are instantiated, widening attack surfaces depending on classpath and config.

**Question 7.** Should a cache region holding only `ProductCacheDto` deserialize into `Object.class` or `ProductCacheDto.class`?

*Suggested answer:* The concrete DTO class with schema/validation, blocking payloads from picking arbitrary runtime types.

**Question 8.** Why does `ProductCacheDto` being a Java record still require a validator?

*Suggested answer:* Records do not check tenant, price, allowed values, schema version, freshness, or authorization.

**Question 9.** If JSON parses cleanly yet `tenantId=tenantB` on a trusted `tenantA` lookup, what should happen?

*Suggested answer:* Reject the cache entry, record a scope mismatch, never return the value, and investigate routing/incident causes.

**Question 10.** What does a `32 KiB` raw byte cap protect against, and what does it miss?

*Suggested answer:* It limits per-item parser work; it does not stop the Redis client from buffering bytes into heap, compressed expansion, or thousands of concurrent parses.

**Question 11.** Why is a depth cap of 16 insufficient for JSON with a million array elements?

*Suggested answer:* Flat arrays have shallow nesting; separate max-items/total-bytes/concurrency limits are required.

**Question 12.** Why reject duplicate `"role"` fields in JSON?

*Suggested answer:* Parsers/validators can disagree on first-wins vs. last-wins, creating permission or business-logic inconsistencies.

**Question 13.** What do `FAIL_ON_UNKNOWN_PROPERTIES` and `schemaVersion` enforce?

*Suggested answer:* They block silent acceptance of unrecognized fields and enforce deliberate compatibility/migration rules.

**Question 14.** Does Spring `@Cacheable` validate JSON schemas or check permissions automatically?

*Suggested answer:* No; it controls method caching, while serializers/providers and security guards are separate layers.

**Question 15.** What risk arises from putting permission checks inside a `@Cacheable` method body?

*Suggested answer:* Cache hits return values without calling the method body, bypassing permission checks.

**Question 16.** Does an unconfigured `RedisCacheManager` guarantee JSON values?

*Suggested answer:* No; inspect defaults for your Spring Data Redis/Boot version, `CacheManager`, and wired serializers.

**Question 17.** Why is caching Hibernate/JPA entities directly riskier than DTOs?

*Suggested answer:* Lazy proxies, object graphs, mutable state, provider-specific types, serialization issues, and scope/version leaks.

**Question 18.** How do HMAC and unkeyed SHA-256 differ against an attacker able to edit Redis?

*Suggested answer:* HMAC uses a secret to verify authenticity; attackers can easily recompute unkeyed hashes alongside modified payloads.

**Question 19.** Does a valid HMAC guarantee data is not stale?

*Suggested answer:* No; valid old signed payloads can be replayed, so revision/age/origin checks are still needed.

**Question 20.** Why bind tenant and resource identity into MAC/AAD in cryptographic envelopes?

*Suggested answer:* Prevents swapping valid payloads across keys/scopes while still passing signature verification.

**Question 21.** Do Redis key prefixes replace Redis ACLs and app authorization?

*Suggested answer:* No; prefixes are logical namespaces, not complete enforcement boundaries.

**Question 22.** Request A reads corrupted payload X, writer B writes valid payload Y, and A calls `DEL`. What race is this?

*Suggested answer:* Repair/invalidation deleting a newer valid entry; prevent with atomic compare-and-delete or version guards.

**Question 23.** Why must Redis timeouts never map automatically to `NOT_FOUND`?

*Suggested answer:* Absence is unproven; wrong negative caching keeps denying requests after Redis/DB recover.

**Question 24.** What happens if 80% of hot cache entries fail decoding post-deploy and every request falls back to DB unbounded?

*Suggested answer:* A cache miss storm/origin overload; prevent with canaries, namespace migrations, bulkheads, retry budgets, and staged recovery.

**Question 25.** Why do v2/v3 key namespaces prevent mixed-deployment failures?

*Suggested answer:* Readers never decode incompatible schema payloads under shared keys, enabling staged rollouts and rollbacks.

**Question 26.** Where must guards sit when 20 KiB compressed JSON expands to 100 MiB?

*Suggested answer:* Before and during streaming decompression—bounding output bytes/ratio/deadline—followed by DTO parser limits.

**Question 27.** If JSON is schema-valid with `sourceVersion=7` while DB is v8, should it determine checkout prices?

*Suggested answer:* No; check authoritative versions/transactions per contract—safe serialization does not cure staleness.

**Question 28.** Should raw payloads be logged on deserialization errors to ease debugging?

*Suggested answer:* Not by default; avoid PII/tokens/secrets and hazardous payloads in logs. Log reasons, safe fingerprints, and use ACL-protected forensic channels.

**Question 29.** Which tests differentiate a properly written typed codec from Spring production actually wiring it?

*Suggested answer:* Unit tests on `ProductCacheCodec` plus integration tests on `CacheManager`/`RedisTemplate` wiring, physical Redis bytes/schemas, mixed versions, and cache-hit authorization.

**Question 30.** What is the ultimate optimization goal of secure caching in `DATA_CACHING`?

*Suggested answer:* Cut latency and origin load while upholding type/schema/business correctness, freshness, capacity, tenant isolation, and authorization—never sacrificing safety for hit rates.

## Takeaways

**Deserialization is a critical trust boundary in cache architectures.** Redis values, snapshots, and cross-service messages must be treated as **bytes requiring verification**, never automatically trustworthy just for living inside a VPC or matching a lookup key. **Avoid `ObjectInputStream` for untrusted data**, keep unbounded Jackson polymorphic/default typing off so payloads cannot pick Java classes, and prefer **immutable DTOs with per-region typed serializers**.

**Safety requires defense in depth:** bound raw bytes, JSON depth/string/number/collection lengths, and concurrency; decode into fixed target types; validate **`schemaVersion`, tenant, resource, business invariants, and freshness/`sourceVersion`**; enforce Redis ACLs/TLS, versioned key namespaces, and MAC/AEAD where threat models warrant. Typed JSON or valid HMACs **never prove** data is fresh or callers are authorized.

In **DATA_CACHING**, Caffeine holds local Java objects, Redis holds shared bytes, and Spring Cache governs method invocation; **none of the three automatically coordinate validation, invalidation, or authorization**. A `@Cacheable` hit must never skip guards; corrupted payloads must never become `NOT_FOUND` or unbounded DB fallbacks. Combine **bounded origin loaders, conditional repairs, staged schema migrations, canaries, corruption/cross-tenant testing, and cause-classified metrics**. The goal is not merely high hit rates, but **never instantiating untrusted objects, never serving wrong permissions/data, and never crashing systems when caches corrupt**.
