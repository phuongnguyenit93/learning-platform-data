# Limitations on Optional, Async, and Reactive Types in Method-Based Tools

When declaring a tool with `@Tool`, the data types in the method signature are not merely a Java implementation detail. Spring AI must convert parameters into a JSON Schema so the model knows what data to send, then serialize the execution result into a string to send back to the model. Therefore, both input and output types must be expressible as a structured, synchronously convertible data contract.

In Spring AI 2.1.0, `MethodToolCallback` does not automatically unwrap `Optional`, does not wait for `Future`/`CompletableFuture`, and does not subscribe to or collect `Flow`, `Mono`, or `Flux`. These types are not supported as parameters or return types of method-based tools. A method can compile cleanly in Java and still fail to produce the expected tool schema or result when Spring AI registers and executes it.

This lesson examines the type boundaries of method-based tools, how to represent optional parameters and not-found results, how to integrate asynchronous tasks without returning publishers directly to the model, and tests to catch incompatible signatures before deployment.

## Method-Based Tools Require a Synchronous Data Contract

With `@Tool` declarations, Spring AI constructs a `MethodToolCallback` from the Java method. This callback holds the tool definition—name, description, and input schema; when the model requests a call, the callback converts JSON arguments into Java parameters, invokes the method, and converts the return value into a string.

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant M as Model
    participant S as Spring AI / MethodToolCallback
    participant T as "@Tool Method"
    participant B as Business Service
    U->>A: Lookup request
    A->>M: Prompt + tool definition and JSON Schema
    M-->>A: Tool call with JSON arguments
    A->>S: Dispatch request to matching callback
    S->>S: Convert JSON to Java parameters
    S->>T: Invoke method synchronously
    T->>B: Call business service
    B-->>T: Domain value
    T-->>S: Return value
    S->>S: Convert result to String/JSON
    S-->>A: Tool result
    A->>M: Send tool result
    M-->>A: Final answer
    A-->>U: Response
```

`ToolCallback` exposes the synchronous execution method `String call(String toolInput)` plus an overload accepting `ToolContext`. Spring AI provides `MethodToolCallback` and `FunctionToolCallback` to implement this contract. For method-based tools, parameters must yield a schema the model understands, and results must be convertible into data returned to the model.

This explains why a signature returning `CompletableFuture<Order>` or `Mono<Order>` does not cause Spring AI to await the outcome. A callback does not turn into an asynchronous API simply because a Java method returns a reactive or future type.

## Unsupported Types in Method-Based Tools

According to Spring AI 2.1.0 documentation, the following types are unsupported as parameters or return types of `MethodToolCallback`:

| Type | Issue | Appropriate Design |
|---|---|---|
| `Optional<T>` | Spring AI does not unwrap `Optional` automatically and does not treat it as a nullable schema type | Use `@ToolParam(required = false)` or `@Nullable` for parameters; return a concrete DTO/value instead of `Optional<T>` |
| `Future<T>`, `CompletableFuture<T>` | The callback does not wait for the future to complete to extract `T` | Expose a synchronous method returning the actual value, or model long-running work as a job with a job ID |
| `Flow.Publisher<T>`, `Mono<T>`, `Flux<T>` | Spring AI does not subscribe to, await, or collect publishers | Return a completed value/DTO; use a dedicated async integration if the architecture truly requires async |
| `Function`, `Supplier`, `Consumer` | `MethodToolCallbackProvider` ignores `@Tool` methods returning functional types and logs a warning | If you want to expose a function/lambda/method reference, use `FunctionToolCallback` per its contract |

These types either lack a suitable JSON Schema representation or are not result values that can be serialized directly for the model. Changing a Java return type without adjusting the tool contract leads to registration failures, conversion errors, or meaningless results.

Note: `FunctionToolCallback` is a different tool-definition mechanism from `MethodToolCallback`. It suits `Function`, `Supplier`, `Consumer`, or method references with supported input/output types. Switching to function-based tools does not automatically unwrap `CompletableFuture`, `Mono`, or `Flux`. Check the specific limitations of function-based tools before choosing that approach.

## Replacing `Optional` Parameters with Schema Optional Parameters

`Optional<T>` is commonly used in Java services to represent potentially absent data. At the tool boundary, however, the model needs to see a JSON property with a concrete type and know whether that property is required.

Unsuitable example:

```java
@Tool(description = "Search products by category")
public List<ProductSummary> searchProducts(
        String keyword,
        Optional<String> category) {
    // Do not use Optional as a parameter of a method-based tool.
    return productService.search(keyword, category);
}
```

Use regular data types and mark the property as optional:

```java
@Tool(description = "Search products by keyword and optional category")
public List<ProductSummary> searchProducts(
        @ToolParam(description = "Search keyword") String keyword,
        @ToolParam(
                description = "Category code to filter by; omit to search across all categories",
                required = false) String category) {

    if (keyword == null || keyword.isBlank()) {
        throw new IllegalArgumentException("Search keyword must not be blank.");
    }

    String normalizedCategory = (category == null || category.isBlank())
            ? null
            : category.trim();

    return productService.search(keyword.trim(), normalizedCategory);
}
```

In the schema, `keyword` is a required property while `category` may be omitted. When the model omits `category`, the method receives `null` and the application applies its default behavior. You can use `@Nullable` instead of `@ToolParam(required = false)` if you want to express nullability via annotation. Do not use primitives such as `int` for optional parameters that may be absent; use wrappers such as `Integer` so `null` can be represented.

Do not mark every parameter as optional just to avoid schema errors. If omitting a parameter makes the operation unsafe to perform, keep it required or ask the user to provide it. The schema reflects the input contract; server-side checks must still verify format, bounds, and business rules.

## Replacing `Optional` Results with Meaningful DTOs

A service may return `Optional<Customer>` during a lookup:

```java
Optional<Customer> findCustomer(String customerId);
```

Do not expose `Optional<Customer>` directly in the `@Tool` signature. Unwrap it inside the tool method and return a DTO with an explicit status:

```java
public record CustomerSummary(String id, String displayName) {
}

