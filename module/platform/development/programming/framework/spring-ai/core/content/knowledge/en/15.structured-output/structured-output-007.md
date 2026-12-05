# StructuredOutputConverter and Its Pre-Call and Post-Call Roles

Many application features need structured data rather than free-form prose: classifying tickets, extracting invoice details, generating summaries with fixed fields, or proposing products as DTOs. Spring AI provides `StructuredOutputConverter<T>` to bridge two tasks: instructing the model to generate output in a desired format and converting the returned text into a Java type `T`.

The converter participates at two distinct points. **Before the model call**, its `FormatProvider` half supplies format instructions via `getFormat()`. **After the model call**, its `Converter<String, T>` half receives the output text via `convert(...)` and turns it into an object. With the high-level `ChatClient.call().entity(...)` API, Spring AI handles both steps internally; with the low-level `ChatModel` API, the application can invoke each step explicitly.

Importantly, the converter helps request and parse structure, but does not by itself guarantee the model always follows the schema or that the returned data is business-accurate. The application still needs to handle parse errors, validate fields, and enforce domain rules.

After this lesson, you can:

- Explain the `StructuredOutputConverter<T>` contract and the two roles `getFormat()`/`convert(...)`.
- Use `BeanOutputConverter` to generate JSON instructions from a Java type.
- Integrate converters at the low level with `PromptTemplate` and `ChatModel`.
- Use `ChatClient.entity(...)` to receive DTOs directly.
- Handle generic types, Maps, and Lists.
- Distinguish prompt-based conversion from provider-native structured output.
- Handle parse errors, validate data, and decide when to use streaming.

## 1. What Problem Does Structured Output Solve?

A free-form answer is convenient for human readers but difficult to use directly in application logic. For example, a model replying "The customer appears eligible; the order was delivered last week" forces code to guess the status, delivery date, and conditions from natural language.

If you ask the model to return an object with explicit fields, the application can map the data into a DTO:

~~~json
{
  "eligible": true,
  "reason": "The order was delivered within the allowed window",
  "daysSinceDelivery": 5
}
~~~

This result is easier to parse and validate, yet valid JSON does not prove accurate content. The model can still populate wrong values, drop fields, or produce an ungrounded conclusion. Therefore, structured output is a format-conversion step; validation and business decisions still belong to the application.

## 2. The StructuredOutputConverter Contract

`StructuredOutputConverter<T>` combines two interfaces:

~~~java
public interface StructuredOutputConverter<T>
        extends Converter<String, T>, FormatProvider {
}
~~~

`FormatProvider` provides the method:

~~~java
public interface FormatProvider {
    String getFormat();
}
~~~

Two roles to remember:

| Method | When Used | Role |
|---|---|---|
| `getFormat()` | Before calling the model | Generates format instructions to append to the prompt. |
| `convert(String source)` | After receiving output | Parses the text and converts it into an object of type `T`. |

A converter does not call the model itself. It does not replace `ChatModel` or `ChatClient`; it is used alongside those APIs to format requests and process responses.

Overall flow:

~~~mermaid
flowchart TD
    A["Target Java type T"] --> B["StructuredOutputConverter"]
    B --> C["getFormat()"]
    C --> D["Combine instructions into Prompt"]
    D --> E["Call ChatModel / ChatClient"]
    E --> F["Receive text from model"]
    F --> G["convert(source)"]
    G --> H{"Parseable?"}
    H -->|Yes| I["Object of type T"]
    H -->|No| J["Conversion error / recovery handling"]
    I --> K["Business validation"]
~~~

With low-level calls, the application sees both steps explicitly. With `ChatClient.entity(...)`, Spring AI coordinates the converter and the model call internally.

## 3. Before the Call: Generating Format Instructions with getFormat()

The model needs to know the data shape the application expects. `getFormat()` returns a format instruction string. With `BeanOutputConverter`, this string is generated from the target Java type and its corresponding JSON Schema.

Example DTO:

~~~java
public record ProductSummary(
    String productName,
    String category,
    int stock,
    boolean available
) {}
~~~

Create the converter:

~~~java
BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String formatInstructions = converter.getFormat();
~~~

