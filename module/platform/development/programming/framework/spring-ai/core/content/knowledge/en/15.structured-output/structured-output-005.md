# Distinguishing JSON Mode, JSON Schema, and Format Instructions

When a Spring Boot application needs to receive data from a model as JSON, three approaches are commonly discussed: requesting via the prompt, enabling the provider's JSON mode, and using JSON Schema to describe the output structure. They offer different levels of constraint. Natural-language format instructions guide the model; JSON mode focuses on forcing syntactically valid JSON according to the provider's capability; JSON Schema describes the fields, data types, and structural constraints the output must follow.

Spring AI provides `StructuredOutputConverter` and APIs such as `ChatClient.call().entity(...)` to convert model content into Java types. This conversion mechanism makes it convenient for applications to work with objects, but it should not be confused with structured output modes enforced by the provider at the API layer. Regardless of which approach is used, the backend must still validate data and business rules before using the result.

## 1. Why Distinguish Between the Three Approaches?

Suppose an application classifies support requests into JSON:

```json
{
  "summary": "The customer asked about delivery time.",
  "category": "DELIVERY",
  "priority": "NORMAL"
}
```

The application needs to parse the result and feed the fields into a ticket processing flow. There are three separate questions:

1. Does the model generate text with valid JSON syntax?
2. Does the JSON match the expected structure, including exact field names and data types?
3. Are the values accurate with respect to the source data and business rules?

A prompt can ask for all three, but it is only guidance. JSON mode primarily addresses the first question. JSON Schema can constrain the second question structurally if the model and provider support it. The third question always requires evaluation or verification in the application.

## 2. Prompt Format Instructions

This is the simplest approach: describe the desired return structure in the system or user message.

```text
Classify the following support request.

Return only a single JSON object with three fields:
- summary: string, summary in English.
- category: one of BILLING, DELIVERY, PRODUCT, OTHER.
- priority: one of LOW, NORMAL, HIGH.

Do not add Markdown, code fences, or text outside the JSON.
If data is missing, choose category OTHER and state what is missing in summary.
```

In Spring AI, instructions can be placed in `ChatClient`:

```java
String content = chatClient.prompt()
    .system("""
        Classify the support request.
        Return only a single valid JSON object without Markdown.
        category may only be BILLING, DELIVERY, PRODUCT, or OTHER.
        priority may only be LOW, NORMAL, or HIGH.
        """)
    .user(customerMessage)
    .call()
    .content();
```

The advantage of this approach is that it is easy to write, flexible, and works with most conversational models. However, the model may still:

- Add introductory text or code fences around the JSON.
- Use wrong field names or wrong data types.
- Return an enum value outside the allowed list.
- Omit required fields or add unwanted ones.
- Produce invalid JSON when the response is truncated or the prompt is contradictory.

Therefore, prompt-only fits human-readable outputs or quick experiments. If the backend needs to parse the result, a parser and validation are required; never treat a "return JSON only" instruction as a formatting guarantee.

## 3. What Is JSON Mode?

JSON mode is an output mode offered by some provider APIs. The application sends a request with JSON mode enabled, and the provider configures the model to return content with valid JSON syntax under that API's contract.

A conceptual request payload might look like this:

```json
{
  "response_format": {
    "type": "json_object"
  }
}
```

This illustrates a provider API shape, not a shared Java configuration across all Spring AI integrations. Property names, option types, and how to enable JSON mode depend on the provider, model, and starter version.

JSON mode reduces syntax errors such as trailing commas or explanatory prose outside the object. However, it typically does not define a fixed schema. The JSON can still:

- Omit `category` or `priority`.
- Return `priority` as a number instead of a string.
- Include extra fields the application does not know how to handle.
- Contain enum values disallowed by business rules.
- Be syntactically valid while having wrong content.

Thus, JSON mode is not equivalent to JSON Schema. Prompts should still describe expected fields so the model understands data semantics; the backend must still parse and validate the output.

### 3.1. When Should JSON Mode Be Used?

JSON mode is useful when the provider supports it and the application needs syntactically valid JSON without yet needing API-enforced schemas. For example, an internal task generating flexible objects with varying fields, or an intermediate step where the backend still applies its own validation logic.

