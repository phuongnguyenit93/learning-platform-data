# Customizing ToolCallResultConverter

After a tool executes, Spring AI needs to convert the Java value returned by the method or function into a string to send onward in the tool response. `ToolCallResultConverter` is the extension point for this conversion step. You can use the default converter to serialize the result to JSON with Jackson, or write a custom converter to produce a concise payload, standardize statuses, and expose only the fields the model needs.

A converter affects the result content that the model receives. It does not change the input JSON Schema, execute the tool, or decide whether the user is authorized to invoke the tool. The callback and service remain responsible for validating arguments, enforcing permissions, and executing business logic.

## Where do tool results pass through the converter?

In the tool calling flow, the model sends the tool name and arguments. Spring AI looks up the `ToolCallback`, executes the method or function, receives the return value, and converts that value into a string. This string is packaged into a tool response for the model to use on the next turn, unless the tool is configured with `returnDirect`.

```mermaid
sequenceDiagram
    actor User as User
    participant Model as Model
    participant Manager as ToolCallingManager
    participant Callback as MethodToolCallback / FunctionToolCallback
    participant Service as Business Service
    participant Converter as ToolCallResultConverter

    User->>Model: Lookup request
    Model-->>Manager: Tool call + JSON arguments
    Manager->>Callback: Execute callback
    Callback->>Service: Invoke method/function
    Service-->>Callback: Java result value
    Callback->>Converter: convert(result, returnType)
    Converter-->>Callback: String
    Callback-->>Manager: Tool result as String
    Manager-->>Model: Tool response
    Model-->>User: Final answer
```

`ToolCallResultConverter` is used by Spring AI for both method-based tools and function-based tools. The default converter is `DefaultToolCallResultConverter`; ordinary results are serialized to JSON using Jackson. If a method/function returns a large object or one containing many internal fields, default JSON can inject too much data into the model's context. A custom converter helps shape a more appropriate result contract.

## The ToolCallResultConverter contract

The interface lives in the `org.springframework.ai.tool.execution` package and has one method:

```java
package org.springframework.ai.tool.execution;

import java.lang.reflect.Type;

@FunctionalInterface
public interface ToolCallResultConverter {

    String convert(Object result, Type returnType);
}
```

The two parameters have distinct meanings:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `result` | The actual value returned by the tool method/function | May be `null`; define how to represent empty or not-found results. |
| `returnType` | The declared Java type for the return value | Can be useful when handling generic types; do not assume it is always present. |

The method must always return a `String`. This string is the content Spring AI places in the tool response. A converter may return JSON, structured text, or another format that the model/provider can handle, though JSON is usually easier to test and more stable.

`returnType` is the Java type of the tool result, not the JSON Schema of the arguments. The input schema is generated from the method/function parameters; the converter runs only after the tool has executed.

## When should you write a custom converter?

The default converter is usually suitable if the tool returns a small DTO, has no sensitive data, and already has a clear JSON structure. A custom converter is useful when you need to:

- **Reduce result size:** keep only the few fields the model needs to answer or decide the next step.
- **Filter internal data:** strip access tokens, credentials, internal notes, personal data, or persistence fields that should not enter the prompt.
- **Standardize statuses:** uniformly represent `found`, `not_found`, `partial`, `error`, or `hasMore`.
- **Preserve legacy contracts:** adapt a service DTO to a structure the prompt and model are already designed to read.
- **Format specialized results:** generate a summary for long lists, structure paginated results, or simplify formatting for a particular data type.
- **Control empty values:** distinguish not finding data from a valid but empty result.

You do not need to create a converter just to rename one or two simple fields if the service can return an appropriate result DTO directly. Keep business logic in the service and use the converter for presenting data to the model.

## Default results with Jackson

With the default configuration, Spring AI uses `DefaultToolCallResultConverter` to serialize the return value to JSON. For example, a tool returns:

```java
public record CustomerSummary(
        String customerId,
        String displayName,
        String membershipLevel) {
}
```

The result sent to the model has a JSON shape matching the record's properties. This is simple, but if the returned object is a large entity, the model may receive many unnecessary fields. Just because an object is serializable does not mean all of its properties are appropriate to send to the model.

Prefer dedicated tool-result DTOs or a converter with an allowlist of fields. Avoid returning JPA entities, objects with lazy relationships, or objects carrying internal system information directly.

## Writing a converter for compact and safe payloads

The following example illustrates an order search tool. The service's internal result includes operational notes, whereas the model only needs order ID, status, and total amount. The converter constructs a new payload and includes only allowed fields in the JSON.

