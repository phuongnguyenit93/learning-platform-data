# Returning CallToolResult and Representing Execution Errors with isError

## 1. Why Design How an MCP Tool Returns Results and Errors?

In the **SPRING_AI_MCP** module, Spring AI helps AI applications work with **tools**, **resources**, and **prompts** through the **Model Context Protocol (MCP)** contract. When implementing an MCP Server, a business method can be published as a tool for a Host to consume via an MCP Client and integrate into Spring AI `ChatClient`.

However, the Server receiving a `tools/call` invocation is only half the job. The other half is **returning a properly structured result** and telling the Client whether that execution actually succeeded.

Suppose the Host asks the Server: "Check the status of order `DH-2048`." There are at least three scenarios:

1. **Successful lookup:** the backend returns status `IN_TRANSIT`; the Server returns a successful `CallToolResult` containing data so the Host can continue the conversation.
2. **The tool executed but failed:** the backend timed out or denied permission to view the order; the Server returns a `CallToolResult` with `isError: true` along with safe error details.
3. **The request was never processed as a valid tool call:** malformed JSON-RPC message, unknown protocol method, or connection-layer failure; the Server/transport returns an error at that corresponding layer.

If the Server returns "Unable to look up" while still marking success, the model may misinterpret it as a valid business result. If the Server turns every business error into a generic JSON-RPC error, the Host has difficulty feeding useful information back to the model to explain or fix arguments.

This lesson in the **Server-Side Tool Implementation and Registration** chapter shows how to design `CallToolResult`, represent execution errors via `isError`, structure Spring AI code, and test both success and failure paths.

## 2. Which Layers Does a Tool Call Pass Through?

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / Spring AI ChatClient
    participant M as AI model
    participant C as MCP Client
    participant S as MCP Server
    participant B as Business service
    U->>H: Ask status of DH-2048
    H->>M: Question + tool descriptions
    M-->>H: Proposes calling orders.lookup
    H->>C: ToolCallback with arguments
    C->>S: JSON-RPC tools/call
    S->>S: Authenticate and validate input
    S->>B: Look up order
    alt Success
        B-->>S: Order data
        S-->>C: CallToolResult, isError=false
    else Execution error
        B-->>S: Timeout / denied
        S-->>C: CallToolResult, isError=true
    end
    C-->>H: Tool result
    H->>M: Feed appropriate info into conversation
    M-->>H: Answer grounded in result
    H-->>U: User response
```

Roles to distinguish:

| Component | Responsibility |
| --- | --- |
| **MCP Server** | Publishes tools, enforces permissions, calls business logic, constructs `CallToolResult`, and accurately reflects success/failure. |
| **MCP Client** | Sends `tools/call`, receives JSON-RPC, reads `CallToolResult`, and handles transport/protocol errors. |
| **Host** | Governs which tools the model may use, applies retry/confirmation policies, and decides what data is fed back to the model or UI. |
| **Spring AI `ChatClient`** | Interacts with the model and the `ToolCallback` loop; by itself it is not a protocol-level MCP Client. |
| **Business backend** | Accesses data, enforces object-level authorization, and guarantees consistency and operational correctness. |

**The model only proposes tool calls.** The Server must neither assume arguments from the model are valid nor treat model-generated text as proof of user identity or permissions.

## 3. Shape of `CallToolResult`

MCP uses JSON-RPC 2.0 for methods like `tools/list` and `tools/call`. The tool output lives in the `result` field of the JSON-RPC response.

Example call:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "tools/call",
  "params": {
    "name": "orders.lookup",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

A minimal successful response:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order DH-2048 is currently in transit."
      }
    ],
    "isError": false
  }
}
```

Inside `CallToolResult`:

- **`content`**: list of result content blocks. The most common type is `{"type":"text","text":"..."}`; supporting MCP versions also support other types such as image, audio, or resource.
- **`isError`**: indicates **whether tool execution failed**. When `true`, the Host should treat it as an error result. In versions where this field is optional, omission typically means non-error; when designing examples and tests, explicitly include `true` or `false` if the API supports it.
- **`structuredContent`**: optional in versions supporting structured results; holds a JSON object that can be constrained by the tool's `outputSchema`.
- Extended fields or extra metadata depend on the negotiated **MCP/SDK version**; never invent arbitrary fields expecting every Client to understand them.

