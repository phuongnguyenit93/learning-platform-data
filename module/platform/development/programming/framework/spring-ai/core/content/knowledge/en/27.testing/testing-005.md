# Testing Object Mapping and Invalid Structured Output

Spring AI can instruct a model to return structured data so the application can map it into Java objects such as DTOs, records, or lists of results. This approach allows business code to work with strongly typed data rather than parsing free-form text. However, a model can still return malformed JSON, missing fields, wrong types, out-of-range values, or a structurally valid object that violates business rules.

Therefore, a successful call to `entity(MyType.class)` should never be treated as proof that the data is trustworthy. The application must test each boundary: parsing text into an object, mapping JSON into Java types, validating constraints, and verifying domain rules before using the data to respond, persist, or trigger actions.

This lesson focuses on testing structured output and object mapping in Spring AI applications. You will build input fixtures, test valid and invalid data, distinguish parse errors from validation errors, test converter behavior, and confirm that failures are handled safely at the application layer.

After this lesson, you will be able to:

- Distinguish JSON syntax, object mapping, Bean Validation, and business validation.
- Use `BeanOutputConverter` or `ChatClient.entity(...)` to convert output into Java types.
- Design DTOs/records with clear data types and constraints.
- Test missing fields, nulls, wrong types, unknown enums, malformed dates, out-of-range numbers, and unexpected fields.
- Test collections, nested objects, and cross-field relationships.
- Handle conversion failures with application-specific exceptions.
- Test without calling a real model in every scenario.
- Write integration/contract tests to monitor differences across providers and models.
- Prevent unvalidated data from causing side effects.

## 1. Four Steps to Test Separately

A JSON-formatted response may pass through four stages:

1. **Parse:** Is the output string valid JSON?
2. **Mapping:** Does the JSON map cleanly to the expected Java type?
3. **Validation:** Does the resulting object satisfy field and value constraints?
4. **Business validation:** Is the object consistent with the current state and business rules?

For example, the model returns:

~~~json
{
  "summary": "The order is currently in transit.",
  "estimatedDays": -4,
  "priority": "URGENT"
}
~~~

The JSON above parses cleanly. If the DTO has `Integer estimatedDays` and `String priority`, mapping may also succeed. Yet `estimatedDays = -4` is invalid, and `URGENT` may not belong to the business-approved priority enum.

~~~mermaid
flowchart TD
    A["Raw model output"] --> B{"Valid JSON syntax?"}
    B -->|No| X["Parse error"]
    B -->|Yes| C{"Maps to Java type?"}
    C -->|No| Y["Mapping error"]
    C -->|Yes| D["Bean Validation"]
    D --> E{"Constraints satisfied?"}
    E -->|No| Z["Validation error"]
    E -->|Yes| F["Business validation"]
    F --> G{"Business rules satisfied?"}
    G -->|No| H["Domain error"]
    G -->|Yes| I["Data permitted for use"]
~~~

Each step requires different test types and handling strategies. Valid JSON syntax does not guarantee a valid object; a type-valid object does not guarantee valid business semantics.

## 2. Structured Output in Spring AI

Spring AI provides the `StructuredOutputConverter<T>` abstraction to convert text output from a model into Java types. `BeanOutputConverter<T>` is a common implementation that uses Java type metadata to guide output formatting and convert JSON into objects.

Example:

~~~java
public record DeliveryAdvice(
    String summary,
    Integer estimatedDays,
    List<String> nextSteps
) {}

BeanOutputConverter<DeliveryAdvice> converter =
    new BeanOutputConverter<>(DeliveryAdvice.class);

String rawJson = """
    {
      "summary": "The order is currently in transit.",
      "estimatedDays": 2,
      "nextSteps": ["Track the shipping number", "Wait for carrier updates"]
    }
    """;

DeliveryAdvice advice = converter.convert(rawJson);
~~~

When using `ChatClient`, you can request the result to be converted into the target type:

~~~java
DeliveryAdvice advice = chatClient.prompt()
    .user("Generate brief guidance for an order currently in transit.")
    .call()
    .entity(DeliveryAdvice.class);
