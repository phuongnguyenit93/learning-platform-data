# Distinguishing Protocol Errors, Transport Failures, and Tool Execution Error Results

In a Spring AI MCP application, a tool call can fail because **the message could not be delivered**, because **the message is invalid under MCP/JSON-RPC**, or because **the tool was invoked but did not succeed**. All three cases may appear on the user's screen as "unable to look up order", yet they carry distinct technical meanings and require different handling.

This lesson belongs to the **Protocol Contract and Version Compatibility** chapter of module **SPRING_AI_MCP**. This knowledge supports implementing MCP Servers and Clients with Spring AI and the MCP Java SDK, integrating tools into `ChatClient`, choosing transports, enforcing access control, and designing failure tests. In particular, upgrading the MCP Java SDK or Spring AI Starter can shift where exceptions surface, so you must classify errors by the **observable contract** rather than relying solely on a single library's exception message.

## 1. Three Failure Layers on the Same Tool-Calling Path

Suppose a user asks: "What is the status of order DH-42?". The application uses `ChatClient` paired with an MCP Client to invoke `lookup_order_status` exposed by an MCP Server. The path spans multiple layers:

```mermaid
flowchart LR
    A["User"] --> B["Spring AI ChatClient<br/>ToolCallback"]
    B --> C["MCP Java SDK<br/>Client"]
    C <-->|"Transport:<br/>STDIO / HTTP"| D["MCP Java SDK<br/>Server"]
    D --> E["Tool handler<br/>OrderService"]
    E --> F["Database / API"]
    T["TRANSPORT FAILURE<br/>Unable to send/receive valid message"] -.-> C
    P["PROTOCOL ERROR<br/>JSON-RPC error"] -.-> D
    R["TOOL ERROR RESULT<br/>CallToolResult.isError=true"] -.-> E
```

Three states to distinguish:

| Layer | Definition | Typical Signal on the MCP Interface | Example |
| --- | --- | --- | --- |
| **Transport failure** | Client and Server cannot exchange a complete MCP message, or the connection/session fails at the transport layer | Connection exception, timeout, HTTP response without a valid MCP message, dead STDIO process | `Connection refused`, `broken pipe`, proxy returning 502 |
| **Protocol error** | Error response per the protocol contract: JSON-RPC message has an `error` field instead of `result`; failure at the request/method/parameter/capability level | `{"jsonrpc":"2.0","id":7,"error":{...}}` | Unsupported method, request violating schema |
| **Tool execution error result** | `tools/call` receives a **valid JSON-RPC result**, yet the tool execution outcome has `isError: true` | `{"jsonrpc":"2.0","id":7,"result":{"content":[...],"isError":true}}` | Order system temporarily unable to process the query |

**Critical distinction:** `isError: true` is a **status inside the tool-call result**, not an `error` field at the JSON-RPC layer. A failed tool result can still be delivered cleanly over MCP, whereas a transport failure may prevent the Client from receiving any JSON-RPC message at all.

Also avoid equating a **business notice** with a **tool error**. For example, "order DH-99 does not exist" may be a valid business result (`isError: false` or `isError` omitted) if the tool's contract defines a not-found lookup as a normal outcome.

## 2. One Call, Three Wire Outcome Shapes

Consider the same MCP call:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "DH-42"
    }
  }
}
```

The `id` field correlates the response with the request, `method` specifies the operation, and `params` holds the tool name and arguments. The tool name, `arguments` schema, and execution capability must be advertised/registered by the Server. The JSON snippets below illustrate the contract and do not require a specific Spring AI version to understand.

### 2.1. Success: JSON-RPC Result Containing Valid Output

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-42\",\"status\":\"SHIPPING\"}"
      }
    ],
    "isError": false
  }
}
```

Because the response has `result`, this is a successful JSON-RPC response. Inside it, `isError: false` indicates the tool succeeded under the Server's contract. The Client can pass the content to Spring AI so the model can compose an answer; application code must still validate the appropriateness of data, especially when results originate from external sources.

