# Structured Output

## Provider-Native Structured Output

When an application needs to read a field, store data, or branch based on a model's output, free text is usually not enough. The application needs an object with an explicit type and structure, such as a support ticket classification containing `category`, `priority`, and `needsHumanReview`.

Spring AI supports converting model responses into Java types via `.entity(...)`. By default, Spring AI generates a JSON Schema from the target type, includes format instructions in the prompt, and then parses the JSON returned by the model. With **provider-native structured output**, the schema is sent directly in the provider's API request. The provider and model use their own output-constraining mechanism to restrict the response to the schema rather than merely reading prompt instructions.

```mermaid
flowchart TD
    A[Define Java record and schema] --> B[ChatClient.entity]
    B --> C[useProviderStructuredOutput]
    C --> D[Spring AI passes schema into provider options]
    D --> E[Provider API enforces schema constraints]
    E --> F[Model generates structured response]
    F --> G[Spring AI parses into Java object]
    G --> H[Application validates types and business rules]
    H --> I[Feed result into domain logic]
```

### 1. Distinguishing Prompt-Based and Provider-Native

Both approaches can return a Java object, but their enforcement mechanisms differ:

| Approach | Mechanism | Level of Guarantee |
| --- | --- | --- |
| Default structured output | Schema is converted into text instructions in the prompt; a converter then parses the returned content | The model is asked to comply, but may return wrong structure or add prose |
| Provider-native structured output | Schema is sent in the dedicated API field for structured output/JSON Schema | The provider enforces constraints at the request and model runtime layer; support depends on the model and accepted schema subset |
| JSON mode | Requests the response to be valid JSON | Guarantees JSON syntax per the API, but not necessarily application schema fields, types, and rules |

For example, saying "return JSON" does not specify that `priority` must belong to `LOW`, `MEDIUM`, or `HIGH`. JSON mode might produce valid JSON yet still emit `priority: "URGENT"`. JSON Schema can restrict this enum if the provider supports that schema feature.

Provider-native does not replace business checks. A schema can constrain a field to an integer, yet cannot verify on its own that the number matches records in the system. The application must still validate permissions, validity, data provenance, and cross-field relationships.

### 2. Declaring a Java Type as the Output Contract

Start with a Java type representing the exact data needed by the rest of the application. Example support ticket classification:

```java
import java.util.List;

public enum TicketCategory {
    BILLING,
    DELIVERY,
    ACCOUNT,
    TECHNICAL,
    OTHER
}

public enum TicketPriority {
    LOW,
    MEDIUM,
    HIGH
}

public record TicketClassification(
    TicketCategory category,
    TicketPriority priority,
    String summary,
    boolean needsHumanReview,
    List<String> evidenceIds
) {}
```

The record explicitly states field names and data types. Enums narrow the valid value sets for `category` and `priority`; `boolean` represents a review flag; the `evidenceIds` list holds reference IDs provided by the application.

Do not add fields just because the model can generate them. Each field should serve a concrete decision or workflow in the application. Avoid putting fields like `isAuthorized`, `canRefund`, or `approved` in the output and using them directly to grant permissions or approve transactions. The model may propose or classify; decision authority must live in business logic.

### 3. Requesting Provider-Native via ChatClient

With the current Spring AI API, `EntityParamSpec.useProviderStructuredOutput()` enables provider-supported structured output for that call:

```java
TicketClassification result = chatClient.prompt()
    .system("""
        You classify customer support requests.
        Use only the request content and the provided evidence IDs.
        If facts are insufficient, set needsHumanReview to true.
        Do not invent evidence IDs.
        """)
    .user("""
        Classify the following request:
        The customer has not received order ORD-2048 even though the status
        shows delivered. The customer asks for a re-check.

        Allowed evidence IDs to reference: [ORDER-2048, DELIVERY-LOG-17]
        """)
    .call()
    .entity(TicketClassification.class,
        spec -> spec.useProviderStructuredOutput());
```