~~~

`entity(...)` keeps model invocation code concise. It does not replace business validation. If the application needs explicit control over raw output, exception mapping, converters, or intermediate checks, keep those steps in a dedicated service/adapter.

### 2.1. What Does a Converter Do?

A converter can:

- Provide format or structural instructions so the model generates matching output.
- Convert JSON text into a Java bean/record.
- Convert data types according to mapping configuration.
- Throw an error when content cannot be converted.

A converter does not guarantee:

- That the model always obeys the format.
- That every required field has a valid value.
- That values match business system rules.
- That the data is free of sensitive content or prompt injection.
- That every provider supports the same structured output mode.

Structured output is a contract that must be verified on the application side. If a provider supports native JSON schema or constrained output modes, use them when appropriate, but still validate the data upon receipt.

### 2.2. Choosing Concrete Data Types

Use DTOs/records with explicit fields when the application needs a stable schema. `Map<String, Object>` is flexible, but it increases defensive checks and casting errors in downstream code.

Example:

~~~java
public enum TicketCategory {
    BILLING,
    DELIVERY,
    PRODUCT,
    OTHER
}

public enum TicketPriority {
    LOW, NORMAL, HIGH
}

public record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull TicketPriority priority,
    @NotBlank @Size(max = 500) String rationale
) {}
~~~

When the model returns a nonexistent enum value, mapping may fail. This is a data error that must be handled; do not silently coerce it to a valid value without an explicit policy.

## 3. Designing Validatable DTOs

DTOs should accurately model the data the application accepts. Use concrete types instead of free-form strings whenever possible, and declare constraints on fields with well-defined value domains.

The `DeliveryAdvice` definition in this section is the full constrained version of the illustrative DTO from the previous section. In a real project, declare only one record and place the constraints directly on that definition.

~~~java
public record DeliveryStep(
    @NotBlank String action,
    @NotNull @PositiveOrZero Integer dayOffset
) {}

public record DeliveryAdvice(
    @NotBlank @Size(max = 300) String summary,
    @NotNull @Min(0) @Max(30) Integer estimatedDays,
    @NotEmpty List<@Valid DeliveryStep> nextSteps
) {}
~~~

Constraints in the example:

| Constraint | Meaning |
|---|---|
| `@NotNull` | Value must be present. |
| `@NotBlank` | String must contain non-whitespace characters. |
| `@NotEmpty` | Collection must contain at least one element. |
| `@Size` | Limits string length or element count. |
| `@Min`, `@Max` | Limits integer bounds. |
| `@Positive`, `@PositiveOrZero` | Constrains numeric sign. |
| `@Valid` | Cascades validation to nested objects or collection elements. |

Not every field needs a constraint. Define constraints based on the business contract, avoiding arbitrary limits that reject legitimate outputs.

### 3.1. Using Appropriate Numeric Types

If a field represents day counts, quantities, or integer scores, choose `Integer`/`Long` with explicit bounds. If a field represents money, use `BigDecimal` instead of `double` to avoid binary floating-point rounding errors.

~~~java
public record PriceEstimate(
    @NotNull @DecimalMin("0.00") BigDecimal amount,
    @NotBlank String currency
) {}
~~~

After mapping, verify that `currency` is in the supported allowlist and that scale/precision are appropriate. `@DecimalMin` only checks the numeric bound; it does not check currency rules or arithmetic correctness.

### 3.2. Validating Nested Fields

For nested objects, place `@Valid` on the field or collection element type:

~~~java
public record ContactDraft(
    @NotBlank String displayName,
    @NotBlank @Email String email
) {}

public record SupportSummary(
    @NotBlank String summary,
    @NotNull @Valid ContactDraft contact
) {}
~~~

Without cascaded validation, the nested object may exist while its inner constraints go unchecked. Tests should include fixtures proving that nested constraints are actually enforced.

## 4. Testing the Converter Independently of the Model

Most mapping errors can be tested using JSON string fixtures. You do not need to call a provider to prove that a non-numeric string cannot map to an integer or that JSON missing a closing brace fails to parse.

