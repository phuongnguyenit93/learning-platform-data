# Designing a Deserializer for Value Types with Multiple Representations

An API sometimes receives the same data meaning in multiple JSON forms. A coordinate might be sent as an object with named fields, an array of two numbers, or a compact string such as `"10.7626,106.6602"`. An identifier might appear as a string or a number; a duration might be represented as seconds or an object with units. When the target Java type needs to normalize those forms into a single value object, a custom deserializer is the appropriate place to define the conversion rules.

Jackson comes with built-in coercions and annotations for simple conversions. However, when inputs have multiple distinct **token shapes**, have specific required/optional rules, and require semantic validation, a `JsonDeserializer<T>` provides clear control over reading.

In the **Custom Deserializers** chapter of Jackson Data Serialization, the focus is on designing a deserializer with an explicit input contract: defining which JSON forms are accepted, reading the current token accurately, validating data, reporting contextual errors, and producing a unified Java type. A deserializer should accept exactly the documented shapes rather than trying to guess every string or structure a client might send.

## 1. One Value, Multiple JSON Shapes

Suppose the application needs a `GeoPoint` type representing geographic coordinates. Three input representations may be defined:

**Object form:**

```json
{
  "latitude": 10.7626,
  "longitude": 106.6602
}
```

**Array form:**

```json
[10.7626, 106.6602]
```

**Compact string form:**

```json
"10.7626,106.6602"
```

