# Serializers for Keys, Values, and Format Incompatibility Risks

## 1. Same Redis Key, Yet Java Cannot Read It: What Happened?

A Java service using Jedis writes:

~~~redis
SET order-summary:v2:TENANT-A:O-108 "{\"status\":\"PAID\",\"version\":8}" EX 300
~~~

Yet a Spring Data Redis service querying the exact string `order-summary:v2:TENANT-A:O-108` gets `null`. Another time, `redis-cli GET` finds the data, but Java throws a decode error; or a newly deployed Java service renders older service instances unable to read cached values.

In many cases, Redis **did not lose the key**. The two sides simply disagreed on the **wire representation**:

- Client A uses UTF-8 strings for keys, while Client B uses Java native serialization for keys. The bytes Redis sees are **different**, even though the Java `String` objects hold identical text.
- Both use the same key, but A stores JSON while B attempts to read with JDK serialization or a different binary codec.
- Valid JSON, yet field `totalMinor` changed from number to string, `updatedAt` changed from ISO-8601 to epoch seconds, or enum `PAID` changed to `paid`.
- One client calls `GET` on a Redis String; another client thinks the key is a Redis Hash and calls `HGET`, triggering `WRONGTYPE`.
- Data is compressed or encrypted without metadata specifying the format, version, and decoding instructions.

The **Java and Redis** chapter in module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** teaches how Java applications access NoSQL storage models (document, key–value, wide-column, and graph) using MongoDB, Redis, Cassandra, and Neo4j, while evaluating drivers, read/write models, indexing, consistency, transactions, scaling, and error handling. This lesson focuses on the **serialization/deserialization contract between Java and Redis**, a critical seam when data is shared across services or recovered across deployments.

After this lesson, you will be able to:

1. Explain that Redis sees **raw bytes for keys and values**, not Java generic types.
2. Distinguish key serializers, value serializers, hash-key/hash-value serializers, and native Redis data structures.
3. Choose UTF-8 Strings, schema-versioned JSON, binary codecs, or Redis Hashes per use case.
4. Configure Jedis and Spring Data Redis so clients adhere to the same wire format rules.
5. Identify pitfalls of Java native serialization, Jackson polymorphic typing, UUIDs, large integers, dates/times, and schema changes.
6. Design key versioning, payload versioning, dual-read migrations, TTLs, and handling of undecodable payloads.
7. Test cross-version compatibility, cross-language compatibility, and codec performance before deployment.

> **Principle:** Representations inside Redis must be a **versioned data contract**. Never treat “it reads and writes on the same machine with the same class” as proof of compatibility across services and upgrades.

## 2. How Does Redis Store Keys and Values?

### 2.1. Keys Are Byte Sequences, Not Java Objects

At the protocol level, Redis accepts keys as byte sequences (*binary-safe strings*). Java application code decides how a `String`, `UUID`, or domain key translates into those bytes. Redis does not force every key to be UTF-8, nor does it deserialize Java objects automatically.

~~~text
Java domain object
    |
    v
KeySerializer / ValueSerializer
    |
    v
byte[] in the chosen wire format
    |
    v
Redis: key bytes -> Redis value type and value bytes / data structure
    |
    v
Decoders in other clients MUST understand the exact same format
~~~

Three conceptual representations of the logical key `cart:v1:U-19`:

| Serializer | Conceptual Result | Impact |
|---|---|---|
| UTF-8 String | Bytes matching the literal characters `cart:v1:U-19` | `redis-cli GET cart:v1:U-19` finds the exact key |
| JDK native serialization of String | Byte stream with Java serialization header (typically starting `AC ED 00 05`) | Key bytes **differ** from UTF-8; `redis-cli GET cart:v1:U-19` misses |
| Custom codec with prefix/length/binary | Byte sequence defined by the codec | Only clients sharing the exact rule find the key |

Therefore, changing a `RedisTemplate`'s serializer without migrating or replacing older keys makes old keys appear “gone” even though they remain inside Redis. This differs completely from TTL expiration.

### 2.2. Redis Data Types Differ from Application-Serialized Types

A Redis **String** can hold UTF-8 text, JSON, ASCII decimal integers, MessagePack, or compressed bytes. Redis only knows the key type is `string`; it has no knowledge that the payload represents `OrderSummaryV2`.

~~~redis
SET order:v2:T-A:O-108 "{\"status\":\"PAID\",\"version\":8}"
TYPE order:v2:T-A:O-108
GET order:v2:T-A:O-108
~~~

A Redis **Hash** consists of multiple field-value pairs; it is a **different structural type**, not a String containing JSON:

~~~redis
HSET order-hash:v2:T-A:O-108 status PAID version 8
TYPE order-hash:v2:T-A:O-108
HGET order-hash:v2:T-A:O-108 status
~~~

Calling `GET` on an existing Hash key fails with `WRONGTYPE`, not a JSON parser error. Conversely, calling `HGET` on a String key fails with a type error as well.

### 2.3. Four Type Layers Must Be Distinguished

| Layer | Examples | Responsible Party |
|---|---|---|
| **Java domain types** | `OrderSummary`, `UUID`, `Instant` | Domain/application |
| **Wire format** | UTF-8 JSON v2, CBOR, MessagePack, JDK serialization | Codec and cross-service contract |
| **Redis type** | String, Hash, Set, Sorted Set, Stream | Data model design and Redis commands |
| **API response** | JSON sent to web/mobile | HTTP DTO/serializer; may differ from Redis wire format |

Do not force API JSON and Redis JSON to share the exact same schema. API payloads may mask sensitive fields or rename properties, while Redis caches require dedicated version/tenant metadata. Reusing the exact same POJO directly in both places invites unintended coupling and breaking changes.

## 3. Key Serializers: Prioritize Stability, Identity, and Traceability

### 3.1. A Good Key Is the Output of a Deterministic Function

Suppose an application caches order details:

~~~text
order-summary:v2:<tenant-segment>:<order-segment>
~~~

A key builder function needs these properties:

- **Deterministic:** identical tenant, order ID, and schema version always produce identical bytes.
- **Unambiguous:** two distinct `(tenant, order)` pairs can never produce the same key.
- **Scoped:** always include tenant/domain/operation when needed to prevent cross-tenant access and collisions.
- **Bounded:** cap segment lengths and the number of keys generated per request.
- **Stable:** never depend on an object's `toString()`, server locale, JSON field ordering, or refactored class names.
- **Non-secret:** key names can surface in logs and monitoring; never embed access tokens, passwords, or sensitive personal data.

### 3.2. Pitfall: Naively Concatenating Delimiter-Separated Segments

Suppose an application concatenates:

~~~java
String key = "order:" + tenantId + ":" + orderId;
~~~

If either field allows `:`, key collisions become possible:

~~~text
tenant="a:b", order="c" -> order:a:b:c
tenant="a",   order="b:c" -> order:a:b:c
~~~

When IDs follow a fixed format, the simple fix is **character-allowlist validation** forbidding delimiters. If IDs may contain Unicode or delimiter characters, use an unambiguous reversible encoding without delimiters, such as Base64URL per segment.

