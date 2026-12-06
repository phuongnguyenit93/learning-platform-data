# Evaluating Serialization Formats and Avoiding Untrusted Data Deserialization

## 1. Why Must Access Security Consider Serialization?

In Java applications, **serialization** converts objects or data structures into a form suitable for transmission or storage, such as JSON, BSON, byte arrays, or Protobuf messages. **Deserialization** converts that data back into values or objects used by the program. Both operations appear across nearly every NoSQL access path: HTTP request → DTO → MongoDB document, Redis value → Java object, Cassandra row → business record, Cypher result → graph model, or event → data update.

A security issue arises when an application decodes **data that an untrusted party can influence** using overly broad permissions or object-instantiation mechanisms. For example:

- An API accepts user-submitted JSON, then uses content inside the JSON to decide which Java class name to instantiate.
- A Redis cache is shared across multiple services; one service writes corrupted data or a leaked credential allows cache data to be altered. Another Java service uses native Java deserialization to read that value.
- A MongoDB document is imported from an external source. The application maps fields such as `@class`, `type`, or `role` directly into an object model used for access decisions.
- A message is consumed from a queue after a sender or data-sync pipeline is compromised. The deserializer receives a deeply nested structure causing excessive CPU/memory usage, even without instantiating any dangerous objects.

**Never equate data stored in a database with unconditionally trusted data.** Databases, caches, and message brokers may receive data from clients, ETL jobs, imports, other services, legacy records, or unauthorized modifications. TLS and database permissions protect other layers; they do not guarantee that deserialized values conform to the caller's expected schema, types, or business permissions.

This lesson belongs to the **Access Security** chapter of the Java NoSQL access module (MongoDB, Redis, Cassandra, Neo4j). The objective is to choose appropriate serialization formats, maintain trust boundaries when decoding, and prevent input data from dictating classes, behavior, or data scope.

## 2. Threat Model: From Untrusted Bytes to Application Impact

```mermaid
flowchart TD
    A[HTTP / queue / cache / database record] --> B[Untrusted bytes or document]
    B --> C{Check size and format limits?}
    C -- Invalid --> X[Reject, log appropriate error]
    C -- Valid --> D[Parser with fixed schema and target type]
    D --> E{Structure, types, version, fields, and values valid?}
    E -- No --> X
    E -- Yes --> F[DTO / data record]
    F --> G{Check business permissions and data scope?}
    G -- No --> X
    G -- Yes --> H[Process and store / return data]
```

Four categories of risk should be separated:

| Risk Category | Example | Triggering Condition |
| --- | --- | --- |
| **Unintended code execution** | Deserializer invokes code in classes available on the classpath (gadget chain). | Flexible object-graph construction or native Java serialization processing adversary-controlled bytes. |
| **Type confusion and property abuse** | Data specifies `@class` or `type` to instantiate a higher-privilege subtype; `isAdmin` field is overwritten unintentionally. | Overly permissive polymorphic deserialization, mass assignment, direct mapping into sensitive entities. |
| **Denial of Service (DoS)** | JSON nested thousands of levels deep, huge strings, millions of elements, excessive references. | Missing limits on size, depth, complexity, and parser resources. |
| **Data corruption and out-of-scope access** | Loading tenant B's record, mapping to a DTO, and treating it as tenant A's data; imported data forging `ownerId`. | Failure to verify data-source scope and business values after decoding. |

**Note:** Not every library or format leads to code execution when reading data. Actual risk depends on library mechanics, target types, polymorphism configuration, gadgets present on the classpath, and the real data source. Proper security hardening requires examining **configuration and trust boundaries**, not just format names.

## 3. Evaluating Common Serialization Formats

