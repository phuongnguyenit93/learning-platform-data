# Defining Policies for Unrecognized Properties

When Jackson reads a JSON object and encounters a property name that does not match any property on the target Java type, the application needs an explicit policy. It can reject the payload to protect the contract, ignore unfamiliar fields to remain compatible with newer producer versions, capture those fields for forwarding, or handle specific dynamic keys via an allowlist. Each choice affects compatibility, data safety, observability, and how the API evolves.

In Jackson Databind, the core behavior is controlled by `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. Beyond mapper configuration, you can use `@JsonIgnoreProperties`, `@JsonAnySetter`, or `DeserializationProblemHandler` to define policies per data type or application rule.

It is essential to distinguish an **unrecognized property** from a **recognized property with an invalid value type**. For example, a DTO has an `int` field `quantity`, yet JSON sends an unconvertible string; that is a mapping error on a known property, not an unknown property. Disabling `FAIL_ON_UNKNOWN_PROPERTIES` does not make mistyped data valid.

## 1. What Is an Unrecognized Property?

Suppose a DTO declares only:

~~~java
public class CustomerRequest {
    private String name;
    private String email;

    // Getters and setters.
}
~~~

Yet the incoming JSON also contains:

~~~json
{
  "name": "Lan",
  "email": "lan@example.com",
  "preferredLanguage": "vi",
  "marketingSource": "campaign-2026"
}
~~~

If Jackson finds no matching property, setter, field, creator parameter, alias, or any-setter for `preferredLanguage` and `marketingSource`, they are treated as unrecognized properties for `CustomerRequest`.

A property can appear unknown because:

- The DTO genuinely lacks the corresponding field.
- JSON uses a different name than Java and `@JsonProperty` or `@JsonAlias` was not declared.
- Naming strategies between producer and consumer do not match.
- Getters/setters are not recognized by Jackson due to visibility or accessor settings.
- The property was excluded from deserialization by an annotation or mix-in.
- The consumer is running an older DTO version than the producer's schema.

Before deciding to ignore or reject, confirm whether the field is genuinely outside the current contract. A typo like `customerNmae` instead of `customerName` can also look like a new field.

## 2. Jackson's Default Behavior

With a freshly instantiated, unconfigured Jackson Databind `ObjectMapper`, `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` is enabled by default. When an object contains an unrecognized property, Jackson normally throws `UnrecognizedPropertyException`, a subtype of `JsonMappingException`.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

CustomerRequest request = mapper.readValue(
    json,
    CustomerRequest.class
);
~~~

If JSON includes `preferredLanguage` while the DTO has no corresponding property and no unknown-property handler, the operation fails with an error similar to:

~~~text
Unrecognized field "preferredLanguage"
(class CustomerRequest), not marked as ignorable
~~~

This error is useful when an API wants a closed schema: clients sending misspelled or unsupported fields receive early errors. It also catches producer-consumer drift.

However, the defaults of a directly instantiated `ObjectMapper` do not necessarily match a framework's configuration. Spring Boot, integration libraries, or custom mapper setups may enable or disable features. Inspect the actual mapper in use rather than assuming behavior from a standalone unit test.

## 3. Four Common Policies

Unknown-property handling falls into four groups:

| Policy | Behavior | Key Benefit | Risk or Cost |
|---|---|---|---|
| Strict / reject | Reject when encountering unrecognized fields | Catches schema errors and typos early | Older consumers may break when producers add fields |
| Ignore / skip | Skip unrecognized fields | Compatible with new fields that do not affect the consumer | Can mask typos or required data |
| Capture / preserve | Collect unknown fields into a map or JSON tree | Retains data for storage or forwarding | Requires bounds, validation, and leak prevention |
| Selective handling | Process only allowed dynamic keys | Flexible yet controlled | Requires allowlists and extra logic |

No single policy fits every payload type. For instance, payment requests or permission-changing commands may require a strict schema. An event relay may need to preserve new fields for forwarding. A partner webhook might ignore unused metadata while still validating mandatory business fields.

## 4. Strict Policy with FAIL_ON_UNKNOWN_PROPERTIES

If payloads must match the DTO exactly, keep or enable this feature:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

When parsing:

~~~java
CustomerRequest request = strictMapper.readValue(
    json,
    CustomerRequest.class
);
~~~

This fits:

- Commands modifying sensitive state or data.
- Internal contracts with synchronized, controlled versions.
- Payloads where a misnamed field could change business behavior.
- APIs wanting to catch clients sending out-of-contract data.
- DTOs where every submitted field must be handled explicitly.

Strict mode surfaces errors close to input instead of silently dropping fields. If a producer accidentally sends `acountId` instead of `accountId`, the application can reject it rather than proceeding with a missing account ID.

### 4.1. Enabling strict mode for a single type or read flow

You do not have to alter the global mapper. Create a dedicated reader:

~~~java
ObjectReader strictCustomerReader = mapper
    .readerFor(CustomerRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Using the reader:

~~~java
CustomerRequest request = strictCustomerReader.readValue(json);
~~~

This helps when one application serves multiple contracts: some requests must be strict, while forward-compatible events can skip new fields. Readers are derived from the configured mapper and can be reused.

Never toggle features per request on a singleton mapper. Mutating a shared mapper while multiple threads deserialize produces unpredictable behavior. Create separate readers or mappers when different policies are needed.

## 5. Ignoring Unknown Fields at the Mapper Level

If a consumer needs only the fields already known to the DTO and can skip new fields, disable the feature:

~~~java
ObjectMapper tolerantMapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Or use a dedicated reader:

~~~java
ObjectReader tolerantReader = mapper
    .readerFor(CustomerRequest.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Unrecognized fields are skipped during reading. Known fields continue to map and type-check as usual.

For instance, JSON with an extra `marketingSource` reads into `CustomerRequest` with `name` and `email`. `marketingSource` is not retained on the object.

### 5.1. Ignoring does not mean accepting arbitrary data

Disabling `FAIL_ON_UNKNOWN_PROPERTIES` changes only how unrecognized fields are handled. It does not suppress other deserialization errors:

- Known fields with wrong types still cause mapping exceptions.
- Syntactically invalid JSON still causes parse exceptions.
- Constructors or creators can still reject data.
- Custom deserializers can still throw errors.
- Business validation still must run after DTO creation.
- Parser and request size limits remain active.

Do not treat tolerant mode as ignoring all input errors.

### 5.2. Risk of masking typos

If a DTO has `customerName` and a producer sends `custmerName`, tolerant mode skips the misspelled field. Consequently, `customerName` may remain null or default. The error surfaces only later during validation or business logic.

Therefore, when choosing to ignore unknown properties, verify critical fields via validation and add tests covering easily misspelled property names. Tolerant mode fits best when new fields may genuinely appear without changing the meaning of known fields.

## 6. Ignoring Unknown Fields for a Single DTO with @JsonIgnoreProperties

If only one DTO type needs tolerant mode, use the annotation:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public class CustomerRequest {
    private String name;
    private String email;

    // Getters and setters.
}
~~~

This annotation tells Jackson to skip unrecognized properties when deserializing that type, even if the mapper enables `FAIL_ON_UNKNOWN_PROPERTIES`.

This works well when:

- The DTO represents payloads from a source that may add metadata.
- The type has an explicitly tolerant contract.
- You do not want to alter the unknown-property policy for other DTOs.

### 6.1. Ignoring specific property names

`@JsonIgnoreProperties` can also list specific properties to ignore:

~~~java
@JsonIgnoreProperties({"legacyFlag", "deprecatedMetadata"})
public class CustomerRequest {
    private String name;
    private String email;
}
~~~

This works when certain legacy fields are known and no longer used. Other unknown fields remain subject to the mapper's general unknown-property policy.

Distinguish:

- `ignoreUnknown = true`: ignores any unrecognized field.
- `value = {...}`: ignores the specifically listed names.

The annotation can be placed on a class or a mix-in. If the class comes from a third-party library, mix-ins apply the policy without modifying the source class.

### 6.2. The annotation does not waive validation requirements

If a required field such as `email` is absent, `ignoreUnknown = true` does not make the field valid. It only skips unfamiliar names. Continue using Bean Validation or application-level checks on known properties.

## 7. Capturing Unknown Fields with @JsonAnySetter

Instead of discarding unfamiliar data, you can capture it into a map using `@JsonAnySetter`.

~~~java
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.LinkedHashMap;
import java.util.Map;

public class PartnerEvent {
    private String eventId;
    private String eventType;
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    public Map<String, JsonNode> getExtensions() {
        return extensions;
    }
}
~~~

When Jackson reads:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "partnerRegion": "south",
  "retryCount": 2,
  "metadata": {
    "source": "partner-a"
  }
}
~~~

Known fields bind to static properties; the remaining fields are passed to the any-setter and stored in the map.

Using `Map<String, JsonNode>` preserves JSON types cleanly: string, number, boolean, null, array, and object. Using `Map<String, Object>` can vary runtime Java number types depending on values and deserialization settings, forcing extra `instanceof` checks.

### 7.1. Flattening extensions when serializing

You can use `@JsonAnyGetter` to emit map entries as top-level properties:

~~~java
@JsonAnyGetter
public Map<String, JsonNode> any() {
    return extensions;
}
~~~

Output JSON looks like:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "partnerRegion": "south",
  "retryCount": 2,
  "metadata": {
    "source": "partner-a"
  }
}
~~~

Without `@JsonAnyGetter`, the map may appear under an `extensions` property. These two shapes represent different contracts. Choose explicitly whether extensions are flattened or wrapped in their own object.

### 7.2. Bounding and validating extensions

An open map must not accept unbounded input. The any-setter can validate key names and entry counts:

~~~java
private static final int MAX_EXTENSION_COUNT = 50;
private static final int MAX_KEY_LENGTH = 80;

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    if (name == null || name.isBlank() || name.length() > MAX_KEY_LENGTH) {
        throw new IllegalArgumentException("Invalid extension name");
    }

    if (!extensions.containsKey(name)
            && extensions.size() >= MAX_EXTENSION_COUNT) {
        throw new IllegalArgumentException("Too many extension properties");
    }

    extensions.put(name, value);
}
~~~

This only enforces DTO-level limits after Jackson has read the property. Combine it with body size, nesting depth, string/number length, and processing time limits at the parser/server layers.

Never apply an extension map automatically onto an entity via reflection. An unfamiliar field like `role`, `isAdmin`, or `accountStatus` must not alter permissions or state merely because it appeared in JSON.

## 8. Selective Handling with DeserializationProblemHandler

Sometimes an application wants visibility into unknown properties without storing all of them on the DTO. For example:

- Ignoring specific known metadata fields.
- Rejecting names with sensitive prefixes.
- Emitting metrics when producers start sending new fields.
- Allowing unknown fields only on a certain group of classes.
- Translating unknown properties into custom error messages.

Jackson provides `DeserializationProblemHandler` to handle cases Databind cannot resolve through standard binding.

Example handler that ignores unknown properties after recording the name:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.deser.DeserializationProblemHandler;
import java.io.IOException;

public final class UnknownFieldHandler
        extends DeserializationProblemHandler {

    @Override
    public boolean handleUnknownProperty(
            DeserializationContext context,
            JsonParser parser,
            JsonDeserializer<?> deserializer,
            Object beanOrClass,
            String propertyName) throws IOException {

        if (beanOrClass == null) {
            return false;
        }
        Class<?> targetType = beanOrClass instanceof Class<?> type
            ? type
            : beanOrClass.getClass();
        if (!CustomerRequest.class.isAssignableFrom(targetType)) {
            return false;
        }

        // Emit metric or diagnostic event per policy.
        parser.skipChildren();
        return true;
    }
}
~~~

Registering the handler:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addHandler(new UnknownFieldHandler())
    .build();
~~~

Returning `true` tells Jackson the property was handled. When simply skipping the value, call `parser.skipChildren()` to consume any child object/array of that property before returning true. Returning `false` declines to handle it, so Jackson continues to other handlers or applies the default unknown-property policy.

### 8.1. Scope of a problem handler

A handler registered on a mapper can be invoked for many types. Therefore, if it applies only to one DTO, check `beanOrClass` or use a narrowly scoped mapper/reader.

Do not record arbitrary incoming field names directly as metric labels. Clients can send thousands of distinct names and cause high-cardinality explosions. Count total unknown properties per endpoint/DTO type, or record only names from a small controlled set. Never log raw values, which may hold sensitive data.

If you merely need to skip all unknown fields, `FAIL_ON_UNKNOWN_PROPERTIES` or `@JsonIgnoreProperties(ignoreUnknown = true)` is simpler. Use a handler when custom logic is genuinely needed.

## 9. Processing Order and Interacting Mechanisms

Jackson has multiple ways to resolve a property. A field recognized via a setter, field, creator property, alias, or mix-in is processed by that mechanism. `@JsonAnySetter` receives remaining properties not handled as standard properties. Problem handlers are called along the unknown-property path when standard mechanisms cannot resolve the property.

If nothing handles the property:

- `FAIL_ON_UNKNOWN_PROPERTIES` enabled: Jackson throws an error.
- Feature disabled: Jackson skips the property and skips any child content.
- Annotations or handlers can alter the outcome within their scope.

Annotations such as `@JsonIgnoreProperties` can mark specific properties as ignorable. That is an explicit ignore rule, distinct from a property being completely unknown.

When debugging, inspect the DTO's actual configuration and annotations. Do not assume a problem handler will see unknown fields if an any-setter already captured them earlier.

## 10. Distinguishing Unknown Properties from Mistyped Properties

Suppose the DTO is:

~~~java
public class PaymentRequest {
    private long amount;
    private String currency;

    // Getters and setters.
}
~~~

Payload A:

~~~json
{
  "amount": 1000,
  "currency": "VND",
  "traceLabel": "mobile"
}
~~~

`traceLabel` is an unknown property if the DTO does not declare it.

Payload B:

~~~json
{
  "amount": "one thousand",
  "currency": "VND"
}
~~~

`amount` is a known property whose value cannot be converted into `long` under configuration. Disabling `FAIL_ON_UNKNOWN_PROPERTIES` does not fix this error.

Payload C:

~~~json
{
  "amount": null,
  "currency": "VND"
}
~~~

This is a known property with value null. Handling depends on the target type, null handling, creator, and coercion settings.

Payload D:

~~~json
{
  "amount": 1000
}
~~~

Here `currency` is missing. Unknown-property policies do not control whether required fields may be omitted. Validation or an appropriate constructor/creator is needed.

Distinguishing these four cases points you to the right tool: unknown policy, type/coercion handling, null policy, and required-field validation.

## 11. Mismatched Property Names: Checking Aliases and Naming Strategies

A field can appear unknown simply because its JSON name differs from the name Jackson expects.

For example, a producer sends `customer_name`, while the DTO has `customerName`. You can declare:

~~~java
public class CustomerRequest {
    @JsonProperty("customer_name")
    private String customerName;
}
~~~

Or accept both new and old names:

~~~java
public class CustomerRequest {
    @JsonAlias({"customer_name", "client_name"})
    private String customerName;
}
~~~

`@JsonProperty` sets the primary JSON property name; `@JsonAlias` allows alternative names on deserialization. Aliases do not change the name emitted during serialization.

If the mapper uses `PropertyNamingStrategies.SNAKE_CASE`, confirm the producer follows the matching convention. Do not disable strict mode to cover up a fixable naming mismatch.

## 12. Policies by Contract Type

Different data categories can use different policies:

| Payload Type | Usually Appropriate Policy | Rationale |
|---|---|---|
| Commands updating accounts, permissions, or payments | Strict | Misspelled or out-of-contract fields must be caught |
| Public requests accepting harmless new metadata | Controlled ignore | Lets producers add compatible metadata |
| Event relays forwarding unknown fields | Capture/preserve | Intermediate consumers do not drop new data |
| Partner webhooks with published extension sets | Selective handling | Accept registered keys, control remaining keys |
| File imports by schema version | Versioned strict or migration-tolerant | Must know which schema the data belongs to |
| Telemetry logs/events | Bounded ignore or capture | Avoid pipeline breaks on new metadata while bounding size |

These are selection guidelines, not rigid rules. Base the final decision on the impact if a field is ignored, retained, or rejected.

## 13. Forward Compatibility and Schema Evolution

Tolerant mode is frequently used to support forward compatibility: producers add new fields while older consumers continue reading the fields they understand.

Example version 1:

~~~json
{
  "id": "evt-1",
  "type": "order.created"
}
~~~

Version 2 adds:

~~~json
{
  "id": "evt-1",
  "type": "order.created",
  "region": "south"
}
~~~

A version 1 consumer can ignore `region` if that field does not change processing logic. However, if a new field alters event semantics or calculation rules, ignoring it can cause the consumer to process incorrectly without raising an error.

Forward compatibility is safe only when new fields are optional/additive and older consumers can ignore them while preserving semantics. If a schema makes a breaking change, use versioning or an explicit compatibility mechanism.

### 13.1. Schema version in envelopes

An event can include a version:

~~~json
{
  "schemaVersion": 2,
  "eventType": "order.created",
  "payload": {
    "id": "evt-1",
    "region": "south"
  }
}
~~~

The application can choose a DTO/deserializer by version:

~~~java
switch (schemaVersion) {
    case 1 -> mapper.readValue(payload, OrderCreatedV1.class);
    case 2 -> mapper.readValue(payload, OrderCreatedV2.class);
    default -> throw new UnsupportedSchemaVersionException(schemaVersion);
}
~~~

When a version is unsupported, failing explicitly is usually safer than parsing into an old DTO and discarding fields that carry new semantics.

### 13.2. Do not confuse tolerant parsing with full backward compatibility

Ignoring unfamiliar fields solves only one direction: an older consumer reading a payload with extra fields. It does not handle a producer removing required fields, changing field types, altering semantics, or renaming without aliases. Those changes require migration, deliberate defaults, or versioning.

## 14. Security Risks When Ignoring or Capturing Unknown Fields

Unknown-property policies can impact data security.

### 14.1. Mass assignment

If you capture unfamiliar fields and apply the map to an entity or configuration object via reflection, clients can submit sensitive property names like `role`, `isAdmin`, `ownerId`, or `balance`. Never use open maps for arbitrary updates.

Use allowlists and typed commands. Permissions, ownership, statuses, and balances must be governed by explicit use cases and authorization.

### 14.2. Data leaks when re-emitting extensions

If a DTO uses `@JsonAnyGetter`, every captured extension can reappear in serialized JSON. An unknown field might contain tokens, personal data, or internal producer metadata. Only re-emit extensions that are classified and permitted; public responses should use dedicated DTOs or output allowlists.

### 14.3. Logging untrusted data

Do not log raw unknown property values. Payloads may hold secrets, PII, very long strings, or control characters. If observability is needed, log counts, normalized/bounded field names, and request IDs.

### 14.4. DoS via large payloads or excessive fields

Disabling strict mode does not make payloads cheaper. The parser still reads tokens and skips child structures. Bound body sizes, nesting depth, string/number lengths, key counts, processing times, and concurrent requests. In capture mode, bounding extension entry count and size is even more critical.

## 15. Configuration in Spring Boot

Spring Boot can configure Jackson via application properties. On Boot versions supporting the corresponding property, you can set:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

To ignore unrecognized fields on the Boot-managed mapper:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: false
~~~

This property maps to `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. Verify your Spring Boot version and actual mapper configuration, especially if the application defines custom `ObjectMapper` beans, `Jackson2ObjectMapperBuilderCustomizer` beans, or custom HTTP message converters.