### 3.3. Java: Explicit Key Codec Using UTF-8 and Base64URL

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class RedisKeyCodec {
    private RedisKeyCodec() {}

    private static String segment(String raw) {
        Objects.requireNonNull(raw, "key segment");
        if (raw.isBlank()) {
            throw new IllegalArgumentException("blank key segment");
        }
        byte[] utf8 = raw.getBytes(StandardCharsets.UTF_8);
        if (utf8.length > 80) {
            throw new IllegalArgumentException("key segment too long");
        }
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(utf8);
    }

    public static String orderSummary(
            String authenticatedTenantId, String orderId
    ) {
        // authenticatedTenantId must come from server auth context.
        return "order-summary:v2:t:" + segment(authenticatedTenantId)
                + ":o:" + segment(orderId);
    }
}
~~~

A key containing Base64URL is still an **ASCII string transmitted in UTF-8**; it is not secret because Base64 is trivially decoded. To mask PII or sensitive identifiers, use non-sensitive opaque IDs or HMAC with an explicit key-lifecycle policy—never treat Base64 as encryption.

This function **does not automatically canonicalize** casing or Unicode. For case-insensitive usernames, normalize them under a shared contract before building keys. For case-sensitive opaque IDs, never lowercase blindly. If applying Unicode normalization, choose and apply one canonical form consistently across Java, JavaScript, and other languages. Literal readable keys shown in Redis CLI snippets elsewhere are shortened for clarity; they are **not byte-identical** to Base64URL-encoded keys produced by `RedisKeyCodec`. When wiring examples into a real system, every writer and reader must use the exact same key codec.

### 3.4. Redis Cluster Hash Tags and Multi-Key Limits

In Redis Cluster, multi-key commands/scripts generally require keys to map to the same hash slot. The substring inside `{...}` in a key acts as a **hash tag** under Redis Cluster rules:

~~~text
cart:{tenantA-user19}:state
cart:{tenantA-user19}:version
~~~

These two keys typically route to the same slot. However:

- Never take raw untrusted identifiers containing `{`/`}` and splice them into hash tags without validation/encoding.
- A hot user or large tenant can overload a single slot if too many keys share one tag.
- Hash tags only co-locate keys in one Redis slot; they do not create distributed transactions with MongoDB/Cassandra/Neo4j.
- Changing key serializers can alter hash-tag bytes, thereby **moving keys to different slots** and risking `CROSSSLOT` errors in scripts.

## 4. Value Serializers: Choose by Data Shape and Ecosystem

### 4.1. Common Formats

| Format | Strengths | Limitations / Risks |
|---|---|---|
| Plain UTF-8 String | Readable via `redis-cli`, easy to share cross-language | Only suitable when data is genuinely a string |
| Schema-versioned JSON | Easy to debug, supported in Java/JS/Python, controlled evolution | Payload size/parser CPU; dates/numbers/nulls/enums need conventions |
| Redis Hash field-values | Read/update single fields via `HSET`/`HGET` | Fields/values still need encoding; Hash schema differs from JSON |
| MessagePack/CBOR | Compact binary payloads in many cases | Hard to read via CLI; requires shared codec and versioning |
| Protobuf/Avro | Explicit schemas, compatibility strategies | Schema management, generated classes, field numbering/registries |
| JDK native serialization | Convenient when Java classes/versions match | Poor cross-language interop, class-coupled, untrusted deserialization risks |
| Compressed/encrypted payloads | Saves bandwidth in some workloads, protects confidentiality if done right | Metadata/keys/CPU, rotation errors, decompression bombs |

No single codec is best for every case. For a small document cache shared across Java services and a Python consumer, **UTF-8 JSON with a stable DTO and schema version** is usually easiest to operate. For high throughput with stable schemas and large payloads, binary codecs can be benchmarked. For Redis counters requiring `INCR`, values must follow the integer representation Redis commands understand—**not JSON objects**.

### 4.2. Redis Does Not Preserve Java Generic Types for You

~~~java
// Both POJOs serialize to identical-looking JSON.
record OrderSummary(String status, long totalMinor) {}
record CustomerSummary(String status, long totalMinor) {}
~~~

When storing `{"status":"PAID","totalMinor":1000}`, Redis has no idea whether those bytes represent `OrderSummary` or `CustomerSummary`. The decoder must infer the target schema from the **key namespace, fixed version/type in the message, or controlled metadata**.

Never choose a Java deserialization approach that reads an arbitrary class name straight from cache/untrusted input. That ties stored bytes to internal implementation details and introduces security vulnerabilities.

## 5. Designing a Versioned JSON Cache Contract

### 5.1. An Envelope Clarifying Schema Version and Data

For example, key `order-summary:v2:...` holds:

~~~json
{
  "schemaVersion": 2,
  "payload": {
    "tenantId": "TENANT-A",
    "orderId": "O-108",
    "status": "PAID",
    "version": 8,
    "totalMinor": 255000,
    "updatedAt": "2026-11-29T10:02:00Z"
  }
}
~~~

The two versions serve **different purposes**:

- `schemaVersion=2`: version of the **wire representation**; e.g. renaming `total` to `totalMinor`.
- `payload.version=8`: **business revision** of the order; used to prevent stale cache reads, enforce read-your-writes, or order updates.

Never use `schemaVersion` to prevent lost updates; two documents sharing schema v2 can belong to different business mutations. Conversely, when the business version increments to 9, the wire schema can remain v2.

### 5.2. Field-Level Conventions

| Field | Chosen Representation | Why |
|---|---|---|
| `tenantId`, `orderId` | JSON String with defined format | Avoid mixing Strings with MongoDB ObjectIds/BSON binaries |
| `status` | Uppercase string enum with fixed value set | Avoid ordinal 0/1 coupling to enum declaration order |
| `version` | Positive integer tracking business order | Used for entity-level read barriers/fencing |
| `totalMinor` | Integer in smallest currency unit | Avoid `double` rounding errors |
| `updatedAt` | ISO-8601 UTC offset/`Z` | Avoid ambiguous seconds vs milliseconds timestamps |
| `schemaVersion` | Integer in envelope | Decoder selects the matching schema branch |

For large integers shared with JavaScript consumers, JSON numbers can exceed `Number`'s safe integer precision (typically 2^53-1). In such cases, specify **decimal strings** or a documented numeric structure rather than letting IEEE-754 silently lose precision.

### 5.3. Compatible vs Breaking Schema Changes

| Change | Risk Level | Safe Approach |
|---|---|---|
| Adding optional field `currencyCode` | Usually compatible | Old readers ignore unknown fields per policy; new readers supply valid defaults |
| Renaming `totalMinor` to `total` | **Breaking change** | Write a v1→v2 codec or change key namespace |
| Changing `updatedAt` from ISO String to epoch seconds | **Breaking change** | Keep old format until TTL expires or version payload |
| Changing `version` Long to String | Potentially breaking | Standardize type/bounds, perform controlled migration |
| Adding enum `REFUNDED` | Old readers may reject it | Clear unknown-enum policy: invalidate/fall back, never coerce to PAID |
| Renaming a Java class under JDK serialization | May fail to decode | Avoid native serialization for shared caches |
| Enabling compression without a header | Old readers treat compressed bytes as JSON | Use v3 keys or an envelope with explicit codec ID |
| Changing Redis String to Hash | **Redis-type breaking change** | Change key prefix/version and migrate readers/writers |

Evolution compatibility means more than “the JSON parser didn't throw”. If an old reader ignores a new `discountApplied` field and miscalculates prices, the data decoded cleanly yet **business semantics broke**. Verify semantics with tests.