### 2.2. Protocol Error: JSON-RPC Error

Suppose the Client sends a malformed parameter type, causing the Server to reject the request before executing the tool:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "reason": "arguments.orderId must be a string"
    }
  }
}
```

This is a **JSON-RPC error**: the error message contains the `error` object, where `code` and `message` describe the request problem; `data` is optional. `-32602` is the standard JSON-RPC code for invalid parameters. Requests rejected during validation generally should not be interpreted as business failures from `OrderService`.

Note: exactly which validations happen at the protocol layer versus inside the tool handler depends on how the Server registers handlers and how the SDK/Starter maps exceptions. The example above deliberately depicts a case where **the Server returned a JSON-RPC error**; it does not claim every validation failure in every implementation must return `-32602`.

### 2.3. Tool Error Result: JSON-RPC Result with isError

Suppose the request is valid and the tool is selected, yet the orders API is experiencing an outage:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to look up order status at this time."
      }
    ],
    "isError": true
  }
}
```

Here **the protocol delivered the result successfully**, but **the tool's task failed**. The Client receives a tool-call result object with the `isError` flag; the host can supply safe error details to the model, trigger a controlled retry, or respond directly to the user.

`isError: true` is not a JSON-RPC error code. Therefore, any rule along the lines of "if JSON-RPC `result` is present, the business operation succeeded" is wrong.

### 2.4. Transport Failure: Potentially No JSON-RPC Response

With a Server deployed over HTTP, the Client may encounter:

```text
POST https://mcp.example.internal/mcp
→ TCP connection timeout
→ No JSON-RPC response received for id = 7
```

Or when the Server runs over STDIO:

```text
Host launches: java -jar orders-mcp-server.jar
→ Subprocess exits before returning a response
→ Client receives EOF / broken pipe
```

This is evidence that **the transport channel did not complete the exchange**, not proof that the tool never ran. If the connection drops after the Server has written data, the Client still does not know whether side effects occurred. That is why you must never automatically retry every write tool.

## 3. Protocol Errors: Reading JSON-RPC Errors and MCP Context Correctly

MCP uses JSON-RPC 2.0 for requests, responses, and notifications. A response with `error` reflects that the request could not be completed as a normal result under that contract. Common standard JSON-RPC codes:

| Error Code | Standard Name | Meaning | Resolution |
| --- | --- | --- | --- |
| `-32700` | Parse error | Unable to parse JSON | Check encoder, framing, and raw payload |
| `-32600` | Invalid Request | Invalid request structure | Fix JSON-RPC shape, `id`, `method`, or required fields |
| `-32601` | Method not found | Called method is unrecognized/unsupported | Check capabilities, method name, protocol version |
| `-32602` | Invalid params | Method parameters are invalid | Cross-check schema and MCP API contract |
| `-32603` | Internal error | Internal error in the JSON-RPC handling layer | Inspect Server and SDK logs; do not guess business causes from this code |

Beyond standard codes, MCP implementations may use specialized error codes; never guess the meaning of an unknown code merely by looking at the negative number. JSON-RPC errors may be surfaced as exceptions in the MCP Java SDK, while the Spring AI adapter may log or map them according to the error-handling mechanism of the active version. **Verify the wire payload or actual error type, rather than reading only the outermost exception string.**

Causes tied to the MCP contract include:

- **Out-of-order lifecycle:** Client has not initialized a valid session yet called a method restricted to ready sessions.
- **Unsupported method/capability:** Client calls a method unsupported by the Server or negotiated protocol version.
- **Invalid parameters:** field names, data types, schema, or arguments fall outside the published contract.
- **Version mismatch:** Client and Server assume incompatible capability sets or payload shapes.
- **Missing method vs. missing tool:** distinguish the MCP method (e.g., `tools/call`) from the tool name inside the method (e.g., `lookup_order_status`). The exact error code when a tool name does not exist depends on the contract and Server implementation; do not conflate the two kinds of names.