In this flow, Spring AI generates the schema from `TicketClassification`, then sends the schema to the provider via options supporting structured output. When the provider and model do not support native structured output, Spring AI may ignore this flag and fall back to the default prompt-based path. Therefore, verify the exact provider, model ID, API version, and Spring AI release before relying on native capabilities.

`.entity(...)` is a synchronous operation after `.call()`. It returns the parsed Java object; when only the typed result is needed, this API is more convenient than retrieving a raw JSON string and parsing it manually with Jackson.

### 4. Combining Provider Constraints with validateSchema()

Provider-native and `validateSchema()` address two different layers:

- `useProviderStructuredOutput()` sends the schema to the provider to constrain formatting directly at the API level.
- `validateSchema()` validates the received data and can ask the model to repair its response if it fails schema checks.

Both can be combined:

```java
TicketClassification result = chatClient.prompt()
    .user("Classify support request: Customer cannot log in.")
    .call()
    .entity(TicketClassification.class, spec -> spec
        .useProviderStructuredOutput()
        .validateSchema());
```

Under Spring AI 2.1.0 defaults, the schema self-correction loop retries up to three times. This can incur additional requests, latency, and cost. Review application retry limits, timeouts, and error types; do not use retries to mask schemas unsupported by the provider or invalid requests.

`validateSchema()` checks structure against the generated schema. It does not prove factual accuracy. For example, `evidenceIds` may be a type-valid list of strings yet contain nonexistent IDs. The application must cross-check each ID against the actual source list.

### 5. Retrieving Both the Parsed Object and ChatResponse

`.entity(...)` returns the target type. When you need both the structured result and call metadata, use `.responseEntity(...)`:

```java
import org.springframework.ai.chat.model.ChatResponse;

var response = chatClient.prompt()
    .user("Classify request: Customer needs to update shipping address.")
    .call()
    .responseEntity(TicketClassification.class,
        spec -> spec.useProviderStructuredOutput());

TicketClassification classification = response.entity();
ChatResponse rawResponse = response.response();
```

The `ChatResponse` object lets you inspect metadata such as model and token usage if returned by the provider. This data is useful for observing cost, latency, and which model handled the request. Metadata may be incomplete on some providers or modes, so handle missing fields rather than assuming all fields are always present.

### 6. JSON Mode vs. JSON Schema

Some providers offer multiple output formatting modes. Choose the right level of constraint:

| Mode | Goal | Example |
| --- | --- | --- |
| Text | Free-form prose | An explanation sentence or summary paragraph |
| JSON mode / `JSON_OBJECT` | Syntactically valid JSON | `{ "category": "DELIVERY" }` |
| JSON Schema / `JSON_SCHEMA` | JSON conforming to a supplied schema | `category` accepts only allowed enums, `needsHumanReview` must be boolean |

JSON mode is useful when you only need parseable JSON. When downstream consumers need a stable field and type contract, prefer JSON Schema if supported by the model/provider. Both still require parsing and data verification after receipt.

For OpenAI, Spring AI provides `response-format.type` options such as `JSON_OBJECT` and `JSON_SCHEMA`; `JSON_SCHEMA` mode requires an accompanying schema. When using the portable API `.entity(..., spec -> spec.useProviderStructuredOutput())`, Spring AI uses the model's options to pass the schema according to the provider integration. Do not configure JSON mode alone and assume it automatically carries the DTO's schema.

### 7. Provider-Specific Differences and Support Conditions

Native structured output is not uniform across all models. Spring AI 2.1.0 documentation lists supported integrations, yet specific models and accepted JSON Schema subsets still need verification:

| Provider | Native Mechanism | Items to Verify |
| --- | --- | --- |
| OpenAI | Structured Outputs with JSON Schema; separate JSON mode available | Model schema support, API, and JSON Schema subset; top-level arrays not supported in native structured output |
| Anthropic Claude | Structured output extension, schema configured via API | Spring AI 2.1.0 docs require `claude-sonnet-4-6` or newer; object schemas require `additionalProperties: false` |
| Google GenAI | `responseSchema` | Specific Gemini model and schema types accepted by the API |
| Mistral AI | `response_format` with JSON object or JSON Schema | Model and API support for JSON Schema |
| Ollama | Per-model JSON Schema/format | Capabilities vary by local model; must test with the exact installed model and version |

