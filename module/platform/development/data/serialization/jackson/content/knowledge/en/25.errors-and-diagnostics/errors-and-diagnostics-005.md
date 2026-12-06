# Handling Unrecognized Fields and Invalid Enum Values

When deserializing JSON, Jackson can encounter two kinds of data mismatch against the Java model: a field that does not exist in the DTO, or a field with a valid name whose value does not belong to the declared enum set. These two situations look similar at the level of "JSON does not match the model", yet they are distinct problems and require separate handling policies.

DTO example:

```java
public class OrderRequest {
    private String orderId;
    private OrderStatus status;
}

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

The following JSON contains an unrecognized field:

```json
{
  "orderId": "ORD-100",
  "status": "PAID",
  "campaignCode": "SUMMER"
}
```

`campaignCode` is not a property of `OrderRequest`. This is an **unknown property**.

The following JSON has a valid field name but an invalid enum value:

```json
{
  "orderId": "ORD-100",
  "status": "REFUNDED"
}
```

`status` is a known property, but `REFUNDED` is not an enum constant in `OrderStatus`. This is an **unknown enum value**.

Jackson provides separate mechanisms to reject, ignore, collect, or substitute such data. Choosing the right policy helps the API stay compatible as schemas evolve while still catching invalid data.

## 1. Distinguishing unknown properties from unknown enum values

| Situation | Example | Relevant Jackson mechanisms |
|---|---|---|
| Field name is not in the DTO | `"campaignCode": "SUMMER"` | `FAIL_ON_UNKNOWN_PROPERTIES`, `@JsonIgnoreProperties`, `@JsonAnySetter`, `DeserializationProblemHandler` |
| Field has a valid name, enum literal does not exist | `"status": "REFUNDED"` | `READ_UNKNOWN_ENUM_VALUES_AS_NULL`, `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`, `@JsonEnumDefaultValue`, custom enum mapping |
| Field has a valid name but wrong JSON type | `"status": {}` | Coercion/deserializer and unexpected token handling |
| Field is missing | No `status` key | Initial value, creator/default, and null/missing handling |
| Field has JSON null value | `"status": null` | Null handling, `@JsonSetter`, `Nulls` |

Do not use a single setting to solve all cases. For example, ignoring unknown properties does not make an invalid enum value valid. Likewise, enabling enum fallback does not affect a key that is completely unrecognized by the DTO.

## 2. Why might JSON contain unrecognized fields?

Unknown properties often appear when the two sides of an API deploy at different times:

- The producer added a new field, while the consumer has not upgraded yet.
- An upstream system sends extra metadata that the current DTO does not need.
- A field name has a typo or follows a different naming convention.
- The client accidentally sent a payload meant for another endpoint.
- The JSON includes extension data provided by a plugin or a newer schema version.

For example, the consumer only knows:

```java
public class CustomerRequest {
    private String name;
    private String email;
}
```

The producer sends:

```json
{
  "name": "An",
  "email": "an@example.com",
  "preferredLanguage": "vi"
}
```

If the consumer does not need `preferredLanguage` yet, it can ignore or capture the field depending on requirements. However, if the unknown field is actually `emali` instead of `email`, silently ignoring it could cause required data to be lost. The policy must reflect how strict the contract is.

## 3. Default behavior: FAIL_ON_UNKNOWN_PROPERTIES

In Jackson Databind, `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` is enabled by default in standard configurations. When Jackson encounters a property that cannot be mapped onto the DTO and no other handling mechanism applies, it throws an error rather than silently skipping it.

Example:

```java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "name": "An",
      "preferredLanguage": "vi"
    }
    """;

CustomerRequest request = mapper.readValue(json, CustomerRequest.class);
```

If `CustomerRequest` does not have a `preferredLanguage` property, deserialization may throw `UnrecognizedPropertyException` (a subclass of `JsonMappingException`).

### 3.1. Why failing by default is useful

Failing fast helps catch:

- Misspelled fields.
- Producers sending the wrong schema.
- Consumers not yet upgraded to the new contract.
- Payloads containing unexpected data.

For critical requests such as payments, permissions, or state changes, rejecting unknown fields prevents the client from assuming the server processed a value that the server actually ignored.

### 3.2. Disabling failure at the ObjectMapper level

If the application intentionally wants to ignore unknown properties across all DTOs, disable the feature:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Then, unrecognized properties are generally skipped during deserialization.

This is a broad setting: it affects every type handled by the mapper unless overridden by another mechanism. Use it only when this compatibility policy truly suits the entire mapper. If some requests require strictness and others require flexibility, use separate DTOs/readers/mappers or configure at the class/property level.

## 4. Ignoring unknown properties with @JsonIgnoreProperties

If only one DTO should accept unknown fields, place the annotation on the class:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class ExternalCustomerPayload {
    private String name;
    private String email;

    // Getter and setter
}
```

With this annotation, Jackson skips unrecognized properties when deserializing `ExternalCustomerPayload`.

JSON example:

```json
{
  "name": "An",
  "email": "an@example.com",
  "newFieldFromPartner": "value"
}
```

`name` and `email` are mapped; `newFieldFromPartner` is ignored.

### 4.1. Scope of the annotation

`@JsonIgnoreProperties(ignoreUnknown = true)` on a class applies to properties of that type. It does not automatically make all nested classes inside it ignore unknown fields.

Example:

```java
public class PartnerResponse {
    private String id;
    private PartnerProfile profile;
}

@JsonIgnoreProperties(ignoreUnknown = true)
public class PartnerProfile {
    private String displayName;
}
```

In this example, `PartnerProfile` ignores its own unknown fields. If the JSON has an unknown field at the `PartnerResponse` level, a corresponding policy is needed on the parent class or mapper.

### 4.2. Distinguishing ignoreUnknown from a list of ignored properties

`@JsonIgnoreProperties` can also list specific property names to ignore:

```java
@JsonIgnoreProperties({"legacyToken", "internalNote"})
public class PartnerResponse {
    private String id;
}
```

This is a list of known names that the application intentionally chooses not to map. It differs from `ignoreUnknown = true`, which allows skipping any unrecognized name.

If `DeserializationFeature.FAIL_ON_IGNORED_PROPERTIES` is enabled, JSON containing a property marked as ignored can cause an error. This feature differs from `FAIL_ON_UNKNOWN_PROPERTIES`: an ignored property is a name known to the configuration but deliberately excluded.

## 5. Collecting dynamic fields with @JsonAnySetter

Sometimes an application does not want to discard unknown fields, but rather retain them. `@JsonAnySetter` lets a method or field receive the remaining properties after Jackson processes declared properties.

Example storing open data as `Map<String, JsonNode>`:

```java
public class PartnerResponse {
    private String id;
    private String name;
    private final Map<String, JsonNode> extra = new LinkedHashMap<>();

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    @JsonAnySetter
    public void addExtra(String propertyName, JsonNode value) {
        extra.put(propertyName, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> getExtra() {
        return extra;
    }
}
```

With JSON:

```json
{
  "id": "C-25",
  "name": "An",
  "preferredLanguage": "vi",
  "partnerFlags": {
    "priority": true
  }
}
```

Jackson assigns `id` and `name` to the declared properties. The remaining fields are passed to `addExtra()`:

- `preferredLanguage` becomes a `TextNode`.
- `partnerFlags` becomes an `ObjectNode`.

Using `JsonNode` preserves the JSON types and structure of the open data. If `Object` is used, nested objects are typically represented as `Map`/`List` and Java scalars; that is also valid, though the tree model provides a clearer API for manipulating JSON.

### 5.1. When to use JsonAnySetter instead of ignoreUnknown

| Need | Mechanism |
|---|---|
| Unknown fields are meaningless to the consumer | `@JsonIgnoreProperties(ignoreUnknown = true)` |
| Need to retain partner-supplied metadata | `@JsonAnySetter` and `Map`/`JsonNode` |
| Need centralized logging or handling of unknown fields | `DeserializationProblemHandler` |
| Need to reject unknown fields to protect the schema | Keep `FAIL_ON_UNKNOWN_PROPERTIES` enabled |

When using `@JsonAnySetter`, unknown properties are already handled and therefore do not reach the normal unknown-property failure step. Clearly define which dynamic fields are permitted and limit sizes/data types if the source is untrusted.

### 5.2. Writing back open data during serialization

Combining `@JsonAnyGetter` allows exporting map entries as top-level properties alongside fixed fields. The example above can serialize back to:

```json
{
  "id": "C-25",
  "name": "An",
  "preferredLanguage": "vi",
  "partnerFlags": {
    "priority": true
  }
}
```

`@JsonAnyGetter` can create conflicts if the map contains keys matching fixed properties like `id` or `name`. Validate keys before storing and establish clear precedence rules.

## 6. Centralized unknown property handling with DeserializationProblemHandler

If you want to log, count, or apply a shared policy across many DTOs without editing each class, register a `DeserializationProblemHandler` on the mapper.

```java
ObjectMapper mapper = new ObjectMapper();

mapper.addHandler(new DeserializationProblemHandler() {
    @Override
    public boolean handleUnknownProperty(
            DeserializationContext context,
            JsonParser parser,
            JsonDeserializer<?> deserializer,
            Object beanOrClass,
            String propertyName) throws IOException {

        // Record property name and bean type if needed.
        parser.skipChildren();
        return true;
    }
});
```

The handler is invoked when Jackson encounters an unhandled property. Returning `true` indicates the handler handled the property; returning `false` tells Jackson to continue with default handling, typically throwing an error if `FAIL_ON_UNKNOWN_PROPERTIES` remains enabled.

`parser.skipChildren()` is important when the unknown field's value is an object or array. It advances the parser past the entire child structure so Jackson can continue reading the next field. For scalars, this command does not need to skip nested nodes.

### 6.1. Handlers should not silently hide all errors

A handler can log unknown fields and skip them, but it should record enough context to investigate schema drift. Avoid logging full sensitive values from JSON; the field name, DTO type, and request source are usually enough for telemetry.

If only one DTO allows unknown fields, a class-level annotation is easier to read and has narrower impact than a mapper-wide handler. Use a handler when a centralized policy or instrumentation is needed.

### 6.2. Order of processing

Jackson considers a property unknown only after declared properties, aliases, ignores, and any-setters have been checked. `DeserializationProblemHandler` is the extension point for what remains. Therefore, it does not replace `@JsonAnySetter` when the application needs to store dynamic fields on the object.

## 7. Invalid enum values: default behavior

Suppose the enum is:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

JSON:

```json
{
  "status": "REFUNDED"
}
```

With default configuration and no custom creator/deserializer, Jackson cannot find a matching enum constant and usually throws `InvalidFormatException` (a subclass of `JsonMappingException`).

This strict behavior is helpful when an enum represents business states that the consumer must understand accurately. For example, if a producer sends `REFUNDED` but the consumer does not yet know this status, proceeding as if it were `PAID` or `CANCELLED` could break business logic.

## 8. Converting unrecognized enum values to null

If the system accepts that new enum values may appear and wants to represent them as `null`, enable:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL);
```

When encountering:

```json
{
  "status": "REFUNDED"
}
```

Jackson assigns `null` to the enum property where applicable.

### 8.1. When is AS_NULL appropriate?

This policy can work when:

- The enum is purely supplementary metadata and does not drive critical business logic.
- The consumer can proceed without distinguishing the new value.
- `null` already has a clear meaning in the model.

Do not use it if `null` means "not provided" while an unknown value actually represents a real state. Turning both cases into `null` loses information about the new schema.

### 8.2. Behavior with EnumSet and EnumMap

`EnumSet` and keys of `EnumMap` cannot contain `null`. When an unknown enum value is converted to `null`, the corresponding element/key may be dropped instead of storing `null`. If data can flow into enum collections, test the exact behavior rather than assuming a `null` entry will be kept.

### 8.3. Null, missing field, and unknown enum are three distinct states

| JSON | Result/meaning |
|---|---|
| Missing `status` | Field is missing; initial value or creator decides |
| `"status": null` | Explicit null value; null handling decides |
| `"status": "REFUNDED"` with `AS_NULL` | Unknown enum literal converted to `null` |
| `"status": "PAID"` | Valid enum `OrderStatus.PAID` |

If the application needs to distinguish an unknown value from an actual `null`, use a default enum constant or keep the raw value in an intermediate DTO instead of `AS_NULL`.

## 9. Using a default constant with @JsonEnumDefaultValue

An option that is often clearer than `null` is declaring an enum constant to represent unknown values:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

Enable the feature:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE);
```

When JSON contains:

```json
{
  "status": "REFUNDED"
}
```

Jackson maps `REFUNDED` to `OrderStatus.UNKNOWN`.

### 9.1. Choose exactly one default enum

Annotate a single enum constant with `@JsonEnumDefaultValue`. If no constant is marked while the feature is enabled, Jackson has no default value to use and unknown values can still fail. If multiple constants are marked, the choice should not be relied upon; designate a single clear constant.

### 9.2. Priority of default enum over AS_NULL

If both `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` and `READ_UNKNOWN_ENUM_VALUES_AS_NULL` are enabled, the default enum policy takes higher priority. Avoid enabling both unnecessarily to keep configuration easy to understand; pick one semantics fitting the domain.

### 9.3. Default enum does not handle missing fields

`@JsonEnumDefaultValue` applies when JSON contains an unrecognized enum value. It does not automatically assign `UNKNOWN` when the `status` key is completely absent. If a missing field should also receive `UNKNOWN`, set an initial value in the DTO or handle it in creator/default logic.

## 10. Accepting case-insensitive enums

Producers sometimes send `paid`, `Paid`, or `PAID`. If the contract permits case differences, enable:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS);
```

Enum values can then be recognized case-insensitively by Jackson's enum deserializer.

This does not make arbitrary near-matching strings valid. For example, `"pa id"`, `"payd"`, or `"REFUNDED"` are still distinct values requiring their own policy.

### 10.1. Enable only when the contract allows

If the enum uses case-sensitive wire codes or legacy codes with distinct meanings, enabling case-insensitivity can erase that distinction. Treat this as a mapper policy, not a harmless normalization step.

If only one enum or one property needs to accept multiple spellings, a custom creator/deserializer or dedicated input DTO can limit the impact better.

## 11. Preventing JSON numbers from being interpreted as enum ordinals

By default, Jackson may read a JSON number as an enum ordinal in some configurations—for example, `0` for the first constant, `1` for the second. This is fragile whenever the enum declaration order changes.

Reject numbers for enums with:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS);
```

For example, the JSON:

```json
{
  "status": 1
}
```

will be rejected instead of interpreted positionally as an enum constant.

For APIs and long-lived persisted data, use stable string tokens such as `"PAID"` or `"paid"`. Ordinals depend on enum constant ordering and can silently change the meaning of historical data if source code is reordered.

## 12. Controlling enum names in JSON

Java constant names do not have to be the wire format names. Use `@JsonProperty` on enum constants to establish stable JSON values:

```java
public enum OrderStatus {
    @JsonProperty("new")
    NEW,

    @JsonProperty("paid")
    PAID,

    @JsonProperty("cancelled")
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

This lets JSON use lowercase tokens while Java code retains standard constant naming conventions. `@JsonProperty` defines external names; keep these names stable if JSON is persisted long-term or exchanged across multiple service versions.

If `READ_ENUMS_USING_TO_STRING` is enabled, Jackson uses `toString()` to read enums instead of standard enum names. Enable this only when the application intentionally defines `toString()` as part of the wire contract. `toString()` is often used for debugging/logging; changing it could accidentally alter JSON parsing.

Similarly, `WRITE_ENUMS_USING_TO_STRING` affects enum serialization. When stable wire names are needed, prefer annotations or an explicit mapping mechanism rather than relying on debug strings.

## 13. Using @JsonCreator to support aliases and enum normalization

When an enum needs to accept multiple legacy names, trim whitespace, or apply custom business mapping, use a static factory method with `@JsonCreator`:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED,
    UNKNOWN;

    @JsonCreator
    public static OrderStatus fromJson(String raw) {
        if (raw == null) {
            return null;
        }

        return switch (raw.trim().toLowerCase(Locale.ROOT)) {
            case "new", "created" -> NEW;
            case "paid", "settled" -> PAID;
            case "cancelled", "canceled" -> CANCELLED;
            default -> UNKNOWN;
        };
    }
}
```

With JSON `"settled"`, the result is `PAID`; `"canceled"` is normalized to `CANCELLED`; any remaining value becomes `UNKNOWN`.

### 13.1. A creator can intentionally fail

To accept only known aliases and reject anything else:

```java
@JsonCreator
public static OrderStatus fromJson(String raw) {
    if (raw == null) {
        return null;
    }

    return switch (raw.trim().toLowerCase(Locale.ROOT)) {
        case "new", "created" -> NEW;
        case "paid", "settled" -> PAID;
        case "cancelled", "canceled" -> CANCELLED;
        default -> throw new IllegalArgumentException("Unknown order status: " + raw);
    };
}
```

Jackson wraps errors from the creator in an appropriate mapping exception. Messages should provide context while avoiding putting sensitive data into logs.

### 13.2. A creator is a custom policy

When using `@JsonCreator`, the factory method is responsible for deciding aliases, casing, whitespace, and fallback behavior. Do not assume standard enum features like `READ_UNKNOWN_ENUM_VALUES_AS_NULL` or `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` will override logic inside the creator in the same way as the default enum deserializer.

Write tests for the creator as a standalone parsing API covering `null`, aliases, whitespace, casing, and unknown values.

## 14. Using a custom deserializer when enum rules are complex

If an enum must accept both strings and objects, or mapping depends on other data, a custom deserializer may fit better:

```java
public class OrderStatusDeserializer extends StdDeserializer<OrderStatus> {
    public OrderStatusDeserializer() {
        super(OrderStatus.class);
    }

    @Override
    public OrderStatus deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (!parser.hasToken(JsonToken.VALUE_STRING)) {
            return (OrderStatus) context.handleUnexpectedToken(
                OrderStatus.class,
                parser
            );
        }

        String raw = parser.getText().trim();
        return switch (raw.toLowerCase(Locale.ROOT)) {
            case "new", "created" -> OrderStatus.NEW;
            case "paid", "settled" -> OrderStatus.PAID;
            case "cancelled", "canceled" -> OrderStatus.CANCELLED;
            default -> OrderStatus.UNKNOWN;
        };
    }
}
```

Attach it to the enum or to a property:

```java
public class OrderRequest {
    @JsonDeserialize(using = OrderStatusDeserializer.class)
    private OrderStatus status;
}
```

If every property of that enum requires the same rule, place the annotation on the enum. If only one field receives legacy data, place the annotation on that property so other places remain unaffected.

A custom deserializer must handle `null` through the appropriate null-handling mechanism. On `VALUE_NULL`, Jackson may call `getNullValue()` instead of `deserialize()`; override `getNullValue()` if custom semantics require it.

## 15. Combining unknown property and enum fallback in one DTO

A partner API may add new fields and expand enum sets independently. You can pick a policy for each:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class PartnerOrder {
    private String orderId;
    private PartnerStatus status;

    // Getter and setter
}

public enum PartnerStatus {
    NEW,
    PAID,
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

Mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE);
```

With JSON:

```json
{
  "orderId": "ORD-100",
  "status": "REFUNDED",
  "newPartnerMetadata": {
    "source": "mobile"
  }
}
```

Result:

- `orderId` maps normally.
- `status` becomes `PartnerStatus.UNKNOWN`.
- `newPartnerMetadata` is ignored by `ignoreUnknown = true`.

If the application needs to keep new metadata, replace `ignoreUnknown = true` with `@JsonAnySetter` to capture dynamic fields. Both policies can work together with enum fallback, but they must be designed independently.

## 16. Creating separate readers for endpoints with different policies

Not all endpoints should share the same tolerance level. Create an `ObjectReader` with dedicated features for a specific flow:

```java
ObjectReader partnerReader = mapper.readerFor(PartnerOrder.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .with(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE);
```

This reader carries its own read configuration and can be reused for partner data. The base mapper keeps strict settings for internal requests.

For enum fallback, `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` requires the enum to have a constant marked with `@JsonEnumDefaultValue`. Without one, the reader will not invent a new constant.

If different properties in the same DTO require different enum policies, use custom deserializers or separate contract DTOs instead of flipping mapper-wide features.

## 17. Diagnosing errors and reading exception details

When Jackson rejects JSON, the exception typically contains the error type, target type, and property path.

Catching example:

```java
try {
    OrderRequest request = mapper.readValue(json, OrderRequest.class);
} catch (UnrecognizedPropertyException e) {
    System.err.println("Unknown property: " + e.getPropertyName());
    System.err.println("Target type: " + e.getReferringClass().getName());
} catch (InvalidFormatException e) {
    System.err.println("Invalid value: " + e.getValue());
    System.err.println("Target type: " + e.getTargetType().getName());
} catch (JsonProcessingException e) {
    System.err.println("JSON mapping failed: " + e.getOriginalMessage());
}
```

`UnrecognizedPropertyException` usually indicates an unrecognized field name. `InvalidFormatException` usually appears when a value cannot convert to the target type, such as an invalid enum literal or a string that cannot parse as a number.

Do not rely solely on message text to classify errors because messages can vary across versions or locales. When classification is needed in the application, catch the appropriate exception subtype or inspect cause/path deliberately.

### 17.1. Path helps locate where the error occurred

An invalid enum can lie deep inside an object:

```json
{
  "order": {
    "payment": {
      "status": "REFUNDED"
    }
  }
}
```

The path information on `JsonMappingException` identifies the chain of properties leading to the error. When logging, use `getPathReference()` or path segments to add context. Avoid logging full request bodies if they contain sensitive data.

## 18. JUnit examples verifying the policies

The following tests demonstrate these independent policies.

### 18.1. Unknown property rejected by default

```java
@Test
void rejectsUnknownPropertyByDefault() {
    ObjectMapper mapper = new ObjectMapper();
    String json = "{\"name\":\"An\",\"extra\":1}";

    assertThrows(UnrecognizedPropertyException.class,
        () -> mapper.readValue(json, CustomerRequest.class));
}
```

### 18.2. Ignoring unknown property on an annotated DTO

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public static class LenientCustomerRequest {
    public String name;
}

@Test
void ignoresUnknownPropertyOnAnnotatedType() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    LenientCustomerRequest value = mapper.readValue(
        "{\"name\":\"An\",\"extra\":1}",
        LenientCustomerRequest.class
    );

    assertEquals("An", value.name);
}
```

### 18.3. Unknown enum value rejected by default

```java
@Test
void rejectsUnknownEnumValueByDefault() {
    ObjectMapper mapper = new ObjectMapper();

    assertThrows(InvalidFormatException.class,
        () -> mapper.readValue("{\"status\":\"REFUNDED\"}", OrderRequest.class));
}
```

### 18.4. Unknown enum value mapped to default constant

```java
@Test
void mapsUnknownEnumToDefaultConstant() throws Exception {
    ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE);

    OrderRequest value = mapper.readValue(
        "{\"status\":\"REFUNDED\"}",
        OrderRequest.class
    );

    assertEquals(OrderStatus.UNKNOWN, value.getStatus());
}
```

### 18.5. Unknown enum value mapped to null

```java
@Test
void mapsUnknownEnumToNullWhenConfigured() throws Exception {
    ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL);

    OrderRequest value = mapper.readValue(
        "{\"status\":\"REFUNDED\"}",
        OrderRequest.class
    );

    assertNull(value.getStatus());
}
```

### 18.6. Numeric ordinal rejected

```java
@Test
void rejectsNumericEnumValues() {
    ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS);

    assertThrows(JsonProcessingException.class,
        () -> mapper.readValue("{\"status\":1}", OrderRequest.class));
}
```

Tests should use the actual DTOs/enums and getters in the project. The goal is verifying each feature with the production mapper, not merely testing a synthetic JSON snippet.

## 19. Choosing policies by application type

| Context | Unknown property | Unknown enum value |
|---|---|---|
| Internal API with controlled schema | Usually keep fail enabled to catch contract drift | Usually keep fail enabled if the enum drives business logic |
| Consumer reading data from partners that may add fields | Ignore or capture open fields per contract | Use default/unknown sentinel if continuing is safe |
| Long-term event storage | Often keep raw extensions or explicit schema versions | Prefer retaining raw value or observable default; avoid losing information |
| Logs/telemetry | Can ignore new fields if unneeded | Can map to `UNKNOWN` so dashboards remain readable |
| Payments, permissions, workflows | Reject wrong fields to catch invalid payloads | Usually reject unrecognized states to avoid wrong decisions |

No single policy fits every system. Weigh the consequences of dropping data, substituting data, or rejecting the entire request.

## 20. Common mistakes

**Disabling `FAIL_ON_UNKNOWN_PROPERTIES` to fix invalid enums.** These are two different errors. That feature only handles unrecognized property names; invalid enum literals need an enum-specific policy or custom mapping.

**Using `@JsonIgnoreProperties(ignoreUnknown = true)` and expecting unknown fields to be retained.** That annotation discards the fields; use `@JsonAnySetter` if you need to collect them.

**Putting `ignoreUnknown` on a parent class and assuming nested DTOs are covered.** The annotation applies only to the annotated type; check every nested type or use a reader/mapper configuration with appropriate scope.

**Using `AS_NULL` and failing to distinguish unknown enums from actual nulls.** Both become `null`. If you need to know when a producer sent a new value, use a default sentinel or keep the raw value.

**Enabling default enum without `@JsonEnumDefaultValue`.** Jackson has no constant to pick. Annotate exactly one constant.

**Assuming default enum handles missing fields.** Default enum handles only unrecognized literals. Fields omitted from JSON require separate default/creator logic.

**Using enum ordinals in JSON.** Constant order can change. Use string wire values and consider `FAIL_ON_NUMBERS_FOR_ENUMS`.

**Enabling case-insensitivity without reviewing the contract.** This alters enum matching across the mapper and may erase case distinctions.

**Using `toString()` as the wire value and later changing debug formatting.** Enable `READ_ENUMS_USING_TO_STRING`/`WRITE_ENUMS_USING_TO_STRING` only when `toString()` is treated as a stable contract.

**Custom creators returning `UNKNOWN` for everything without recording raw input.** This can hide new producer values or typos. If observability is needed, retain the raw value in an intermediate DTO or emit safe telemetry.

## 21. Design and testing workflow

1. Classify the error: unknown property name, unknown enum literal, wrong JSON shape, `null`, or missing field.
2. For unknown properties, decide between fail, ignore, capture via `@JsonAnySetter`, or handle via a handler.
3. Choose the configuration scope: single DTO, reader, or shared mapper.
4. For enums, decide between fail, `null`, default sentinel, case-insensitive, or custom alias mapping.
5. If using a default sentinel, mark one constant with `@JsonEnumDefaultValue` and enable the corresponding feature.
6. If using string enums, assign stable wire names; consider rejecting numeric ordinals.
7. Keep `null` and missing-field semantics distinct.
8. Check nested DTOs and enum collections, including `EnumSet`/`EnumMap` behavior.
9. Write tests for unknown fields at parent/child levels, valid/unknown enums, `null`, missing, casing, numbers, and wrong token types.
10. Monitor schema drift errors without logging sensitive data.

## Conclusion

Unknown properties and invalid enum values are two distinct forms of data mismatch. For unrecognized fields, Jackson can reject via `FAIL_ON_UNKNOWN_PROPERTIES`, skip via `@JsonIgnoreProperties(ignoreUnknown = true)`, collect via `@JsonAnySetter`, or handle centrally via `DeserializationProblemHandler`. For unknown enum literals, you can keep default failure behavior, convert to `null`, use a `@JsonEnumDefaultValue` constant, allow case differences, or define custom aliases with `@JsonCreator`/a custom deserializer. Choose policies based on business semantics, keep `null` separate from missing and unknown values, and verify each case using your actual mapper.