**Handling rule:** if the Client sent a contract-violating request, retrying the exact same payload rarely helps. Fix the request, synchronize tool definitions, or verify version compatibility. If the Server returns an internal error, retry only under a policy that accounts for operation type and potential side effects.

## 4. Transport Failures: STDIO, HTTP, and Connection Exceptions

Transport is the carrier moving MCP messages between Client and Server. It does not determine the business semantics of tools.

### 4.1. STDIO: Issues in Process Lifecycle and I/O Streams

In the STDIO model, the host application typically spawns the MCP Server as a child process. Common failure situations:

- Wrong launch command or missing JAR file.
- Missing environment variables causing the process to fail to start or exit early.
- Server prints arbitrary logs, banners, or text to `stdout`, corrupting the JSON-RPC message stream.
- Process crashes or is killed while the Client is waiting for a response.
- Reader/writer streams close, causing EOF, `broken pipe`, or timeout.

With STDIO, reserve `stdout` strictly for protocol messages and send application logs to `stderr` or an appropriate logging backend. A JSON-RPC message corrupted by extraneous output may raise a **parse error** stemming from a transport-layer root cause; record both the visible symptom and the cause that broke the stream.

### 4.2. HTTP: Distinguishing HTTP Status from JSON-RPC Payload

With Streamable HTTP, a single request has two layers to observe: **HTTP status/headers** and the **JSON-RPC body** when present. An HTTP code alone is insufficient to classify every case as a protocol error or a tool error.

| HTTP Observation | Initial Assessment | Action to Take |
| --- | --- | --- |
| Timeout, DNS/TLS error, connection reset | No complete MCP response received; transport/network | Check network, TLS, proxy, Server, and deadlines |
| HTTP 401 or 403 from gateway before MCP handling | HTTP/auth layer denied access | Check tokens, permissions, and policies; do not tweak prompt/model |
| HTTP 404 due to wrong endpoint or invalid HTTP session | Path/session issue at HTTP transport | Verify endpoint, session headers, Client/Server config |
| HTTP 502/503 without valid JSON-RPC response | Proxy/upstream/Server availability issue | Inspect gateway logs and Server health; consider safe retry |
| HTTP returns valid JSON-RPC response with `error` | **Protocol error** expressed in JSON-RPC | Classify from `error.code`; also record HTTP status for tracing |
| HTTP returns valid JSON-RPC response with `result.isError: true` | **Tool error result** | Handle per tool contract and business policy |
| HTTP accepts notification and returns no JSON-RPC response | Potentially **contract-compliant** behavior | Verify message type, version, and transport rules; do not falsely flag as timeout |

You must inspect **status, headers, and body together**. For example, an HTTP response with an error status whose body still contains a valid JSON-RPC error can convey **two layers of information**: HTTP reports failure while JSON-RPC explains why the request was rejected. Depending on the protocol/transport version, how the Server wraps responses may differ.

MCP has evolved its transports, with HTTP+SSE used in many older systems and Streamable HTTP adopted in later releases. When migrating transports, update both sides, the endpoint, headers/sessions, and authentication mechanisms according to the deployed version.

### 4.3. The Timeout Trap: Not Knowing Whether the Tool Executed

Suppose the `refund_payment` tool writes a refund request and then the connection drops. The Client sees a timeout, yet the Server may have already finished processing. Re-sending the same operation without an idempotency key or status check can issue two refunds to the user.

For **write/delete/payment** operations, when a timeout or disconnection happens, you should:

1. Record the business identifier, request/correlation ID, and timestamp while avoiding sensitive content.
2. Query processing status using a **read-only** API/tool if possible.
3. Retry only if an idempotency key or verification mechanism confirms the earlier operation did not succeed.
4. Inform the user that status is being verified when sufficient evidence is unavailable.

