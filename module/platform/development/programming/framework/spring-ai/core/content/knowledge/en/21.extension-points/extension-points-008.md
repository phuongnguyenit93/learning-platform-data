# Distinguishing Structured Responses from Tool-Calling Requests

In the **SPRING_AI_CORE** module, `ChatClient` and `ChatModel` let a Spring Boot application ask a model to produce responses in several ways. Two capabilities that are easily confused are **structured output** and **tool calling**. Both can involve JSON-formatted data, yet their purposes and execution flows differ: structured output shapes the data the model returns to the application; tool calling lets the model propose invoking a backend-registered tool to execute an operation or query.

If the application only needs a Java object such as a classification result, a summary, or extracted product details, structured output is usually appropriate. If the application needs to look up an order, fetch data from an internal system, or execute an action via an authorized service, tool calling is the better fit. In both cases, model output must still be validated before being used in business logic.

After this lesson, learners will be able to:

- Explain the difference between structured output and tool calling.
- Convert a model response into a DTO using `.entity(...)` on `ChatClient`'s response spec.
- Register tools with `@Tool` and provide tools to `ChatClient`.
- Describe the tool call lifecycle from the model's request to the returned result.
- Choose the right mechanism based on data vs. action goals.
- Validate schemas, arguments, permissions, and side effects before using results.
- Test, observe, and handle errors for both mechanisms.

## 1. Two Capabilities Solving Two Different Problems

Structured output answers the question: **"What data shape do I want the result to have?"** The application describes the desired output type, such as `ProductSummary`, `TicketClassification`, or `InvoiceFields`. The model generates content in that format; Spring AI or the provider maps it into a Java type.

Tool calling answers the question: **"Which actions can the model ask the backend to perform?"** The application registers a set of tools with names, descriptions, and parameters. The model can emit a request to invoke a tool; Spring AI routes that request to the registered callback, the backend runs the corresponding code, and the result is fed back into the conversation so the model can continue answering.

| Criterion | Structured output | Tool calling |
|---|---|---|
| Goal | Produce data matching a target schema/type. | Request execution of an application-provided action or query. |
| Intermediate output | Structured content, typically JSON or data mappable to a DTO. | Tool call containing tool name and arguments. |
| Who runs business logic? | Backend reads and processes the DTO after validation. | Backend executes the callback/tool after checking permissions and arguments. |
| Are there side effects? | Producing a DTO does not modify system state by itself. | May read data or trigger side effects depending on the registered tool. |
| Usage via ChatClient | E.g., `.call().entity(MyDto.class)`. | E.g., `.tools(new MyTools(...)).call()`. |
| What must be checked? | Schema, required fields, value ranges, and business rules. | Tool name, arguments, permissions, limits, idempotency, and execution result. |

A JSON object is not automatically a tool call. Conversely, tool call arguments are often structured JSON, but their purpose is to pass parameters to a callback rather than returning a final business DTO.

## 2. Structured Output: Requesting Results by Data Type

Suppose an assistant needs to summarize a product into three fields. You can define a record:

```java
public record ProductSummary(
    String name,
    String category,
    String summary
) {}
```

Then ask `ChatClient` to map the response to that data type:

```java
import org.springframework.ai.chat.client.ChatClient;

ProductSummary result = chatClient.prompt()
    .user(user -> user.text("""
        Summarize the following product.
        Return name, category, and a short summary matching the ProductSummary structure.

        Product details:
        {productText}
        """)
        .param("productText", productText))
    .call()
    .entity(ProductSummary.class);
```

`entity(ProductSummary.class)` asks Spring AI to convert the response content into the Java type. Depending on the version and provider, this relies on an output converter instructing the model to emit JSON and parsing it, or leverages the provider's native structured output / JSON schema mode if configured and supported.

Structured output is useful for tasks such as:

- Extracting names, dates, and reference IDs from documents.
- Classifying a request into one of several predefined labels.
- Creating summaries with title, key points, and source references.
- Normalizing analysis results into a DTO for backend processing.
- Returning data to a UI or external system through a stable contract.

### 2.1. Output Converters and Native Schemas

An output converter appends formatting instructions to the prompt and converts the returned content into a Java type. This approach is flexible and works across many models, though the model can still return malformed JSON, missing fields, or invalid values.

Some providers support native structured output modes, such as constrained JSON or JSON Schema. With native modes, the provider constrains structure more strictly during generation. However, support for specific schema keywords, enums, optional fields, and nested structures depends on the API and model. Never assume every Java annotation translates identically into native constraints.

