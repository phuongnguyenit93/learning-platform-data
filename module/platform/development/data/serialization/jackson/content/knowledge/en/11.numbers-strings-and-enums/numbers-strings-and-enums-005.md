# Handling Non-Finite Numeric Values by Format and Configuration

Java can represent non-finite numeric values such as `NaN`, `Double.POSITIVE_INFINITY`, and `Double.NEGATIVE_INFINITY` using `double` or `float`. These values can arise from calculations such as dividing a floating-point number by 0, taking the square root of a negative number, or performing an overflowing arithmetic operation.

Standard JSON does not define `NaN`, `Infinity`, or `-Infinity` as number values. Therefore, when using Jackson to convert Java data to JSON or read JSON into `Double`/`Float`, you must understand the parser and generator policies. A value may be valid in Java yet cannot be represented as a standard JSON number.

In the **Numbers, Strings, and Enums** chapter of Data Serialization Jackson, this topic relates directly to cross-system interoperability: Jackson can write non-finite values as quoted strings under its default configuration, and the parser can be configured to accept extended tokens outside standard JSON. Public APIs should explicitly decide how to handle these values instead of relying on implicit coercion.

## 1. NaN and Infinity in Java

The floating-point types `double` and `float` have special values:

| Java Value | Meaning |
|---|---|
| `Double.NaN` | Not a Number, a result that is not a finite real number. |
| `Double.POSITIVE_INFINITY` | Positive infinity. |
| `Double.NEGATIVE_INFINITY` | Negative infinity. |
| `Float.NaN` | NaN at `float` precision. |
| `Float.POSITIVE_INFINITY` | Positive infinity for type `float`. |
| `Float.NEGATIVE_INFINITY` | Negative infinity for type `float`. |

Certain operations can produce these values:

```java
double positiveInfinity = 1.0 / 0.0;
double negativeInfinity = -1.0 / 0.0;
double notANumber = 0.0 / 0.0;
double invalidRoot = Math.sqrt(-1.0);

System.out.println(positiveInfinity); // Infinity
System.out.println(negativeInfinity); // -Infinity
System.out.println(notANumber);       // NaN
System.out.println(invalidRoot);      // NaN
```

Not every division by 0 in Java produces Infinity. Integer division by 0 throws `ArithmeticException`; the examples above use `double` operands, so they follow floating-point rules.

You can check whether a value is finite with:

```java
double value = calculateMeasurement();

if (!Double.isFinite(value)) {
    throw new IllegalArgumentException("Measurement must be finite");
}
```

`Double.isFinite()` returns `false` for NaN and both Infinity values. `Float.isFinite()` provides the same check for `float`. This is a useful check before persisting, performing further calculations, or generating JSON.

## 2. Standard JSON does not have NaN or Infinity numbers

Valid JSON number forms include integers, decimals, and exponent notation, for example:

```json
{
  "integer": 12,
  "decimal": 12.75,
  "exponent": 1.25e6,
  "negative": -0.5
}
```

The following tokens are not standard JSON:

```text
NaN
Infinity
-Infinity
```

Some libraries or systems may accept these tokens as extensions, but the JSON specification does not define them as numbers. If sent to a strict JSON-compliant parser, the data will be rejected.

Those names can be represented as JSON strings:

```json
{
  "measurement": "NaN",
  "upperBound": "Infinity",
  "lowerBound": "-Infinity"
}
```

This is valid JSON, but the values have become **strings**, no longer JSON numbers. Clients must understand the special string contract and convert them themselves if they want to produce corresponding numeric values.

## 3. How does Jackson write NaN and Infinity?

Jackson has serializers for `Double` and `Float`. When encountering non-finite values, the default generator typically writes them as quoted strings, such as `"NaN"`, `"Infinity"`, or `"-Infinity"`. This keeps the output valid JSON.

Example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.LinkedHashMap;
import java.util.Map;

ObjectMapper mapper = new ObjectMapper();

Map<String, Double> metrics = new LinkedHashMap<>();
metrics.put("normal", 12.5);
metrics.put("notAvailable", Double.NaN);
metrics.put("unbounded", Double.POSITIVE_INFINITY);

String json = mapper.writeValueAsString(metrics);
System.out.println(json);
```

Output looks like:

```json
{
  "normal": 12.5,
  "notAvailable": "NaN",
  "unbounded": "Infinity"
}
```

The key point to note is that the last two properties have the JSON string type. A client expecting every value in `metrics` to be a number may not be able to process them in the same way.

### 3.1. Feature controlling writing behavior

In Jackson Core, the traditional feature is:

```java
JsonGenerator.Feature.QUOTE_NON_NUMERIC_NUMBERS
```

This feature determines whether non-finite floating-point values are enclosed in quotes when written. It is typically enabled by default to avoid generating tokens outside standard JSON.

Example of enabling explicitly:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.getFactory().enable(
        JsonGenerator.Feature.QUOTE_NON_NUMERIC_NUMBERS
);
```