All three forms represent the same value: latitude `10.7626`, longitude `106.6602`. The Java domain model does not need to keep three different types. It only needs one `GeoPoint`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record GeoPoint(BigDecimal latitude, BigDecimal longitude) {
    private static final BigDecimal MIN_LATITUDE = new BigDecimal("-90");
    private static final BigDecimal MAX_LATITUDE = new BigDecimal("90");
    private static final BigDecimal MIN_LONGITUDE = new BigDecimal("-180");
    private static final BigDecimal MAX_LONGITUDE = new BigDecimal("180");

    public GeoPoint {
        Objects.requireNonNull(latitude, "latitude is required");
        Objects.requireNonNull(longitude, "longitude is required");

        if (latitude.compareTo(MIN_LATITUDE) < 0
                || latitude.compareTo(MAX_LATITUDE) > 0) {
            throw new IllegalArgumentException("latitude must be between -90 and 90");
        }
        if (longitude.compareTo(MIN_LONGITUDE) < 0
                || longitude.compareTo(MAX_LONGITUDE) > 0) {
            throw new IllegalArgumentException("longitude must be between -180 and 180");
        }
    }
}
```

`BigDecimal` is used to preserve decimal values as provided in the input, avoiding conversion through `double` which can introduce binary floating-point error. The value object's constructor protects invariants itself, so objects created from Java code must also obey the same coordinate bounds.

## 2. When Should You Write a Custom Deserializer?

Before writing code, determine whether the input shapes can be handled with built-in Jackson configuration.

| Need | Approach to Consider |
|---|---|
| Only renaming a JSON property | `@JsonProperty` or naming strategy |
| A property has a custom date/time format | `@JsonFormat` if the format is supported |
| Simple scalar conversion between string and number | Coercion or default deserializer |
| A value has multiple token shapes, e.g., object/array/string | Custom `JsonDeserializer<T>` |
| Validating multiple fields together | Custom deserializer or bind DTO then validate at the appropriate layer |
| Conversion rule depends on per-property annotation/config | Consider `ContextualDeserializer` |
| Dynamic JSON needing inspection/editing before creating target type | Tree Model or Streaming API at the caller layer |

A custom deserializer fits when the rule is a stable part of the value type itself. If each endpoint requires a different interpretation, consider creating separate DTO/value types or using contextual configuration. Avoid cramming every API policy into a single global deserializer.

## 3. Understanding the Current Token Before Reading

`JsonDeserializer<T>` receives a `JsonParser` positioned at the starting token of the value to convert. The deserializer needs to inspect `p.currentToken()` to see whether JSON provides an object, array, string, or scalar.

For the three forms of `GeoPoint`, the first token will be:

| JSON | First Token of the Value |
|---|---|
| `{"latitude":10.7,"longitude":106.6}` | `START_OBJECT` |
| `[10.7,106.6]` | `START_ARRAY` |
| `"10.7,106.6"` | `VALUE_STRING` |
| `null` | `VALUE_NULL` (usually handled separately by Jackson before `deserialize()`) |
| `10.7` | `VALUE_NUMBER_FLOAT` |

The deserializer must consume the exact scope of its value. If the value is an object, it reads up to `END_OBJECT`; if an array, up to `END_ARRAY`; if a scalar, it reads the current value. Upon completion, the parser must be left at the exact position so Jackson can continue reading the next property or element.

## 4. Implementing a Deserializer for Object, Array, and String

The example below extends `StdDeserializer<GeoPoint>`. The input rules are clearly defined:

- Object must contain both `latitude` and `longitude`.
- Each coordinate in the object may be a JSON number or a decimal string.
- Array must contain exactly two elements in the order `[latitude, longitude]`.
- String must contain exactly two decimal numbers separated by a single comma.
- Unknown fields, duplicate fields, missing coordinates, empty values, or other tokens are rejected.
- Coordinates are bounds-checked by the `GeoPoint` constructor.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Set;

public final class GeoPointDeserializer extends StdDeserializer<GeoPoint> {
    public GeoPointDeserializer() {
        super(GeoPoint.class);
    }

    @Override
    public GeoPoint deserialize(JsonParser p, DeserializationContext ctxt)
            throws IOException {
        JsonToken token = p.currentToken();

        if (token == JsonToken.START_OBJECT) {
            return readObject(p);
        }
        if (token == JsonToken.START_ARRAY) {
            return readArray(p);
        }
        if (token == JsonToken.VALUE_STRING) {
            return readCompactString(p);
        }

        throw JsonMappingException.from(
                p,
                "GeoPoint must be an object, a two-element array, or a comma-separated string"
        );
    }

    private GeoPoint readObject(JsonParser p) throws IOException {
        BigDecimal latitude = null;
        BigDecimal longitude = null;
        Set<String> seen = new HashSet<>();

        JsonToken token;
        while ((token = p.nextToken()) != JsonToken.END_OBJECT) {
            if (token == null) {
                throw JsonMappingException.from(p, "Unexpected end of GeoPoint object");
            }
            if (token != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(p, "Expected a GeoPoint property name");
            }

            String fieldName = p.currentName();
            if (!seen.add(fieldName)) {
                throw JsonMappingException.from(
                        p,
                        "Duplicate GeoPoint property: " + fieldName
                );
            }

            JsonToken valueToken = p.nextToken();
            if (valueToken == null) {
                throw JsonMappingException.from(
                        p,
                        "Missing value for GeoPoint property: " + fieldName
                );
            }

            switch (fieldName) {
                case "latitude" -> latitude = readDecimal(p, "latitude");
                case "longitude" -> longitude = readDecimal(p, "longitude");
                default -> throw JsonMappingException.from(
                        p,
                        "Unknown GeoPoint property: " + fieldName
                );
            }
        }

        return createPoint(latitude, longitude, p);
    }

    private GeoPoint readArray(JsonParser p) throws IOException {
        JsonToken token = p.nextToken();
        if (token == null || token == JsonToken.END_ARRAY) {
            throw JsonMappingException.from(p, "GeoPoint array must contain latitude and longitude");
        }
        BigDecimal latitude = readDecimal(p, "latitude");

        token = p.nextToken();
        if (token == null || token == JsonToken.END_ARRAY) {
            throw JsonMappingException.from(p, "GeoPoint array is missing longitude");
        }
        BigDecimal longitude = readDecimal(p, "longitude");

        token = p.nextToken();
        if (token != JsonToken.END_ARRAY) {
            throw JsonMappingException.from(p, "GeoPoint array must contain exactly two values");
        }

        return createPoint(latitude, longitude, p);
    }

    private GeoPoint readCompactString(JsonParser p) throws IOException {
        String text = p.getText().trim();
        String[] parts = text.split(",", -1);
        if (parts.length != 2) {
            throw JsonMappingException.from(
                    p,
                    "GeoPoint string must have the form 'latitude,longitude'"
            );
        }

        BigDecimal latitude = parseDecimal(parts[0].trim(), "latitude", p);
        BigDecimal longitude = parseDecimal(parts[1].trim(), "longitude", p);
        return createPoint(latitude, longitude, p);
    }

    private BigDecimal readDecimal(JsonParser p, String coordinateName)
            throws IOException {
        JsonToken token = p.currentToken();

        if (token == JsonToken.VALUE_NUMBER_INT || token == JsonToken.VALUE_NUMBER_FLOAT) {
            return p.getDecimalValue();
        }
        if (token == JsonToken.VALUE_STRING) {
            return parseDecimal(p.getText().trim(), coordinateName, p);
        }

        throw JsonMappingException.from(
                p,
                coordinateName + " must be a JSON number or a decimal string"
        );
    }

    private BigDecimal parseDecimal(
            String text,
            String coordinateName,
            JsonParser p
    ) throws JsonMappingException {
        if (text.isEmpty()) {
            throw JsonMappingException.from(p, coordinateName + " must not be empty");
        }

        try {
            return new BigDecimal(text);
        } catch (NumberFormatException ex) {
            throw JsonMappingException.from(
                    p,
                    coordinateName + " is not a valid decimal number: " + text
            );
        }
    }

    private GeoPoint createPoint(
            BigDecimal latitude,
            BigDecimal longitude,
            JsonParser p
    ) throws JsonMappingException {
        if (latitude == null) {
            throw JsonMappingException.from(p, "GeoPoint is missing required property 'latitude'");
        }
        if (longitude == null) {
            throw JsonMappingException.from(p, "GeoPoint is missing required property 'longitude'");
        }

        try {
            return new GeoPoint(latitude, longitude);
        } catch (IllegalArgumentException ex) {
            throw JsonMappingException.from(p, ex.getMessage());
        }
    }
}
```

