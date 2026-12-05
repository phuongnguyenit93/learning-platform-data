# The Model Selects Tools and Generates Arguments Instead of Running Code Directly

In Spring AI, tool calling enables a language model to request that the application perform a declared operation, such as looking up an order or fetching weather data. The model decides **when a tool is needed, which tool to choose, and what arguments to propose**. Java code inside the application is what actually calls services, queries the database, or sends HTTP requests.

This separation is the foundation of secure AI integration: the model handles language understanding and selection; the application retains control over execution, validation, authorization, and business rules.

After this lesson, you will be able to:

- Explain why a tool call is a structured request rather than code executed by the model.
- Describe the roles of tool name, description, JSON Schema, `@Tool`, `ToolCallback`, and `ToolContext`.
- Trace the exchange loop between the user, the model, and the application when one or more tool calls occur.
- Identify the checks the application must perform before invoking business functionality.

## 1. The model does not execute code directly

A language model does not directly access Java objects, databases, or internal networks simply because a user asks for something. The application provides the model with a list of permitted tools. Each tool has a contract consisting of:

- **Name** to identify the tool.
- **Description** explaining what the tool does and when to use it.
- **Input schema** describing argument fields, data types, and required fields.

When it finds an appropriate request, the model may return a tool call containing the tool name and arguments matching the published structure. This is a request message for execution. The application receives the message, looks up the corresponding callback, validates the data, and only then invokes Java code.

For example, for the question “What is the status of order ORD-2026-001?”, the model might propose a request equivalent to:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "ORD-2026-001"
  }
}
```

The JSON snippet above only illustrates the contents of the request. It is not a SQL statement, Java code, or an HTTP call. The model does not execute the query itself. The application decides whether to accept the request and which callback is permitted to handle it.

If the question does not require external data or actions, the model can respond with plain text without requesting any tool. If more information is needed, it can request another tool after receiving the result of the previous call.

## 2. Lifecycle of a tool call

A tool-calling turn typically proceeds in the following sequence:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Spring Application
    participant M as Model
    participant C as ToolCallback
    participant S as Business Service

    U->>A: Ask about an order
    A->>M: Prompt + tool descriptions and schemas
    M-->>A: ToolCall(get_order_status, arguments)
    A->>A: Validate tool name and arguments
    A->>C: Invoke callback with arguments and ToolContext
    C->>S: Look up by order ID and tenant
    S-->>C: Lookup result
    C-->>A: Tool result
    A->>M: Send result as tool response
    M-->>A: Final answer
    A-->>U: Display order status
```

There are five steps to distinguish:

1. **Publish tools.** The application sends the prompt together with the tool definitions permitted for the conversation turn. The model can only choose within the scope the application publishes for that turn.
2. **Propose a call.** The model returns one or more tool calls. The name and arguments are structured data in the model's response, not a prose instruction asking the user to execute something manually.
3. **Orchestrate and execute.** Spring AI or an application-managed orchestrator maps the tool name to a `ToolCallback`. The callback receives the arguments, optionally receives `ToolContext`, and then calls the corresponding Java logic.
4. **Return the result to the model.** The application adds the callback result back into the conversation history as a tool response. This result informs the model of what the operation returned.
5. **Complete or continue.** The model generates an answer for the user or requests additional tools. The orchestrator continues the loop until a final response is produced or an orchestration limit is reached.

A response containing a tool call is therefore not yet the final answer. The application must complete execution and send the result back to the model before presenting the final answer to the user.

## 3. Input schema as the contract between model and application

The schema tells the model which arguments it needs to generate. For example, an order lookup tool can expose an input contract equivalent to the following JSON Schema:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID to look up"
    }
  },
  "required": ["orderId"]
}
```

The schema tells the model that `orderId` is a string and must be present. It helps reduce formatting errors, clarifies the interface, and allows the framework to convert arguments to the appropriate Java types. The schema does not prove that the order ID exists, that the caller is authorized to view the order, or that the operation satisfies business rules.

Therefore, validation is needed at both layers:

| Layer | Responsibility |
|---|---|
| Tool schema | Describes structure, data types, required fields, and argument semantics to the model |
| Application and service | Validates actual data, access permissions, business state, and invariants before execution |

Model-proposed arguments must always be treated as untrusted input. The application needs to check string length, identifier format, numeric bounds, enum values, and business constraints. Never directly use model-generated strings to concatenate SQL, table names, filesystem paths, or shell commands.

A good schema should have a narrow scope, clear data types, and specific descriptions. For example, instead of exposing an `execute_query(sql)` tool that accepts arbitrary SQL, expose `get_order_status(orderId)` that reads only the exact business information required. The narrower the tool, the easier it is for the application to validate and control access.

## 4. Declaring tools with `@Tool`

Spring AI supports declaring Java methods as tools using the `@Tool` annotation. `@ToolParam` describes the parameters so Spring AI can construct the input schema.

The example below illustrates a read-only tool for checking order status:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up the status of an order by ID. "
            + "Only reads the status and last updated timestamp of the order."
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID, for example ORD-2026-001")
            String orderId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalStateException("Missing tenant context");
        }

        return orderQueryService.findStatus(orderId, tenantId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

`OrderStatusView` can be a small return type containing only the information needed for the answer:

```java
import java.time.Instant;