In newer Jackson 2 versions, you may encounter the corresponding configuration API in `JsonWriteFeature`:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(JsonWriteFeature.WRITE_NAN_AS_STRINGS)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Feature names and configuration locations may differ by Jackson version. Check the API of the dependency version you are using. Whether using the old or new name, the meaning remains writing non-finite values as JSON strings.

### 3.2. Why shouldn't quoting be disabled to write bare tokens?

If `QUOTE_NON_NUMERIC_NUMBERS` (or the corresponding feature) is disabled, the generator may write:

```text
{"value":NaN}
```

This is not standard JSON. A strict parser on the receiving end may reject the entire document. Only use this approach when both communicating sides explicitly agree on a non-standard extension and the receiving system definitely supports it. For REST APIs or cross-platform data exchange, keep output compliant with standard JSON.

Do not confuse `QUOTE_NON_NUMERIC_NUMBERS` with features that write all numbers as strings. This feature only applies to non-finite floating-point values; finite numbers are still written as JSON numbers.

## 4. How does Jackson read NaN and Infinity tokens?

By default, the Jackson parser rejects tokens outside standard JSON such as `NaN`, `Infinity`, and `-Infinity`. For example:

```java
String json = "{\"value\": NaN}";
Measurement measurement = mapper.readValue(json, Measurement.class);
```

Without enabling the extension feature, the parser typically throws `JsonParseException` because `NaN` is not a valid JSON token.

### 4.1. Allowing non-finite tokens with `JsonReadFeature`

