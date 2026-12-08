# RedisTemplate, StringRedisTemplate, and Serializers

Redis stores keys, values, and data components as raw bytes. In a Spring application, objects such as `String`, DTOs, or integers must be converted into bytes before sending and decoded when read back. The serializer is the contract at that boundary.

`RedisTemplate<String, ProductSnapshot>` expresses intent in Java code, but generic type arguments do not automatically choose the storage format. A key that looks like a string in code can become Java native serialization bytes if configured differently than assumed. A JSON value written with `SET` is still a Redis String—it does not automatically become a Redis Hash.

This lesson explains how to choose templates, configure each serializer slot, store DTOs under explicit contracts, and evolve formats without breaking an application's ability to read existing data. The Jackson examples use Spring Data Redis 3.2 with Jackson 2 as a baseline; consult the corresponding APIs for other library versions.

## 1. From Java Objects to Redis Data

A write operation typically flows through:

```mermaid
flowchart LR
    O[Java Object] --> S[Serializer]
    S --> B[Bytes sent to Redis]
    B --> R[Redis Data Type]
    R --> RB[Bytes read back]
    RB --> D[Deserializer]
    D --> J[Restored Java Object]
```

There are distinct type systems involved:

| Type System | Examples | Who Decides? |
|---|---|---|
| Java type | String, ProductSnapshot, Long | Application code and deserializer |
| Byte format | UTF-8, JSON, Java native serialization | Serializer |
| Redis data type | String, Hash, List, Set, Sorted Set | Redis command executed |

For example, `opsForValue().set(key, product)` uses a Redis String to hold the DTO's bytes. If the value serializer is JSON, those bytes are a JSON document. To create a Redis Hash, you must call the Hash API; Redis does not parse JSON and automatically split it into Hash fields.

A serializer also does not automatically provide TTLs, encryption for secrets, payload compression, or business schema versioning. Those requirements must be designed explicitly if needed.

## 2. How Do RedisTemplate and StringRedisTemplate Differ?

`RedisTemplate<K, V>` is the general-purpose template offering operation views for multiple Redis structures. It requires serializers for each kind of data component sent to Redis.

`StringRedisTemplate` is a convenient choice for String keys and String data. Its serializers are preconfigured for Strings, making it well-suited for keeping UTF-8 bytes easy to inspect and maintaining clear cross-language contracts.

| Requirement | Starting Choice |
|---|---|
| Plain text values, non-secret tokens, numeric strings | StringRedisTemplate |
| JSON encoded/decoded explicitly by the application | StringRedisTemplate with an ObjectMapper under a clear contract |
| Strongly typed DTO within a single namespace | RedisTemplate with a typed JSON serializer |
| Multiple object types within one template | Only when storage format and type identification are explicitly defined |
| Hashes with String fields and values | StringRedisTemplate with opsForHash |

In the default `RedisTemplate` configuration at the library baseline above, Java native serialization may be used unless configured otherwise. Declaring `RedisTemplate<String, Object>` does not make keys UTF-8 or values JSON automatically.

For framework- or application-created beans, inspect the actual configuration. Never infer the serialization format solely from a variable named `redisTemplate` or from the fact that a bean injected cleanly.

## 3. A Template Has Multiple Serializer Positions

The positions that usually need configuration are:

| Position | Applies To | Example |
|---|---|---|
| Key serializer | Redis key name | `catalog:v1:product:815` |
| Value serializer | Value or element depending on the operation | DTO in String, List/Set element, Sorted Set member |
| Hash key serializer | Field name inside a Hash | `displayName` |
| Hash value serializer | Value of each Hash field | `Keyboard` or a DTO per contract |

Do not set only the value serializer and neglect the key and Hash serializers. A template can end up writing JSON values while keys are still Java native serialized bytes if the key serializer was never changed.

Generic types of Hash operations may also differ from the template's value type. Choose serializers based on the actual data passed to the API, not on method names or an assumption that all fields share one type.

Changing serializers on a template after it has served traffic can leave mixed formats in the same namespace. Configure the template completely before publishing the bean, and keep the contract stable while serving.

## 4. StringRedisTemplate for String and Numeric Data