In Spring AI versions offering `BeanOutputConverter`, the application can also generate format instructions and convert manually:

```java
import org.springframework.ai.converter.BeanOutputConverter;

BeanOutputConverter<ProductSummary> converter =
    new BeanOutputConverter<>(ProductSummary.class);

String formatInstructions = converter.getFormat();
String raw = chatClient.prompt()
    .user(user -> user.text("""
        Summarize the following product.
        {format}
        Content: {productText}
        """)
        .param("format", formatInstructions)
        .param("productText", productText))
    .call()
    .content();

ProductSummary result = converter.convert(raw);
```

This illustrates using the converter directly. Converter APIs and structured output integration can vary across Spring AI releases; when using `.entity(...)`, Spring AI manages the conversion step on the application's behalf. Either way, successful parsing does not guarantee the data is valid from a business standpoint.

## 3. Tool Calling: Model Requests the Backend to Run a Tool

A tool is a function that the application explicitly exposes to the model. A tool typically has:

- **Name:** a stable identifier, e.g., `lookupOrder`.
- **Description:** explains what the tool does and when to use it.
- **Parameters:** schema of the arguments the model must supply.
- **Execution callback:** backend code performing the actual operation.

For example, suppose the application has an order lookup service. We create a tool class exposing only status reads:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderLookupTools {

    private final OrderQueryService orderQueryService;

    public OrderLookupTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the current status of an order")
    public OrderStatus lookupOrder(
            @ToolParam(description = "Order ID to look up") String orderId) {
        return orderQueryService.findStatus(orderId);
    }
}
```

`OrderQueryService` and `OrderStatus` are application types. `@Tool` marks a callable method; `@ToolParam` describes the parameter so the model knows what to provide. Expose only the tools actually needed by the task.

Register the tool with `ChatClient`:

```java
String answer = chatClient.prompt()
    .user("What is the current status of order ORD-2048?")
    .tools(new OrderLookupTools(orderQueryService))
    .call()
    .content();
```

When the provider and model support tool calling, the model can pick `lookupOrder` and generate arguments such as `{"orderId":"ORD-2048"}`. Spring AI routes the tool call to the corresponding callback; the result from `OrderQueryService` is fed back into the conversation so the model can phrase the final answer.

**The model never accesses the database directly or executes Java methods on its own.** It merely emits a tool invocation request matching the registered schema. The backend executes the callback and remains responsible for permissions, validation, transactions, and side effects.

## 4. Lifecycle of a Tool Call

A tool-calling turn typically proceeds as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot app
    participant M as Chat model
    participant T as Tool callback
    participant S as Internal service
    U->>A: Question or request
    A->>M: Prompt + tool definitions
    M-->>A: Tool call request + arguments
    A->>A: Validate tool and arguments
    A->>T: Execute callback
    T->>S: Call internal service
    S-->>T: Result
    T-->>A: Tool result
    A->>M: Tool result in conversation
    M-->>A: Final answer or next tool call
    A-->>U: Processed result
```

Key steps:

1. The application sends the prompt along with descriptions of allowed tools.
2. The model decides whether a tool is needed or if it can answer directly.
3. If needed, the model emits a tool call with name and arguments.
4. The framework locates the registered callback and passes the arguments to it.
5. The backend executes the tool after required checks succeed.
6. The tool result is sent back to the model as part of the conversation.
7. The model either produces a final answer or requests another tool call.

One request may span multiple tool-calling rounds. Some providers/models also emit multiple tool calls in a single turn. Whether execution is sequential or parallel depends on configuration and integration; never assume tools run in a specific order without explicit control.

## 5. Tool Calling Does Not Mean "Giving the Model Arbitrary Code Execution"

The model can only request tools registered by the application and included in the request. Designing tools therefore means designing the permission surface of your AI assistant. A tool may be read-only, or it may create orders, send emails, issue refunds, or alter account state.

Classify tools by impact:

| Tool Category | Examples | Appropriate Controls |
|---|---|---|
| Read-only | Look up order status, check inventory. | Authenticate identity, enforce read permissions, and bound returned data. |
| Reversible write | Create draft, add unpublished note. | Verify permissions, validate data, and record audit logs. |
| Irreversible/high-impact | Refund, cancel order, send bulk notifications. | User confirmation, proper approval, idempotency, and detailed audit trails. |

Never register broad tools like `executeSql`, `runShellCommand`, or `callAnyApi` for the model. Expose narrow operations with specific names and descriptions, constrained parameters, and least privilege.