`formatInstructions` contains guidance telling the model to generate content in a format the converter can transform into `ProductSummary`. You do not need to hand-write the entire schema if the converter can derive it from the Java type.

### 3.1. Embedding Format into PromptTemplate

One low-level usage pattern is inserting a `{format}` variable into the template:

~~~java
String template = """
    Extract product information from the following description.
    Do not guess stock quantity if the source does not provide it.

    DESCRIPTION:
    {description}

    {format}
    """;

Prompt prompt = PromptTemplate.builder()
    .template(template)
    .variables(Map.of(
        "description", description,
        "format", converter.getFormat()
    ))
    .build()
    .create();
~~~

The description is the input data; the format section instructs the output structure. You can add rules for missing data, such as using `null` when a field permits it or instructing the model to explicitly indicate unfound information. Such rules must remain consistent with the Java type and schema.

Place the format section in a clear spot in the prompt. If a template is shared across multiple services, manage it as a versioned resource so changes can be tested systematically.

## 4. After the Call: Converting Output with convert()

After sending the `Prompt` to `ChatModel`, retrieve the assistant content and convert it:

~~~java
ChatResponse response = chatModel.call(prompt);

Generation generation = response.getResult();
if (generation == null || generation.getOutput() == null) {
    throw new IllegalStateException("Model returned no assistant content");
}

String rawOutput = generation.getOutput().getText();
if (rawOutput == null || rawOutput.isBlank()) {
    throw new IllegalStateException("Model returned empty content");
}

ProductSummary summary = converter.convert(rawOutput);
~~~

Here `convert(...)` performs the text-to-`ProductSummary` conversion. With `BeanOutputConverter`, conversion is typically JSON- and Jackson-based. If the model returns text that is not valid JSON or does not match the target type, conversion may throw an exception.

Do not swallow parse errors and fabricate a default object as if the model succeeded. Distinguish at least the following states:

- Missing generation or empty output.
- Unparseable content.
- Parseable content with missing fields or wrong types.
- Type-valid content violating business rules.
- Valid content passing validation.

## 5. BeanOutputConverter: Turning JSON into Java Objects

`BeanOutputConverter<T>` is the standard converter when mapping JSON output to a Java class or record. It generates format instructions based on the target type and uses Jackson to deserialize JSON.

Complete low-level example:

~~~java
public record ActorsFilms(
    String actor,
    List<String> movies
) {}

BeanOutputConverter<ActorsFilms> converter =
    new BeanOutputConverter<>(ActorsFilms.class);

Prompt prompt = PromptTemplate.builder()
    .template("""
        Generate a list of notable movies for actor {actor}.
        {format}
        """)
    .variables(Map.of(
        "actor", "Tom Hanks",
        "format", converter.getFormat()
    ))
    .build()
    .create();

Generation generation = chatModel.call(prompt).getResult();
String rawJson = generation.getOutput().getText();

ActorsFilms result = converter.convert(rawJson);
~~~

`BeanOutputConverter` fits when the Java type is well-defined and representable as a JSON schema. You can use a record or a Jackson-compatible class. If property order in the schema matters to downstream integrations, you can use Jackson's `@JsonPropertyOrder` annotation on the target type; this controls property order in the generated schema, though it does not guarantee the model always emits JSON in that exact order.

### 5.1. Generic Types

For generic types such as `List<ActorsFilms>`, provide full type information via `ParameterizedTypeReference`:

~~~java
ParameterizedTypeReference<List<ActorsFilms>> targetType =
    new ParameterizedTypeReference<>() {};

BeanOutputConverter<List<ActorsFilms>> converter =
    new BeanOutputConverter<>(targetType);
~~~

Then use `converter.getFormat()` before the call and `converter.convert(rawOutput)` after the call as in the earlier example. Passing raw `List.class` loses element type information due to Java type erasure.

## 6. Using Converters with ChatClient

With the high-level API, `ChatClient` can accept the target type directly via `.entity(...)`:

~~~java
ActorsFilms films = chatClient.prompt()
    .user(user -> user.text(
        "Generate a list of 5 notable movies for actor {actor}.")
        .param("actor", "Tom Hanks"))
    .call()
    .entity(ActorsFilms.class);
~~~