```java
import java.lang.reflect.Type;
import java.util.List;

import org.springframework.ai.tool.execution.DefaultToolCallResultConverter;
import org.springframework.ai.tool.execution.ToolCallResultConverter;

public final class OrderSearchResultConverter implements ToolCallResultConverter {

    private final ToolCallResultConverter jackson = new DefaultToolCallResultConverter();

    @Override
    public String convert(Object result, Type returnType) {
        if (result == null) {
            return this.jackson.convert(
                    new ToolStatus("not_found", "No matching orders found"),
                    ToolStatus.class);
        }

        if (result instanceof OrderSearchResult searchResult) {
            List<OrderForModel> visibleOrders = searchResult.items().stream()
                    .map(order -> new OrderForModel(
                            order.orderId(),
                            order.status(),
                            order.total(),
                            order.currency()))
                    .toList();

            OrderSearchPayload payload = new OrderSearchPayload(
                    "ok",
                    visibleOrders.size(),
                    searchResult.hasMore(),
                    visibleOrders);

            return this.jackson.convert(payload, OrderSearchPayload.class);
        }

        // For other result types, keep the default serialization behavior.
        return this.jackson.convert(result, returnType);
    }

    public record ToolStatus(String status, String message) {}

    public record OrderForModel(
            String orderId,
            String status,
            java.math.BigDecimal total,
            String currency) {}

    public record OrderSearchPayload(
            String status,
            int count,
            boolean hasMore,
            List<OrderForModel> orders) {}
}
```

`OrderSearchResult` and `OrderRecord` in the example are application-defined DTOs. `OrderRecord` may contain other fields such as `internalNote`, `customerEmail`, or `fraudReviewComment`; the converter does not copy those fields into `OrderForModel`, so they do not appear in the string sent to the model.

The converter uses `DefaultToolCallResultConverter` as its JSON serializer to reuse Spring AI's Jackson behavior. The standardized branch passes the new payload type; the fallback branch forwards the received `returnType`. If the application needs custom Jackson modules, naming strategies, or serialization configuration, inject an `ObjectMapper` into the converter and use it in a programmatically registered implementation.

The illustrative input types for the converter can be defined as follows:

```java
public record OrderSearchResult(List<OrderRecord> items, boolean hasMore) {}

public record OrderRecord(
        String orderId,
        String status,
        java.math.BigDecimal total,
        String currency,
        String internalNote) {}
```

### Defining clear result statuses

Do not force the model to guess the meaning of an empty string or JSON `null`. A result contract should have an explicit status:

```json
{
  "status": "ok",
  "count": 2,
  "hasMore": true,
  "orders": [
    {
      "orderId": "ORD-1001",
      "status": "PROCESSING",
      "total": 1250000,
      "currency": "VND"
    },
    {
      "orderId": "ORD-1002",
      "status": "SHIPPED",
      "total": 890000,
      "currency": "VND"
    }
  ]
}
```

When no data is found, you can return:

```json
{
  "status": "not_found",
  "message": "No matching orders found"
}
```

Statuses should have stable meanings and be documented in `@Tool(description = ...)` or tool documentation. For example, `hasMore: true` indicates that more pages follow; the model can decide whether it needs to call a pagination tool next.

## Attaching a converter to a method with @Tool

With annotation-based declarations, use the `resultConverter` attribute of `@Tool`:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
            name = "orders_search",
            description = "Search orders by status and return order ID, status, and total amount",
            resultConverter = OrderSearchResultConverter.class)
    public OrderSearchResult searchOrders(
            @ToolParam(description = "Status to filter by; omit to search all statuses", required = false)
            String status) {
        return this.orderService.search(status);
    }
}
```

Spring AI uses the class declared in `resultConverter` to instantiate a converter for the tool method. Because the annotation stores a `Class`, the converter must be a concrete class instantiable via a no-argument constructor. If the converter needs dependencies such as a Spring-configured `ObjectMapper`, use programmatic registration to pass the injected instance rather than trying to resolve beans from an annotation.

## Attaching a converter to FunctionToolCallback

For functions, method references, or lambdas, pass the converter instance via `.toolCallResultConverter(...)` on the builder:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.execution.ToolCallResultConverter;
import org.springframework.ai.tool.function.FunctionToolCallback;

ToolCallResultConverter converter = new OrderSearchResultConverter();

ToolCallback ordersSearch = FunctionToolCallback
        .builder("orders_search", orderService::search)
        .description("Search orders by status")
        .inputType(OrderSearchRequest.class)
        .toolCallResultConverter(converter)
        .build();
```

In the example, `orderService.search(OrderSearchRequest)` returns `OrderSearchResult`. `FunctionToolCallback` invokes the function, receives the result object, and uses the registered converter to produce the string. `inputType(...)` only describes the input type and schema; it is unrelated to result serialization.

If the function accepts `ToolContext` via `BiFunction<I, ToolContext, O>`, the converter still processes the returned `O` value. Context is not automatically included in the result; only fields returned by the function are processed by the converter.

## Attaching a converter to MethodToolCallback

