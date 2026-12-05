# Flow of Sending Definitions, Receiving Call Requests, Executing, and Returning Results

Tool calling enables a model to propose an operation that the application can execute, such as looking up an order, fetching inventory data, or creating a support ticket. The model does not access the database directly or call internal APIs on its own. The application sends the model descriptions of the permitted tools, receives back a call request with a name and arguments, validates the request, executes business logic, and sends the result back to the model.

In Spring AI, this flow is standardized around `ToolDefinition`, `ToolCallback`, `ToolCallingManager`, and `ToolContext`. When using `ChatClient`, `ToolCallingAdvisor` can orchestrate the loop automatically. When calling `ChatModel` at a low level, the application orchestrates each turn itself.

After this lesson, you will be able to:

- Describe how data flows from the application to the model and back through a tool call.
- Distinguish tool definitions from tool execution code.
- Explain the roles of `@Tool`, `@ToolParam`, `ToolCallback`, `ToolCallingManager`, and `ToolContext`.
- Orchestrate multi-turn tool calls and handle results and errors.
- Place authorization checks and business rules at the proper execution boundaries.

## 1. Components involved in the tool-calling flow

| Component | Responsibility |
| --- | --- |
| `@Tool` | Marks a Java method that can be exposed as a tool. |
| `@ToolParam` | Describes a parameter, expected format, and whether the parameter is required. |
| `ToolDefinition` | Describes the name, purpose, and input JSON Schema visible to the model. |
| `ToolCallback` | Combines a tool definition with an application-supplied execution function. |
| `ToolCallingManager` | Finds the corresponding callback, invokes the tool, and builds conversation history containing the result. |
| `ToolContext` | Carries request-internal data to the execution function without including that data in the payload sent to the model. |
| `ToolCallingAdvisor` | Orchestrates the tool-calling loop within `ChatClient`'s advisor chain. |
| `ChatClient` / `ChatModel` | Sends prompts and tool definitions to the model provider, then receives responses. |

`ToolDefinition` is the contract the model uses to decide whether to call a tool and which arguments to supply. This contract has three key parts:

- **Name**: unique identifier within the set of tools sent in a single request, e.g., `get_order_status`.
- **Description**: states clearly what the tool does and when it should be used.
- **Input schema**: describes the JSON structure, data types, required fields, and optional fields.

`ToolCallback` is the execution side of the contract. The callback provides `ToolDefinition`, processing metadata, and a `call(...)` method to run application logic. Spring AI includes built-in callbacks such as `MethodToolCallback` and `FunctionToolCallback`; you can also implement `ToolCallback` yourself when integrating a custom tool source.

## 2. Full lifecycle of a tool call

The diagram below shows the path of a request. The class names at each step are the Spring AI components that typically handle that part; validation and business execution steps still belong to the application.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application / ChatClient
    participant M as Model
    participant TCM as ToolCallingManager
    participant T as ToolCallback / Business Service

    U->>A: Question or request
    A->>M: Prompt + ToolDefinition[]
    M-->>A: Response containing tool call (id, name, arguments)
    A->>TCM: Request tool call execution
    TCM->>T: Invoke callback with arguments and ToolContext
    T-->>TCM: Execution result
    TCM-->>A: ToolResponseMessage attached to tool call
    A->>M: Conversation history + tool result
    M-->>A: Final answer or next tool call
    A-->>U: Result for user
```

### Step 1: The application registers tool definitions

The application selects tools appropriate for the task and attaches them to the request. With `ChatClient`, you can pass objects containing `@Tool` methods or `ToolCallback` instances directly:

```java
String answer = chatClient.prompt()
        .user("What is the status of order DH-2026-0182?")
        .tools(orderTools)
        .call()
        .content();
