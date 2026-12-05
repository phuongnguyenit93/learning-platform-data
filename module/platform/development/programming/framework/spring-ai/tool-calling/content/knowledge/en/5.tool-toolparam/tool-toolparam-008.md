# Customizing `returnDirect` and Result Converters

After a tool executes, Spring AI needs to decide which path the result takes and how it is represented. By default, the result from the Java method is converted to a string, placed into a tool response, and sent back to the model so the model can continue reasoning and produce an answer. There are two important customization points:

- `returnDirect` determines whether the result is sent straight back to the caller or routed back to the model.
- `ToolCallResultConverter` determines how the Java object returned by the tool is converted into a string.

These two mechanisms answer two different questions. `returnDirect` controls conversation flow; the converter controls data representation. They can be combined: a tool can return a formatted result directly to the user, or a tool can return compact JSON data for the model to synthesize in the next turn.

In the `SPRING_AI_TOOL_CALLING` module, the model only requests a tool call via name and arguments. The application still executes the callback and enforces permissions and business rules. `returnDirect` does not skip execution; nor does the converter replace validation, authorization, or transactions.

## 1. Where Both Mechanisms Fit in the Tool Calling Lifecycle

A typical cycle consists of these steps:

1. The application registers tool definitions with name, description, and input schema.
2. The model selects a tool and returns a tool call.
3. Spring AI maps the tool call to a `ToolCallback` and executes the Java code.
4. The returned Java value is converted to a string by `ToolCallResultConverter`.
5. Spring AI reads the `returnDirect` metadata to decide whether to return the string directly to the caller or send it back to the model.

```mermaid
flowchart TD
    A[Application registers ToolCallback] --> B[Model receives tool definition]
    B --> C[Model requests tool call]
    C --> D[Spring AI executes callback]
    D --> E[Method returns Object]
    E --> F[ToolCallResultConverter]
    F --> G{returnDirect?}
    G -->|true| H[Return result directly to caller]
    G -->|false| I[Send ToolResponseMessage back to model]
    I --> J[Model generates next answer]
    J --> K[Return ChatResponse to caller]
```

In the diagram, the converter runs after the tool method completes. The converted output is the string Spring AI puts into the tool response. If `returnDirect` is enabled, that string is returned straight along the direct result path; if disabled, the string is sent back to the model to continue the conversation.

## 2. What Does `returnDirect` Change?

By default, `returnDirect` is `false`. The tool result is fed back to the model as a tool response message. The model can read the result, combine it with the original question, call additional tools, or generate a final answer.

When `returnDirect = true` is set, Spring AI terminates the tool-calling loop after executing the tool and returns the result directly to the caller. The model does not receive that result back and makes no further model turn to rewrite, summarize, or interpret the content.

Cases well-suited for `returnDirect = true`:

- A document retrieval tool that already produces the final content the application wants to return.
- A search tool returning a list of results already formatted according to an API contract.
- A tool returning normalized data without needing additional model commentary.
- A tool designed to conclude the reasoning turn at a deterministic point.

Cases where `returnDirect = false` should be kept:

- The tool only supplies a piece of data for the model to explain to the user.
- The model needs to invoke another tool based on the result just received.
- The result needs to be combined with conversation context or translated into the user's language.
- The model needs to explain limitations, compare options, or present recommendations based on tool data.

| Setting | Result Path | When to Use |
|---|---|---|
| `returnDirect = false` | Tool result → model → final answer | Model needs to continue reasoning or phrasing |
| `returnDirect = true` | Tool result → caller | Tool result is already the desired output |

`returnDirect` is not a toggle to enable or disable execution. The tool is still invoked upon a valid tool call and must pass through validation, authorization, resource limits, and side-effect controls as usual.

## 3. Declaring `returnDirect` with `@Tool`

