# Reading and Writing Objects via Hash or Serialized Values

A Java application wants to cache customer information in Redis. The Java object has properties **customerId**, **displayName**, **loyaltyPoints**, and **updatedAt**. There are at least two common storage approaches: putting each property into fields of a **Redis Hash**, or serializing the entire object to **JSON** and writing it to a **Redis String**. Both can be read back, yet they differ substantially in per-field updates, payload transfer cost, schema versioning, TTL behavior, and safety under concurrent writes.

For example, when a user only changes their display name, a Hash approach can use **HSET** to update just the **display_name** field; a JSON approach typically has to read, deserialize into an object, modify it, and rewrite the entire JSON. If two workers read the old JSON concurrently and write different changes, one update can be lost. Conversely, if a Hash ends up missing fields or services use mismatched serializers, the Java object can also be reconstructed incorrectly.

This lesson belongs to the **Java and Redis** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, covering how Java accesses NoSQL document, key-value, wide-column, and graph models across MongoDB, Redis, Cassandra, and Neo4j. The focus here is Redis: modeling an object under a key, using Spring Data Redis, weighing serialization trade-offs, and understanding cache guarantees compared to a durable data source.

After this lesson, you will be able to:

- Distinguish **Redis Hash**, **Redis String containing JSON**, Java types, and the serializers used to convert between them.
- Read and write Hashes via **StringRedisTemplate** and **HashOperations**, updating multiple fields or a single field.
- Read and write serialized objects using Jackson and configure **RedisTemplate** with explicit value serializers.
- Handle nulls, enums, integers, timestamps, schema versions, and legacy payloads deliberately.
- Understand key-bound TTLs, the gap between writing and setting TTL, and using single commands or Lua scripts when needed.
- Prevent lost updates, overwriting newer data, **WRONGTYPE**, unsafe deserialization, and non-idempotent write retries.
- Write contract/integration tests verifying **actual byte representations** inside Redis rather than only testing Java mocks.

## 1. Redis Stores Keys and Values, Not Java Classes

Redis provides data types such as **String**, **Hash**, **List**, **Set**, **Sorted Set**, and **Stream**. These are not Java objects. To store **CustomerCacheValue**, the application must pick a Redis representation and define the **Java → Redis → Java** transformation.

~~~mermaid
flowchart LR
    A["CustomerCacheValue in Java"] --> B{"Choose representation"}
    B --> H["Redis Hash: multiple fields"]
    B --> J["Serialized JSON / bytes"]
    H --> RH["HSET, HGET, HMGET, HGETALL"]
    J --> RS["SET, GET"]
    RH --> D["Reconstruct Java object"]
    RS --> D
~~~

Given the same object:

~~~java
import java.time.Instant;

public record CustomerCacheValue(
    int schemaVersion,
    String tenantId,
    String customerId,
    String displayName,
    long loyaltyPoints,
    Instant updatedAt
) {}
~~~

Suppose the data is:

~~~text
schemaVersion = 2
tenantId      = org-42
customerId    = customer-100
displayName   = Mai Tran
loyaltyPoints = 150
updatedAt     = 2026-11-29T09:00:00Z
~~~

Two possible representations look like:

~~~text
Redis key = lp:prod:customers:v2:tenant:<t>:customer:<id>

Option A - Hash:
  HGETALL <key>
    schema_version -> "2"
    tenant_id      -> "org-42"
    customer_id    -> "customer-100"
    display_name   -> "Mai Tran"
    loyalty_points -> "150"
    updated_at     -> "2026-11-29T09:00:00Z"

Option B - String:
  GET <key>
    {"schemaVersion":2,"tenantId":"org-42",
     "customerId":"customer-100","displayName":"Mai Tran",
     "loyaltyPoints":150,"updatedAt":"2026-11-29T09:00:00Z"}
~~~

**<t>** and **<id>** are identifier tokens encoded per the system's key convention, not literal characters sent to Redis. Even though the data looks similar, the **Redis TYPE** of the key in Option A is **hash**, and in Option B is **string**. You cannot run **HGETALL** on a String or **GET** on a Hash.

### Initial Selection Rules

| Question | Hash Often Fits Better | Serialized String Often Fits Better |
| --- | --- | --- |
| Need to update a few attributes frequently? | Yes, HSET/HINCRBY per field | Requires read-modify-write or another update mechanism |
| Nested structures, arrays, complex objects? | Must flatten or embed JSON in fields | JSON expresses nesting naturally |
| Need to read just a couple of attributes? | HGET/HMGET | GET entire payload; parse/extract fields |
| Need a consistent single-write object snapshot? | Multi-field HSET writes multiple fields in one command | SET entire JSON in one command |
| Need cross-tool/cross-language exchange? | Yes, if field names and value encodings are agreed | Yes, if using standard JSON/schema |
| Need multiple attributes sharing one TTL? | Key-level TTL | Key-level TTL |
| Want easy per-field evolution/migration? | Can be easier, though old fields must be handled | Usually requires versioning and codecs/backfills |
| Small object, always read in full? | Can be used | Often simpler |

**Neither option is universally faster.** Performance depends on field count, value size, serializer choice, round trips, update frequency, and load. Measure instead of deciding based purely on syntax.

## 2. Design Keys, Tenants, and Access Control Before Designing Values

Both Hashes and JSON live under a **Redis key**. Before writing an object, decide the key's **environment, service, tenant, resource type, and version**.

~~~text
lp:prod:customers:v2:tenant:<encodedTenantId>:customer:<encodedCustomerId>
~~~

In the Java examples below, assume a factory validates and encodes IDs:

~~~java
public interface CustomerRedisKeys {
    String customer(String tenantId, String customerId);
}
~~~

**CustomerRedisKeys** is an illustrative interface. A production implementation must read a fixed prefix from configuration, encode dynamic segments unambiguously, enforce length limits, and reject user-injected delimiters or hash tags. Never use emails, phone numbers, or secret tokens as Redis keys.

**TenantId must originate from an authenticated/authorized context.** Simply prefixing a Redis key with **tenant:org-42** does not stop a client with GET privileges from reading that key. Redis ACLs/network isolation and application-layer authorization are still required.

A **key uses strictly one Redis type** per schema version. If v1 stores a JSON String and v2 stores a Hash, change the prefix/version or execute a controlled migration. If two writers call GET and HSET on the same key, **WRONGTYPE** errors occur.

## 3. Redis Hash: One Key Containing Multiple Field/Value Pairs

A Hash is a field → value map managed by Redis. Common commands:

| Redis command | Meaning | Things to Watch |
| --- | --- | --- |
| **HSET key field value** | Write one field or multiple field/value pairs | Single command with atomic semantics in Redis |
| **HGET key field** | Read one field | Returns nil if field or key does not exist |
| **HMGET key f1 f2** | Read multiple specified fields | Returns nil individually for missing fields |
| **HGETALL key** | Fetch all fields and values | Cost scales with field count and Hash size |
| **HDEL key field** | Delete field | Does not delete the key if other fields remain |
| **HEXISTS key field** | Check field existence | Result at execution time; does not lock other writers |
| **HLEN key** | Number of fields | Not the count of Java objects |
| **HINCRBY key field n** | Increment integer inside a field | Avoids read-modify-write for an integer counter |
| **HSCAN key cursor** | Cursor-based field traversal | COUNT is a hint; may yield duplicates / non-snapshot |

Example commands:

~~~text
HSET customer:100 schema_version 2 tenant_id org-42 customer_id customer-100 display_name "Mai Tran" loyalty_points 150
HGET customer:100 display_name
HMGET customer:100 display_name loyalty_points
HINCRBY customer:100 loyalty_points 5
HGETALL customer:100
~~~

**A multi-pair HSET** executes as one command, preventing other clients from seeing partially updated intermediate states across individual HSETs. However, updating three fields together can still overwrite newer data if concurrency/versioning is unchecked.

### 3.1. Field Data Types Must Be Defined in the Adapter

Redis Hashes do not store Java types like **Instant** or **long** with Java metadata. With **StringRedisTemplate**, we typically encode:

- **schema_version**: integer string per contract, e.g. **"2"**.
- **loyalty_points**: base-10 integer string; never use Double for exact counts or budgets.
- **updated_at**: ISO-8601 UTC such as **2026-11-29T09:00:00Z**.
- **display_name**: UTF-8 String per serializer.
- **null**: define explicitly as absent field, empty string, sentinel, or invalid. Never silently treat **"null"** as Java null.

During parsing, **NumberFormatException**, timestamp parse errors, and missing fields are data/contract errors—not reasons to infinitely retry Redis connections.

## 4. Java: Writing a Hash via StringRedisTemplate

**StringRedisTemplate** is designed by Spring Data Redis to handle keys, values, and hash fields as strings with matching serializers. At the application layer, inject a Spring-configured shared template; never open a separate **RedisConnection** per attribute.

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.data.redis.core.HashOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisCustomerHashStore {
    private static final Duration CACHE_TTL =
        Duration.ofMinutes(15);

    private final StringRedisTemplate redis;
    private final CustomerRedisKeys keys;

    public RedisCustomerHashStore(
            StringRedisTemplate redis, CustomerRedisKeys keys) {
        this.redis = Objects.requireNonNull(redis);
        this.keys = Objects.requireNonNull(keys);
    }

    public void put(CustomerCacheValue customer) {
        Objects.requireNonNull(customer);
        if (customer.schemaVersion() != 2) {
            throw new IllegalArgumentException("Unsupported schema");
        }

        String key = keys.customer(
            customer.tenantId(), customer.customerId());

        Map<String, String> fields = Map.of(
            "schema_version", "2",
            "tenant_id", customer.tenantId(),
            "customer_id", customer.customerId(),
            "display_name", customer.displayName(),
            "loyalty_points",
                Long.toString(customer.loyaltyPoints()),
            "updated_at", customer.updatedAt().toString()
        );

        HashOperations<String, String, String> hashes =
            redis.opsForHash();
        hashes.putAll(key, fields);
        redis.expire(key, CACHE_TTL);
    }
}
~~~

In this example, **HashOperations.putAll** writes multiple fields in one Redis call, and **expire** sets the TTL on the **key**. However, these two Java calls **do not form a transaction**: if HSET succeeds and the client crashes before EXPIRE, the key remains without a TTL. This gap must be fixed when policy mandates every cache entry expires.

**Map.of(...)** disallows null keys or values. Validate inputs before writing: tenantId, customerId, displayName, and updatedAt non-null; loyaltyPoints within business bounds. Never catch NullPointerException thrown by Map.of and reclassify it as a network error.

Furthermore, **putAll does not remove old fields** already present in the Hash. If v1 wrote **legacy_name** and v2 dropped that field, calling putAll for v2 leaves legacy_name behind. To replace an entire object under a schema cleanly, use a cleanup/versioning strategy or an atomic replacement operation.

## 5. Java: Reading a Hash and Validating Reconstructed Objects

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Map;
import java.util.Optional;

import org.springframework.data.redis.core.HashOperations;

public Optional<CustomerCacheValue> get(
        String tenantId, String customerId) {

    String key = keys.customer(tenantId, customerId);
    HashOperations<String, String, String> hashes =
        redis.opsForHash();
    Map<String, String> fields = hashes.entries(key);

    if (fields == null || fields.isEmpty()) {
        return Optional.empty(); // Key does not exist or expired.
    }

    try {
        if (!"2".equals(fields.get("schema_version"))) {
            throw new IllegalArgumentException(
                "Unsupported Hash version");
        }

        String storedTenant =
            require(fields, "tenant_id");
        String storedCustomer =
            require(fields, "customer_id");

        if (!storedTenant.equals(tenantId)
                || !storedCustomer.equals(customerId)) {
            throw new IllegalStateException(
                "Key and payload identity mismatch");
        }

        return Optional.of(new CustomerCacheValue(
            2,
            storedTenant,
            storedCustomer,
            require(fields, "display_name"),
            Long.parseLong(require(fields, "loyalty_points")),
            Instant.parse(require(fields, "updated_at"))
        ));
    } catch (NumberFormatException
            | DateTimeParseException failure) {
        throw new IllegalStateException(
            "Hash contains malformed field type", failure);
    }
}

private static String require(
        Map<String, String> data, String field) {
    String value = data.get(field);
    if (value == null) {
        throw new IllegalStateException(
            "Missing required field: " + field);
    }
    return value;
}
~~~

These are **two illustrative methods placed inside RedisCustomerHashStore** from the previous section; **redis/keys** fields are defined in that class. Do not copy these two methods outside the class expecting standalone compilation.

**Distinguish cache miss from corrupted data:** An empty Hash usually indicates the key is absent; a Hash with invalid schema/types is a data-contract failure needing metrics and controlled fallback. Never silently return Optional.empty for all parse errors, as that hides serializer bugs or misbehaving writers.

When only the customer's name is needed, avoid fetching the entire Hash:

~~~java
String key = keys.customer("org-42", "customer-100");
String name = redis.<String, String>opsForHash()
    .get(key, "display_name");
~~~

When a few fields are needed, use **multiGet**:

~~~java
import java.util.List;
import org.springframework.data.redis.core.HashOperations;

HashOperations<String, String, String> hashes =
    redis.opsForHash();
List<String> values = hashes.multiGet(
    key, List.of("display_name", "loyalty_points"));
// Check elements for null if a field does not exist.
~~~

**HGET/HMGET** saves payload bandwidth when Hashes are large and callers only need a subset of fields. **HGETALL** scales in cost with field count, so avoid it on giant Hashes or APIs needing just a few properties.

## 6. TTL: Redis Hashes Expire by Key, Not Just by Java Object

Normally Redis **EXPIRE** applies to the **entire key**, whether it holds a String or a Hash:

~~~text
HSET customer:100 name "Mai Tran" points 150
EXPIRE customer:100 900
TTL customer:100
HSET customer:100 name "Mai Nguyen"
TTL customer:100
~~~

**HSET** updating a field on an existing key typically **preserves the key's TTL** without extending it. If business rules want sliding expiry, explicitly refresh the TTL per policy. Conversely, **SET** replacing an entire String resets TTL handling unless EX/PX or KEEPTTL is passed.

Newer Redis versions introduce **hash field expiration** (such as HEXPIRE/HPEXPIRE in supported releases), yet you cannot assume every Redis cluster or Spring Data Redis client exposes APIs for it. In portable designs, treat **key TTL** as the fundamental lifecycle unit and verify version support if per-field TTL is needed.

### 6.1. Avoiding the Gap Between HSET and EXPIRE

For caches requiring mandatory TTLs, running two independent commands:

~~~text
HSET key f1 v1 f2 v2
-- application crashes here --
EXPIRE key 900
~~~

can leave a non-expiring key. Available options:

- Use a **Lua script / Redis Function** to run HSET and EXPIRE in a single server-side execution.
- Use **MULTI/EXEC** for suitable commands while remembering Redis does not roll back earlier successful commands if a later command errors at runtime.
- Establish cleanup/reconciliation policies detecting keys missing TTLs; never treat cleanup as a substitute for proper writes.

Java example with Spring Data Redis executing an **HSET + EXPIRE** script on a single key:

~~~java
import java.time.Duration;
import java.util.List;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class AtomicHashWriter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> writeScript;

    public AtomicHashWriter(StringRedisTemplate redis) {
        this.redis = redis;
        this.writeScript = new DefaultRedisScript<>();
        this.writeScript.setResultType(Long.class);
        this.writeScript.setScriptText("""
            redis.call('HSET', KEYS[1],
                'schema_version', ARGV[1],
                'tenant_id', ARGV[2],
                'customer_id', ARGV[3],
                'display_name', ARGV[4],
                'loyalty_points', ARGV[5],
                'updated_at', ARGV[6])
            redis.call('EXPIRE', KEYS[1], tonumber(ARGV[7]))
            return 1
            """);
    }

    public void put(
            String key, CustomerCacheValue customer,
            Duration ttl) {
        if (ttl == null || ttl.getSeconds() < 1
                || ttl.compareTo(Duration.ofDays(1)) > 0) {
            throw new IllegalArgumentException("Invalid TTL");
        }

        Long result = redis.execute(
            writeScript,
            List.of(key),
            Integer.toString(customer.schemaVersion()),
            customer.tenantId(),
            customer.customerId(),
            customer.displayName(),
            Long.toString(customer.loyaltyPoints()),
            customer.updatedAt().toString(),
            Long.toString(ttl.getSeconds())
        );
        if (!Long.valueOf(1).equals(result)) {
            throw new IllegalStateException(
                "Redis script did not confirm success");
        }
    }
}
~~~

The script executes operations on one key as a unit free from interleaved commands from other clients. It helps keep **HSET and EXPIRE together** once arguments are valid. However, **Redis Lua does not offer SQL-style rollback if a command in the script fails after a prior command already ran**. Production must validate data/key state prior to mutation and manage Redis types, ACL permissions, timeouts, script size, and error handling. Note this script **does not check versions** or stop an older writer from overwriting newer data, so it does not solve concurrency races.

In Redis Cluster, multi-key scripts must obey hash-slot constraints. Because this example touches **one key**, CROSSSLOT between multiple keys does not arise as long as the key routes properly within the cluster.

## 7. Serialized Values: Storing the Whole Object as a JSON String

The second approach converts the Java object to JSON and calls **SET**. Applications can use:

- **StringRedisTemplate** with explicit JSON encode/decode via **ObjectMapper**.
- **RedisTemplate<K,V>** with an explicitly configured value serializer.
- A custom codec such as CBOR, MessagePack, or Protobuf if the team manages schemas and compatibility appropriately.

This lesson focuses on JSON because it is inspectable via tools, friendly to polyglot services, and decoupled from internal Java class details.

Command example:

~~~text
SET customer:100 '{"schemaVersion":2,"tenantId":"org-42","customerId":"customer-100","displayName":"Mai Tran","loyaltyPoints":150,"updatedAt":"2026-11-29T09:00:00Z"}' EX 900
GET customer:100
TYPE customer:100
TTL customer:100
~~~

A single **SET ... EX 900** writes JSON and TTL together, eliminating the gap between **SET** and **EXPIRE**. For a Redis String, **SET** atomically replaces the entire value of the key; no other client ever observes half-written JSON. Yet this **does not prevent lost updates** if two requests concurrently read old data and SET different new values.

### Comparing Update Scenarios

~~~text
Hash:
  HSET customer:100 display_name "Mai Nguyen"
  -> only the display_name field changes.

JSON String:
  GET customer:100
  -> deserialize object
  -> change displayName in Java object
  -> serialize entire object
  -> SET customer:100 new-json EX 900
  -> rewrites entire payload, potentially overwriting concurrent edits.
~~~

Hashes do not automatically create business-level consistency across multiple fields; if two fields must update conditionally together, perform an atomic/conditional update. Nor is JSON inherently wrong: if the object is small, the entire payload is always replaced together, and a cohesive snapshot is needed, JSON can be simpler.

## 8. Java: JSON Codec Using Jackson ObjectMapper