## 6. Direct Comparison Using One Scenario

Suppose a customer asks: "Tell me if order ORD-2048 is currently in transit, and keep the answer brief." There are two design approaches:

**Approach A — Structured output:** the application already fetched order status from another service and only needs the model to normalize it into a DTO:

```java
public record OrderAnswer(
    String orderId,
    String status,
    String explanation
) {}

OrderAnswer answer = chatClient.prompt()
    .user(user -> user.text("""
        Normalize the following order details into OrderAnswer.
        Do not add statuses outside the supplied data.
        orderId: {orderId}
        status: {status}
        """)
        .param("orderId", order.getId())
        .param("status", order.getStatus().name()))
    .call()
    .entity(OrderAnswer.class);
```

Here, the model simply maps already-available data into the target structure. It does not need to invoke a service to look anything up.

**Approach B — Tool calling:** the model needs to retrieve status from the order system via a supplied operation:

```java
String answer = chatClient.prompt()
    .user("Look up ORD-2048 and tell me whether the order is currently in transit.")
    .tools(new OrderLookupTools(orderQueryService))
    .call()
    .content();
```

Here, the tool callback invokes `OrderQueryService` to fetch live data. The result goes back to the model to phrase the response. The backend must verify that the user is authorized to view that order before returning data.

If the application needs both a live lookup and a normalized result, combine the two steps: use a tool to fetch data, then use structured output to convert the final result into a DTO. You do not have to pick one mechanism exclusively for the whole workflow.

## 7. Is JSON Output a Tool Call?

No. The two payloads may look similar, yet they carry different semantics.

Structured output:

```json
{
  "orderId": "ORD-2048",
  "status": "IN_TRANSIT",
  "explanation": "The order is currently in transit."
}
```

Tool call:

```json
{
  "name": "lookupOrder",
  "arguments": {
    "orderId": "ORD-2048"
  }
}
```

The first object is result data meant for the application to read. The second object is a request to invoke a function. In provider protocols, tool calls are usually represented as messages with dedicated metadata/types, not plain JSON snippets inside free-form text.

If a prompt asks the model to return `{"action":"refund","orderId":"..."}`, that is still just structured output. No tool runs automatically just because JSON contains an action name. However, if the backend automatically interprets that DTO as a refund command, the application has created its own execution mechanism and must enforce validation, authorization, and approval just like tool calling.

## 8. Combining Structured Output and Tool Calling

A workflow can use both capabilities at different stages:

1. Structured output classifies the request and extracts `orderId` from the user's question.
2. Backend validates the ID format and verifies the user has access to that order.
3. Tool calling looks up current status from the system.
4. Model formats the final answer as `OrderAnswer`.
5. Backend validates the DTO and returns only permitted fields.

```mermaid
flowchart TD
    A[User request] --> B[Structured extraction]
    B --> C[Validate extracted fields]
    C --> D[Authorize order access]
    D --> E[Tool lookupOrder]
    E --> F[Current order data]
    F --> G[Structured final response]
    G --> H[Validate DTO and business rules]
    H --> I[Return allowed fields]
```

Separating stages makes testing and enforcement easier. Never treat a model-extracted `orderId` as proof of access permission; the backend must verify authorization independently.

## 9. Validating Structured Output Before Use

Treat any DTO returned from `.entity(...)` as candidate data. Perform at least these checks:

- Required fields are present.
- Enums and values fall within allowed domains.
- Strings and lists stay within size limits.
- Referenced IDs actually exist and belong to the retrieved data scope.
- Relationships across fields are consistent.
- Content does not introduce ungrounded commitments or facts outside the source.

