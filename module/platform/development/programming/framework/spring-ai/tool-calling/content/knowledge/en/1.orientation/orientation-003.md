# Responsibilities of the Model, Spring AI, and Tool Execution Code

Tool calling allows a language model to propose a structured operation for the application to execute. For example, when a user asks about an order status, the model may request to call the `getOrderStatus` tool with the `orderId` parameter. The model does not access the database itself, does not run Java code, and holds no permissions on the order. It only produces a tool-call request based on the descriptions provided by the application.

In Spring AI, three distinct responsibilities must be separated:

- **The model** understands the conversational request, picks the appropriate tool from the provided list, and generates the tool name along with input data conforming to the schema.
- **Spring AI** converts tool descriptions into the format supported by the model provider, receives tool calls in the response, resolves the corresponding callbacks, forwards the data, and feeds execution results back into the conversation.
- **The application and tool execution code** decide which tools are exposed per request, validate inputs, enforce authorization, call business services, control side effects, and return safe results.

This separation is the foundation for integrating AI with business services while keeping control on the application side.

## 1. Looking at the Full Tool Calling Flow

A tool-calling turn typically proceeds as follows:

1. The application receives the user's request and builds a prompt. The application registers the tools allowed for that turn.
2. Spring AI extracts tool metadata—including names, descriptions, and input schemas—and sends them with the request to the model provider.
3. The model returns regular content or one or more tool calls. Each tool call includes a tool name and structured arguments.
4. When using Spring AI's automatic orchestration, the framework locates the matching `ToolCallback` and invokes the corresponding Java code. That code validates inputs, checks permissions, and performs the business logic.
5. The tool result is converted by Spring AI into a result message in the conversation history and sent back to the model.
6. The model may request additional tools or generate the final answer. The application returns that answer to the user after applying any necessary output policies.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Application
    participant S as Spring AI
    participant M as Model
    participant T as Tool Code / Business Service
    U->>A: Natural-language request
    A->>S: Prompt + tool list + trusted context
    S->>M: Prompt + tool definitions
    M-->>S: Tool call or answer
    opt Has tool call
        S->>T: Invoke callback with arguments and ToolContext
        T->>T: Validate data, permissions, and business rules
        T-->>S: Result or handled error
        S->>M: Conversation history + tool result
        M-->>S: Next tool call or final answer
    end
    S-->>A: Model response
    A-->>U: Application-controlled result
```

The diagram depicts a loop that can repeat multiple times. The model may need to look up a customer first and then look up an order, or call several independent tools in the same turn. Therefore, a single model call should not be treated as a single business operation.

## 2. What Does the Model Decide?

The model is responsible for interpreting intent and choosing from the set of tools provided by the application. A tool call typically contains:

- The tool name, such as `getOrderStatus`.
- Arguments matching the schema, such as `{ "orderId": "ORD-2048" }`.
- A tool call identifier to correlate the result with the corresponding request in the conversation protocol.

The model can pick the wrong tool, omit a parameter, supply an invalid value, or misread facts in the question. The model can also be influenced by untrusted content in the prompt or retrieved data. Consequently, a tool call must be treated as **an input proposal from a component with no business authority**.

The model cannot decide:

- Whether the user has permission to view or modify a resource.
- Whether an operation is permitted in the current state of the system.
- Whether a user-supplied value is valid under business rules.
- Whether a transaction has been committed successfully.
- Whether confirmation is required before executing a high-impact action.

Those decisions belong to the application and its business services. Never grant permissions just because the model picked a tool or generated plausible-looking arguments.

## 3. Spring AI Handles Technical Orchestration

Spring AI provides the integration layer between the conversation and Java code. Key components include:

| Component | Responsibility |
|---|---|
| `@Tool` | Marks a Java method so it can be exposed as a tool. |
| `@ToolParam` | Describes a parameter so the model understands its meaning and generates appropriate arguments. |
| `ToolCallback` | Represents a callable tool; can be created from an annotated method or registered programmatically. |
| `ToolCallbackProvider` | Supplies a group of callbacks for the application to register with the tool-calling mechanism. |
| `ToolContext` | Passes application-supplied context data to the tool method without turning that data into model-generated parameters. |
| `ChatClient` / `ChatModel` | Sends requests to the model and receives conversation responses, including tool calls. |

When an application registers tool callbacks with `ChatClient`, Spring AI can execute the automatic loop: sending tool definitions, receiving tool calls, invoking callbacks, returning results to the model, and continuing until a final response is received or an error occurs. Automatic handling fits standard flows and spares the application from manually managing every protocol message.

Spring AI does not inherently know your system's authorization policies, the business meaning of identifiers, or the risk level of an operation. Nor can the framework replace transactions, service-layer permission checks, rate limits, or application confirmation mechanisms. Those policies must live in the application layer and business services.

## 4. Declaring Tools with `@Tool`

The example below declares a read-only tool to look up order status. The types `OrderStatusView`, `OrderQueryService`, and `AuthenticatedUser` represent application-specific types.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order that the current user is allowed to view.")
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "The order ID to look up") String orderId,
            ToolContext toolContext) {

        Object userIdValue = toolContext.getContext().get("userId");
        if (!(userIdValue instanceof String userId) || userId.isBlank()) {
            throw new AccessDeniedException("Missing authenticated user context.");
        }

        return orderQueryService.findStatusVisibleTo(orderId, userId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

The application registers the tool object for the conversation request. The API example below illustrates `ChatClient` usage in Spring AI 1.x:

```java
String answer = chatClient.prompt()
        .user(question)
        .toolContext(Map.of("userId", authenticatedUser.id()))
        .tools(orderTools)
        .call()
        .content();