## 6. Java Jackson: Explicit Codec Without Arbitrary Class Serialization

The following Java 17 and Jackson 2.x example uses the `java.time` module. It targets **one** specific cache DTO rather than serializing arbitrary entities via default typing.

### 6.1. Immutable DTO with Basic Invariant Checks

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public record OrderSummary(
        String tenantId,
        String orderId,
        String status,
        long version,
        long totalMinor,
        Instant updatedAt
) {
    public OrderSummary {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);

        if (tenantId.isBlank() || orderId.isBlank()) {
            throw new IllegalArgumentException("missing identity");
        }
        if (!Set.of("PENDING", "PAID", "CANCELLED")
                .contains(status)) {
            throw new IllegalArgumentException("unknown status");
        }
        if (version < 1 || totalMinor < 0) {
            throw new IllegalArgumentException("invalid numeric fields");
        }
    }
}
~~~

Validating the enum against a String set is a simple contract. In larger applications, you may use a Java enum with explicit unknown-value handling; **never silently map unknown statuses onto a “safe” default without an explicit business decision**.

### 6.2. Envelope and JSON Codec

~~~java
public record OrderCacheEnvelope(
        int schemaVersion,
        OrderSummary payload
) {}
~~~

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class OrderJsonCodec {
    private static final int SCHEMA_VERSION = 2;
    private static final int MAX_VALUE_BYTES = 64 * 1024;

    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    public String encode(OrderSummary value) {
        Objects.requireNonNull(value);
        try {
            String result = mapper.writeValueAsString(
                    new OrderCacheEnvelope(SCHEMA_VERSION, value));
            if (result.getBytes(StandardCharsets.UTF_8).length
                    > MAX_VALUE_BYTES) {
                throw new IllegalArgumentException(
                        "cache value too large");
            }
            return result;
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException(
                    "cannot encode order cache", e);
        }
    }

    public OrderSummary decode(
            String json,
            String expectedTenantId,
            String expectedOrderId
    ) {
        Objects.requireNonNull(json);
        if (json.getBytes(StandardCharsets.UTF_8).length
                > MAX_VALUE_BYTES) {
            throw new IllegalArgumentException(
                    "cache value too large");
        }
        try {
            JsonNode root = mapper.readTree(json);
            if (root == null || !root.isObject()
                    || !root.path("schemaVersion").isIntegralNumber()
                    || root.path("schemaVersion").asInt()
                            != SCHEMA_VERSION
                    || !root.path("payload").isObject()) {
                throw new IllegalArgumentException(
                        "unsupported cache envelope");
            }

            OrderSummary value = mapper.treeToValue(
                    root.path("payload"), OrderSummary.class);
            if (!expectedTenantId.equals(value.tenantId())
                    || !expectedOrderId.equals(value.orderId())) {
                throw new IllegalArgumentException(
                        "cache identity mismatch");
            }
            return value;
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                    "invalid cache JSON", ex);
        }
    }
}
~~~

**Key points:**

- The codec explicitly binds **only** `OrderSummary`, never deserializing class names read from JSON.
- `JavaTimeModule` enables `Instant`; disabling `WRITE_DATES_AS_TIMESTAMPS` standardizes on ISO-8601 strings rather than numeric arrays or timestamps.
- Unknown properties are ignored to allow **adding optional fields**; however, `schemaVersion` **must never be ignored**, and essential business fields remain validated.
- The 64 KiB cap is an **example cache policy**, not a Redis hard limit. Production systems can add JSON depth/parser limits, guard against malicious payloads, and check sizes before allocating.
- Verifying tenant/order inside the payload detects key-value mismatches; **actual authorization** must be enforced before calling the repository.
- Never treat JSON caches as authoritative for payments or access control when MongoDB/the source system holds truth.

**Code structure note:** `OrderSummary`, `OrderCacheEnvelope`, and `OrderJsonCodec` belong in the same Java package (or need corresponding imports). Compatible Jackson dependencies `jackson-databind` and `jackson-datatype-jsr310` must be configured; do not assume one package name or version across every project.

## 7. Jedis: Use Explicit String Codecs Instead of Implicit Object Mapping

Jedis allows invoking Redis commands with Strings or byte arrays depending on the API. For UTF-8 JSON payloads, String APIs are straightforward to inspect via `redis-cli`, provided services agree on the same wire contract.

### 7.1. Cache Repository Using JedisPool

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

import java.util.Objects;
import java.util.Optional;

public final class RedisOrderCache {
    private final JedisPool pool;
    private final OrderJsonCodec codec;

    public RedisOrderCache(JedisPool pool, OrderJsonCodec codec) {
        this.pool = Objects.requireNonNull(pool);
        this.codec = Objects.requireNonNull(codec);
    }

    public Optional<OrderSummary> read(
            String authenticatedTenantId,
            String orderId,
            long minimumVersion
    ) {
        if (minimumVersion < 0) {
            throw new IllegalArgumentException("invalid version floor");
        }
        String key = RedisKeyCodec.orderSummary(
                authenticatedTenantId, orderId);

        try (Jedis redis = pool.getResource()) {
            String storedJson = redis.get(key);
            if (storedJson == null) {
                return Optional.empty(); // Cache miss.
            }

            try {
                OrderSummary value = codec.decode(
                        storedJson, authenticatedTenantId, orderId);
                if (value.version() < minimumVersion) {
                    return Optional.empty(); // Cache is too stale.
                }
                return Optional.of(value);
            } catch (IllegalArgumentException malformed) {
                // Malformed cache entry, not a source data error.
                redis.del(key);
                return Optional.empty();
            }
        }
    }

    public void put(OrderSummary value) {
        String key = RedisKeyCodec.orderSummary(
                value.tenantId(), value.orderId());
        String json = codec.encode(value);

        try (Jedis redis = pool.getResource()) {
            redis.setex(key, 300L, json);
        }
    }
}
~~~

**Scope and limitations of this example:**

- `JedisPool` is created/managed at application scope; `Jedis` borrowed from the pool must be closed/returned. Never share a mutable Jedis resource across threads.
- `read` returns a cache miss on malformed payload or stale version; callers **must fall back to the authoritative source** if the API promises complete data.
- Redis `GET`/`SETEX` can throw network exceptions or `WRONGTYPE`: never treat every exception as “order does not exist”.
- `redis.del(key)` can also fail or delete a newer value written concurrently by another writer; production code should use conditional/versioned deletion or controlled key/schema migration.
- `put` does not prevent an older loader from overwriting a newer version; reading with `minimumVersion` only protects callers carrying that threshold. To guarantee monotonic reads across all callers, implement conditional cache fills/read barriers or route to the authoritative source.
- The 300-second TTL is a cache policy; rewriting the same key resets the TTL. Never use caches to store historical event streams.

### 7.2. Should You Use `byte[]`?

When using binary codecs, clients should call Redis APIs accepting `byte[]` with properly encoded key/value byte arrays rather than constructing Strings via the OS default charset or `new String(binaryBytes)`.

~~~java
import java.nio.charset.StandardCharsets;

byte[] keyBytes = "order-summary:v2:T-A:O-108"
        .getBytes(StandardCharsets.UTF_8);

