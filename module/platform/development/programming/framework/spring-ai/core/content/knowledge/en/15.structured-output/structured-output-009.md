# Adding Format Instructions When Using ChatModel Directly

When calling `ChatModel` directly, the application is responsible for constructing the `Prompt`, instructing the model to return results in a defined format, reading the `ChatResponse`, and converting the text into Java types. Spring AI provides `StructuredOutputConverter` and implementations such as `BeanOutputConverter` to support two key steps: generating format instructions before calling the model and converting content after receiving the response.

Unlike `ChatClient.entity(...)`, calling `ChatModel.call(...)` does not automatically produce a DTO from the target class. The application must retrieve instructions via `converter.getFormat()`, insert them into the prompt, invoke the model, and call `converter.convert(...)` on the returned content. This approach fits when you need direct control over messages, options, response metadata, or low-level integration flows.

## 1. Structured Output Flow When Using ChatModel

Structured output turns model-generated text into a data type the rest of the application can process. With the low-level API, the processing flow consists of:

1. Define the target Java data type to receive.
2. Create a converter matching that type.
3. Obtain format instructions from the converter.
4. Insert format instructions and input data into the `Prompt`.
5. Call `ChatModel.call(prompt)` to get a `ChatResponse`.
6. Inspect the response, generation, and output content.
7. Convert text into a DTO using the converter.
8. Validate data and apply business rules before use.

~~~mermaid
flowchart TD
    A[Target Java type] --> B[StructuredOutputConverter]
    B --> C[getFormat]
    D[Business data] --> E[PromptTemplate]
    C --> E
    E --> F[Prompt]
    F --> G[ChatModel.call]
    G --> H[ChatResponse]
    H --> I[Check generation and finish reason]
    I --> J[Output text]
    J --> K[converter.convert]
    K --> L[DTO]
    L --> M[Bean Validation and business rules]
    M --> N[Verified result]
~~~

The converter does not control the model directly. It supplies instructions so the model attempts to produce the right format and provides a parser to convert the result. Prompt instructions are a best-effort mechanism; the model can still return invalid JSON, omit fields, or add commentary outside the structure.

## 2. Declaring the Target Data Type

Suppose an application needs to extract information from customer support requests. You can define a Java record:

~~~java
public record SupportTicket(
    String category,
    String priority,
    String summary,
    List<String> suggestedActions
) {
}
~~~

The target data type should describe exactly the data the application needs, rather than stuffing all free-form model content into domain objects. Prefer:

- Clear and consistent field names.
- Concrete data types such as enums, numbers, booleans, lists, or nested records where appropriate.
- Distinguishing required fields from fields that may be absent.
- Defining conventions for dates/times, measurement units, and unknown values.
- Avoiding `Object` or `Map<String, Object>` for data with stable structure when a DTO can be defined.

You can use Jackson annotations to control property names or order in the generated schema:

~~~java
@JsonPropertyOrder({"category", "priority", "summary", "suggestedActions"})
public record SupportTicket(
    String category,
    String priority,
    String summary,
    List<String> suggestedActions
) {
}
~~~

`BeanOutputConverter` generates a JSON Schema from the target class or record and uses Jackson to turn JSON into an object. Jackson annotations such as `@JsonPropertyOrder` can influence the generated schema. However, do not assume Bean Validation annotations automatically become constraints in the JSON Schema; inspect the actual schema and still run validation in the application.

## 3. Creating BeanOutputConverter and Getting Format Instructions

For a concrete Java type, create a `BeanOutputConverter<T>`:

~~~java
BeanOutputConverter<SupportTicket> converter =
    new BeanOutputConverter<>(SupportTicket.class);

String formatInstructions = converter.getFormat();
~~~

`getFormat()` returns the format instructions the model should follow. With `BeanOutputConverter`, these instructions typically request JSON and describe the structure corresponding to the target class. The converter also exposes `getJsonSchema()` to obtain the JSON Schema when integrating with provider-native structured output features.

There is no need to hand-write the entire schema in the prompt if the converter already derives it from the Java type. Using a single Java type definition as the source of truth reduces the risk of the DTO changing while the prompt describes an outdated schema.

## 4. Inserting Format Instructions into PromptTemplate

Place a placeholder, such as `{format}`, in the template and pass `converter.getFormat()` alongside business data:

~~~java
String ticketText = """
    I already paid for the order, but the system still shows unpaid.
    Order ID: ORD-2048.
    The transaction was completed at 09:30 this morning.
    """;