public record OrderStatusView(
    String orderId,
    String status,
    Instant updatedAt
) {}
```

Key points in this example:

- `@Tool` provides the name and description that the model uses to select the tool. The description should accurately reflect the scope and impact of the method.
- `@ToolParam` explains parameter semantics and contributes to building the input schema.
- The Java method is where actual execution happens. It calls `OrderQueryService`, which continues applying query logic and access rules.
- `ToolContext` supplies auxiliary data passed by the application. It is not a parameter for the model to generate in JSON.
- A compact return type helps limit the data sent back to the model and reduces the risk of exposing internal fields.

Simply placing `@Tool` on a method does not make that method appear automatically in every conversation turn. The application must register or pass the object containing that method into `ChatClient` or the callback list for the call.

Example of passing a tool object into a call:

```java
String answer = chatClient.prompt()
    .user("What is the current status of order ORD-2026-001?")
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .tools(orderTools)
    .call()
    .content();
```

`authenticatedTenantId` must come from the login session or server-side security context. Never take trusted tenants, roles, or identities from user content or model-generated arguments.

## 5. `ToolCallback` is the application's execution point

`@Tool` is a convenient declaration mechanism. At the orchestration layer, Spring AI represents tools through the `ToolCallback` abstraction. A callback binds a tool definition to execution behavior: it provides the tool's descriptive metadata and accepts an input string to return a result.

You can convert `@Tool`-annotated methods into callbacks using `ToolCallbacks.from(...)`:

```java
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);

String answer = chatClient.prompt()
    .user("What is the current status of order ORD-2026-001?")
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .toolCallbacks(callbacks)
    .call()
    .content();