You can use Jakarta Bean Validation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record OrderAnswer(
    @NotBlank String orderId,
    @NotNull OrderStatus status,
    @NotBlank @Size(max = 300) String explanation
) {}
```

After conversion, invoke `Validator.validate(...)` explicitly if the flow does not trigger validation automatically. Successful conversion does not mean Bean Validation ran. For fields dependent on system state, add checks in the service/domain layer.

## 10. Validating Tool Arguments and Access Permissions

Model-generated tool arguments are untrusted data. Even when the provider enforces JSON via a schema, the backend must still validate:

- Required parameters and data types.
- ID formats, string lengths, element counts, and query limits.
- Whether the current user has permission to read/write the requested resource.
- Whether the tenant or resource owner matches the authenticated session.
- Whether the action is permitted in the current state.
- Whether the tool belongs to the allowlist for the current task.

Never let the model decide `userId`, `tenantId`, roles, or permissions. Obtain identity from the server-side security context and pass it into services through a safe internal mechanism. If a tool accepts a resource ID provided by the model, the backend must still verify that the ID belongs to the current user.

For example, do not write:

```java
@Tool
public OrderStatus lookupOrder(String orderId, String userId) {
    return repository.findByOrderIdAndUserId(orderId, userId);
}
```

where `userId` is generated or chosen by the model. Instead, the tool should obtain user identity from an authenticated service/security context, or receive backend-supplied context via the API supported by your Spring AI version. The model supplies only required business parameters such as `orderId`.

## 11. Side-Effecting Tools Require Additional Controls

For tools that write data or perform transactions, add these controls:

- **Confirmation:** require explicit user confirmation of the action and target entity before executing.
- **Idempotency:** use idempotency keys or state checks so retries do not duplicate operations.
- **Authorization:** verify permissions at execution time, not via the prompt.
- **Validation:** validate all parameters, amount/quantity limits, and current state.
- **Audit:** record who requested it, which tool ran, normalized arguments, outcome, and timestamp.
- **Approval:** require approval from an authorized reviewer for high-risk actions.

Never grant execution authority to the model simply because it produced a schema-valid tool call. A tool call is only a model request; the execution decision belongs to the backend and business policy.

## 12. Bounding Tool Loops and Handling Errors

Tool calling can trigger multiple model → tool → model rounds. Enforce limits on:

- Maximum tool calls per request.
- Number of model re-invocation rounds.
- Per-tool execution timeout and overall request deadline.
- Number of records returned.
- Size of tool results fed back into the context.
- Rate limits and concurrency per user/feature.

When a tool fails, distinguish retryable errors from business errors:

| Error | Handling |
|---|---|
| Invalid or missing arguments | Return a structured tool error and limit how many times the model may retry supplying them. |
| Unauthorized | Reject the operation; never switch user/tenant or probe other permissions. |
| Resource not found | Return a not-found result per tool contract without leaking out-of-scope data. |
| Transient timeout/network error | Bounded retry if the operation is safe and deadline permits. |
| Action already performed | Use idempotency or transaction status to prevent duplicate execution. |
| Provider does not support tool calling | Use an alternate designed flow or return a capability error; never treat plain JSON text as a tool call. |

Never include stack traces, SQL, tokens, or internal details in tool results sent back to the model. Return just enough information for the model to explain the situation to the user without breaching access boundaries.

## 13. Streaming and Structured Output / Tool Calls

Structured output is easiest to process once the full response arrives, followed by parsing and validation. If streaming chunks, do not treat a DTO as complete until normal stream completion and successful parsing.

In streaming, tool calls may arrive incrementally as deltas for tool names or arguments. Do not execute a tool while arguments are still streaming or before the payload is assembled completely. Rely on Spring AI/provider integration tool-calling orchestration or validate the complete call once assembled.

If a stream cancels or errors mid-way:

- Do not treat partial content as valid structured output.
- Do not execute a tool call with incomplete arguments.
- Do not emit a `complete` status to the UI.
- Record the interrupted attempt and apply retries per policy.

Streaming and tool-calling behavior vary by provider/model and Spring AI version. Test the exact integration you use instead of inferring behavior from another provider API.

## 14. Testing Both Mechanisms Separately

Structured output should have unit tests for:

- Converting valid JSON into a DTO.
- Malformed JSON or missing fields.
- Out-of-domain enum values.
- Oversized strings or lists exceeding limits.
- Nonexistent referenced IDs or out-of-scope references.
- Validly parsed results that violate business rules.

Tool calling should have unit/integration tests for:

- Tools registered with accurate names and descriptions.
- Valid and invalid arguments.
- Model selecting a tool vs. answering directly when no tool is needed.
- Backend blocking unauthorized access even when arguments match the schema.
- Tool timeouts, system errors, and missing resources.
- Retries not duplicating side effects.
- Tool-call round limits and handling oversized tool results.

Example unit test for tool service logic without calling a live model:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class OrderLookupToolsTest {

    @Test
    void returnsStatusFromAuthorizedOrderService() {
        OrderQueryService service = new InMemoryOrderQueryService();
        OrderLookupTools tools = new OrderLookupTools(service);

        OrderStatus result = tools.lookupOrder("ORD-2048");

        assertThat(result).isNotNull();
        assertThat(result.orderId()).isEqualTo("ORD-2048");
    }
}
```