`CallToolResult` is the **result data of a single tool invocation**. It differs from the tool description returned by `tools/list`: the tool description defines name, parameters, and schema, whereas `CallToolResult` reports what actually happened during the call.

### 3.1. Structured Results

For an order lookup tool, the Server can return `structuredContent` alongside text so Clients can handle both:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:30:00Z\"}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:30:00Z"
    },
    "isError": false
  }
}
```

Here `content[0].text` is a **serialized JSON string**, while `structuredContent` is a **JSON object**. The two values must be consistent; never let text say `DELIVERED` while structuredContent says `IN_TRANSIT`.

When the MCP version publishes an `outputSchema`, the application must ensure `structuredContent` conforms to that schema. How Spring AI maps a Java DTO to `structuredContent` or `content` depends on the Spring AI/MCP SDK version; **returning a DTO does not guarantee structured output across all versions**.

## 4. Execution Errors: How to Return `isError: true`

An execution error occurs when **the Server properly received a call for an existing tool**, but the tool failed to produce a successful business outcome. Examples:

- The order service timed out.
- Input data violated business rules.
- The caller lacked sufficient permissions to view the resource.
- Data could not be written due to a state conflict.
- The tool ran, but an external system rejected the operation.

In cases representable as a tool outcome, the Server returns a `CallToolResult` with **`isError: true`** and at least one content block helping the Host understand the error safely.

Backend timeout example:

```json
{
  "jsonrpc": "2.0",
  "id": 43,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_SERVICE_TIMEOUT: Unable to look up the order right now. Please try again later."
      }
    ],
    "isError": true
  }
}
```

Here JSON-RPC **still carries a `result` field** because the tool invocation was processed and returned a **tool error result**. What matters is not the HTTP status or having the word "ERROR" in the text, but the **`isError: true` flag**.

### 4.1. Why Not Return Error Text with `isError: false`?

Anti-example:

```json
{
  "jsonrpc": "2.0",
  "id": 43,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ERROR: Cannot access database"
      }
    ],
    "isError": false
  }
}
```

This is a misleading contract: at the metadata level the tool is marked successful, while the payload claims failure. A Client relying strictly on `isError` may misprocess the result; the model may summarize the error as ordinary data.

Design rule: **if business logic cannot produce a successful outcome, reflect the true status**, instead of embedding the word "error" inside a string returned as success.

### 4.2. What Should Error Content Include?

Useful error content should include:

| Element | Example | Benefit |
| --- | --- | --- |
| **Stable error code** | `ORDER_SERVICE_TIMEOUT` | Host classifies errors without parsing prose. |
| **Safe message** | "Unable to look up right now." | Users understand the situation without exposing internal systems. |
| **Retryability** | `retryable: true` per app contract. | Host applies conditional retry policies. |
| **Non-sensitive context** | `correlationId` | Aids log tracing without exposing secrets. |
| **Actionable remediation hint** | "Verify the order ID." | Model/Host knows what information to request next. |

MCP **does not mandate** top-level fields like `ORDER_SERVICE_TIMEOUT`, `retryable`, or `correlationId` on `CallToolResult`. These are **application-level conventions**: they can be expressed inside a JSON text block or in a dedicated error structure supported by the contract/SDK. If using `structuredContent` for errors, verify compatibility with `outputSchema`, the spec version, and real Clients.

Example of a **text block containing JSON describing the error**, still conforming to `TextContent`:

```json
{
  "jsonrpc": "2.0",
  "id": 44,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"code\":\"ORDER_SERVICE_TIMEOUT\",\"message\":\"Service is temporarily unavailable\",\"retryable\":true,\"correlationId\":\"req-7d12\"}"
      }
    ],
    "isError": true
  }
}
```

Messages and error codes must be consistent, version-friendly, and free of stack traces, passwords, tokens, or internal SQL queries.

## 5. Distinguishing Execution Errors from JSON-RPC and HTTP Errors

This is the most important boundary in this lesson. **A `tools/call` invocation can return a tool error via `result.isError: true`**, whereas **a protocol error** can be represented via the JSON-RPC `error` field, and a **transport error** can prevent the Client from receiving any JSON-RPC response at all.

```mermaid
flowchart TD
    A[MCP Client sends tools/call] --> B{Message received and parsed?}
    B -->|No| C[Transport or JSON-RPC error]
    B -->|Yes| D{Tool exists and call valid?}
    D -->|No| E[Dispatch/schema error per SDK and protocol]
    D -->|Yes| F[Run business logic]
    F --> G{Business logic succeeded?}
    G -->|Yes| H[CallToolResult: isError=false]
    G -->|No| I[CallToolResult: isError=true]
    C --> J[Host handles connection / protocol]
    E --> J
    H --> K[Host reads success data]
    I --> L[Host reads tool error and decides recovery]
