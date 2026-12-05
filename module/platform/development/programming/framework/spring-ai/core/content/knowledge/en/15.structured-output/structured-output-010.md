# Handling Wrong Data Types, Missing Fields, Null Values, and Invalid Enums

Structured output turns a model's answer into a Java object, but it does not guarantee the data is always valid. The model can return wrong types, omit required fields, assign `null` to expected data, use enum values outside the allowed list, or prepend prose before JSON. Applications must handle these situations before using the data to persist, compute, or execute business logic.

Spring AI provides `.entity(...)`, `BeanOutputConverter`, `StructuredOutputConverter`, schema validation, and provider-native structured output. These mechanisms increase structural reliability, but they do not replace Java validation and business rules.

Examples in this lesson are based on Spring AI 2.1.0, Jackson, and Jakarta Bean Validation.

## 1. Structured Output Flow and Failure Points

When calling `.entity(Target.class)`, Spring AI generates a schema from the Java type, puts format instructions into the request, receives text from the model, and converts the text into an object. Failures can occur at several stages:

```mermaid
flowchart TD
    A[ChatClient.call] --> B[Model generates content]
    B --> C{Syntactically valid JSON?}
    C -- No --> E[Parse / conversion error]
    C -- Yes --> D{Valid JSON Schema?}
    D -- No --> F[Schema validation error]
    D -- Yes --> G[Deserialize into Java object]
    G --> H{Bean Validation passes?}
    H -- No --> I[Constraint violations]
    H -- Yes --> J{Business rules valid?}
    J -- No --> K[Business validation error]
    J -- Yes --> L[Accept verified result]
```

Distinguish four error categories:

| Error Category | Example | Appropriate Layer |
|---|---|---|
| Syntax/parse | JSON missing a comma, model returned prose or Markdown fence | `StructuredOutputConverter` / JSON parser |
| Structure and type | Missing required field, `priority` is a string instead of a number, enum outside allowed set | JSON Schema and deserialization |
| Data constraints | Blank string, negative number, business-invalid date | Jakarta Bean Validation |
| Business rules | Status `RESOLVED` without completion timestamp, user lacks permission on target object | Service/domain layer |

An object that parses successfully only proves the data could be converted into a Java type. It does not prove the data is accurate or safe to use.

## 2. Using Schemas to Reduce Structural Errors

Example DTO for support ticket classification:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

enum TicketStatus {
    NEW, IN_PROGRESS, RESOLVED
}

record TicketClassification(
    @NotBlank String summary,
    @NotNull TicketStatus status,
    @NotNull @Min(1) @Max(5) Integer priority,
    @JsonProperty(required = false) String customerReference
) { }
```

`BeanOutputConverter` uses the Java type to generate a JSON Schema and then uses `JsonMapper` to deserialize the output. For enums, the schema can express the valid value set. Fields are treated as required by the default schema generator unless marked optional with a supported annotation, such as `@JsonProperty(required = false)` or `@Nullable`.

The `.entity(...)` API needs a complete response and therefore only works with `.call()`. When using `.stream()`, the application receives text chunks and must assemble, parse, and validate them after the stream ends.

You can request this type from the model via `ChatClient`:

```java
TicketClassification result = chatClient.prompt()
    .user("Classify the following support request: I cannot log in to my account.")
    .call()
    .entity(TicketClassification.class, spec -> spec
        .useProviderStructuredOutput()
        .validateSchema());
