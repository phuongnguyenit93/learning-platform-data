# Representing an Object with JsonValue

Normally, Jackson serializes a Java object into a JSON object with multiple properties. However, some types in a domain represent only a single value: a currency code, email address, product code, phone number, unit of measure, or a status with a dedicated wire code.

In those cases, a JSON object can create redundant structure. For example, an EmailAddress holds just a single string, yet if serialized by bean conventions, the result may be:

~~~json
{
  "value": "minh@example.com"
}
~~~

If the API contract prefers representing it directly as a JSON string:

~~~json
"minh@example.com"
~~~

Jackson provides the **@JsonValue** annotation to choose one accessor as the sole JSON representation of an instance. That accessor can be a method or a field; the value it returns is serialized as a JSON value.

@JsonValue is especially useful for value objects and enums with dedicated wire codes. However, both read and write sides must be designed: for regular classes, @JsonValue mainly defines serialization; to deserialize back from a JSON scalar, you generally need to add @JsonCreator in DELEGATING mode.

## 1. How Does @JsonValue Change the JSON Shape?

Without @JsonValue, Jackson normally treats an object as a collection of serializable properties:

~~~java
public final class ProductCode {

    private final String value;

    public ProductCode(String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
~~~

Normal result:

~~~json
{
  "value": "SKU-100"
}
~~~

When an accessor is annotated with @JsonValue:

~~~java
import com.fasterxml.jackson.annotation.JsonValue;

public final class ProductCode {

    private final String value;

    public ProductCode(String value) {
        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

Result:

~~~json
"SKU-100"
~~~

Jackson takes the return value of value() and serializes it as the representative value for ProductCode. The JSON contract is now a string scalar rather than an object with a value field.

You can visualize it as:

~~~text
ProductCode instance
       |
       v
@JsonValue accessor
       |
       v
     String
       |
       v
JSON string: "SKU-100"
~~~

This is not a way to rename a property. @JsonProperty("value") still produces a property inside a JSON object; @JsonValue replaces the representation of the entire instance with the value returned by the accessor.

## 2. When Should @JsonValue Be Used?

@JsonValue fits when a Java type is a value object with a single stable external representation.

Examples:

| Java Type | @JsonValue Value | Possible JSON |
|---|---|---|
| EmailAddress | String email | "minh@example.com" |
| ProductCode | String code | "SKU-100" |
| CurrencyCode | String ISO code | "VND" |
| Percentage | BigDecimal value | 12.5 |
| FeatureEnabled | boolean | true |
| OrderStatus | String code | "IN_PROGRESS" |
| Coordinates | List/array or object representing coordinates | [10.7, 106.6] or object per contract |

Use @JsonValue when:

- An instance represents a single value.
- A JSON scalar is a clearer and more natural contract than a single-field object.
- Internal implementation details of the value object should be hidden.
- Java property names should not appear in the API.
- An enum needs to serialize using a stable code instead of the Java constant name.

Do not use it solely to make JSON shorter. If an object has multiple independent attributes, those fields usually need to be represented explicitly so consumers can understand and update them individually.

## 3. Choosing an Accessor for @JsonValue

@JsonValue can be placed on a method or a field.

### 3.1. Annotating a Method

This is usually the most readable approach:

~~~java
public final class CurrencyCode {

    private final String code;

    public CurrencyCode(String code) {
        this.code = code;
    }

    @JsonValue
    public String code() {
        return code;
    }
}
~~~

The method can return a normalized value or a stable representation. For example, the class stores the currency code in canonical uppercase form and the accessor returns that code.

Keep the accessor side-effect-free. Serialization can occur many times, across many requests and contexts; the method must not query a database, mutate state, or depend on the current time.

### 3.2. Annotating a Field

Jackson also supports placing the annotation on a field:

~~~java
public final class ProductCode {

    @JsonValue
    private final String value;

    public ProductCode(String value) {
        this.value = value;
    }
}
~~~

This fits when the field itself is the external representation and needs no computation logic.

Whether using a field or method, pick a single representation point for the class. Do not annotate multiple @JsonValue accessors intending to emit multiple properties; this annotation defines one representative value, not a property list.

### 3.3. The Return Value Must Be Serializable

The accessor can return scalar types such as String, boolean, or number; it can also return a structure Jackson knows how to serialize such as a List, Map, array, JsonNode, or another DTO.

Example returning two coordinates as an array:

~~~java
public record GeoPoint(double latitude, double longitude) {

    @JsonValue
    public List<Double> coordinates() {
        return List.of(latitude, longitude);
    }
}
~~~

Result:

~~~json
[10.7, 106.6]
~~~

Here the contract specifies that the first element is latitude and the second is longitude. Consumers must know this order; if order could cause confusion, a JSON object with field names may be clearer.

If the accessor returns another object, Jackson serializes that return value according to its type's rules. Avoid returning the current instance itself because that can trigger a loop or infinite recursion.

## 4. Example Value Object Represented as a JSON String

EmailAddress is a classic example:

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;

public final class EmailAddress {

    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public EmailAddress(String value) {
        if (value == null || value.isBlank() || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }

        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

Serialize:

~~~java
ObjectMapper mapper = new ObjectMapper();

EmailAddress email = new EmailAddress("minh@example.com");

String json = mapper.writeValueAsString(email);
~~~

Result:

~~~json
"minh@example.com"
~~~

Deserialize:

~~~java
EmailAddress restored =
    mapper.readValue(json, EmailAddress.class);
~~~

The result is an EmailAddress constructed from the JSON string.

The two annotations have distinct responsibilities:

- @JsonValue determines which JSON value an instance is written as.
- @JsonCreator(mode = DELEGATING) determines how the JSON value is passed to the constructor/factory when reading.

Combining them forms a clear bidirectional contract.

## 5. Why Do Regular Classes Need @JsonCreator?

@JsonValue is designed primarily for serialization. For enums, Jackson has special support to use @JsonValue values when looking up matching constants during deserialization.

For regular classes, do not assume Jackson automatically infers the inverse constructor from a @JsonValue method. Declare a creator explicitly.

Example with only @JsonValue:

~~~java
public final class ProductCode {

    private final String value;

    public ProductCode(String value) {
        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

This class defines how to write a JSON string. However, if you need to read a JSON string back into ProductCode, provide a constructor or factory marked with @JsonCreator:

~~~java
@JsonCreator(mode = JsonCreator.Mode.DELEGATING)
public ProductCode(String value) {
    this.value = value;
}
~~~

DELEGATING means the entire JSON value is passed to a single creator parameter. It matches JSON scalars such as string, number, or boolean, as well as structures received via JsonNode.

If PROPERTIES is used on a single-parameter creator, Jackson treats the parameter as a property of a JSON object per the corresponding configuration. That does not match a single JSON string contract.

## 6. Using a Static Factory for the Deserialization Path

The creator does not have to be a constructor. A static factory method can be used to normalize or validate data:

~~~java
public final class ProductCode {

    private final String value;

    private ProductCode(String value) {
        this.value = value;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static ProductCode fromJson(String rawValue) {
        if (rawValue == null || rawValue.isBlank()) {
            throw new IllegalArgumentException("Product code is required");
        }

        String normalized = rawValue.trim().toUpperCase(Locale.ROOT);
        return new ProductCode(normalized);
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

When reading JSON:

~~~json
" sku-100 "
~~~

the factory receives the string, normalizes it, and creates ProductCode. When writing, @JsonValue emits the normalized code:

~~~json
"SKU-100"
~~~

Note that normalization alters the input representation. This is a contract decision: if round-tripping must preserve the exact original string, do not trim or change casing. If the contract mandates a canonical code, test that all valid inputs serialize to the exact canonical form.

## 7. @JsonValue with Enums and Stable Wire Codes

Java enums normally serialize by constant name:

~~~java
public enum PaymentStatus {
    PENDING,
    PAID,
    FAILED
}
~~~

The default JSON is typically:

~~~json
"PAID"
~~~

If Java constant names should not become the external contract, define dedicated codes:

~~~java
public enum PaymentStatus {
    PENDING("P"),
    PAID("S"),
    FAILED("F");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    @JsonValue
    public String code() {
        return code;
    }
}
~~~

Serialization result:

~~~java
mapper.writeValueAsString(PaymentStatus.PAID);
~~~

~~~json
"S"
~~~

Constant names can be refactored in code without necessarily changing the JSON codes, as long as the wire codes remain stable.

### 7.1. Deserializing Enums from @JsonValue Values

Jackson has special enum support: values returned by @JsonValue can be used to look up the enum constant during deserialization.

Example:

~~~java
PaymentStatus status =
    mapper.readValue("\"S\"", PaymentStatus.class);
~~~

The result is PaymentStatus.PAID.

Each constant must have a unique code. If two constants return the same @JsonValue value, reverse lookup becomes ambiguous and can yield unintended results.

### 7.2. When an Explicit Enum Policy Is Needed

If you need aliases, normalization, or custom handling for unknown codes, you can declare @JsonCreator:

~~~java
public enum PaymentStatus {
    PENDING("P"),
    PAID("S"),
    FAILED("F");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    @JsonValue
    public String code() {
        return code;
    }

    @JsonCreator
    public static PaymentStatus fromCode(String code) {
        for (PaymentStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }

        throw new IllegalArgumentException("Unknown payment status");
    }
}
~~~

This factory enforces a strict policy: unknown codes are rejected. If fallback behavior is wanted, explicitly define the constant and business behavior. Never silently map every unknown code to a state that could trigger a payment or state transition.

## 8. @JsonValue Is Not @JsonProperty

The two annotations have different purposes:

| Annotation | Effect | Typical JSON Shape |
|---|---|---|
| @JsonProperty("code") | Names a single property | {"code":"SKU-100"} |
| @JsonValue | Uses the accessor value as the representation of the entire instance | "SKU-100" |

@JsonProperty example:

~~~java
public class ProductCode {

    private final String value;

    @JsonProperty("code")
    public String getValue() {
        return value;
    }
}
~~~

JSON:

~~~json
{
  "code": "SKU-100"
}
~~~

@JsonValue example:

~~~java
public class ProductCode {

    private final String value;

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

JSON:

~~~json
"SKU-100"
~~~

If the API needs a field name so readers understand the structure, @JsonProperty is usually appropriate. If the Java type is genuinely a single value, @JsonValue expresses the value object nature better.

## 9. @JsonValue Is Not Like @JsonUnwrapped

@JsonUnwrapped flattens properties of a nested object into the parent object. It still operates within a JSON object context.

Example:

~~~java
public class CustomerResponse {

    private String id;

    @JsonUnwrapped
    private Address address;
}
~~~

The result can be:

~~~json
{
  "id": "C-10",
  "city": "Hanoi",
  "district": "Ba Dinh"
}
~~~

@JsonValue instead replaces the representation of the annotated instance with the value returned by the accessor. It is not a tool for lifting a child object's properties onto the parent object.

Choose the annotation based on the desired contract shape:

- Want a scalar representing a value object: @JsonValue.
- Want a property with a custom name: @JsonProperty.
- Want to flatten a nested object into the parent object: @JsonUnwrapped.
- Want complex or context-dependent writing logic: custom JsonSerializer.

## 10. @JsonValue in Nested Objects and Collections

@JsonValue takes effect whenever Jackson serializes an instance of that type, not only when the instance is the root object.

Example:

~~~java
public record OrderResponse(
    String id,
    ProductCode productCode,
    List<EmailAddress> recipients
) {}
~~~

If both ProductCode and EmailAddress use @JsonValue, the JSON can be:

~~~json
{
  "id": "ORD-100",
  "productCode": "SKU-100",
  "recipients": [
    "minh@example.com",
    "an@example.com"
  ]
}
~~~

No separate custom serializer is needed for OrderResponse just to emit value objects as scalars. Jackson applies each type's annotation when serializing properties or collection elements.

This allows the domain model to retain strong typing in Java while keeping the JSON contract concise.

## 11. @JsonValue with Numbers and Exact Numeric Types

An accessor can return a number instead of a String:

~~~java
public final class Percentage {

    private final BigDecimal value;

    public Percentage(BigDecimal value) {
        this.value = Objects.requireNonNull(value);
    }

    @JsonValue
    public BigDecimal value() {
        return value;
    }
}
~~~

Serialization example:

~~~java
Percentage discount = new Percentage(new BigDecimal("12.50"));
String json = mapper.writeValueAsString(discount);
~~~

JSON:

~~~json
12.50
~~~

BigDecimal is suitable when exact decimal representation is required, such as money or percentages with scale rules. Do not convert to double just for convenience of serialization, as binary floating-point error can appear.

If the contract wants percentages as a string like "12.50%", the accessor can return a String. However, consumers then no longer receive a JSON number and must parse it themselves. Choose a form with clear semantics.

## 12. @JsonValue with Booleans or Other Structures

A simple type can be represented by a boolean:

~~~java
public final class FeatureFlag {

    private final boolean enabled;

    public FeatureFlag(boolean enabled) {
        this.enabled = enabled;
    }

    @JsonValue
    public boolean enabled() {
        return enabled;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static FeatureFlag fromJson(boolean enabled) {
        return new FeatureFlag(enabled);
    }
}
~~~

JSON:

~~~json
true
~~~

If the accessor returns a List or Map, the entire object is represented as that structure:

~~~java
public final class CoordinatePair {

    private final double latitude;
    private final double longitude;

    public CoordinatePair(double latitude, double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    @JsonValue
    public Map<String, Double> asJson() {
        return Map.of(
            "latitude", latitude,
            "longitude", longitude
        );
    }
}
~~~

JSON:

~~~json
{
  "latitude": 10.7,
  "longitude": 106.6
}
~~~

This example produces a JSON object via a Map. However, if an object structure itself is the intended contract, a regular DTO with two properties can be clearer and easier to deserialize. @JsonValue is useful when you want centralized representation control or to return a derived structure; do not use it merely to avoid declaring getters.

## 13. Limitations and Pitfalls to Avoid

### 13.1. Do Not Mark Multiple Accessors as Representative Values

A type should have only one meaningful @JsonValue accessor. If multiple methods/fields are marked, Jackson may throw a configuration error or be unable to determine a unique representation.

Consolidate logic into one method:

~~~java
@JsonValue
public String toJsonValue() {
    return code;
}
~~~

### 13.2. Do Not Return the Instance Itself

Avoid:

~~~java
@JsonValue
public ProductCode value() {
    return this;
}
~~~

Jackson will serialize ProductCode again, call @JsonValue again, and can cause recursion. The accessor must return a different representative value, such as a String or number.

### 13.3. Do Not Let the Accessor Have Side Effects

An accessor should not:

- Mutate object fields.
- Call databases or networks.
- Read current request state.
- Generate random or time-dependent values.
- Return different data across serializations when the contract requires stability.

Serialization should be an operation representing existing data. If representation depends on context, a custom serializer using provider/context may be more appropriate.

### 13.4. Do Not Lose Necessary Information

If an object has multiple fields yet @JsonValue returns only one field, the remaining information does not appear in JSON under that representation.

For example, a Money object has amount, currency, and scale. If @JsonValue returns only amount, consumers do not know the currency. Only do this when currency is fixed externally or not part of the contract. Otherwise, return a structure containing complete information or use a DTO.

### 13.5. Be Careful with Null

If the accessor returns null, the representative value is serialized as JSON null according to the corresponding serializer behavior. That differs from the initial Java instance being null: the instance may exist while its accessor returns null.

For value objects, it is usually best to guarantee the internal value is non-null in the constructor/factory. If null is a valid state, specify the output clearly and test it separately.

### 13.6. Be Careful with Contract Shape Changes

Changing from:

~~~json
{
  "value": "SKU-100"
}
~~~

to:

~~~json
"SKU-100"
~~~

is a JSON schema change. Clients accessing the value property will break. This is a potentially breaking change even though the Java code only added one annotation.

Treat @JsonValue as an API contract change and apply proper versioning/migration processes.

## 14. When Is a Custom Serializer Better?

@JsonValue fits when the representation depends on a single accessor. If multiple rules are required, a custom serializer can be clearer.

For example, a serializer can:

- Write an object in different structures depending on context.
- Write extra metadata or discriminators.
- Normalize values based on configuration.
- Control token order.
- Interact with SerializerProvider.
- Handle types with multiple representation variants.

@JsonValue fits simple cases:

~~~java
@JsonValue
public String code() {
    return code;
}
~~~

A custom serializer fits when writing logic becomes its own procedure. Do not write a custom serializer just to return a string field if @JsonValue already expresses the contract properly.

## 15. Testing Serialization and Deserialization Contracts

A good test checks exact JSON, not only that the mapper throws no exceptions.

Example value object:

~~~java
public final class ProductCode {

    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public ProductCode(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Code is required");
        }
        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

Serialization test:

~~~java
@Test
void serializesProductCodeAsJsonString() throws Exception {
    ProductCode code = new ProductCode("SKU-100");

    String json = mapper.writeValueAsString(code);

    assertEquals("\"SKU-100\"", json);
}
~~~

Deserialization test:

~~~java
@Test
void deserializesJsonStringIntoProductCode() throws Exception {
    ProductCode code = mapper.readValue(
        "\"SKU-100\"",
        ProductCode.class
    );

    assertEquals("SKU-100", code.value());
}
~~~

Round-trip test:

~~~java
@Test
void roundTripsProductCode() throws Exception {
    ProductCode original = new ProductCode("SKU-100");

    String json = mapper.writeValueAsString(original);
    ProductCode restored = mapper.readValue(json, ProductCode.class);

    assertEquals(original.value(), restored.value());
}
~~~

For enums with dedicated codes, test both directions:

~~~java
@Test
void serializesAndDeserializesPaymentStatusByCode() throws Exception {
    String json = mapper.writeValueAsString(PaymentStatus.PAID);

    assertEquals("\"S\"", json);
    assertEquals(
        PaymentStatus.PAID,
        mapper.readValue(json, PaymentStatus.class)
    );
}
~~~

### 15.1. Additional Cases to Test

- Empty or null values rejected by invariants.
- Values with whitespace or different casing.
- Unknown enum codes.
- Two enum constants having duplicate codes.
- Accessors returning BigDecimal or boolean.
- Value objects nested inside DTOs and Lists.
- A JSON object sent to a DELEGATING creator expecting a string.
- A JSON string sent to a PROPERTIES creator expecting an object.
- Old and new contracts if migrating from object to scalar.

Do not test only round-tripping. If both serializer and deserializer change in an unintended way, a round-trip can still pass. Assert the exact JSON literal the API actually publishes.

## 16. Organizing Value Objects in Domain Models

A value object can use strong Java types to prevent passing the wrong data:

~~~java
public record OrderResponse(
    String orderId,
    ProductCode productCode,
    CurrencyCode currency,
    EmailAddress contactEmail
) {}
~~~

In Java, fields have dedicated types and can enforce invariants in constructors. In JSON, they can be represented as scalars:

~~~json
{
  "orderId": "ORD-100",
  "productCode": "SKU-100",
  "currency": "VND",
  "contactEmail": "minh@example.com"
}
~~~

This keeps type safety benefits in the domain without forcing consumers to understand internal wrapper structures.

However, if an API needs to describe additional value object metadata, such as currency code and display name, consider returning an object:

~~~json
{
  "currency": {
    "code": "VND",
    "displayName": "Vietnamese dong"
  }
}
~~~

A Java type can have multiple representations across different APIs, but configure serializers/DTOs explicitly for each contract. Do not let a global @JsonValue accidentally change every API using that type.

## 17. Decision Process for Using @JsonValue

1. Determine whether the Java type genuinely represents a single value.
2. Determine whether the desired JSON contract is a string, number, boolean, array, or object.
3. Choose a single method/field as the accessor.
4. Ensure the accessor has no side effects and returns a Jackson-serializable type.
5. If a regular class needs deserialization back, add a @JsonCreator(mode = DELEGATING) constructor/factory.
6. If it is an enum, verify that @JsonValue codes are unique and stable.
7. Check null, empty, invalid values, and coercion.
8. Test the JSON literal for both root objects and nested objects.
9. Assess client impact before changing from a JSON object to a scalar.
10. Use a custom serializer or dedicated DTO if representation depends on context or needs multiple fields.

## 18. Principles to Follow

- Use @JsonValue when an instance has a single, natural JSON representation.
- Distinguish @JsonValue from @JsonProperty: one changes the representation, while the other names a property.
- Use @JsonCreator DELEGATING for regular classes when reading back JSON scalars is needed.
- For enums, keep @JsonValue codes unique and stable.
- Accessors should be pure, mutate no state, and call no external services.
- Do not return the instance itself from the accessor.
- Do not drop fields required by the contract just to make JSON shorter.
- Check behavior when the accessor returns null.
- Treat changing an object to a scalar as a schema change that can affect clients.
- Use custom serializers when writing logic is more complex than one accessor.
- Test JSON literals, deserialization, round-trips, and error cases.

@JsonValue is a clean way to turn a Java value object into a direct JSON value. It lets domain models keep strong types like EmailAddress, ProductCode, or CurrencyCode while APIs exchange the corresponding strings or numbers. When reading back is needed, design a suitable creator; when using enums, keep codes stable; and always treat the generated JSON shape as part of the contract clients depend on.