```

`@Tool` describes a callable capability; `.tools(orderTools)` brings the tool into the scope of the current prompt. Simply declaring a bean with a `@Tool` method does not mean every prompt automatically receives that tool. The application must actively register tools in the right place and scope.

The `ToolContext` parameter is supplied by Spring AI to the tool method. In the example, `userId` comes from the application's authenticated session. The model does not generate or modify this value as a tool-call argument. Even so, the service must still check resource access permissions; the context merely provides the facts the service needs to perform that check.

For dynamically created tools or when integrating an existing Java function, the application can construct a `ToolCallback` programmatically. Conceptual example:

```java
ToolCallback lookupStock = FunctionToolCallback
        .builder("lookupStock", inventoryService::lookup)
        .description("Look up the inventory quantity for a product code.")
        .inputType(StockQuery.class)
        .build();
```

Then register the callback with the `ChatClient` request using the callback API for your Spring AI version. This approach is useful when the tool list is assembled dynamically per tenant, role, or enabled feature. Maintain the same principle: having a callback in the list only allows the model to propose calling it; execution code must still validate inputs and enforce permissions.

## 5. Input Schemas Are Data Contracts, Not Security Mechanisms

Spring AI uses tool metadata to generate tool definitions and input schemas for the model provider. Schemas tell the model:

- The tool's name and purpose.
- The name, type, and meaning of each parameter.
- Which parameters are required and what data structures are accepted.

Tool descriptions should be specific, focused on a single task, and clear about when to use the tool. For instance, `Look up order status by order ID` is better than a generic description like `Handle orders`. Parameter names should be meaningful; use a DTO when the input has several related fields.

A schema does not guarantee that all inputs are valid. A model provider may return the wrong type, omit fields, exceed bounds, or supply values that do not exist in the system. The application must re-validate at the execution boundary:

1. Check syntax and structure: required fields, length, format, and value ranges.
2. Normalize data according to system rules, if normalization is permitted.
3. Check business constraints: current state, relationships between fields, and quantity limits.
4. Check permissions on the specific resource once the resource has been resolved.

Do not include sensitive data or information the model does not need to decide in the schema. For example, `tenantId`, `userId`, roles, permissions, and internal keys should typically come from trusted server-side context rather than asking the model to pass them.

## 6. Using `ToolContext` for Trusted Data

`ToolContext` passes data from the application to the callback during execution. Appropriate values may include:

- The authenticated user or user identifier.
- The current tenant determined from the login session.
- Request locale, time zone, or display settings.
- A correlation ID to link logs and traces.
- Policy details or limits established by the application.

Do not use `ToolContext` as a long-term state store. Do not put passwords, access tokens, or unnecessary secrets into it. Pass only the minimal data the callback needs and manage its lifecycle per request.

In particular, distinguish between two data sources:

| Source | Example | How to handle |
|---|---|---|
| Arguments from the model | `orderId`, `productCode`, quantity the user wants to order | Treat as untrusted data; validate structure, values, and resource permissions. |
| Context from the application | `userId`, `tenantId`, correlation ID | Obtain from a trusted session or server layer; do not let the model override it. |

Even when `userId` comes from `ToolContext`, queries must still scope data by user or tenant. For example, an order query should combine the order ID with the scope of orders the user is allowed to view, rather than querying solely by `orderId` and assuming possessing the ID is sufficient authorization.

## 7. Controlling Permissions and Business Side Effects

Every tool callback is a new entry point into the system. Apply security principles just as you would for a controller or public API:

- **Per-request allowlist:** register only the tools required for the current task and role. Do not expose all internal tools to every prompt.
- **Server-side authentication:** identify the user from the security context or authenticated session. Never trust `userId`, `role`, `tenantId`, or `isAdmin` sent by the model in arguments.
- **Service-layer authorization:** enforce permissions on the exact resource and exact action. Checking at the tool layer enables fast feedback, while the service must still protect business logic when called from elsewhere.
- **Least privilege:** separate read and write tools. A lookup tool should not simultaneously be capable of updating or deleting data.
- **Confirmation for critical actions:** for operations like transferring money, deleting data, issuing invoices, or sending external notifications, use an application-controlled preparation and confirmation step. Never treat a model-generated sentence as valid user confirmation.
- **Resource limits:** set timeouts, record limits, input sizes, call rate limits, and budgets per request.

For write operations, design for safe repeatability. The model or orchestration layer may resend a request after a timeout, and users may repeat a question. Use a server-generated business request ID or idempotency key, check state before writing, and place transactions appropriately at the service layer. Never assume each tool call executes exactly once.

## 8. Orchestrating Multi-Turn Tool Calls

A conversational request can involve multiple rounds of tool calling. For instance, to answer `Where is my latest order?`, the model might need to call `findLatestOrder`, get the order ID, and then call `getOrderStatus` or `getShipmentTracking`.

When using Spring AI's automatic orchestration, the framework runs the callback cycle and sends results back to the model. The application still needs to bound resources across the entire cycle, since a single question can trigger multiple model and tool invocations. Consider:

- Maximum tool-calling rounds per request.
- Total timeout across the model and all tools.
- Maximum number of tool calls in a single response and total callbacks.
- Token limits and the size of results fed back into the prompt.
- Behavior when a tool fails, times out, or returns incomplete results.
- Rules for parallel execution of independent tools.

If you need manual control over the loop, the application can operate at the `ChatModel` layer and Spring AI's `ToolCallingManager` mechanism instead of delegating the entire cycle to `ChatClient`. Conceptually, the orchestration logic looks like this:

```text
history = create initial conversation history
for round from 1 to MAX_TOOL_ROUNDS:
    response = send history to model
    if response has no tool calls:
        return final answer

    validate tool call count and names
    for each tool call:
        check that callback is in allowlist
        validate arguments and access permissions
        execute callback under timeout / transaction policy
        append result tagged with matching tool call ID to history