A safe, controllable pattern serializes **one explicitly specified Java type**, rather than enabling arbitrary polymorphic deserialization driven by class names embedded in Redis data.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class CustomerJsonCodec {
    private final ObjectMapper mapper;

    public CustomerJsonCodec() {
        this.mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }

    public String encode(CustomerCacheValue value)
            throws JsonProcessingException {
        if (value == null || value.schemaVersion() != 2) {
            throw new IllegalArgumentException(
                "Cannot serialize this schema");
        }
        return mapper.writeValueAsString(value);
    }

    public CustomerCacheValue decode(String json)
            throws JsonProcessingException {
        CustomerCacheValue value =
            mapper.readValue(json, CustomerCacheValue.class);
        if (value == null || value.schemaVersion() != 2) {
            throw new IllegalArgumentException(
                "Unsupported JSON schema");
        }
        return value;
    }
}
~~~

**JavaTimeModule** handles **Instant** according to Jackson's configured behavior. Depending on dependency versions, Spring Boot's ObjectMapper configures modules automatically, yet **never guess**: write round-trip tests. In Spring Boot, inject the shared configured ObjectMapper instead of creating divergent instances with conflicting timestamp rules.

**Never enable unrestricted Jackson default typing on untrusted data.** JSON containing arbitrary class metadata, or Java native serialization from tampered sources, creates deserialization security risks. Prefer explicit target types and service-controlled JSON schemas/validators.

## 9. Java: Storing and Reading JSON with StringRedisTemplate

~~~java
import java.time.Duration;
import java.util.Optional;

import com.fasterxml.jackson.core.JsonProcessingException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisCustomerJsonStore {
    private static final Duration CACHE_TTL =
        Duration.ofMinutes(15);

    private final StringRedisTemplate redis;
    private final CustomerRedisKeys keys;
    private final CustomerJsonCodec codec;

    public RedisCustomerJsonStore(
            StringRedisTemplate redis,
            CustomerRedisKeys keys,
            CustomerJsonCodec codec) {
        this.redis = redis;
        this.keys = keys;
        this.codec = codec;
    }

    public void put(CustomerCacheValue customer)
            throws JsonProcessingException {
        String key = keys.customer(
            customer.tenantId(), customer.customerId());
        String json = codec.encode(customer);

        // Single SET with TTL, no split HSET/EXPIRE.
        redis.opsForValue().set(key, json, CACHE_TTL);
    }

    public Optional<CustomerCacheValue> get(
            String tenantId, String customerId)
            throws JsonProcessingException {

        String key = keys.customer(tenantId, customerId);
        String json = redis.opsForValue().get(key);
        if (json == null) {
            return Optional.empty();
        }

        CustomerCacheValue value = codec.decode(json);
        if (!tenantId.equals(value.tenantId())
                || !customerId.equals(value.customerId())) {
            throw new IllegalStateException(
                "JSON contains mismatched tenantId/customerId");
        }
        return Optional.of(value);
    }
}
~~~

Advantages of this pattern:

- Clean **GET/SET**; Redis does not need to know Java fields inside the JSON.
- **SET with Duration** applies TTL atomically alongside the write.
- Checks schemaVersion and tenantId/customerId so JSON placed under the wrong key is rejected.
- Inspectable as readable JSON via Redis CLI or administrative tools.

And limitations:

- Updating a single field requires encoding and rewriting the **entire JSON**, unless deploying RedisJSON or another dedicated update mechanism.
- For large objects, every write incurs full serialization, network bandwidth, and string/byte allocation overhead.
- When schemas change, older decoders may fail on new fields/enums. Versioning and migrations are required.
- **JsonProcessingException** is a mapping/payload failure, which should never become a “cache miss” or trigger infinite network retries.
- When Redis is not the authoritative store, cache misses or corruption can fall back to the authoritative source under rate limits and metrics; never return another tenant's data simply because the codec parsed it.

## 10. RedisTemplate: Key, Value, HashKey, and HashValue Serializers Are Independent

Spring Data Redis allows configuring **RedisTemplate<K,V>** with distinct serializers. Four components must be distinguished:

| Component | What It Actually Serializes | Example Choice |
| --- | --- | --- |
| **keySerializer** | Redis key name | StringRedisSerializer |
| **valueSerializer** | Value of Redis String and matching value APIs | Typed JSON serializer |
| **hashKeySerializer** | Field name in Redis Hash | StringRedisSerializer |
| **hashValueSerializer** | Field value in Redis Hash | StringRedisSerializer, JSON serializer, or schema serializer |

**Changing valueSerializer does not automatically change hashValueSerializer.** If a service only configures key and value serializers and then invokes HashOperations, hash field data may be encoded using a default or unexpected serializer. Symptoms include HGETALL returning unreadable binary bytes or a service reading fields via StringRedisTemplate failing to find field names.

### 10.1. A Type-Specific RedisSerializer

Instead of serializing objects via Java native binary, define a JSON serializer typed specifically to **CustomerCacheValue**:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.data.redis.serializer.SerializationException;

public final class CustomerJsonRedisSerializer
        implements RedisSerializer<CustomerCacheValue> {

    private final ObjectMapper mapper;

    public CustomerJsonRedisSerializer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public byte[] serialize(CustomerCacheValue value)
            throws SerializationException {
        if (value == null) {
            return null;
        }
        if (value.schemaVersion() != 2) {
            throw new SerializationException(
                "Only schemaVersion=2 is supported");
        }
        try {
            return mapper.writeValueAsBytes(value);
        } catch (JsonProcessingException failure) {
            throw new SerializationException(
                "Unable to serialize CustomerCacheValue", failure);
        }
    }

    @Override
    public CustomerCacheValue deserialize(byte[] data)
            throws SerializationException {
        if (data == null) {
            return null;
        }
        try {
            CustomerCacheValue value =
                mapper.readValue(data, CustomerCacheValue.class);
            if (value == null || value.schemaVersion() != 2) {
                throw new SerializationException(
                    "Unsupported JSON schema");
            }
            return value;
        } catch (JsonProcessingException failure) {
            throw new SerializationException(
                "Invalid Redis JSON", failure);
        }
    }
}
~~~

Here `mapper` is configured for **Java records and Instant**. Production code should enforce null contracts, payload size limits, missing-field checks, legacy payload handling, and domain-appropriate exception handling. The code avoids deserializing into **Object.class** with arbitrary type names from payloads.