JUnit example:

~~~java
class DeliveryAdviceConverterTest {

    private final BeanOutputConverter<DeliveryAdvice> converter =
        new BeanOutputConverter<>(DeliveryAdvice.class);

    @Test
    void mapsValidJsonToDeliveryAdvice() {
        String json = """
            {
              "summary": "The order is in transit.",
              "estimatedDays": 2,
              "nextSteps": [
                {"action": "Track shipment", "dayOffset": 0},
                {"action": "Contact support if delayed", "dayOffset": 3}
              ]
            }
            """;

        DeliveryAdvice result = converter.convert(json);

        assertThat(result.summary())
            .isEqualTo("The order is in transit.");
        assertThat(result.estimatedDays()).isEqualTo(2);
        assertThat(result.nextSteps()).hasSize(2);
        assertThat(result.nextSteps().get(0).action())
            .isEqualTo("Track shipment");
    }
}
~~~

This test confirms the converter can map the fixture into the right object structure. It does not confirm that a real model will always return JSON matching the fixture.

### 4.1. Testing Round-Trip Serialization When Appropriate

If the application also serializes the DTO to JSON in another step, you can test serialization followed by deserialization:

~~~java
String json = objectMapper.writeValueAsString(expected);
DeliveryAdvice actual =
    objectMapper.readValue(json, DeliveryAdvice.class);

assertThat(actual).isEqualTo(expected);
~~~

Round-trip tests help verify Jackson mappings and annotations. However, they do not replace fixtures taken from real raw outputs, because the application's serializer may produce cleaner JSON than a model returns.

## 5. Fixture Matrix for Invalid Data

Build fixtures for each error category rather than having only a single invalid JSON case. The table below outlines the input matrix to cover:

| Category | Example | Detection Stage |
|---|---|---|
| Malformed JSON | Missing brace, trailing comma, unclosed string | Parse |
| Wrong root type | Returns array when object expected or vice versa | Mapping |
| Missing field | No `summary` | Mapping or validation depending on type/constraints |
| Null field | `estimatedDays: null` | Mapping or validation |
| Wrong type | `estimatedDays: "two days"` | Mapping |
| Numeric overflow | Number larger than `Integer` range | Mapping |
| Nonexistent enum | `priority: "CRITICAL_NOW"` | Mapping |
| Malformed date | `2026-15-40` | Mapping |
| Wrong collection type | `nextSteps` is an object instead of an array | Mapping |
| Nested object missing field | `action` missing | Mapping or validation |
| Unknown property | Extra `internalSecret` field | Depends on mapper/schema configuration |
| Out-of-range value | `estimatedDays: -5` | Validation |
| Blank string | `summary: "   "` | Validation |
| Invalid cross-field relation | `endDate` before `startDate` | Business validation |
| Contradictory data | Status `DELIVERED` with future ETA | Business validation |

Important note: do not assume every missing field causes Jackson to throw an exception. For records/beans with wrapper types, a missing field may become `null`; Bean Validation is what catches it.

## 6. Testing Malformed JSON and Mapping Errors

Create short fixtures to test the parser:

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "{\"summary\":\"missing brace\"",
    "{\"summary\": \"unclosed string}",
    "{\"summary\": \"ok\",}",
    "not-json"
})
void rejectsMalformedJson(String raw) {
    assertThatThrownBy(() -> converter.convert(raw))
        .isInstanceOf(RuntimeException.class);
}
~~~

The exact exception type may vary across Spring AI/Jackson versions and converter configurations. In application adapter tests, assert the domain exception your adapter promises to throw rather than coupling tests to library implementation details.

Adapter example:

~~~java
public class StructuredResponseMapper {

    private final BeanOutputConverter<DeliveryAdvice> converter =
        new BeanOutputConverter<>(DeliveryAdvice.class);

    public DeliveryAdvice parse(String rawOutput) {
        try {
            return converter.convert(rawOutput);
        }
        catch (RuntimeException ex) {
            throw new InvalidStructuredOutputException(
                "Model output cannot be mapped to DeliveryAdvice",
                ex
            );
        }
    }
}
~~~

