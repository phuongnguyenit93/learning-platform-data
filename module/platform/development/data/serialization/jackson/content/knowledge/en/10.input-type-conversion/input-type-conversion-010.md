# Testing Type Conversion Policies as Part of the Data Contract

JSON is a format with a few basic data types: object, array, string, number, boolean, and null. Java, meanwhile, has many more target types, such as int, long, BigDecimal, enum, LocalDate, List<User>, or application-defined value objects. When Jackson reads JSON, it can sometimes convert an input shape into a different Java type. That behavior is called coercion (type conversion).

For example, an API declares property quantity as int, yet a client sends the string "5". Jackson may accept and convert the string into an integer under compatibility settings. If a client sends 5.8, Jackson may convert it to an integer under float-to-integer handling rules. For other targets, an empty string may be treated as null or an empty value.

These conversions directly affect the API contract. If today the system accepts "5" and later rejects it after a configuration change, clients may break even though payloads have not changed. Conversely, if the application silently turns an invalid value into 0 or null, corrupted data can propagate deep into business logic.

Therefore, **coercion policies must be designed and tested as part of the data contract**, alongside field names, data types, required constraints, and null rules.

## 1. What Is Coercion?

Coercion is the process by which Jackson converts a JSON input shape into a target Java type according to permitted rules.

Example DTO:

~~~java
public record CreateOrderRequest(
    int quantity,
    BigDecimal unitPrice,
    boolean confirmed
) {}
~~~

JSON may send these forms:

~~~json
{
  "quantity": "5",
  "unitPrice": 120.50,
  "confirmed": "true"
}
~~~

Here:

- quantity is a JSON string, while the target is int.
- unitPrice is a JSON number, and the target is BigDecimal.
- confirmed is a JSON string, while the target is boolean.

Jackson can support several scalar conversions depending on configuration. However, do not assume every input shape is accepted or that every Jackson version behaves identically if the application has not locked down its policy.

### 1.1. Input shapes to consider

Jackson distinguishes multiple input shapes:

| Input shape | JSON example | Meaning |
|---|---|---|
| Integer | 12 | Whole number |
| Float | 12.5 | Number with fractional part or exponent notation |
| Boolean | true | Boolean value |
| String | "12" | Non-empty string |
| EmptyString | "" | Empty string |
| Array | [1, 2] | JSON array |
| EmptyArray | [] | Empty array |
| Object | {"value": 1} | JSON object |
| EmptyObject | {} | Empty object |
| Null | null | Null value |

Not every input shape can convert to every target type. For instance, an object generally cannot convert directly into an int; an array cannot automatically become a domain object without an explicit rule.

Beyond these shapes, Jackson also has specific rules for date/time types, enums, collections, maps, and application-defined types.

### 1.2. Why coercion can be dangerous

Suppose an API receives:

~~~json
{
  "quantity": 3.9
}
~~~

If Jackson converts 3.9 into 3, the request still deserializes successfully. Yet the system has altered the meaning of the data sent by the client.

Common risks include:

- Decimal values being converted to integers, losing the fractional part.
- Malformed strings being converted to null or default values.
- Empty fields being treated as absent data.
- A scalar being accepted as a one-element collection.
- Unknown enum values being converted to null or a default value.
- Clients sending wrong types while the API returns no error, causing failures later in business logic.

For data involving money, quantities, statuses, permissions, or timestamps, coercion must be decided explicitly.

## 2. Distinguishing Parsing, Coercion, and Validation

These three steps answer three distinct questions:

| Step | Question | Example |
|---|---|---|
| Parse | Is the byte/character sequence valid JSON? | Missing brace or comma |
| Coercion/binding | Can the JSON value convert to the target Java type? | String "5" into int |
| Validation | Is the converted value valid per contract/business rules? | quantity must be greater than 0 |

Example JSON:

~~~json
{
  "quantity": -2
}
~~~

The JSON is valid and Jackson can bind it to int successfully. However, a negative quantity may be invalid per business rules. Bean Validation or the service/domain layer must check that.

Conversely, JSON:

~~~json
{
  "quantity": "five"
}
~~~

cannot bind to int if coercion fails to convert it. This is a binding error occurring before business validation.