Example of a simple service:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class LoginAttemptStore {
    private final StringRedisTemplate redis;

    public LoginAttemptStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void remember(String userId, String value) {
        redis.opsForValue().set(
                "login:note:" + userId,
                value,
                Duration.ofMinutes(5));
    }

    public String find(String userId) {
        return redis.opsForValue().get("login:note:" + userId);
    }

    public Long increment(String userId) {
        return redis.opsForValue().increment("login:count:" + userId);
    }
}
```

`increment` executes a Redis server-side increment command; Java does not read the string, add one, and write it back. If the key contains bytes that are not a valid integer representation for the command, Redis returns an error.

Do not call `increment` on a key used to store a JSON object or a Java-serialized `Long`. Calling it a `Long` in Java does not make the stored Redis bytes compatible with arithmetic commands.

The `increment` example does not set a TTL on the counter. If the requirement is a time-bounded counting window, design the expiration step properly; serializers do not add TTLs.

## 5. Semantically Identical Data Can Produce Different Bytes

Suppose you want to store the text `Lan`:

| Encoding | Conceptual Byte Content |
|---|---|
| String UTF-8 | `Lan` |
| JSON String | `"Lan"` with surrounding quotes in the stored data |
| Java native serialization | Binary stream header, type descriptor, and string payload |

For the number 42:

```text
String serializer given string "42" -> bytes 42
JSON serializer given string "42"   -> bytes "42", with JSON quotes
JSON serializer given number 42     -> may be bytes 42 depending on format settings
```

Exact formats also depend on the serializer and type metadata. Not every payload that "looks like JSON" works with `INCR`, and not every JSON serializer produces identical formatting for numbers or polymorphic objects.

Redis Sets compare members byte-for-byte. Two JSON documents with identical semantics but different field ordering or numeric representation are two distinct Set members. If you need stable element identity, consider storing an ID as the member and keeping the body elsewhere rather than relying on every writer emitting identical JSON bytes.

## 6. Configuring a Typed JSON Template

Suppose you need to cache a product snapshot:

```java
import java.time.Instant;

public record ProductSnapshot(
        int schemaVersion,
        String id,
        String displayName,
        long priceMinor,
        String currency,
        Instant updatedAt) {
}
```

`priceMinor` represents currency in the agreed smallest minor unit (such as dong or cents depending on currency). Cross-language contracts must preserve the integer range; do not assume all consumers share Java's exact numeric precision.

If the application lacks the required JSON dependencies, include the JSON starter compatible with Boot's BOM:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-json")
```

Configure a dedicated template for the DTO:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
public class ProductRedisConfiguration {
    @Bean("productRedisTemplate")
    RedisTemplate<String, ProductSnapshot> productRedisTemplate(
            RedisConnectionFactory connectionFactory) {

        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        var json = new Jackson2JsonRedisSerializer<>(
                mapper, ProductSnapshot.class);
        var strings = new StringRedisSerializer();

        RedisTemplate<String, ProductSnapshot> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setKeySerializer(strings);
        template.setValueSerializer(json);
        template.setHashKeySerializer(strings);
        template.setHashValueSerializer(json);
        return template;
    }
}
```

Spring executes the bean's initialization callbacks. If creating templates outside the container, the application must invoke the initialization lifecycle per the API contract.

In this configuration:

- Redis keys and Hash fields use UTF-8 Strings.
- Values use JSON deserialized into `ProductSnapshot`.
- Timestamps follow the configured JSON time representation.
- Hash values also use the DTO serializer; each Hash field, if used, must contain a `ProductSnapshot` under that contract.

Do not use this template to arbitrarily write a Hash whose `priceMinor` is a number and `displayName` is a string and expect the DTO serializer to handle mixed scalar fields. For Hashes storing scalar fields, use a separate template or appropriate mapping mechanism.

Ignoring unknown JSON fields helps with certain additive changes. It does not solve changes to field semantics, removed required fields, type changes, or incompatible payload versions.

## 7. Injecting the Right Template and Managing Schemas

When multiple templates exist, use qualifiers to specify the target bean:

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductSnapshotCache {
    private final RedisTemplate<String, ProductSnapshot> redis;

    public ProductSnapshotCache(
            @Qualifier("productRedisTemplate")
            RedisTemplate<String, ProductSnapshot> redis) {
        this.redis = redis;
    }

    public void put(ProductSnapshot snapshot) {
        if (snapshot.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported schema version");
        }
        redis.opsForValue().set(
                "catalog:v1:product:" + snapshot.id(),
                snapshot,
                Duration.ofMinutes(10));
    }

    public ProductSnapshot get(String id) {
        ProductSnapshot snapshot = redis.opsForValue()
                .get("catalog:v1:product:" + id);
        if (snapshot != null && snapshot.schemaVersion() != 1) {
            throw new IllegalStateException("Unsupported cached schema");
        }
        return snapshot;
    }
}
```

This is a minimal example of namespacing, serialization, and versioning. Production code also needs validation of required fields, consistency between the key ID and payload ID, value bounds, and a policy for unreadable cache entries.