If only one DTO needs tolerant mode, `@JsonIgnoreProperties(ignoreUnknown = true)` expresses the scope more clearly than disabling the feature globally.

Do not instantiate `new ObjectMapper()` inside a controller to apply a custom policy; that mapper may lack the Java Time module, custom serializers, naming strategies, and shared settings. Use `ObjectReader` for a specific read flow or configure the DTO per contract.

## 16. Inspecting the Mapper Actually in Use

When an unknown field is unexpectedly ignored or fails a request, check the feature state:

~~~java
boolean failOnUnknown = mapper.isEnabled(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);
~~~

In tests, assert the expected configuration:

~~~java
assertTrue(strictMapper.isEnabled(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
));

assertFalse(tolerantMapper.isEnabled(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
));
~~~

In Spring applications, inspect the mapper injected into the converter or component actually handling requests. A test creating a fresh mapper can behave differently from production.

If multiple mappers or readers exist, document the policy at each boundary: REST requests, event consumers, file imports, webhooks, and internal messages. Do not assume all JSON in the application requires the same unknown-property policy.

## 17. Testing Strict and Tolerant Policies

A simple test confirming strict mode rejects unknown fields:

~~~java
@Test
void strictMapperRejectsUnknownProperty() {
    ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();

    String json = """
        {
          "name": "Lan",
          "email": "lan@example.com",
          "newField": true
        }
        """;

    assertThrows(
        UnrecognizedPropertyException.class,
        () -> mapper.readValue(json, CustomerRequest.class)
    );
}
~~~