// UTF-8 is the contract; never use new String(bytes)
// with the default charset, especially for binary payloads.
String keyText = new String(keyBytes, StandardCharsets.UTF_8);
~~~

**Never** convert bytes from Protobuf/MessagePack/compressed blobs into a Java String and back before sending to Redis: UTF-8 decoding/encoding can corrupt invalid byte sequences. Pass byte arrays end-to-end with binary commands.

## 8. Spring Data Redis: Four Serializers Must Be Configured Independently

In Spring Data Redis, `RedisTemplate<K,V>` applies serializers at four distinct places:

| Serializer | Used For | Misconfiguration Example |
|---|---|---|
| `keySerializer` | Primary Redis key | Jedis writes UTF-8 key, template encodes key with JDK serialization → cache miss |
| `valueSerializer` | Value of a Redis String | Jedis writes JSON, template reads via JDK serialization → decode failure |
| `hashKeySerializer` | Field name in a Redis Hash | `HGET "status"` misses because field keys are encoded differently |
| `hashValueSerializer` | Field value in a Redis Hash | `HGETALL` returns fields, yet client casts value into the wrong type |

**Never guess the default serializer** of a `RedisTemplate`, as it can change depending on framework/bean configuration, initialization style, and versions. Declare them explicitly and inspect **actual key/value bytes** when multiple clients share Redis.

### 8.1. Configuring Strings for Both Keys and JSON Values

This illustrative Spring Data Redis configuration uses explicit UTF-8 String serializers; `OrderSummary` is serialized to a JSON String by the codec from section 6 prior to writing.

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class RedisCacheConfig {

    @Bean("orderCacheStringTemplate")
    public RedisTemplate<String, String> orderCacheStringTemplate(
            RedisConnectionFactory factory
    ) {
        var template = new RedisTemplate<String, String>();
        template.setConnectionFactory(factory);

        var utf8 = new StringRedisSerializer(
                StandardCharsets.UTF_8);
        template.setKeySerializer(utf8);
        template.setValueSerializer(utf8);
        template.setHashKeySerializer(utf8);
        template.setHashValueSerializer(utf8);
        return template;
    }
}
~~~

Spring manages the lifecycle/initialization of this bean; connectivity, TLS, auth, timeouts, and standalone/Sentinel/Cluster mode are supplied by the deployment's `RedisConnectionFactory`. `RedisTemplate` is shared; do not create a new connection factory per request.

Writing and reading:

~~~java
import java.time.Duration;

// Assuming template is injected by Spring and codec is instantiated.
String key = RedisKeyCodec.orderSummary(tenantId, orderId);
String json = codec.encode(summary);

template.opsForValue().set(key, json, Duration.ofMinutes(5));
String raw = template.opsForValue().get(key);

if (raw != null) {
    OrderSummary decoded = codec.decode(raw, tenantId, orderId);
    // Check business version before using the result.
}
~~~

Because both the `Jedis` String API and the template above transmit keys and values as UTF-8 Strings, they can read the same wire format if **they match exact namespaces, payload schemas, and Redis types**. Never assume compatibility solely because both sides are written in Java.

### 8.2. Should You Attach a JSON Serializer Directly to `RedisTemplate<String, OrderSummary>`?

Yes, provided you pick a serializer with a clear contract: fixed DTO type, Jackson `ObjectMapper` with configured modules/formats, no arbitrary class names read from payloads, and verified compatibility across Spring/Jackson upgrades. Some constructors and behaviors of JSON serializers in Spring Data Redis vary by version; check the exact API in your project's dependencies before using it.

The upside is that repositories work directly with `OrderSummary`; the downside is that CLI tools and other services must match the exact byte format produced by that serializer. Across polyglot systems, an **explicit JSON String** is often easier to test because raw values can be fetched and validated against the schema contract without relying on Spring defaults.

### 8.3. Why Are Two `RedisTemplate` Instances Not Interchangeable?

Suppose Template A has:

~~~text
key: StringRedisSerializer (UTF-8)
value: StringRedisSerializer (UTF-8 JSON)
~~~

Template B has:

~~~text
key: JdkSerializationRedisSerializer
value: JdkSerializationRedisSerializer
~~~

Calling `opsForValue().get("order-summary:v2:T-A:O-108")` on both templates **does not send the same key bytes**. If only the value serializer changes while keys stay UTF-8, the key is found and then fails to decode. If both read the old key after a new schema switched from String to Hash, Redis returns `WRONGTYPE`. Clearly distinguish **key mismatch**, **value format mismatch**, and **Redis type mismatch**.

## 9. Security Risks: JDK Native Serialization and Polymorphic JSON

### 9.1. Never Assume Deserializing Java Objects from Redis Is Safe

JDK native serialization (via `ObjectInputStream` or serializers built on it) carries major issues:

- Wire formats couple tightly to class names, object graphs, and `serialVersionUID`/Java compatibility rules.
- Poor interoperability with JavaScript, Python, or Java services using different models.
- Refactoring packages/constructors/fields or removing dependencies can render stored data unreadable.
- **Deserializing untrusted data can trigger dangerous gadget execution** using classes available on the classpath. Redis is not an absolute trust boundary if keys can be tampered with, miswritten, or tainted by external inputs.

For shared caches and multi-source data, prefer DTOs + codecs that do not instantiate arbitrary classes. Java serialization filters/allowlists serve as defense-in-depth for legacy necessities, **not a reason to make raw JDK deserialization the default protocol**.

### 9.2. Jackson Default Typing and Class Metadata

A payload such as:

~~~json
{
  "@class": "com.example.internal.OrderEntity",
  "orderId": "O-108"
}
~~~

reveals a format tied to internal Java class names. Enabling broad polymorphic typing in Jackson so payloads choose which class to instantiate increases security and compatibility risks.

**Rule:** Use predefined DTOs and schema versions; if legitimate polymorphism is needed, use business-level discriminators restricted by a strict **allowlist** and validator—never let caches/clients specify arbitrary Java classes. Avoid embedding internal package/class names into long-lived contracts.

### 9.3. Redis ACL, TLS, and Cache Write Permissions

Even with a safe codec, enforce controls on:

- Read/write access to application key namespaces; avoid granting unnecessary Redis admin privileges.
- Authentication, TLS, and secret management; never log URLs containing passwords.
- Byte/depth caps when parsing JSON or decompressing binary payloads.
- Never embed raw tokens/passwords/PII in key prefixes where logs and admin tools can expose them.
- Authorize tenant access before lookup; embedding a tenant in the key is not an ACL.
- Cache debugging tasks must not dump sensitive payloads into metrics or logs.

With compressed payloads, attackers or bugs can supply tiny compressed blobs that expand enormously. Enforce limits on **both input size and decompressed output size**, alongside decoding time/CPU/depth bounds.

## 10. Data-Type Quirks That Silently Break Compatibility

### 10.1. Int32, Int64, Decimal128, and JavaScript Number

MongoDB preserves Int32/Int64/Decimal128 via BSON types. A Redis String containing JSON loses BSON distinctions if using plain JSON numbers:

~~~json
{
  "totalMinor": 9007199254740993,
  "updatedAt": "2026-11-29T10:02:00Z"
}
~~~

The value `9007199254740993` exceeds JavaScript `Number`'s safe integer range. Java `long` handles it, yet a JavaScript consumer parsing into `Number` silently rounds it. For cross-language big integers, use:

~~~json
{
  "totalMinor": "9007199254740993",
  "totalMinorEncoding": "int64-decimal-string"
}
~~~

This is a **schema change** both writers and readers must agree upon—never change it in a single deployment without versioning.

Redis `INCR`/`DECRBY` require values stored in a Redis-parseable integer format. A JSON object containing a `count` field **cannot** be incremented directly with `INCR key`. When using a Redis String as a counter, agree to read and write it using numeric contracts; do not mix JSON codecs onto the same key.

### 10.2. Instant, LocalDateTime, and Timezones

These three representations are **not equivalent** without a shared contract:

~~~json
{ "updatedAt": "2026-11-29T10:02:00Z" }
~~~

~~~json
{ "updatedAt": 1795946520 }
~~~

~~~json
{ "updatedAt": 1795946520000 }
~~~

The second is **epoch seconds**, the third **epoch milliseconds**. A single missing zero shifts decoded dates by decades if readers guess the unit.

Standardize on ISO-8601 with timezone/`Z`, or epoch numbers with explicitly documented units maintained by schema version. `LocalDateTime` lacks timezone/offset information; never silently treat it as UTC. When regional business times are required, store explicit zone metadata.

### 10.3. Enums, Null, Missing, and Defaults

Suppose schema v1 lacked `currencyCode` and schema v2 adds `currencyCode="VND"`. Reader v2 can apply a historical default for **v1 records**, but should not assume every missing field implies the current default.

Distinguish:

- **Missing:** the field is absent from JSON.
- **Null:** the field is present with value `null`.
- **Empty:** empty string `""`, array `[]`, or `0` is an actual value.

Replacing `PAID` with `SETTLED` may cause old readers to reject the new status; that is a **semantic** incompatibility, not Redis data loss. Plan producer/consumer rollouts and safe fallbacks.

### 10.4. UUID/ObjectId vs Redis Key Confusion

MongoDB has BSON ObjectId; Cassandra has UUID; Redis only sees bytes or strings produced by your codec. If Redis keys embed MongoDB `orderId`s, pick a canonical form such as 24 lowercase hex characters for validated ObjectIds.

Never store a binary UUID via one codec while another service reads it as a UTF-8 string. Redis has no built-in BSON subtype/UUID representation; clients must agree on canonical strings vs byte layouts. Across polyglot stacks, standard UTF-8 UUID strings are generally easiest to inspect.

## 11. Versioning Keys and Payloads: Two Complementary Layers of Protection

### 11.1. Why `schemaVersion` Inside the Value Alone Is Insufficient

Suppose an older service reads JSON v1 and a newer service writes JSON v2 under **the same key**. During a rolling deployment:

~~~text
Service V1 GET order:O-108 -> JSON v1, OK.
Service V2 SET order:O-108 -> JSON v2, OK.
Service V1 GET order:O-108 -> fails to decode / misinterprets payload.
~~~

Having `schemaVersion=2` lets V1 detect a format mismatch, yet does not teach V1 how to understand v2. If **old and new versions must coexist**, you may need a new key namespace:

~~~text
order-summary:v1:T-A:O-108  -> payload v1
order-summary:v2:T-A:O-108  -> payload v2
~~~

Each service reads the version it supports. Old cache TTLs naturally clean up legacy keys once older readers are retired.

### 11.2. When Is Payload Versioning Still Needed Inside a v2 Key?

Even with `:v2:` in the key, an embedded payload version helps:

- Catch writers accidentally pushing the wrong codec into the v2 namespace.
- Distinguish v2.0/v2.1 if policy supports minor versions.
- Support extraction, archiving, or future data migrations.
- Detect payload corruption explicitly instead of guessing schema from key prefixes.

Still, avoid maintaining two unrelated versioning schemes without documented rules. Documentation must specify which `schemaVersion` values a v2 key permits and how mismatches are handled.

### 11.3. Distinguish Namespace Version from Business Revision

~~~text
Key: order-summary:v2:t:<tenant>:o:<order>
JSON: schemaVersion=2
Payload: version=8
~~~

`v2` describes the serialization contract; `8` indicates the **order has been modified 8 times** per the source's rules. Confusing them in a read barrier causes undetected stale reads.

## 12. Migrating Caches Without Breaking Rolling Deployments

### 12.1. The Expand → Migrate → Contract Process

A migration strategy from JSON v1 keys to v2:

1. **Define the v2 contract**: UTF-8 keys, payload schema, enums, currency types, timestamps, tenant scoping, TTL, and byte caps.
2. **Deploy v2 readers with fallback**: attempt v2; on miss or invalid entry, read v1 via a dedicated v1 codec; if still unavailable, read authoritative MongoDB and write v2.
3. **Switch writers to v2**: write only the new contract. If dual-writing is mandatory during transition, time-box it and emit metrics to catch drift.
4. **Monitor**: v1/v2 cache hits, decode errors, fallbacks, stale hits, remaining v1 key reads, and latency.
5. **Wait out v1 usage**: wait past maximum TTL and confirm old clients/services are decommissioned.
6. **Remove v1 readers**: only after confirming zero dependencies; clean up v1 keys by policy without running `KEYS prefix*` on production.