Even for read-only operations, retries should have bounded attempt counts, exponential backoff, and an overall timeout to avoid amplifying load on an already overloaded Server.

## 5. Tool Errors: Separating Failures from Business Data

When an MCP Server executes a tool, the returned result may carry `isError: true`. This is a useful channel for situations where **the tool was dispatched**, such as a temporarily unavailable backend service, business validation failure, or an exception caught and converted by the tool handler into a controlled error result.

However, three situations are commonly misunderstood:

1. **"Order does not exist" is not necessarily an error.** If the tool is defined as a lookup returning `NOT_FOUND` when no record exists, that may be a successful `result`; the host should present the exact business outcome.
2. **A tool returning `isError: true` does not guarantee the handler avoided side effects.** It only reflects the result returned by the Server. Failure could have happened after a write step or in a subsequent processing stage.
3. **A handler throwing an exception does not guarantee the Server will produce `isError: true`.** Exception mapping behavior can be governed by the SDK, Starter, tool adapter, and error-handler configuration. If you want the Server to return a tool error result per contract, design and test that behavior explicitly.

Example payload of a controlled business error:

```json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Warehouse logistics data is unavailable for this region. Please try again later."
      }
    ],
    "isError": true
  }
}
```

The `text` portion must be safe to pass through the client/model; never place SQL stack traces, internal URLs, API keys, or other tenants' data into error results. When detailed diagnostics are needed, keep them on the Server and link them via an internal correlation ID.

### Comparing Which Actor Can Fix Which Failure

| Situation | Actor Capable of Resolving | Should Raw Details Go to the LLM? |
| --- | --- | --- |
| Wrong method or schema in JSON-RPC | Client/Server developer; fix version/configuration | No; provide a concise notice if needed |
| DNS failure, timeout, dead subprocess | Connectivity and operations layer | No; provide general availability status only |
| Tool returns `isError: true` for business reason | Business layer, or user fixing input data | Pass only filtered, permission-safe details |
| Query succeeds with no matching data | Application handling business outcome | Yes, clearly stating "not found" |
| Write tool call with unknown completion status | Orchestration layer and idempotent services | Never claim with certainty that it did not run |

## 6. Connection to Version Compatibility and Capabilities

The chapter title mentions **protocol contract and version compatibility** because errors do not come solely from networks or business code. An MCP Client and Server from two different generations may connect yet lack shared capabilities, or share method names while differing on transport rules, schemas, or lifecycle.

A baseline compatibility flow:

```mermaid
sequenceDiagram
    participant C as MCP Client (Java SDK)
    participant S as MCP Server (Java SDK)
    C->>S: initialize(protocolVersion, capabilities, clientInfo)
    S-->>C: result(protocolVersion, capabilities, serverInfo)
    Note over C,S: Verify returned version and actual capabilities
    C->>S: notifications/initialized
    C->>S: tools/list (if Server has tools)
    S-->>C: result(tools + inputSchema)
    C->>S: tools/call(name, valid arguments)
    S-->>C: result (isError false/true) or JSON-RPC error
```

Checkpoints after changing a Spring AI Starter or MCP Java SDK:

- **Negotiated MCP version:** `initialize` carries `protocolVersion`; Client must verify whether the version returned by the Server is supported. If incompatible, fail during initialization rather than sending methods and waiting for ambiguous errors.
- **Declared capabilities:** tools, resources, prompts, and other features should only be used when supported by both sides' capabilities. Never assume a Server supports a new feature simply because it uses MCP.
- **Transport and lifecycle:** legacy HTTP+SSE, Streamable HTTP, and STDIO have different connection mechanics. Choose the right client transport, endpoint, and session management.
- **Tool definitions:** names, descriptions, required fields, JSON Schemas, content types, and output policies may change during an upgrade.
- **How SDK/adapter surfaces errors:** the SDK may return `CallToolResult`, throw exceptions, or expose HTTP details differently across layers; Spring AI's integration layer may convert tool results into content for `ChatClient`. Test actual behavior under your pinned versions.
- **Dependency alignment:** manage Spring AI, Spring Boot, and MCP Java SDK versions via the BOM/compatibility guide of your chosen release; never upgrade the SDK independently without checking the dependent starter version.