Before enabling it, verify that the specific model supports JSON mode. Some providers only support it on certain models or endpoints. Some APIs also require the prompt to explicitly mention JSON; otherwise, the request may be rejected or the model may fail to produce useful output.

## 4. What Is JSON Schema?

JSON Schema is a language for describing JSON data structures. A schema can define:

- The root type of the output, such as `object`, `array`, `string`, `number`, or `boolean`.
- Allowed fields and each field's type.
- Required fields via `required`.
- Allowed value sets via `enum`.
- Numeric bounds, string lengths, element counts, and nested structures.
- Whether extra fields are allowed via `additionalProperties`.

Example schema for ticket classification results:

```json
{
  "type": "object",
  "properties": {
    "summary": {
      "type": "string"
    },
    "category": {
      "type": "string",
      "enum": ["BILLING", "DELIVERY", "PRODUCT", "OTHER"]
    },
    "priority": {
      "type": "string",
      "enum": ["LOW", "NORMAL", "HIGH"]
    }
  },
  "required": ["summary", "category", "priority"],
  "additionalProperties": false
}
```

This schema describes the structure the application expects. Some providers offer native structured output/JSON Schema modes that use the schema to constrain output directly during generation. Support may cover only a subset of JSON Schema; check limits on data types, nested fields, unions, optional fields, enums, and supported keywords.

JSON Schema validates structure. It does not prove that `summary` accurately reflects the question or that `priority` is the right business decision. For instance, `priority: "LOW"` is completely valid under the schema yet wrong if a customer reports losing a high-value shipment.

## 5. Comparing the Three Approaches

| Criterion | Prompt Format Instructions | JSON Mode | JSON Schema / Native Structured Output |
|---|---|---|---|
| How it works | Guides the model with text | Enables the provider's JSON mode | Sends a schema for the provider/model to constrain structure if supported |
| Valid JSON syntax | Not guaranteed | Usually guaranteed by the API when supported | Usually constrained together with the schema |
| Field names and types | Guidance only | Not necessarily constrained | Explicitly defined in the schema |
| Enums and required fields | Guidance only | Not necessarily constrained | Constrainable within the supported schema subset |
| Compatibility | Broad | Provider/model-dependent | Depends on provider/model and schema subset |
| Business validation | Application must do it | Application must do it | Application must still do it |

None of the approaches completely removes output verification. Choose the constraint level based on the impact of bad data, provider capabilities, and integration cost.

## 6. Using StructuredOutputConverter in Spring AI

Spring AI provides the `StructuredOutputConverter<T>` abstraction to turn model-generated text into a Java type. `BeanOutputConverter<T>` can generate format instructions from a Java class and parse response content into an object.

Example result type definition:

```java
public record TicketClassification(
    String summary,
    Category category,
    Priority priority
) {
    public enum Category {
        BILLING, DELIVERY, PRODUCT, OTHER
    }

    public enum Priority {
        LOW, NORMAL, HIGH
    }
}
```

With `ChatClient`, you can request direct conversion to a Java type:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class TicketClassificationService {

    private final ChatClient chatClient;

    public TicketClassificationService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public TicketClassification classify(String customerMessage) {
        return chatClient.prompt()
            .system("""
                Classify the customer support request.
                Write summary in English.
                Choose category and priority from the enums in the result type.
                Do not add facts that are not in the request.
                """)
            .user(customerMessage)
            .call()
            .entity(TicketClassification.class);
    }
}
```

`.entity(TicketClassification.class)` uses the structured output conversion mechanism to guide and convert the response into an object. This mechanism should not be mistaken for every provider automatically enabling native JSON Schema mode. Depending on the converter and integration, formatting may be guided via prompt instructions and parsed on the application side.

If you want to drive the converter directly, you can use `BeanOutputConverter`:

```java
import org.springframework.ai.converter.BeanOutputConverter;

BeanOutputConverter<TicketClassification> converter =
    new BeanOutputConverter<>(TicketClassification.class);

String formatInstructions = converter.getFormat();

String content = chatClient.prompt()
    .user(user -> user.text("""
        Classify the following request:
        {customerMessage}

        {formatInstructions}
        """)
        .param("customerMessage", customerMessage)
        .param("formatInstructions", formatInstructions))
    .call()
    .content();