For tools declared with annotations, set `returnDirect = true` on `@Tool`:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class DocumentTools {

    private final DocumentSearchService searchService;

    public DocumentTools(DocumentSearchService searchService) {
        this.searchService = searchService;
    }

    @Tool(
            name = "searchPolicyDocument",
            description = "Search policy documents by keyword and return formatted matching sections.",
            returnDirect = true)
    public PolicySearchResult searchPolicyDocument(
            @ToolParam(description = "Keyword or question to search in policy documents") String query) {
        return searchService.searchAndFormat(query);
    }
}
```

When the model calls `searchPolicyDocument`, Spring AI executes the method, converts `PolicySearchResult` to a string, and returns that string directly to the caller. The model does not receive the tool result back to compose an additional reply.

If `returnDirect = true` is omitted, the default is `false`; Spring AI sends the result back to the model. The model can interpret document excerpts, answer questions, or call further tools if needed.

Choose the mode based on what the product needs to return. If the UI expects a structured payload to render on its own, you can use the direct path and let the application handle the JSON string. If the UI expects a natural-language reply, let the model receive the result and produce the final answer.

## 4. Setting `returnDirect` on Programmatic ToolCallbacks

When using `FunctionToolCallback` or `MethodToolCallback`, tool metadata is configured via `ToolMetadata`. Example with a function callback:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.metadata.ToolMetadata;
import org.springframework.ai.tool.function.FunctionToolCallback;

ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

ToolCallback policySearch = FunctionToolCallback
        .builder("searchPolicyDocument", documentSearchService::searchAndFormat)
        .description("Search policy documents and return formatted results.")
        .inputType(PolicySearchQuery.class)
        .toolMetadata(metadata)
        .build();
```

With `MethodToolCallback.Builder`, pass `ToolMetadata` via `.toolMetadata(...)` as well. Then register the callback in a `ChatClient` request like any other tool:

```java
String result = chatClient.prompt()
        .user("Find the refund policy for delivered orders.")
        .tools(policySearch)
        .call()
        .content();
```

This snippet illustrates the Spring AI 2.x API. Check package names, builders, and configuration details against the Spring AI version used in your project; `ToolMetadata.builder().returnDirect(true)` is the configuration point for callback metadata.

## 5. Rules When a Turn Has Multiple Tool Calls

An assistant message can request multiple tools within the same turn. Spring AI only applies direct return behavior if **all** tools invoked in that turn have `returnDirect = true`.

Examples:

| Tool Calls in the Same Turn | `returnDirect` Metadata | Behavior |
|---|---|---|
| `searchPolicyDocument`, `getOrderStatus` | `true`, `true` | Results can be returned directly to the caller |
| `searchPolicyDocument`, `getOrderStatus` | `true`, `false` | The turn's results are sent back to the model |

This rule prevents returning part of the results directly while another part still requires model synthesis. If any tool returns data for the model to use further, let the whole turn go through the model by configuring related tools with `returnDirect = false`.

Do not rely on callback completion order to infer direct output. Design metadata across the entire tool set the model may call in a single turn and test mixed scenarios.

## 6. What Does ToolCallResultConverter Do?

A tool method can return a Java object such as a record, DTO, or simple data type. The tool-calling protocol requires string content to place into the tool response. `ToolCallResultConverter` performs that conversion.

The interface has the form:

```java
@FunctionalInterface
public interface ToolCallResultConverter {
    String convert(Object result, Type returnType);
}
```

Spring AI provides `DefaultToolCallResultConverter`. By default, this converter uses Jackson to serialize the result into JSON. Thus, if a method returns a DTO:

```java
public record OrderStatusView(
        String orderId,
        String status,
        String carrier,
        String estimatedDelivery) {
}
```

the tool result may be represented as:

```json
{
  "orderId": "ORD-2048",
  "status": "SHIPPED",
  "carrier": "VNPost",
  "estimatedDelivery": "2026-11-28"
}
```

Structured JSON works well when the model needs to read individual fields, compare data, or decide the next step. However, default JSON is not always the desired format. You might need a short text string, a system-specific format, or only a curated subset of fields.

A converter only transforms an already produced result. It does not call services again, query databases, check permissions, or contain business rules.

## 7. Writing a Custom Converter

Suppose a service returns `OrderStatusView`, but the model only needs a brief summary to answer status questions. You can create a custom converter:

```java
import java.lang.reflect.Type;

import org.springframework.ai.tool.execution.DefaultToolCallResultConverter;
import org.springframework.ai.tool.execution.ToolCallResultConverter;

public class OrderStatusResultConverter implements ToolCallResultConverter {

    private final ToolCallResultConverter defaultConverter =
            new DefaultToolCallResultConverter();

    @Override
    public String convert(Object result, Type returnType) {
        if (result instanceof OrderStatusView order) {
            return "Order %s is currently %s. Carrier: %s. Estimated delivery: %s."
                    .formatted(
                            order.orderId(),
                            order.status(),
                            order.carrier(),
                            order.estimatedDelivery());
        }

        return defaultConverter.convert(result, returnType);
    }
}
```

The converter handles `OrderStatusView` specifically; other types fall back to the default converter. This fallback avoids accidentally breaking other tools if the converter is shared or new return types are introduced.

A good converter should:

- Return a stable, readable, and size-bounded string.
- Include only fields that the model or caller actually needs.
- Preserve data meaning and units.
- Explicitly handle `null` or unrecognized return types.
- Never log or leak sensitive information from the input object.
- Perform no side effects, network queries, or business operations.