```

`useProviderStructuredOutput()` sends the schema to the provider as an API-level constraint. This feature only works when the provider and model support native structured output. `validateSchema()` validates the response after the model replies; if it violates the schema, Spring AI appends the specific errors to the prompt and re-invokes the model, up to three attempts by default.

The two mechanisms address different stages and can be combined. Provider-native output reduces the chance of generating invalid structure; Spring AI-side validation catches remaining errors.

## 3. Handling Wrong Data Types

Type errors happen when JSON is syntactically valid but a value is incompatible with the Java type or JSON Schema.

| Expected Type | Model Might Return | Issue |
|---|---|---|
| `Integer` | `"5"` | String instead of integer |
| `Boolean` | `"yes"` | String rather than JSON boolean |
| `List<String>` | `"urgent"` | String instead of array |
| `LocalDate` | `"next Monday"` | Value does not follow specified date format |
| `TicketStatus` | `"WAITING_FOR_AGENT"` | Nonexistent enum |

Do not blindly coerce every value into the expected type. For example, converting the string `"5"` to a number can seem convenient, but broad coercion can hide data bugs and let ambiguous values slip through.

Proceed in this order:

1. Clearly describe types and formats in the schema.
2. Enable `validateSchema()` when structural verification and self-correction are needed.
3. Use concrete Java types, avoiding `Object` when expected data types are known.
4. Validate values after deserialization with Bean Validation.
5. Normalize data only under explicit rules, such as trimming whitespace or normalizing codes to an agreed format.

For dates and times, require ISO-8601 instead of free-form phrasing like "tomorrow". For numbers, require JSON numbers instead of quoted numeric strings.

## 4. Missing Fields and Optional Fields

A missing field and a `null` value are two distinct situations:

- **Missing field:** JSON does not contain the key at all.
- **Null value:** JSON has the key, but its value is `null`.
- **Empty value:** the key holds `""`, `[]`, or `{}`.

JSON Schema uses `required` to specify whether a key must appear. Marking a field optional does not automatically mean every value is accepted; allowing `null` is a separate data-type requirement.

### 4.1. Marking Optional Fields

For instance, `customerReference` may be absent from the result:

```java
record TicketClassification(
    String summary,
    TicketStatus status,
    Integer priority,
    @JsonProperty(required = false) String customerReference
) { }
```

Spring AI's JSON Schema generator supports `@JsonProperty(required = false)` and `@Nullable` to describe optional fields. Inspect the generated schema in tests to confirm the field is omitted from the `required` array.

### 4.2. Allowing or Rejecting Null

Reference types such as `String`, `Integer`, or enums can hold `null` in Java. Primitives such as `int` and `boolean` cannot represent `null`; when you need to distinguish missing data from `0` or `false`, use wrapper types `Integer` and `Boolean`.

Example:

```java
record CustomerSignal(
    String customerName,
    Integer age,
    Boolean verified
) { }
```

If `age` is missing or `null`, the application can distinguish it from `age = 0`. However, the schema must still state clearly which fields are required and which types accept null. Inspect the generated schema and test both JSON missing the key and JSON with a `null` value.

If a required field must not be null, use `@NotNull` in Bean Validation. If a string must contain non-whitespace text, use `@NotBlank`; `@NotNull` only rejects null and still accepts empty strings.

### 4.3. Do Not Assign Ungrounded Default Values

Do not replace every missing field with `0`, `false`, `NEW`, or a default date. Default values can disguise unknown data as seemingly valid data.

Assign defaults only when business rules explicitly define their meaning. For example, if `customerReference` is supplementary information, it can remain null. If `priority` drives processing order, a missing priority should raise a validation error or route the request to a manual review queue.

## 5. Handling Null Values

Nulls can occur in the root object, nested fields, list elements, or enum values. Validate at the right level of data.

Example response with nested structure:

```java
record Address(String city, String postalCode) { }

record CustomerProfile(
    String name,
    Address address
) { }
```

Even when `CustomerProfile` is constructed successfully, `address` or `address.city()` can still be null if the schema allows it. Before using:

```java
if (profile.address() == null || profile.address().city() == null) {
    throw new InvalidStructuredOutputException(
        "Missing city information in address");
}
```

For lists, determine whether a null list, an empty list, and a null element carry different meanings. If the application rejects null elements, check each element before processing.

A helpful rule is preserving the distinction between:

- No data: `null` or omitted field.
- Present but empty: `""`, `[]`.
- Present with valid value: e.g., `"Hanoi"`, `["billing", "login"]`.

Normalize these states only after defining their business semantics.

## 6. Invalid Enums

Enums restrict data to a fixed set of values. Example:

```java
enum TicketStatus {
    NEW,
    IN_PROGRESS,
    RESOLVED
}
```

The model may return `"IN_PROGRESS"`, but might also return `"in progress"`, `"WAITING"`, `"DONE"`, or an invented label. With an enum field, a value unrecognized by Jackson can fail deserialization.

### 6.1. Strict Mode: Reject Invalid Enums

If the enum affects business state or action permissions, keep the enum type in the DTO and reject values outside the set:

```java
enum TicketStatus { NEW, IN_PROGRESS, RESOLVED }