| Format / Mechanism | Advantages | Risks to Consider | Selection Guidance |
| --- | --- | --- | --- |
| **JSON** with Jackson/Gson | Human-readable; integrates with HTTP, Redis, documents; large ecosystem. | Uncontrolled dynamic typing/polymorphism; huge/deeply nested payloads; wrong data types; extra or ignored fields. | Suitable for client/cache data if deserialized into fixed DTOs with parser limits and schema validation. |
| **MongoDB BSON** | Supports MongoDB document types and specialized values; official codecs. | Arbitrary POJO mapping, Extended JSON confused with plain JSON, unwanted fields, wrong types/scopes. | Use codecs and well-defined schema models, query filters + projections, and type checks before use. |
| **CBOR / MessagePack** | Compact binary, fast, expresses tree structures. | Does not prevent DoS, schema drift, or dynamic typing on its own; harder to inspect visually. | Choose when performance/bandwidth matters, keeping fixed DTOs and size/depth limits. |
| **Protocol Buffers** | Strong schema, code generated from `.proto` definitions, structured schema evolution. | Large messages, repeated nesting/decoding, unknown fields, semantic/authorization confusion. | Strong choice for service-to-service; cap byte sizes and validate business-required fields and versions. |
| **Avro** | Explicit schema, supports schema evolution; common in event/data pipelines. | Reader/writer schema mismatch, untrusted schema selection, overly broad unions, large payloads. | Good for events or data sync; govern via a schema registry and compatibility policies. |
| **Java native serialization** (`Serializable`, `ObjectInputStream`) | Easy to persist a Java object graph if classes are compatible. | Can trigger gadget chains when decoding untrusted data; tightly coupled to Java code/version/classpath. | **Do not use for untrusted data**; avoid as a format for new data exchange or caches. |
| **Kryo / FST / other object-graph serializers** | Supports object graphs; high performance in some scenarios. | Can instantiate classes from metadata or invoke constructors/hooks; risk depends on library/configuration. | Use only after evaluating class registration settings, data sources, and threat model. |
| **YAML / XML** | Convenient for configuration, rich document representation. | Tag/object construction, external entities or DTDs (XML), complex structures. | If accepting from untrusted sources, use a safe loader, disable dangerous features, and limit resources. |

**Selection rule:** prefer **data-representation** formats with clear schemas or target types, restricting arbitrary object instantiation. A "binary" format is not inherently safer than JSON; a "schema-based" format does not automatically solve authorization or load limits.

When evaluating a library, ask specifically: can the data carry class names? Which object types can the parser instantiate? Are hooks/callbacks invoked during decoding? Are size/depth limits enforced? Are polymorphic types allowed by default? How are unrecognized fields handled? Is the library actively maintained and version-managed?

## 4. Trust Boundaries and the Deserialization Pipeline

A processing pipeline can follow these sequential steps:

1. **Identify source and identity:** HTTP principal, service identity, cache namespace, tenant in token, or message producer. Authentication attributes must come from a trusted source.
2. **Bound data before the parser:** raw byte size, stream read limits, message length, element count, or processing time. Do not parse a huge document and check afterward.
3. **Choose application-determined format and target type:** the server selects the DTO/schema from the endpoint or permitted event type, never from a class name supplied by the payload.
4. **Parse safely:** use a maintained library, restrict nesting/string/number sizes, disable arbitrary class instantiation. Parse errors must halt processing.
5. **Validate structure and values:** required fields, types, enums, lengths, ranges, valid value sets, version, cross-field invariants; do not assume parse success implies validity.
6. **Authorize after identifying the object but before side-effecting actions:** check tenant/owner/role and data scope; do not let self-declared data decide permissions.
7. **Map to a controlled domain model:** copy permitted fields individually; avoid mapping all JSON/document fields directly into administrative entities, configuration objects, or commands.
8. **Monitor and handle errors:** return controlled errors, record metrics/correlation IDs, never log raw payloads containing passwords/tokens/PII.

In particular, validation is **necessary but not sufficient**. For example, a `TransferRequest` DTO may be valid in format and amount yet still lack permission to transfer funds from an account not owned by the caller.

## 5. Java Native Deserialization: Why Avoid It on Untrusted Data?

The following code is dangerous if bytes come from requests, Redis, databases, file imports, or any source an adversary can influence:

```java
// DO NOT use this pattern with untrusted data.
byte[] bytes = getBytesFromExternalSource();

try (ObjectInputStream input =
         new ObjectInputStream(new ByteArrayInputStream(bytes))) {
    Object value = input.readObject();  // Can trigger code execution while reading.
    OrderEvent event = (OrderEvent) value;
    process(event);
}
```