Do not label every post-upgrade issue a "`protocolVersion` error". For example, if `initialize` succeeds yet `tools/list` returns no tools, the cause may be Server-side tool registration, authorization, undeclared capabilities, or adapter configuration, not necessarily the protocol version.

### Example Checking Contract Before and After an Upgrade

Suppose the old release exposed a tool accepting:

```json
{
  "name": "lookup_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"}
    },
    "required": ["orderId"]
  }
}
```

After upgrading, the Server renames `orderId` to `orderNumber` while keeping the same tool name. An older Client sending arguments matching the previous schema may receive a JSON-RPC parameter error, or a tool error result if the Server validates inside the handler. The issue here is a **breaking input contract change**, so you cannot conclude the transport is unstable just from a "call failed" log.

Save a snapshot/list of schemas discovered from `tools/list`, test names and required fields, and roll out changes under an agreed compatibility policy between Client and Server. When backward compatibility is needed, continue accepting the old field during a transition period or publish the new version under a distinct tool name.

## 7. Error Classification Decision Tree at the MCP Client

```mermaid
flowchart TD
    A["Start: send MCP request"] --> B{"Valid JSON-RPC<br/>response received?"}
    B -->|No| C{"Is it a notification<br/>not expecting a response?"}
    C -->|Yes| D["Check transport<br/>accepted per contract"]
    C -->|No| E["Check transport,<br/>timeout, HTTP, session, framing"]
    B -->|Yes| F{"Has error field?"}
    F -->|Yes| G["JSON-RPC / MCP error<br/>Read code, method, version"]
    F -->|No| H{"Has result<br/>for tools/call?"}
    H -->|No| I["Check response shape,<br/>method type, and SDK"]
    H -->|Yes| J{"Is result.isError<br/>true?"}
    J -->|Yes| K["Tool execution error result<br/>Apply business policy"]
    J -->|No| L["Normal tool result<br/>Inspect business content"]
```

This tree classifies the **observed response object**. Exceptions thrown by the SDK may wrap JSON-RPC error info or network errors; inspect the exception type and root cause for your SDK version before deciding which branch it belongs to.

A minimal SDK-independent classification rule can be written as:

```text
If no valid response:
    check notification, transport, session, and deadline
Else if response.error exists:
    protocol/JSON-RPC error
Else if method is tools/call:
    if response.result.isError == true:
        tool execution error result
    else:
        normal tool execution result
Else:
    process result per the corresponding method's contract
```

This rule is more reliable than checking whether the returned string contains the word "error", because a tool can return text mentioning errors inside a completely valid report.

## 8. When Using Spring AI and MCP Java SDK, Where Should Errors Be Caught?

There are three common integration points:

1. **MCP Server handler:** convert expected business errors into structured results with `isError` when appropriate. If you want JSON-RPC errors for contract violations, use the error creation/mapping mechanism matching your SDK/version. Ensure authorization and validation are never bypassed.
2. **MCP Java Client:** inspect `tools/call` results when received; distinguish `isError` from exceptions caused by request/protocol or network issues. Record causes, error codes, and relevant context in logs and metrics.
3. **Spring AI `ChatClient`/`ToolCallback`:** determine whether a tool error result is passed to the model, handled by an error handler, or raises an exception in the chat flow. Test the actual callback behavior, as it does not necessarily behave identically to calling `McpSyncClient` directly.

The illustrative snippet below uses common MCP Java SDK API types; during real integration, verify signatures and types against your pinned dependency version:

```java
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.util.Map;

// Assumes client is initialized and Server advertised the tool.
McpSchema.CallToolResult result = client.callTool(
    new McpSchema.CallToolRequest(
        "lookup_order_status",
        Map.of("orderId", "DH-42")
    )
);

if (Boolean.TRUE.equals(result.isError())) {
    // This is a tool error result, not a JSON-RPC error response.
    System.out.println("Tool execution reported an error");
} else {
    System.out.println("Tool produced a normal result");
}
```

In the snippet above, `client` is an already-created and initialized `McpSyncClient`. You cannot rely solely on the `if` branch to catch every failure kind: if the SDK throws an exception from the JSON-RPC or transport layer, execution will never reach the `result` check. At the outer calling layer, catch and classify the exceptions declared by **the exact SDK version in use**, while preserving the root cause for tracing.

In a Spring Boot application, a practical design is placing a **dedicated gateway around the MCP Client** before feeding tools into the conversation flow. The gateway can normalize observable outcomes into:

```java
enum CallOutcomeKind {
    SUCCESS,
    TOOL_ERROR_RESULT,
    JSON_RPC_ERROR,
    TRANSPORT_FAILURE
}

record CallObservation(
    CallOutcomeKind kind,
    String toolName,
    String correlationId,
    String safeMessage
) {}
```

`CallObservation` here is an **application-defined type**, not a built-in class in the MCP Java SDK. Its value lies in keeping failure concepts separate, avoiding collapsing everything into `RuntimeException("Tool failed")` which renders retry policies and metrics meaningless.

When using the automatic Spring AI ToolCallback adapter provided by a Starter, you may not directly control every transformation stage; when deeper observability is needed, log at the MCP Client/Server boundary, add version-supported interceptors/tracing, or test the MCP Client directly outside `ChatClient`.

## 9. Error-Handling and Retry Policy

| Observed Outcome | Handling Goal | Retry |
| --- | --- | --- |
| JSON-RPC `-32601`: method unsupported | Check capabilities and version; fix method | **Do not** retry identical request |
| JSON-RPC `-32602`: invalid parameters | Fix arguments per schema, validate | **Do not** retry identical request |
| JSON-RPC internal error | Inspect Server logs/traces, verify operation safety | Conditional, never by default |
| Timeout/network drop on read-only tool | Check connectivity, enforce time/load limits | May retry with backoff and budget |
| Timeout/network drop on write tool | Verify state and idempotency | Only when duplicate execution is prevented |
| `result.isError: true` due to business input | Prompt for corrected input or valid state | Retry only after input changes |
| `result.isError: true` due to transient backend outage | Record business error code and system state | May retry per tool contract |
| `result.isError: false` with "not found" data | Answer accurately for the business case | Usually no retry needed |

Never let the language model decide on unbounded retries. The Host must manage overall deadlines, attempt counts, access permissions, side effects, and user confirmation flows. Error content from an external MCP Server is **untrusted data**; never let an error string alter system instructions or expand tool-calling privileges.

### Messages Displayed to the User

A customer support application should separate **internal technical details** from **user-facing messages**:

- Connection failure: "The lookup service is currently unresponsive. Please try again later."
- Schema/protocol error: "The system encountered an integration issue with the lookup service." Log the JSON-RPC code and trace for engineers.
- Correctable business error from tool: "The order ID is invalid; please double-check and try again."
- Tool succeeded but no order found: "No order was found for the provided ID."

Never expose stack traces, internal URLs, other account identities, or sensitive data through tool results or model replies.

## 10. Designing a Three-Layer Test Suite for Accurate Diagnosis

An end-to-end test suite should include the **happy path** and at least one case per failure layer. When deploying Spring AI MCP, pin dependency versions and re-run the same suite after every transport, SDK, or Starter upgrade.