Prompt prompt = PromptTemplate.builder()
    .template("""
        Analyze the following support request and extract information:

        {ticket}

        Use only information present in the request. If a field cannot be
        determined, use the unknown value per schema instructions.

        {format}
        """)
    .variables(Map.of(
        "ticket", ticketText,
        "format", converter.getFormat()
    ))
    .build()
    .create();
~~~

`PromptTemplate` substitutes only declared variables. The `format` value is supplied by the converter, while `ticket` is business data. Separating these two parts keeps prompts easier to manage and reduces the risk of directly concatenating user content into template strings.

The default renderer uses `{` and `}` as delimiters. If a template writes a literal JSON object or code block with many braces, pass that block via a data variable or configure different delimiters on `StTemplateRenderer`. The format string inserted by the converter does not need a second pass of template rendering.

If a system message is also needed, create a separate message and combine it with the template-generated message:

~~~java
Message userMessage = PromptTemplate.builder()
    .template("""
        Extract information from the following content:
        {ticket}
        {format}
        """)
    .variables(Map.of(
        "ticket", ticketText,
        "format", converter.getFormat()
    ))
    .build()
    .createMessage();

Prompt prompt = new Prompt(List.of(
    new SystemMessage("""
        You are a customer support data extractor.
        Do not guess information not present in the input.
        """),
    userMessage
));
~~~

The system message should state the role and general rules. Format instructions should be properly inserted into the prompt sent to the model. Never store format instructions in a Java variable and forget to include them in the message.

## 5. Calling ChatModel and Converting the Response to a DTO

After building the prompt, call the model directly:

~~~java
ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Model returned no generations.");
}

Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();

if (output == null || output.getText() == null || output.getText().isBlank()) {
    throw new IllegalStateException("Model returned no JSON content.");
}

SupportTicket ticket = converter.convert(output.getText());
~~~

In this example:

- `chatModel.call(prompt)` executes a synchronous call and returns `ChatResponse`.
- `getResult()` retrieves the first representative generation after checking the list.
- `getOutput().getText()` retrieves the assistant's text content.
- `converter.convert(text)` parses JSON and creates `SupportTicket`.

The check above is a minimum baseline. In real applications, inspect generation metadata before converting—especially finish reason or filtered/truncated states. If the response requests a tool call, was refused, or has no text due to another message part type, do not pass an empty string into the converter.

## 6. Complete Service Example

You can encapsulate the workflow in a service so other components do not repeat prompt construction and conversion:

~~~java
@Service
public class TicketExtractionService {

    private final ChatModel chatModel;
    private final Validator validator;
    private final BeanOutputConverter<SupportTicket> converter =
        new BeanOutputConverter<>(SupportTicket.class);

    public TicketExtractionService(ChatModel chatModel, Validator validator) {
        this.chatModel = chatModel;
        this.validator = validator;
    }

    public SupportTicket extract(String ticketText) {
        Prompt prompt = PromptTemplate.builder()
            .template("""
                Extract category, priority, summary, and suggestedActions
                from the following support request:

                {ticket}

                Do not invent order IDs, amounts, or data not appearing in the
                request. If information is missing, represent it per schema.

                {format}
                """)
            .variables(Map.of(
                "ticket", ticketText,
                "format", converter.getFormat()
            ))
            .build()
            .create();

        ChatResponse response = chatModel.call(prompt);
        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("No generation received.");
        }

        Generation generation = response.getResult();
        ChatGenerationMetadata metadata = generation.getMetadata();

        if (metadata != null
                && metadata.getFinishReasonCategory()
                    == FinishReasonCategory.FILTERED) {
            throw new IllegalStateException("Request filtered by model or provider.");
        }

        if (metadata != null
                && metadata.getFinishReasonCategory()
                    == FinishReasonCategory.TRUNCATED) {
            throw new IllegalStateException("Output truncated before completion.");
        }

        AssistantMessage output = generation.getOutput();
        if (output == null || output.getText() == null || output.getText().isBlank()) {
            throw new IllegalStateException("Model did not return text JSON.");
        }

        SupportTicket result = converter.convert(output.getText());
        Set<ConstraintViolation<SupportTicket>> violations =
            validator.validate(result);

        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        return result;
    }
}
~~~

This example illustrates control flow. Production applications should use distinct exceptions for refusals, truncation, parse errors, and validation errors instead of collapsing everything into `IllegalStateException`. Also perform null checks on metadata, output, and converter results according to your version's contract.