The deserializer handles the three token shapes with three separate methods. Each method returns the same `GeoPoint`, so downstream layers do not need to know whether the client sent an object, array, or string.

### 4.1. Why Does an Object Need Field Order Independence and Duplicate Checking?

JSON objects do not enforce property order. `longitude` may appear before `latitude`; the code uses temporary variables so it does not depend on order. `Set<String>` records seen names to reject duplicate keys. This is an explicit policy for a value object; if strict duplicate detection is already enabled on `JsonFactory`, the parser can also detect duplicate properties earlier.

Checking for duplicate fields is useful because different parsers or intermediaries may pick the first value, the last value, or report an error. For data controlling behavior, results should not depend on how each party handles duplicate keys.

### 4.2. Why Must the Array Have Exactly Two Elements?

Arrays are ordered, so the contract must specify that the first element is latitude and the second is longitude. If an array has one element, data is missing; if it has three elements, it is unclear what the third element means. Rejecting malformed shapes helps catch clients sending the wrong format.

The deserializer must also ensure the parser consumes through `END_ARRAY` for valid values. When a third element is present, the code raises an error rather than silently dropping the extra value.

### 4.3. Why Avoid an Intermediate `double`?

`JsonParser.getDecimalValue()` reads numeric tokens as `BigDecimal`. For strings, `new BigDecimal(text)` parses the decimal text directly. Do not convert via `getDoubleValue()` and `BigDecimal.valueOf()`, as doing so can lose precision already present in the JSON.

## 5. Binding the Deserializer to the Java Type

There are two common ways to make Jackson use a custom deserializer.

### 5.1. Binding with `@JsonDeserialize`

Place the annotation on the value type:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import java.math.BigDecimal;