`ObjectInputStream.readObject()` can execute object-reconstruction mechanisms and special class methods during reading **before** reaching the `(OrderEvent)` cast. Therefore, casting after decoding is not a barrier. Trying to "only accept Objects of my expected class" is also ineffective once `readObject()` has been invoked on adversary-controlled bytes.

Indicators to audit in Java codebases:

- `ObjectInputStream`, `readObject()`, and storing/reading `Serializable` objects from external sources.
- `JdkSerializationRedisSerializer` or `RedisTemplate` configured with the default Java serialization serializer for cache values that may be tampered with.
- Serializers supporting class names in data (`@class`, `javaClass`, or equivalents) that can load subtypes from uncontrolled metadata.
- Legacy caches/messages stored in Java object format and consumed by multiple services with different classpaths.

**Primary remediation:** switch formats to JSON/Protobuf/Avro or fixed-schema data formats and decode through concrete DTO types. For legacy pipelines that cannot migrate immediately, use Java's `ObjectInputFilter` to constrain allowed classes, depth, references, and bytes (JEP 290) as an **additional defense**, without treating the filter as a safety guarantee for all gadgets/configurations.

Do not introduce a helper like `deserializeAnything(byte[])` taking arbitrary bytes and returning `Object` in documentation or codebases; it creates a bypass path easily misused later.

## 6. Jackson: Deserializing JSON into Fixed DTOs

### 6.1. Pitfalls with Polymorphic Typing

An example configuration unsuitable for data controlled by clients or untrusted caches:

```java
// Pattern to AVOID; do not use in production.
ObjectMapper mapper = new ObjectMapper();
mapper.activateDefaultTyping(
    permissiveValidator,
    ObjectMapper.DefaultTyping.NON_FINAL
);

Object object = mapper.readValue(untrustedJson, Object.class);
```

This configuration widens the set of instantiable classes; actual risk depends on the `PolymorphicTypeValidator`, subtypes, libraries, and classpath. Overly permissive validators or mechanisms relying on class names in payloads are especially dangerous. Similarly, avoid `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` on types receiving untrusted data.

If business logic genuinely needs polymorphism, prefer an **enum or closed-set string discriminator** (such as `ORDER_CREATED`, `ORDER_CANCELLED`) and explicitly map to fixed records. If Jackson polymorphism is unavoidable, permit only predefined subtypes (such as `JsonTypeInfo.Id.NAME` with explicitly declared subtypes), restrict each subtype's privileges, and re-evaluate whenever classes are added.

### 6.2. Bounded Mapper Configuration

The following example illustrates Java 17+, Jackson 2.15+, and Jakarta Bean Validation. The application selects a fixed DTO, bounds byte size **before parsing**, bounds depth/length during parsing, rejects extra fields, and validates business values:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.io.IOException;
import java.util.Set;

record UserPreferencesV1(
    @NotBlank @Size(max = 80) String displayName,
    @NotNull @Min(1) @Max(100) Integer pageSize,
    @NotNull Boolean emailNotifications
) {}

final class UserPreferencesParser {
    private static final int MAX_PAYLOAD_BYTES = 16 * 1024;
    private final Validator validator;
    private final ObjectMapper mapper;

    UserPreferencesParser(Validator validator) {
        this.validator = validator;

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(24)
                .maxStringLength(8_192)
                .maxNumberLength(128)
                .build())
            .build();