return controlled termination state when limit is exceeded
```

This is an illustrative algorithm, not directly compilable Java code. When implementing, use the exact message types, `ToolCallingManager`, and APIs of the Spring AI version used in your project. If Spring AI orchestrates automatically, configure equivalent limits at the request, callback, and model-client layers.

A single response may request multiple tools. Execute in parallel only when operations are independent, order-insensitive, and free of resource contention. For write operations or operations with sequential dependencies, serialize execution and manage transactions carefully. Do not rely on the order of tool calls emitted by the model as a business guarantee.

When hitting a loop limit, timeout, or budget cap, terminate the cycle and return an understandable state. Do not keep calling tools indefinitely in an attempt to force the model to finish an answer.

## 9. Error Handling at the Tool Boundary

Not all errors should be handled the same way. At a minimum, classify them as follows:

| Error type | Example | Handling strategy |
|---|---|---|
| Invalid input | Malformed order ID | Return a correctable validation error; do not call the service. |
| Unauthorized | User is not allowed to view the order | Deny according to policy; do not disclose another user's data. |
| Not found | Order ID does not exist or is not visible in the user's scope | Return a safe result, avoiding resource enumeration leaks. |
| Business error | Order is not in a cancelable state | Return a clear business code or message for the model to explain. |
| Transient error | Downstream service overloaded or timed out | Retry with limits when safe to retry; otherwise return an indeterminate status. |
| System error | Connection error or programming bug | Log and trace on the server; return only sanitized information. |

Never return stack traces, SQL queries, tokens, credentials, or infrastructure details to the model. Tool results are typically placed into the prompt on the next turn, so error content must also be treated as data that the model may interpret and repeat to the user.

Standardize the result format for tools that can fail—for example, including `success`, `code`, and `message`, with detailed data present only when allowed. If a callback throws an exception, the final behavior depends on the tool-calling mechanism and how the application configures error handling; do not assume every exception automatically becomes a friendly tool result. Handle expected errors at the tool or service layer and test actual failure paths.

Retries are only appropriate for transient errors and idempotent operations. For a write operation where a timeout leaves the transaction status uncertain, look up the status by transaction ID before deciding to retry.

## 10. Observability and Auditing

Tool calling creates an activity chain spanning the model, framework, and services. Application logs should make it possible to answer: which request invoked which tool, who the authenticated user was, how long the callback took, what kind of outcome occurred, and why the loop ended.

Record appropriate fields such as tool name, tool call ID, correlation ID, authenticated tenant, execution duration, success/failure status, and standardized error code. Mask or strip sensitive data from arguments and results. Do not log full prompts or payloads indiscriminately if they might contain personal data or secrets.

Useful metrics include call count per tool, error rate, latency, timeouts, average loop count, and the rate of requests hitting limits. This telemetry helps uncover tools with confusing descriptions, slow callbacks, or conversation flows invoking too many tools.

## 11. Testing Tools and Orchestration Flows

Testing must cover both the Java method and how the tool participates in the conversation:

1. **Callback unit tests:** valid inputs, missing fields, invalid formats, boundary values, and business errors.
2. **Permission tests:** authorized users, unauthorized users, different tenants, and resources outside the access scope.
3. **Schema tests:** tool name, description, parameter types, required fields, and DTO structure published as intended.
4. **`ToolContext` tests:** the callback receives the proper server context; values in model arguments cannot override trusted context.
5. **Integration tests:** a mocked model returns a tool call, the callback is invoked, the result is tagged with the right tool call ID, and the model receives the result on the next turn.
6. **Multi-turn tests:** lookup chains across multiple tools, responses with multiple tool calls, loops exceeding limits, and a callback failing mid-cycle.
7. **Side-effect tests:** write operations are protected by authorization, confirmation, and idempotency; retries do not create duplicate records or transactions.
8. **Operational tests:** timeouts, count limits, logs with sensitive data masked, and traces linking all steps.

Prefer mocked callbacks or mocked services for deterministic orchestration tests. Testing against a real model is useful for evaluating tool-selection quality and schema descriptions, but it should not be the only way to verify authorization or business rules.

## 12. Checklist When Designing a Tool

Before exposing a tool to a model, make sure you can answer these questions:

- What specific task does the tool solve? Do its name and description help the model pick it at the right time?
- What is the minimal required input? Are the schema's types and constraints clear?
- Does this tool truly need to be exposed in this prompt and to this user?
- Where do identity, tenant, and permissions come from? Which service enforces resource authorization?
- Is the tool read-only or does it have side effects? If it writes data, how are confirmation and idempotency handled?
- What results and errors are allowed to go back to the model? Is there any sensitive data that must be masked?
- Have timeouts, retries, loop limits, and result limits been configured?
- Are there tests covering unauthorized access, invalid data, callback failures, and multi-turn calls?

A well-designed tool-calling integration keeps the model focused on understanding requests and proposing next steps, Spring AI handling protocol and callbacks, and the application retaining full control over business execution. When these boundaries are clear, the system can leverage the model's conversational capabilities while protecting data, access control, and service consistency.