TicketClassification result = converter.convert(content);
```

`getFormat()` returns the format instructions generated by the converter; `convert(...)` parses text into the Java type. If the content does not conform, conversion can fail. The application must catch errors at the service boundary and return an appropriate status rather than assuming the converter can repair every malformed output.

## 7. Native JSON Schema and Spring AI

When a provider supports native JSON Schema, the application can pass provider-specific response format or structured output options. In Spring AI, these options are typically expressed through the corresponding integration's options types rather than a single uniform Java configuration across all providers.

Conceptual example of a schema-constrained request:

```json
{
  "response_format": {
    "type": "json_schema",
    "json_schema": {
      "name": "ticket_classification",
      "strict": true,
      "schema": {
        "type": "object",
        "properties": {
          "summary": { "type": "string" },
          "category": {
            "type": "string",
            "enum": ["BILLING", "DELIVERY", "PRODUCT", "OTHER"]
          },
          "priority": {
            "type": "string",
            "enum": ["LOW", "NORMAL", "HIGH"]
          }
        },
        "required": ["summary", "category", "priority"],
        "additionalProperties": false
      }
    }
  }
}
```

This payload illustrates the structure of an API supporting JSON Schema response formats; not every provider uses the exact same field names or structure. In Java code, use the response-format/options types provided by the active provider starter and check the documentation for that version. Do not pass JSON Schema into generic `ChatOptions` expecting every adapter to interpret it identically.

When using native schemas, verify:

1. Whether the model ID supports structured output.
2. Which JSON Schema keywords the provider supports.
3. Whether strict mode, schema name, or required fields have specific constraints.
4. How the provider returns refusals, schema errors, or token-truncated content.
5. Whether the Spring AI version in use fully maps the provider's response format.

Native JSON Schema usually fits backend flows that heavily depend on structure, especially when wrong field names or types would break downstream steps. Even so, it still does not replace business validation.

## 8. Choosing an Approach by Requirement

| Scenario | Starting Choice | Reason |
|---|---|---|
| Prompt experimentation or human-readable JSON | Format instructions | Minimal setup, easy to iterate |
| Need valid JSON syntax and provider supports it | JSON mode | Reduces syntax errors without a full schema |
| Backend parses objects with explicit fields, enums, and types | Native JSON Schema if available | Stronger structural constraints |
| Want to map model text to Java objects in Spring AI | `BeanOutputConverter` or `.entity(Class)` | Convenient integration with application types |
| Provider does not support JSON mode/schema | Prompt + converter + validation | Maintains compatibility, though parse errors must be handled |

Approaches can be combined. For example, use native JSON Schema to constrain the response, `ChatClient.entity(...)` or a converter to convert it to an object, and then run business validation on the backend. Avoid defining multiple divergent schemas for the same DTO that could drift the contract between prompt, provider, and code.

## 9. Post-Parse Validation

After receiving the object, the application must still check conditions a schema cannot prove:

- Does `summary` accurately reflect the request content?
- Does `category` align with the source data and product taxonomy?
- Does `priority` follow ticket handling policies?
- Is there sensitive data or out-of-scope content?
- Is the result sufficiently grounded to trigger the next action?

Example using Bean Validation for baseline constraints:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record TicketClassification(
    @NotBlank
    @Size(max = 240)
    String summary,
    Category category,
    Priority priority
) {
    public enum Category {
        BILLING, DELIVERY, PRODUCT, OTHER
    }

    public enum Priority {
        LOW, NORMAL, HIGH
    }
}
```

The application can invoke the validator after conversion. For records or DTOs instantiated outside Spring MVC, do not assume annotations execute automatically; call the Bean Validation API explicitly or validate via a configured component. Checks for business relationships, permissions, and data provenance must be written separately.

Never execute payments, order cancellations, or data mutations solely because JSON parsing succeeded. Model output remains untrusted data and must pass through the same authorization, confirmation, and business-rule checks as any other input.

## 10. Handling Errors and Incomplete Outputs

Common failure modes include:

| Symptom | Possible Cause | Mitigation |
|---|---|---|
| JSON parse failure | Prompt-only non-compliance or truncated response | Inspect finish reason, token limits, and converter; retry with limits if appropriate |
| Valid JSON but missing fields | JSON mode does not enforce a schema | Use an appropriate schema and validate required fields |
| Invalid enum | Unclear instructions or provider/model lacks constraint support | Define enums in the schema and validate after parsing |
| Schema rejected by provider | Unsupported keyword or structure | Check schema subset, model ID, and API version |
| `.entity(...)` throws conversion error | Text cannot be converted into the Java type | Log error safely, inspect content, and discard partial objects |
| Valid object but business-wrong | Schema only constrains structure | Verify source data and business rules |

Retries should be bounded and used only when regeneration can realistically recover from the error. Do not retry indefinitely or fix JSON with naive string manipulation like stripping code fences, trailing commas, or trimming arbitrary text; altering text can change data meaning. If recovery is necessary, parse through a controlled pipeline, record that the result was repaired, and still run full validation.

## 11. Security and Trust Boundaries

A schema is not an authorization mechanism. A JSON object containing a valid `accountId` field does not mean the user is allowed to access that account. The backend must authenticate identity and check permissions before querying or taking action.

Principles to maintain:

1. Never let the model decide access permissions or the active tenant.
2. Never execute SQL, shell commands, URLs, or tool arguments just because they appear in valid JSON.
3. Only include data in the prompt that the user is authorized to see.
4. Never ask the model to return API keys, tokens, or unnecessary sensitive data.
5. Validate content and values before writing to a database or triggering workflows.
6. Redact prompts, responses, and tool results when logging.

JSON mode and JSON Schema can reduce formatting bugs, but they do not eliminate prompt injection, hallucination, or business logic errors.

## 12. Layer-by-Layer Testing

Separate tests so you know where failures originate:

| Layer | What Is Tested | Testing Approach |
|---|---|---|
| Prompt | Model receives the expected request and schema/instructions | Unit test prompt builder or template variables |
| JSON mode/schema | Provider accepts the response format | Dedicated integration tests per model/provider |
| Converter | JSON text maps to the right Java type | Unit tests with valid and invalid JSON fixtures |
| Bean Validation | Required fields, lengths, and enums | Validator unit tests |
| Business logic | Classification, permissions, and action preconditions | Service unit tests with mock data |
| Model quality | Whether content is accurate and grounded in input | Evaluation on representative inputs over multiple runs |

Example converter test independent of any provider:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ai.converter.BeanOutputConverter;
import static org.assertj.core.api.Assertions.assertThat;

class TicketClassificationConverterTest {

    @Test
    void shouldConvertValidJson() {
        BeanOutputConverter<TicketClassification> converter =
            new BeanOutputConverter<>(TicketClassification.class);

        TicketClassification result = converter.convert("""
            {
              "summary": "Customer asked about delivery time.",
              "category": "DELIVERY",
              "priority": "NORMAL"
            }
            """);

        assertThat(result.category())
            .isEqualTo(TicketClassification.Category.DELIVERY);
        assertThat(result.priority())
            .isEqualTo(TicketClassification.Priority.NORMAL);
    }
}
```

This test verifies converting sample JSON into a Java type. It does not prove a real provider will always produce valid JSON or accurate classification content. Integration tests and quality evaluations must be run separately with the model ID and configuration recorded.

## 13. Selection Checklist

- [ ] Determine whether the output is for human readers or backend parsing.
- [ ] If using format instructions only, describe the structure clearly and still parse/validate.
- [ ] If valid JSON syntax is required, check the provider's and model's JSON mode.
- [ ] If fields, types, enums, and required constraints must be enforced, check native JSON Schema support.
- [ ] If Java objects are needed, choose a converter or `.entity(Class)` and understand the conversion mechanism in use.
- [ ] Validate structure and business rules after parsing.
- [ ] Handle refusals, empty output, truncated responses, and converter errors.
- [ ] Test prompt, provider format, converter, and business logic separately.
- [ ] Never treat valid JSON as proof of accurate or authorized data.

JSON mode, JSON Schema, and format instructions solve different levels of the problem. Prompts describe intent; JSON mode focuses on syntax; JSON Schema constrains structure according to provider capability; Spring AI converters turn results into Java types. Combining these layers properly and always validating on the backend produces a structured output pipeline that is testable, safe, and aligned with Spring Boot application requirements.