Tolerant mode test:

~~~java
@Test
void tolerantMapperSkipsUnknownProperty() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();

    String json = """
        {
          "name": "Lan",
          "email": "lan@example.com",
          "newField": true
        }
        """;

    CustomerRequest request = mapper.readValue(json, CustomerRequest.class);

    assertEquals("Lan", request.getName());
    assertEquals("lan@example.com", request.getEmail());
}
~~~

DTO annotation test:

~~~java
@Test
void dtoCanIgnoreUnknownFieldsIndependently() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();

    String json = """
        {
          "name": "Lan",
          "futureMetadata": {
            "source": "partner-a"
          }
        }
        """;

    CustomerRequest request = mapper.readValue(json, CustomerRequest.class);

    assertEquals("Lan", request.getName());
}
~~~

Any-setter capture test:

~~~java
@Test
void capturesUnknownPropertiesIntoExtensionMap() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    PartnerEvent event = mapper.readValue(
        """
        {
          "eventId": "evt-1",
          "eventType": "order.created",
          "retryCount": 2
        }
        """,
        PartnerEvent.class
    );

    assertEquals(2, event.getExtensions().get("retryCount").asInt());
}
~~~

In addition, verify:

- Known fields still map properly in tolerant mode.
- Known fields with wrong types still produce mapping errors.
- Missing required fields are still rejected by validation.
- Any-setters enforce key and size limits.
- Problem handlers affect only targeted types.
- Unknown fields are not unintentionally re-emitted.
- Unrelated DTOs retain their own strict/tolerant policies.