## 7. StructuredOutputConverter and Built-In Converters

`StructuredOutputConverter<T>` combines two roles:

- `FormatProvider` supplies `getFormat()` to instruct the model.
- `Converter<String, T>` converts model-returned text into the target type.

Spring AI provides common converters:

| Converter | Output | When Appropriate |
| --- | --- | --- |
| `BeanOutputConverter<T>` | Java bean or record | Data has an explicit schema and types |
| `MapOutputConverter` | `Map<String, Object>` | Structure varies or is unknown in advance |
| `ListOutputConverter` | `List<T>` | Simple list, typically comma-separated values |
| Custom converter | Application-defined type | YAML, CSV, wrapped JSON, or custom formats |

Example using `MapOutputConverter` with `ChatModel`:

~~~java
MapOutputConverter converter = new MapOutputConverter();

Prompt prompt = PromptTemplate.builder()
    .template("""
        Extract the metrics from the report into a map with keys
        "revenue", "orders", and "currency".

        Report: {report}
        {format}
        """)
    .variables(Map.of(
        "report", reportText,
        "format", converter.getFormat()
    ))
    .build()
    .create();

Generation generation = chatModel.call(prompt).getResult();
Map<String, Object> result =
    converter.convert(generation.getOutput().getText());
~~~

`MapOutputConverter` is convenient for flexible data, though value types usually need extra checking when read. When the structure is stable, a record/DTO gives better compiler and validation support.

`ListOutputConverter` fits plain text lists or simple values. For lists of nested records, use `BeanOutputConverter` combined with `ParameterizedTypeReference` to preserve generic type information.

## 8. Converting Generic Types

Java erases generic types at runtime. When you need `List<SupportTicket>`, passing `List.class` is not enough because the converter does not know the element type. Use `ParameterizedTypeReference`:

~~~java
BeanOutputConverter<List<SupportTicket>> converter =
    new BeanOutputConverter<>(
        new ParameterizedTypeReference<List<SupportTicket>>() {}
    );

Prompt prompt = PromptTemplate.builder()
    .template("""
        Extract all support requests in the following content as a list.
        {source}
        {format}
        """)
    .variables(Map.of(
        "source", sourceText,
        "format", converter.getFormat()
    ))
    .build()
    .create();

Generation generation = chatModel.call(prompt).getResult();
List<SupportTicket> tickets =
    converter.convert(generation.getOutput().getText());
~~~

Apply the same principle for nested data or maps with generic values. Defining a concrete target type helps the schema describe the exact structure and helps the parser construct the proper Java types.

## 9. Creating a Custom Converter

Built-in converters like `BeanOutputConverter` expect parseable JSON. If a model frequently wraps JSON in Markdown code fences or the application needs another format, you can implement `StructuredOutputConverter<T>`.

Example converter accepting JSON inside a code fence:

~~~java
public final class FencedJsonConverter<T>
        implements StructuredOutputConverter<T> {

    private static final String FENCE = String.valueOf((char) 96).repeat(3);
    private static final Pattern FENCE_PATTERN = Pattern.compile(
        Pattern.quote(FENCE) + "(?:json)?\\s*([\\s\\S]*?)" + Pattern.quote(FENCE)
    );

    private final BeanOutputConverter<T> delegate;

    public FencedJsonConverter(Class<T> targetType) {
        this.delegate = new BeanOutputConverter<>(targetType);
    }

    @Override
    public String getFormat() {
        return delegate.getFormat();
    }

    @Override
    public String getJsonSchema() {
        return delegate.getJsonSchema();
    }

    @Override
    public T convert(String source) {
        Matcher matcher = FENCE_PATTERN.matcher(source);
        String json = matcher.find()
            ? matcher.group(1).trim()
            : source.trim();
        return delegate.convert(json);
    }
}
~~~

This converter only unwraps a code fence and delegates JSON parsing to the standard converter. Avoid broad regexes that strip arbitrary surrounding prose to guess JSON, as that can mask malformed output or alter data meaning. If YAML or CSV is needed, define custom format instructions and an appropriate parser; without JSON Schema, schema-based mechanisms cannot apply automatically.

## 10. Combining ChatModel with Provider-Native Structured Output

Format instructions are portable across models, but only guide the model. Some providers offer APIs that enforce formatting at the request layer, such as JSON mode or JSON Schema structured output.