Generic types do not stop another application from writing incompatible bytes to the same key. Redis does not enforce Java template types. Namespace contracts must be respected by every writer.

Do not close the injected connection factory or template at the end of a method. Spring manages those beans' lifecycles; data operations use the framework's connection acquisition and release mechanisms.

## 8. Storing JSON Manually via StringRedisTemplate

Another option is keeping JSON handling outside the template:

```java
String json = objectMapper.writeValueAsString(snapshot);
stringRedisTemplate.opsForValue().set(
        key, json, Duration.ofMinutes(10));

String stored = stringRedisTemplate.opsForValue().get(key);
ProductSnapshot value = stored == null
        ? null
        : objectMapper.readValue(stored, ProductSnapshot.class);
```

JSON exceptions must be handled per the application contract. This approach writes plain JSON bytes and makes it straightforward to share the exact format with services in other languages.

A typed JSON template saves callers from repeating encode/decode boilerplate; a String template with manual JSON makes the serialization boundary explicit. Both can work well as long as a consistent contract is kept.

Avoid double-serializing JSON. If you already have the string `{"id":"815"}` and pass it through a JSON serializer configured for Strings, the stored data can become a quoted, escaped JSON String rather than the JSON object readers expect.

## 9. Typed JSON and Generic JSON Have Different Contracts

A serializer configured for `ProductSnapshot.class` knows the target type up front. It works well for namespaces containing one stable DTO type.

A generic JSON serializer must either determine the runtime type or accept generic structures like `Map`/`List`. Depending on configuration, it may embed type metadata such as the Java class name. That is convenient for some Java-only systems, but couples stored data to package structures, class names, and type-allowlist policies.

Trade-offs to evaluate:

| Approach | Advantages | Constraints |
|---|---|---|
| Typed DTO JSON | Reader knows the exact type, clean contract | Each namespace or template needs a matching target type |
| Schema-clear JSON Map/List | Easy cross-language compatibility | Requires controlled validation and conversion to domain types |
| JSON with Java type metadata | Supports certain polymorphic objects | Coupled to Java types and security configuration |
| Java native serialization | Convenient in some legacy Java systems | Hard to inspect, poor cross-language support, fragile across class changes |

Do not enable broad polymorphic deserialization for arbitrary classes just to fix a casting error. Redis data can be written by tools, other services, or over-privileged accounts; allowed type policies are part of your trust boundary.

Similarly, Java native deserialization is unsuitable for untrusted data without proper safeguards. Running Redis inside a private network does not automatically prove every payload is trustworthy.

## 10. Hashes Do Not Automatically Flatten DTOs

Example using `StringRedisTemplate`:

```java
var hashes = stringRedisTemplate.<String, String>opsForHash();
hashes.put("product:815", "displayName", "Keyboard");
hashes.put("product:815", "currency", "VND");
String name = hashes.get("product:815", "displayName");
```

This creates a Redis Hash with String fields and values. Individual fields can be updated without rewriting the entire JSON object.

Conversely:

```text
SET product:815 <entire JSON>
```

creates a Redis String. Calling `HGET` on that key returns a wrong-type error; changing the serializer does not convert the existing key's Redis data type.

If you want to map DTOs to Hashes, define an explicit mapping contract: field names, numeric and timestamp representations, nested objects, and collections. Spring Data Redis mapping mechanisms and repositories have their own rules; do not equate them with swapping the value serializer on a `RedisTemplate`.

Hash operations also do not automatically apply per-field TTLs across all deployment models. Rely on the actual server features and APIs in use rather than generalizing from String key TTL examples.

## 11. Nulls, Cache Misses, and Corrupted Data

Distinguish these separate states:

| State | Meaning |
|---|---|
| Key does not exist | Could be a cache miss or expired data |
| Empty string | A value exists whose content is empty |
| JSON `null` | A serialized representation, not equivalent to a missing key |
| Undecodable payload | Bytes violate the serializer contract |
| Connection or permission error | Unable to read data for the requested operation |

Do not treat every deserialization or Redis access exception as a cache miss without metrics and an explicit policy. Doing so hides broken format rollouts or widespread outages.

For a cache backed by an authoritative source of truth, you might record the error, evict the invalid entry where permitted, and reload. Where Redis is the primary data store, deleting unreadable entries can destroy recoverable data.

Do not call `opsForValue().set(key, null)` as an ad-hoc negative caching convention. Use an explicit envelope with `FOUND` or `NOT_FOUND` status and a defined TTL. If Spring Cache uses a null marker, that is a contract of the cache manager and its serializer—not a behavior shared across all templates.

## 12. Other Integrations Have Their Own Serializers

Configuring one `RedisTemplate` does not change the serialization format for every Spring component using Redis.