## 18. Example Selective Policy Using ProblemHandler

Suppose only a few known metadata fields should be ignored on `CustomerRequest`, while any other unknown names must still be rejected.

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.deser.DeserializationProblemHandler;
import java.io.IOException;
import java.util.Set;

public final class CustomerUnknownFieldHandler
        extends DeserializationProblemHandler {

    private static final Set<String> IGNORED_FIELDS = Set.of(
        "traceLabel",
        "clientBuild"
    );

    @Override
    public boolean handleUnknownProperty(
            DeserializationContext context,
            JsonParser parser,
            JsonDeserializer<?> deserializer,
            Object beanOrClass,
            String propertyName) throws IOException {

        if (beanOrClass == null) {
            return false;
        }
        Class<?> targetType = beanOrClass instanceof Class<?> type
            ? type
            : beanOrClass.getClass();
        if (!CustomerRequest.class.isAssignableFrom(targetType)) {
            return false;
        }

        if (!IGNORED_FIELDS.contains(propertyName)) {
            return false;
        }

        parser.skipChildren();
        return true;
    }
}
~~~

The mapper still keeps strict mode enabled:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .addHandler(new CustomerUnknownFieldHandler())
    .build();
~~~

With this setup:

- `traceLabel` and `clientBuild` are handled and skipped by the handler.
- Any other unrecognized field is declined by the handler; Jackson proceeds with strict policy and throws an error.
- Other DTOs do not have unknown fields skipped by this handler.