        this.mapper = new ObjectMapper(factory)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    UserPreferencesV1 parse(byte[] payload) throws IOException {
        if (payload == null || payload.length == 0
                || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }

        // Target type is decided by code; never read class names from payload.
        UserPreferencesV1 value =
            mapper.readValue(payload, UserPreferencesV1.class);

        Set<ConstraintViolation<UserPreferencesV1>> violations =
            validator.validate(value);
        if (!violations.isEmpty()) {
            throw new IllegalArgumentException("Invalid preferences");
        }
        return value;
    }
}
```

Key takeaways:

- `readValue(payload, UserPreferencesV1.class)` specifies a **fixed target type**. The DTO contains no filesystem/network access logic in constructors or setters.
- `MAX_PAYLOAD_BYTES` blocks oversized documents before the parser allocates significant memory; `StreamReadConstraints` partially blocks excessive nesting, numbers, or strings during decoding.
- `FAIL_ON_UNKNOWN_PROPERTIES` is a **fail-closed** choice for endpoints requiring strict schemas; if supporting old/new schemas is needed, design an explicit versioning policy rather than disabling validation altogether for a new field.
- Bean Validation checks value constraints after parsing. For nested types, `@Valid` can be placed on the corresponding field; collections must be bounded in both schema and element count.
- This example does not replace HTTP request size limits at reverse proxies/servers, timeouts, per-caller quotas, and broker message limits. Combine all layers.

**Distinguish parser limits from authorization:** After constructing a valid `UserPreferencesV1`, the service must still know which user and tenant it belongs to and verify read/write permissions before using the data for business actions.

### 6.3. Multi-Type Events: Use an Allowlist Mapping Table Instead of Class Names

For events stored in NoSQL or message brokers, let code select the event type using a closed business code:

```java
record EventEnvelope(int schemaVersion, String eventType,
                     JsonNode payload) {}

sealed interface OrderEvent permits OrderCreated, OrderCancelled {}

record OrderCreated(String orderId, String tenantId)
    implements OrderEvent {}

record OrderCancelled(String orderId, String reason)
    implements OrderEvent {}

OrderEvent decode(EventEnvelope envelope, ObjectMapper mapper)
        throws JsonProcessingException {
    if (envelope.schemaVersion() != 1) {
        throw new IllegalArgumentException("Unsupported event version");
    }

    return switch (envelope.eventType()) {
        case "ORDER_CREATED" ->
            mapper.treeToValue(envelope.payload(), OrderCreated.class);
        case "ORDER_CANCELLED" ->
            mapper.treeToValue(envelope.payload(), OrderCancelled.class);
        default ->
            throw new IllegalArgumentException("Unknown event type");
    };
}
```

Imports, validation, and size limits from the earlier parser example are omitted for readability. Never let `eventType` become a Java class name like `com.example.SomeClass` and call `Class.forName(...)`. After decoding, authenticate the event source and check `tenantId`/subject permissions on the resource; the `tenantId` value in the message is data to be checked, not proof of permission.

For versioned messages, maintain an explicit mapping `(schemaVersion, eventType) → decoder/schema`, and handle unknown versions by rejecting or routing to a quarantine queue for analysis rather than silently decoding them as an old type. Do not reuse database entities containing internal privileges as external input DTOs.

## 7. Redis: Avoid Serializers That Construct Object Graphs

### 7.1. Why Is the Cache Also an Untrusted Source?

Redis commonly stores sessions, token metadata, data caches, queues, and computed results. Redis data can outlive an application version, be shared across services, or be altered if a credential is compromised. If values are read using `JdkSerializationRedisSerializer`, the service turns cached bytes into Java objects with executable behavior, amplifying the impact of a cache compromise.

For business data caches, it is usually easier to control risk by storing schema-defined JSON/Protobuf or strings/hashes. Example using `StringRedisTemplate` with a safe DTO parser:

```java
@Service
final class PreferencesCache {
    private final StringRedisTemplate redis;
    private final UserPreferencesParser parser;

    PreferencesCache(StringRedisTemplate redis, UserPreferencesParser parser) {
        this.redis = redis;
        this.parser = parser;
    }