record TicketClassification(
    String summary,
    TicketStatus status
) { }
```

The schema can list valid enum values. When the provider supports structured output, send the schema to the provider; then enable `validateSchema()` to verify the response. If an invalid value still slips through, the converter raises a deserialization error instead of creating a bogus enum.

If you want the model to use aliases differing from Java constant names, inspect the generated schema rather than assuming Jackson enum annotations are always interpreted identically by the schema generator during deserialization. For complex mappings, an intermediate DTO with `String` followed by explicit normalization is usually easier to control.

This is the right choice when status must be exact, such as driving workflows, access control, payments, or data mutations.

### 6.2. Tolerant Mode: Accept Strings and Normalize Explicitly

For classification labels without direct side effects, the application can accept raw strings and map them to a domain enum. This handles casing variations or defined aliases:

```java
import java.util.Locale;

record RawTicketClassification(
    String summary,
    String status
) { }

enum TicketStatus { NEW, IN_PROGRESS, RESOLVED, UNKNOWN }

static TicketStatus normalizeStatus(String raw) {
    if (raw == null || raw.isBlank()) {
        return TicketStatus.UNKNOWN;
    }

    return switch (raw.trim().toUpperCase(Locale.ROOT)) {
        case "NEW", "OPEN" -> TicketStatus.NEW;
        case "IN_PROGRESS", "PROCESSING" -> TicketStatus.IN_PROGRESS;
        case "RESOLVED", "CLOSED" -> TicketStatus.RESOLVED;
        default -> TicketStatus.UNKNOWN;
    };
}
```

Aliases such as `OPEN`, `PROCESSING`, or `CLOSED` are accepted only because the application explicitly declares them. Other values map to `UNKNOWN` so they can be reported or routed for manual review.

Never silently turn an unknown enum into a default state like `NEW`. `UNKNOWN` is likewise not a status suitable for taking arbitrary actions; the service must handle this case explicitly.

### 6.3. When to Use Jackson's Enum Fallback?

Jackson has a mechanism to map unknown enum values to a default constant via `@JsonEnumDefaultValue` combined with `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`. This fits tolerant data, but requires controlling the `JsonMapper` actually used by the converter.

If you are unsure of Spring AI's mapper configuration, an easier-to-control approach is using an intermediate DTO with a `String` field and normalizing in an application function as shown above. That way, unexpected values do not silently disappear during deserialization.

## 7. Combining JSON Schema with Jakarta Bean Validation

Schemas check JSON structure, data types, required fields, and constraints expressible in the schema. Bean Validation checks constraints on Java objects after deserialization. The two layers complement each other.

Example:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

record TicketClassification(
    @NotBlank @Size(max = 300) String summary,
    @NotNull TicketStatus status,
    @NotNull @Min(1) @Max(5) Integer priority,
    @JsonProperty(required = false) String customerReference
) { }
```

Add the `spring-boot-starter-validation` dependency if the project does not yet include a Jakarta Bean Validation implementation.

After Spring AI converts the response into an object, run the validator:

```java
import org.springframework.stereotype.Component;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import java.util.Set;
import java.util.stream.Collectors;

@Component
public class TicketOutputValidator {

    private final Validator validator;

    public TicketOutputValidator(Validator validator) {
        this.validator = validator;
    }

    public void validate(TicketClassification value) {
        Set<ConstraintViolation<TicketClassification>> violations =
            validator.validate(value);

        if (!violations.isEmpty()) {
            String details = violations.stream()
                .map(v -> v.getPropertyPath() + ": " + v.getMessage())
                .collect(Collectors.joining("; "));

            throw new InvalidStructuredOutputException(details);
        }
    }
}
```

`InvalidStructuredOutputException` is an application business exception, for example:

```java
public class InvalidStructuredOutputException extends RuntimeException {
    public InvalidStructuredOutputException(String message) {
        super(message);
    }
}
```

Annotations like `@NotBlank`, `@Min`, `@Max`, and `@Size` are Java-layer checks executed after object instantiation. Do not assume every Bean Validation annotation automatically becomes a JSON Schema constraint. If a condition must be checked prior to deserialization, express it in the schema or validate additionally afterward.

## 8. Distinguishing Schema Validation from Business Validation

A response can be completely valid against JSON Schema yet still violate business logic.

Examples:

- `priority = 3` is a valid integer in range 1–5, yet the request is a severe incident requiring priority 5 per known business rules.
- `status = RESOLVED` is a valid enum, yet `resolvedAt` has no data.
- `customerReference` is a valid string, yet belongs to another customer.
- `amount = 100` is a positive number, yet exceeds the allowed limit.

A schema cannot verify access permissions or real database state on its own. Services must check those conditions against trusted data sources.

Never use model-generated data to determine identity, permissions, ownership, or financial state. Such data must be retrieved from or verified against authoritative systems.

## 9. Self-Correction with validateSchema()

In Spring AI 2.1.0, `validateSchema()` enables `StructuredOutputValidationAdvisor`. When a response fails JSON Schema validation, Spring AI appends the validation error details to the prompt and calls the model again. By default, there are up to three attempts.

```java
TicketClassification result = chatClient.prompt()
    .user("Classify the following support request: " + requestText)
    .call()
    .entity(TicketClassification.class, spec -> spec.validateSchema());
```

It can be combined with provider-native structured output:

```java
TicketClassification result = chatClient.prompt()
    .user("Classify the following support request: " + requestText)
    .call()
    .entity(TicketClassification.class, spec -> spec
        .useProviderStructuredOutput()
        .validateSchema());
```

Notes when using self-correction:

- Default retries are capped at three attempts, not infinite retries.
- Each retry consumes additional latency and tokens; reported usage accumulates across validation attempts.
- `validateSchema()` requires a complete response and therefore cannot be used with `.stream()`.
- Tool calls and refusals/safety-filtered responses are not treated as normal schema errors for retrying.
- Schema validation does not replace Bean Validation and business validation.

If you need to customize retry counts or schemas, register a `StructuredOutputValidationAdvisor` explicitly. Keep retry counts small with time and cost bounds.

## 10. Handling JSON with Prose or Markdown Fences

`BeanOutputConverter` expects parseable JSON. If the model answers like this:

````text
Here is the classification result:
```json
{"summary":"Unable to log in","status":"NEW","priority":2}
```
````

the surrounding prose can cause the default converter to fail. Spring AI allows using a custom `StructuredOutputConverter<T>` to strip the wrapper and delegate parsing to `BeanOutputConverter`.

A custom converter should:

1. Strip only a properly formatted Markdown fence if present.
2. Reject ambiguous content or multiple unexpected JSON objects.
3. Call the standard converter to parse and preserve type mapping rules.
4. Delegate both `getFormat()` and `getJsonSchema()` so provider-native output and schema validation still work.

Avoid overly broad regexes that extract any `{...}` block out of prose. That approach can accidentally grab example JSON or unrelated text.

## 11. Handling Errors at the Service Boundary

The service layer should distinguish provider errors, parse errors, and business validation errors. Each group requires a different response:

| Error | Mitigation |
|---|---|
| Provider timeout/5xx/rate limit | Bounded retries per provider policy, or return temporary service error |
| Unparseable JSON | Use schema validation/custom converter if appropriate; if still failing, return unprocessable output state |
| Wrong type/missing required field/invalid enum | Ask model to fix via `validateSchema()` or reject result |
| Bean Validation failure | Log violating fields; optionally run one controlled correction or route to review |
| Business validation failure | Trigger no action; fetch authoritative data from system and handle per business flow |
| Guardrail/refusal/safety filter | Apply safety policy; do not retry like an ordinary parse error |

Never catch all exceptions and return an empty object with default fields. That prevents clients from distinguishing valid model output from a masked failure.

