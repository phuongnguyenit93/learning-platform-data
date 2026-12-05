# Converting Results into a Protocol-Compatible Representation

A business tool typically returns a Java object, whereas Spring AI's `ToolCallback` interface requires the execution method to return a `String`. This string is the result payload that the framework places into the tool response sent back to the model. Therefore, when implementing `ToolCallback` yourself, the application must convert the business result into a stable representation that can be read and processed within the conversation protocol.

Usually, the most suitable representation is structured JSON: the model can distinguish status, data, and supplementary information without having to infer them from a long sentence. For simple outcomes, a short plain-text string may also suffice. What matters is that the returned content accurately reflects the execution outcome, preserves semantics, avoids leaking internal data, and does not break matching the response to the right tool call.

In Spring AI Tool Calling, `ToolCallback` is responsible for executing and returning the result content. `ToolCallingManager` manages the tool call lifecycle and creates the corresponding response message. This lesson focuses on that boundary: converting a business object into a result string according to the framework contract.

After this lesson, you will be able to:

- Explain why `ToolCallback.call(...)` returns `String` even when the business service returns an object.
- Choose between JSON, plain text, or a slim DTO as the appropriate result representation.
- Use `ToolCallResultConverter` or custom serialization when implementing a callback.
- Preserve the proper link between tool call and tool response in the protocol.
- Handle errors, large payloads, sensitive data, and result schema versioning.

## 1. Boundary Between Business Results and Tool Responses

Suppose the `lookup_inventory` tool calls a service and receives a Java result:

```java
public record InventoryLookupResult(
        String sku,
        String status,
        Integer availableQuantity,
        String warehouseCode,
        String checkedAt) {
}
```

The service returns this object because the application needs clear data types for validation, persistence, and testing. However, `ToolCallback` has the contract:

```java
String call(String toolInput);
```

`ToolCallback` also provides `getToolDefinition()`, default metadata via `getToolMetadata()`, and an overload accepting `ToolContext`. The metadata and context methods have default implementations in the interface; a custom callback usually only needs to provide the definition and the appropriate `call(...)` logic.

The business result must be converted into a `String` before Spring AI appends it to the conversation history. This string may contain JSON or plain text. It is not a raw HTTP response or a provider-specific payload.

Basic flow:

```mermaid
sequenceDiagram
    participant M as Model
    participant TCM as ToolCallingManager
    participant C as Custom ToolCallback
    participant S as Business Service
    participant X as Converter

    M-->>TCM: Tool call (id, name, arguments)
    TCM->>C: call(arguments, ToolContext)
    C->>S: Execute business logic
    S-->>C: Result object
    C->>X: Convert object to String
    X-->>C: responseData
    C-->>TCM: Result String
    TCM-->>M: ToolResponseMessage linked to tool call
    M-->>TCM: Final answer or next tool call
```

`ToolCallingManager` pairs the result with the original call request. In Spring AI, a `ToolResponseMessage.ToolResponse` has the fields `id`, `name`, and `responseData`: `id` identifies the tool call being answered, `name` is the tool name, and `responseData` holds the string returned by the callback. The callback does not need to build OpenAI-, Anthropic-, or other provider-specific protocol JSON; it only needs to fulfill the `ToolCallback` contract.

## 2. Why Does the Result Need a Clear Structure?

Suppose the service returns an inventory count. The two representations below carry the same basic meaning but differ in how easily they can be processed:

```text
SKU KB-001 has 12 items remaining at warehouse HN-01.
```

```json
{
  "sku": "KB-001",
  "status": "AVAILABLE",
  "availableQuantity": 12,
  "warehouseCode": "HN-01"
}
```

Plain text works well when the result is short, simple, and only meant for the model to rephrase. JSON is better when the model needs to distinguish multiple fields, compare values, decide the next step, or combine multiple results.

A well-designed result typically has these characteristics:

- **Clear semantics:** field names reflect business meaning, such as `availableQuantity` rather than `value`.
- **Explicit status:** distinguish `FOUND`, `NOT_FOUND`, `OUT_OF_STOCK`, or the corresponding domain status.
- **Stable data types:** quantities are integers, timestamps follow a consistent format, and lists are always arrays.
- **Bounded size:** return only the records and fields needed for the task.
- **No secrets:** never include tokens, passwords, authentication info, stack traces, or data outside the user's scope.
- **Graceful empty/missing handling:** explicitly express a not-found case instead of fabricating a placeholder value.