    Optional<UserPreferencesV1> find(String trustedTenantId,
                                    String trustedUserId) throws IOException {
        String key = "prefs:v1:tenant:" + canonicalId(trustedTenantId)
                   + ":user:" + canonicalId(trustedUserId);
        String rawJson = redis.opsForValue().get(key);

        if (rawJson == null) {
            return Optional.empty();
        }

        // Cache holds data; target class is always specified by code.
        return Optional.of(parser.parse(
            rawJson.getBytes(StandardCharsets.UTF_8)));
    }
}
```

`canonicalId(...)` is an application-implemented ID normalization/validation helper, not a built-in Spring API. `trustedTenantId`/`trustedUserId` must be derived from a trusted principal/authorization decision; never take them from arbitrary client-supplied key strings. `StringRedisTemplate` stores strings instead of native Java serialization bytes. In implementation, handle cache misses, TTLs, corrupted cache eviction, and telemetry per operational policy.

**Warning:** some generic JSON serializers for caching polymorphic objects add class metadata such as `@class`. Inspect the actual configuration of `GenericJackson2JsonRedisSerializer` and custom `ObjectMapper` instances, and avoid using them to decode untrusted cache content without strict subtype restrictions. Calling a serializer "JSON" does not make it safe if it still honors arbitrary class metadata.

### 7.2. Distinguish Cache Schema from Domain Schema

Cache values should hold use-case-specific data, such as `CachedProductView` or `UserPreferencesV1`, not entire JPA/Mongo entities or objects containing authentication contexts, admin permissions, connections, or callbacks. When structure changes, put a version in the key or envelope (`prefs:v1:...`) and define an expiration/invalidation strategy. Never treat any value read from Redis as the sole basis for elevating privileges when permissions can be revoked or changed rapidly.

## 8. MongoDB/BSON: Structured Documents Still Require Mapping Boundaries

The MongoDB Java Driver decodes BSON via codecs into `Document`, `BsonDocument`, or POJOs depending on configuration. BSON is a document transport/storage format supporting types like ObjectId, date, binary, array, and embedded document. **A BSON parser does not execute arbitrary Java code by default**, yet an application can still create risk if it uses document data to pick classes, configuration, or permissions.

Example using an explicit model:

```java
@Document("user_preferences")
record UserPreferencesDocument(
    @Id String id,
    String tenantId,
    int schemaVersion,
    String displayName,
    Integer pageSize,
    Boolean emailNotifications
) {}

interface UserPreferencesRepository
        extends MongoRepository<UserPreferencesDocument, String> {

    Optional<UserPreferencesDocument> findByIdAndTenantId(
        String id, String tenantId
    );
}
```

In the service, obtain the tenant from the authentication context, query by `id AND tenantId`, check `schemaVersion`, and map each needed field into a DTO. Size, type, and value constraints must be checked when documents are imported from potentially untrusted sources.

With the low-level driver:

```java
Document doc = collection.find(Filters.and(
        Filters.eq("_id", requestedId),
        Filters.eq("tenantId", trustedTenantId)))
    .projection(Projections.include(
        "tenantId", "schemaVersion", "displayName",
        "pageSize", "emailNotifications"))
    .first();

if (doc == null) {
    throw new NoSuchElementException("Preference not found");
}
```

Imports and collection definitions are omitted. `projection` reduces data read and limits the fields the application processes; it does not replace validation. Never load a full document and take `document.get("@class")` or `document.get("type")` to call `Class.forName(...)`. When using Extended JSON, verify how extended types like `$date`, `$numberLong`, and `$binary` are handled by the parser; never treat client-sent JSON as an executable MongoDB query object.

**Distinguish two bugs:** unsafe deserialization concerns how bytes/documents are turned into objects; **NoSQL injection** occurs when query structure is built directly from untrusted input. For instance, using an entire JSON request as a query filter rather than binding validated values into a fixed query is a separate issue, though equally important to avoid.

## 9. Cassandra and Neo4j: Controlled Result Mapping

### 9.1. Cassandra: Row Types and Schema

Cassandra stores data in tables with explicit CQL types such as `text`, `uuid`, `timestamp`, `list`, `map`, `set`, and user-defined types. The Java Driver uses codecs to convert CQL values into Java values. Although typed columns reduce the need for arbitrary object decoding, applications must still validate imported data, oversized collections, version mismatches, and business values.

Example:

```java
PreparedStatement ps = session.prepare(
    "SELECT tenant_id, user_id, display_name, page_size "
  + "FROM user_preferences "
  + "WHERE tenant_id = ? AND user_id = ?");

Row row = session.execute(ps.bind(trustedTenantId, trustedUserId))
                 .one();