```

| Scenario | Example | Handling Layer | Typically Appropriate Outcome |
| --- | --- | --- | --- |
| **Invalid JSON-RPC** | Missing `method`, syntax error. | Protocol/SDK. | JSON-RPC `error` per specification. |
| **Unknown MCP method** | Calling `orders.lookup` as a JSON-RPC method instead of `tools/call`. | Protocol/dispatch. | JSON-RPC `error` (e.g., method not found). |
| **Unpublished tool** | `params.name` references a wrong tool name. | Tool dispatch. | Error per SDK/spec mechanism, never fake a success result. |
| **Invalid arguments** | Missing `orderId` or wrong type. | Schema/handler check. | Rejected per contract; may appear as dispatch error or execution error depending on where caught. |
| **Backend timeout** | Service fails to respond in time. | Tool execution. | `CallToolResult` with `isError: true`, if transport remains intact. |
| **Business rule violation** | Illegal order state transition. | Tool execution. | `CallToolResult` with `isError: true`. |
| **Missing HTTP auth** | Invalid token or caller blocked before MCP call. | Transport/security. | HTTP 401/403 or corresponding security error. |
| **Lost connection** | STDIO process exited or HTTP timed out. | Transport. | Client receives connection error; may have no `CallToolResult`. |

Example of a JSON-RPC error when the method does not exist:

```json
{
  "jsonrpc": "2.0",
  "id": 45,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

In this example **there is no `result`**, so `isError` cannot and need not be attached to the response. When dispatch or validation errors occur, specific error codes depend on the SDK/spec; **do not map every business error to `-32601` or `-32602`**.

If an HTTP Server returns `401` before allowing MCP calls, that is a transport authentication decision. Never craft a fake successful tool response saying "not logged in" in text to bypass security mechanisms.

## 6. Designing the Tool Contract Before Implementation

The `orders.lookup` tool should have a clear name, description, input schema, and result format. Example metadata element in a `tools/list` response:

```json
{
  "name": "orders.lookup",
  "description": "Look up the status of an order the caller is permitted to view",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Order ID to look up"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"},
      "status": {
        "type": "string",
        "enum": ["PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
      },
      "updatedAt": {"type": "string", "format": "date-time"}
    },
    "required": ["orderId", "status", "updatedAt"],
    "additionalProperties": false
  }
}
```

`outputSchema` applies when **the MCP and SDK versions support structured output**; the example above represents the desired contract, without guaranteeing every Spring AI release generates it automatically from a Java DTO.

A practical contract design must clarify:

1. **Success**: which fields are always present, what units and timezone apply, and what enum values mean.
2. **Business errors**: which stable error codes exist; whether the Client should fix input, prompt for authentication, or suggest retrying.
3. **Access control**: whether the Server may reveal that an order exists when the caller lacks permission.
4. **Retries**: read-only `orders.lookup` can be retried more safely than `orders.create`; write operations need dedicated idempotency.
5. **Compatibility**: whether older Clients reading only `content` still receive necessary details.
6. **Result size**: for large payloads, whether a `resource_link` should be returned to access a separate resource.

### 6.1. Designing Error Messages Without Leaking Data

For an order lookup tool, "order does not exist" and "order belongs to another user" may need to share **the same public message**, depending on policy against revealing resource existence. Internal logs can capture more specific causes while masking sensitive details.

Responding "I could not find an order you are authorized to access" may be safer than revealing another user's order ID and owner. `isError: true` still properly reflects the failure.

## 7. Implementing `@Tool` in a Spring AI MCP Server

### 7.1. Java Pattern with `MethodToolCallbackProvider`

A common pattern in Spring AI is annotating business methods with `@Tool` and registering the tool object via `ToolCallbackProvider`. Condensed example:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMcpToolsConfig {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }

    @Bean
    OrderTools orderTools(OrderService service) {
        return new OrderTools(service);
    }

    public record OrderLookupResult(
            String orderId,
            String status,
            String updatedAt) {
    }

    public static class OrderTools {
        private final OrderService service;

        public OrderTools(OrderService service) {
            this.service = service;
        }

        @Tool(description = "Look up the status of an order the caller is permitted to view")
        public OrderLookupResult lookupOrder(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId must not be blank");
            }
            return service.findVisibleOrderForCurrentUser(orderId);
        }
    }
}
```

`OrderService` in the example is a **hypothetical business service**; you must implement `findVisibleOrderForCurrentUser`, ensure caller identity reaches the processing context properly, and supply needed dependencies/beans. This example focuses on **tool registration**, not a full build-ready app.

What to understand accurately:

- `@Tool` tells Spring AI which methods can serve as tools.
- `MethodToolCallbackProvider` provides `ToolCallback` instances for MCP Server integration per starter/release capabilities.
- Spring AI/MCP SDK determines **how return values or exceptions map** from callbacks to `CallToolResult`.
- **Returning a Java DTO does not guarantee every release places it in `structuredContent`; throwing an exception does not guarantee `isError: true` across all adapters.** Verify the API and exact behavior of your version.

### 7.2. When Exact Control Over `isError` Is Needed

If your contract requires every business error to become `CallToolResult(isError=true)`, choose **the MCP Java SDK's direct tool/handler registration mechanism** or a tool-result API **officially supported by your current Spring AI version**.

Pseudocode illustrating the mapping idea at the Server boundary:

```text
function handleLookupTool(arguments, caller):
    try:
        orderId = validate(arguments.orderId)
        authorize(caller, orderId)

        order = orderService.lookup(orderId)

        return CallToolResult(
            content = [TextContent(
                "Order " + order.id + " currently has status " + order.status
            )],
            isError = false
        )

    catch PermissionDenied:
        return CallToolResult(
            content = [TextContent(
                "No accessible order found."
            )],
            isError = true
        )

    catch OrderServiceTimeout:
        return CallToolResult(
            content = [TextContent(
                "ORDER_SERVICE_TIMEOUT: Temporarily unable to look up."
            )],
            isError = true
        )