| Component | What to Verify |
|---|---|
| RedisCacheManager and Spring Cache | Manager's serialization pairs and cache configurations |
| Redis repositories | Separate mapping, keyspace, indexes, and metadata |
| Pub/Sub | Publisher and message listener serializers |
| Streams | How keys, fields, values, and objects are mapped |
| Lua or pipelining via template | Argument, key, and result serializers per API overload |

For instance, configuring a JSON template does not automatically make `@Cacheable` use that serializer. The cache manager may continue using a different format and namespace.

With Lua, an argument representing a count or expiration may not match a DTO serializer. Check how the script API encodes arguments and decodes results, or specify explicit serializers via the appropriate overload.

When multiple integrations touch the same key, align on the actual byte format and Redis data type. Sharing the informal name "product cache" in Java does not prove compatibility.

## 13. Changing a Serializer Is a Data Contract Change

Changing the value serializer in configuration does not transform bytes already stored in Redis. A new JSON reader cannot read legacy Java-serialized payloads. Changing the key serializer can also cause the application to compute different physical keys from identical strings in source code.

A safe cache migration strategy typically introduces a new namespace:

```text
catalog:v1:product:815
catalog:v2:product:815
```

A typical workflow:

1. Define the `v2` schema, serializer, and expected byte/payload examples.
2. Deploy readers/writers suited to the transition phase.
3. For caches, repopulate `v2` from the source of truth or decode `v1` using the known old serializer and convert.
4. Monitor decode error rates, cache misses, payload sizes, and TTLs.
5. Decommission and clean up `v1` after the agreed window.

If dual-read is necessary, the reader must know the exact legacy format. Never try an arbitrary list of deserializers against the same bytes and accept whichever one happens to return an object.

When migrating data with TTLs, respect `PTTL` semantics: missing key, key without TTL, and remaining TTL are three distinct states. Do not blindly convert negative numbers into expiration `Duration`s. Read-then-write also races with concurrent updates and elapsing time; critical data may need version checks or atomic operations.

Where Redis serves as a primary source of truth, migration and reconciliation require deeper planning than clearing a cache. Never switch serializers while wiping a namespace unless a recovery source exists.

## 14. Diagnosing Actual Bytes and Data Types

On an authorized example key:

```redis
TYPE catalog:v1:product:815
PTTL catalog:v1:product:815
GET catalog:v1:product:815
```

If it is a Hash:

```redis
HGETALL product:815
```

`TYPE` identifies which Redis commands apply, not the Java class. Valid JSON syntax likewise does not prove compliance with the business schema.

Common diagnostic indicators:

| Symptom | Likely Cause to Inspect |
|---|---|
| Keys appear with binary headers | Java native key serializer instead of String |
| Java reads the key, but CLI `GET` misses it | Different key bytes, database, or namespace than assumed |
| JSON contains heavy escaping and outer quotes | A JSON string was serialized a second time |
| `LinkedHashMap` cannot cast to DTO | Reader used a generic type or lacked expected type metadata |
| `InvalidClassException` | Incompatible Java native serialization |
| Parse error or unknown type metadata | Writer and reader disagree on the JSON contract |
| `WRONGTYPE` | Command does not match the key's Redis data type |
| `INCR` reports value is not an integer | Stored value bytes are not a valid Redis integer representation |

Do not log full payloads containing sensitive data while diagnosing. Instead, log the schema version, byte size, serializer name, key namespace, and a sanitized error code. When inspecting raw bytes, stay within authorized keys and avoid scanning the entire Redis instance.

## 15. Verifying the Serializer Contract

Round-tripping with the same serializer is necessary but insufficient. A new writer and new reader can agree on a new format while still failing on existing stored data.

Cases worth testing:

1. Keys encode to the exact bytes required by naming conventions and hash tags.
2. Valid DTOs round-trip with all required fields preserved.
3. Timestamps and numbers serialize according to the cross-language contract.
4. Sample payloads from previous versions still decode under the compatibility strategy.
5. New fields, missing fields, and unsupported schema versions yield defined behavior.
6. JSON strings and JSON objects are neither confused nor double-serialized.
7. Hash fields and values use the serializers assigned to those positions.
8. Corrupted data, wrong Redis types, and connection errors are classified separately.
9. Cache managers, templates, and non-Java consumers remain compatible when sharing data.
10. Switching namespaces or serializers neither loses TTLs nor misapplies old payloads.

Serializers are part of Redis data design, not mere object conversion utilities. By choosing templates scoped to each task, configuring every byte position explicitly, and planning schema changes deliberately, a Spring application keeps its Redis data observable, compatible, and predictable across deployments.