### 10.2. Configuring the Template with Explicit Serializers

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class CustomerRedisConfig {

    @Bean("customerValueRedisTemplate")
    public RedisTemplate<String, CustomerCacheValue>
            customerValueRedisTemplate(
                RedisConnectionFactory factory,
                ObjectMapper mapper) {

        RedisTemplate<String, CustomerCacheValue> template =
            new RedisTemplate<>();

        template.setConnectionFactory(factory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(
            new CustomerJsonRedisSerializer(mapper));
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setHashValueSerializer(new StringRedisSerializer());
        template.afterPropertiesSet();
        return template;
    }
}
~~~

With **RedisTemplate<String, CustomerCacheValue>**, **opsForValue().set(key, customer, ttl)** uses the designated valueSerializer. In this config, hash values remain **StringRedisSerializer**, meaning any **HashOperations** on this template must pass String-compatible field values rather than expecting automatic serialization of **CustomerCacheValue** into individual fields.

Consumer example:

~~~java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.RedisTemplate;

public final class TypedCustomerCache {
    private final RedisTemplate<String, CustomerCacheValue> redis;

    public TypedCustomerCache(
            @Qualifier("customerValueRedisTemplate")
            RedisTemplate<String, CustomerCacheValue> redis) {
        this.redis = redis;
    }

    public void put(String key, CustomerCacheValue value) {
        redis.opsForValue().set(
            key, value, Duration.ofMinutes(15));
    }

    public CustomerCacheValue find(String key) {
        return redis.opsForValue().get(key);
    }
}
~~~

**Avoid relying on default serializers** when multiple services or libraries share Redis. In particular, **JdkSerializationRedisSerializer** produces class-coupled formats and carries security risks when deserializing untrusted data; never use Java native serialization as a cross-service exchange format. If a project uses a default RedisTemplate, inspect all configured serializers before rollout.

## 11. Why Might Two Services Using RedisTemplate Still Fail to Read Each Other's Data?

Consider two services:

~~~text
Service A:
  keySerializer       = StringRedisSerializer
  valueSerializer     = JSON UTF-8
  hashKeySerializer   = StringRedisSerializer
  hashValueSerializer = StringRedisSerializer

Service B:
  keySerializer       = JDK binary
  valueSerializer     = JDK binary
  hashKeySerializer   = JDK binary
  hashValueSerializer = JDK binary
~~~

Although both use the logical Java key **customer:100**, the actual key names in Redis are two different byte arrays. Nor can Service B decode JSON written by Service A. Because Redis operates on bytes, compatibility requires matching the **wire format**, not just Java interface names.

Common failures:

- **GET** returns null because keys were serialized to different bytes.
- **WRONGTYPE** when expecting a String while the key is actually a Hash.
- **SerializationException** when JSON is decoded by a JDK serializer or vice versa.
- **ClassNotFoundException** / class incompatibility in JDK-serialized payloads after package refactoring.
- **Instant** interpreted differently due to missing JavaTimeModule or differing timestamp configs.
- Differing field names caused by Jackson naming policies or Redis Hash mappers.
- One service writes the literal String **"null"**, while another treats it as an absent key.

To verify, inspect **TYPE**, **TTL**, **HGETALL**, **GET**, and raw bytes in a test environment using Redis CLI or a native client. Never conclude the cache is empty just because a differently configured RedisTemplate returns null.

## 12. Concurrent Updates: Both Hash and JSON Need Contracts

Suppose a customer has **loyaltyPoints = 150**. Two workers simultaneously add 10 points:

~~~text
Worker A: GET -> points = 150
Worker B: GET -> points = 150
Worker A: SET JSON points = 160
Worker B: SET JSON points = 160
Result is 160, though it should be 170 after two point-adding transactions.
~~~

If stored as a Hash using **HINCRBY**, both increments on the same field are applied atomically per command on the server:

~~~java
String key = keys.customer("org-42", "customer-100");
Long newTotal = redis.<String, String>opsForHash()
    .increment(key, "loyalty_points", 10L);
~~~

**Warning:** This code assumes the key already exists with type **Hash**, the field holds a valid integer, and business logic permits incrementing. If the key expired or never existed, **HINCRBY** creates a new key/field—leaving a partial “customer object” missing schema, tenant, and metadata. If incrementing is only allowed on an existing object, use Lua or conditional logic.

Furthermore, **HINCRBY is not idempotent**. If Redis increments and the response drops, a blind client retry adds points twice. Use an operationId/deduplication mechanism in a datastore with appropriate guarantees for critical business effects.

### 12.1. Version Field and Optimistic Updates for Hashes

For version-guarded state updates, a script can verify the version and update multiple fields before returning:

~~~lua
-- KEYS[1] is a customer's Redis Hash.
-- ARGV[1] = current expected version
-- ARGV[2] = new display_name
-- ARGV[3] = next version
local current = redis.call('HGET', KEYS[1], 'version')
if not current then
  return -1  -- Hash does not exist or lacks version.
end
if current ~= ARGV[1] then
  return 0   -- Another writer updated the version.
end

redis.call('HSET', KEYS[1],
  'display_name', ARGV[2],
  'version', ARGV[3])
return 1
~~~

In Java, the caller passes **nextVersion** computed from **expectedVersion**, handles statuses `-1`/`0`/`1`, and validates inputs. This script illustrates CAS; it omits schema/tenant validation inside Hash data and cannot act as a cross-datastore transaction. Lua does not offer SQL-style rollback if a command executes and a later command hits a runtime error; validate all critical conditions prior to mutation.

**Prerequisite for the CAS example:** The Hash must have a **version** field (e.g. initialized at version=1 on creation). Earlier Hash examples wrote **schema_version** without creating a **version** field; these two fields serve different purposes. When adopting optimistic locking, include `version` on creation, increment it on every update path, and **never call unconditional putAll** on existing objects since that bypasses CAS.

**HSET only modifies fields and normally preserves the existing key TTL**; this script does not set a TTL on a Hash lacking an expiry. If business rules demand “hard session expiry”, TTL maintenance/enforcement must be explicitly part of the contract rather than relying on the version field.

### 12.2. JSON Read-Modify-Write Needs WATCH or Another Model

With JSON Strings, **GET → deserialize → modify → SET** is unsafe under competing writers. Redis provides **WATCH/MULTI/EXEC** to detect key modifications between reading and executing SET; clients must retain the same connection and handle conflicts. Alternatively, design a Lua script or use RedisJSON (if deployed) with conditional updates.

Do not assume core Redis Lua has a built-in function to patch one JSON property inside a String. When a script operates solely on String bytes, it must parse JSON itself or accept a payload prepared in Java; for complex JSON, safe read-modify-write can be more expensive or awkward than a Hash.

In either approach, when multiple services modify critical state concurrently, consider **MongoDB/Cassandra/Neo4j as the primary data source** tailored to the access pattern while Redis serves as cache/projection. Redis supports persistence and replication, yet must be deliberately architected if chosen as primary storage—TTL/cache semantics do not provide transaction or durability guarantees.

## 13. Consistency Across Multiple Fields and Writer Contention

When issuing a **multi-pair HSET**, all fields in that command update together; however, the following scenario can still happen:

~~~text
Writer A reads version v2, loyalty=150.
Writer B increments loyalty via HINCRBY -> 170.
Writer A calls putAll with old object -> loyalty=150.
Result: B's update is lost.
~~~

Therefore:

- If fields are updated by multiple writers, **never update using unconditional full-object putAll**.
- Use **HINCRBY** for counters when suitable; use CAS/versioning for state-dependent updates.
- Split fields with distinct owners and update cadences if a shared Hash causes contention.
- If a logical transaction snapshot across the object is required, consider a multi-field HSET guarded by version checks or a CAS JSON SET; never group independent commands expecting all-or-nothing semantics.
- For multi-key operations, Redis Cluster enforces **hash-slot** constraints; if multi-key scripts are required, assign hash tags at an appropriate aggregate scope without packing every tenant key into one hot slot.

**Redis MULTI/EXEC does not provide full rollback if a command fails at runtime.** Never use it as an RDBMS-style ACID guarantee for complex multi-object transactions.

## 14. When to Choose Hash, When to Choose JSON, and When Not to Choose Redis?

| Scenario | Starting Choice | Reason |
| --- | --- | --- |
| Small profile, API always reads full object | JSON String | One GET, clear schema, reusable codec |
| A few numeric fields updated frequently | Hash | HINCRBY/HSET individual fields without full-object serialization |
| Storing sessions with simple attributes | Hash or JSON | Pick per read/write pattern and hard expiry; TTL is key-level |
| Objects with deep nested lists/maps | JSON String | Preserves structure naturally without flattening |
| Cache needing only a few fields from a large object | Hash | HGET/HMGET trims payload if Hash is not oversized |
| Data rapidly mutated by multiple concurrent writers | Hash + CAS or another storage engine | Not solved merely by picking Hash vs JSON |
| Querying/filtering across varied attributes | MongoDB/Neo4j/Cassandra per access pattern, or custom index | Redis GET/HGET requires knowing keys, no general query engine by default |
| Cache loss on eviction is tolerable | Either Hash or JSON if rebuildable from source | Distinguish tolerable cache miss from disallowed data loss |
| Multi-object business writes needing strict audit | Evaluate storage with proper transaction guarantees | Never use Redis Hash/String to replace business transaction contracts |

### Network and Memory Costs

- **Hash**: each field/value incurs metadata overhead; small Hashes may use memory-compact encodings depending on Redis version/config. HGETALL on huge field counts consumes CPU and network bandwidth.
- **JSON String**: easy to compress or encrypt via external codecs, though small edits typically resend the entire payload; JSON repeats field names.
- **Serialization**: JSON parsing/encoding consumes Java CPU and memory allocations; Hashes also incur string parsing and Map/record allocation.
- **Round-trips**: multiple separate HGETs can be slower than HMGET or a single GET; pipelining saves round trips yet does not create transactions.
- **TTL**: replacing Strings with SET can reset TTL; updating Hash fields typically keeps TTL, requiring a deliberate choice on whether to extend lifetime.

Benchmarks must measure **p50/p95/p99, Redis/Java CPU, bytes sent/received, memory per key, GC, command count, and contention** using production-sized data.

## 15. Schema Versions, Serializers, and Migration

Caches do not live independently of service versions. For example, v1 has:

~~~json
{
  "customerId": "customer-100",
  "displayName": "Mai Tran"
}
~~~

v2 adds `schemaVersion`, `tenantId`, `loyaltyPoints`, and `updatedAt`. If the v2 decoder requires all fields while old keys persist, cache reads can error.

Strategies:

1. **Version in key:** e.g. **customers:v2:...**, preventing new code from confusing v1 and v2 payloads.
2. **Version in payload:** **schemaVersion:2** or **schema_version=2** to validate on read and assist migrations.
3. **Time-bounded dual-read:** check v2 key; if absent, read v1 through a compatibility adapter, then write v2 if valid.
4. **Batched backfill:** for data that must persist, transform keys/values while preserving remaining TTL and syncing concurrent source writes.
5. **Invalidate and re-warm:** if Redis is strictly a regenerable cache, switch prefixes and let v1 expire naturally instead of migrating everything.
6. **Retire v1 intentionally:** only once zero old writers/readers remain, fallback metrics drop to threshold, and rollback is planned.

**Never toggle Hash ↔ JSON in place on the same key while two service versions run concurrently.** A writer using HSET alongside a writer using SET on the same key produces WRONGTYPE errors, dropped fields, or changing value types depending on order. Use separate key versions or an explicit controlled transition.

### Specific Migration Risks

| Change | Risk | Mitigation |
| --- | --- | --- |
| Hash field **display_name** → **name** | Old readers miss the field | Time-boxed dual-write/dual-read, backfill |
| JSON enum **ACTIVE** → **ENABLED** | Old decoders reject the value | Versioned enum mapping or compatibility adapter |
| long → int | Overflow or precision loss | Validate bounds; stay on long if needed |
| Instant ISO String → epochMillis | Unit/timezone mismatch and parse errors | Schema version, dedicated codec, round-trip tests |
| JSON String → Hash | WRONGTYPE on shared key | Change key version, backfill, track fallbacks |
| Switching serializer to Java binary | Cross-language services cannot read | Avoid changing defaults; pick stable formats |
| v1 cache expires mid-backfill | Read miss, missing TTL | Accept and rebuild from source; do not resurrect expired sessions |

For security-sensitive TTL data (sessions, OTPs), **never artificially extend TTL** during migration just for compatibility. Detect and purge keys accidentally missing TTLs by policy instead of assuming auto-expiration.

## 16. Null, Missing Fields, and Malformed Data: Three Distinct States

A decoder must handle each case explicitly:

- **Key does not exist:** Redis GET returns null; HGETALL typically returns an empty Map. This may be a cache miss.
- **Hash exists yet lacks mandatory fields:** schema error; never construct a valid object with unsafe defaults.
- **Hash field holds an empty string:** distinct from an absent field; may or may not be valid by domain rules.
- **JSON contains null fields:** distinguish from absent fields; record/class mapper defaults can mask bugs.
- **Empty or corrupted JSON:** parse error; emit metrics and fall back/recover without retrying identical bytes endlessly.
- **Wrong key type:** Redis returns WRONGTYPE, signaling writer/config/key collision or broken migration.
- **Unknown schema version:** possibly from a newer writer; never guess and force-parse.

When Redis acts as a cache, the standard policy is **log/meter decode failures by namespace/schema, conditionally invalidate, reload from the authoritative source for the verified tenant, and re-warm**. Guard against cascading source database outages when caches corrupt: apply rate limiting, single-flight coalescing, or circuit breakers on fallback paths.

When Redis is the primary data store, you cannot simply **DEL malformed keys and treat them as cache misses**; you need repairs, backups, reconciliation, and risk-appropriate handling.

## 17. Retries, Timeouts, and Indeterminate Write States

When **GET** fails due to a transient network drop, bounded retries with backoff and jitter can make sense within deadline and consistency bounds. When **SET**, **HSET**, or **HINCRBY** times out, the server may have executed the command while the client missed the response.

| Operation | Retry After Timeout | Notes |
| --- | --- | --- |
| **GET/HGET/HMGET** | Usually safe if re-reads are allowed | Value may have changed between reads |
| **SET same JSON and same TTL** | Value outcome may repeat, though TTL resets | Not strictly idempotent on expiry or under concurrent writes |
| **HSET field = fixed value** | May be fine if not overwriting newer writers | Needs version/condition under contention |
| **HINCRBY +10** | Never retry blindly | Can double-increment |
| **SET NX idempotency marker** | Timeout outcome indeterminate | Read marker/operationId state and reconcile |
| **Multi-operation script** | Depends on script and business semantics | Timeout does not imply the script did not run |

Persist a stable **operationId** per request and deduplicate at the business boundary for non-repeatable effects. Never generate a fresh operationId on each retry attempt. When a mapper error occurs (e.g. JSON missing a field), connection retries will not fix the payload.

**A Java command timeout is not proof that Redis rolled back.** Critical workflows need explicit confirmation/reconciliation protocols.

## 18. Securing Object Data

Redis keys and values may hold personal data. Even when Redis runs as an internal cache, enforce:

- **Never place passwords, access tokens, OTPs, secrets, or PII directly in key names.** If derived identifiers are needed, use opaque IDs or keyed HMACs.
- **Never log full JSON/Hashes** in production when containing sensitive fields; log operationId, masked key namespace, and error category only.
- **Restrict unsafe polymorphic serializers** and never deserialize native Java objects from modifiable data.
- **Bound sizes** of JSON/fields before writing and after reading; oversized values risk heap exhaustion or Redis stalls.
- **Set purpose-built TTLs** and honor revocation/hard expiry for sessions. Do not let caches retain sensitive data longer than permitted.
- **Validate tenantId** from authenticated context and against keys/payloads, while remembering matching payload tenantId never replaces authorization.
- **Enforce Redis ACLs**, restrict dangerous commands, secure networks/TLS/credentials, and isolate environments.
- **Account for backups/replication/eviction**: TTL does not prove data was purged from every backup snapshot.

If using field-level encryption, searching, sorting, and partial Hash field updates become constrained; design key management, encryption versioning, and rotation properly instead of bolting ad-hoc encryption into serializers.

## 19. Testing Actual Redis Representations Rather Than Just Mocks

Mocking **StringRedisTemplate** confirms the service called **opsForValue().set**, but never proves JSON serializers, hashKey serializers, or TTLs behave correctly against real Redis. Both **codec unit tests** and **integration tests** against real Redis (e.g. Testcontainers) are needed.

| Case | What Must Be Verified |
| --- | --- |
| Write customer v2 as Hash | Redis TYPE=hash, HGETALL holds exact string fields/formats |
| Write same customer as JSON | Redis TYPE=string, GET returns readable UTF-8 JSON |
| Instant round-trip | Preserves exact UTC instant and chosen precision |
| Enum/null/missing fields | Decodes strictly per contract without hiding errors |
| Hash HGET/HMGET | Retrieves exact fields; handles missing fields properly |
| Hash HSET single field | Preserves other fields; does not accidentally drop TTL |
| JSON SET with TTL | Sets TTL atomically with the write |
| Crash between HSET and EXPIRE (split flow) | Test exposes risk of non-expiring keys |
| Lua HSET + EXPIRE | Verifies both TTL and type upon script success |
| Two writers updating from stale object | Test exposes lost updates and validates CAS |
| HINCRBY on missing key | Does not accidentally spawn partial metadata-less object |
| Corrupted JSON value | Does not retry endlessly; metrics/fallback trigger |
| Mismatched RedisTemplate serializers | Test confirms wire formats are incompatible |
| Redis String read as Hash | Classifies WRONGTYPE cleanly |
| v1 cache entries present during v2 deploy | Dual-read/versioning or planned invalidation works |
| Tenant A and B share customerId | Zero collisions, zero unauthorized cross-access |
| Redis Cluster multi-key scripts | Valid hash slots and no excessive hot-key skew |
| TTL/eviction/failover | Never assumes Redis retains cache permanently or transactions have absolute durability |

### 19.1. Jackson Codec Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class CustomerJsonCodecTest {
    private final CustomerJsonCodec codec =
        new CustomerJsonCodec();

    @Test
    void roundTripsKnownCustomer() throws Exception {
        CustomerCacheValue original = new CustomerCacheValue(
            2, "org-42", "customer-100", "Mai Tran",
            150L, Instant.parse("2026-11-29T09:00:00Z"));

        String json = codec.encode(original);
        CustomerCacheValue copy = codec.decode(json);

        assertEquals(original, copy);
        assertTrue(json.contains("\"schemaVersion\":2"));
    }

    @Test
    void rejectsUnknownSchema() {
        assertThrows(
            IllegalArgumentException.class,
            () -> codec.decode("""
                {"schemaVersion":99,
                 "tenantId":"org-42",
                 "customerId":"customer-100",
                 "displayName":"Mai Tran",
                 "loyaltyPoints":150,
                 "updatedAt":"2026-11-29T09:00:00Z"}
                """));
    }
}
~~~

