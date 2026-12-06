# Distinguishing Misconfiguration from Invalid Input Data

When Jackson cannot read JSON into a Java object, the failure can originate from two very different sides: either the payload fails to meet the data contract, or the application configured Jackson improperly for the Java types and wire format in use. Misclassifying these can lead a system to return a 400 error for a server deployment issue, or report a configuration bug when the client genuinely sent invalid data.

For instance, JSON missing a closing brace is a data syntax error. Valid JSON sending an object where the DTO expects an array is an input shape mismatch. Conversely, if the DTO uses `LocalDate` but `ObjectMapper` has not registered the Java Time support module, the payload may be completely valid yet the application still fails to deserialize it. If a class lacks a suitable creator or the mapper registered the wrong serializer, that is usually a configuration or Java model issue.

A reliable way to diagnose is inspecting which stage failed, the specific exception type, the failing property path, how the actual mapper is configured, and whether the same payload parses into a `JsonNode`. Do not jump to conclusions from a single error message or a generic exception name.

## 1. Two root-cause groups to distinguish

Causes can be split into two main groups:

**Invalid input data or contract violations**

- Syntactically invalid JSON: missing commas, quotes, braces, or invalid tokens.
- Truncated JSON during transmission or file reading.
- Wrong root shape: sending an array when the endpoint expects an object.
- Wrong property type: string instead of number, object instead of array.
- Unconvertible value: non-existent enum, wrongly formatted date, out-of-range number.
- Missing required fields, explicit `null`, or unrecognized fields under a strict contract.
- Parseable data that violates business constraints.

**Misconfigured Jackson or invalid Java model**

- Missing required module, such as the Java Time module.
- DTO lacking a suitable constructor, creator, or property visibility.
- Wrong serializer/deserializer registered, or registered on an `ObjectMapper` not actually used by the endpoint.
- Naming strategy, mix-ins, or annotations causing wire names to differ from expectations.
- Coercion, null, unknown-property, or polymorphic-type settings mismatched with the contract.
- Incompatible versions across Jackson artifacts.
- Buggy custom serializer/deserializer implementation.
- Abstract Java type or interface lacking mapping or subtype information.

The boundary between the two groups sometimes depends on the contract. For example, a `status` field receives `"archived"`, while the Java enum has only `ACTIVE` and `INACTIVE`: either the client sent an unsupported value, or the server is running an older DTO than the API version. The exception shows where failure occurred; the schema version and configuration determine which side needs fixing.

## 2. Understanding JSON processing stages

A request typically flows through these steps:

~~~text
Byte / String / InputStream
          |
          v
JSON parsing (Jackson Core)
          |
          v
JsonToken / JsonNode
          |
          v
Databinding (Jackson Databind)
          |
          v
Java object / DTO
          |
          v
Bean Validation
          |
          v
Business logic
~~~

Each stage has characteristic failures:

| Stage | Error examples | Where to investigate |
|---|---|---|
| Source reading | `IOException`, timeout, connection reset | Files, sockets, HTTP framing, transport |
| JSON parsing | `JsonParseException`, `JsonEOFException` | Syntax, encoding, truncated payload |
| Mapping | `MismatchedInputException`, `InvalidFormatException` | Token type, shape, value, and target type |
| Mapping definition | `InvalidDefinitionException` | DTO, creator, serializer, module, configuration |
| Object instantiation | `ValueInstantiationException` | Constructor/factory, inner exception, passed-in data |
| Validation | `ConstraintViolationException` or application validation error | Business constraints after binding |
| Business logic | Domain/service exceptions | Processing rules after object creation |

This is a diagnostic map, not an absolute classification rule. Some exceptions can occur in multiple scenarios. Inspect the root cause, error location, and actual configuration.

## 3. JsonParseException: syntax errors at the parser layer

`JsonParseException` belongs to Jackson Core and typically indicates the parser cannot interpret the input according to JSON syntax.

Missing comma example:

~~~json
{
  "id": 10
  "name": "Linh"
}
~~~

Unterminated string example:

~~~json
{
  "name": "Linh
}
~~~

Invalid token example:

~~~text
{"active": truX}
~~~

These errors happen before Jackson even needs to know the target DTO class. If parsing the same payload with `readTree()` also fails, the issue is very likely syntax or corrupted source bytes.

Catching parse errors:

~~~java
try {
    JsonNode root = mapper.readTree(input);
} catch (JsonParseException exception) {
    // JSON is invalid per parser syntax.
    log.warn("Malformed JSON", exception);
}
~~~

`JsonEOFException` is a kind of `JsonParseException` for cases where the source ends while the parser still needs more data to complete a token or structure. It usually suggests a truncated payload, prematurely closed stream, or a producer that did not finish writing.

Do not turn every `JsonParseException` into "client sent bad JSON" without checking transport. For instance, an uploaded file might be truncated by storage failure, or an HTTP connection might drop mid-transfer. In those cases, investigate the ingestion layer too.

## 4. JsonMappingException: JSON parses, but mapping fails

Once the parser understands the JSON syntax, Databind must map tokens to Java types. Errors in this stage generally fall under `JsonMappingException`.

For example, a DTO expects `quantity` to be an `int`:

~~~java
public record OrderRequest(int quantity) {}
~~~

Input:

~~~json
{
  "quantity": {
    "value": 2
  }
}
~~~

The JSON is valid, yet an object cannot map to `int`. Jackson may throw `MismatchedInputException`, a subclass of `JsonMappingException`.

Another example:

~~~json
{
  "quantity": "two"
}
~~~

The JSON is still syntactically valid, but the string `"two"` cannot convert to `int` under current mapping rules. This is a data mismatch against the target type or coercion policy.

However, if the endpoint was supposed to receive a different DTO where `quantity` is an object, the fault may be the server picking the wrong target type. Therefore, when encountering `JsonMappingException`, verify both the payload and the target type actually used by the endpoint.

## 5. Common exceptions and how to interpret them

| Exception | Usually indicates | What to check |
|---|---|---|
| JsonParseException | Invalid JSON syntax | Tokens, braces, quotes, encoding, EOF |
| JsonEOFException | Source ended too early inside syntax | Truncation, stream, file/message framing |
| MismatchedInputException | Input shape/type incompatible with target type | JSON tokens, DTO/reader target, coercion |
| InvalidFormatException | Value cannot convert to target type | Enum, date, number, format, range |
| UnrecognizedPropertyException | Field not recognized by DTO under strict mode | Field name, DTO version, naming strategy, unknown-field policy |
| InvalidDefinitionException | Jackson has no usable mapping definition | Creator, serializer, abstract type, module, annotations |
| ValueInstantiationException | Constructor/factory/creator failed | Inner cause, constructor validation, input data |
| IOException | Error reading or writing source | Files, network, permissions, stream lifecycle |

Specific exceptions and messages can vary by Jackson version. Do not write business logic depending on a fixed message sentence; prefer exception types, paths, locations, and causes.

## 6. MismatchedInputException: check both data and target type

`MismatchedInputException` usually appears when the input token or structure does not fit the target Java type.

Example expecting an object:

~~~java
public record CustomerRequest(String name) {}
~~~

Yet the client sends:

~~~json
["Linh", "Minh"]
~~~

The parser reads a valid array. Databind cannot map an array into `CustomerRequest` under standard configuration.

Ask three questions:

1. Does the API contract expect an object or an array?
2. Did the client call the right endpoint with the right payload version?
3. Is the endpoint using the right DTO or generic type?

Example target type bug due to lost generics:

~~~java
List<UserResponse> users = mapper.readValue(
    json,
    new TypeReference<List<UserResponse>>() {}
);
~~~

If code replaces this with `List.class`, Jackson loses the `UserResponse` element type information. The result can be `Map`s or generic types, causing errors later during casting. This is a target type declaration bug, not invalid JSON syntax.

Some `MismatchedInputException` errors are clear input mistakes; others expose wrong configuration or target type selection. Verify the contract before concluding.