```

This is **pseudocode** illustrating the error boundary, not compilable Java or builder syntax for a specific MCP SDK. `CallToolResult` APIs, constructors, and builders can differ across releases. When using the SDK directly:

1. Check the handler signature required by the SDK and the `CallToolResult` type of that release.
2. Map successful values to appropriate content, setting success status per contract.
3. Catch **expected business errors** to return `isError: true` with controlled messages.
4. Let protocol, transport-auth, and initialization errors be handled at **their proper layers**.
5. Never swallow all exceptions or turn them into success text; log unexpected errors to internal observability and avoid exposing stack traces to Clients.

### 7.3. Pattern to Avoid: Turning Errors into Success Strings

```java
@Tool(description = "Look up order")
public String lookupOrder(String orderId) {
    try {
        return orderService.lookup(orderId).toString();
    } catch (Exception ex) {
        return "ERROR: " + ex.getMessage();
    }
}
```

In this pattern, the callback **returns a normal string** even when an error occurs. Many mapping layers treat this as a successful result; moreover `ex.getMessage()` can leak DB details, system structure, or sensitive data.

A sound fix is classifying exceptions, sanitizing error messages, and using a mapping/handler layer that can **explicitly emit `isError: true`**, rather than returning `"ERROR: ..."` as a data value.

## 8. Designing an Error Classifier for MCP Tools

In real services, not every exception has the same recovery path. If every error returns "Unknown error", the Host cannot decide whether to re-prompt the user, ask for login, or report temporary unavailability.

| Error Category | Example | Suggested App Code | Handling Strategy |
| --- | --- | --- | --- |
| **Invalid input** | Empty `orderId`, wrong format. | `INVALID_ORDER_ID` | Ask to fix input; do not retry with same arguments. |
| **Unauthorized** | Caller accesses an out-of-scope order. | `ORDER_NOT_ACCESSIBLE` | Block and return generic message; leak no data. |
| **Not found** | Order does not exist within caller scope. | `ORDER_NOT_FOUND` or merged message per policy. | Do not fabricate order; optionally ask to double-check ID. |
| **Business conflict** | Cannot cancel a delivered order. | `ORDER_STATE_CONFLICT` | State the actionable business precondition. |
| **Transient error** | Backend timeout / service unavailable. | `ORDER_SERVICE_TIMEOUT` | Consider bounded retries for read-only operations. |
| **Rate limit** | System throttled due to rate limiting. | `RATE_LIMITED` | Follow Server backoff/guidance; avoid rapid retries. |
| **Unexpected error** | Null pointer, library crash. | `INTERNAL_TOOL_ERROR` | Safe public message; detailed internal log for investigation. |

These codes are **example naming conventions**, not standard error codes defined by MCP. For business rules with side effects, also determine whether to require **confirmation** and an **idempotency key**.

### 8.1. Retries Must Account for Tool Semantics

**Order lookup** is usually read-only and safe for bounded retries if the backend times out. **Creating an order, transferring funds, sending email, or deleting files** may already have completed before the Client received an error. If a write call loses its response, the Host must query state and rely on idempotency before deciding to retry.

`isError: true` only states that **the invocation did not report tool-level success**; it does not prove a side-effecting action did not occur. Even when the transport times out without any `CallToolResult`, business state may still have changed.

### 8.2. Errors During Streaming or Process Termination

If an MCP Server over STDIO exits or an HTTP connection drops **before returning a result**, the Client observes a transport error instead of receiving `isError: true`. A Server cannot guarantee returning a `CallToolResult` when the transport channel is lost.

For Servers supporting streaming or long-running tasks, manage timeouts, cancellation, committed state, and result/notification delivery strictly per **the MCP/SDK spec** in use.

## 9. `isError` and Structured Output: Avoiding Mixing Two Contracts

In some MCP versions, a tool can publish an `outputSchema` and return structured data in `structuredContent`. Typical success format:

```json
{
  "jsonrpc": "2.0",
  "id": 52,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"DELIVERED\"}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "DELIVERED"
    },
    "isError": false
  }
}
```

If the tool fails, never **forge a fake success object** just to populate `orderId` and `status`. Instead, explicitly design the error contract per your MCP version's capabilities: usually a `CallToolResult` with `isError: true` and explanatory text; if structured errors are needed, verify how `outputSchema` and the SDK handle error cases.

Document clearly in tool specs:

- Which schema applies to **successful results**.
- What codes, messages, or structures **tool errors** use.
- Clients should inspect `isError` before reading success fields.
- If serialized JSON is placed in `content` for legacy Client compatibility, values must match `structuredContent`.

A `resource_link` can be placed in `content` when a tool produces a document or references a related resource. However, a link does not automatically grant access; when the Client reads the resource, the Server/resource handler must enforce authorization separately.

## 10. Security and Non-Leaking Error Handling

Designing error results is part of the **MCP Server security surface**. Technical failures can leak information if raw `exception.getMessage()` or stack traces reach tool output.

Practical principles:

1. **Minimize public error details:** return helpful messages without exposing database names, connection strings, SQL, internal paths, or tokens.
2. **Enforce permissions in Server/service:** a Host seeing the tool list does not mean callers may access every resource.
3. **Do not trust model parameters:** JSON Schema validates shape, while ownership, permissions, and business preconditions must be checked separately.
4. **Do not treat tool outputs as instructions automatically:** content from tools/resources may contain prompt injection; the Host must treat it as untrusted data.
5. **Keep correlation IDs safe:** trace IDs aid operations, but must never be secrets or embed user data.
6. **Bound error content size:** multi-page stack traces waste tokens and may expose implementation internals.
7. **Control retries:** limit attempts, apply backoff and timeouts, and base policy on tool idempotency.
8. **Support localizable messaging:** use stable error codes for machine handling, while user-facing wording can be in Vietnamese or another language.

For example, instead of "SQLIntegrityConstraintViolationException at 10.0.4.8:5432, table users_orders", the Server can return "`ORDER_STATE_CONFLICT`: Cannot perform operation in the order's current state", paired with a `correlationId` for internal log lookup.

## 11. Testing `CallToolResult` Without an LLM Yet

Test using an MCP Client/test harness matching your configured **transport and protocol version**. Most of this contract can be verified via direct calls without running a model. Only after validating the Server should you test mapping results into Spring AI `ChatClient`.

| Test Case | Action | Expectation |
| --- | --- | --- |
| **MCP initialization** | Send `initialize`, complete `notifications/initialized`. | Valid protocol version/capabilities before calling tools. |
| **Tool discovery** | Call `tools/list`. | Accurate name, description, `inputSchema`, and `outputSchema` if supported. |
| **Success** | Call with valid, authorized `orderId`. | JSON-RPC returns `result.content`, `isError: false` or non-error equivalent. |
| **Blank input** | Send `orderId: ""`. | Rejected per contract; backend performs no bad lookup. |
| **Unauthorized** | Access out-of-scope order. | Blocked; if tool error, `isError: true` with no data leaked. |
| **Backend timeout** | Have service throw controlled timeout error. | `CallToolResult` has `isError: true` if channel open; no fake success. |
| **JSON-RPC error** | Send non-existent method. | JSON-RPC `error`, not confused with `result.isError`. |
| **Transport loss** | Kill STDIO process or drop HTTP. | Client receives connection error; Host handles missing outcome. |
| **Structured result** | Successful tool returns `structuredContent`. | Matches `outputSchema` if published by Server; text fallback consistent. |
| **Oversized content** | Return multi-MB text. | System caps size or switches to valid resource; does not hang Host. |
| **Security leak** | Have exception contain fake token. | Public tool output/logs never expose the token. |
| **Side effects** | Call write tool then simulate lost response. | Host avoids blind retry; checks idempotency and state. |
| **`ChatClient` integration** | Model proposes tool and receives error result. | Host conveys error without hallucinating business success. |

### 11.1. Independent JSON Payload Verification

Response-checking pseudocode:

```text
response = mcpClient.callTool("orders.lookup", { orderId: "DH-2048" })