If the model needs to process structured data, JSON is usually better than prose. If the result is returned directly to a UI or end user, a formatted string may be more suitable. Format according to the needs of the final consumer.

## 8. Attaching a Converter to `@Tool`

With annotation-based declarations, specify the converter class via the `resultConverter` attribute:

```java
@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(
            name = "getOrderStatus",
            description = "Look up order status by order ID.",
            resultConverter = OrderStatusResultConverter.class)
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return orderQueryService.findStatus(orderId);
    }
}
```

Spring AI uses the declared converter to convert the method's return value into a string. The converter class must have a constructor compatible with how the framework instantiates it; the example above uses a default constructor and has no external bean dependencies.

You can combine `resultConverter` with `returnDirect`:

```java
@Tool(
        name = "getOrderStatusSummary",
        description = "Get a formatted order status summary to return directly to the caller.",
        returnDirect = true,
        resultConverter = OrderStatusResultConverter.class)
public OrderStatusView getOrderStatusSummary(String orderId) {
    return orderQueryService.findStatus(orderId);
}
```

In this combined example, the method returns an object; the converter builds a summary string; `returnDirect` instructs Spring AI to return that string to the caller without sending it back to the model. If `returnDirect = false`, that same summary string is sent back to the model.

## 9. Attaching a Converter to Programmatic Callbacks

With `FunctionToolCallback.Builder`, use `.toolCallResultConverter(...)` to provide an implementation:

```java
ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

ToolCallback orderStatusCallback = FunctionToolCallback
        .builder("getOrderStatusSummary", orderQueryService::findStatus)
        .description("Look up order status and return a summary.")
        .inputType(OrderQuery.class)
        .toolMetadata(metadata)
        .toolCallResultConverter(new OrderStatusResultConverter())
        .build();
```

`MethodToolCallback.Builder` also provides `.toolCallResultConverter(...)`. Thus, callbacks created from either methods or functions can customize how results are represented. If no converter is provided, Spring AI uses `DefaultToolCallResultConverter`.

When building callbacks programmatically, you can combine the converter and metadata in the same builder. Keep converters narrowly focused and unit test them independently with representative return values.

## 10. Choosing the Result Format by Consumer

A helpful design step is identifying who will read the converted string:

| Result Consumer | Typically Suitable Format | Reason |
|---|---|---|
| Model continuing reasoning | JSON with clear fields | Easy for the model to extract facts and combine with other tools |
| End user via `returnDirect` | Short, formatted text | Can be displayed immediately without another model phrasing turn |
| Downstream backend processing | JSON under a stable contract | Easy to parse and schema-validate |
| Tool returning large results | Compact DTO or controlled references | Reduces tokens, latency, and data exposure risk |

For example, a document search tool might return JSON containing `documentId`, `title`, `snippet`, and `sourceUrl` so the model can cite and explain them. If `returnDirect = true`, it could return a formatted text string or a payload understood by the client application. Never return entire document bodies when only a short excerpt is needed.

Do not use converters to turn arbitrary objects into huge strings. Larger results increase token cost and risk exceeding context limits when sent back to the model. Cap item counts, truncate text fields, and strip internal fields before conversion.

## 11. Security and Error Handling

Converter output may be sent to the model or returned directly to the caller. Both paths require data controls:

- Only return DTOs containing fields approved for exposure. Avoid serializing JPA entities directly or objects holding tokens, internal emails, payment details, or unnecessary personal data.
- Check permissions before the tool method returns data. `returnDirect` does not bypass authorization.
- Never include stack traces, SQL statements, connection strings, or secrets in result strings.
- Do not trust data from external tools. If results are sent back to the model, that content could still contain untrusted instructions.
- Bound result size and drop unnecessary fields.

Converters are not the place for exception handling. When a tool throws an error, Spring AI uses `ToolExecutionExceptionProcessor` to decide whether to pass the error message back to the model or propagate the exception to the caller according to configuration. Handle expected business errors in the service/tool and keep technical errors in server-side logs. Never turn an exception into a fake success result just to satisfy a converter.

For write operations, place transactions, permission checks, and idempotency inside the business service. If a write tool is configured with `returnDirect = true`, direct return only alters how the response is delivered after execution; it does not provide a pre-execution confirmation step. Use proper confirmation mechanisms for sensitive operations.

## 12. Return Types Requiring Attention

Results must be convertible into strings. For plain POJOs or records, the default converter can serialize them with Jackson. Certain types are not automatically unwrapped or converted by Spring AI in a way the model understands.