This tests the Java codec alone, not RedisSerializer or template byte layouts. Separate the two test layers to isolate faults: **broken codec** vs **misconfigured template/connection**.

### 19.2. Integration Test for TYPE, TTL, and Fields

An integration test against real Redis can check:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.springframework.data.redis.connection.DataType;

// Inside an integration test with keys, hashStore, and redis injected:
String key = keys.customer("org-42", "customer-100");

hashStore.put(new CustomerCacheValue(
    2, "org-42", "customer-100", "Mai Tran",
    150L, java.time.Instant.parse("2026-11-29T09:00:00Z")
));

assertEquals(DataType.HASH, redis.type(key));
assertEquals("Mai Tran",
    redis.<String, String>opsForHash()
        .get(key, "display_name"));

Long remaining = redis.getExpire(
    key, java.util.concurrent.TimeUnit.SECONDS);
assertTrue(remaining != null && remaining > 0);
~~~

This fragment assumes **keys**, **hashStore**, and **redis** are injected in the integration test. JUnit assertions do not depend on the JVM **-ea** flag. Although TTL is positive, time-sensitive measurements should allow tolerances instead of asserting exactly 900 seconds.

### 19.3. Inspecting with Redis CLI

~~~text
TYPE <key>
HGETALL <key>
HMGET <key> schema_version display_name loyalty_points
TTL <key>
PTTL <key>
GET <json-key>
MEMORY USAGE <key>
~~~