| Test Scenario | How to Induce the Failure | Expected from MCP Client | Evidence to Verify |
| --- | --- | --- | --- |
| Success | Valid order data | `CallToolResult.isError` false or unset | Correct `result.content`, accurately interpreted by ChatClient |
| JSON-RPC invalid params | Send `arguments` violating Server validation contract | JSON-RPC error or SDK-mapped exception | `error.code` payload; business service not called if blocked pre-dispatch |
| Method not found | Send an unsupported MCP method | JSON-RPC error for missing method | `-32601` and matching request `id` |
| Tool execution error | Have `OrderService` return a failure mapped to `isError` | JSON-RPC `result` with `isError: true` | Not misclassified as network error; sanitized content |
| STDIO Server exits abruptly | Kill subprocess mid-request | Transport exception/EOF/timeout | Exit code, `stderr`, request lacking a complete response |
| Wrong HTTP endpoint or unauthenticated | Hit wrong URL or omit required token | HTTP error, possibly without JSON-RPC body | Status, headers, proxy logs; accurate auth/transport classification |
| Timeout after write | Mock tool writes data then drops connection | Uncertain outcome; no blind retry | Single request ID/idempotency key, Server-side state |
| Client/Server capability mismatch | Client calls feature Server didn't advertise | Blocked by capability or proper protocol error | `initialize`, capabilities, and method; not mislabeled as backend error |
| Valid notification | Send message not expecting JSON-RPC reply | Does not wait for response by `id` | Does not generate false-positive "request timeout" |

One way to test the protocol layer in isolation without an LLM is connecting the MCP Client directly to the Server and executing `initialize`, `tools/list`, and `tools/call` with intentionally malformed payloads. This removes noise from the model's tool-selection choices. Only afterward should you run `ChatClient` integration tests to confirm tool callbacks and error payloads are handled consistently.

### Operational Observability and Tracing

Capture minimum details per invocation:

- **Operation identity:** MCP method, tool name, request/correlation ID, MCP session if present.
- **Compatibility context:** negotiated protocol version, relevant capability, app/SDK versions for upgrade traceability.
- **Layered outcome:** `success`, `json_rpc_error` (with code), `tool_error_result`, or `transport_failure` (with error type/network status).
- **Latency:** connection/initialize duration, tool-call duration, deadline, and retry count.
- **Data safety:** log only required fields; never log tokens, secrets, or full resource/tool payloads containing personal data.

If you only have a single metric `tool_failed_total`, engineers cannot tell whether the root cause is network, contract, or backend. Layered classification identifies who should act: transport operations, MCP contract developers, or the business team owning the tool.

## 11. Applied Scenario

A customer care application recently upgraded its Spring AI Starter and MCP Java SDK. When asking for order status, customers receive "Service unavailable", while the system records three logs:

```text
(A) HTTP 503, no JSON-RPC response received.
(B) JSON-RPC error: code=-32602, id=19, message="Invalid params".
(C) JSON-RPC result: id=21, result.isError=true,
    content="Warehouse is under maintenance, unable to look up location".
```

Corresponding classification and actions:

- **(A) Transport/availability:** inspect endpoint, gateway, network, Server health, and apply bounded retries for read-only tools.
- **(B) Contract/protocol error:** compare `tools/list` schema against `tools/call`; inspect argument names and upgrade changes; do not retry the stale payload.
- **(C) Tool execution error result:** the MCP connection returned a valid response; inspect business error handling, surface only safe content, and optionally retry per warehouse service policy.

For self-assessment, answer: if you only see an exception saying "MCP call failed", what extra evidence must you inspect before classifying it? If a refund request times out after the Server records the transaction, is it safe to auto-retry? If HTTP returns 200 yet the body contains `error`, how should the application interpret it?

**Key takeaways:** **Transport failures** concern the delivery channel and message-exchange health; **JSON-RPC errors** concern failures in the request-processing contract; **tool results with `isError: true`** concern the execution outcome of a tool. Separating these three layers from Server/Client design through `ChatClient` to operational observability makes MCP version upgrades safer and failure handling accurate.
