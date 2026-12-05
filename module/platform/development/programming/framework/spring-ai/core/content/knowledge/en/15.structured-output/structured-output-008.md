# BeanOutputConverter, ListOutputConverter, and MapOutputConverter

Spring AI applications often need structured results for further processing in Java: an object containing product information, a list of labels, or a set of key/value attributes. If the model is only asked to reply in free text, the application must parse strings itself and deal with wide variations in punctuation, formatting, or phrasing.

Spring AI provides output converters to turn model-generated text into Java data types. `BeanOutputConverter` fits a bean or record with a well-defined structure; `ListOutputConverter` fits a list of simple values; `MapOutputConverter` fits map-like data with flexible keys. Converters can generate format instructions to embed in prompts and then convert response content into Java objects.

Converters facilitate the conversion process, but do not guarantee the model always returns valid or business-accurate data. Applications must still validate structure, values, and permissions before storing data or taking action.

## Learning Objectives

After this lesson, you can:

- Explain the role of structured output and output converters in Spring AI.
- Choose `BeanOutputConverter`, `ListOutputConverter`, or `MapOutputConverter` according to data shape.
- Use `getFormat()` to add format instructions to a prompt.
- Convert `ChatResponse` content into Java objects, `List`, or `Map`.
- Use `ChatClient` with `.entity(...)` when direct mapping to a bean type is needed.
- Handle parse errors, missing fields, wrong types, and out-of-contract values.
- Combine converters with validation, security checks, and testing for non-deterministic output.

## 1. Structured Output and Output Converters

### Why Is Structured Output Needed?

Suppose a feature needs to classify support requests into labels, extract order details, or produce a summary with fixed fields. If the model answers in a free-form paragraph, code must guess which parts are labels, dates, amounts, or lists.

Structured output defines the exact desired data shape, for example:

```json
{
  "orderId": "DH-1024",
  "status": "DELIVERY_DELAYED",
  "daysLate": 2
}
```

The application can map this data to a Java record or object for further validation and processing. An explicit structure reduces manual string parsing and makes the contract between the model and the application easier to test.

### What Does an Output Converter Do?

Spring AI converters typically perform two tasks:

1. Provide format instructions for the application to include in the prompt, usually via `getFormat()`.
2. Convert model-generated text into the target Java type via `convert(...)`.

A general flow:

```mermaid
flowchart TD
    A[Define Java data type] --> B[Output converter]
    B --> C[getFormat: format instructions]
    C --> D[Prompt]
    D --> E[ChatModel / ChatClient]
    E --> F[ChatResponse]
    F --> G[Model-generated text]
    G --> H[convert]
    H --> I[Java object / List / Map]
    I --> J[Business validation]
```

A converter is neither a model training mechanism nor an absolute JSON schema guarantee. The model can still return incomplete data, wrong types, extra commentary, or a refusal. Conversion can fail if the content does not match the format the converter expects.

## 2. Choosing the Right Converter

| Converter | Result Type | When to Use | Key Limitations |
|---|---|---|---|
| `BeanOutputConverter<T>` | Java bean/record with a defined schema | Output consists of fields with explicit names and types | Requires defining the data type; values still require validation |
| `ListOutputConverter` | `List<String>` or list of simple values in converter's format | Lists of names, labels, or short text items | Unsuitable for lists of nested objects or elements containing complex delimiters |
| `MapOutputConverter` | `Map<String, Object>` | Flexible key/value pairs where structure is not completely fixed | Less type-safe than beans; code must check keys and value types |

Choose according to your application's contract:

- When field names and types are known upfront, prefer a bean/record.
- When only a simple list of strings is needed, use the list converter.
- When keys vary by input yet key/value structure is still needed, consider the map converter.
- When a list of schema-backed objects is needed, create an outer wrapper bean containing `List<Item>` and use `BeanOutputConverter`.

Do not pick `MapOutputConverter` merely for flexibility when the application actually needs fixed fields. Explicit data types help the compiler, validation, and maintainers understand the contract better.

## 3. `BeanOutputConverter`: Converting to a Bean or Record

### Defining the Target Data Type

`BeanOutputConverter<T>` uses the target Java type to generate format instructions and convert JSON-like output into an object. A record is a natural fit for an immutable response:

```java
public record ProductSummary(
    String name,
    String category,
    BigDecimal price,
    List<String> highlights
) {}
```

The target type should have clear field names and appropriate data types. Use `BigDecimal` for prices instead of `double` when exact monetary arithmetic is needed. If a field may be absent, clearly specify whether it is nullable or has a default value per contract.

### Creating the Converter and Getting Format Instructions