@JsonDeserialize(using = GeoPointDeserializer.class)
public record GeoPoint(BigDecimal latitude, BigDecimal longitude) {
    // Compact constructor with invariant validation as shown above.
}
```

Every property of type `GeoPoint` is then handled by this deserializer unless overridden at a more specific location according to Jackson rules. This fits when having multiple representations is a general property of the `GeoPoint` type.

You can place the annotation on a single property if only that property needs special rules:

```java
public record DeliveryRequest(
        @JsonDeserialize(using = GeoPointDeserializer.class)
        GeoPoint destination
) {
}
```

### 5.2. Registering with `SimpleModule`

If you do not want annotations in domain classes or cannot modify the source class, register the deserializer through a module:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule geoModule = new SimpleModule();
geoModule.addDeserializer(GeoPoint.class, new GeoPointDeserializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(geoModule);
```

A module fits when you want to centralize Jackson configuration at the composition root, or when the same Java type needs different reading rules across mappers dedicated to different integrations.

Do not both register via a module and annotate the same type without a specific reason. Pick one clear owner to avoid confusion if annotation/module precedence changes with configuration.

## 6. Using in DTOs, Collections, and Generic Wrappers

Once registered, `GeoPoint` can be used like any normal Java type:

```java
public record DeliveryRequest(
        String orderId,
        GeoPoint destination
) {
}
```

All three JSON inputs below can map to the `destination` property:

```json
{"orderId":"ORD-1","destination":{"latitude":10.7626,"longitude":106.6602}}
```

```json
{"orderId":"ORD-1","destination":[10.7626,106.6602]}
```

```json
{"orderId":"ORD-1","destination":"10.7626,106.6602"}
```

The deserializer is also used for collection elements:

```java
List<GeoPoint> points = mapper.readValue(
        json,
        new TypeReference<List<GeoPoint>>() {}
);
```

Or map values:

```java
Map<String, GeoPoint> locations = mapper.readValue(
        json,
        new TypeReference<Map<String, GeoPoint>>() {}
);
```

With a generic wrapper:

```java
ApiEnvelope<List<GeoPoint>> response = mapper.readValue(
        json,
        new TypeReference<ApiEnvelope<List<GeoPoint>>>() {}
);
```

`TypeReference` preserves the container's generic type; the custom deserializer is invoked for each `GeoPoint` value. The two mechanisms solve separate concerns: the generic type identifies where `GeoPoint` appears, and the deserializer decides how to turn the tokens at that position into an object.

## 7. Deciding the Policy for JSON Null and Missing Fields

Null, missing fields, and empty strings are three distinct cases:

```json
{"destination": null}
```

```json
{}
```

```json
{"destination": ""}
```

For a reference property like `GeoPoint`, Jackson normally handles JSON `null` via the deserializer's `getNullValue()` (or context default), rather than calling `deserialize()` as it does for object/array/string. In the example above, null is accepted and the property receives Java `null`.

A missing field does not invoke the deserializer for that property; the result depends on the constructor/creator, field default value, or DTO validation. If `destination` is required, express that via Bean Validation or constructor/domain validation, such as `@NotNull`.

An empty string is a `VALUE_STRING` and enters `deserialize()`. The deserializer above rejects it because it does not have two coordinates. Do not automatically turn an empty string into null unless the API contract explicitly defines that behavior.

If the type must not allow null, you can override `getNullValue()` to throw a mapping error instead of returning null. Choose the policy according to the semantics of the value object and apply it consistently across all properties using that type.

## 8. Unknown Fields: Reject or Ignore?

Example object:

```json
{
  "latitude": 10.7626,
  "longitude": 106.6602,
  "altitude": 12
}
```

The sample deserializer rejects `altitude` because `GeoPoint` has only two components. This is a strict choice: if a client sends a misspelled name or confuses schemas, the error surfaces immediately.

If the contract needs forward compatibility and allows ignoring extension properties, the `default` branch can use:

```java
default -> p.skipChildren();
```