Do not dump an entire JPA entity or internal object into a tool response just because Jackson can serialize it. Entities can contain circular references, lazy fields, audit metadata, or internal system attributes. Map to a result DTO designed specifically for the model.

## 3. Using Spring AI's Default Converter

Spring AI provides `ToolCallResultConverter` to convert a returned object into a string. This interface has the method:

```java
String convert(Object result, Type returnType);
```

The default converter is `DefaultToolCallResultConverter`. It uses Jackson to serialize Java results that can be converted into JSON. Method- and function-based tools can use the default converter or configure a custom converter via their corresponding builder/annotation.

When implementing `ToolCallback` yourself, you can use the default converter directly inside the callback:

```java
public final class InventoryLookupTool implements ToolCallback {

    private final ToolDefinition definition;
    private final InventoryService inventoryService;
    private final ToolCallResultConverter resultConverter =
            new DefaultToolCallResultConverter();

    public InventoryLookupTool(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
        this.definition = ToolDefinition.builder()
                .name("lookup_inventory")
                .description("Look up available inventory quantity by SKU code")
                .inputSchema("""
                        {
                          "type": "object",
                          "properties": {
                            "sku": {
                              "type": "string",
                              "description": "SKU code to look up"
                            }
                          },
                          "required": ["sku"],
                          "additionalProperties": false
                        }
                        """)
                .build();
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return this.definition;
    }

    @Override
    public String call(String toolInput) {
        return call(toolInput, null);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        try {
            ObjectMapper mapper = new ObjectMapper();
            InventoryLookupRequest request =
                    mapper.readValue(toolInput, InventoryLookupRequest.class);

            if (request.sku() == null || request.sku().isBlank()) {
                throw new IllegalArgumentException("sku is a required field");
            }

            InventoryLookupResult result = inventoryService.lookup(request.sku().trim());
            return resultConverter.convert(result, InventoryLookupResult.class);
        }
        catch (Exception exception) {
            throw new ToolExecutionException(this.definition, exception);
        }
    }
}
```

The input and result types in the example:

```java
public record InventoryLookupRequest(String sku) {
}

public record InventoryLookupResult(
        String sku,
        String status,
        Integer availableQuantity,
        String warehouseCode,
        String checkedAt) {
}
```

In a real application, inject a Spring Boot-configured `ObjectMapper` instead of instantiating a new one per call as in this abbreviated snippet. The mapper configuration used for input and output should be consistent with application conventions, especially for dates/times, enums, and numeric types.

The callback returns a JSON string. `ToolCallingManager` uses this string as the tool response content and pairs it with the tool call's `id`. You do not need to manually add `tool_call_id` to the result JSON because that is protocol message metadata.

## 4. Converting Results to JSON Yourself

If the callback needs control over serialization, you can use `ObjectMapper` directly:

```java
private String toJson(InventoryLookupResult result) {
    try {
        return objectMapper.writeValueAsString(result);
    }
    catch (JsonProcessingException exception) {
        throw new IllegalStateException("Unable to serialize inventory result", exception);
    }
}
```

Then inside `call(...)`:

```java
InventoryLookupResult result = inventoryService.lookup(request.sku());
return toJson(result);
```

This approach is useful when the application wants to use its own `ObjectMapper` configured with Java Time modules, naming strategies, custom serializers, or null-handling rules. Do not serialize arbitrary objects without inspecting their structure: the result must be compatible with the model and the provider's payload limits.

If you want to change the representation while keeping execution logic intact, extract the converter into a separate component:

```java
@Component
public class InventoryResultConverter implements ToolCallResultConverter {

    private final ObjectMapper objectMapper;

    public InventoryResultConverter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public String convert(Object result, Type returnType) {
        try {
            return objectMapper.writeValueAsString(result);
        }
        catch (JsonProcessingException exception) {
            throw new IllegalStateException("Unable to build tool response", exception);
        }
    }
}
```

A converter should not call business services or make authorization decisions. Its job is to format the result that was already produced and validated in the execution layer.

