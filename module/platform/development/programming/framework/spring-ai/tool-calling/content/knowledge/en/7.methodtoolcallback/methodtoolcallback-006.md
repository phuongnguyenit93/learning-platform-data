# Choosing Result Converters and Error Handling

When a tool executes, Spring AI needs to convert the Java value returned by the method into a string to include in the tool result message. When the method throws an exception, the framework needs to decide whether to send an error message back to the model so it can respond further or throw the error up to the application layer. These two tasks are related yet serve different purposes: the **result converter** formats successful outcomes; the **exception processor** decides how to handle a failed execution.

In Spring AI 2.1.0, `ToolCallResultConverter` handles result conversion and `ToolExecutionExceptionProcessor` handles errors raised when invoking tools. Choosing both mechanisms properly ensures the model receives structured data, actionable error messages, and never receives sensitive internal system details.

## Where Result Conversion and Error Handling Fit in the Tool Calling Loop

`ToolCallback` carries both the definition the model sees and the execution logic. When the model requests a tool call, Spring AI locates the matching callback, passes JSON arguments to it, and receives a string back. If the method completes normally, that string is the tool result. If the method throws an error, the framework wraps it in a `ToolExecutionException` so `ToolExecutionExceptionProcessor` can decide the next step.

```mermaid
flowchart TD
    A[Model requests tool call] --> B[ToolCallingManager finds ToolCallback]
    B --> C[Execute Java method]
    C --> D{Method completes?}
    D -->|Yes| E[ToolCallResultConverter converts Object to String]
    E --> F[Tool result added to history]
    F --> G[Model continues or replies]
    D -->|No| H[Wrap in ToolExecutionException]
    H --> I[ToolExecutionExceptionProcessor]
    I --> J{Send error to model or throw to caller?}
    J -->|Safe message| F
    J -->|Rethrow| K[Application layer handles error]
```

Remember that the converter is not the place to catch business exceptions. The converter only receives the return value after the method runs successfully. Conversely, the exception processor should not be used to format success DTOs. Separating these two responsibilities keeps tests simple and error policies clear.

## What Does `ToolCallResultConverter` Do?

`ToolCallResultConverter` is a functional interface with the method:

```java
@FunctionalInterface
public interface ToolCallResultConverter {
    String convert(Object result, Type returnType);
}
```

Spring AI invokes the converter after the tool method returns. The final output must be a `String`, because the tool result is added to the conversation history and sent back to the model. In Spring AI 2.1.0, `DefaultToolCallResultConverter` uses Jackson to serialize the return value to JSON.

The default behavior has several notable cases:

- DTOs, records, maps, and collections can be serialized to JSON according to Jackson configuration.
- `void` methods return the string `Done`.
- `RenderedImage` is converted to JSON containing Base64-encoded PNG content.
- The return type must be serializable data; the converter does not automatically resolve `Optional`, `Future`, `CompletableFuture`, `Mono`, or `Flux` into completed values.

For most business tools, start with the default converter and design compact, stable return DTOs. Only write a custom converter when you need formatting compatible with a specific contract, need to mask unnecessary fields, or need to adjust how data is represented before sending it to the model.

## Choosing a Result Shape Suitable for the Model

The tool result serves as input for the next reasoning step. Therefore, its structure should be clear and informative enough for the model to answer accurately.

Example DTO for a product lookup result:

```java
public record ProductSummary(
        String productId,
        String displayName,
        int availableQuantity,
        String currency,
        BigDecimal unitPrice) {
}

public record ProductLookupResult(
        String status,
        ProductSummary product,
        String message) {
}
```

A successful result can serialize to:

```json
{
  "status": "FOUND",
  "product": {
    "productId": "SKU-2048",
    "displayName": "Mechanical keyboard",
    "availableQuantity": 12,
    "currency": "VND",
    "unitPrice": 1250000
  },
  "message": "Product found."
}
```

The model can recognize `FOUND`, read the quantity, currency, and price. When a product is not found, the tool can return a normal business result with `status = NOT_FOUND`, `product = null`, and a standardized message. That is a case of no matching data, which does not necessarily require throwing an exception.

