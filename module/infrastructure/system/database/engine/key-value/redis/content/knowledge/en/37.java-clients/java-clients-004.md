# Codecs, Key–Value Serialization, and Data Compatibility

## 1. Java Objects End at the Byte Boundary

One service writes a user object to Redis using Lettuce. Another service reads the same data using Jedis but gets garbled characters or JSON errors. Redis may still be storing the exact bytes that were sent; the two applications have not agreed on how to interpret them.

**Serialization** turns application data into a storable or transmittable representation. **Deserialization** reconstructs the data from that representation. A client **codec** performs conversion between API types and bytes on the wire. In frameworks, a serializer may perform similar work at a higher layer.

A Redis String is a sequence of bytes, which can hold text, JSON, or binary data. It is not synonymous with `java.lang.String`, nor does it inherently know the Java class used to create the data. See the [Redis Strings model](https://redis.io/docs/latest/develop/data-types/strings/).

A complete data contract must answer:

- How are keys constructed and encoded into bytes?
- What format do values, hash fields, members, or message contents use?
- Where is the schema version identified?
- How are missing values, `null`, malformed data, and unsupported versions handled differently?
- Can old and new readers read each other's data during rolling deployments?
- When changing formats, how are TTL, concurrent updates, and rollback paths preserved?

## 2. Separating Three Layers: Model, Format, and Transport

```text
Java domain object
       ↓ map to storage schema
Versioned DTO/envelope
       ↓ JSON, Protobuf, or chosen format
byte[]
       ↓ codec/client and Redis protocol
Redis key + value with corresponding data structure type
```

These layers have different responsibilities:

| Layer | Example | Responsibility |
| --- | --- | --- |
| Application model | `UserAccount` | Business rules |
| Storage schema | `ProfileV1` | Contract of fields, types, and version |
| Encoding | UTF-8 JSON | Turn schema into bytes |
| Codec/serializer | String key, `byte[]` value | Pass bytes through the client properly |
| Redis data type | String or Hash | Redis-side structure and operations |

You do not necessarily want to serialize an entire ORM entity or internal object graph. A small storage DTO with explicit fields is usually easier to evolve: renaming a package or adding a relationship in the Java model does not have to automatically change the Redis format.

You also should not use `toString()` as a data contract. A string meant for debugging can change during refactoring, lacks full escaping rules, and usually has no symmetric decoder.

## 3. Keys Are Data Requiring Long-Term Compatibility

### 3.1. Looking the Same in Text Does Not Mean Identical Bytes

Example key with a contract:

```text
app:user:v1:{42}:profile
```

All parties agree:

- Fixed parts are ASCII; the entire key is UTF-8 encoded.
- `42` is a decimal string identifier, without added leading zeros.
- Case-sensitive.
- No extra whitespace, JSON quotes, or binary serializer prefixes.
- `v1` denotes the agreed version of the key/data contract.

In Java, always specify the charset at the byte boundary:

```java
byte[] keyBytes = key.getBytes(java.nio.charset.StandardCharsets.UTF_8);
String keyText = new String(keyBytes, java.nio.charset.StandardCharsets.UTF_8);
```

Do not rely on the host machine's default charset. A key serialized as a JSON String will include JSON quotes; it differs from the UTF-8 bytes of that String's contents.

With Unicode, two visually identical strings can have different character representations. If free-form names are allowed as part of a key, normalization and escaping must be defined before implementation; a simpler approach is usually using stable identifiers with a restricted character set.

### 3.2. Hash Tags Are Also Part of the Byte Contract

Redis Cluster determines the slot from the key's bytes and hash tag rules. The keys:

```text
app:user:v1:{42}:profile
app:user:v2:{42}:profile
```

can share the same `{42}` tag to support multi-key operations in the same slot. If a serializer changes how bytes are produced or wraps unwanted characters around them, routing and comparisons may differ from expectations. See the [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Do not put arbitrary user input into tags without escaping/validation rules. An identifier containing `{`, `}`, or delimiters can alter the intended key structure.

## 4. Codecs Apply in Many Places, Not Only `SET` and `GET`

A connection with a JSON value codec may be convenient when reading/writing only one type of String object. However, that same codec is also used in other places in the API.

| Redis Structure | Components Needing Clear Format |
| --- | --- |
| String | Key and entire value |
| Hash | Key, field name, and field value |
| Set | Key and member |
| Sorted Set | Key, member; score is a numeric parameter per API |
| Streams | Key, field name, and message value per specific API |
| Pub/Sub | Channel/pattern and message |

In Lettuce, the `K` type of `RedisCodec<K,V>` covers keys and hash fields going through the key encode/decode path; `V` is used for byte values stored/read. Protocol tokens, control parameters, and numeric responses are not all decoded as a `V` object. The contract is described in the [RedisCodec interface](https://github.com/redis/lettuce/blob/main/src/main/java/io/lettuce/core/codec/RedisCodec.java).

Practical consequences:

- If a Set member is serialized as a JSON object, uniqueness is based on bytes, not Java object `equals()`.
- Two JSON strings with the same meaning but different field ordering or whitespace can become two distinct members.
- Do not use a JSON object for a numeric field and expect `HINCRBY` to work as it does with plain numeric strings.
- A connection dedicated to one DTO type should not be arbitrarily used to read across all namespaces with different formats.

If Redis needs to perform atomic operations on a quantity, you can store the `quantity` field as a decimal numeric string per the contract, rather than a JSON blob of the whole order. Choose the data structure first, then choose a serializer matching the operations to be performed.

## 5. Choosing a Value Format Based on How Data Is Used

| Format | Benefits | What to Manage |
| --- | --- | --- |
| Contracted UTF-8 text | Easy to inspect with CLI, few conversion layers | Needs clear escaping, types, and parsing rules |
| UTF-8 JSON | Easy cross-language exchange, easy inspection | Schema, number types, missing fields, and size |
| Protobuf or schema-based formats | Code generation tooling, clear evolution rules | Schema management and field-change rules |
| Java native serialization | Convenient for some Java objects | Class coupling, deployment compatibility, and deserialization risks |
| Custom binary formats / Kryo | May suit certain workloads | Tightly couples config, type IDs, versions, and readers |
| Raw bytes | Suits images, vectors, encrypted contents | Content type, byte order, size, and version |

No format is always smaller or faster in every case. Measure with your application's actual payloads, CPU, allocations, and read patterns.

A JSON blob in a Redis String is still a String to Redis. The server does not automatically query or update individual fields inside it just because the client calls it JSON. If server-side field manipulation is needed, consider Hashes or JSON features corresponding to your deployment environment.

### 5.1. JSON Conventions Must Be More Specific Than "Use JSON"

You must agree on details such as:

- Large identifiers are stored as Strings to avoid precision loss in readers with smaller integer limits than Java.
- Currency uses integer smallest-units or an agreed decimal representation, never arbitrarily converted to floating-point numbers.
- Timestamps are epoch milliseconds or ISO-8601 strings; if strings, timezone rules must be explicit.
- What missing fields, fields with `null`, empty strings, and empty collections mean.
- How unrecognized enums are handled.
- Whether new fields are allowed, and when bumping the version is mandatory.

If Java writes a `long` exceeding the exact integer range of another reading system, the JSON remains valid yet business data can be wrong. Compatibility must be verified on types and semantics, not only on whether the parser throws an error.

## 6. Lettuce: Use a Simple Codec and Serialize Before Sending

Lettuce lets you choose a codec when creating a connection. You can combine UTF-8 String keys with `byte[]` values:

```java
import io.lettuce.core.codec.ByteArrayCodec;
import io.lettuce.core.codec.RedisCodec;
import io.lettuce.core.codec.StringCodec;

RedisCodec<String, byte[]> codec = RedisCodec.of(
    StringCodec.UTF8,
    ByteArrayCodec.INSTANCE
);
```

Then the application produces JSON, protobuf, or other bytes itself before calling Redis. The connection does not need to know which DTO class is stored in each namespace.

This also separates serialization errors from command sending. Lettuce documentation notes that encode errors occurring during command processing can leave protocol state out of sync; pre-serializing catches errors early and keeps that cost off the event loop. See [Lettuce: Codecs and encoding error handling](https://redis.github.io/lettuce/integration-extension/).

This does not mean all decoding should run freely on the event loop. If payloads are large or JSON processing is heavy, read bytes and decode at the application layer with appropriate resource bounds. The async API does not automatically make CPU-heavy JSON parsing cheap.

### 6.1. When Writing a Custom Codec

The interface has four methods:

```java
K decodeKey(java.nio.ByteBuffer bytes);
V decodeValue(java.nio.ByteBuffer bytes);
java.nio.ByteBuffer encodeKey(K key);
java.nio.ByteBuffer encodeValue(V value);
```

Because a codec is used by multiple threads, do not keep a shared mutable buffer across calls. Do not return `null` instead of an encoded buffer, do not retain input memory regions to read after the processing loop moves on, and do not use a stateful serializer without proper scope protection.

With `ByteBuffer`, do not assume there is always a backing array or that data starts at index 0. When you need to own a copy:

```java
static byte[] copyRemaining(java.nio.ByteBuffer source) {
    java.nio.ByteBuffer view = source.duplicate();
    byte[] result = new byte[view.remaining()];
    view.get(result);
    return result;
}
```

This reads the `position..limit` range, works with direct buffers, and does not alter `source`'s position. A codec that returns wrong data or swallows errors and returns an empty string can lose information without leaving an error trace.

## 7. Example JSON DTO with an Explicit Contract

The example uses Java 17 and Jackson 2.x APIs with record support. If the project uses another Jackson generation, adjust dependencies/APIs to match your project's version set; do not mix packages across generations.

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;

import java.io.IOException;
import java.util.Objects;
import java.util.Optional;

public final class ProfileWire {
    private static final int MAX_BYTES = 64 * 1024;
    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final ObjectWriter WRITER = MAPPER.writerFor(ProfileV1.class);
    private static final ObjectReader READER = MAPPER.readerFor(ProfileV1.class);

    private ProfileWire() {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record ProfileV1(
        int schemaVersion,
        String userId,
        String displayName,
        String revision
    ) {
        public ProfileV1 {
            if (schemaVersion != 1) {
                throw new IllegalArgumentException("Unsupported profile version");
            }
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(displayName, "displayName");
            Objects.requireNonNull(revision, "revision");
        }
    }

    public static String key(String userId) {
        if (userId == null || !userId.matches("[0-9]+")) {
            throw new IllegalArgumentException("Numeric userId required in this demo");
        }
        return "app:user:v1:{" + userId + "}:profile";
    }

    public static byte[] encode(ProfileV1 profile) throws IOException {
        Objects.requireNonNull(profile, "profile");
        byte[] bytes = WRITER.writeValueAsBytes(profile);
        checkSize(bytes);
        return bytes;
    }

    public static Optional<ProfileV1> decode(byte[] bytes) throws IOException {
        if (bytes == null) {
            return Optional.empty(); // Redis nil / missing key on the GET path.
        }
        checkSize(bytes);
        ProfileV1 profile = READER.readValue(bytes);
        if (profile == null) {
            throw new IOException("JSON null is not a profile");
        }
        return Optional.of(profile);
    }

    private static void checkSize(byte[] bytes) throws IOException {
        if (bytes.length == 0 || bytes.length > MAX_BYTES) {
            throw new IOException("Invalid profile payload size");
        }
    }
}
```

An illustrative payload:

```json
{
  "schemaVersion": 1,
  "userId": "42",
  "displayName": "Nguyễn An",
  "revision": "17"
}
```

Key takeaways in the example:

- `null` caused by `GET` not finding the key differs from the JSON literal `null`; the second case is rejected.
- Unknown fields are ignored to support additions evaluated as compatible, while unsupported versions are still rejected.
- Required fields are validated rather than silently creating an object with missing data.
- Byte size limits are checked before parsing; in production you also need depth limits, field length limits, and appropriate business constraints.
- The ObjectMapper is configured before use. Do not reconfigure a shared mapper per request.

Jackson 2 allows concurrent use of a mapper once configuration is finished before the first read/write; `ObjectReader` and `ObjectWriter` help keep configuration cleanly scoped. See the [ObjectMapper documentation](https://fasterxml.github.io/jackson-databind/javadoc/2.14/com/fasterxml/jackson/databind/ObjectMapper.html).

On the cache path, you also need to verify that the payload's `userId` matches the requested identifier, check `revision` if there are concurrent updates, and determine whether the data is too stale. Parsing successfully only proves the format is readable.

## 8. Lettuce Writes, Jedis Reads the Same Byte Contract

The following snippet illustrates compatibility between the two libraries with standalone Redis. It requires the Lettuce dependency, Jedis with the new `RedisClient` from 7.2 onward, and the `ProfileWire` helper above. This is a format-verification example, not a full deployment configuration.

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.codec.ByteArrayCodec;
import io.lettuce.core.codec.RedisCodec;
import io.lettuce.core.codec.StringCodec;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String uri = System.getenv("REDIS_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("REDIS_URI is required");
}

String key = ProfileWire.key("42");
byte[] payload = ProfileWire.encode(
    new ProfileWire.ProfileV1(1, "42", "Nguyễn An", "17")
);

io.lettuce.core.RedisClient lettuce = io.lettuce.core.RedisClient.create(uri);
try (
    StatefulRedisConnection<String, byte[]> connection = lettuce.connect(
        RedisCodec.of(StringCodec.UTF8, ByteArrayCodec.INSTANCE)
    );
    redis.clients.jedis.RedisClient jedis =
        redis.clients.jedis.RedisClient.create(uri)
) {
    connection.sync().set(key, payload, SetArgs.Builder.ex(60));

    byte[] fromJedis = jedis.get(key.getBytes(StandardCharsets.UTF_8));
    if (!Arrays.equals(payload, fromJedis)) {
        throw new IllegalStateException("Wire bytes differ");
    }

    ProfileWire.ProfileV1 restored = ProfileWire.decode(fromJedis)
        .orElseThrow(() -> new IllegalStateException("Profile missing"));
    System.out.println(restored.displayName());
} finally {
    lettuce.shutdown();
}
```

Place the snippet inside a method with appropriate exception handling/declarations. Both clients have a class with the same name, so the example uses fully qualified package names to avoid import collisions. The URI may contain credentials; do not print it to logs.

Compatibility here comes from the same UTF-8 key and the same payload bytes, not from the two libraries sharing any Java class. Jedis's `byte[]` APIs can read/write binary values without converting through String; see [StringBinaryCommands](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/commands/StringBinaryCommands.html).

If you use a String API to read a non-UTF-8 binary payload and then turn that String back into bytes, the data can be altered. For opaque data, keep it as `byte[]` all the way to the appropriate format decoder.

## 9. Serializer Configuration in Spring Must Be Checked Per Component

In Spring Data Redis, the serializers for key, value, hash key, and hash value are distinct settings. Declaring a generic `RedisTemplate<String, ProfileV1>` does not automatically guarantee that keys will be UTF-8 encoded or values will be JSON matching your application schema.

Four places must be checked:

```text
keySerializer       → Redis key name
valueSerializer     → regular value
hashKeySerializer   → Hash field name
hashValueSerializer → value inside a Hash
```

`StringRedisTemplate` and a general `RedisTemplate` can use different formats if configured differently. Similarly, the cache abstraction may have its own serializer configuration; changing one template's serializer does not migrate existing data or update every cache manager.

Spring Data Redis describes serializer options and warns about Java native deserialization risks at [Working with Objects through RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html).

For data that can be influenced by untrusted sources, do not use arbitrary object deserialization as a general reader. Restrict allowed constructible types, use explicit schemas, and avoid enabling broad polymorphic/default typing just so the parser can "read any class." Choosing JSON does not automatically create a trust boundary if configuration still lets payloads specify arbitrary classes.

## 10. Data Evolution Compatibility Is Bidirectional

Let `W1`, `W2` be writers of version 1 and 2; `R1`, `R2` be the corresponding readers.

| Combination | Question |
| --- | --- |
| `W1 → R1` | Is the old format still read correctly? |
| `W1 → R2` | Can the new reader read old data? |
| `W2 → R1` | Can the old reader during rollout read new data? |
| `W2 → R2` | Does the new format have the right semantics? |

The ability of a new reader to read old data is usually called backward compatibility. The ability of an old reader to read new data is usually called forward compatibility. During rolling deployments, both may be needed for a period of time.

### 10.1. Changes That Are Easier to Keep Compatible

- Adding optional fields with agreed meaningful defaults.
- Preserving old field names and types during the coexistence phase.
- Ignoring new fields only when ignoring them does not alter mandatory business rules.
- Keeping representations of IDs, monetary amounts, and timestamps consistent.

### 10.2. Changes That Usually Require a Separate Plan

| Change | Risk |
| --- | --- |
| Changing `userId` from String to number | Precision loss or rejection by old parsers |
| Changing seconds to milliseconds while keeping field name | Parses without error but yields wrong time |
| Changing enum or meaning of old enum values | Reader interprets wrong state |
| Deleting/renaming a required field | Object missing data or wrong fallback |
| Changing String blob to Hash on the same key | Old commands hit `WRONGTYPE` or overwrite structure |
| Changing Java class/package in native serialization | Reader cannot reconstruct the object |
| Changing compression/encryption codec without format marker | Old reader misinterprets bytes |

"Parser produces no error" is not enough for compatibility. A time field whose unit changed is a classic example of a semantic bug that the parser will not detect.

## 11. Choosing Where to Put the Version So Readers Can Distinguish Formats

Version can be placed in the key, in an envelope, or in a binary header. Each option has a different role:

| Location | Advantages | Costs to Manage |
| --- | --- | --- |
| Key with `v1`, `v2` | Namespace separation, clear rollout/rollback | May need to maintain two copies and sync updates |
| JSON with `schemaVersion` | Reader inspects metadata with payload | Needs bounded parsing/dispatching before building DTO |
| Header with magic/version/flags | Explicit binary/compression identification | Must define header structure and reader |

You do not need to bump the version for every Java implementation change. The version should represent a change in the data contract that parties must distinguish.

You also should not guess the format using tricks like "if the first byte is `{` it's JSON, otherwise try Java deserialization." An unrecognized format should have an explicit error path; trying arbitrary decoders can mask data corruption and widen the deserialization surface unexpectedly.

## 12. Migrating Formats Without Losing Updates or TTL

### 12.1. A Rolling Deployment Plan

Example migrating profile from schema 1 to schema 2:

1. Add a reader capable of recognizing and reading the formats that need support.
2. Deploy the new reader before allowing writers to emit the new format.
3. Choose when to switch writers or split `v2` keys according to plan.
4. Monitor decode errors, cache misses, fallback rates, and data freshness.
5. Maintain a compatible rollback path for the required window.
6. Remove old readers/keys only after old writers have stopped and old data has aged out of its usage window.

If old readers cannot be made to read the new schema, separate namespaces are usually clearer than changing bytes under the same key and hoping old nodes have not read them yet.

### 12.2. Read-Through Migration

A read-through pattern might look like:

```text
read v2 key
  ├── exists and valid → use v2
  └── missing → read v1
                → convert via v1→v2 mapper
                → conditionally write v2
                → return data per freshness policy
```

The following races must be resolved:

- A writer updates v1 after the migrator read v1 but before writing v2.
- The v2 key already holds a newer revision.
- An old writer continues writing v1 after v2 was created.
- Reading stale data from a lagging replica and overwriting a newer version on the primary.

`SET NX` protects against overwriting an existing v2 key, but it does not automatically sync future updates from v1. You need revisions/CAS, an authoritative data source, or an explicit dual-write/handoff rule. Dual-writes also need single-sided failure handling; two independent write commands do not automatically become a transaction.

### 12.3. Preserving TTL Semantics

A `SET` rewriting a value can clear the existing TTL unless the right option is used. `KEEPTTL` preserves the expiration of **the existing target key**; it does not automatically copy the source key's TTL to a different v2 key. The rules are in the [SET command](https://redis.io/docs/latest/commands/set/).

When copying from v1 to v2:

- Decide whether to keep the old deadline or grant a new cache lifetime per contract.
- Under a keep-deadline rule, do not re-grant the full initial TTL on every migration.
- Handle `PTTL = -2` (key does not exist) and `PTTL = -1` (key has no TTL) separately.
- Do not use `PX 0` for keys about to expire; skip migration or handle according to a defined rule.
- Reading the value, verifying expected revision/bytes, and conditional writing need an appropriate atomic scope when concurrent updates exist.

In Cluster, keep keys requiring atomic operations in the same hash tag. Even so, a script that copies safely at execution time does not replace a plan for old writers still issuing updates afterward.

## 13. Distinguishing Missing Data, Corrupted Data, and Infrastructure Errors

| Read Result | Meaning | Handling to Consider |
| --- | --- | --- |
| Redis returns nil | Key absent at read time | Cache miss or missing state per contract |
| Bytes exist but fail to parse | Wrong/corrupted format | Record metric, classify, rebuild, or quarantine by data type |
| Unsupported schema version | Reader not yet compatible | Do not construct object by type guessing |
| Parses cleanly but fails business fields | Content contract violation | Reject use, reconcile with authoritative source |
| `WRONGTYPE` | Key holds a different Redis structure than requested | Inspect namespace and write paths |
| Timeout/connection error | No reliable read result | Infrastructure error policy, do not treat as nil |

Do not `catch (Exception)` and return `null` for everything. Doing so turns schema deployment bugs into cache misses and can send heavy load down to the database.

For rebuildable caches, the application may treat an incompatible payload as a miss per agreed policy, while still tracking metrics and bounding rebuild paths. For Streams messages or persistent data, do not delete/ACK solely because the current consumer cannot decode it; keep a responsible error-handling path.

When cleaning up a bad cache entry in an environment with concurrent writers, avoid deleting a good version that was just written as a replacement. You can check that bytes/revision still match before deleting. Do not rely on an old read followed by an unconditional `DEL` if that could lose a newer update.

Logs should include a sanitized sample key, version, byte length, and error type. Do not log full payloads, tokens, or personal data just to see where the parser failed.

## 14. Compression and Encryption Change the Storage Contract

Compression can reduce RAM/bandwidth for sufficiently large payloads while increasing CPU and allocations. Small payloads can grow in size due to headers. Measure both tail latency and decompression cost, not just compression ratios.

If compression or encryption is used, readers must recognize it accurately:

```text
format marker | version | compression/encryption flags | required metadata | payload
```

You do not have to use that exact layout, but there must be a way to distinguish version, algorithm/config, and limits. The order of compression/encryption steps is part of the contract. Post-decompression size limits are also necessary; a small compressed string can expand into huge data.

Compressed or encrypted values are no longer numeric strings for `INCR` or `HINCRBY` to manipulate. Server-side indexes or features that need to inspect contents also cannot read such opaque data automatically. Decide which fields remain operable and which are blobs.

Do not convert compressed bytes or ciphertext into a String using UTF-8. If a channel must transmit text, use an agreed binary-to-text encoding and account for size overhead. Avoid double Base64 encoding across multiple serializer layers.

## 15. Verifying Compatibility with Fixtures and a Reader–Writer Matrix

Testing `decode(encode(x)) == x` on the same version alone is not enough. Both functions can change together in a way that breaks reading old data while the round-trip test still passes.

A useful verification suite:

| Category | Examples |
| --- | --- |
| Historical fixtures | Bytes produced by old writers; new readers must read them properly |
| Old readers | Are new payloads during rollout read properly or explicitly rejected? |
| Client compatibility | Lettuce write / Jedis read and the reverse |
| Keys | Same logical key must produce the expected bytes and slot |
| Unicode | Vietnamese text, supplementary characters, normalization if specified |
| Data boundaries | Null, empty, missing fields, unknown fields, unknown enums, large IDs |
| Malformed data | Truncated JSON, invalid UTF-8 bytes, unknown version, oversized payloads |
| TTL/migration | No accidental expiration reset, no overwriting newer revisions |
| Buffers | `ByteBuffer` with non-zero offset, limit < capacity, and direct buffers |

With JSON, do not require byte-for-byte identity if the contract does not need fixed field order or whitespace. However, for keys, Set members, signatures, or payload hashes, a canonical representation may be mandatory; in that case, explicit canonicalization rules are required.

Also measure serialization/deserialization time, byte size, and allocations for representative payloads. A codec that functions correctly but parses large data on the event loop can still slow down every request.

## 16. Self-Check Questions

1. Why is a Redis String not synonymous with a Java String?
2. If two applications log the same visible key name yet still read differently, at which layer might the mismatch be?
3. Does the generic `RedisTemplate<String, Profile>` automatically determine the byte format?
4. Why might a JSON codec for a whole object be unsuitable for `HINCRBY` or Set members?
5. Why is pre-serializing before sending `byte[]` beneficial when using Lettuce?
6. Which two compatibility directions do `W1 → R2` and `W2 → R1` test?
7. Why must migration to a v2 key handle TTL and still-running v1 writers separately?
8. Is a payload that parses cleanly but changes the timestamp unit considered compatible?

A good key–value contract exists independently of Java library names. When keys, schemas, byte encodings, versions, and error behaviors are clearly defined, applications can upgrade versions, switch clients, and roll out changes without guessing what data in Redis means.