## 5. When Should You Return Plain Text Instead of JSON?

Short plain text can work well when the result has a single straightforward meaning, for example:

```java
String result = "Cache refreshed successfully.";
```

A converter can return plain text based on a DTO:

```java
ToolCallResultConverter converter = (result, returnType) -> {
    if (!(result instanceof InventoryLookupResult inventory)) {
        throw new IllegalArgumentException("Unexpected result type");
    }

    if ("NOT_FOUND".equals(inventory.status())) {
        return "SKU " + inventory.sku() + " not found.";
    }

    return "SKU " + inventory.sku() + " has "
            + inventory.availableQuantity() + " items left at warehouse "
            + inventory.warehouseCode() + ".";
};
```

Plain text is easy for the model to read, but harder to process if the system or model must accurately distinguish fields. If the result will be used by the model as input to another tool step, JSON is usually more reliable because it has explicit structure and data types.

Do not mix formats unpredictably—for example, returning JSON sometimes, prose other times, and an empty string elsewhere. If there are multiple outcome types, include a `status` or `resultType` field so the model recognizes the structure.

## 6. Distinguishing Business Outcomes from Execution Errors

A business case such as "SKU not found" can be a valid outcome. The tool ran successfully and returned a status:

```json
{
  "sku": "KB-999",
  "status": "NOT_FOUND",
  "availableQuantity": null,
  "warehouseCode": null
}
```

Conversely, database connection errors, timeouts, or serialization failures are execution errors. Do not turn them into success results just so the callback always returns JSON.

With a custom `ToolCallback`, Spring AI expects `ToolExecutionException` to be thrown when an error occurs inside `call(...)`. `ToolCallingManager` passes the exception to `ToolExecutionExceptionProcessor`. The processor can produce a safe error message to send back to the model or rethrow the exception for the caller to handle.

Example processor configuration so tool errors are returned to the application:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

If you let the processor send errors back to the model, include only enough information for recovery, such as `INVALID_ARGUMENT` or `SERVICE_TEMPORARILY_UNAVAILABLE`. Never send stack traces, SQL, internal hostnames, tokens, or authentication details. For authorization errors, the server generally needs to handle them per security policy and avoid disclosing whether a resource exists.

## 7. Preserving Tool Call and Tool Response Linkage

A single model turn may request multiple tools. Each request has its own `id`. Results must be paired with the exact request; otherwise, conversation history becomes invalid or the model may misinterpret data.

In Spring AI, `ToolCallingManager` handles this. `ToolCallback` only returns the result content as a `String`; the manager constructs `ToolResponseMessage` with the corresponding `id`, `name`, and `responseData`. Therefore:

- Do not generate a new `id` inside the callback to replace the model-provided ID.
- Do not merge results from multiple tool calls into a single string inside the callback.
- Do not assume a tool call happens only once or in a fixed order.
- When callbacks run in parallel, each invocation must be data-independent and must not use shared mutable fields to hold another request's result.
- Return only the result content of the current invocation.

If you write a custom orchestration layer instead of using `ToolCallingManager`, you must maintain the relationship among `tool_call_id`, tool name, and result according to the provider's protocol. When using standard Spring AI, let the framework manage this part.

## 8. Result Size and Sensitivity

Tool responses become part of the conversation context and may be sent to the model provider. An oversized result both wastes tokens and makes it harder for the model to identify critical information.

Design results according to these principles:

1. Return only the fields needed for the question or next step.
2. Cap record counts, string lengths, and array sizes.
3. For long lists, return a small page of results along with `hasMore` or `nextPageToken` when pagination is needed.
4. Use reference IDs instead of embedding large files or payloads; provide a separate tool to fetch specific details.
5. Strip personal fields, secrets, payment details, and unnecessary internal data.
6. Do not log full results in default logs; enable argument/result observability only after evaluating data risk.

Example paginated result:

```json
{
  "items": [
    { "sku": "KB-001", "availableQuantity": 12 },
    { "sku": "KB-002", "availableQuantity": 4 }
  ],
  "pageSize": 2,
  "hasMore": true,
  "nextPageToken": "page-2"
}
```

`nextPageToken` must be a server-generated opaque reference token that is validated when reused. Never let the model construct raw SQL offsets or arbitrary query conditions.