If extra retries are needed for business errors, cap attempts, send only essential error info, and avoid putting stack traces or sensitive data into prompts. Never retry side-effecting operations such as payments or record updates unless idempotency is guaranteed.

## 12. Testing Faulty Data Cases

Test converters, schemas, Bean Validation, and domain mappers independently. A minimal test matrix:

| Input Data | Expected Outcome |
|---|---|
| Valid JSON, all fields present | Deserializes and validates successfully |
| Malformed JSON syntax | Converter throws parse error |
| `priority` is a string instead of a number | Schema or deserializer rejects |
| Missing required `status` | Schema validation fails |
| `customerReference` omitted | Accepted if field is defined as optional |
| `summary` is `null` | Bean Validation rejects if annotated `@NotBlank` |
| `summary` is an empty string | Bean Validation rejects |
| `priority` outside range 1–5 | Bean Validation rejects |
| `status` is an unknown enum | Schema/deserializer rejects or tolerant mapper converts to `UNKNOWN` |
| Valid status contradicting DB data | Business validation rejects |

Example unit test for Bean Validation:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

class TicketClassificationValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void acceptsValidClassification() {
        var value = new TicketClassification(
            "Unable to log in", TicketStatus.NEW, 3, null);

        assertTrue(validator.validate(value).isEmpty());
    }

    @Test
    void rejectsBlankSummaryAndOutOfRangePriority() {
        var value = new TicketClassification(
            " ", TicketStatus.NEW, 8, null);

        assertFalse(validator.validate(value).isEmpty());
    }
}
```

Integration tests with a model should verify conversion capability and retry behavior, without requiring the model to always return a fixed string. Outputs are non-deterministic; test structure, valid values, and error-handling policies.

## 13. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `.entity()` throws parse error | Malformed JSON or prose/fences | Use clearer prompts or a custom converter with narrow cleanup rules |
| Java field receives null | Model omitted field or returned JSON null | Check required/nullable, use wrapper types and Bean Validation |
| Number returned as string | Unclear schema/prompt, provider does not enforce type | Require JSON number and enable schema validation |
| Enum deserialization fails | Value outside enum | Use strict enum or raw String with explicit normalization |
| Valid schema but wrong data | Schema does not express business rules | Run Bean Validation and domain/DB checks |
| Retries fail to fix response | Unsupported model/provider or non-schema error | Cap retries, preserve original error, and fall back |
| Refused response treated as parse error | Refusal or safety filter is a distinct state | Check finish reason/guardrail exception and apply refusal policy |
| Streaming fails with validateSchema | Validation needs the complete response | Use `.call().entity(...)` for typed output with schema validation |

## 14. Self-Check Questions

1. Distinguish JSON parse errors, schema validation errors, Bean Validation errors, and business validation errors.
2. Why does an optional field not automatically mean it accepts `null`?
3. When should `Integer` be used instead of `int` in a model-output DTO?
4. How does `validateSchema()` work and what is its default retry limit?
5. How does `useProviderStructuredOutput()` differ from post-response validation?
6. Why do strict enums suit workflows while raw Strings can suit low-risk classification labels?
7. Why is Bean Validation still needed even when JSON Schema is used?
8. Which cases should not be retried as schema errors?

## Conclusion

To handle structured output reliably, separate JSON parsing, JSON Schema validation, Java constraint checks, and business-rule verification into clear steps. Use provider-native structured output and `validateSchema()` to cut structural errors; use wrapper types, optional annotations, and Bean Validation to govern missing/null fields; use strict enums or explicit normalization for enum values; and only use data after the service verifies business preconditions. When failures persist, return a controlled error state instead of silently fabricating defaults.

## References

- [Spring AI 2.1.0 – Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
- [Spring AI 2.1.0 – Schema Validation & Self-Correction](https://docs.spring.io/spring-ai/reference/api/structured-output/validation.html)
- [Spring AI 2.1.0 – Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html)
- [Spring AI – Provider-Native Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output/native.html)
- [Spring AI – JSON Schema Generator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/util/json/schema/JsonSchemaGenerator.html)
- [Jakarta Bean Validation](https://beanvalidation.org/)