At this point the parser is positioned at the start token of the unknown field's value. `skipChildren()` skips any nested object/array; for scalars, the call is a no-op. Then the loop continues reading the next field.

Do not choose to ignore unknowns merely to avoid errors. If an unknown field could affect the meaning of the coordinate, ignoring it can cause data to be misinterpreted. Whether the policy is strict or tolerant must be part of the contract.

## 9. Reporting Contextual Errors with `JsonMappingException`

A custom deserializer should report errors according to the specific problem:

- Root token is not a supported object, array, or string.
- Object is missing `latitude` or `longitude`.
- An unknown or duplicate property is present.
- Array does not have exactly two elements.
- A coordinate is a boolean, object, or null instead of a valid number/string.
- A string cannot be parsed as a decimal number.
- A value is outside the latitude/longitude range.

In the example, `JsonMappingException.from(parser, message)` creates a mapping error tied to the parser's location. When the deserializer is called for a property nested inside a DTO, Jackson can attach the property path to the exception so the error message has fuller context.

Do not catch every `Exception` and return `null`. That turns invalid data into a missing value, hides input errors, and makes it hard for business layers to distinguish causes. Only catch specific exceptions that need conversion, preserve cause details, and throw an appropriate mapping exception.

At a REST API boundary, mapping errors can be translated into `400 Bad Request` with an appropriate error code/field path. Do not return stack traces or internal details to the client.

## 10. Keeping JSON Output in One Canonical Form

A deserializer may accept multiple input forms, yet the serializer should still emit a single canonical form. With `GeoPoint` as a record, Jackson's default serializer writes:

```json
{
  "latitude": 10.7626,
  "longitude": 106.6602
}
```

Consequently, all three inputs:

```json
"10.7626,106.6602"
```

```json
[10.7626, 106.6602]
```

```json
{"latitude":10.7626,"longitude":106.6602}
```

when read into `GeoPoint` and written back out, all become the standard object form. This yields a useful rule:

**Read flexibly according to published aliases/shapes; write consistently in one canonical representation.**

Canonical output ensures new clients do not have to support every legacy format, schema documentation stays clearer, and contract tests remain more stable. Only write a custom serializer if the record's default serializer does not produce the chosen canonical form.

## 11. When Both a Custom Serializer and Deserializer Are Needed

A custom deserializer controls only the reading direction. If output requires a non-default format, you can also write a `JsonSerializer<GeoPoint>`.

For example, if a contract mandates writing coordinates as an array:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;