## 9. When to Use returnDirect?

Normally, the tool result is sent back to the model so it can continue reasoning or phrasing the answer. If the tool result is already the final content the application needs, `ToolMetadata.returnDirect(true)` lets the result return directly to the caller, skipping the follow-up model call.

```java
private final ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

@Override
public ToolMetadata getToolMetadata() {
    return this.metadata;
}
```

`returnDirect` determines where the result is routed; it does not change how the callback produces the result string. The callback must still return content conforming to the `ToolCallback` contract. Enable it only when the result string is ready for the application to display or process directly. If the model needs to summarize, explain, or combine the result with other information, let the tool response go back to the model.

When a turn has multiple tool calls, Spring AI only applies `returnDirect` if every tool in that turn has it enabled. Otherwise, the results are sent back to the model to continue the loop.

## 10. Testing Result Representation

Test the converter and callback independently of the model before testing the full tool-calling loop.

| Test | What to Verify |
| --- | --- |
| Successful result | Valid JSON string with all expected fields and correct types. |
| Data not found | Returns a business status such as `NOT_FOUND`, without fabricating an infrastructure error. |
| Null values | Nulls are represented consistently according to the result schema. |
| Empty result | Clear status such as `EMPTY` or an empty list. |
| Large result | Record count and payload size are bounded. |
| Special characters | JSON is escaped properly, without fragile manual string concatenation. |
| Service error | Throws `ToolExecutionException`, never returns a success message. |
| Converter error | Treated as an execution error, never sends truncated or malformed JSON. |
| Multiple tool calls | Each result is paired with the right tool call ID by the manager. |
| Sensitive data | Does not appear in results or logs outside permitted scope. |

Example JSON converter test using Jackson:

```java
@Test
void serializesInventoryResultAsJson() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    InventoryLookupResult result = new InventoryLookupResult(
            "KB-001", "AVAILABLE", 12, "HN-01", "2026-11-27T10:00:00Z");

    String responseData = mapper.writeValueAsString(result);
    JsonNode json = mapper.readTree(responseData);

    assertThat(json.path("sku").asText()).isEqualTo("KB-001");
    assertThat(json.path("status").asText()).isEqualTo("AVAILABLE");
    assertThat(json.path("availableQuantity").asInt()).isEqualTo(12);
}
```

In integration tests, use a mock chat model to simulate tool calls and verify the model receives the expected `responseData`. Only a small set of tests against a real provider is needed to verify how the provider ingests tool responses and payload limits.

## 11. Workflow for Choosing a Result Representation

When designing a custom callback, follow this sequence:

1. Identify the information the model needs to answer or decide the next step.
2. Create a dedicated result DTO; avoid returning internal entities.
3. Choose JSON for structured data or short plain text for simple outcomes.
4. Choose `DefaultToolCallResultConverter` if default JSON meets requirements; otherwise, write a converter with explicit rules.
5. Bound payload size and strip sensitive data.
6. Distinguish valid business statuses from execution errors.
7. Return the string from `ToolCallback.call(...)`; let `ToolCallingManager` pair the result with the corresponding tool call.
8. Test both the string content and the protocol flow.

## Key Takeaways

- `ToolCallback.call(...)` returns `String`; this is the result content sent back to the model.
- `ToolCallResultConverter` converts Java objects into strings. The default converter uses Jackson to produce JSON for serializable results.
- JSON fits multi-field results or results needing further model processing; short plain text fits simple outcomes.
- `ToolCallingManager` constructs the tool response and preserves the link to the tool call's ID and name. Callbacks do not generate protocol IDs.
- For custom callbacks, throw `ToolExecutionException` when execution fails and use `ToolExecutionExceptionProcessor` to decide whether errors are sent back to the model or rethrown to the caller.
- Bound payload sizes, filter sensitive data, and test result representations before deploying tools to production.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Tool Specification Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/reference.html)
- [Spring AI API — ToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI API — ToolCallResultConverter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html)
- [Spring AI API — ToolResponseMessage.ToolResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.ToolResponse.html)

Examples are based on Spring AI 2.1.x APIs. Focus on the `ToolCallback` contract and result representation; when implementing, verify against the documentation of your exact version and validate the serializer, exception processor, and target provider.