Adapter test:

~~~java
@Test
void wrapsMalformedJsonAsApplicationException() {
    assertThatThrownBy(() -> mapper.parse("{broken"))
        .isInstanceOf(InvalidStructuredOutputException.class)
        .hasMessageContaining("cannot be mapped");
}
~~~

Do not include raw output in exception messages returned to clients. You can retain the cause for diagnostics in controlled internal logs.

## 7. Testing Mapped-but-Invalid Data

This test group is critical because successful parsing often creates a false sense of data safety.

~~~java
class DeliveryAdviceValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void acceptsValidAdvice() {
        DeliveryAdvice advice = new DeliveryAdvice(
            "The order is in transit.",
            2,
            List.of(new DeliveryStep("Track shipment", 0))
        );

        assertThat(validator.validate(advice)).isEmpty();
    }

    @Test
    void rejectsNegativeEstimatedDays() {
        DeliveryAdvice advice = new DeliveryAdvice(
            "The order is in transit.",
            -3,
            List.of(new DeliveryStep("Track shipment", 0))
        );

        Set<ConstraintViolation<DeliveryAdvice>> violations =
            validator.validate(advice);

        assertThat(violations)
            .extracting(v -> v.getPropertyPath().toString())
            .contains("estimatedDays");
    }

    @Test
    void validatesNestedSteps() {
        DeliveryAdvice advice = new DeliveryAdvice(
            "The order is in transit.",
            2,
            List.of(new DeliveryStep(" ", -1))
        );

        Set<ConstraintViolation<DeliveryAdvice>> violations =
            validator.validate(advice);

        assertThat(violations)
            .extracting(v -> v.getPropertyPath().toString())
            .contains("nextSteps[0].action", "nextSteps[0].dayOffset");
    }
}
~~~

A `Validator` must be supplied by a Jakarta Bean Validation implementation on the test classpath. In Spring Boot, `jakarta.validation.Validator` can be injected into services; standalone unit tests can construct one via `Validation.buildDefaultValidatorFactory()`.

### 7.1. Testing Missing Fields and Nulls

Given the DTO:

~~~java
public record Advice(
    @NotBlank String summary,
    @NotNull @Min(0) Integer estimatedDays
) {}
~~~

Fixtures should distinguish:

~~~json
{"summary": "In transit"}
~~~

~~~json
{"summary": "In transit", "estimatedDays": null}
~~~

~~~json
{"summary": "   ", "estimatedDays": 2}
~~~

Depending on the converter and Jackson configuration, the first two fixtures may map into an object with `estimatedDays == null`; validation is what catches the constraint violation. The last fixture maps cleanly but violates `@NotBlank`.

### 7.2. Testing Enums and Unknown Values

If the DTO uses an enum:

~~~java
public enum Priority {
    LOW, NORMAL, HIGH
}

public record Classification(Priority priority) {}
~~~

A `"priority": "URGENT"` fixture can trigger a mapping error. Do not configure unknown enum values to silently turn into `null` or a default value unless that is an intentional policy backed by tests proving the behavior.

If you want to accept unknown values for schema compatibility, consider an `UNKNOWN` enum constant or a string field checked against an allowlist at the application layer. Pick one consistent strategy and document it in the contract.

### 7.3. Testing Unknown Fields

A model may add fields outside the schema:

~~~json
{
  "summary": "In transit",
  "estimatedDays": 2,
  "internalSecret": "unexpected-value"
}
~~~

The application must decide clearly:

- Strict: reject unknown properties to detect schema drift.
- Tolerant: ignore unknown fields for compatibility reasons, without persisting them or exposing them in the DTO.

Behavior depends on `ObjectMapper`/converter configuration. Never assume `FAIL_ON_UNKNOWN_PROPERTIES` is always enabled or always disabled. Test using the exact mapper configuration used by the application.

## 8. Testing Date Formats, Numbers, and Coercion

Jackson can coerce certain data types depending on configuration. For example, the string `"2"` may be coerced into an integer; a date string may map if its format matches. This behavior should be pinned down by tests.