In particular, for method tools, avoid using `Optional`, `CompletableFuture`, `Future`, `Mono`, `Flux`, or functional types as return types. Spring AI does not automatically unwrap these types into inner values for the model. Return a synchronous serializable value, or design a synchronous adapter layer matching the constraints of the tool API in use. For optional parameters, use `@ToolParam(required = false)` or `@Nullable` instead of `Optional` per version guidance.

If a method returns `void`, the default result is represented according to the default converter's rules. If the caller needs to know that an operation completed with a specific business identifier, return an explicit result DTO instead of relying on a generic acknowledgment string.

## 13. Testing `returnDirect` and Result Converters

Test both routing behavior and the generated string content.

| Test Case | What to Verify |
|---|---|
| `returnDirect = false` with one tool | Tool result is sent back to the model; model can generate a follow-up answer |
| `returnDirect = true` with one tool | Loop stops after execution and result is returned to the caller |
| Multiple tools all with `returnDirect = true` | The turn's results can be returned directly |
| Multiple tools with mixed `true` and `false` metadata | Results are sent back to the model, not returned directly for the group |
| Converter receives valid DTO | String has expected fields, format, units, and content |
| Converter receives `null` or unrecognized type | Fallback behavior or error is clearly defined |
| Result contains sensitive data | Forbidden fields do not appear in the string |
| Converter produces large output | Size and item count limits are enforced |
| Tool throws exception | Exception processor follows configured policy; converter does not fabricate success |

You can unit test a converter without invoking a model:

```java
class OrderStatusResultConverterTest {

    private final OrderStatusResultConverter converter =
            new OrderStatusResultConverter();

    @Test
    void formatsOrderStatusForDirectResponse() {
        OrderStatusView result = new OrderStatusView(
                "ORD-2048", "SHIPPED", "VNPost", "2026-11-28");

        String converted = converter.convert(result, OrderStatusView.class);

        assertThat(converted)
                .contains("ORD-2048")
                .contains("SHIPPED")
                .contains("VNPost");
    }
}
```

In integration tests with `ChatClient`, use a mock model to verify the callback is invoked once, the number of model turns matches expectations, and direct results do not trigger an extra model call. In default mode, verify the tool response is passed back to the model before receiving the final answer.

## 14. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling `returnDirect` for a tool the model needs to reason over | Model never receives data to continue reasoning | Keep `returnDirect = false` |
| Thinking `returnDirect` skips execution | Misunderstands execution order and may omit business controls | Remember the callback still runs before returning results |
| Multiple tool calls where only one enables direct return | Entire turn's results are sent back to the model | Configure consistently across all tools callable in the same turn |
| Converter outputs malformed JSON | Model or client fails to parse result | Use Jackson or unit-test output format |
| Converter returns full entity | Exposes internal fields and bloats prompt size | Return narrow DTOs and convert selectively |
| Converter contains query or authorization logic | Hard to test and breaks separation of concerns | Move logic to business services; converters only format |
| Using `returnDirect` while expecting the model to rephrase | Caller receives raw tool string instead of natural language | Disable direct return or format the string for the caller directly |
| Relying on converter to mask exceptions | Errors may appear as successes | Use exception processors and an explicit error contract |

## 15. Pre-Customization Checklist

- Determine clearly whether the result is the final answer or still requires model processing.
- Enable `returnDirect` only when the caller can consume the tool output directly.
- If a turn can have multiple tool calls, check `returnDirect` metadata across all tools.
- Use the default converter when JSON is the right format.
- Write a custom `ToolCallResultConverter` when custom formatting, compaction, or normalization is needed.
- Keep converters purely transformational—no data queries or permission checks.
- Return minimal DTOs and cap result size.
- Test the direct path, model-return path, multiple tool calls, and error paths.
- Ensure errors are handled by an appropriate exception policy rather than turned into fake success outputs.

`returnDirect` lets the application decide where the tool-calling loop ends; `ToolCallResultConverter` formats return values into strings usable by the next processing stage. Choosing the right path and bounding data right at the converter keeps Spring AI integrations efficient by avoiding unnecessary model turns while maintaining a clear, safe result contract.

## 16. References

- [Spring AI — Tool Calling Reference](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring `@Tool`, `ToolMetadata`, `returnDirect`, default converter, and programmatic callbacks.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): how the advisor orchestrates the loop and direct results.
- [ToolCallResultConverter API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html): signature `convert(Object result, Type returnType)`.

The builder examples in this article illustrate the Spring AI 2.x API. `ToolCallResultConverter` and `returnDirect` metadata have existed since Spring AI 1.0.0; when applying them in a project, consult the documentation version matching your declared dependencies.