When designing DTOs, keep in mind:

- Return only the fields needed for the question. Do not return JPA entities, lazy relationships, credentials, internal metadata, or unrelated personal fields.
- Keep field names and data types stable. Do not return monetary amounts as strings without a currency code or timestamps without a time zone when context requires distinguishing them.
- Clearly distinguish `FOUND`, `NOT_FOUND`, `ACCEPTED`, `REJECTED`, or equivalent business states. Never force the model to guess the meaning of `null` or an empty string.
- Bound record counts, text lengths, and payload sizes. If data is large, return a summary or reference ID for follow-up queries.
- Never use tool results to pass secrets or internal tokens to the model. Unnecessary data should not enter conversation context.

## When Should You Write a Custom Converter?

A custom converter is useful in scenarios such as:

1. **Standardizing format:** every tool returns the same JSON envelope, such as `status`, `data`, and `message`.
2. **Limiting data:** serialize only an allowed subset of fields instead of the entire object.
3. **Legacy system compatibility:** a model/provider or intermediary service requires strings in a pre-agreed format.
4. **Handling special types:** convert domain types or specialized objects into a simple JSON form the model can read.
5. **Controlling null and return types:** apply a consistent representation for empty results or `void` methods.

Do not use a converter to patch a poorly designed domain DTO, hide query failures, make additional business API calls, or enforce access control. Those belong in the service and business layers. A converter should remain a pure transformation step with deterministic output that is easy to test.

## Configuring a Converter on `@Tool`

For tools declared with annotations, `@Tool` provides the `resultConverter` attribute to pick a `ToolCallResultConverter` implementation class:

```java
@Tool(
        description = "Look up a product by SKU code",
        resultConverter = ProductResultConverter.class)
public ProductLookupResult lookupProduct(String sku) {
    return productService.lookup(sku);
}
```

`ProductResultConverter` is responsible for turning the returned object into a string. This is a concise configuration when the converter is standalone and can be instantiated on demand by the application. If the converter needs a Spring-configured `ObjectMapper`, custom serializers, or other dependencies, creating the callback via the builder lets you pass a converter instance explicitly.

## Configuring a Converter on `MethodToolCallback`

For callbacks created programmatically, use `.toolCallResultConverter(...)` on the builder. The example below uses a Spring-managed `ObjectMapper` to keep Jackson configuration consistent with the rest of the application:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.method.MethodToolCallback;
import org.springframework.ai.tool.support.ToolDefinitions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.ReflectionUtils;

import java.lang.reflect.Method;
import java.util.Objects;

@Configuration(proxyBeanMethods = false)
public class ProductToolConfiguration {

    @Bean
    ToolCallback lookupProductTool(
            ProductTools productTools,
            ObjectMapper objectMapper) {

        Method method = Objects.requireNonNull(
                ReflectionUtils.findMethod(ProductTools.class, "lookupProduct", String.class));

        return MethodToolCallback.builder()
                .toolDefinition(ToolDefinitions.builder(method)
                        .description("Look up a product by SKU code and return a structured result.")
                        .build())
                .toolMethod(method)
                .toolObject(productTools)
                .toolCallResultConverter((result, returnType) -> {
                    if (returnType == void.class || returnType == Void.class) {
                        return "Done";
                    }
                    try {
                        return objectMapper.writeValueAsString(result);
                    }
                    catch (JsonProcessingException ex) {
                        throw new IllegalStateException(
                                "Unable to convert tool result.", ex);
                    }
                })
                .build();
    }
}
```

`ProductTools` is the bean containing `lookupProduct`. The example shows passing a converter with dependencies into the callback. If the callback must handle `RenderedImage` or another special type, the custom converter must support that case itself; if formatting changes are not needed, keep the default converter to take advantage of built-in handling.

The `returnType` parameter indicates the declared return type of the tool method. The converter above serializes the object by its runtime type; if you need to preserve generic return type metadata, use `returnType` with Jackson's `TypeFactory` to construct an appropriate `JavaType`. This helps with generic results or collections whose element types must be resolved explicitly.

With `FunctionToolCallback`, the builder also provides `toolCallResultConverter(...)`. Thus, result conversion can be configured consistently whether a tool is defined via a method or a function.

## `returnDirect` Is Not a Converter

By default, tool results are sent back to the model so the model can read them and craft a final reply. With `returnDirect = true`, the tool result skips the next model call and is returned directly to the caller.

```java
@Tool(
        description = "Retrieve the final system-approved content to return to the user",
        returnDirect = true)