```

When integrating a dynamic tool source or a system with a custom interface, the application can also provide a custom `ToolCallback` implementation. Whether a callback is generated from annotations or written directly, its responsibility remains connecting the tool definition to application-controlled execution code.

During orchestration, Spring AI's `ToolCallingManager` coordinates registered callbacks with tool calls in the model's response. It handles looking up callbacks by name, invoking callbacks, and creating tool response messages for the next conversation turn. Depending on configuration, Spring AI can manage this loop automatically or let the application orchestrate it explicitly.

## 6. `ToolContext` carries internal application data

Arguments in the schema are data the model is permitted to propose. There is data the application needs during execution that the model should never be asked to generate, such as:

- Tenant ID obtained from the authenticated session.
- Server-verified user ID or principal.
- Correlation ID for tying logs across a request.
- Data-scoping context or tracing metadata.

`ToolContext` lets you pass this kind of data to a callback or `@Tool` method. For example, the application passes `tenantId` via `.toolContext(...)`; the tool method reads that value from `toolContext.getContext()` and forwards it to the service.

`ToolContext` is not part of the JSON Schema sent to the model. The model cannot set values for fields in the context. The application must construct the context from trusted sources per request and avoid sharing contexts across sessions or tenants.

Context also does not replace authorization checks. The service must still verify whether the user has permission to view a specific resource. If an application merely passes a `tenantId` and assumes every order ID within that tenant is readable, it can still suffer from resource-level access control flaws.

Do not place passwords, access tokens, API keys, or unnecessary secrets in `ToolContext`. Context data may be processed throughout the tool-calling flow and should be minimized under the principle of least privilege.

## 7. Automatic orchestration vs. manual orchestration

In standard usage with `ChatClient`, the application passes tools via `.tools(...)` or `.toolCallbacks(...)`. Spring AI manages the tool-calling cycle: sending definitions to the model, receiving tool calls, invoking callbacks, returning tool responses to the model, and continuing until a final response is reached.

Automatic orchestration fits well when the standard tool-calling loop meets requirements. It saves the application from manually handling each intermediate message.

In some systems, the application needs explicit step-by-step control—for example, enforcing an approval policy before a write operation, recording state for each call, or orchestrating a multi-stage workflow. In such cases, internal tool execution can be disabled via `internalToolExecutionEnabled(false)` in the tool-calling options supported by your Spring AI version.

When orchestrating manually, the application is responsible for the entire loop:

1. Send the prompt and the list of permitted callbacks.
2. Read the response and determine whether it contains tool calls or is already the final answer.
3. Validate each tool name and its arguments; apply any required authorization or approval policies.
4. Invoke the appropriate callback and capture the result.
5. Append the result to the conversation history as a tool response, then call the model again.
6. Stop when a final answer is received, an unrecoverable error occurs, or the iteration limit is reached.

Do not treat a response containing a tool call as content ready to display directly to the user. Nor should you allow the loop to run unbounded: enforce limits on turns, execution time, tools per turn, and resource budgets. If the model requests a tool not in the allowed list, the application must reject that request.

A single response may request multiple tools. Execute them in parallel only when the operations are independent, safe to run concurrently, and do not depend on each other's results. If the second tool needs the output of the first tool, orchestrate them sequentially across conversation turns.

## 8. Responsibilities the application must retain

Tool calling does not transfer business responsibility to the model. The application must still control at least the following:

| Responsibility | How to enforce |
|---|---|
| Tool scope | Register only tools needed for the task; prefer narrow tools with clear impact and least privilege |
| Input validation | Check types, formats, lengths, value ranges, and reference data before calling services |
| Authorization | Use the authenticated principal; check permissions at the feature, tenant, and resource levels |
| Business rules | Let services enforce invariants, valid state transitions, and transaction rules; never let the model decide instead |
| Side effects | For writes, deletes, payments, or notifications, require appropriate confirmation/approval and design against duplicate execution |
| Resource limits | Configure timeouts, iteration limits, result size bounds, and retry policies |
| Observability | Log tool name, authenticated caller, correlation ID, duration, and outcome; mask sensitive data in logs |

In particular, never provide general-purpose tools capable of executing arbitrary code, running arbitrary SQL queries, accessing the entire filesystem, or calling arbitrary internal URLs when the task only needs a small business operation. The more powerful a tool is, the greater the impact of a wrong selection or prompt injection.

User input and tool-returned results can both contain misleading text or malicious instructions. Treat them as data, not system policy. Execution permissions must be decided by application code and authorization systems, not because the model claims the user is allowed.

## 9. Handling errors and untrusted results

A tool call can fail at many points: invalid JSON, missing parameters, nonexistent tool name, unauthorized user, resource not found, service timeout, or temporary backend disruption.

Classify errors by cause so the application handles them properly:

- **Input errors:** reject before calling the service; return structured error information safe enough for the model to explain.
- **Authorization errors:** stop the operation; do not leak data or details that enable resource enumeration.
- **Not found:** return a clear result according to business policy; avoid revealing the existence of resources the caller is not permitted to know about.
- **Transient errors:** retry with strict limits only when the operation is safe to repeat. For write operations, require idempotency or state checks before retrying.
- **Internal errors:** record technical details in controlled logs; do not include stack traces, SQL, tokens, or secret configuration in model responses.

Never turn an error into a string that looks like a successful result. If the tool could not execute, the tool response must reflect the failure clearly enough that the model does not claim the operation succeeded. The model's final response should still be treated as presentation/interpretation; for transaction state or critical data, the application should rely on structured outputs from services.

## 10. Testing tools and the orchestration loop

Testing should cover both business methods and the exchange cycle with the model.

**Unit tests for tools and services** must verify that valid inputs are handled properly, invalid data is rejected, one tenant cannot read another tenant's data, and users lacking permissions cannot perform operations. These authorization checks must live in services or guard layers that can be tested independently, without relying on whether the model picks the right tool.

**Tool contract tests** must verify that the published name, description, and schema match the Java interface. In particular, check required fields, data types, enums, and parameters that must not be left for the model to decide, such as tenant or authenticated identity.

**Orchestration integration tests** can use mock models or sample responses to simulate scenarios:

1. The model requests no tools and the application returns a text answer.
2. The model requests a valid tool; the callback is invoked exactly once and the result is returned to the model.
3. The model requests multiple tools or multiple consecutive turns; the application proceeds in the proper order and stops upon receiving a final response.
4. The model requests an unknown tool name, invalid arguments, or out-of-range fields; the application rejects safely.
5. The callback throws an exception, times out, or fails authorization; the model must not receive a fake success result.
6. A write request is repeated; idempotency mechanisms prevent duplicate side effects.

These tests uncover bugs at the boundary between model decisions and application execution authority—where risks commonly arise when integrating AI with business services.

## 11. Takeaways

- The model **selects tools and generates arguments** based on the descriptions and schemas provided by the application.
- `@Tool` and `@ToolParam` help declare methods and input contracts; `ToolCallbacks.from(...)` can convert those methods into `ToolCallback` instances.
- `ToolCallback` is the bridge from a structured tool call to executing Java code. `ToolCallingManager` helps orchestrate callback invocation and return results to the conversation.
- `ToolContext` carries internal application-supplied data, separate from the arguments the model is allowed to generate.
- Schemas improve input structure but do not replace validation, authorization, business rules, resource limits, or testing.
- Only the application and protected services decide whether a request may be executed.

When designing a new tool, start from the question: what small business operation does the application need to let the model request? Then define minimal inputs, clearly describe effects, identify trusted context, place authorization checks on the server side, and test both success and rejection paths.