In this style, the application does not manually call `getFormat()` and `convert(...)`. Spring AI generates structural instructions from the target type, sends the prompt to the model, and converts the response into `ActorsFilms`.

To specify a custom converter explicitly:

~~~java
BeanOutputConverter<ActorsFilms> converter =
    new BeanOutputConverter<>(ActorsFilms.class);

ActorsFilms films = chatClient.prompt()
    .user("Generate a list of notable movies for Tom Hanks.")
    .call()
    .entity(converter);
~~~

`entity(Class<T>)` is convenient for concrete types. `entity(ParameterizedTypeReference<T>)` is used for collections or generic types. `entity(StructuredOutputConverter<T>)` lets you supply a custom converter.

### 6.1. When Both the Entity and ChatResponse Are Needed

`entity(...)` returns the converted object. If the application also needs usage, finish reason, or raw metadata, use `responseEntity(...)`:

~~~java
ResponseEntity<ChatResponse, ActorsFilms> result =
    chatClient.prompt()
        .user("Generate a list of notable movies for Tom Hanks.")
        .call()
        .responseEntity(ActorsFilms.class);

ActorsFilms films = result.entity();
ChatResponse rawResponse = result.response();
~~~

The `ResponseEntity` wrapper in the `ChatClient` API holds both the converted entity and the raw `ChatResponse`. It is not a controller HTTP response entity. Import the exact type from the Spring AI package matching your project's dependency version.

## 7. Built-In Converters

Spring AI provides several converters for common data shapes:

| Converter | Result Type | Purpose |
|---|---|---|
| `BeanOutputConverter<T>` | Java class/record or generic type | Generates JSON Schema from the target type and deserializes JSON. |
| `MapOutputConverter` | `Map<String, Object>` | Converts JSON into a map when the structure is not fixed to a DTO. |
| `ListOutputConverter` | `List<T>` | Converts list-formatted output split according to converter rules. |

Example using `MapOutputConverter` through `ChatClient`:

~~~java
MapOutputConverter converter = new MapOutputConverter();

Map<String, Object> result = chatClient.prompt()
    .user("Return an object with key numbers containing numbers 1 through 5.")
    .call()
    .entity(converter);
~~~

Example using `ListOutputConverter`:

~~~java
List<String> flavors = chatClient.prompt()
    .user("List five ice cream flavors.")
    .call()
    .entity(new ListOutputConverter(new DefaultConversionService()));
~~~

`Map` is flexible when fields vary, but reduces type safety and forces runtime type checks in code. DTOs are usually better when the application has a stable schema. `ListOutputConverter` has its own list formatting convention; if you need a list of complex objects, use `BeanOutputConverter` with `ParameterizedTypeReference<List<YourDto>>`.

Package names, constructors, and available converters depend on the Spring AI version. Check the API of the dependency in use before copying examples into a project.

## 8. Implementing a Custom StructuredOutputConverter

When formatting or parsing needs do not fit built-in converters, you can implement `StructuredOutputConverter<T>`:

~~~java
public record SupportTicket(
    String category,
    String priority,
    String summary
) {}

public class SupportTicketConverter
        implements StructuredOutputConverter<SupportTicket> {

    private final ObjectMapper objectMapper;

    public SupportTicketConverter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public String getFormat() {
        return """
            Return only a single JSON object with the structure:
            {
              "category": "billing|technical|account|other",
              "priority": "low|medium|high",
              "summary": "short description"
            }
            Do not add markdown fences or explanations.
            """;
    }

    @Override
    public SupportTicket convert(String source) {
        try {
            return objectMapper.readValue(source, SupportTicket.class);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                "Unable to convert output to SupportTicket", ex
            );
        }
    }
}
~~~

This example illustrates the basic contract: `getFormat()` guides the model before the call; `convert(...)` parses text after the call. In real projects, derive the schema from the target type or manage it centrally so prompt and parser never drift apart.

Avoid writing overly lenient converters that arbitrarily strip characters until parsing succeeds. If you need to support JSON wrapped in markdown fences, accept only a well-defined extraction rule, validate structure, and record that the raw output deviated from the expected format.

## 9. StructuredOutputConverter Is Not Provider-Native Structured Output