```

`@Tool` lets you declare a tool right on a Java method. `@ToolParam` provides detailed descriptions for each parameter:

```java
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up the current status of an order the user is permitted to view"
    )
    public OrderStatusResult getOrderStatus(
            @ToolParam(description = "Order ID, for example DH-2026-0182") String orderCode) {
        return orderQueryService.findStatus(orderCode);
    }
}
```

Spring AI generates a JSON Schema from the method signature and related metadata. By default, parameters are considered required. Use `@ToolParam(required = false)` or `@Nullable` if a parameter may be absent. Descriptions should be specific about semantics, units, formats, and data constraints. For example, noting ISO-8601 dates or amounts in VND helps the model generate more consistent input.

If you need to create callbacks dynamically or decouple declaration entirely from business methods, you can use `FunctionToolCallback`:

```java
ToolCallback lookupOrder = FunctionToolCallback
        .builder("get_order_status", orderQueryService::findStatus)
        .description("Look up order status by order ID")
        .inputType(OrderLookupRequest.class)
        .build();
```

`inputType` is the input data type from which Spring AI builds the schema. With `MethodToolCallback`, the application can construct a callback from a specific method and target instance. Regardless of how they are declared, all of these resolve to `ToolCallback` at execution time.

### Step 2: The application sends definitions along with the prompt

Spring AI converts the list of tool definitions into tool metadata inside the request sent to the model provider. The model sees each tool's name, description, and schema. It does not receive Java code, database connection details, or internal application permissions.

There are two common ways to supply tools to `ChatClient`:

```java
// Provide only for the current request
chatClient.prompt()
        .user("Look up order DH-2026-0182")
        .tools(orderTools)
        .call();

// Default tools for requests created from this ChatClient
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(readOnlyTools)
        .build();
```

`.tools(...)` fits tools that should only appear in a single request or group of tasks. `.defaultTools(...)` fits read-only tools with broad usage. For tools that can mutate data or produce external side effects, consider registering them per request only to limit the permission surface.

### Step 3: The model returns a tool call request

After receiving the prompt and schemas, the model may respond with plain text or generate one or more tool call requests. A call request contains core fields:

- `id`: identifier of the call, used to pair the result with the matching request.
- `name`: name of the tool the model wants to invoke.
- `arguments`: parameters in JSON format.

The example below is a conceptual representation of a request, not a fixed wire format across all providers:

```json
{
  "id": "call_01",
  "name": "get_order_status",
  "arguments": {
    "orderCode": "DH-2026-0182"
  }
}
```

This is only a **request** from the model. Selecting a tool name and filling arguments does not mean the tool has run. The application must inspect the response, locate the matching callback, and decide whether execution is permitted.

### Step 4: Spring AI resolves the callback and executes

`ToolCallingManager` receives the response containing tool calls, locates the matching `ToolCallback` by name, and forwards the arguments to the callback. The callback converts input data into the required Java types, invokes the business method or function, and converts the result into content the model can read.

In real applications, a tool method should act as a thin orchestration layer. Query logic, updates, state checks, and transactions should reside in business services so they can be reused and tested independently.

### Step 5: The application returns the result to the model

The callback's return value is serialized to a string. Spring AI's default converter uses Jackson to serialize convertible Java objects. `ToolCallingManager` adds the result to conversation history as a tool response message linked to the corresponding tool call ID.

Preserving the exact link between request and result is critical. When the model emits multiple tool calls in a single turn, each result must correspond to the exact call. When using `ToolCallingManager`, Spring AI manages message structure and result pairing.

### Step 6: The model continues or finishes

After receiving the tool result, the model can:

1. Use the result to answer the user.
2. Request calling another tool.
3. Call a tool again with different arguments if additional data is needed.

The loop continues until the response contains no tool calls. If the tool result is already the final output, `returnDirect` metadata lets the result be returned straight to the application without another model round-trip. Use this mode only when the tool result's format is already suitable for display or downstream handling by the caller.

## 3. Automatic orchestration with ChatClient

In Spring AI 2.x, `ChatClient` automatically registers `ToolCallingAdvisor` when a request includes tools. The advisor sends definitions to the model, inspects responses, delegates tool call execution to `ToolCallingManager`, appends results to history, and calls the model again until a final answer is received.

Thus, for standard flows, the application only needs to register tools and call `ChatClient`:

```java
String answer = chatClient.prompt()
        .user("Look up order DH-2026-0182 and explain its current status")
        .tools(orderTools)
        .call()
        .content();