This demonstrates using a problem handler for a selective policy. If the ignore list applies only to one class and can be declared statically, `@JsonIgnoreProperties(value = {...})` can be simpler.

## 19. Common Mistakes

### Disabling strict mode globally to fix one request

Misspelled fields can then be silently ignored across all DTOs. If only one DTO needs tolerant mode, use an annotation or a dedicated reader.

### Confusing unknown properties with type mismatches

`FAIL_ON_UNKNOWN_PROPERTIES` does not fix unparseable numeric strings, invalid nulls, or missing required fields. Handle each category at the right layer.

### Ignoring unknown fields while failing to validate required fields

Payloads can parse successfully while missing critical data. Run Bean Validation and business checks after deserialization.

### Using @JsonAnySetter without bounding the map

Clients may send huge numbers of keys, long keys, or deeply nested structures. Bound request bodies, parser constraints, and extension entry counts.

### Capturing and echoing back every field

Sensitive data or internal metadata may be leaked back out. Use output allowlists or dedicated response DTOs.

### Using ProblemHandler for everything

A global handler can affect unintended DTOs. Check the target type and use handlers only when custom logic is needed.

### Assuming Spring Boot shares defaults with a new ObjectMapper

Frameworks can customize features. Inspect the production mapper and real test slices.

### Failing to spot alias/naming mismatches