In Jackson 2.10 and later, you can enable `JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS` when building `JsonFactory`:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.json.JsonReadFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .enable(JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Then the parser can accept these extended tokens and map them into the appropriate floating-point type:

```java
public class Measurement {
    private double value;

    public double getValue() {
        return value;
    }

    public void setValue(double value) {
        this.value = value;
    }
}

Measurement result = mapper.readValue(
        "{\"value\": NaN}",
        Measurement.class
);

System.out.println(Double.isNaN(result.getValue())); // true
```

In older versions, Jackson has the corresponding feature `JsonParser.Feature.ALLOW_NON_NUMERIC_NUMBERS`. The older API may be marked deprecated in newer versions; prefer `JsonReadFeature` when supported by your version.

### 4.2. Allowing reading does not make the data standard JSON

`ALLOW_NON_NUMERIC_NUMBERS` expands the grammar accepted by the parser. It does not turn `NaN` or `Infinity` into standard JSON numbers. Another system using a strict parser may still reject that data.

Only enable this feature when input comes from a controlled source and the data contract permits extended tokens. For public requests, it is normally better to require clients to send standard JSON and use an agreed-upon representation if non-finite states need to be expressed.

## 5. Handling non-finite values before serialization

If the API contract requires a field to always be a finite JSON number, the clearest approach is to validate the value in the application layer before calling Jackson.

```java
public record SensorReading(String sensorId, Double value) {
    public void validate() {
        if (value != null && !Double.isFinite(value)) {
            throw new IllegalArgumentException(
                    "value must be a finite number"
            );
        }
    }
}
```

When preparing the response:

```java
SensorReading reading = sensorService.read(sensorId);
reading.validate();

String json = mapper.writeValueAsString(reading);
```

Validating upfront causes errors to surface at the business boundary with clear messages, rather than relying on the generator converting values to strings or writing extended tokens. In real applications, you can use Bean Validation with a custom `@Finite` constraint for `Double`/`Float`, or validate in the service/domain model.

### 5.1. Choosing an alternative policy explicitly

Not every application wants to reject the data. Depending on business semantics, you can:

- **Reject:** throw a validation error if the value is non-finite.
- **Represent status separately:** replace the value with an enum or status field such as `"status": "UNAVAILABLE"`.
- **Use null:** only when the contract explicitly defines null as meaning no measurement; do not silently turn Infinity or NaN into null.
- **Use string:** only when the API explicitly defines special values like `"NaN"` and `"Infinity"` as sentinel strings.

Example of representing measurement and status separately:

```java
public record MeasurementResponse(
        Double value,
        String status
) {
    public static MeasurementResponse from(double value) {
        if (Double.isNaN(value)) {
            return new MeasurementResponse(null, "NOT_A_NUMBER");
        }
        if (value == Double.POSITIVE_INFINITY) {
            return new MeasurementResponse(null, "ABOVE_RANGE");
        }
        if (value == Double.NEGATIVE_INFINITY) {
            return new MeasurementResponse(null, "BELOW_RANGE");
        }
        return new MeasurementResponse(value, "OK");
    }
}
```

The JSON output keeps `value` as a finite number or null and uses `status` to describe the reason:

```json
{
  "value": null,
  "status": "NOT_A_NUMBER"
}
```

This is a clearer contract than leaving clients to guess what a special string means.

## 6. `BigDecimal` does not represent NaN or Infinity

`BigDecimal` only represents finite decimal values. You cannot construct:

```java
new BigDecimal("NaN");
new BigDecimal("Infinity");
```

These expressions throw `NumberFormatException`. If business logic needs to represent an undefined or out-of-range state, use a different model type instead of trying to store special values in `BigDecimal`.

For example, a wrapper can be used:

```java
public record DecimalMeasurement(
        BigDecimal value,
        MeasurementStatus status
) {
}

public enum MeasurementStatus {
    VALID,
    NOT_AVAILABLE,
    ABOVE_RANGE,
    BELOW_RANGE
}
```

When `status` is `VALID`, `value` holds a finite `BigDecimal`. For other statuses, `value` may be null according to the defined contract. This avoids mixing arithmetic concepts with measurement status.

## 7. Distinguishing NaN from null and special strings

The following three forms have different meanings:

```json
{"value": null}
```

```json
{"value": "NaN"}
```

```text
{"value": NaN}
```

| Representation | Standard JSON? | JSON Type | Meaning |
|---|---|---|---|
| `null` | Yes | Null | No value according to contract. |
| `"NaN"` | Yes | String | A string with content `NaN`; requires a separate convention if used as a sentinel. |
| `NaN` | No | No standard JSON type counterpart | Extended token that some parsers may accept. |

Do not use these three forms interchangeably without defining their business semantics. For example, null may mean the device has not sent a measurement yet, whereas NaN may mean an undefined calculation. If two states need to be distinguished, model them with a separate status field.

## 8. Impact on clients and integrated systems

A client may process JSON numbers according to its language's own rules. If Jackson writes `"NaN"`, the client receives a string and cannot treat it as a number without conversion. If the server writes an unquoted `NaN` token, a strict parser may reject the entire document.

In JavaScript, `JSON.parse()` does not accept bare `NaN` or `Infinity` tokens. JavaScript has `NaN` and `Infinity` values at runtime, but `JSON.stringify()` has its own rule: non-finite values in objects are normally converted to `null`. Consequently, round-tripping between Java and JavaScript can lose distinctions between states if the API does not model them explicitly.

When integrating across multiple languages, define a schema for fields that may be non-finite. For example:

```json
{
  "value": 12.5,
  "status": "OK"
}
```

or:

```json
{
  "value": null,
  "status": "NOT_AVAILABLE"
}
```

The contract can restrict `value` to a finite number or null and restrict `status` to a published enum. This is easier to validate and more compatible than extended tokens.

## 9. Testing Jackson's behavior

When an API has `Double` or `Float` properties, test both finite and non-finite values to verify mapper configuration.

Example testing that the default serializer writes NaN as a string:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class NonFiniteNumberTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void nonFiniteDoubleIsWrittenAsJsonStringByDefault() throws Exception {
        String json = mapper.writeValueAsString(Double.NaN);
        JsonNode node = mapper.readTree(json);

        assertTrue(node.isTextual());
        assertEquals("NaN", node.asText());
    }

    @Test
    void finiteDoubleRemainsJsonNumber() throws Exception {
        String json = mapper.writeValueAsString(12.5d);
        JsonNode node = mapper.readTree(json);

        assertTrue(node.isNumber());
        assertEquals(12.5d, node.doubleValue());
    }
}
```

If the application enables `ALLOW_NON_NUMERIC_NUMBERS`, include tests for both the extended parser and the strict parser to avoid accidentally applying the setting to APIs not permitted to accept these tokens. Tests should target the actual mapper injected by the application, not just a default mapper created separately inside a test.

## 10. Choosing configuration by data contract

| Need | Appropriate handling |
|---|---|
| Only accept standard JSON | Do not enable `ALLOW_NON_NUMERIC_NUMBERS`; verify `Double`/`Float` finiteness before writing. |
| Output must always be a finite JSON number | Reject NaN/Infinity in validation or a custom serializer. |
| Need to write special values as strings | Keep non-numeric numbers quoted and explicitly publish sentinel strings in the schema. |
| Read NaN/Infinity tokens from an agreed legacy system | Enable `JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS` on a dedicated mapper for that integration. |
| Need to distinguish missing measurement from undefined calculation | Use null/status or an explicit status enum. |
| Data requires decimal precision | Use `BigDecimal`; model out-of-range states separately. |

NaN and Infinity are valid values for Java floating-point types, but they are not standard JSON numbers. Jackson provides dedicated features for writing them as strings and allowing the parser to read extended tokens. For data-exchange APIs, decide explicitly whether to accept these values, check `Double.isFinite()` or `Float.isFinite()` at appropriate boundaries, and model special states with an explicit JSON contract so clients in other languages can handle them consistently.