~~~mermaid
flowchart TD
    A["Read v2 key"]
    B{"Present and v2 decode OK?"}
    C["Return tenant/version-verified data"]
    D["Read v1 key with v1 codec"]
    E{"Can safely convert v1 → v2?"}
    F["Check MongoDB source"]
    G["Encode v2 and SET with TTL"]
    H["Return source data"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D --> E
    E -->|"Yes"| G --> C
    E -->|"No"| F --> G --> H
~~~

This diagram is strategic; pay special attention when v1 is older than current source data. **Never blindly convert v1→v2 and assume it is fresh enough** if an endpoint guarantees read-your-writes at a higher business revision.

### 12.2. Never Overwrite v1 Cache Keys with New Formats While v1 Readers Run

Broken rolling-deployment behavior:

~~~text
GET order-summary:v1:...  -> JSON v1
SET order-summary:v1:...  -> JSON v2  (new writer)
Reader V1 receives an unknown payload under the key it previously supported.
~~~

It is far safer to introduce new `:v2:` keys or a backward-compatibility strategy tested against the **oldest application version still running**.

### 12.3. TTL During Migration: `SET` Can Alter Key Lifetimes

In Redis, a standard `SET key newValue` strips any existing expiration unless options specify otherwise. Thus:

~~~redis
SET old-key value EX 60
SET old-key newValue
TTL old-key
~~~

After the second `SET`, the key typically **has no TTL**. When transforming payloads in place, set TTL explicitly or use `SET ... KEEPTTL` if supported by your Redis/command version and desired by business rules.

In cache migrations, it is often **unnecessary to preserve old TTLs**: writing v2 keys with a fresh full TTL per policy is simpler. If preserving remaining TTL is strictly required, avoid racy `PTTL old-key` → separate read/write sequences; keys can mutate or expire between commands.

**Never** run `KEYS order-summary:*` to scan and rewrite millions of keys inline in API paths. For operational migrations, use bounded scans, checkpoints, and proper ACLs/slot routing; remember `SCAN` is not a consistent snapshot and may yield duplicate keys.

### 12.4. Should Ephemeral TTL Data Be Migrated?

Caches regenerable from MongoDB often **do not need key-by-key migration**: simply switch to the new key namespace and let v1 keys expire naturally, accepting a temporary dip in cache hits. That is usually far less risky than scanning and rewriting all of Redis.

Conversely, authoritative Redis state cannot simply abandon v1 keys: preserve all entries, reconcile by ID/version, plan RPO/backups, and design rollback paths.

## 13. Compatibility Across Redis String, Hash, Sorted Set, and Stream

### 13.1. Changing Redis Types Breaks the Contract

Suppose v1 stored a JSON String:

~~~redis
SET cart:v1:T-A:U-19 "{\"BOOK-01\":2}"
GET cart:v1:T-A:U-19
~~~

V2 wants to use a Redis Hash:

~~~redis
HSET cart:v2:T-A:U-19 BOOK-01 2
HGET cart:v2:T-A:U-19 BOOK-01
~~~

Do not reuse the old key across two Redis types while v1 and v2 services coexist. `GET` and `HGET` are not interchangeable across versions; `WRONGTYPE` errors cannot be fixed by “picking a different Jackson serializer”.

### 13.2. Hash Fields and Values Also Need Serializers

In Spring Data Redis:

~~~text
Redis key:           cart:v2:T-A:U-19       <- keySerializer
Redis Hash field:    BOOK-01                <- hashKeySerializer
Redis Hash value:    2                      <- hashValueSerializer
~~~

If `hashValueSerializer` writes a JSON String `"2"` (including JSON quotes) while another consumer calls `HINCRBY`, Redis cannot parse it as an integer; conversely, writing numeric string `2` and decoding it with a complex JSON class codec breaks deserialization.

Pick serializers matching the **actual commands used on the data**. For fields manipulated via `HINCRBY` or `INCR`, standardize on Redis-compatible numeric string encodings. For object payloads, JSON or binary codecs fit better.

### 13.3. Sorted Set Scores and Numeric Semantics

Sorted Set scores are handled as floating-point numbers under Redis command semantics; do not use them as accounting ledgers demanding exact decimal addition on large values. Sorted Set members are byte strings and still need encoding rules. If Service A writes UTF-8 member `user:19` while Service B writes JDK-serialized bytes of the same string, Redis treats them as **two distinct members**.

### 13.4. Stream Field-Values and Event Schemas

~~~redis
XADD order-events:v2 * type OrderPaid orderId O-108 version 8
~~~

Fields like `type`, `orderId`, and `version` inside Stream entries need schemas/encodings understood by every consumer. Renaming `orderId` to `order_id` can break older consumers. Since events may outlive cache TTLs, apply longer-lived compatibility strategies: event schema registries/compatibility policies, consumer versioning, retention, retries, pending recovery, and idempotency.

Streams do not automatically convert Java objects into durably schema-managed events; Redis simply stores the exact field-value byte pairs submitted.

## 14. Risks When Multiple Services or Drivers Share Redis

### 14.1. Jedis, Lettuce, and Spring Data Redis

Jedis and Lettuce are Java client drivers; Spring Data Redis is an abstraction layer backed by one of them. **Any client can interoperate on the same keys if it sends identical bytes and commands**, not simply because code calls them `String` or `Hash`.

Build a compatibility matrix before deployment:

| Producer | Consumer | Mandatory Checks |
|---|---|---|
| Jedis String `SET` | Spring `StringRedisTemplate GET` | UTF-8 keys, UTF-8 values, identical namespaces |
| Spring `RedisTemplate` with JDK serializer | `redis-cli GET key` | Key bytes differ: inspect before assuming Redis lost data |
| Spring JSON value serializer | Python JSON parser | Any class/type metadata? How are dates/decimals/enums encoded? |
| Java writing Hash | Node.js calling `HGETALL` | Both hash fields and values follow byte/text contract |
| Java `ZADD` UUID member | Rust/Python Sorted Set reader | String or binary UUID? Score rules/units |
| Java Streams producer | Java/Python consumer | Schema version, field names, numeric/time encoding, dedup |

### 14.2. Never Rely on `toString()`

~~~java
// Wrong: POJO toString() is not a serialization contract.
redis.set(key, someOrder.toString());
~~~

`toString()` changes when classes are refactored or fields reordered, can leak sensitive fields, and cannot be reliably parsed back into objects. For JSON, use ObjectMapper with a stable DTO/schema. For binary, use a strictly versioned codec.

### 14.3. When Does Changing Serializers Cause Real Data Loss?

Changing a key serializer mainly makes old keys **invisible** to the client. However, if the system subsequently:

- runs an erroneous cleanup deleting those keys,
- creates new keys unable to recover authoritative state,
- overwrites the same keys with an incompatible type/format, or
- lets old keys expire before equivalent data exists,

then the issue escalates beyond read errors into **business data loss**. For regenerable caches, the main impact is reduced hit rate. For authoritative state, enforce rigorous migrations, backups, and reconciliation.

## 15. Consistency and Idempotency Lie Outside the Codec

A value serializer may decode `version=8` cleanly, yet **cannot guarantee version 8 is the latest state**. A slow cache loader can write version 7 after a writer cached version 8; if code uses an unconditional `SET`, Redis happily accepts the schema-valid older payload.

~~~mermaid
sequenceDiagram
    participant A as Java loader A
    participant M as MongoDB source
    participant B as Writer B
    participant R as Redis cache
    A->>M: Read order version 7
    B->>M: Commit order version 8
    B->>R: SET cache v8
    A->>R: SET cache v7 (valid JSON v2)
    Note over R: Codec succeeded, yet data regressed!
~~~

Solutions depend on your contract:

- **Read barrier:** if a session already wrote version 8, refuse to serve cached versions below 8.
- **Conditional cache fill:** use atomic/version-checked operations in Redis to reject writes with lower versions than currently stored.
- **Source fallback:** read the authoritative store whenever cached data is missing, malformed, or stale.
- **Outbox/events and idempotent consumers:** maintain ordered projections instead of letting Redis arbitrate MongoDB invariants.

**Limitation:** if the key holding version 8 is evicted or expires, an old loader can repopulate version 7 because no comparison anchor remains. Codecs and Lua only suffice when paired with proper version contracts and recorded sources. Never treat JSON having a `schemaVersion` as “self-synchronizing”.

Similarly, Redis `INCR` or `HINCRBY` may apply before a timeout; blind retries double-count. Serialization does not create idempotency. Use request IDs/ledgers or idempotent effect designs when needed.

## 16. CPU, RAM, Network Cost, and Observability

### 16.1. Benchmark Codecs Against Real Workloads

A small cached value:

~~~json
{"schemaVersion":2,"payload":{"orderId":"O-108","status":"PAID"}}
~~~

may perform fine as a JSON String. Yet hundreds of KiB per payload multiplied by millions of requests per second can drive substantial serialization/deserialization CPU, GC, and network costs.

When benchmarking, isolate:

1. **Raw value sizes** before/after codec and compression.
2. **Encode/decode CPU** at p50/p95/p99, not just averages.
3. **Heap allocations/GC** from ObjectMapper, byte arrays, Strings, and DTOs.
4. **Network bytes over Redis** including compression/TLS and realistic data shapes.
5. **Redis memory usage** (payload + key overhead + allocator) across key counts.
6. **Read/write latency** including connection pool wait, commands, retries, and decoding.

Binary codecs are not automatically faster than JSON for tiny payloads; compression can also slow workloads down due to CPU/latency overhead. Decide based on benchmarks and interoperability, not buzzwords.

### 16.2. Why Does Key Length Have a Cost?

Every Redis key stores its key name bytes plus metadata overhead, so overly long key names inflate RAM significantly across millions of keys. Conversely, overly short keys lacking namespaces risk collisions, hinder debugging, and blur tenant boundaries.

Pick an operable format with stable prefixes/versions, bounded length, and no sensitive IDs. Never use Java `hashCode()` as a durable key due to collisions and lack of stability across languages and JVM versions.

### 16.3. Metrics and Logs Must Classify Errors Without Exposing Values

Suggested metrics:

| Metric | Meaning |
|---|---|
| `redis_cache_hit_total{schema="v2"}` | Successful v2 cache reads |
| `redis_cache_miss_total{reason="not_found"}` | Missing key |
| `redis_decode_failure_total{reason="unsupported_schema"}` | Payload has unsupported version |
| `redis_decode_failure_total{reason="invalid_json"}` | Corrupted syntax/format |
| `redis_decode_failure_total{reason="identity_mismatch"}` | Payload mismatches key/tenant |
| `redis_wrongtype_total` | Reader used wrong Redis command/data type |
| `redis_cache_stale_total` | Business version below required floor |
| `redis_value_bytes` histogram | Payload byte size distribution |
| `redis_fallback_source_total` | Cache unusable, fell back to source |
| `redis_migration_v1_read_total` | Reader still hitting v1 format |

These metric names are **illustrative**, not automatically exported by Redis/Jedis. Never put raw keys, user IDs, order IDs, JWTs, or JSON payloads into high-cardinality labels. Use access-controlled traces/correlation IDs and mask sensitive data during debugging.

## 17. Diagnosing Codec Issues in Test Environments

### 17.1. Checking Redis Type and Lifetime

~~~redis
TYPE order-summary:v2:T-A:O-108
TTL order-summary:v2:T-A:O-108
STRLEN order-summary:v2:T-A:O-108
GET order-summary:v2:T-A:O-108
~~~

`TYPE` distinguishes `string`, `hash`, `none`, etc.; `TTL` reveals whether an expiry remains; `STRLEN` checks String size. Never run `GET` on a Hash key and mistake `WRONGTYPE` for a UTF-8 error. In real environments, control permissions and avoid dumping raw values containing PII during investigations.

### 17.2. Diagnosing Key Serializer Mismatches

Suppose a Java app reports writing `cart:v1:U-19`, yet `redis-cli GET cart:v1:U-19` returns `nil`:

1. Confirm app and CLI connect to the **same Redis deployment, logical database, cluster topology, and ACL scope**.
2. Check whether the key's TTL expired, it was evicted, the prefix/version differed, or it belongs to another tenant.
3. Inspect the configured `keySerializer`, not just the value serializer.
4. In a test environment, compare **actual key bytes** emitted by the client or instrument the codec; JDK serialization does not look like literal UTF-8.
5. Only after identifying root cause should you fix writers/readers or migrate. Never wipe/flush the entire keyspace to “reset a serializer bug”.

In Redis Cluster, changing the key serializer can hash keys to different shards/slots. Do not conclude `MGET` or multi-key Lua failed because Redis lost keys; check hash slots.

### 17.3. Diagnosing Value Format Mismatches

If the key exists and `TYPE` is String:

- Is it valid JSON? If binary/compressed, do not force `GET` output to UTF-8 or edit it manually.
- Is there a `schemaVersion` envelope? Does it match what the reader supports?
- Is `updatedAt` an ISO String or epoch number? Seconds or milliseconds?
- Is `totalMinor` a JSON number, decimal string, or metadata object?
- Are there class names, Java serialization magic bytes, or JSON polymorphic type tags?
- Are mandatory fields missing, new enum values present, fields renamed, or nulls in disallowed positions?
- Does the payload exceed byte limits or have excessive JSON nesting depth?

When a cache entry is malformed yet regenerable, invalidate conditionally and fall back to source per policy. When Redis values are authoritative, **never delete underlying data** simply because a new reader cannot decode it: take backups, run forensics, migrate, and reconcile.

## 18. Serializer and Schema Evolution Test Matrix

| Test | Setup | What Must Be Verified |
|---|---|---|
| Consistent UTF-8 keys | Jedis writes, Spring StringRedisTemplate reads | Identical key bytes, expected value |
| Mismatched key serializer | One client uses JDK key serialization | UTF-8 client misses; root cause identified |
| Unicode and delimiters | Tenant/order containing `:`, Unicode, mixed casing | Key codec prevents collisions and follows canonical rules |
| Binary values | Codec produces non-UTF-8 bytes | Never passed through `new String(binary)` corrupting bytes |
| JSON v2 round-trip | Encode then decode `OrderSummary` | Fields, types, and `Instant` keep chosen precision |
| Unknown schema | Value has `schemaVersion=99` | Refuses to guess; reports unsupported and follows fallback policy |
| Adding optional field | Reader v2 sees extra unexpected field | Behaves per published compatibility policy |
| Missing mandatory field | Payload lacks `orderId` | Rejects instead of inventing defaults |
| Mismatched tenant/order in payload | Valid key, different scope inside payload | Rejects rather than returning wrong resource |
| Int64 beyond JS safe range | Node.js consumer reads large integer | No silent rounding per contract; uses decimal string if needed |
| Unknown enum | Status `REFUNDED` read by older reader | Does not coerce into PAID/PENDING |
| Differing JSON timestamp units | seconds vs milliseconds | Decoder follows schema rather than guessing from digit length |
| Redis Hash vs String | `GET` on Hash, `HGET` on String | Clearly detects `WRONGTYPE` |
| Hash serializer mismatch | Jedis `HSET field="status"`, Spring uses other hashKey serializer | Does not confuse missing field with missing source data |
| TTL after `SET` | Key has expiry, writer overwrites | Expiry policy preserved or intentionally reset |
| Rolling deployment | Readers v1/v2 and writer v2 running together | Does not break v1 readers; fallback and metrics valid |
| Stale cache | MongoDB version 9, Redis version 8 | API needing read barrier refuses version 8 |
| Corrupted cache vs Redis unavailable | Bad payload schema vs network error | Classified differently; never returns false `404` |
| Oversized / deeply nested value | Payload exceeds bounds | Rejected/limited before parser overload |
| Cluster hash slots | Script touches two keys with same/different tags | Verifies multi-key slot constraints |

### 18.1. Java Unit Tests for the Codec

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

public class OrderJsonCodecTest {
    private final OrderJsonCodec codec = new OrderJsonCodec();

    @Test
    void roundTrip() {
        var original = new OrderSummary(
                "TENANT-A", "O-108", "PAID",
                8L, 255_000L,
                Instant.parse("2026-11-29T10:02:00Z"));

        String json = codec.encode(original);
        OrderSummary decoded =
                codec.decode(json, "TENANT-A", "O-108");

        assertEquals(original, decoded);
        assertTrue(json.contains("\"schemaVersion\":2"));
    }

    @Test
    void rejectsUnknownVersion() {
        String raw = "{\"schemaVersion\":99,\"payload\":{}}";
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(raw, "TENANT-A", "O-108"));
    }

    @Test
    void rejectsWrongIdentity() {
        var value = new OrderSummary(
                "TENANT-A", "O-108", "PAID",
                8L, 255_000L,
                Instant.parse("2026-11-29T10:02:00Z"));
        String raw = codec.encode(value);
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(raw, "TENANT-B", "O-108"));
    }
}
~~~