```java
BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String formatInstructions = converter.getFormat();
```

`getFormat()` returns format instructions derived from the Java type. The application includes this text in the prompt so the model knows what structure to produce.

### Calling `ChatModel` and Converting the Response

```java
String template = """
    Extract product information from the following description.
    Do not invent prices or attributes not present in the description.

    Description:
    {description}

    {format}
    """;

Prompt prompt = new PromptTemplate(template, Map.of(
    "description", validatedDescription,
    "format", converter.getFormat()
)).create();

ChatResponse response = chatModel.call(prompt);
String modelText = response.getResult().getOutput().getText();
ProductSummary summary = converter.convert(modelText);
```

This example demonstrates combining `PromptTemplate`, `ChatModel`, and `BeanOutputConverter`. `validatedDescription` must be checked for access permissions and size limits before constructing the prompt. In production code, also verify that `response`, `result`, and `output` are non-null before reading text.

### Using `ChatClient` for Direct Mapping

With `ChatClient`, you can request the result directly as a bean using `.entity(ProductSummary.class)`:

```java
ProductSummary summary = chatClient.prompt()
    .system("Extract accurate product data from the provided description.")
    .user(user -> user.text("Product description: {description}")
        .param("description", validatedDescription))
    .call()
    .entity(ProductSummary.class);
```

This is the concise approach when the target type is known. `ChatClient` uses an appropriate structured output mechanism to convert the response to the requested type. If you need explicit control over the converter or format instructions, instantiate `BeanOutputConverter` as in the earlier example, inject `getFormat()` into the prompt, and call `convert(...)` on the response content.

### Nested Beans and Lists of Objects

`BeanOutputConverter` is useful when an object contains nested types or lists. Example:

```java
public record OrderExtraction(
    String orderId,
    String customerName,
    List<OrderItem> items,
    DeliveryInfo delivery
) {}

public record OrderItem(
    String sku,
    int quantity
) {}

public record DeliveryInfo(
    LocalDate expectedDate,
    String status
) {}
```

Complex types must be supported by the JSON/Jackson setup and converter in your version. For `LocalDate`, enums, or custom types, verify Jackson/format configuration and write conversion tests. Never assume the model always formats dates or enums correctly just because the schema mentions them.

## 4. `ListOutputConverter`: Converting to a List of Simple Values

`ListOutputConverter` fits when the application needs a list of simple elements, typically strings. The converter accepts a `ConversionService` to assist value conversion via Spring's conversion mechanism.

### Creating the Converter

```java
ListOutputConverter converter =
    new ListOutputConverter(new DefaultConversionService());

String formatInstructions = converter.getFormat();
```

Format instructions describe how the model should format the list as expected by the converter. With this converter, inspect the actual output of `getFormat()` in your Spring AI version rather than writing a custom format and assuming the parser interprets it identically.

### Example: Extracting a List

```java
String template = """
    List the technology components mentioned in the paragraph.
    Return only the component names, without explanations.

    Paragraph:
    {text}

    {format}
    """;

Prompt prompt = new PromptTemplate(template, Map.of(
    "text", validatedText,
    "format", converter.getFormat()
)).create();

ChatResponse response = chatModel.call(prompt);
String modelText = response.getResult().getOutput().getText();
List<String> technologies = converter.convert(modelText);
```

The result might be a list such as `Spring Boot`, `Spring AI`, `PostgreSQL`. The converter transforms the text into `List<String>` according to its format rules.

### When Should ListOutputConverter Not Be Used?

Do not use the simple list converter when:

- Each item has multiple fields such as `name`, `quantity`, and `price`.
- Item values may contain the delimiter character used by the format.
- The list requires nested objects or per-element schemas.
- The application must clearly distinguish `null`, empty strings, and missing items.

For a list of objects, create an outer wrapper record:

```java
public record OrderItemList(List<OrderItem> items) {}
```

Then use `BeanOutputConverter<OrderItemList>` to request JSON with an `items` field. This expresses the list and each element via a clearer schema.

## 5. `MapOutputConverter`: Converting to a Map

`MapOutputConverter` fits when flexible key/value data is needed and you do not want to define a separate bean for every variant. Results are typically handled as `Map<String, Object>`.

### Creating the Converter and Getting Format Instructions

```java
MapOutputConverter converter = new MapOutputConverter();
String formatInstructions = converter.getFormat();
```

### Example: Extracting Flexible Attributes

```java
String template = """
    Extract the attributes explicitly stated in the description.
    Do not guess fields that have no data.

    Description:
    {description}

    {format}
    """;

Prompt prompt = new PromptTemplate(template, Map.of(
    "description", validatedDescription,
    "format", converter.getFormat()
)).create();

ChatResponse response = chatModel.call(prompt);
String modelText = response.getResult().getOutput().getText();
Map<String, Object> attributes = converter.convert(modelText);
```