When creating a method callback with the builder, pass the converter instance via `.toolCallResultConverter(...)`:

```java
import java.lang.reflect.Method;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.method.MethodToolCallback;
import org.springframework.ai.tool.support.ToolDefinitions;
import org.springframework.util.ReflectionUtils;

Method method = ReflectionUtils.findMethod(
        OrderTools.class, "searchOrders", String.class);

ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(ToolDefinitions.builder(method)
                .name("orders_search")
                .description("Search orders by status")
                .build())
        .toolMethod(method)
        .toolObject(orderTools)
        .toolCallResultConverter(converter)
        .build();
```

`toolMethod` is the method to invoke; `toolObject` is the instance holding the method if it is non-static. The builder accepts a converter instance, so you can use a converter configured with application dependencies. Verify that the located method is non-`null` before building the callback in production initialization code.

In this example, `converter` is the instance created in the FunctionToolCallback section; `orderTools` is the bean containing `searchOrders`. If the converter is created by Spring, inject the instance into the callback configuration instead of calling `new` directly.

## If you implement ToolCallback yourself

`ToolCallback.call(...)` already returns `String`, so a custom callback implementation must decide how to turn its result object into a string. Spring AI cannot automatically apply a converter to an object that the callback has already converted into a `String`:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.execution.ToolCallResultConverter;

public final class RemoteCatalogCallback implements ToolCallback {

    private final ToolCallResultConverter resultConverter;
    private final RemoteCatalogService remoteCatalogService;

    // getToolDefinition() and getToolMetadata() are implemented per the tool contract.