### 8.1. Dates

For `LocalDate`, define the format the API accepts, such as ISO `yyyy-MM-dd`. Test:

- Valid dates.
- Nonexistent dates.
- Strings containing a timezone when the DTO does not expect a timezone.
- Null or missing fields.
- Date values outside the valid business range.

If a timestamp with a timezone is required, use `Instant` or `OffsetDateTime` per business semantics. Never implicitly convert a local date into a UTC instant without a defined timezone.

### 8.2. Numeric Coercion and Overflow

Test these cases:

- Properly typed integers.
- Decimals supplied for an integer field.
- Numeric strings supplied instead of JSON numbers.
- Non-numeric strings.
- Numbers exceeding type bounds.
- Negative values or values exceeding business thresholds.

If the contract requires JSON numbers, consider configuring the mapper strictly to disallow string coercion. Use the exact `ObjectMapper` configured in the application; a test mapper constructed with different defaults may not reflect production.

### 8.3. BigDecimal and Currency

For money, check:

- Non-negative values.
- Appropriate precision/scale.
- Currency in an allowlist.
- Totals matching line items if applicable.
- Rejecting `NaN`/`Infinity` if input could be represented via other numeric types.

Never trust totals computed by the model when the backend already holds the authoritative source data to compute them itself. The model can explain results; the backend should perform exact calculations.

## 9. Business Validation After Mapping

An object can satisfy every annotation yet still contradict business rules.

Examples:

- End date earlier than start date.
- Total amount does not equal the sum of line items.
- Status `DELIVERED` paired with a future estimated delivery date.
- Model proposes a refund larger than the paid amount.
- Ticket has priority `HIGH`, but the category is not in the supported workflow.

Place cross-field rules in a domain service or dedicated validator:

~~~java
public void validateEstimate(
        DeliveryAdvice advice,
        OrderSnapshot order) {

    if ("DELIVERED".equals(order.status())
            && advice.estimatedDays() != 0) {
        throw new InvalidAdviceException(
            "Delivered orders cannot have a future delivery estimate"
        );
    }

    if (advice.estimatedDays() > 30) {
        throw new InvalidAdviceException(
            "Delivery estimate exceeds the supported range"
        );
    }
}
~~~

In a real application, use an enum for order status. If rules depend on the current date, inject a `Clock` into the validator so time-based logic can be tested deterministically. The example above illustrates a business rule; real rules must match your product domain.

Business validation tests should cover both valid and invalid boundaries. Do not test only failure cases.

## 10. Testing with ChatClient.entity(...)

When a service uses `ChatClient` to receive a DTO, separate tests into two groups:

1. Test the converter/mapper using raw JSON fixtures.
2. Test service orchestration using a mocked `ChatClient` or an application-specific abstraction.

Example service maintaining the parse and validation boundary:

~~~java
public class AdviceService {

    private final ChatClient chatClient;
    private final Validator validator;

    public AdviceService(ChatClient chatClient, Validator validator) {
        this.chatClient = chatClient;
        this.validator = validator;
    }

    public DeliveryAdvice createAdvice(String question) {
        DeliveryAdvice advice = chatClient.prompt()
            .user(question)
            .call()
            .entity(DeliveryAdvice.class);

        Set<ConstraintViolation<DeliveryAdvice>> violations =
            validator.validate(advice);

        if (!violations.isEmpty()) {
            throw new InvalidStructuredOutputException(
                "Generated advice violates the response contract"
            );
        }

        return advice;
    }
}
~~~

Service tests should confirm:

- Valid output is returned.
- Null output or mapping failures are converted into the appropriate application exception.
- Mapped objects that violate constraints are rejected.
- The business validator is called before persistence/actions.
- When output is invalid, no side effects occur.

If mocking `ChatClient`'s fluent API is too complex, create a small application interface such as `AdviceGenerator` to wrap the Spring AI call. Service tests then mock that interface, while the converter and adapter are tested separately.

## 11. Tests Must Prevent AI Output from Causing Side Effects

This is a critical safeguard in applications with tools or business mutations.