public ApprovedAnswer getApprovedAnswer(String requestId) {
    return answerService.getApprovedAnswer(requestId);
}
```

Choose `returnDirect` when the tool result is already the final output and needs no further model interpretation. Examples include fetching an approved text passage or returning a query result the application wants preserved verbatim. If the model needs to combine the result with conversation history, explain, compare, or call additional tools, keep `returnDirect = false`.

These two settings solve two distinct problems:

| Mechanism | Question It Answers |
|---|---|
| `ToolCallResultConverter` | Into which string is the Java value serialized in the tool result? |
| `returnDirect` | After the tool runs, should the result go back to the model to continue or straight to the caller? |

If a response requests multiple tool calls in the same turn, `returnDirect` is only applied when all invoked tools have `returnDirect = true`. If at least one tool does not set this flag, results are sent back to the model to continue the conversation loop.

## Distinguishing Business Outcomes from Exceptions

Not every unexpected situation warrants throwing an exception. Distinguish valid business outcomes from errors that prevent an operation from completing:

| Situation | Appropriate Representation | Reason |
|---|---|---|
| Product not found by code | DTO with `status = NOT_FOUND` | This is a valid lookup result; the model can report not found |
| Order already shipped and cannot be canceled | Business result `REJECTED` with clear reason code | Business rule was checked and reached a deterministic conclusion |
| Malformed input | Validation exception or standardized error result | Needs to indicate which parameter to fix without leaking internal details |
| User lacks permission | Access denied propagated to the application layer | Never let the model decide permissions or try an unauthorized workaround |
| Downstream service temporarily unavailable | Exception or infrastructure error handled via retry/circuit breaker | Must not declare business success without confirmation |
| Programming error, misconfiguration, or unknown state | Throw exception to caller and log incident | The model cannot fix internal bugs by guessing an answer |

If an operation is rejected by business rules, a `REJECTED` DTO is often more helpful than a technical exception. If an operation fails because the system cannot determine the outcome, report an error and ensure the caller knows the status is incomplete. Never turn a technical error into `SUCCESS` just so the model has something to reply with.

## How Does `ToolExecutionExceptionProcessor` Handle Errors?

When a tool method throws an exception, Spring AI wraps the error in a `ToolExecutionException` and passes it to `ToolExecutionExceptionProcessor`. The processor has two choices:

- Return an error message string so Spring AI adds it to history as a tool result. The model can read the message, explain it, or choose a next step if policy permits.
- Throw the exception up to the caller so the application layer handles it, such as returning an HTTP error, logging an incident, or routing through centralized error handling.

Spring AI 2.1.0 configures `DefaultToolExecutionExceptionProcessor` by default as follows:

- Messages from `RuntimeException` are sent back to the model.
- Checked exceptions and `Error` are rethrown to the caller.
- The `spring.ai.tools.throw-exception-on-error` property defaults to `false`. Set `true` to throw all tool errors to the caller instead of sending errors back to the model.

Example fail-fast configuration:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

Or declare the default processor in always-throw mode:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

When using the default configuration, remember that a `RuntimeException`'s message may enter model context. Therefore, business exceptions must never include SQL, stack traces, table names, tokens, API keys, credentials, internal paths, or other users' data.

## Writing a Custom Processor Based on Error Classification

A practical policy may allow the model to receive certain sanitized business errors, while propagating authorization and system errors to the caller. Example:

```java
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.client.ClientAuthorizationException;