There are two related but distinct approaches:

| Approach | Mechanism | Limitation |
|---|---|---|
| Prompt-based converter | Appends format instructions to the prompt, then parses output. | The model may not comply; parsing can fail. |
| Provider-native structured output | Sends a schema or response format via the provider's API when supported. | Depends on model/provider and service schema limits. |

`StructuredOutputConverter` primarily provides format instructions and text conversion. It does not by itself force a provider to emit only schema-compliant responses. In Spring AI versions that support it, `ChatClient` may offer options like `useProviderStructuredOutput()` to send the schema at the API level.

Illustrative example when supported by the version and provider:

~~~java
ActorsFilms films = chatClient.prompt()
    .user("Generate a list of notable movies for Tom Hanks.")
    .call()
    .entity(ActorsFilms.class, spec ->
        spec.useProviderStructuredOutput()
    );
~~~

Provider-native mode can strengthen formatting constraints, but does not replace business validation. Check supported providers/models, JSON Schema limits, and Spring AI version before enabling it.

Some versions also offer a `validateSchema()` option to check the response and attempt recovery when schema validation fails. Retry/validation loops can add model calls, latency, and cost. Do not assume this option exists in every version or behaves identically across providers.

## 10. Distinguishing Structured Output from Tool Calling

Structured output is for receiving a structured result, such as a DTO or JSON. Tool calling is for the model to ask the application to execute an action or query a tool.

| Structured Output | Tool Calling |
|---|---|
| Model returns schema-conforming data for the application to use. | Model emits a tool call request with name and arguments. |
| Converter turns text into a Java type. | Spring AI/provider handles tool call structure and the application executes the tool. |
| Typically used for extraction, classification, and structured summarization. | Used when the model needs to look up data or request an action via tools. |

`StructuredOutputConverter` is not a tool-call conversion mechanism. Tool calling has its own dedicated structure in chat APIs. The application must still validate tool names, arguments, permissions, and side effects before executing.

## 11. Error Handling and Post-Conversion Validation

A successful converter run only indicates the output was mapped to the target type. It does not prove the data is accurate or safe to use.

Apply multiple verification layers:

1. Verify that the response and generation exist.
2. Verify that text is non-empty.
3. Convert using the converter and handle exceptions.
4. Check required fields, types, and value ranges.
5. Apply Bean Validation or domain validators.
6. Cross-check critical data against authoritative sources.
7. Only then persist or use the data to drive application flow.

Example domain validation:

~~~java
public void validate(ProductSummary summary) {
    if (summary.productName() == null
            || summary.productName().isBlank()) {
        throw new IllegalArgumentException("Missing product name");
    }

    if (summary.stock() < 0) {
        throw new IllegalArgumentException("Invalid stock quantity");
    }

    if (summary.available() != (summary.stock() > 0)) {
        throw new IllegalArgumentException(
            "available flag does not match stock quantity"
        );
    }
}
~~~

If a field is an enum, ID, or critical status, enforce allowlists and verify in the backend. Never trust a customer ID, order ID, or price simply because the model placed it into a DTO.

### 11.1. Common Errors

| Symptom | Possible Cause | Mitigation |
|---|---|---|
| `convert()` throws parse error | Model added explanations, markdown fences, or invalid JSON. | Inspect raw output; improve format instructions or use a parser with explicit rules. |
| Missing DTO field | Model omitted a property or schema was under-specified. | Review schema, require mandatory fields, and validate after parsing. |
| Type mismatch | Model returned a string instead of a number/boolean or an invalid date format. | Clarify schema, configure Jackson, and validate value domains. |
| Valid JSON but business-wrong | Model generated syntactically valid values without grounding. | Cross-check sources and run business validation. |
| `.entity()` fails when model is filtered | Provider returned a refusal or non-entity content. | Classify finish reason/category and handle as a policy stop. |
| Generic collection deserialized with wrong types | Passed raw `List.class` or `Map.class`. | Use `ParameterizedTypeReference`. |

On conversion errors, store raw output only if data policies permit; prioritize logging request ID, model, converter type, and error category. Never log prompts containing sensitive data by default.

## 12. Structured Output and Streaming