```

The application does not need to write a `while` loop manually for the common case. The advisor orchestrates intermediate exchange turns. Other advisors such as memory, observability, or custom logic can be combined in the advisor chain; advisor ordering determines whether a component sees the entire loop or only the initial and final exchanges.

## 4. Manual orchestration when calling ChatModel directly

`ChatModel` is the low-level API. In Spring AI 2.x, `chatModel.call(prompt)` sends tool definitions and returns the model's response; if the response contains tool calls, the caller must explicitly execute them and send results in the next turn. `ChatModel` does not run the tool execution loop automatically as in earlier Spring AI 1.x behavior.

Abbreviated example:

```java
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);

ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt("Look up order DH-2026-0182", options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult execution =
            toolCallingManager.executeToolCalls(prompt, response);

    // If using returnDirect, the application must return this result directly.
    if (execution.returnDirect()) {
        return renderDirectToolResult(execution); // Application-defined conversion helper
    }

    prompt = new Prompt(execution.conversationHistory(), options);
    response = chatModel.call(prompt);
}

String answer = response.getResult().getOutput().getText();
```

The loop above highlights the application's responsibilities: checking `hasToolCalls()`, invoking `executeToolCalls(...)`, feeding `conversationHistory()` into the next turn, and stopping when the model no longer requests tools. In production code, handle iteration limits, timeouts, execution errors, and the `returnDirect` return path according to your application contract.

Choose `ChatClient` when you want advisor support and built-in integration. Choose `ChatModel` directly when your application has its own orchestrator or needs low-level per-turn control. Avoid mixing both execution mechanisms within a single request, as that can lead to handling tool calls twice.

## 5. Passing internal data through ToolContext

There is data a tool needs for execution that the model should not know or decide on its own, such as `tenantId`, `userId`, session ID, or request data scope. `ToolContext` passes these values directly from the application to the tool method. Values in the context are not sent to the model as part of the tool schema.

```java
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order the user is permitted to view")
    public OrderStatusResult getOrderStatus(
            @ToolParam(description = "Order ID") String orderCode,
            ToolContext toolContext) {

        Map<String, Object> context = toolContext.getContext();
        String tenantId = (String) context.get("tenantId");
        String actorId = (String) context.get("actorId");

        return orderQueryService.findStatus(orderCode, tenantId, actorId);
    }
}
```

On the calling side, the application retrieves the identity and tenant from the verified authentication context and passes them into the request:

```java
String answer = chatClient.prompt()
        .user("Look up order DH-2026-0182")
        .tools(orderTools)
        .toolContext(Map.of(
                "tenantId", authenticatedTenantId,
                "actorId", authenticatedActorId))
        .call()
        .content();
```

`authenticatedTenantId` and `authenticatedActorId` in the example must come from a server-established principal or security context. Never take these values from prompt content, model-generated arguments, or user-editable request fields. `ToolContext` is only a data transport channel; it does not authenticate the user or enforce authorization on its own. The business service must still verify whether the actor has permission to access records belonging to that tenant.

## 6. Controlling permissions and tool side effects

A good schema helps the model generate well-structured arguments, but a schema is not a security boundary. Arguments remain untrusted data because they are generated by the model from prompts and conversation context.

Apply the following principles on the application side:

- **Expose only needed tools**: each request should receive only tools appropriate for the task and the user's permissions. Avoid placing administrative or write tools in the default list for all conversations.
- **Authenticate and authorize on the server**: identify the caller from the security context; check permissions per resource and per action in business services. Do not treat the model choosing a tool name as proof that the user is authorized.
- **Validate arguments**: check format, length, value range, quantity bounds, units, and cross-field relationships. Use parameterized queries and controlled business APIs.
- **Bound impact**: enforce rate limits, timeouts, limits on tool calls per turn, and maximum iteration counts. Emit audit logs for impactful operations.
- **Design write operations to be idempotent**: a tool call may be resent due to timeouts, retries, or user session resumption. Use idempotency keys or duplicate-execution guards for order creation, payments, or notifications.
- **Require confirmation when needed**: actions such as booking, sending emails, or deleting data may require user approval before running.

Starting in Spring AI 2.1.0, you can mark a tool as requiring confirmation with `requiresConfirmation = true`:

```java
@Tool(
    description = "Cancel an order by order ID",
    requiresConfirmation = true)