Placeholders **<key>** and **<json-key>** must be replaced with real names. Do not run HGETALL and GET on the same key if its type does not match. Avoid running **KEYS \*** on large production Redis instances to “list all objects”; use SCAN with bounded scopes and budgets.

## 20. Scenario Exercises

**Scenario 1 — Choosing a Structure.** Caching a customer always read in full, 400-byte JSON, updated hourly. Should you try Hash or serialized String first, and which metrics should you measure?

**Scenario 2 — Partial Field Updates.** An object has ten fields, yet every request only updates **display_name**. Why might Hash be better than JSON String?

**Scenario 3 — TTL.** Code calls **hashes.putAll(key, fields)** followed by **redis.expire(key, 15 minutes)**. Java crashes between the two commands. What state can Redis end up in?

**Scenario 4 — RedisSerializer.** Service A uses StringRedisTemplate, Service B uses RedisTemplate with JDK key serializer. B reads the same Java key string and gets null. Did the data definitely expire?

**Scenario 5 — WRONGTYPE.** Previously key **customer:100** held a JSON String; the new version calls **HGETALL customer:100**. What error does Redis return and how should migration work?

**Scenario 6 — Concurrency.** Two workers simultaneously GET JSON for a customer with loyaltyPoints=150 and both SET points to 160. What is the bug? How would you fix it using Redis Hash?