This is a JUnit 5 example; configure dependencies appropriately in a real project. **Unit tests do not prove** Jedis and Spring emit identical Redis bytes: run integration tests against real Redis (or a compatible environment) to verify keys, TTLs, types, and driver wire output.

### 18.2. Cross-Client Integration Test

A test scenario:

1. Spin up an isolated test Redis instance with a scoped namespace.
2. Have Jedis write key `RedisKeyCodec.orderSummary(...)` with `OrderJsonCodec.encode(...)` JSON and a 300-second TTL.
3. Have the UTF-8-configured Spring template read the exact key; compare raw JSON and decode via the same codec.
4. Verify `TYPE=string`, remaining `TTL`, and byte length per policy.
5. In a separate test, swap `keySerializer` to JDK serialization: key bytes differ and must not register as a cache hit.
6. Keep key UTF-8 while changing value serializer; verify decode failure is surfaced rather than silently returning null.
7. Run v1 and v2 readers concurrently, write v2, and verify each reader consumes only its supported namespace.
8. Simulate Redis restart/failover/cache miss: if Redis is a cache, confirm the authoritative source still serves data per policy.

## 19. Scenario Exercises with Guided Answers

### Exercise 1 — One Key, Two Serializers

Service A uses `StringRedisTemplate` to store key `profile:v1:U-19`. Service B uses `RedisTemplate<Object,Object>` with JDK key serialization to read that exact string and receives `null`. Did Redis delete the data?