public CancellationResult cancelOrder(String orderCode) {
    return orderCommandService.cancel(orderCode);
}
```

When the model requests this tool, the loop pauses before execution so the application can collect an allow or deny decision. The application must verify that the approver is authorized, store pending tool call state where the client cannot tamper with it, prevent decision replay, and resume only with the exact pending request. The confirmation flag does not replace authorization checks in the service.

## 7. Handling errors and returning safe results

Errors can occur at many points: the model generates invalid arguments, no callback is found, the user lacks permissions, business data does not exist, a downstream service times out, or a callback throws an exception. Categorize errors so the application handles them consistently.

| Error group | Appropriate handling |
| --- | --- |
| Malformed or out-of-bounds arguments | Reject before calling the service; return a short message containing no sensitive data. |
| Tool not found or invalid tool name | Stop execution, log with correlation ID, and inspect the registered callback list. |
| Insufficient permissions | Do not execute the operation; return a standardized denial message. Do not disclose records belonging to other users. |
| Expected business errors | Translate into clear business results, e.g., `ORDER_NOT_FOUND` or `INVALID_STATE`. |
| Transient infrastructure errors | Retry with strict limits at the service layer when safe to retry; use timeouts and circuit breakers if appropriate. |
| Unexpected errors | Log stack traces in controlled internal logs; return a generic error externally. |

Spring AI provides `ToolExecutionExceptionProcessor` to decide which exceptions are converted into result messages sent back to the model and which exceptions are thrown back to the caller. In production, define clear error mappings: never send stack traces, SQL queries, tokens, credentials, or sensitive content inside tool messages. The model may use error messages to explain the issue or try another step, but never let the model decide to bypass authorization errors.

Tool results should be small, structured, and informative enough for the next step. Instead of returning an entire entity with many internal fields, return a DTO containing only the required fields. For large datasets, return reference IDs or a bounded subset and let the application control subsequent retrieval steps.

## 8. Testing and observing the execution flow

A good tool-calling test suite verifies both business outcomes and message flow:

1. **Independent service tests**: test business rules, access control, tenant isolation, valid state transitions, and idempotency without calling a model.
2. **Schema tests**: verify tool name, description, data types, required fields, and optional fields are generated properly.
3. **Callback tests**: pass valid and invalid arguments; verify the callback invokes the right service and returns the expected DTO.
4. **Loop integration tests**: use a mock chat model or canned responses to simulate a turn with no tool calls, one tool call, multiple tool calls, and multiple consecutive rounds. You do not need to call a real model for every test.
5. **Security tests**: verify user A cannot read user B's data, tenant A cannot access tenant B, denied operations produce no side effects, and unapproved confirmation requests do not execute.
6. **Error and retry tests**: simulate timeouts, exceptions, missing tools, error responses, and duplicate requests to verify recovery behavior.

In operations, monitor tool call counts, execution latency, error rates, loop counts, and tool names. Propagate correlation ID or trace ID across model requests and service calls. Only log arguments or results when genuinely needed for investigation; strip or mask personal data, secrets, and sensitive business information.

## 9. Implementation takeaways

- The model **proposes** tool calls; the application is responsible for resolving, validating, authorizing, and executing them.
- `ToolDefinition` describes the contract sent to the model; `ToolCallback` supplies the execution code.
- `ToolContext` passes internal data from the server to the tool, but does not perform authentication or authorization on its own.
- With `ChatClient` in Spring AI 2.x, `ToolCallingAdvisor` typically orchestrates the loop automatically. With `ChatModel` directly, the caller executes tool calls and sends updated history back to the model.
- Each result must be paired with the right tool call; enforce limits on iterations, timeouts, and side effects.
- Write-capable tools require service-level authorization, auditing, and duplicate-execution protection; sensitive actions may require human confirmation.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI Reference — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)

The orchestration examples in this lesson follow Spring AI 2.x APIs; specifically, `requiresConfirmation` was introduced in 2.1.0. When applying these patterns to a project, check the Spring AI version in your dependency management because the execution loop and several APIs changed between 1.x and 2.x.