public record CustomerLookupResult(
        boolean found,
        CustomerSummary customer,
        String message) {
}
```

```java
@Component
public class CustomerTools {

    private final CustomerService customerService;

    public CustomerTools(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Tool(description = "Look up a customer by customer ID")
    public CustomerLookupResult lookupCustomer(
            @ToolParam(description = "Customer ID") String customerId) {

        return customerService.findCustomer(customerId)
                .map(customer -> new CustomerLookupResult(
                        true,
                        new CustomerSummary(customer.id(), customer.displayName()),
                        "Customer found."))
                .orElseGet(() -> new CustomerLookupResult(
                        false,
                        null,
                        "No customer found for the provided ID."));
    }
}
```

`Optional` remains useful inside the business layer. Simply convert it into a concrete result at the tool boundary. The DTO communicates found vs. not-found states unambiguously to the model instead of forcing the model to interpret a Java wrapper or a `null` response.

The return value is converted to a string by `ToolCallResultConverter`; the default converter uses Jackson for serialization. Therefore, use DTOs with stable structures, minimal fields, and simple types. Avoid returning JPA entities, objects with lazy relationships, or unnecessary internal data.

## Do Not Return `Future` or `CompletableFuture` Directly

A service method may execute work asynchronously:

```java
CompletableFuture<Report> generateReportAsync(String reportId);
```

The following signature is unsuitable for a method-based tool:

```java
@Tool(description = "Generate report")
public CompletableFuture<Report> generateReport(String reportId) {
    return reportService.generateReportAsync(reportId);
}
```

Spring AI does not call `get()`, `join()`, or wait for the future to complete. If you need a synchronous tool returning the generated report, place a synchronous facade with an explicit timeout and error policy in the application layer. Waiting for the result must happen on a thread where blocking is allowed, with proper timeouts, concurrency limits, and cancellation support. Never call `.join()` casually on request threads or event-loop threads.

For long-running work, do not hold a tool call open just waiting on a future. Switch to a job pattern:

1. The tool accepts the request and calls the service to enqueue the job.
2. The service returns a job ID and `ACCEPTED` status as soon as enqueueing succeeds.
3. A background worker executes the work and updates job status.
4. Another synchronous tool checks status or retrieves results by job ID.

Example:

```java
public record ReportAccepted(String jobId, String status) {
}

public record ReportStatus(String jobId, String status, String downloadReference) {
}
```

```java
@Component
public class ReportTools {