Spring AI 2.1.0 native structured output docs also describe support for Qxotic jinfer, where schemas can be compiled into grammars. Provider and model lists evolve across releases; consult the documentation for your project's exact version before enabling.

For example, current Anthropic documentation requires `claude-sonnet-4-6` or higher for JSON Schema output and requires `additionalProperties: false` on every object in the schema. This requirement illustrates why you cannot take a generic schema and assume every provider accepts it unmodified.

### 8. Designing Schemas for Cross-Provider Compatibility

JSON Schema is a broad specification, but providers typically support only a subset. To improve compatibility:

1. Use an object as the root schema when providers require a top-level object.
2. Explicitly declare required fields and each field's data type.
3. Use enums for finite value sets.
4. Declare required fields according to the provider's contract.
5. Set `additionalProperties: false` if required by the provider or if the application rejects out-of-schema fields.
6. Avoid overly deep nesting and complex constructs when unnecessary.
7. Check how nullable/optional fields are represented in the provider's API.

Common limitations in native schemas include `$ref`, deeply nested arrays, `allOf`/`anyOf`/`oneOf`, regex patterns, and recursive types. Support varies by provider. If a schema is complex, consider flattening the structure, splitting the task into smaller steps, or falling back to prompt-based conversion where appropriate.

For instance, OpenAI Structured Outputs does not accept a top-level JSON array as a response schema. If multiple records must be returned, wrap the list inside a record:

```java
import java.util.List;

public record TicketBatch(List<TicketClassification> tickets) {}

TicketBatch batch = chatClient.prompt()
    .user("Classify the three provided support requests.")
    .call()
    .entity(TicketBatch.class,
        spec -> spec.useProviderStructuredOutput());
```

The root schema is now an object with a `tickets` field containing an array, matching OpenAI native structured output's top-level object requirement. If another provider supports top-level arrays, that capability must still be checked against its own documentation.

### 9. Handling Refusals, Truncation, and Parse Errors

A schema does not guarantee every request returns a usable object. The model may refuse the request, the provider may return an error, the response may be truncated due to token limits, or the schema may be rejected before generation.

| Scenario | Symptom | Mitigation |
| --- | --- | --- |
| Unsupported schema | Provider rejects request or reports schema error | Simplify schema or use a supported model/API |
| Model lacks native output support | Native flag is not applied, request falls back to prompt-based | Verify capability; do not assume native is active |
| Refusal | Model declines the request content | Handle as a distinct business state; do not parse as a successful result |
| Truncated output | Trailing JSON missing or parse failure | Increase output limits appropriately, check finish reason, and retry with control |
| Deserialization error | JSON cannot map into Java type | Inspect schema, converter, enums, numeric types, and required fields |
| Valid schema but wrong data | Nonexistent ID, out-of-range number, or invalid field relationship | Run business validation after parsing |

Do not retry every error. Authentication errors, invalid schemas, or unsupported models are rarely fixed by resending the same request. Retries must have bounded attempts, backoff, and cost tracking.

### 10. Checking Java Types and Business Rules After Parsing

Provider-native focuses on data shape. Applications should validate at least two layers after receiving the object:

- **Structural validation:** required fields non-null, string lengths, numeric ranges, enums, and element count limits.
- **Business validation:** whether IDs exist, sources belong to the request, dates are valid, statuses are appropriate, and the user has permission to perform the next action.

To add structural checks at the Java layer, you can use Jakarta Bean Validation. Here is an annotated version of the record from the earlier example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