if (row != null) {
    String displayName = row.getString("display_name");
    int pageSize = row.getInt("page_size");

    // Check business length/bounds and build an explicit DTO.
}
```

The snippet illustrates CQL row mapping with Java Driver 4.x, assuming the table is modeled for tenant-and-user queries. Prepared statements reduce arbitrary query concatenation risks; **record access permissions** must still be verified independently. When using custom codecs for UDTs/blobs, avoid turning arbitrary blobs into native Java serialized objects; if blobs hold JSON/Protobuf, apply the same parse/schema/version limits.

### 9.2. Neo4j: Record and Value Are Data, Not Commands

The Neo4j Java Driver returns `Record` and `Value` objects with primitive, list, map, node, relationship, or path types. Retrieve only the fields required:

```cypher
MATCH (u:User {id: $userId, tenantId: $tenantId})
RETURN u.id AS id, u.displayName AS displayName
```

`$userId` and `$tenantId` must be verified from trusted context and passed as parameters. In Java, read `record.get("displayName").asString()` and validate against business rules. Never let a node property, label, or relationship type in data select a Java class to load and execute. Do not automatically turn node properties into commands authorized to mutate system state.

If JSON/blobs are stored in Neo4j properties or graphs are exported to another format, apply the parsing/serialization policy for that format. A node fetched from a graph does not become "trusted" simply because Cypher ran successfully.

## 10. Schema Evolution and Safe Compatibility

NoSQL allows multiple structures to coexist: MongoDB documents with optional fields, Redis cache values from older versions, Avro/Protobuf events from multiple producers, or Cassandra UDTs evolving over time. Without version management, developers often work around errors by disabling validation or switching to overly permissive polymorphic deserializers.

A data envelope can be structured as follows:

```json
{
  "schemaVersion": 1,
  "kind": "USER_PREFERENCES",
  "data": {
    "displayName": "Lan",
    "pageSize": 25,
    "emailNotifications": true
  }
}
```

Safe reading flow:

1. Bound bytes and parse the envelope into a small, fixed-schema type.
2. Verify `kind` and `schemaVersion` belong to the permitted set.
3. Select a pre-registered decoder by version/type; **never** dynamically load a Java class named in the payload.
4. Parse the data into that version's DTO, validate constraints, and convert to the current domain model via explicit conversion code.
5. For unsupported versions: reject, route through a tested migration path, or move to a quarantine queue; never silently ignore unrecognized schemas.

With Protobuf, rules for preserving field/tag numbers, adding fields safely, and handling unknown fields support technical compatibility; the application must still enforce required business conditions. With Avro, using a governed schema registry, verifying schema IDs, and enforcing compatibility checks are critical; never fetch arbitrary schemas from a URL specified in a payload and invoke an uncontrolled resolver.

## 11. Applying Defense in Depth in Java Applications

| Control Layer | Practical Implementation | Desired Outcome |
| --- | --- | --- |
| **Input** | Bound HTTP bodies, Redis/cache values, broker payloads, read time/bytes; per-caller quotas. | Oversized payloads are blocked before heavy allocation. |
| **Parser** | Up-to-date libraries, depth/string/number/collection bounds, no dynamic class loading from input. | Malformed or abusive data is rejected consistently. |
| **Types and schema** | Fixed DTOs/records, explicit versions, event-type allowlists, business validators. | No unintended object creation or silent acceptance of extra fields. |
| **NoSQL queries** | Standard parameters/codecs, tenant/owner filters, projections, bounded return data. | Out-of-scope records do not enter the processing flow. |
| **Business execution** | Authentication/authorization checks, restricted updatable fields, never trust privilege metadata in payloads. | Valid deserialization still does not imply permission to act. |
| **Infrastructure** | Least-privilege DB/cache credentials, TLS, network segmentation, secret rotation, blocking unrelated service access. | Limits ability to tamper with or poison data. |
| **Operations** | Monitor parse errors, unsupported schema versions, payload sizes, spikes in cache misses/quarantine. | Early detection of bad inputs and compatibility drift. |

Depending on the trust boundary, parsers for complex formats can be isolated in low-privilege processes/services with CPU/memory limits and operational sandboxing. This is especially useful for high-volume batch document imports or legacy formats that are hard to replace immediately. Nevertheless, process isolation does not replace restricting object types and validating data.

An important operational rule: **parse errors must halt processing of the current record**. Never automatically fall back from invalid JSON to native Java deserialization to "rescue" old caches; fallbacks can create attack paths. Format migration requires a dedicated conversion workflow with controlled sources, rollback capability, and tracking of unmigrated data.

## 12. Testing and Diagnostics

Build a test suite starting from a valid baseline payload and mutating one condition at a time. For APIs, test through both controller and service; for Redis/documents/queues, inject invalid data at the actual read points the application uses.

| Test Case | Expected Result |
| --- | --- |
| JSON matching schema and valid values | Deserializes into fixed DTO, proceeds to authorization check, then processes. |
| JSON containing unknown fields like `isAdmin`, `@class` | Rejected under strict schema; no new class instantiated, no privilege escalation. |
| Event with `kind`/`schemaVersion` outside allowlist | Rejected or quarantined; no dynamic class loading or default type assignment. |
| Deeply nested JSON, long strings, document exceeding byte limit | Rejected by pre-parser/parser bounds without uncontrolled resource growth. |
| Wrong value types, missing required fields, out-of-range numbers | Validation fails; nothing written to the database. |
| Java-serialized data sent to an endpoint/cache expecting JSON | Rejected; never routed to `ObjectInputStream`. |
| MongoDB record in another tenant with valid ID | Scope-constrained query returns no data; DTO never leaks to the calling tenant. |
| Redis cache overwritten with schema-invalid value | Treated as corrupted and handled per policy (miss/invalidate/quarantine); no bogus results returned. |
| App version change while old cache entries remain | Supported defined conversion or safe discard of old data without relaxing the parser. |
| Payload containing personal data fails parsing | Logs contain only necessary error metadata; raw payload/token/PII is not logged. |

### Simple JUnit 5 Test Example

```java
@Test
void rejectsUnknownProperties() {
    byte[] payload = """
        {
          "displayName": "Lan",
          "pageSize": 20,
          "emailNotifications": true,
          "@class": "com.example.UnexpectedType"
        }
        """.getBytes(StandardCharsets.UTF_8);

    assertThrows(JsonProcessingException.class,
        () -> parser.parse(payload));
}