## 7. InvalidFormatException: right token type, invalid value

`InvalidFormatException` is commonly used when Jackson has read a scalar but cannot convert the value to the target type.

Enum example:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}

public record OrderRequest(OrderStatus status) {}
~~~

Input:

~~~json
{
  "status": "ARCHIVED"
}
~~~

The JSON is valid and `status` is a string, but the enum has no `ARCHIVED` constant. Either the client sent a value outside the contract, or the server is running an outdated enum.

Date example:

~~~java
public record EventRequest(LocalDate eventDate) {}
~~~

Input:

~~~json
{
  "eventDate": "31/12/2026"
}
~~~

If the expected format is ISO `yyyy-MM-dd`, this value is invalid. However, if the contract genuinely requires `dd/MM/yyyy`, configure `@JsonFormat` or an appropriate `JavaTimeModule`/formatter. In that case, the fault lies in a mismatch between the wire contract and the configuration.

Out-of-range number example:

~~~json
{
  "age": 999999999999999
}
~~~

If the target type is `int`, the value overflows. Confirm the data domain and Java type before adjusting coercion.

Do not catch `InvalidFormatException` and default to `0`, a default enum, or today's date. That hides invalid data and can corrupt business logic.

## 8. UnrecognizedPropertyException: unknown fields do not always mean the client is wrong

Example DTO with only `id` and `name`:

~~~java
public record UserRequest(long id, String name) {}
~~~

Input:

~~~json
{
  "id": 10,
  "name": "Linh",
  "nickname": "linh10"
}
~~~