~~~java
@Test
void invalidStructuredOutputDoesNotCreateRefund() {
    when(adviceGenerator.generate(anyString()))
        .thenReturn(new RefundAdvice(
            "Approve refund",
            new BigDecimal("-500.00"),
            "Because the customer requested it"
        ));

    assertThatThrownBy(() -> refundService.proposeRefund("order-1"))
        .isInstanceOf(InvalidStructuredOutputException.class);

    verifyNoInteractions(refundGateway);
}
~~~

This test confirms that invalid output does not trigger the gateway. In a real system, the backend must still verify permissions, order status, amounts, and confirmation requirements independently of the model's content.

For operations with side effects, verify the order of checks:

1. Parse.
2. Validate DTO.
3. Validate business rules.
4. Authorize the user.
5. Check current state.
6. Require confirmation if needed.
7. Execute the operation.
8. Record an audit entry.

## 12. Testing the Prompt/Schema Contract

A structured output converter can generate formatting instructions based on the Java type. You can verify that the generated format contains key field names, but avoid snapshotting the entire format string if ordering or phrasing can change between library versions.

Check that:

- Required field names appear.
- Expected data types are described.
- Enum values are constrained when required by the contract.
- The prompt does not include internal fields or secrets.
- System instructions and user data are properly separated.

If the provider supports native JSON schema or constrained decoding, verify that the request configuration actually sends the schema/format you expect. Do not inspect prompt text alone and assume the provider enabled constrained output mode.

When the DTO schema changes:

- Update valid fixtures.
- Add invalid fixtures for new fields.
- Check compatibility with stored outputs or older consumers.
- Consider versioning if multiple services share the contract.

## 13. Property-Based Testing and Fuzzing

Hand-written fixtures work well for known cases. For numeric, string, and collection domains, property-based tests help explore more boundary values.

Properties you can verify:

- Negative `estimatedDays` is always rejected.
- Whitespace-only `summary` is always rejected.
- Empty `nextSteps` is always rejected.
- Every `DeliveryStep` is validated.
- Negative total amounts are rejected.
- Unknown enums never silently become a valid enum value.
- Raw outputs exceeding the size limit are blocked before parsing.

Fuzzing should use synthetic payloads with strict time and memory bounds. Verify that the parser does not hang, consume excessive memory, or leak exception details to clients.

Do not fuzz a real provider. Fuzz the parser, mapper, and validator layers using local data so tests remain stable, cheap, and repeatable.

## 14. Integration Testing with a Real Provider

Unit tests cannot prove that a provider always obeys the schema. Maintain a small integration test suite to check:

- Whether the provider/model supports the chosen structured output mode.
- Whether the converter/schema is passed properly in requests.
- Whether the model returns the right root object/array type.
- How enums, dates, nested collections, and optional fields are handled.
- How provider errors or refusals are represented.
- Latency, token usage, and the rate of unparseable outputs.

Because models are non-deterministic, integration tests should not require generated text or values to match a fixture verbatim. Instead, assert that:

- The output parses cleanly.
- The DTO satisfies constraints.
- Business invariants are not violated.
- Required fields are present.
- No unexpected sensitive data appears.

Use synthetic test data and avoid sending real PII to providers in automated tests.

## 15. Streaming and Structured Output

When an application receives JSON via streaming, individual chunks are usually not complete JSON objects. Do not parse each chunk as a complete object unless the application uses an incremental JSON parser protocol designed for that purpose.

Options:

- Buffer the full content, then parse/validate when the stream completes.
- Use a well-defined event schema if the application needs partial updates.
- Show only progress status while waiting for the complete object.
- Never execute side effects upon receiving only partial JSON.

Tests should cover normal stream completion, stream interruption mid-JSON, empty chunks, mid-stream provider errors, and invalid final output.

## 16. Error Mapping for Structured Output

The application should distinguish parse, mapping, constraint, and business errors:

| Error | Suggested Internal Code | Handling |
|---|---|---|
| Malformed JSON | `AI_OUTPUT_PARSE_FAILED` | Do not use output; optionally attempt one controlled repair |
| Unmappable JSON | `AI_OUTPUT_MAPPING_FAILED` | Record schema mismatch; execute no side effects |
| Constraint violation | `AI_OUTPUT_VALIDATION_FAILED` | Reject object; consider regenerating per policy |
| Business rule violation | `AI_OUTPUT_BUSINESS_INVALID` | Re-read authoritative data or require alternative handling |
| Refused output | `AI_OUTPUT_REFUSED` | Return status aligned with contract |
| Provider error | `AI_PROVIDER_FAILED` | Classify timeout/rate limit/unavailable separately |

Not all of these errors should be returned as HTTP `400`. They are typically upstream/model or output-boundary failures; clients may receive `502`, `503`, or a domain error code per the API contract. Keep technical details in internal logs and return a safe message with a request ID.

If attempting to ask the model to repair JSON, cap the number of attempts and cost. Do not resend unnecessary sensitive data just to fix a comma or field name.

## 17. Common Testing Pitfalls

| Practice | Issue | Improvement |
|---|---|---|
| Testing only one valid JSON | Misses malformed/invalid cases | Use a fixture matrix across parse, mapping, validation, and business rules |
| Treating `entity()` success as sufficient | Skips constraints and business rules | Validate the DTO after mapping |
| Testing with a real model for every case | Slow, costly, and flaky | Test converters/mappers with fixtures and fakes |
| Comparing responses verbatim | Fails because models vary phrasing | Check schemas, invariants, and business criteria |
| Not testing unknown fields | Unknown behavior during schema drift | Configure strict/tolerant mode explicitly and test it |
| Testing only the root object | Misses nested objects/lists | Use `@Valid` and nested fixtures |
| Accepting unknown enums as defaults | Hides invalid model data | Use an explicit enum policy or reject |
| Calling gateway before validation | Invalid output can cause side effects | Validate and authorize before actions |
| Parsing each streaming chunk | Chunks are not complete JSON | Buffer or use an incremental protocol |
| Returning raw exceptions to clients | Leaks model/provider internals | Standardize error codes and request IDs |

## 18. Hands-On Exercise

Build a ticket classification feature using structured output:

1. Define `TicketCategory`, `TicketPriority`, and `TicketClassification`.
2. Declare constraints for category, priority, and rationale.
3. Create a `BeanOutputConverter<TicketClassification>`.
4. Write a valid JSON fixture and verify object mapping.
5. Write fixtures for malformed JSON, wrong root type, missing fields, nulls, unknown enums, and unknown properties.
6. Write Bean Validation tests for blank rationale and missing required fields.
7. Write a business validator checking whether the category fits the supported workflow.
8. Wrap the converter in an adapter that translates library exceptions into application exceptions.
9. Test that the service does not persist tickets or invoke tools when output is invalid.
10. Create an integration test with a real model to verify the schema contract.
11. If streaming is used, test stream interruption before JSON completes.
12. Track parse failure rate, mapping failure rate, and validation failure rate without logging raw output.

The exercise is complete when every fixture produces a deterministic outcome, invalid output is blocked before side effects, and the integration test checks only the structural contract rather than fixed text content.

## 19. Key Takeaways

- Structured output converts model text into Java objects; it does not automatically guarantee data validity.
- Separately test parsing, mapping, Bean Validation, and business validation.
- Use DTOs/records and concrete data types to express the contract.
- Missing fields can produce `null` instead of mapping errors; constraints are what catch those cases.
- Test wrong types, unknown enums, invalid dates, numeric overflow, unknown fields, and nested objects.
- Use raw JSON fixtures to test converters without calling a real model.
- Test using the application's actual `ObjectMapper`/converter configuration.
- Never perform side effects before parsing, validating, authorizing, and checking business state.
- Integration tests with real models should assert schemas/invariants, not verbatim text matches.
- For streaming, parse only when the object is complete or use a well-designed incremental protocol.
- Standardize exceptions and never return raw model outputs or stack traces to clients.

## References

- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output-converter.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Framework — Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Jackson Databind — Deserialization Features](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