    private final ReportJobService reportJobService;

    public ReportTools(ReportJobService reportJobService) {
        this.reportJobService = reportJobService;
    }

    @Tool(description = "Submit a report generation request and return a job ID for tracking")
    public ReportAccepted startReport(
            @ToolParam(description = "Type of report to generate") String reportType) {
        String jobId = reportJobService.enqueue(reportType);
        return new ReportAccepted(jobId, "ACCEPTED");
    }

    @Tool(description = "Check report generation job status by job ID")
    public ReportStatus getReportStatus(
            @ToolParam(description = "Job ID returned when the request was submitted") String jobId) {
        return reportJobService.getStatus(jobId);
    }
}
```

The tool returns a serializable value immediately while the long-running work executes in the background. For operations that may be retried, the service must check permissions, use an idempotency key or request ID, and avoid spawning duplicate jobs. If the model keeps polling status, cap polling attempts and wait time within the request budget; for very long jobs, end the conversation turn and let the user follow up later.

## Do Not Return `Mono`, `Flux`, or `Flow` Directly

In reactive applications, services may return `Mono<Customer>` or `Flux<Order>`. Publisher types describe an asynchronous data stream rather than materialized data. Method-based tools do not subscribe to or collect these publishers automatically.

Unsuitable example:

```java
@Tool(description = "Get order details")
public Mono<OrderSummary> getOrder(String orderId) {
    return orderService.findOrder(orderId);
}
```

Or:

```java
@Tool(description = "List orders")
public Flux<OrderSummary> listOrders(String customerId) {
    return orderService.findOrders(customerId);
}
```

Changing `Flux<T>` to `Mono<List<T>>` still does not make a method-based tool understand publishers. You must actually collect results at an appropriate boundary and return `List<T>` or a synchronous DTO. If item count limits are required, apply them in the query/service before constructing the response sent to the model.

Do not call `.block()` inside every `@Tool` method as a quick fix. `.block()` defeats non-blocking execution and can throw errors or stall the Reactor event loop if the tool runs on that thread. Only use a blocking bridge when you know the execution context permits blocking, with strict timeouts and load bounds. For WebFlux or high-throughput systems, consider separating async operations from method-based tools or using an async integration with its own contract.

## `ChatClient` Streaming Does Not Make Method-Based Tools Reactive

Spring AI supports both `.call()` and `.stream()` on `ChatClient`. Streaming mode emits chunks of the model's response and may emit deltas of tool names or arguments when supported by the provider. However, this does not change the contract of method-based tools:

- `ToolCallback.call(...)` remains a synchronous call returning a `String`.
- `ToolCallingAdvisor` still manages the tool-calling loop and executes only complete tool calls.
- Partial `ToolCallPart` chunks in the stream are just fragments; they are not complete tool invocation requests and are not executed individually.
- Receiving streamed tokens or tool-call progress in the UI does not mean a `@Tool` method can return `Mono` or `Flux`.

If you need progress updates, emit separate progress events from the service/job or extend the loop/advisor via Spring AI extension points. Do not confuse streamed JSON arguments with a reactive return type on the tool method.

## When to Use `FunctionToolCallback` or Other Async Integrations

Spring AI offers three ways to define tools: `@Tool` methods, `MethodToolCallback`, and `FunctionToolCallback`. Choose according to the contract you want to publish:

| Definition Approach | When to Use | Type Considerations |
|---|---|---|
| `@Tool` / `MethodToolCallback` | You have a synchronous Java method and want Spring AI to generate schemas from parameters | Do not use `Optional`, `Future`, `CompletableFuture`, `Flow`, `Mono`, `Flux`, or functional types as parameters/returns |
| `FunctionToolCallback` | You want to expose a lambda, `Function`, `Supplier`, `Consumer`, or method reference | Use serializable input and output types; do not assume futures/publishers are unwrapped automatically |
| MCP async integration | You want to expose tools over Model Context Protocol with a dedicated async adapter | This uses MCP async server/client contracts and configuration, not automatic `@Tool` method support |

When using an MCP async server, follow the corresponding MCP server documentation on `@McpTool`, `ASYNC` mode, and accepted return types. Do not mechanically swap `@Tool` for `@McpTool`: the two adapters have different goals, lifecycles, and configurations. Even in MCP, a tool call must still return a protocol-compliant result; multi-item streams must follow the server's specific rules.

## Testing Tool Signatures and Results

Do not wait until a live model invokes a tool to discover an incompatible signature. Verify early in unit or integration tests:

| Case | What to Verify |
|---|---|
| Optional parameter | Schema marks the property non-required; when omitted, the method receives `null` and applies a valid default |
| Required parameter | Schema keeps the property in the `required` list; server still validates the value |
| Service returns `Optional<T>` | Tool unwraps inside the method and returns a DTO with an explicit status |
| Method returns `Optional`, `Future`, `CompletableFuture`, `Mono`, `Flux`, or `Flow` | Do not register that signature as a method-based tool; configuration/registration tests catch it early |
| Method returns supported DTO/collection | Converter serializes the result cleanly without leaking internal fields |
| Asynchronous job | Tool returns job ID; status transitions from `ACCEPTED` to terminal state; polling is bounded |
| Timeout or cancellation error | Errors translate into safe messages; jobs or requests never run unbounded |
| ChatClient streaming | Tool executes only after receiving a complete tool call; never executes from argument deltas |

You can inspect schemas via the `ToolDefinition` produced from a callback:

```java
ToolCallback callback = ToolCallbacks.from(new ProductTools(productService))[0];
String schema = callback.getToolDefinition().inputSchema();

assertThat(schema).contains("category");
// Also inspect the required list to confirm category is optional.
```

The snippet above illustrates schema checking; in real tests, parse the JSON string into a JSON tree and assert the structure of `properties` and `required` rather than relying on substring matching. That avoids fragility from property ordering or JSON formatting.

For results, test both found and not-found cases. For asynchronous jobs, verify job ownership before returning status or download references. Never let the model guess another user's `jobId` and query data solely from that string.

## Checklist Before Publishing a Method-Based Tool

1. Do all parameters use simple types or DTOs supported by JSON Schema?
2. Do optional parameters use `@ToolParam(required = false)` or `@Nullable` instead of `Optional`?
3. Does the method return a concrete value rather than `Optional`, `Future`, `CompletableFuture`, `Flow`, `Mono`, or `Flux`?
4. If the service returns `Optional`, is it unwrapped inside the tool method and mapped to a DTO with an explicit status?
5. For long-running work, are you using a job ID or a dedicated async architecture instead of holding the tool call open?
6. Have you avoided `.block()` on Reactor event loops and enforced timeouts/concurrency bounds wherever blocking bridges are unavoidable?
7. Is the result mapped to a minimal, serializable DTO free of sensitive data?
8. Have you tested schemas, empty results, errors, timeouts, job status, and streaming?

## Conclusion

Method-based tools in Spring AI require a signature that converts into JSON Schema and a return value that serializes synchronously. `Optional`, `Future`, `CompletableFuture`, `Flow`, `Mono`, and `Flux` are not automatically unwrapped; use nullable/optional parameters in the schema and return concrete DTOs. For long-running tasks, return a job ID for tracking; for truly reactive requirements, pick an async integration with its own contract or coordinate waiting in the application orchestration layer. `ChatClient.stream()` supports streaming conversational responses, but it does not change the synchronous signature of `ToolCallback`.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — tool definition approaches, `MethodToolCallback`, `Optional`/async/reactive limitations, `ToolCallback`, and streaming.
- [Spring AI 2.1.0 — Tool Specification Reference](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html) — input schemas, tool results, `ToolCallResultConverter`, and exception processing.
- [Spring AI 2.1.0 — MCP Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html) — dedicated contracts of MCP sync/async servers and reactive return types.