The application may receive pairs like `color -> "black"`, `capacity -> 512`, or `features -> [...]`, depending on what the model returns. Runtime value types may be string, number, boolean, map, or list depending on JSON content and Jackson configuration.

### Validating the Map Before Use

Never cast values directly without checking:

```java
Object capacityValue = attributes.get("capacity");
if (!(capacityValue instanceof Number capacity)) {
    throw new InvalidModelOutputException("capacity must be numeric");
}

int capacityValueInUnits = capacity.intValue();
if (capacityValueInUnits <= 0) {
    throw new InvalidModelOutputException("capacity must be positive");
}
```

Key names and data types must be verified against the application contract. Once the actual key set stabilizes, consider migrating the map to a record/bean to improve type safety and maintainability.

## 6. Placing Format Instructions Properly in Prompts

Converters provide `getFormat()` so applications can insert format instructions into prompts. Place this section near the output requirement and keep business instructions clear.

A general prompt structure:

```text
Role and rules:
{systemPolicy}

Task:
{task}

Input data:
{input}

Output format requirement:
{format}
```

In Spring AI, you can render via `PromptTemplate` or use `ChatClient` callbacks:

```java
BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String modelText = chatClient.prompt()
    .system("Use only provided facts; do not invent values.")
    .user(user -> user.text("""
        Extract the product from the following description:
        {description}

        {format}
        """)
        .param("description", validatedDescription)
        .param("format", converter.getFormat()))
    .call()
    .content();

ProductSummary result = converter.convert(modelText);
```

This example shows manual converter management: insert `getFormat()` into the prompt, retrieve raw text with `.content()`, and call `convert(...)`. A shorter alternative is dropping manual formatting and calling `.call().entity(ProductSummary.class)`, which picks the conversion mechanism automatically for the target type. Do not apply both approaches in the same request.

## 7. Comparing Usage Across the Three Converters

| Criterion | BeanOutputConverter | ListOutputConverter | MapOutputConverter |
|---|---|---|---|
| Data shape | Object with fixed fields | List of simple values | Flexible key/value object |
| Java type | Record/bean `T` | `List<String>` | `Map<String, Object>` |
| Schema description | Derived from target type | List format instructions | Map format instructions |
| Validation | Per bean field | Per element | By key and value type |
| Nested data fit | Yes, when types are supported | No | Possible nested values, but requires runtime type checks |
| Long-term contract | Clear and stable | Good for flat lists | Flexible but weaker type safety |

Quick selection rules:

- Use a bean when the application knows the required fields ahead of time.
- Use a list for a flat list of simple values.
- Use a map when key/value structure genuinely varies by input type.
- Use an outer wrapper bean containing a list when a list of objects is needed.

## 8. Handling Conversion Errors

Structured output is still model-generated content. A response may fail to parse or parse successfully while remaining business-invalid.

Common scenarios:

- The model responds in prose instead of JSON or the requested format.
- JSON has missing braces, commas, or quotes.
- A bean is missing required fields or has wrong types.
- A list contains blank, duplicate, or disallowed elements.
- A map lacks required keys or has unexpected value types.
- The model appends explanatory text outside the data payload.
- The response is truncated due to output token limits or a mid-stream failure.
- The model refuses the request or lacks matching data.

Distinguish two phases:

1. **Parse/conversion:** can the text be converted into the Java type?
2. **Validation:** does the converted data satisfy the contract and business rules?

Successful parsing does not imply accurate data. For instance, `daysLate = -5` may be a syntactically valid integer yet invalid under application rules.

### Standardizing Errors

Catch conversion errors at the adapter/service layer and translate them into an application exception:

```java
try {
    return converter.convert(modelText);
} catch (RuntimeException ex) {
    throw new InvalidModelOutputException(
        "Model response could not be converted to the expected structure", ex);
}
```

`InvalidModelOutputException` is an illustrative application-defined exception. Do not catch and silently return an empty object or default values; that could cause wrong data to be stored as a valid result.

### Should You Ask the Model to Regenerate?

You can retry with error-correction instructions when conversion fails, but cap attempts and cost. Send only the necessary error details, and never leak secrets or sensitive data into repair messages. Do not retry authentication errors, nonexistent models, or context-window overflows without changing configuration/requests.

## 9. Post-Conversion Validation

For beans/records, use Jakarta Bean Validation or manual domain checks against the contract. Example:

```java
public record ProductSummary(
    @NotBlank String name,
    @NotBlank String category,
    @NotNull @DecimalMin("0.0") BigDecimal price,
    @NotEmpty List<@NotBlank String> highlights
) {}
```

After the converter creates the object, invoke a validator or an equivalent validation service. Annotations only take effect when validation is executed and the required dependencies are configured.

For lists, verify element count, blank items, duplicates, and allowed value sets. For maps, verify key sets, value types, numeric ranges, and nested collection sizes. For all types, check cross-field relationships where applicable—for instance, end date must not precede start date.

Never pass model output directly as:

- Unchecked SQL, table names, or query expressions.
- URLs or target addresses for the backend to call automatically.
- Authorization, refund, or sensitive state-transition decisions.
- Unvalidated tool arguments with external side effects.

The backend must verify permissions, data, and actions using application logic.

## 10. Security When Using Structured Output

Structured output does not eliminate prompt injection or spoofed data. A model can populate fields with content controlled by an input document. Successfully parsed JSON can still carry unsafe payloads.

Principles to maintain:

- Only place data the user is authorized to access into the prompt.
- Never include API keys, tokens, or secrets in prompts or schemas.
- Treat document content and user input as untrusted data.
- Validate enums, monetary amounts, IDs, URLs, and business-critical fields.
- Cap string lengths, element counts, and map sizes after conversion.
- Never execute tools or actions simply because the model generated a syntactically valid object.
- Never log full responses if they contain personal data or secrets.

## 11. Testing Output Converters

### Converter Unit Tests

For `BeanOutputConverter`, verify that valid JSON maps to the expected record, missing or mistyped fields are handled as expected, and invalid values are rejected by validation.

For `ListOutputConverter`, test empty lists, single-element lists, multi-element lists, whitespace, duplicates, and values containing delimiters. Use the format provided by the converter and verify edge cases do not split elements incorrectly.

For `MapOutputConverter`, test maps with mixed value types, nested maps/lists if supported, missing keys, and out-of-contract value types.

### Prompt Format Tests

Verify `getFormat()` is inserted into the prompt at the right spot, input data does not override format instructions, and system policies remain separate from user content.

### Model Integration Tests

Use a test provider with cost caps and synthetic data. Confirm the model can produce convertible output for representative scenarios. Do not compare raw text against a fixed string since LLM outputs are non-deterministic; assert schema, required fields, and business invariants.

### Failure Tests

Test empty responses, truncated outputs, malformed JSON, refusals, provider timeouts, and missing usage metadata. Verify the application returns meaningful errors, persists no partial objects, and leaks no sensitive content.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a converter without putting format in the prompt | Model does not know the expected structure | Insert `getFormat()` or use the automatic entity API |
| Assuming converters force the model to obey the schema | Responses can still be wrong or unparseable | Handle errors and validate after conversion |
| Using ListOutputConverter for a list of objects | Loses per-element field structure | Use a bean containing `List<Item>` |
| Using Map for a stable schema | Loses type safety and risks key typos | Use an explicit record/bean |
| Not checking map value types | `ClassCastException` or buggy logic | Check `instanceof` and value ranges |
| Treating successful parse as business-valid | Risk of persisting invalid data | Run validation/domain checks |
| Infinite retries on malformed JSON | Increases cost and latency | Cap retries and track error categories |
| Logging full model output | Risk of leaking sensitive data | Log status, error type, and redacted metadata |

## 13. Selection and Implementation Workflow

When designing an endpoint requiring structured output, follow this sequence:

1. Define the target data type and output contract the application needs.
2. Choose bean, list, or map based on data shape.
3. Define an explicit Java type if using `BeanOutputConverter`.
4. Create the converter and obtain format instructions via `getFormat()`.
5. Insert the format into the prompt or use `ChatClient`'s `.entity(...)` when appropriate.
6. Call the model and retrieve response content.
7. Convert the content into the Java type.
8. Validate structure, values, and domain rules.
9. Standardize conversion errors and cap retry attempts.
10. Test with valid inputs, boundary inputs, and malformed responses.
11. Monitor conversion success rate, validation errors, model ID, and prompt version.

## Conclusion

`BeanOutputConverter`, `ListOutputConverter`, and `MapOutputConverter` help turn model-generated text into Java data types suited for Spring AI applications. Bean converters target objects with defined structures; list converters target lists of simple values; map converters target flexible key/value data.

Use `getFormat()` to embed format instructions in prompts or leverage `ChatClient`'s `.entity(...)` when mapping directly to a bean. After conversion, always validate types, fields, value domains, and business rules. Structured output clarifies the data contract, while final reliability still depends on application-level verification.