@Test
void rejectsOversizedPayload() {
    byte[] payload = new byte[16 * 1024 + 1];

    assertThrows(IllegalArgumentException.class,
        () -> parser.parse(payload));
}
```

Assume `parser` is the earlier `UserPreferencesParser` with an initialized `Validator`. In real environments, add integration tests for Redis/MongoDB/Cassandra/Neo4j, verify no writes occur when payloads are rejected, and test tenant permissions. Do not attempt "gadget exploitation tests" against production systems; negative tests are designed to verify parser and application rejection behavior.

## 13. Practice Exercise

**Scenario:** A Java service uses MongoDB to store user profiles, Redis to cache profiles, Cassandra to store sync events, and Neo4j to manage account relationships. The old version used `RedisTemplate<String, Object>` with native Java serialization for the cache. The new version must use safe DTOs and remain compatible with existing data.

Complete the following tasks:

1. Diagram the byte/document flows from API, Redis, Cassandra, MongoDB, and Neo4j into the domain model. Highlight which inputs can be influenced by clients or other services.
2. Create a format-selection table for each flow (JSON, BSON, CQL types, Neo4j Value, or Protobuf/Avro for events), specifying schema, parser, type allowlist, and byte/depth limits.
3. Replace native Java serialization in the cache with a fixed JSON DTO or schema-based format; design key/version/TTL and a migration process without an `ObjectInputStream` fallback for untrusted bytes.
4. Write a service that reads only profiles belonging to the tenant from an authenticated principal, uses an appropriate query filter, and maps to a response DTO containing only permitted fields.
5. Create a test suite covering unknown class metadata, invalid schema, oversized input, old versions, poisoned cache entries, and cross-tenant access.
6. Explain why `(ExpectedType) objectInput.readObject()` does not eliminate deserialization risk and why successful parsing does not imply authorization to use the data.

**Completion criteria:** Formats and schemas are chosen based on data sources; Java code never lets untrusted data decide which class to instantiate; parsers enforce resource bounds and DTOs enforce validation; all data operations obey caller permissions; malformed data is safely rejected/logged, with tests proving each case.