`InMemoryOrderQueryService` is a test fake. Real tests should also cover unauthorized and order-not-found branches. Integration tests against live models should run in controlled environments with dedicated credentials and cost budgets; never assert a single fixed text string because model outputs are non-deterministic.

## 15. Observability and Tracing

For reliable operations, capture tailored telemetry for each mode:

| Telemetry Data | Structured output | Tool calling |
|---|---|---|
| Model/provider and response ID | Yes | Yes, for each model round if returned by provider. |
| Parse/schema outcome | Success, parse failure, validation failure. | Argument parsing outcome and tool schema match. |
| Tool name | Not applicable when no tools are used. | Requested tool name and actual callback invoked. |
| Timing | Model generation and validation. | Model generation, individual tool durations, and total loop time. |
| Token usage/cost | Usage of the generation call. | Usage summed across all model rounds without double counting. |
| Business outcome | Whether DTO passed validation or was rejected. | Tool succeeded, denied, timed out, or executed side effects. |

Do not log sensitive prompts, tool arguments, or tool results in standard logs. Use a correlation ID to link a user request across model calls and tool executions. Keep metric labels low-cardinality; place detailed identifiers in access-controlled logs/traces.

## 16. How to Choose the Right Mechanism

Use these design questions:

1. **Does the application need data in a schema?** Use structured output to convert responses into a DTO.
2. **Does the model need to invoke a specific backend capability?** Register a narrowly scoped tool callback.
3. **Are there side effects?** If yes, add confirmation, authorization, idempotency, and audit trails.
4. **Must the data come from an authoritative live source?** Use a tool/service to query the authoritative system rather than letting the model guess.
5. **Need both?** Use a tool to retrieve data or run an action, then structured output to shape the final result.

| Requirement | Appropriate Mechanism |
|---|---|
| Extract fields from a supplied invoice | Structured output |
| Classify a ticket into an enum | Structured output |
| Look up live order status | Tool calling |
| Fetch inventory from a management system | Tool calling |
| Propose a plan as a DTO awaiting user confirmation | Structured output |
| Send an email via an authorized service | Tool calling with confirmation and audit |
| Look up data and return results in a fixed schema | Combine tool calling and structured output |

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| JSON is returned but no tool runs | Output is merely structured output, not a tool call. | Register callbacks and use the tool-calling API. |
| `.entity(...)` parses cleanly yet data is wrong | Validation or business checks did not run. | Validate the DTO and verify against data sources. |
| Model requests a nonexistent tool | Tool not registered, unclear name/description, or invalid call generated. | Check tool definitions and handle unsupported calls. |
| Tool is called with another user's ID | Backend trusted model-generated arguments. | Read identity from security context and enforce permissions in the service. |
| Tool writes data twice | Retry lacked idempotency or state check. | Use idempotency keys and appropriate transactions. |
| Tool result is too large | Callback returned full dataset instead of required subset. | Limit results, paginate, and filter fields. |
| Tool call truncated in stream | Arguments were incomplete at execution time. | Execute only complete calls after parser/framework assembly. |
| Switching providers breaks tool/schema behavior | Native support and API mapping differ. | Check capabilities and run integration tests for the new model. |

## 18. Extension Point Design Checklist

- [ ] Is the goal generating structured data or requesting execution of a defined backend capability?
- [ ] Does structured output have a clear DTO/schema validated after conversion?
- [ ] Does each tool have a narrow name, description, parameters, and responsibility?
- [ ] Are only tools necessary for the current task registered?
- [ ] Are tool arguments treated as untrusted data?
- [ ] Does the backend independently authenticate identity, tenant, and resource permissions?
- [ ] Do side-effecting tools enforce confirmation, idempotency, and auditing?
- [ ] Are limits set for call rounds, timeouts, concurrency, and tool result size?
- [ ] Are provider, tool, parse, and validation errors classified separately?
- [ ] Does streaming avoid executing tools from incomplete arguments?
- [ ] Do unit tests cover DTO and callback logic, and integration tests verify live provider behavior?
- [ ] Do logs/traces avoid leaking prompts, arguments, or sensitive business data?

Structured output and tool calling are complementary extension points in Spring AI. Structured output shapes the data a model returns; tool calling submits requests for the backend to execute registered functions. By keeping these purposes distinct, validating all data, and retaining execution authority on the backend, Spring Boot applications can build assistants that return consistent results while interacting safely with business systems.