    @Override
    public String call(String toolInput) {
        CatalogResult result = this.remoteCatalogService.search(toolInput);
        return this.resultConverter.convert(result, CatalogResult.class);
    }
}
```

This snippet illustrates only the execution part; a complete callback must also implement `getToolDefinition()`, `getToolMetadata()`, and the overload accepting `ToolContext` if needed. Once the callback has serialized JSON or produced text itself, there is no need to run another external converter on top.

## ToolCallResultConverter and returnDirect are two different settings

These two settings are often confused because both relate to tool results:

| Setting | Question it answers | Effect |
| --- | --- | --- |
| `ToolCallResultConverter` | What string represents the result object? | Chooses the content and format of the tool result. |
| `returnDirect` | Where does the result string go after the tool runs? | Decides whether to return directly to the caller or send back to the model to continue the conversation. |

By default, the tool result is sent back to the model for it to use when crafting the final answer. When `returnDirect = true`, the result is returned directly to the caller without further model interpretation. The converter remains responsible for producing the callback's result string; `returnDirect` does not replace the converter.

If a response requests multiple tool calls at once, Spring AI returns the results directly only when every tool called in that batch has `returnDirect = true`. Otherwise, the results are sent back to the model. Choose `returnDirect` based on conversation flow, not based on data filtering or serialization needs.

## ToolCallResultConverter does not replace exception handling

The converter handles return values when the tool executes successfully. If the method/function throws an exception, Spring AI's error handling flow goes through `ToolExecutionException` and `ToolExecutionExceptionProcessor`, not the converter.

Therefore:

- Do not use a converter to catch all business errors and serialize stack traces.
- Do not turn access-denied errors into `ok` results or empty data.
- Standardize errors in the service or exception processor per application policy.
- Provide only safe error messages to the model; never leak SQL, internal endpoints, credentials, or stack traces.
- Distinguish a valid `not_found` from system failures such as timeouts or database unavailability.

If the business domain treats "not found" as a normal outcome, the service can return a DTO with `status = not_found`; the converter will serialize that DTO. If it is an execution failure, use appropriate exception handling.

## Implementation considerations for converters

A good converter keeps the result contract small, stable, and easy to understand:

1. **Return only necessary fields:** use an output DTO or field allowlist; never serialize large entities directly.
2. **Preserve data types:** money should have separate number and currency; timestamps should follow ISO-8601; statuses should use a stable value set.
3. **Handle null intentionally:** specify `not_found`, `empty`, or another status; never return ambiguous strings.
4. **Bound sizes:** search results should support pagination, item count limits, and `hasMore` when needed.
5. **Do not rely on the model to filter data:** the converter must strip sensitive fields before the string is sent to the provider.
6. **Keep output deterministic:** the same result type should have the same structure; avoid locale-dependent formatting or unstable map iteration order.
7. **Do not put prompts in the converter:** the converter only transforms results; do not turn it into a place for building prompts or executing business logic.
8. **Handle generic types:** when needed, use `returnType` to preserve declared type information; remember this parameter may be nullable.

Tool results become part of the context the model processes. Larger results consume more tokens and risk introducing unnecessary data into the conversation. Controlled conversion shrinks payloads and limits what the model can see.

## Testing the converter

Test the converter independently before integrating with a model. You do not need to call a real model to verify that an object is converted to the right JSON.

### Testing normal results and field filtering

```java
@Test
void convertsOrderSearchResultToModelSafeJson() throws Exception {
    var converter = new OrderSearchResultConverter();
    var result = new OrderSearchResult(
            List.of(new OrderRecord(
                    "ORD-1001",
                    "PROCESSING",
                    new BigDecimal("1250000"),
                    "VND",
                    "Internal note that must not be sent to the model")),
            true);

    String json = converter.convert(result, OrderSearchResult.class);
    JsonNode payload = new ObjectMapper().readTree(json);

    assertThat(payload.path("status").asText()).isEqualTo("ok");
    assertThat(payload.path("count").asInt()).isEqualTo(1);
    assertThat(payload.path("orders").get(0).path("orderId").asText())
            .isEqualTo("ORD-1001");
    assertThat(json).doesNotContain("Internal note");
}
```

### Testing null results

```java
@Test
void convertsNullToExplicitNotFoundPayload() throws Exception {
    var converter = new OrderSearchResultConverter();

    String json = converter.convert(null, OrderSearchResult.class);
    JsonNode payload = new ObjectMapper().readTree(json);

    assertThat(payload.path("status").asText()).isEqualTo("not_found");
    assertThat(payload.path("message").asText()).isNotBlank();
}
```

Additional cases to test:

- Empty list and `hasMore = false`.
- Multi-page results and large item counts.
- Optional fields with `null` values.
- Result types other than the converter's specialized type to confirm the fallback works.
- Null `returnType` or generic `returnType` when the converter inspects type metadata.
- Results containing sensitive fields to confirm they never appear in the string.
- Serialization errors reported clearly without silently returning malformed data.

### Integration testing through the tool callback

After unit tests, create a `FunctionToolCallback` or `MethodToolCallback` with the converter and invoke the callback with controlled JSON input. Verify the resulting `String` format. Then run integration tests through `ChatClient` with a mock model or test provider to confirm the model receives the right tool response and can use the payload fields.

Do not check only the final answer. Inspect the tool result string directly to confirm the converter filtered fields and normalized data properly before it entered the conversation.

## Common issues

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Converter is not invoked | Tool was constructed via another path or callback is using the default converter | Inspect the actual callback and where the converter is registered. |
| `@Tool` fails to instantiate converter | Class is not concrete, not accessible, or lacks a no-arg constructor | Use a concrete converter class with a public no-arg constructor. |
| Converter needs `ObjectMapper` but has no bean | Annotation only accepts a converter class, not a Spring-managed instance | Use `FunctionToolCallback.Builder` or `MethodToolCallback.Builder` and pass the injected converter instance. |
| Model misunderstands the result | Payload is overly complex, field names are unclear, or JSON is invalid | Standardize the DTO, use clear field names, and verify JSON output. |
| Result is too long | Serializing full entities or large collections | Create an output DTO, cap item counts, and support pagination. |
| Sensitive data sent to the model | Converter serializes all entity fields | Use a field allowlist and write tests asserting JSON contents. |
| Error message missing from converter | Tool threw an exception so it went through the exception processor | Configure `ToolExecutionExceptionProcessor` for errors; converters only handle return values. |
| `returnDirect` is set but result still goes through the model | Converter was confused with result routing policy, or batch has a non-returnDirect tool | Inspect metadata on every tool in the batch and configure `returnDirect` separately. |

## Adoption workflow

1. Identify the object the tool method/function currently returns and which fields the model actually needs.
2. Choose a compact result DTO or write a `ToolCallResultConverter` if custom transformation is needed.
3. Define status structures for success, empty, and not-found results.
4. Configure the converter via `@Tool(resultConverter = ...)` or the method/function callback builder.
5. If the converter needs Spring dependencies, create the instance in bean configuration and pass it to the builder.
6. Test JSON output, null values, generic types, sensitive data, and large payloads.
7. Test the callback first, then run integration tests with `ChatClient` and the model/provider.
8. Configure the exception processor separately for execution errors and `returnDirect` separately for result routing.

`ToolCallResultConverter` is the final boundary deciding the tool result content sent into the conversation. When conversion is done right, the model receives structured, right-sized, safe data to continue reasoning, while the application retains control over business logic, data, and access permissions.

## References

- [Spring AI 1.0.9 Reference — Tool Calling / Result Conversion](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.9 API — ToolCallResultConverter](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html)
- [Spring AI 1.0.9 API — DefaultToolCallResultConverter](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/execution/DefaultToolCallResultConverter.html)
- [Spring AI 1.0.9 API — @Tool](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/annotation/Tool.html)
- [Spring AI 1.0.9 API — FunctionToolCallback.Builder](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/function/FunctionToolCallback.Builder.html)