public final class GeoPointArraySerializer extends JsonSerializer<GeoPoint> {
    @Override
    public void serialize(
            GeoPoint value,
            JsonGenerator generator,
            SerializerProvider serializers
    ) throws IOException {
        generator.writeStartArray();
        generator.writeNumber(value.latitude());
        generator.writeNumber(value.longitude());
        generator.writeEndArray();
    }
}
```

Both annotations can be attached:

```java
@JsonDeserialize(using = GeoPointDeserializer.class)
@JsonSerialize(using = GeoPointArraySerializer.class)
public record GeoPoint(BigDecimal latitude, BigDecimal longitude) {
    // Invariant validation.
}
```

Then input still accepts object/array/string, while output is always an array. However, consider consumers: if the canonical output is an array, the latitude/longitude order must be clearly documented. Without size constraints or legacy contract reasons, an object with named fields is usually more readable and less error-prone.

## 12. Using the Tree Model Instead of Manual Token Management When Appropriate

Not every custom deserializer needs a manual token loop. If logic relies heavily on inspecting a small structure, you can read the value into a `JsonNode` and handle each shape:

```java
@Override
public GeoPoint deserialize(JsonParser p, DeserializationContext ctxt)
        throws IOException {
    JsonNode node = p.getCodec().readTree(p);

    if (node.isObject()) {
        JsonNode latitude = node.get("latitude");
        JsonNode longitude = node.get("longitude");
        // Check fields, types, and create GeoPoint.
    } else if (node.isArray()) {
        // Check for exactly two elements.
    } else if (node.isTextual()) {
        // Parse compact string.
    }

    throw JsonMappingException.from(p, "Unsupported GeoPoint representation");
}
```

A tree-based deserializer is easy to write when you need order-independent field access or many checks. In return, it creates an intermediate node tree for the value being read. For small values like `GeoPoint`, the cost is usually negligible; for deeply nested or very large payloads, streaming tokens can save allocations.

When using the Tree Model, still distinguish `node.get("field") == null` (missing field), `NullNode` (field has JSON null), and wrong-type nodes. Do not call `asDouble()` and accept a default when a node is not a number if the contract requires strict types.

## 13. Per-Property Deserializers and `ContextualDeserializer`

One Java type may be used in two properties with different rules. For example, `GeoPoint` in one API allows compact strings, whereas another API accepts only objects and arrays. If behavior genuinely depends on property metadata, you can implement `ContextualDeserializer` to produce variants based on `BeanProperty`.

Do not store mutable configuration flags in a shared deserializer and mutate them per request. Deserializers are often cached and reused; mutable state can cause one request to affect another.

Simpler options are often:

- Create two distinct value types/DTOs if the two contracts differ semantically.
- Use two separate `ObjectMapper`/modules for the two integrations if the rule is mapper-wide.
- Use `ContextualDeserializer` when differences are tied to property annotations or metadata.

When implementing a contextual deserializer, `createContextual()` should return a new immutably configured instance for that property. Never mutate the shared instance.

## 14. Testing Every Supported Representation

A custom deserializer is a parsing contract. Every published JSON form must have a passing test; every invalid form must have a rejection test.

```java
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

class GeoPointDeserializerTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsObjectRepresentation() throws Exception {
        GeoPoint point = mapper.readValue(
                "{\"latitude\":10.7626,\"longitude\":106.6602}",
                GeoPoint.class
        );