**Scenario 7 — Counters.** Code calls HINCRBY on a key that expired due to TTL. What might get created and how do you prevent it?

**Scenario 8 — Deserialization.** v1 JSON lacks schemaVersion while the new decoder requires v2. Should you retry GET five times to fix the error?

**Scenario 9 — Type Safety.** A team enables polymorphic default typing to read any object class specified in Redis values. Why must security risks be reviewed?

**Scenario 10 — Null.** A Hash is missing **display_name**, yet Java maps it to an empty string and returns API success. What is the better way if the field is mandatory?

**Scenario 11 — TTL Refresh.** A JSON String cache is re-SET on every access with EX 900. A user is inactive for a long time, yet a background job keeps rewriting the key. What happens to the lifetime?

**Scenario 12 — Multi-tenant.** Two organizations share customerId=100 and a developer drops tenantId from the key assuming IDs are global. What risks arise?

**Scenario 13 — Partial Updates.** A Hash contains field **legacy_name** from v1. A v2 writer calls HSET with v2 fields. Does legacy_name vanish automatically?

**Scenario 14 — Redis Cluster.** A script updates a customer Hash and an index key in a different slot. Redis Cluster reports CROSSSLOT. What options should be considered?

**Scenario 15 — Write Retries.** Java runs HINCRBY +10, the server increments points successfully, yet the response drops; the client retries. Why can the outcome be wrong and where is operationId needed?

### Suggested Answers

1. JSON String is usually the simpler starting point when always reading small whole objects; benchmark serialize/parse CPU, GET latency, bytes, memory, and update throughput to verify.
2. **HSET** on one field avoids read-modify-write of the entire JSON, saves bandwidth, and reduces risk of overwriting sibling fields; CAS is still needed for conditional edits.
3. The Hash may have been written without a TTL, persisting beyond policy. Use Lua/transactions appropriately alongside detection for keys missing expiry.
4. No. Differing key serializers produce different key bytes; inspect raw keys, serializer types, TTL, and Redis TYPE.
5. **WRONGTYPE** because Hash differs from String. Use a new namespace/schema version and dual-read/backfill if required; never overwrite String keys directly with Hashes.
6. Lost update from unlocked/unconditional read-modify-write. For simple point increments, use **HINCRBY** on a valid Hash while also addressing idempotency/timeouts.
7. Redis may create a bare Hash containing only the counter field, lacking mandatory fields. Use Lua/conditions validating key existence and type before updating, or control lifecycle explicitly.
8. No. That is a schema mismatch, not a connection error. Use a v1-compatible decoder, migration, invalidation/fallback, or repair per Redis's role.
9. Redis data can be tampered with or untrusted; deserializing arbitrary types can invoke dangerous gadgets/classes. Use explicit target types and restrict polymorphism.
10. Surface explicit schema/validation errors, emit metrics, and perform controlled repair/fallback; never silently construct bogus objects.
11. Re-SETting with a fresh TTL extends the deadline; if fixed/hard maximum expiry is required, store and enforce an absolute boundary blocking extension past the limit.
12. Collisions, overwrites, cross-organization data leaks, and mis-scoped cleanups. Include immutable authorized tenant IDs in keys and validate payloads.
13. No. HSETting new fields does not delete legacy_name. Run migrations, planned HDEL, or switch to a new key version.
14. Keys in multi-key scripts must share a hash slot; consider aggregate-scoped hash tags, decoupling async/reconciled index updates, or redesigning data models; avoid hot slots.
15. **HINCRBY is non-idempotent**: the second command adds another 10. Use a stable operationId and atomic deduplication/reconciliation within business scope.

## Key Takeaways

**Redis Hashes and Redis Strings containing JSON are two distinct ways to store Java objects.** Hashes shine for reading/updating individual fields or using HINCRBY, yet demand consistent field names, string encodings, TTLs, and versioning; JSON shines for nested structures and single GET/SET whole-payload reads, yet risks lost updates under concurrent read-modify-write. In Spring Data Redis, **keySerializer, valueSerializer, hashKeySerializer, and hashValueSerializer are four independent choices**. Define explicit wire formats, validate schemas/tenants, bind TTLs atomically where needed, build CAS/idempotency for concurrent writes, and verify TYPE/HGETALL/GET/TTL against real Redis. The right choice is not merely “it saves and reads back”, but consistent, safe reads and writes capable of evolving schemas cleanly as the Java system grows.