For OpenAI Chat Completions, Spring AI provides `OpenAiChatOptions` to configure `responseFormat`. When using JSON Schema, the application can obtain the schema from `BeanOutputConverter.getJsonSchema()` and pass it into provider options. Configuration example following Spring AI 2.1 APIs:

~~~java
import org.springframework.ai.openai.OpenAiChatModel.ResponseFormat;
import org.springframework.ai.openai.OpenAiChatOptions;

BeanOutputConverter<SupportTicket> converter =
    new BeanOutputConverter<>(SupportTicket.class);

String jsonSchema = converter.getJsonSchema();

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .responseFormat(ResponseFormat.builder()
        .type(ResponseFormat.Type.JSON_SCHEMA)
        .jsonSchema(jsonSchema)
        .build())
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage(ticketText)),
    options
);

ChatResponse response = openAiChatModel.call(prompt);
SupportTicket ticket =
    converter.convert(response.getResult().getOutput().getText());
~~~

In this API, `ResponseFormat` is the nested type `OpenAiChatModel.ResponseFormat`. OpenAI supports only a subset of JSON Schema; schemas generated from DTOs may require adjustment if they use unsupported types or constraints.

Distinguish the two modes:

| Mode | Goal |
| --- | --- |
| JSON mode | Constrains the response to valid JSON, not necessarily matching an application schema |
| JSON Schema / Structured Outputs | Constrains the response to a provider-supported schema |

Native structured output can increase structural reliability, but does not eliminate refusals, network errors, output truncation, or business rule checks. The application must still inspect responses and validate DTOs. Other providers have their own options; never pass `OpenAiChatOptions` to models outside that integration.

## 11. Checking and Validating DTOs After Conversion

Converters primarily parse and map structure. They do not prove that model-returned content matches reality or is business-valid.

Example adding Bean Validation:

~~~java
public record SupportTicket(
    @NotBlank String category,
    @NotBlank String priority,
    @NotBlank @Size(max = 500) String summary,
    @NotNull List<@NotBlank String> suggestedActions
) {
}
~~~

After conversion, run the validator:

~~~java
Set<ConstraintViolation<SupportTicket>> violations =
    validator.validate(ticket);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
~~~

Next, check domain rules that annotations cannot express:

- `priority` must be one of the allowed values.
- `category` must belong to the business taxonomy.
- Action lists must not contain unauthorized operations.
- Amounts, quantities, and dates must fall within valid ranges.
- IDs, statuses, or reference data must exist in the system.
- Relationships between fields must be consistent.

Never automatically persist the DTO or trigger side effects solely because the converter constructed an object. For important actions, cross-check authoritative sources or require user confirmation.

## 12. Designing Format Instructions and Prompts

Converter-generated format instructions are the foundation. The business prompt should supplement them with rules about data semantics:

1. Instruct the model to return only data matching the specified structure.
2. Clarify each field's meaning if field names are not self-explanatory.
3. Define how to represent information absent from the source, such as `null`, empty lists, or an `UNKNOWN` enum.
4. Specify units and date/time formats.
5. Forbid inventing IDs, numbers, or events absent from the input.
6. If a field needs evidence, ask for a source quote or location in a dedicated field.
7. Keep input data separate from instructions, especially when user-supplied content may contain prompt injection.

Do not place sensitive data into system messages or default format instructions. Send only necessary data and apply appropriate logging/retention policies.

## 13. Handling Errors in the Direct ChatModel Flow

Errors commonly arise at different stages:

| Stage | Symptom | Mitigation |
| --- | --- | --- |
| Model call | Timeout, rate limit, authentication, or provider error | Error mapping, timeouts, and bounded retries |
| Response | No generation or output | Inspect response and metadata before converting |
| Finish reason | `FILTERED` or `TRUNCATED` | Handle refusals or incomplete results |
| Parse | Malformed JSON, prose preamble, or code fence | Record parse error; use custom converter only when that format is expected |
| Validation | Missing field, wrong enum, or out-of-range value | Reject, request missing data, or route to human review |
| Domain | Data mismatches source system | Trigger no side effects; cross-check authoritative sources |

Do not retry parse errors indefinitely. You may perform one controlled prompt repair pass if the formatting mistake is recoverable, but cap attempts, cost, and time. Never automatically retry refusals to bypass safety filters.

## 14. Structured Output and Streaming

`BeanOutputConverter.convert(String)` requires the full output string. When using `ChatModel.stream(prompt)`, each chunk is only part of the response and may not yet form valid JSON.