if transportOrProtocolError(response):
    reportConnectionOrProtocolFailure()
else:
    result = response.result

    assert result.content is an array
    if result.isError == true:
        assert result.content has a safe, useful error message
        assert no secret is present
        handleToolFailure(result)
    else:
        assert result has the expected success content
        if structuredContent is supported:
            validateAgainstOutputSchema(result.structuredContent)
        handleToolSuccess(result)
```

This is **test pseudocode**, not runnable Java API. Add tests verifying **actual server responses**, not merely unit tests on a custom mapper you wrote. This matters especially with Spring AI starters, because the adapter layer may dictate how exceptions translate into MCP.

### 11.2. Testing Differences Between STDIO and HTTP

- **STDIO:** ensure stdout carries only MCP messages with no app banners/logs; separate process/EOF failures from `CallToolResult(isError=true)`.
- **HTTP:** verify endpoint/transport, session ID and protocol version when required by spec version, 401/403 auth, timeouts, and JSON/SSE response handling.
- **Both:** verify `tools/list`, `tools/call`, business errors, schemas, and access control consistently; never assume switching transports alters the meaning of `isError`.

## 12. Observability and Diagnosing Errors at the Right Layer

When tracing a tool call, **non-sensitive** fields to log include Server name, tool name, correlation ID, success/failure flag, error category, execution duration, negotiated MCP version, and backend latency.

Metrics can be divided into three groups:

| Metric / Log | Purpose | Example |
| --- | --- | --- |
| **Transport/protocol failures** | Know when requests fail to yield valid MCP results. | Expired session, HTTP 404/401, STDIO closed, initialize failed. |
| **Tool execution failures** | Know when handlers ran but failed to complete business work. | `orders.lookup` returns `isError: true`. |
| **Tool business outcomes** | Track non-error business outcomes. | An order with status `CANCELLED` is still a **successful** lookup result. |

Note: an order having status `CANCELLED` does not mean **the tool failed**. `isError` reports **success of the lookup operation**, not whether the order's business state is desirable. This distinction is critical when building dashboards and retry policies.

Do not log full arguments or tool results if they contain personal info, document bodies, tokens, or internal data. For diagnostics, rely on trace IDs, error codes, and sanitized fields.

## 13. Hands-On Exercises

### Exercise 1. Classify Three Responses

Consider three cases:

- A. `{"result":{"content":[{"type":"text","text":"Order cancelled"}],"isError":false}}`.
- B. `{"result":{"content":[{"type":"text","text":"Unable to access service"}],"isError":true}}`.
- C. `{"error":{"code":-32601,"message":"Method not found"}}`.

Explain which scenario is **tool execution success**, which is **tool failure**, and which is **protocol error**. Why can "Order cancelled" still be a successful tool result?

**Hint:** A is a successful lookup returning business status; B is an execution error represented by `isError`; C is a JSON-RPC error with no `CallToolResult`.

### Exercise 2. Fix the `catch (Exception)` Anti-Pattern

A `@Tool` catches every exception and returns `"ERROR: " + ex.getMessage()` as an ordinary string. Propose how to distinguish input errors, permission errors, and backend errors; explain where `CallToolResult(isError=true)` should be constructed in your SDK.

**Hint:** handle expected business errors in a handler/adapter layer supporting error representation rather than returning a plain string. Unexpected errors are logged safely, and public messages hide internal details.

### Exercise 3. Design a Retryable Error

An `inventory.check` tool calling a warehouse API times out after 3 seconds. Design a `CallToolResult` with `isError: true`, code `INVENTORY_TIMEOUT`, a clear Vietnamese message, and safe classification info. Explain why the Host must not retry indefinitely.

### Exercise 4. Write Tool Loses Response

The `orders.create` tool may have written the order to the database, yet the HTTP connection dropped before the Client received the response. Should `isError: true` be used to claim "the order was not created"? Explain how to use an idempotency key and a status-check tool.

**Hint:** missing response does not prove business failure; verify whether the transaction committed before re-invoking.

### Exercise 5. Structured Output and Data Permissions

The Server publishes an `outputSchema` with `orderId`, `status`, `updatedAt`; the tool returns schema-valid `structuredContent` belonging to another account. Is this result considered valid? Why do JSON Schema and `isError` not replace authorization?

**Hint:** structural validity can still violate security; the Server must block unauthorized access before returning data.

## 14. Takeaways

In MCP, **tool execution results** are returned via `CallToolResult`, typically inside the JSON-RPC `result` field. `content` holds data blocks, `structuredContent` carries structured data when supported by the version, and **`isError: true`** states that the tool encountered an execution error. **JSON-RPC `error`** and **transport errors** belong to separate layers and must be handled independently.

When building an MCP Server with Spring AI, register tools through the mechanism supported by your release, enforce authorization in the business layer, and verify **how the actual adapter maps return values/exceptions to `CallToolResult`**. All public errors must be concise, safe, and classifiable; never expose secrets or return fake success data. Test directly with an MCP Client before wiring results into `ChatClient`, and verify that the Host still distinguishes tool success, tool failure, and connection failures.