A valid field can appear unknown because producer and consumer use different names. Use `@JsonProperty`, `@JsonAlias`, or an appropriate naming strategy.

### Ignoring new fields that change semantics

If a new field changes how an event or command is interpreted, older consumers cannot safely just skip it. Use schema versions or reject unsupported versions.

## 20. Workflow for Defining an Unknown-Property Policy

1. Identify which contract the payload belongs to: command, response, event, webhook, or file import.
2. Check whether unfamiliar field names are typos or naming mismatches.
3. Assess the impact if a field is ignored, preserved, or rejected.
4. Choose strict, ignore, capture, or selective handling.
5. If strict, enable `FAIL_ON_UNKNOWN_PROPERTIES` on the appropriate mapper/reader.
6. If ignoring for one DTO, use `@JsonIgnoreProperties(ignoreUnknown = true)` or a dedicated reader.
7. If capturing, use `@JsonAnySetter` with a strongly typed map, key/count bounds, and output controls.
8. If selective, use an explicit key list or a narrowly scoped `DeserializationProblemHandler`.
9. Separate unknown-property policies from type coercion, null handling, and required-field validation.
10. Inspect the actual framework mapper and any other mappers/readers in the application.
11. Define schema versions and forward compatibility for producers and consumers.
12. Evaluate mass assignment, data leaks, logging, and resource limits.
13. Write tests for new fields, typos, type mismatches, missing fields, extension capture, and response output.
14. Document the policy per data boundary so producers and consumers share the same contract.