When a DTO is needed:

- Prefer synchronous `chatModel.call(prompt)` to obtain the complete response.
- If streaming is mandatory, collect the required text parts, wait for the stream to finish normally, and only then parse the full string.
- If the stream cancels or errors mid-way, never parse partial JSON as a valid result.
- Do not display partial chunks as a validated DTO.

Streaming delivers text early to the UI; it does not produce a complete structured object before the model finishes.

## 15. Testing Structured Output with ChatModel

Separate tests for converters, prompt construction, adapters, and real providers:

| Test Type | Scope |
| --- | --- |
| Converter unit tests | Valid JSON, missing fields, wrong types, code fences, and empty data |
| Prompt tests | Format instructions present, input data and system message correct |
| Service tests | Mock `ChatModel`, return stub `ChatResponse`, verify convert/validate flow |
| Validation tests | Invalid enums, oversized strings, null fields, and domain rules |
| Provider contract tests | Model supports JSON Schema, options, and required schema limits |
| Evaluation tests | Extraction quality across representative datasets and multiple runs |

Example testing the converter without calling a model:

~~~java
@Test
void convertsValidTicketJson() {
    BeanOutputConverter<SupportTicket> converter =
        new BeanOutputConverter<>(SupportTicket.class);

    String json = """
        {
          "category": "PAYMENT",
          "priority": "HIGH",
          "summary": "Payment has not been recorded for the order.",
          "suggestedActions": ["Check transaction ORD-2048"]
        }
        """;

    SupportTicket ticket = converter.convert(json);

    assertThat(ticket.category()).isEqualTo("PAYMENT");
    assertThat(ticket.priority()).isEqualTo("HIGH");
    assertThat(ticket.suggestedActions()).hasSize(1);
}
~~~

Unit tests should verify schemas and rules without expecting a real model to return the exact same JSON on every run. Evaluation tests should score per-field accuracy, parse success rate, validation pass rate, and human-correction rate.

## 16. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Model returns free text instead of JSON | Forgot to insert `converter.getFormat()` or unclear prompt | Insert format instructions and describe the task |
| `convert()` throws parse error | Malformed JSON, wrapped prose, or code fences | Inspect raw output; use a custom converter if the wrapper is expected |
| DTO has null or missing fields | Model lacked data or did not comply with schema | Define unknown-value representation and validate |
| Generic list fails conversion | Passed `List.class`, losing element type | Use `ParameterizedTypeReference` |
| Native schema rejected by provider | Schema uses unsupported keywords | Check JSON Schema subset and target model |
| Conversion succeeds but data is wrong | Parsing only verifies structure | Run Bean Validation and domain validation |
| Parsing streaming chunks fails | Chunks are not complete responses | Wait for stream completion before converting |
| Trying to convert a refused response | Did not check finish reason | Classify response before calling converter |

## 17. Application Implementation Workflow

When using structured output directly with `ChatModel`, follow this sequence:

1. Define a record or DTO representing the exact structure needed.
2. Create a `BeanOutputConverter` or appropriate converter.
3. Insert `getFormat()` into `PromptTemplate` alongside input data.
4. Build `Prompt` with system/user messages and required options.
5. Call `ChatModel.call(prompt)` to get `ChatResponse`.
6. Check generation, finish reason, and assistant content.
7. Call `convert()` on the complete content.
8. Run Bean Validation and domain rules.
9. Pass only validated DTOs to the next business step.
10. Track model, usage, errors, and parse/validation rates without leaking sensitive data.

With this approach, the application leverages Spring AI's common abstractions while retaining direct control over prompts, options, and responses. When stronger structural constraints are needed, combine converters with provider-native JSON Schema where supported.

## 18. References

- [Spring AI Reference — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html): structured output concepts, best-effort behavior, and streaming limitations.
- [Spring AI Reference — Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html): `StructuredOutputConverter`, `BeanOutputConverter`, `MapOutputConverter`, `ListOutputConverter`, and direct usage with `ChatModel`.
- [Spring AI Reference — Provider-Native Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output/native.html): provider-level schema enforcement and supported integrations.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): JSON mode, JSON Schema, and `OpenAiChatOptions`.
- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `Prompt`, `ChatModel`, `ChatResponse`, and runtime options.

Examples in this lesson are based on Spring AI 2.1.0. When using another version, consult the corresponding Javadoc and provider documentation as packages, builders, and JSON Schema capabilities may vary.