**Hint:** There is no basis to conclude deletion. Key bytes differ due to serializers. Service B must switch to a UTF-8 String key serializer, or read the legacy namespace with the matching codec and migrate. Check same Redis instance/DB and TTL before claiming data loss.

### Exercise 2 — Java Record Renaming a Field

V1 stored JSON `{"amount":1000}`; V2 uses record field `totalMinor`. Can you simply rename the class field and decode old JSON with default `totalMinor=0`?

**Hint:** Unsafe: `0` can carry wrong business meaning. Use a schema version and explicit upcaster/compatibility adapter or a new v2 key; test old payloads with real fixtures.

### Exercise 3 — Changing JSON Date Format

Java producer writes `"updatedAt":"2026-11-29T10:02:00Z"`. A new consumer expects `updatedAt` as epoch milliseconds. What happens?

**Hint:** Mismatched decoders throw errors or misinterpret times. Agree on one consistent format, version changes, and verify timezone and precision.

### Exercise 4 — Redis Hash vs String

V1 stores carts via `SET cart:U-19 JSON`; V2 switches to `HSET cart:U-19 item qty` while another service still calls `GET cart:U-19`. What should be done?

**Hint:** The Redis type changed. Use a new key namespace and explicit migration/dual-reader; changing JSON serializers will not resolve `WRONGTYPE`.

### Exercise 5 — Valid JSON Payload That Is Stale

MongoDB already committed order version 9, while Redis holds schema v2 JSON at business version 8. Why is successful decoding insufficient to return immediately to a user who just paid?

**Hint:** Serializers only validate representation; consistency requires checking business version bounds. Use a read barrier, source fallback, or versioned cache fills.

### Exercise 6 — Large Integers and JavaScript

Java stores `9007199254740993L` as a JSON number in Redis. Node.js reads and compares that number. Where can it break?

**Hint:** The value exceeds JavaScript Number's safe integer precision. Define a decimal string contract or use BigInt/exact-precision decoders; this requires a versioned schema change.

### Exercise 7 — Lost TTL During Upgrade

A v1 key has a 60-second TTL; an upgrade job reads the raw value and runs `SET same-key newJson`. Afterward `TTL` returns `-1`. Is this a codec bug or a lifecycle bug?

**Hint:** Redis write semantics; plain `SET` strips TTL. Use a v2 namespace/new TTL per policy, or `KEEPTTL` on supported versions, while testing for races.

### Exercise 8 — JDK Deserialization on External Data

An app receives Base64 from clients, decodes it to bytes, and stores it in Redis; another service runs `ObjectInputStream` to reconstruct objects. Why is this dangerous?

**Hint:** Untrusted deserialization can execute dangerous behavior via classpath gadgets. Never use Java object graph serialization for untrusted inputs; replace with DTOs + allowlisted schema/codecs and validation.

### Exercise 9 — Migrating a JSON Cache to a Binary Codec

A service wants to compress/switch to MessagePack to save network bandwidth, while older Java apps and Python services still read JSON v2. How should this roll out?

**Hint:** Define a v3 format and v3 key namespace; deploy readers with dual-read/fallback, benchmark bytes/CPU, and retire old writers before dropping v2. Never write binary into v2 keys while old readers expect JSON.

## 20. Pre-Production Serializer Checklist

1. **Key format:** Do all clients use identical byte encoding, delimiter/canonicalization, tenant prefixes, schema versions, and Redis Cluster hash-tag rules?
2. **Redis types:** Does every key stick strictly to String/Hash/Set/Sorted Set/Stream without mixing `GET` and `HGET`?
3. **Value format:** Which JSON/binary codec, where is `schemaVersion`, and are typed DTOs used instead of dynamic class metadata?
4. **Data types:** Do Long/decimals, ISO timestamps, UUID/ObjectIds, enums, and null/missing values have clear rules tested across languages?
5. **Security:** Are untrusted JDK deserialization, broad Jackson default typing, PII in logs, and decompression bombs prevented?
6. **Spring serializers:** Are `key`, `value`, `hashKey`, and `hashValue` explicitly configured and integration-tested with Jedis/Lettuce?
7. **Schema evolution:** Can old readers handle new writers; which changes break compatibility; are v2/v3 keys, upcasters, and fixtures ready?
8. **Migration:** Are dual-read/fallback, TTL/rollout windows, metrics, and rollback plans in place without scanning/wiping all of Redis?
9. **Failure handling:** Are cache misses separated from decode errors, unsupported schemas, `WRONGTYPE`, Redis unavailable, and stale versions?
10. **Consistency:** Are business payload versions checked when RYW/monotonic reads are needed; are codecs not mistaken for locking mechanisms?
11. **Performance:** Have bytes, CPU, heap/GC, Redis memory, and p95/p99 been measured on realistic data?
12. **Ownership:** Is Redis a regenerable cache or an authoritative store? If authoritative, migrations and decode errors must never drop or expire data.

**Conclusion:** Serializers form part of the **data protocol between Java and Redis**, not merely a framework knob. Redis receives raw **bytes** for keys, values, and structural fields; thus UTF-8 Strings, JDK serialization, JSON, Hashes, and binary codecs establish fundamentally different contracts. Good designs use deterministic namespaced/versioned keys, explicit DTOs and value schemas, careful number/time/Unicode handling, avoid untrusted object deserialization, test across multiple clients, and migrate via versioned keys with safe fallbacks. Meanwhile, whether Redis is authoritative, whether cached data is stale, or whether retries duplicate business effects are decisions **outside the serializer** that must be protected by dedicated data and read/write contracts.