public record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull TicketPriority priority,
    @NotBlank @Size(max = 500) String summary,
    boolean needsHumanReview,
    @NotNull @Size(max = 10) List<@NotBlank String> evidenceIds
) {}
```

Adding annotations does not mean objects returned from `.entity(...)` are automatically validated. Invoke `Validator` or an application validation layer after parsing. Next, verify that `evidenceIds` belong to the supplied source list and that the user is permitted to view those sources.

Never use model-generated values for authorization or automatic approval decisions. For example, `needsHumanReview = false` is only a classification output; the application may still require human review based on risk policies, monetary thresholds, or request types.

### 11. Structured Output and Streaming

In Spring AI 2.1.0, `.entity(...)` needs the full response to parse into a Java type, making it an API for `.call()`. `.stream()` emits content chunks over time and does not provide typed entity objects in this manner.

If the business flow requires streaming, the application can collect chunks, wait for the stream to finish, and then parse/validate the final output. Avoid parsing each chunk individually as a complete JSON object, because chunk boundaries do not necessarily align with JSON boundaries. When incremental UI updates are needed, display progress status and publish the structured object only after completion, parsing, and validation.

### 12. Distinguishing Structured Output from Tool Calling

Tool calling and structured output both involve structured data, but serve different purposes:

| Structured Output | Tool Calling |
| --- | --- |
| Returns schema-conforming data for the application to read or store | Model asks the application to execute a registered tool |
| Example: classifying a ticket into an enum and summary | Example: calling `lookupOrder(orderId)` |
| Application parses and validates the result | Application validates tool name, arguments, permissions, and executes |
| Does not directly trigger external side effects | Can cause side effects if the tool allows, requiring access control and confirmation |

Do not use structured output as a substitute for tool execution. Conversely, do not define a tool just to receive a DTO when the task simply needs the model to return structured data.

### 13. Testing Native Structured Output

Tests should isolate application logic from provider dependencies:

| Test Type | What to Verify |
| --- | --- |
| Unit tests | DTO validation, enums, bounds, and business rules using fixed objects |
| Context tests | `ChatClient` bean and provider options are configured properly |
| Provider integration tests | Specific model accepts the schema, returns parseable output, and supports required fields |
| Compatibility tests | Schema works across every provider/model planned in the system |
| Failure tests | Refusals, unsupported schemas, truncated outputs, parse errors, and timeouts are handled properly |
| Cost tests | Measure token usage and retry counts when `validateSchema()` is enabled |

Do not simply assert that code calls `.useProviderStructuredOutput()` and conclude native constraints are active. You need an integration test with a real provider/model or adapter-level request/response inspection to verify the schema is sent over the API. When Spring AI does not detect `StructuredOutputChatOptions`, the native flag may be ignored while the default path continues working.

Because model content is non-deterministic, tests should not expect a fixed text answer. Assert schema compliance, required fields, enums, value ranges, source IDs, and verifiable business rules.

### 14. Pre-Flight Checklist for Provider-Native

- [ ] Selected a provider, model ID, and API version that support native structured output.
- [ ] Confirmed the Spring AI release includes `useProviderStructuredOutput()`.
- [ ] Java type accurately models the contract needed downstream.
- [ ] Schema uses types and constructs supported by the provider.
- [ ] Chose a root object if the provider rejects top-level arrays.
- [ ] Checked `required`, nullable, and `additionalProperties` requirements.
- [ ] Distinguished JSON mode from JSON Schema.
- [ ] Decided whether `validateSchema()` and retry limits are needed.
- [ ] Validated DTO and business rules after parsing.
- [ ] Handled refusals, truncation, schema errors, and unsupported providers.
- [ ] Verified native enforcement via tests against the target model.
- [ ] Avoided using model-generated fields to grant permissions or approve transactions.

### References

- [Spring AI 2.1.0 — Provider-Native Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output/native.html)
- [Spring AI 2.1.0 — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
- [Spring AI 2.1.0 — OpenAI Chat / Structured Outputs](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 — Anthropic Chat / Structured Output](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI 2.1.0 — Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html)

### Summary

Provider-native structured output sends a JSON Schema in the API request so the provider and model constrain the response shape. In Spring AI, use `.entity(Type.class, spec -> spec.useProviderStructuredOutput())`; combine with `.validateSchema()` when checking and self-correcting invalid structure is needed. This mechanism is stronger than merely writing "return JSON" in the prompt, though schema support varies across providers and models. After parsing into a Java object, the application must still validate data, permissions, and business rules before use.