        assertEquals(0, point.latitude().compareTo(new BigDecimal("10.7626")));
        assertEquals(0, point.longitude().compareTo(new BigDecimal("106.6602")));
    }

    @Test
    void readsArrayRepresentation() throws Exception {
        GeoPoint point = mapper.readValue("[10.7626,106.6602]", GeoPoint.class);

        assertEquals(new BigDecimal("10.7626"), point.latitude());
        assertEquals(new BigDecimal("106.6602"), point.longitude());
    }

    @Test
    void readsCompactStringRepresentation() throws Exception {
        GeoPoint point = mapper.readValue(
                "\"10.7626, 106.6602\"",
                GeoPoint.class
        );

        assertEquals(new BigDecimal("10.7626"), point.latitude());
        assertEquals(new BigDecimal("106.6602"), point.longitude());
    }

    @Test
    void rejectsArrayWithExtraValue() {
        assertThrows(JsonMappingException.class,
                () -> mapper.readValue("[10.0,20.0,30.0]", GeoPoint.class));
    }

    @Test
    void rejectsOutOfRangeLatitude() {
        assertThrows(JsonMappingException.class,
                () -> mapper.readValue("[91,20]", GeoPoint.class));
    }

    @Test
    void rejectsUnknownObjectProperty() {
        assertThrows(JsonMappingException.class,
                () -> mapper.readValue(
                        "{\"latitude\":10,\"longitude\":20,\"altitude\":5}",
                        GeoPoint.class
                ));
    }
}
```

Tests use `compareTo()` when comparing decimals if scale may differ. `BigDecimal.equals()` checks scale as well, so `10.0` and `10.00` are not equal under `equals()` even though they have the same numeric value.

Beyond testing each representation, you should also test:

- Object fields appearing in both orders.
- Missing latitude or longitude.
- Duplicate fields if parser policy requires rejection.
- Strings with missing/extra commas or empty parts.
- Strings containing letters, `NaN`, `Infinity`, or unpublished formats.
- Root token being boolean, number, or null according to the null policy.
- Boundary coordinates `-90`, `90`, `-180`, `180` and out-of-bounds values.
- The deserializer working inside DTOs, lists, maps, and generic wrappers.
- Serialization always producing canonical output as chosen by the contract.

## 15. Common Design Pitfalls

### 15.1. Accepting Too Many Forms Without a Contract

If a deserializer automatically accepts objects, arrays, strings, numbers, maps, and every other scalar form, clients cannot easily tell which formats are supported long term. List the valid shapes explicitly and reject the rest.

### 15.2. Relying on Field Order in a JSON Object

Object properties have no semantic order. Read each field by name, store into temporary variables, and construct the value object after finishing reading the object.

### 15.3. Failing to Check Extra Elements in an Array

If the contract is a pair `[latitude, longitude]`, arrays with one or three elements must be rejected. Reading the first two elements and ignoring the rest hides client errors.

### 15.4. Converting Numbers Through `double`

For decimal numbers that must preserve precision, use `getDecimalValue()` or parse strings directly into `BigDecimal`.

### 15.5. Catching Errors and Returning Null

Returning null when parsing fails turns invalid data into missing data. Throw `JsonMappingException` with a specific message and preserve error context.

### 15.6. Forgetting the Null Policy

JSON null is usually handled separately via `getNullValue()`. If the type is required, reject null; if nullable, document the semantics. Do not confuse null with missing fields or empty strings.

### 15.7. Letting a Custom Deserializer Mutate Shared State

Deserializers may be cached and used concurrently. Avoid storing current request data in mutable fields. Use local variables and immutable configuration.

### 15.8. Accepting Flexible Input While Letting Output Vary Randomly

Supporting multiple read forms does not mean writing back whichever form the client happened to send. Pick one canonical representation so output stays stable, easy to document, and easy to test.

## 16. Workflow for Designing a Multi-Representation Deserializer

When creating a custom deserializer, follow this sequence:

1. **Identify the single meaning:** all JSON shapes must map to one value object with clear semantics.
2. **Enumerate allowed shapes:** object, array, string, or scalar; describe ordering and field names.
3. **Define null/missing rules:** specify nullability, required fields, and default values if any.
4. **Choose numeric and date/time types:** preserve precision and timezone per contract.
5. **Read tokens safely:** check `currentToken()`, consume the exact value, and do not misalign parser position.
6. **Validate structure:** missing/duplicate/unknown fields, element counts, token types, and formats.
7. **Validate semantics:** ranges, invariants, and relationships between components.
8. **Report mapping errors clearly:** do not swallow exceptions or turn errors into null.
9. **Choose registration method:** type annotation, property annotation, or `SimpleModule`.
10. **Standardize output:** decide the canonical representation and corresponding serializer if needed.
11. **Test thoroughly:** every valid shape, error shapes, null, generic containers, and round-trip.

## 17. Choosing the Technique by Scenario

| Scenario | Solution |
|---|---|
| A value type accepts object, array, and string | `JsonDeserializer<T>` inspecting `JsonToken` |
| Many scalar properties need simple conversion | Coercion or default deserializer |
| Need to read object by field name regardless of order | Token loop or `JsonNode` |
| Need to process small payloads with flexible structural checks | Tree-based custom deserializer |
| Need efficiency for large payloads and explicit parser position | Streaming tokens in a custom deserializer |
| Rules depend on property annotations | `ContextualDeserializer` |
| Cannot modify the value object class | Register via `SimpleModule` |
| Multiple read forms but one stable output | Custom deserializer and default/canonical serializer |
| Need to preserve exact original JSON text/bytes | Store raw input; deserialize then serialize does not preserve original text |

A good custom deserializer turns multiple JSON representations into a unified Java type without losing data meaning. Define allowed shapes up front, read tokens at the right position, validate fields and bounds, preserve numeric precision, distinguish null from missing data, and report mapping errors clearly. Use `@JsonDeserialize` or `SimpleModule` to register at the appropriate scope. Even when input must remain flexible for compatibility, keep output in one canonical representation so the JSON contract stays understandable and stable.