## 21. Quick Reference Table

| Need | Approach |
|---|---|
| Reject all unrecognized fields | Enable `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` |
| Skip unknown fields for one mapper/reader | `without(FAIL_ON_UNKNOWN_PROPERTIES)` |
| Skip unknown fields on one DTO | `@JsonIgnoreProperties(ignoreUnknown = true)` |
| Skip specific named fields | `@JsonIgnoreProperties(value = {...})` |
| Preserve unknown fields | `@JsonAnySetter` with Map or JsonNode |
| Emit extensions as top-level fields | `@JsonAnyGetter` |
| Handle unknown fields with custom logic | `DeserializationProblemHandler` |
| Accept legacy/alternative names | `@JsonAlias` |
| Set canonical JSON name | `@JsonProperty` |
| Known field with wrong type | Type/coercion policy and validation |
| Missing required field | Creator/Bean Validation/application validation |
| Major schema changes | Versioning and migration |
| Avoid affecting the global mapper | Dedicated reader or mapper, configured before use |

## 22. Conclusion

Unrecognized properties are part of the data contract, not merely a technical Jackson error. For closed contracts, strict mode via `FAIL_ON_UNKNOWN_PROPERTIES` catches typos and schema drift early. For payloads requiring forward compatibility, unknown fields can be skipped via mapper/reader settings or `@JsonIgnoreProperties`. When data must be retained for forwarding, use `@JsonAnySetter` with bounds and output controls. When selective dynamic keys need custom logic, `DeserializationProblemHandler` lets you apply scoped rules.

Keep unknown-property policies separate from type errors, nulls, and required fields; inspect your actual mapper rather than assuming framework defaults match a fresh mapper; and evaluate impacts on security, mass assignment, data leaks, logging, and resource limits. Choose policies per contract and test both new fields and typos so the system stays compatible without silently accepting bad data.