@Configuration(proxyBeanMethods = false)
public class ToolErrorConfiguration {

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
        return exception -> {
            Throwable cause = exception.getCause() != null
                    ? exception.getCause()
                    : exception;

            if (cause instanceof ProductNotFoundException) {
                return """
                        {"error":{"code":"PRODUCT_NOT_FOUND",
                         "message":"Product not found for the provided code."}}
                        """;
            }

            if (cause instanceof AccessDeniedException
                    || cause instanceof ClientAuthorizationException) {
                throw exception;
            }

            // Unclassified errors must be handled at the application layer.
            throw exception;
        };
    }
}
```

`ProductNotFoundException` is the example's domain exception. The processor only sends a standardized error code and message back to the model. Authorization errors and unknown errors are thrown to the caller. Spring AI specifically notes that the auto-configured default processor rethrows `ClientAuthorizationException` so OAuth2 flows can handle it; if replacing the default processor, preserve this behavior when the application uses OAuth2.

Avoid writing a processor like `catch (Exception) { return exception.getMessage(); }`. That pattern can leak database errors, network errors, credentials, or internal messages to the model, while turning unrecoverable failures into a continuing conversation loop. Explicitly classify which errors are safe for the model to read and which must halt at the application layer.

## Custom `ToolCallback` Implementations Must Wrap Errors Properly

If implementing `ToolCallback` yourself, `ToolCallingManager` expects execution errors to be thrown as `ToolExecutionException`. This ensures errors pass through the same `ToolExecutionExceptionProcessor` mechanism as Spring AI-provided callbacks.

Illustrative example:

```java
public final class RemoteCatalogTool implements ToolCallback {

    @Override
    public String call(String toolInput) {
        try {
            CatalogResult result = remoteCatalogClient.search(toolInput);
            return objectMapper.writeValueAsString(result);
        }
        catch (Exception ex) {
            throw new ToolExecutionException(getToolDefinition(), ex);
        }
    }

    // getToolDefinition() and objectMapper are supplied by the callback configuration.
}
```

This snippet is an illustrative skeleton; a complete implementation needs to provide `ToolDefinition`, converter/serializer, and `ToolContext` propagation if the tool requires context. Do not throw arbitrary exceptions out of a callback expecting the framework to classify them the same way as built-in callbacks.

## Handling Errors Without Creating Dangerous Loops

When the processor sends an error back to the model, the model may try calling another tool or retrying the failed tool. That helps when the error can be fixed with new parameters, but is dangerous for write operations or infrastructure failures.

Apply the following principles:

1. **Return only actionable errors.** Examples: a product code does not exist or a required field is missing. Messages must be concise, stable, and free of internal data.
2. **Never send authorization errors as a hint to keep trying.** Halt the denied action and let the application layer handle permissions.
3. **Never let the model retry indefinitely.** Bound tool call counts; for transient network errors, retry with controlled backoff at the service or client layer.
4. **Protect write operations with idempotency.** A timeout does not prove a transaction did not happen. Before retrying, require an idempotency key or check business state.
5. **Keep uncertain state explicit.** If it is unknown whether a transaction completed, return `UNKNOWN`/`PENDING` per the business contract and require a lookup before resubmitting the operation.
6. **Separate technical errors from business outcomes.** Never turn database, parsing, or programming errors into a success DTO.

## Observability and Logging

Spring AI emits Micrometer observations for tool calls under the name `spring.ai.tool`. Observations can record the tool name, definition metadata, execution duration, and tracing context when a tracer is present. Argument and result contents can be included in span attributes when the corresponding configuration is enabled, but are disabled by default for sensitivity reasons.

In development environments, you can enable debug logging:

```yaml
logging:
  level:
    org.springframework.ai: DEBUG