If `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, Jackson may throw `UnrecognizedPropertyException` for `nickname`.

There are at least three possibilities:

- The client sent an out-of-contract field.
- Client and server are on two different schema versions.
- The server is using the wrong DTO or naming strategy for the endpoint.

If the API intentionally allows producers to add new fields, unknown fields can be ignored or captured as `JsonNode`/`Map`. If the contract requires strict validation, rejecting unknown fields makes sense.

Configuration:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Or ignore unknown fields for one type:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record UserRequest(long id, String name) {}
~~~

This is a schema compatibility decision. Do not disable strict mode globally just to hide one specific mismatch without defining the API policy.

## 9. InvalidDefinitionException: strong signal of a definition or configuration error

`InvalidDefinitionException` usually appears when Jackson cannot build a suitable serializer/deserializer for the requested type.

Common causes:

- The Java type has no instantiation mechanism understood by Jackson.
- An abstract type or interface lacks suitable subtypes or a default implementation.
- Missing serializer for a specialized type.
- Required module not registered.
- Conflicting annotations or property definitions.
- Misconfigured custom serializer/deserializer.
- Class/module incompatible with the running Jackson version.

Java time type example:

~~~java
public record EventResponse(LocalDate eventDate) {}
~~~

If the application lacks Java Time support, serializing/deserializing `LocalDate` may fail with a message requesting `jackson-datatype-jsr310`.

Typical configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();
~~~

In many framework setups, modules may be auto-registered if dependencies and auto-configuration match. Inspect the actual mapper rather than testing with a completely different test mapper.

If the error happens even when serializing a Java object constructed in code with fixed data, the problem is very likely the Java type or serializer configuration rather than the input payload.

## 10. Missing constructors, creators, or property mappings

Jackson needs a way to instantiate the target object. For mutable POJOs, the common way is a no-argument constructor followed by setter/field assignment. For immutable classes or records, Jackson needs a suitable creator.

Example of a class without a creator Jackson can use:

~~~java
public class ApiKey {
    private final String value;

    public ApiKey(String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
~~~

Depending on the version, parameter name metadata, and settings, Jackson may not know which JSON property binds to the constructor parameter.

You can declare the creator explicitly:

~~~java
public class ApiKey {
    private final String value;

    @JsonCreator
    public ApiKey(@JsonProperty("value") String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
~~~

If the error occurs for every valid payload of this type, inspect the creator/property definition. If only one payload with a missing or null field fails, it may be input data failing creator requirements.

These features make creator policies stricter:

- `FAIL_ON_MISSING_CREATOR_PROPERTIES`: rejects missing creator properties.
- `FAIL_ON_NULL_CREATOR_PROPERTIES`: rejects `null` for creator properties.
- `FAIL_ON_NULL_FOR_PRIMITIVES`: rejects `null` for primitives.

Enabling these features can cause older payloads to start failing. That may be an intentional policy change, yet compatibility should be checked before rollout.

## 11. Naming strategies and annotations can mismatch property names

Suppose JSON sends:

~~~json
{
  "user_id": 10
}
~~~

DTO:

~~~java
public record UserRequest(long userId) {}
~~~

If the mapper does not use `SNAKE_CASE` and the DTO has no `@JsonProperty`, Jackson may look for `userId` instead of `user_id`. When strict unknown-property checking is enabled, this appears as an unrecognized field; when non-strict, the value may be skipped and `userId` left at its default.

Configure the naming strategy:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

Or declare the wire name directly:

~~~java
public record UserRequest(
    @JsonProperty("user_id") long userId
) {}
~~~

If the JSON matches documented contracts yet every request reports unknown properties, check whether the mapper uses the right naming strategy and mix-ins. Do not ask the client to rename fields just because a separate mapper in a test uses a different config from production.

## 12. Coercion policy: failures caused by mapper conversion rules

Jackson has features determining whether certain conversions are permitted.

For example, `ACCEPT_FLOAT_AS_INT` controls converting floating-point tokens into integer types. When enabled, some values may have fractional parts truncated; when disabled, float tokens may be rejected.

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();
~~~

Input:

~~~json
{
  "quantity": 2.5
}
~~~

If `quantity` is an `int`, a mapping error under strict mode reflects the coercion policy. The JSON remains syntactically valid.

Other policies may govern:

- Empty strings converting to `null` or empty values.
- Numeric strings converting to numbers.
- `null` into primitives.
- Booleans or numbers coerced into other types.
- Enums receiving non-matching values.

When payloads that previously worked start failing after changing `ObjectMapper` features, compare the old and new configurations. It may be a mapper compatibility change rather than the producer suddenly sending malformed JSON.

## 13. Missing or mismatched modules

A Java type may require a dedicated module. Common examples:

- `JavaTimeModule` for `java.time`.
- `ParameterNamesModule` in cases needing constructor parameter name inference.
- `Jdk8Module` for certain Java 8 types like `Optional`.
- Third-party library modules or internal custom modules.

If a module is unregistered, Jackson may not know how to serialize/deserialize the type, or may fall back to unwanted handling.

Manual configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();
~~~

Or registering a module:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
~~~

In projects with dependency management, keep `jackson-core`, `jackson-annotations`, `jackson-databind`, and `jackson-datatype` modules on compatible versions. Do not arbitrarily mix different versions.

If a failure occurs in only one environment, inspect the dependency tree, runtime classpath, and how the framework constructs the mapper. A unit test with a full classpath may pass while a packaged application lacks the module at runtime.

## 14. Serialization failures are rarely input JSON errors

Distinguish the read direction from the write direction.

**Deserialization** takes JSON and constructs Java objects. Errors can stem from syntax, data, target type, or deserializer config.

**Serialization** takes Java objects and writes JSON. There is no JSON input to blame. Errors usually relate to Java types, getters, custom serializers, modules, or object state.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(value);
~~~

If `value` contains a type without a suitable serializer, the error may be `InvalidDefinitionException`. If a custom getter throws an exception, Jackson may wrap the mapping error with the internal cause.

For serialization errors, inspect:

- Actual runtime types of the object and nested properties.
- Serializer selected for each type.
- Registered modules and mix-ins.
- Whether getters or custom serializers throw exceptions.
- Circular references in the object graph.
- Whether lazy properties trigger queries or session errors.

Do not return an "invalid JSON request" error for a server-side serialization failure. That is usually a server or model/configuration bug requiring internal investigation.

## 15. ValueInstantiationException: inspect the cause before concluding

`ValueInstantiationException` indicates Jackson attempted to create a value, but the constructor, factory method, or creator failed.

Example:

~~~java
public record Age(int value) {
    public Age {
        if (value < 0) {
            throw new IllegalArgumentException("Age must not be negative");
        }
    }
}
~~~

Input:

~~~json
{
  "value": -2
}
~~~

Jackson can parse and convert `-2` into `int`, but the constructor rejects it per `Age`'s domain invariant. This is invalid data according to `Age`'s invariant.

However, if the constructor always throws due to an implementation bug or missing dependency, the fault lies on the server.

When encountering `ValueInstantiationException`:

1. Read the original message.
2. Inspect `getCause()` or the exception chain.
3. Identify which constructor/factory failed.
4. Check whether the passed-in value violated an invariant.
5. Check whether the error reproduces with a known-good payload.

Do not look solely at `ValueInstantiationException` and automatically return 400. The cause reveals whether data or object-construction code is at fault.

## 16. Using JsonLocation and path to pinpoint the failing field

Jackson typically provides the parse location and property path associated with mapping errors.

~~~java
try {
    OrderRequest request = mapper.readValue(json, OrderRequest.class);
} catch (JsonProcessingException exception) {
    JsonLocation location = exception.getLocation();

    log.warn(
        "Jackson failure: type={}, line={}, column={}, path={}",
        exception.getClass().getSimpleName(),
        location == null ? null : location.getLineNr(),
        location == null ? null : location.getColumnNr(),
        exception instanceof JsonMappingException mapping
            ? mapping.getPathReference()
            : null
    );

    throw exception;
}
~~~

The path can pinpoint the error at:

~~~text
OrderRequest["items"]->java.util.ArrayList[2]->ItemRequest["quantity"]
~~~

This tells you the failure is at the third element of `items`, in the `quantity` field.

Useful APIs:

- `JsonProcessingException.getLocation()` gets parser location if available.
- `JsonMappingException.getPath()` gets path references.
- `JsonMappingException.getPathReference()` creates a path description string.
- `JsonMappingException.getOriginalMessage()` gets the original message without the appended path.
- `Throwable.getCause()` finds the underlying exception.

For inputs from `Reader` or parsers without byte offset tracking, byte offset may not be meaningful. Line/column or path still assists diagnosis.

Not every configuration error has a path. `InvalidDefinitionException` may point to a broken class or property definition rather than a position in JSON.

## 17. A systematic diagnostic workflow

When production hits a Jackson failure, proceed in order:

**Step 1: Determine the processing direction.**

Did the error happen when reading JSON (`readValue`/`treeToValue`) or writing an object (`writeValueAsString`/`writeValue`)? If serializing, rule out invalid request JSON.

**Step 2: Determine the stage.**

Can the JSON parse into a `JsonNode`? If `readTree()` fails, examine syntax, encoding, and transport. If `readTree()` succeeds yet binding fails, inspect DTOs and Databind.

**Step 3: Note the exact exception.**

Distinguish `JsonParseException`, `JsonEOFException`, `MismatchedInputException`, `InvalidFormatException`, `UnrecognizedPropertyException`, `InvalidDefinitionException`, and `ValueInstantiationException`. Preserve the cause.

**Step 4: Read path and location.**

Identify the field, index, or target type at the failure point. Do not read only the first line of the stack trace.

**Step 5: Confirm the target type.**

Verify which DTO or `JavaType` the endpoint actually uses, whether generics were erased, and whether the mapper expects the right root shape.

**Step 6: Inspect the actual mapper configuration.**

Check naming strategies, modules, mix-ins, annotations, visibility, creators, coercion, null policies, unknown-property policies, and custom handlers.

**Step 7: Test a known-good canonical payload.**

Use a valid, versioned sample JSON. If the canonical payload also fails on the production mapper, lean toward configuration or model issues. If the canonical payload passes while the failing payload fails, compare data against the contract.

**Step 8: Classify the error at the right layer.**

Client errors may return 400/422 per the API contract. Server-side mapper/model/config failures must be recorded as server errors, typically 500, with appropriate operational alerts.

No single exception alone replaces this workflow.

## 18. Comparing the same payload across two mappers

A helpful isolation technique is testing the payload against both the production mapper and a minimal baseline mapper with known configuration. However, results are meaningful only if target types and dependencies are comparable.

Example:

~~~java
ObjectMapper productionMapper = configuredMapper;

ObjectMapper baselineMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();

JsonNode parsedByProduction =
    productionMapper.readTree(payload);

JsonNode parsedByBaseline =
    baselineMapper.readTree(payload);
~~~

If neither mapper can parse it, the payload likely has invalid syntax or corrupted source bytes.

If both parse it yet only the production mapper fails during binding, compare production's custom settings: naming strategy, modules, mix-ins, coercion, and strictness.

If both fail on the same field, inspect the actual data type and contract. Still, the baseline is not the source of truth if it lacks required modules or policies. Do not weaken production solely to make a payload pass a more permissive test mapper.

A better test builds the mapper from the application's actual factory/configuration and uses contract-verified JSON fixtures.

## 19. Testing configuration with canonical payloads

Maintain smoke tests to verify the mapper is configured properly before handling real requests.

Example:

~~~java
class JacksonConfigurationTest {

    private final ObjectMapper mapper = applicationObjectMapper();

    @Test
    void readsKnownValidPayload() throws Exception {
        String json = """
            {
              "eventDate": "2026-11-12",
              "amount": 1250.50
            }
            """;

        EventRequest request =
            mapper.readValue(json, EventRequest.class);

        assertEquals(LocalDate.of(2026, 11, 12), request.eventDate());
        assertEquals(new BigDecimal("1250.50"), request.amount());
    }

    @Test
    void writesKnownTypeUsingExpectedWireFormat() throws Exception {
        EventResponse response = new EventResponse(
            LocalDate.of(2026, 11, 12),
            new BigDecimal("1250.50")
        );

        String json = mapper.writeValueAsString(response);

        JsonNode tree = mapper.readTree(json);

        assertEquals("2026-11-12", tree.path("eventDate").asText());
        assertEquals(
            new BigDecimal("1250.50"),
            tree.path("amount").decimalValue()
        );
    }
}
~~~

`applicationObjectMapper()` represents the application's actual configuration factory or bean. Do not substitute `new ObjectMapper()` if production registers custom modules or features.

Alongside valid fixtures, test invalid payloads per the contract:

- Wrong root shape.
- Wrong token type.
- Unsupported enum.
- Wrong date format.
- Missing/null fields.
- Unknown fields per policy.
- Duplicate keys if strictness is required.
- Out-of-range numbers.
- Truncated JSON.

These two test suites answer two distinct questions: does the mapper handle standard data properly, and does it reject invalid data per the chosen policy?

## 20. Do not turn configuration errors into client errors

In an API server, exception classification directly determines status codes and retry behavior.

A typical handling matrix:

| Error type | Response often considered | Operational action |
|---|---|---|
| Invalid JSON syntax from client | 400 Bad Request | Record invalid request, do not retry same payload |
| Field/shape/value violates contract | 400 or 422 | Return clear field error |
| Truncated JSON from client disconnect | May not be able to send response | Log transport, correlation id |
| `InvalidDefinitionException` from server | 500 Internal Server Error | Alert and fix config/model |
| Custom serializer/deserializer bug | Usually 500 if code/config bug | Investigate code, modules, and regressions |
| Upstream I/O error | Depends on gateway/service contract | Bounded retry if transient |
| Bean Validation failure | 400 or 422 per API | Return normalized violations |

Do not return stack traces, internal class names, or mapper configurations to clients. Public responses should include an error code, field/path, and safe message. Internal logs can keep the full exception along with the correlation id.

Some errors like unknown properties may warrant 400 under strict policy, yet if producer and consumer versions drifted due to an incompatible rollout, investigate the schema release process rather than merely telling the client to change its payload.

## 21. Safe logging during diagnostics

JSON payloads may hold access tokens, emails, phone numbers, financial records, or personal data. Do not dump full raw payloads into logs just to hunt down Jackson errors.

Log:

- Correlation/request id.
- Exception class.
- `JsonLocation` if available.
- Mapping path if available.
- Target type or endpoint contract.
- Application version and Jackson version.
- Mapper/configuration profile name if applicable.
- Payload size or content type when helpful.

Avoid logging:

- Entire raw request bodies.
- Secrets, tokens, passwords, or sensitive identifiers.
- Exception messages containing input values unless vetted.
- Stack traces in public responses.

If sample payloads must be retained for reproduction, use anonymized fixtures or synthetic data. If logging specific values is necessary, log only non-sensitive fields in compliance with data retention policies.

## 22. A complete error classification example

Suppose an endpoint receives:

~~~java
public record CreateOrderRequest(
    String orderId,
    int quantity,
    LocalDate deliveryDate
) {}
~~~

The mapper requires Java Time support:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();
~~~

Examine these payloads:

| Payload | Error/result category | Interpretation |
|---|---|---|
| `{"orderId":"O-1","quantity":2,"deliveryDate":"2026-11-12"}` | Valid | Tokens and formats match. |
| `{"orderId":"O-1","quantity":2.5,"deliveryDate":"2026-11-12"}` | Mapping error | Float is rejected for `int` per policy. |
| `{"orderId":"O-1","quantity":"two","deliveryDate":"2026-11-12"}` | Mapping/format error | String cannot convert to `int`. |
| `{"orderId":"O-1","quantity":2,"deliveryDate":"12/11/2026"}` | Format error | Date does not match the format accepted by the mapper. |
| `{"orderId":"O-1","quantity":2,"deliveryDate":"2026-11-12","debug":true}` | Unknown property error | Strict policy rejects the `debug` field. |
| `{"orderId":"O-1","quantity":2,"deliveryDate":"2026-11-12"` | Parse/EOF error | Object is unclosed. |

If every payload fails on `deliveryDate` with a message stating `LocalDate` is unsupported, inspect `JavaTimeModule`. If only payloads using another date format fail, verify the contract and configure `@JsonFormat`/formatter. Both situations look similar superficially yet require different fixes.

## 23. Quick investigation checklist

When facing an error, record answers to these questions:

| Question | Points toward bad data | Points toward misconfiguration |
|---|---|---|
| Does `readTree()` parse it? | No: syntax/transport | Yes, but binding fails |
| Does a canonical payload work? | Only individual bad payloads fail | Canonical payloads fail too |
| Does only one specific value fail? | Enum, date, range, token | Possible policy/config mismatch |
| Do all requests of one type fail? | Unlikely to be individual payloads | DTO, creator, module, serializer |
| Does it fail in only one environment? | Environment data might differ | Dependencies/classpath/config differ |
| Did failure happen while serializing a Java object? | No JSON input involved | Model, serializer, module, object graph |
| Which field does the path point to? | Specific field/value is wrong | Possible wrong property name or target mapping |
| What is the cause? | Value violated invariant | Constructor/custom handler code bug |

This table helps narrow the scope, not replace verifying the contract. A mapper change can turn the same payload from valid to invalid; a new payload can also expose a previously untested configuration.

## Conclusion

To distinguish Jackson misconfiguration from invalid input data, determine whether the failure occurred during source reading, parsing, databinding, object creation, or validation. `JsonParseException` typically points to syntax; `MismatchedInputException` and `InvalidFormatException` point to issues mapping tokens/values to target types; `InvalidDefinitionException` typically points to DTOs, modules, or serializers; `ValueInstantiationException` requires checking the constructor/factory cause. Yet exception type is not the only piece of evidence.

Try parsing to `JsonNode`, inspect the target type, path/location, cause, and actual production mapper. Use canonical payloads to smoke test configuration, test invalid payloads against the contract, and keep logging safe. With accurate classification, data errors can be returned to clients with helpful field details, while server configuration/model bugs are routed to the right team to fix.