Do not use coercion to replace validation. A value can be convertible yet still violate the contract.

## 3. Coercion Policies in Jackson 2.12+

Jackson 2.12 added the CoercionConfig API to configure how each input shape is handled per data type group or specific Java class.

Core components:

- LogicalType: target type groups such as Integer, Float, Boolean, Textual, Enum, Collection, Map, POJO.
- CoercionInputShape: JSON input shapes such as String, Integer, Float, EmptyString, Array, or Object.
- CoercionAction: the action Jackson takes upon encountering that input shape.

Four common actions:

| CoercionAction | Behavior |
|---|---|
| Fail | Reject conversion and throw a mapping error |
| TryConvert | Attempt conversion per deserializer logic |
| AsNull | Treat input as null |
| AsEmpty | Use the empty value provided by the target type's deserializer |

AsEmpty is not necessarily the same as a business default value. The empty value depends on the target type and deserializer. For some types, empty may be an empty string, an empty collection, or a default defined by the deserializer. If specific defaults like pageSize = 20 are needed, define them in DTOs, constructors, or builders.

### 3.1. Configuring by LogicalType

For example, to reject strings when the target is an integer type:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.type.LogicalType;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;

ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

After this configuration, integer types in LogicalType.Integer will not accept JSON strings via standard coercion.

It can also be applied to other input shapes:

~~~java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    )
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.Fail
    );
~~~

This example expresses a strict policy:

- JSON integers are accepted.
- Decimal numbers are not automatically converted to integers.
- Empty strings are not converted to integers.

If the application needs to accept numeric strings while rejecting decimal numbers, configure String as TryConvert or preserve compatible behavior while configuring Float as Fail. Policies must be tested with real payloads.

### 3.2. Configuring by specific Java type

In addition to LogicalType, coercion can be configured for a specific Java type:

~~~java
mapper.coercionConfigFor(Integer.class)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

This suits situations where only one target type needs a custom rule. Class-specific configuration provides a narrower scope than LogicalType configuration.

During coercion lookup, class-specific configuration can take precedence over general logical-type configuration. If a single type is affected by multiple configuration levels, test on the exact Jackson version used by the application.

### 3.3. Configuring by data type group

Example rejecting strings when the target is boolean:

~~~java
mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

If the API declares confirmed as boolean, clients must send:

~~~json
{
  "confirmed": true
}
~~~

Instead of:

~~~json
{
  "confirmed": "true"
}
~~~

This clarifies the JSON contract and helps catch mistyped client inputs right at the binding layer.

## 4. Controlling String-to-Number

This is one of the most common forms of coercion.

Suppose the DTO is:

~~~java
public record ProductRequest(
    int quantity,
    BigDecimal price
) {}
~~~

Several payloads:

| Input JSON | Meaning | Usually appropriate strict policy |
|---|---|---|
| {"quantity": 5} | JSON integer | Accept |
| {"quantity": "5"} | Numeric string | Reject if contract requires number |
| {"quantity": 5.0} | JSON float | Reject if quantity must be integer |
| {"quantity": ""} | Empty string | Reject |
| {"quantity": "abc"} | Non-numeric string | Reject |

Configuration:

~~~java
ObjectMapper strictMapper = JsonMapper.builder().build();

strictMapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);

strictMapper.coercionConfigFor(LogicalType.Float)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
~~~

LogicalType.Float includes numeric targets with decimal parts such as float, double, and corresponding numeric types as categorized by Jackson. Test BigDecimal specifically if the application depends on decimal precision.

### 4.1. Do not confuse integers and decimals

Jackson's DeserializationFeature.ACCEPT_FLOAT_AS_INT controls accepting floating-point inputs for integral target types. This feature is enabled by default in many Jackson 2 configurations.

It can be disabled:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();
~~~

This configuration helps reject float values when the target is an integer type. If using CoercionConfig, pick one clear place to express the policy and test both mechanisms to avoid misunderstanding configuration precedence.

Do not use int for data needing fractional parts. Do not use double to store money if decimal precision is required; use BigDecimal and define scale/rounding in business logic.

### 4.2. Numeric strings may be a valid contract

Not every API needs absolute strictness. A legacy system may have defined quantity as a string because data passed through forms or CSV before reaching the backend.