```

In production, consider recording:

- Tool name and request correlation ID.
- Execution duration, success/failure outcome, and classified error category.
- Whether the converter completed or hit a serialization error.
- Whether the processor returned an error message to the model or threw to the caller.
- Retry count, idempotency status, and final business outcome.

Do not log full prompts, API keys, tokens, personal data, or sensitive tool results without a clear need and proper retention policy. For investigations, prefer correlation IDs, error codes, and sanitized traces.

## Testing Converters and Exception Processors

Test both mechanisms separately before testing the full tool calling loop.

| Test Group | Case to Verify |
|---|---|
| Converter with DTO | JSON has all required fields, right data types, and no internal fields |
| Converter with null | Null results have a consistent representation per contract |
| Converter with `void` | Result matches the `Done` convention if using the default converter or custom converter handles it |
| Converter with special types | `RenderedImage` or specialized types still work if supported by the application |
| Serialization failure | Converter does not return malformed JSON or fake success; error propagates to handling layer |
| Domain exception | Processor only sends allowed safe error codes/messages |
| Access denied | Processor throws error to caller without revealing resources |
| Unexpected exception | System errors are thrown to caller without sending stack traces to the model |
| `returnDirect` | Final result reaches the caller layer without an unnecessary model round-trip |
| Multiple tool calls | `returnDirect` only takes effect when every tool in the turn enables the flag |

Example test for a custom converter:

```java
@Test
void convertsProductResultToJson() throws Exception {
    ProductLookupResult result = new ProductLookupResult(
            "FOUND",
            new ProductSummary("SKU-2048", "Mechanical keyboard", 12,
                    "VND", new BigDecimal("1250000")),
            "Product found.");

    String json = converter.convert(result, ProductLookupResult.class);

    JsonNode node = objectMapper.readTree(json);
    assertThat(node.path("status").asText()).isEqualTo("FOUND");
    assertThat(node.path("product").path("availableQuantity").asInt()).isEqualTo(12);
}
```

This test example shows that tests should verify JSON structure and meaningful values rather than merely checking for a non-empty string. For exception processors, construct a `ToolExecutionException` with the appropriate cause and assert on the returned message or rethrown exception. Also include integration tests with `ChatClient` to verify that tool results actually enter the loop and the model handles errors according to policy.

## Workflow for Choosing Converters and Error Policies

You can make decisions in the following sequence:

1. **Determine whether the tool result is data or text.** If data is structured, prefer DTOs/records and the default Jackson converter.
2. **Inspect payload size.** If the result is too large or has unneeded fields, slim down the DTO first; only write a custom converter when real formatting requirements remain.
3. **Choose the result path.** If the model needs to read and interpret it, keep `returnDirect = false`; if the result is already the final answer, consider `returnDirect = true`.
4. **Classify errors.** Identify which business errors may go to the model, and which authorization and system errors must be thrown to the caller.
5. **Select the processor.** Keep the default when runtime exception messages are already safe; use `spring.ai.tools.throw-exception-on-error=true` or a custom processor when fail-fast or specific classification policies are needed.
6. **Test and observe.** Verify JSON, serialization failures, permissions, retries, idempotency, `returnDirect`, and tool call traces.

## Conclusion

`ToolCallResultConverter` determines which string represents a Java return value sent back to the model; `ToolExecutionExceptionProcessor` decides whether tool errors are sent as messages or thrown to the caller. Spring AI 2.1.0 defaults to Jackson for results and sends `RuntimeException` messages back to the model, while checked exceptions and `Error` are rethrown. Prefer small DTOs, stable structures, sanitized error messages, keeping authorization and system errors at the application layer, and using `returnDirect` when the result is already the final output. Test the converter, processor, and full tool calling loop separately to guarantee accurate results and prevent errors from leaking internal information.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — `@Tool.resultConverter`, result conversion, `returnDirect`, exception handling, and tool call limits.
- [Spring AI 2.1.0 — Tool Specification Reference](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html) — `ToolCallback`, `ToolCallResultConverter`, `ToolExecutionExceptionProcessor`, and result passing.
- [Spring AI 2.1.x — MethodToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.html) — execution methods and callback builder.
- [Spring AI 2.1.x — ToolCallResultConverter API](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html) — `convert(Object, Type)` signature.
- [Spring AI 2.1.x — ToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html) — contract for converting error messages or throwing exceptions to the caller.