`ChatClient`'s `.entity(...)` API requires a complete response and belongs to `.call()`. `.stream()` emits text chunks over a `Flux`; incomplete chunks cannot be directly converted into a DTO the way `.entity(...)` does.

If streaming is still required, accumulate the content and invoke the converter once the stream completes:

~~~java
BeanOutputConverter<ActorsFilms> converter =
    new BeanOutputConverter<>(ActorsFilms.class);

Mono<ActorsFilms> result = chatClient.prompt()
    .user(user -> user.text("""
        Generate a list of notable movies for {actor}.
        {format}
        """)
        .param("actor", "Tom Hanks")
        .param("format", converter.getFormat()))
    .stream()
    .content()
    .collectList()
    .map(chunks -> String.join("", chunks))
    .map(converter::convert);
~~~

This approach only emits the DTO after all text has been received and parsed successfully. If the stream fails mid-way, `collectList()` emits no complete result; errors must be handled at the calling layer. Never parse individual chunks independently since a chunk may contain only a fragment of JSON.

## 13. Testing Converters

Converters should be unit-tested independently of any model to verify:

- `getFormat()` includes instructions for the structure and required fields.
- `convert()` maps valid JSON into the expected type.
- JSON with missing fields or wrong types is handled per policy.
- Output with markdown fences or commentary is rejected or handled via explicit rules.
- Generic types deserialize accurately.
- Business validation rejects out-of-range values.

Example unit test:

~~~java
class ProductSummaryConverterTest {

    private final BeanOutputConverter<ProductSummary> converter =
        new BeanOutputConverter<>(ProductSummary.class);

    @Test
    void convertsValidJson() {
        ProductSummary result = converter.convert("""
            {
              "productName": "Keyboard",
              "category": "Accessories",
              "stock": 12,
              "available": true
            }
            """);

        assertThat(result.productName()).isEqualTo("Keyboard");
        assertThat(result.stock()).isEqualTo(12);
        assertThat(result.available()).isTrue();
    }

    @Test
    void rejectsNonJsonText() {
        assertThatThrownBy(() -> converter.convert(
            "This is an explanation, not JSON."
        )).isInstanceOf(RuntimeException.class);
    }
}
~~~

Exact exception types depend on the converter implementation and version. In real tests, verify the exception contract of your version or wrap converter errors in an application-specific domain exception.

Integration tests against real models should measure parse success rate, field accuracy, missing values, and source grounding. Do not require language content to be byte-for-byte identical across runs.

## 14. Practice Exercise

Build a customer support request classification feature:

1. Create a `SupportTicket` record with `category`, `priority`, and `summary`.
2. Instantiate a `BeanOutputConverter<SupportTicket>`.
3. Use `getFormat()` to add JSON instructions into a `PromptTemplate`.
4. Call `ChatModel` and use `convert()` to turn the output into a record.
5. Implement a custom converter to control custom formatting handling if needed.
6. Try the same task via `ChatClient.call().entity(SupportTicket.class)`.
7. Test outputs with missing fields, invalid enums, malformed JSON, and markdown-fenced content.
8. Add validation for `category`, `priority`, and `summary`.
9. Track model, converter, parse success rate, and errors by category.

The expected outcome is structured Java data with post-parse validation and clear error handling when the model fails to follow the format.

## 15. Key Takeaways

- `StructuredOutputConverter<T>` combines `FormatProvider` and `Converter<String, T>`.
- `getFormat()` supplies format instructions before the model call.
- `convert(...)` converts model-returned text into a Java type after the call.
- `BeanOutputConverter` generates JSON guidance from a class/record or `ParameterizedTypeReference`.
- `ChatClient.call().entity(...)` integrates converters at the high-level API.
- Use `responseEntity(...)` when both the parsed object and raw `ChatResponse` are needed.
- Prompt-based structured output does not guarantee the model always obeys the schema.
- Provider-native structured output and schema validation are complementary capabilities depending on version/provider.
- `.entity(...)` is a complete-response call API; streaming requires accumulating the response before converting.
- Successful parsing does not mean accurate data; always validate types, value domains, permissions, and business rules.

## References

- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html)
- [Spring AI — Output Converters](https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