If the contract allows it, numeric strings can be accepted, but you must define:

- Are plus/minus signs allowed?
- Is leading/trailing whitespace allowed?
- Are decimal points or exponent notation allowed?
- Are thousands separators allowed?
- How is overflow handled?
- Are empty strings rejected?

Do not let a generic parsing rule accidentally decide these business details.

## 5. Controlling EmptyString and EmptyArray/EmptyObject

Empty values are a common source of bugs because many form clients send empty strings instead of null or omitting fields.

### 5.1. EmptyString into numeric or boolean types

Example:

~~~json
{
  "quantity": "",
  "active": ""
}
~~~

Do not assume Jackson always converts empty strings to 0, false, or null. Behavior depends on target type, coercion config, and compatibility features.

If the contract requires rejection:

~~~java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.Fail
    );

mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.Fail
    );
~~~

Whitespace-only strings like "   " require a separate decision. CoercionConfig supports configuring blank-string treatment via acceptBlankAsEmpty at the coercion config level. Enable it only when the contract treats whitespace-only strings identically to empty strings; otherwise, reject or normalize at the appropriate layer.

### 5.2. EmptyString into POJOs

An empty JSON string is not an empty JSON object. For POJO targets, Jackson has compatibility features like ACCEPT_EMPTY_STRING_AS_NULL_OBJECT and coercion config for the POJO logical type.

Do not enable this mode broadly just because one legacy payload sends an empty string. If a field must accept an empty string as null, scope the policy to that type or property and write tests.

### 5.3. EmptyArray and EmptyObject

Empty arrays and empty objects also have distinct semantics:

~~~json
{
  "items": [],
  "metadata": {}
}
~~~

These are two containers that are present yet contain no elements/properties. They differ from missing and null.

Jackson has ACCEPT_EMPTY_ARRAY_AS_NULL_OBJECT for certain scenarios converting empty arrays to null when the target is a POJO. CoercionConfig also allows defining behavior by input shape and logical type.

Do not enable accepting empty arrays/objects for POJOs if the contract requires structured objects. An empty object can deserialize into an instance with all default fields, causing an incomplete payload to still be accepted.

## 6. Scalar to Collection and Collection to Scalar

Beyond value type conversion, Jackson can also convert JSON shapes.

For example, target is List<String> while input is a scalar:

~~~json
{
  "tags": "java"
}
~~~

If DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY is enabled, Jackson can treat the scalar as a single-element collection:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
    .build();
~~~

Result:

~~~java
List.of("java")
~~~

This helps when integrating with inconsistent APIs that return a scalar for one element and an array for multiple elements. However, it makes the contract less clear because the same field has two JSON shapes.

Conversely, UNWRAP_SINGLE_VALUE_ARRAYS allows an array with a single element to be read as a scalar:

~~~json
{
  "quantity": [5]
}
~~~

When this feature is enabled, an int target can receive 5 from a single-element array. Enable only when a partner genuinely requires it, with tests for empty arrays, multi-element arrays, and scalars.

In APIs under your own control, require collection fields to always be JSON arrays, even with a single element.

## 7. Controlling Enum Types and Unknown Values

Enums are a distinct form of coercion/compatibility. Example:

~~~java
public enum OrderStatus {
    NEW,
    PROCESSING,
    COMPLETED
}
~~~

JSON:

~~~json
{
  "status": "PROCESSING"
}
~~~

If a client sends "IN_PROGRESS" when the enum lacks that value, Jackson typically throws an error. This can be desirable for strict APIs because it detects out-of-sync producers and consumers.

Jackson provides features:

- READ_UNKNOWN_ENUM_VALUES_AS_NULL: converts unknown enum values to null.
- READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE: uses the constant annotated with @JsonEnumDefaultValue if present.
- @JsonEnumDefaultValue: marks an enum constant as fallback for unknown values.

Example:

~~~java
public enum OrderStatus {
    NEW,
    PROCESSING,
    COMPLETED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
    .build();
~~~

Unknown values become UNKNOWN if the enum has a marked default constant.

This is a major contract decision. If an unfamiliar status could impact payments or order state transitions, silently converting it to UNKNOWN may be unsafe. Rejecting the request and logging for the producer to fix may be required. If a consumer must forward events without understanding every new enum value, a controlled fallback may be more appropriate.

## 8. Date/Time and Format Conversions

Date/time should not be treated as a generic scalar type. Jackson requires a module supporting java.time types and explicit formatting rules.

Example DTO:

~~~java
public record BookingRequest(
    LocalDate date,
    Instant createdAt
) {}
~~~

A JSON contract might require:

~~~json
{
  "date": "2026-11-12",
  "createdAt": "2026-11-12T08:30:00Z"
}
~~~

You need to decide:

- Accept only ISO-8601 strings or also numeric timestamps?
- Are timestamps in seconds or milliseconds?
- Is a timezone/offset required?
- Under what timezone is LocalDateTime interpreted?
- Are date-only strings accepted for Instant?
- Precision to seconds, milliseconds, or nanoseconds?

JavaTimeModule and related features such as WRITE_DATES_AS_TIMESTAMPS affect representation. Timezone and date format configurations can also impact results.

Test both valid and malformed formats. Avoid accepting unintended date/time variants just to share a single mapper across all partners.

## 9. Testing Coercion as Contract Tests

A contract test should verify both accepted payloads and payloads that must be rejected. Testing only the happy path cannot prove that the coercion policy is enforced.

Example DTO:

~~~java
public record QuantityRequest(int quantity) {}
~~~

Create a strict mapper:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();

strictMapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
~~~

Test valid input:

~~~java
@Test
void acceptsJsonIntegerForQuantity() throws Exception {
    QuantityRequest request = strictMapper.readValue(
        """
        {"quantity": 5}
        """,
        QuantityRequest.class
    );

    assertEquals(5, request.quantity());
}
~~~

Test rejecting numeric string:

~~~java
@Test
void rejectsStringForIntegerQuantity() {
    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue(
            """
            {"quantity": "5"}
            """,
            QuantityRequest.class
        )
    );
}
~~~

Test rejecting decimal:

~~~java
@Test
void rejectsDecimalForIntegerQuantity() {
    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue(
            """
            {"quantity": 5.8}
            """,
            QuantityRequest.class
        )
    );
}
~~~

Test rejecting empty string:

~~~java
@Test
void rejectsEmptyStringForIntegerQuantity() {
    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue(
            """
            {"quantity": ""}
            """,
            QuantityRequest.class
        )
    );
}
~~~

These tests lock down contract behavior. If someone later re-enables scalar coercion or swaps mappers, the tests will catch the change.

## 10. Using Parameterized Tests for Multiple Input Shapes

JUnit 5 supports parameterized tests, making it easy to verify multiple payloads sharing the same expectation.

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "{\"quantity\": \"5\"}",
    "{\"quantity\": 5.8}",
    "{\"quantity\": \"\"}",
    "{\"quantity\": true}"
})
void rejectsInvalidQuantityShapes(String json) {
    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue(json, QuantityRequest.class)
    );
}
~~~

You can extend this with @MethodSource when each test case needs to specify input, target type, and expected outcome.

A useful test matrix:

| Target type | Input shape | Strict contract |
|---|---|---|
| int | JSON Integer | Accept |
| int | JSON Float | Reject |
| int | Numeric string | Reject unless numeric strings allowed |
| int | EmptyString | Reject |
| int | Null | Reject if FAIL_ON_NULL_FOR_PRIMITIVES enabled |
| BigDecimal | JSON Float/Integer | Accept per chosen precision and format |
| BigDecimal | Numeric string | Per contract; do not accept by default |
| boolean | JSON Boolean | Accept |
| boolean | String "true" | Per coercion policy |
| List<T> | JSON Array | Accept |
| List<T> | JSON Scalar | Reject unless ACCEPT_SINGLE_VALUE_AS_ARRAY enabled |
| Enum | Known value | Accept |
| Enum | Unknown value | Reject or fallback per contract |

Do not write a test that only asserts deserialization throws no error. Assert the resulting values, element types, and behavior on invalid data.

## 11. Contract Fixtures and Compatibility Protection

Beyond unit tests for CoercionConfig, store representative JSON fixtures for published contracts.

Example structure:

~~~text
src/test/resources/contracts/
├── public-api/
│   ├── create-order-valid.json
│   ├── create-order-invalid-string-number.json
│   └── create-order-invalid-decimal.json
├── partner-api/
│   ├── order-valid-v1.json
│   └── order-valid-v2-with-extra-field.json
└── webhook/
    ├── event-known-type.json
    └── event-future-field.json
~~~

Fixture-driven tests let reviewers see exactly which payloads are accepted and which are rejected. When upgrading Jackson, adding modules, or changing configurations, rerun the test suite to detect behavior changes.

If a contract has multiple versions, organize fixtures by version. Do not overwrite legacy payloads simply because a producer released a new format; consumers may still need to read historical data.

## 12. Distinguishing Coercion from Validation and Normalization

Coercion only decides whether Jackson can convert an input shape to a Java type. Afterward, the data still requires validation.

Example:

~~~java
public record CreateProductRequest(
    @Min(1) int quantity,
    @DecimalMin("0.01") BigDecimal price
) {}
~~~

JSON:

~~~json
{
  "quantity": 0,
  "price": 0
}
~~~

Both values can bind successfully. Bean Validation checks whether quantity and price satisfy constraints.

Normalization is yet another step. For instance, trimming whitespace from product codes, canonicalizing emails, or normalizing currency codes. Do not use coercion for these operations because coercion happens at the binding layer and does not fully express business semantics.

A pipeline can be organized as:

~~~text
JSON bytes
    |
    v
JSON parsing
    |
    v
Type coercion / databinding
    |
    v
Bean Validation
    |
    v
Business validation
    |
    v
Normalization / domain mapping
    |
    v
Business operation
~~~

Depending on architecture, normalization may occur before or during domain mapping. What matters is keeping the steps distinct and not letting Jackson silently decide business rules.

## 13. Organizing Strict and Compatible Configurations

An application may need two policies:

- Strict: requires exact JSON types, rejecting out-of-contract conversions.
- Compatible: accepts explicitly defined input variants for integrating legacy systems.

Example strict configuration:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();

strictMapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);

strictMapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
~~~

A compatibility mapper can retain or configure specific conversions permitted by a legacy contract. Do not oversimplify into "strict is good, compatible is bad". A legacy API with real clients sending numeric strings may need compatibility during a transition period.

If relaxing a policy, scope it to the endpoint/partner, record metrics or logs on legacy-shaped payloads, set a support deadline, and plan deprecation. Do not enable permissive mode application-wide just to fix one integration.

## 14. Notes When Upgrading Jackson Versions

Coercion behavior and configuration APIs can change or be refined across versions. When upgrading Jackson:

1. Review release notes and migration notes for the version line.
2. Verify BOM alignment across core, databind, and modules.
3. Run contract fixtures for all key input shapes.
4. Check compatibility features such as ACCEPT_FLOAT_AS_INT, ACCEPT_SINGLE_VALUE_AS_ARRAY, and unknown enum handling.
5. Inspect CoercionConfig by logical type and specific class.
6. Review changes in Spring Boot dependency management if upgrading via Boot.
7. Document intentional contract changes.

Do not rely on Jackson defaults as contract documentation. Defaults can differ between versions or be altered by frameworks. If an input shape must be accepted or rejected, configure and test it explicitly.

## 15. Coercion Contract Design Checklist

- [ ] Listed valid JSON types for every field.
- [ ] Decided whether numeric strings are accepted.
- [ ] Decided whether floats can convert to integers.
- [ ] Decided whether empty strings are treated as null/empty.
- [ ] Specified whether scalars are accepted as single-element collections.
- [ ] Specified whether unknown enum values are rejected or fall back.
- [ ] Agreed on date/time formats and timezones.
- [ ] Distinguished coercion from Bean Validation and normalization.
- [ ] Configured by LogicalType or specific type within the required scope.
- [ ] Wrote tests for both accepted and rejected inputs.
- [ ] Added fixtures protecting published contracts.
- [ ] Reran contract tests when upgrading Jackson or Spring Boot.

Type conversion policy is part of the data contract because it determines how the application interprets client payloads. Define permitted input shapes, configure coercion within the narrowest necessary scope, and lock behavior down with contract tests. That way, library upgrades or configuration tweaks will not silently alter the meaning of requests.
