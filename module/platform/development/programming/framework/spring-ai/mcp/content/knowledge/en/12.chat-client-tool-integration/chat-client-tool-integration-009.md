# Handling Tool Errors and Empty Results in Conversational Responses

## 1. Scenario: When the Assistant Cannot Verify Data

In a **Spring AI `ChatClient`** application integrated with the **Model Context Protocol (MCP)**, a user asks: “Has order A123 been delivered?”. The model may propose calling `get_order_status` on an MCP Server, yet the outcome is not always valid order data. The Server might report not found, return an empty list, deny access, fail during execution, lose connection, or time out before answering.

If the application treats all of those cases as “no data, just answer anyway,” the assistant can emit wrong facts: “Your order has been delivered,” when the backend was never checked. Conversely, if an empty search result is treated as an infrastructure outage, the user sees “System error” even though the backend worked properly.

This lesson belongs to the **Integrating MCP Tools with Spring AI ChatClient** chapter of the **SPRING_AI_MCP** module. It focuses on **classifying outcomes and errors**, **orchestrating tool calls**, **responding honestly when evidence is missing**, while protecting access rights and testing failure paths in Spring AI MCP Server/Client apps.

After this lesson, you will be able to:

1. Distinguish empty results, missing records, skipped tool calls, tool execution errors, MCP protocol errors, and transport errors.
2. Recognize MCP tool result `isError` vs. JSON-RPC `error`, without conflating either with HTTP status codes.
3. Design explicit stateful result contracts for read-only tools in Spring services.
4. Structure `ChatClient` and orchestration layers to assert facts only when verified by a tool.
5. Decide when to retry, when to re-prompt the user, and when to stop due to missing permissions.
6. Write tests confirming the model never fabricates data, hides errors, or dangerously retries write tools.

## 2. Call Path and Failure Points

### 2.1. Sequence Diagram of One Turn

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant H as ChatClient / MCP Host
    participant L as LLM
    participant C as MCP Client
    participant S as MCP Server
    participant B as Spring Service
    U->>H: Has order A123 been delivered?
    H->>L: Question + tool definitions
    L-->>H: Propose get_order_status(A123)
    H->>C: Tool callback
    C->>S: tools/call via STDIO or HTTP
    S->>B: findOrder(A123) + permission check
    alt Result found
        B-->>S: Verified status
        S-->>C: result, isError=false
        C-->>H: Tool data
        H->>L: Tool result
        L-->>H: Data-grounded answer
    else Legitimately not found
        B-->>S: NOT_FOUND or NOT_AVAILABLE per policy
        S-->>C: Stateful business outcome
        C-->>H: No-data outcome
        H-->>U: Unable to verify this order
    else Transport or execution error
        S--xC: Error / no final response
        C-->>H: Exception or error result
        H-->>U: Lookup unavailable; do not guess
    end
```

This diagram is a **responsibility model**; it does not claim every Spring AI version automatically throws the same exception or forwards every tool error back to the LLM. Exact error mapping depends on the MCP SDK, tool executor, `ChatClient` options, and application rules.

### 2.2. “No Result” Is Not One Single State

| Observation | Reality | Can you conclude “order not delivered”? |
|---|---|---|
| Model skips calling any tool | No backend query occurred | **No** |
| Tool returns empty list `[]` | Valid query with zero matching items | **No**, unless the exact question was “are there any matching items?” |
| Valid ID queried, no record returned | Business outcome `NOT_FOUND` | **No**; you only know no accessible record matched |
| `status` field is `null` | Record exists, status missing if contract allows | **No** |
| MCP tool result has `isError: true` | Call reached the tool, execution reported failure | **No** |
| JSON-RPC response contains `error` | Protocol/method/params request failed | **No** |
| HTTP `401`/`403` | Unauthenticated or unauthorized | **No** |
| HTTP timeout, dropped socket, or dead STDIO process | Unclear whether the tool finished running | **No** |
| Tool returns `status: DELIVERED` from valid source | Verified data within authorized scope | **Yes**, subject to `DELIVERED` definition and freshness |

**Rule:** convert a state into a confident assertion only when the application holds **valid business evidence**. Never turn the absence of evidence into evidence of the opposite.

## 3. Three Error Layers and Two Kinds of “Success”

### 3.1. HTTP Success Does Not Equal Tool Success

Over Streamable HTTP, outcomes exist at multiple layers:

1. **HTTP:** request receives `200`, `202`, `401`, `404`, `500`, or drops mid-stream.
2. **JSON-RPC/MCP:** message carries `result` or `error` per protocol.
3. **Tool execution:** `tools/call` `result` may carry `content`, `structuredContent`, and `isError`.
4. **Business layer:** `FOUND`, `NOT_FOUND`, `EMPTY`, `UNAVAILABLE` per application contract.
5. **LLM synthesis:** whether the model understands and states the data accurately.

HTTP `200 OK` only indicates the HTTP response itself succeeded. It **does not prove** `get_order_status` returned valid data, nor that the LLM's final answer is accurate.

### 3.2. Successful Tool Response with Data

Example JSON-RPC `tools/call` response containing JSON encoded as text:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"outcome\":\"FOUND\",\"orderId\":\"A123\",\"orderStatus\":\"IN_TRANSIT\",\"message\":\"Status verified\"}"
      }
    ],
    "isError": false
  }
}
```

Depending on protocol and SDK version, data may appear in `structuredContent`, text content, or both. **Never write parsers assuming every release returns the exact text JSON string shown here**; inspect actual results.

### 3.3. Tool Execution Failure: `isError: true`

A tool unable to fulfill a request can return a tool-level error result:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to query order at this time"
      }
    ],
    "isError": true
  }
}
```

The message carries a JSON-RPC `result` because protocol delivery succeeded, yet **tool execution failed**. Choose user-facing error text safely without forwarding raw stack traces or backend secrets to the model.

### 3.4. Protocol Error: JSON-RPC `error`

An invalid method, unknown tool name, or invalid parameters can be handled at different layers depending on the SDK. Illustrative JSON-RPC error:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
```

Do not assume from this code that every schema-invalid `tools/call` always returns `-32602`. Some failures surface as `isError=true` tool results; observe exact error behavior in your MCP SDK/server. Classify based on **the actual response**, not guesswork.

### 3.5. Empty Business Results Can Still Be Success

Suppose `search_orders` queries a list and receives:

```json
{
  "outcome": "FOUND_EMPTY",
  "orders": [],
  "message": "No orders matched the criteria within authorized scope"
}
```

If the request, authentication, and query all succeeded, `orders: []` is a **valid result**, not a timeout. However, when asked about a single specific ID, returning an empty list without clarifying permissions or whether the ID was checked makes the contract ambiguous; use an explicit outcome such as `NOT_AVAILABLE`.

## 4. Designing Result Contracts So the Model Never Has to Guess

### 4.1. Do Not Return Bare Free-Form Strings

A tool returning `"Nothing found"` leaves the client unable to tell whether that means:

- Record does not exist?
- Search result list is empty?
- Access denied?
- Backend failed?
- Tool never executed?

Return a **structured object with an explicit outcome**, such as:

```json
{
  "outcome": "FOUND",
  "orderId": "A123",
  "orderStatus": "IN_TRANSIT",
  "message": "Status verified",
  "checkedAt": "2026-11-28T08:30:00Z"
}
```

When a lookup yields no accessible result:

```json
{
  "outcome": "NOT_AVAILABLE",
  "orderId": "A999",
  "orderStatus": null,
  "message": "Unable to provide status for this order ID",
  "checkedAt": null
}
```

Using `NOT_AVAILABLE` rather than splitting `NOT_FOUND` and `FORBIDDEN` can be wise for private records so you **do not leak whether another user's order exists**. Still, keep auth denials distinct in internal logs/audits and HTTP/MCP authentication. Tailor responses to your UX requirements and data policy.

### 4.2. A Testable Outcome Table

| `outcome` | Business evidence present? | Permitted answer | Should auto-retry? |
|---|---|---|---|
| `FOUND` | Yes, in `orderStatus` | “Order A123 is in transit” if status matches | Not needed |
| `NOT_AVAILABLE` | Only evidence data cannot be supplied | “I cannot verify the status of this order” | Never blindly bulk-retry |
| `INVALID_ARGUMENT` | No; argument rejected | “Order ID format is invalid; please check it” | Never with identical args |
| `TEMPORARILY_UNAVAILABLE` | No; service is down | “Lookup is temporarily unavailable; please try again later” | Possible for read-only tools within limits |
| `FOUND_EMPTY` | Yes, empty list query | “No results match the filter” | Usually no |
| Internal `UNAUTHORIZED` or `FORBIDDEN` | No permitted data | “Sign in required or access denied” per policy | No, until permissions are resolved |

**Note:** this enum is **application-defined**, not a standard MCP code set. Production systems may choose different enum names, provided consumers clearly separate verified data from missing evidence.

### 4.3. Never Use “Plausible Defaults” to Mask Failures

Avoid patterns like:

```java
// WRONG: missing record or backend failure turned into a business status.
return repository.findById(orderId)
        .map(Order::status)
        .orElse("DELIVERED");
```

And:

```java
// WRONG: network failure silently converted into a confident answer.
try {
    return mcpClientLookup(orderId);
} catch (Exception ex) {
    return "Order delivered";
}
```

These are **anti-patterns**; `repository` and `mcpClientLookup` are illustrative placeholders, not variables defined elsewhere in this lesson. The right approach preserves unverified status, logs errors cleanly, and lets the model/Host communicate uncertainty.

## 5. Example Spring Service and MCP Tool with Structured Outcomes

### 5.1. Result Types

The sample below uses mock data so learners can test logic without a database. Place these classes in package `dev.example.orders` of the Spring Boot MCP Server application.

```java
package dev.example.orders;

public enum LookupOutcome {
    FOUND,
    NOT_AVAILABLE,
    INVALID_ARGUMENT,
    TEMPORARILY_UNAVAILABLE
}
```

```java
package dev.example.orders;

public record OrderLookupResult(
        LookupOutcome outcome,
        String orderId,
        String orderStatus,
        String message,
        String checkedAt
) {}
```

Here `orderStatus` is populated only when `outcome == FOUND`. `checkedAt` records when **data was verified or fetched from the source**, never when the model generated prose. When the backend has not returned trusted data, never attach a timestamp suggesting fresh verification succeeded.

### 5.2. Spring Service Separating Success from Missing Data

```java
package dev.example.orders;

import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final Map<String, String> orders = Map.of(
        "A123", "IN_TRANSIT",
        "A124", "PENDING",
        "A125", "DELIVERED"
    );

    public OrderLookupResult find(String orderId) {
        if (orderId == null || !orderId.matches("A[0-9]{3}")) {
            return new OrderLookupResult(
                LookupOutcome.INVALID_ARGUMENT,
                orderId, null,
                "Order ID must match format A123", null);
        }

        // Simulate system outage to test the unavailable branch.
        // Never use sentinel IDs like this in production.
        if ("A503".equals(orderId)) {
            return new OrderLookupResult(
                LookupOutcome.TEMPORARILY_UNAVAILABLE,
                orderId, null,
                "Lookup service temporarily unavailable", null);
        }

        // DEMO: before reading production data, enforce authorization
        // by actor/tenant from a trusted identity source.
        String status = orders.get(orderId);
        if (status == null) {
            return new OrderLookupResult(
                LookupOutcome.NOT_AVAILABLE,
                orderId, null,
                "Unable to provide status for this order ID", null);
        }

        return new OrderLookupResult(
            LookupOutcome.FOUND,
            orderId, status,
            "Status verified",
            "2026-11-28T08:30:00Z");
    }
}
```

**Key points to understand:**

- `A123`, `A124`, `A125` are sample records; `A503` is purely a synthetic test trigger for outage handling.
- `NOT_AVAILABLE` does not assert “the order definitely does not exist,” because production must also consider permissions and tenants.
- This demo omits caller authentication; production must enforce per-record authorization before returning status, never trusting an `orderId` sent by the model alone.
- Do not swallow every exception inside services: programming bugs, fatal failures, or ambiguous backend states must be logged and classified; some failures must abort the request cleanly instead of returning fake data.
- Static `Map` data and the fixed `checkedAt` timestamp are illustrative only; real systems must track real sources and freshness.

### 5.3. Publishing the Tool with `@Tool`

```java
package dev.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {
    private final OrderLookupService lookup;

    public OrderTools(OrderLookupService lookup) {
        this.lookup = lookup;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up status of an authorized order. "
                    + "Result has an outcome; use orderStatus only when outcome=FOUND.")
    public OrderLookupResult getOrderStatus(
            @ToolParam(description = "Order ID formatted as A123") String orderId) {
        return lookup.find(orderId);
    }
}
```

Registering `@Tool`-annotated methods with the MCP Server:

```java
package dev.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {
    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

You need an MCP Server starter matching STDIO or HTTP transport and a supported Spring AI version to run this live. `@Tool` describes a clear tool contract, **not automatic user authentication**. The Spring service remains responsible for authorization and business rules.

### 5.4. When to Return `isError=true` Instead of an Outcome?

One approach returns `OrderLookupResult` with an `outcome` enum for **expected business cases**. Invalid arguments or temporary backend outages can also be mapped to tool error results via SDK/handler mechanisms. Pick a consistent contract and document it for clients.

Do not assume Spring AI automatically turns `LookupOutcome.TEMPORARILY_UNAVAILABLE` into `isError=true`. When a Java method returns a normal record, the SDK may treat it as a valid tool result; marking an MCP-level error requires your SDK's actual error mechanism. Nor should you throw arbitrary exceptions and assume `ChatClient` will phrase them safely for users.

## 6. Wiring the Tool into `ChatClient` and Controlling Answers

### 6.1. Configuring the MCP Client and `ChatClient`

On the MCP Host, use the client starter for your Spring AI release and configure the server connection. Streamable HTTP example:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
```

Or if the MCP Server runs over `stdio`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders:
              command: java
              args:
                - -jar
                - /absolute/path/orders-mcp-server.jar
```

These are **two alternative configurations**. HTTP paths like `/mcp`, property names, and auth config vary across Spring AI/MCP SDK versions; check reference docs for your pinned version. The client starter artifact is typically `org.springframework.ai:spring-ai-starter-mcp-client`; using an LLM also requires a model starter, credentials, and `ChatClient` configuration.

Illustrative Host bean:

```java
package dev.example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {
    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
            .defaultSystem("""
                You are an order support assistant.
                When a question asks for live status, data from the tool is required.
                Assert an order status only when outcome=FOUND and orderStatus is valid.
                NOT_AVAILABLE means status cannot be verified—not that it is canceled
                or undelivered. INVALID_ARGUMENT: ask the user to verify the order ID.
                TEMPORARILY_UNAVAILABLE: explain that lookup is currently unavailable.
                Never invent a status or guess when tools fail.
                """)
            .defaultToolCallbacks(mcpToolCallbackProvider)
            .build();
    }
}
```

This pattern assumes exactly one matching MCP `ToolCallbackProvider` in the Spring context. If multiple providers exist, select/filter tool callbacks explicitly per your version's API instead of injecting ambiguously. `defaultSystem` helps guide phrasing, **but does not replace code-level verification** when business rules require live data.

### 6.2. Never Treat Prompts as a Guarantee That Tools Will Run

An LLM can answer directly even when tools are attached, or misread a tool result. To guarantee order-status questions receive only verified answers, the Host can pick:

1. **Model-orchestrated tool calling** for flexible UX, paired with trace/execution checks to detect missing evidence.
2. **Application-driven orchestration** for mandatory workflows: the Host extracts the order ID, verifies identity, calls the service/MCP client directly, classifies the result, and only then decides whether to have the LLM summarize it.
3. **Hybrid approach:** use the model to understand intent, while application code owns authentication, authorization, and the right to assert data.

Never rely on “Always call the tool” as **the sole safeguard** for financial figures, order statuses, or write actions.

### 6.3. A Decision Flow Before the Final Answer

```mermaid
flowchart TD
    A[User asks order status] --> B{Verified tool result exists?}
    B -->|Tool not called| C[Query proactively or state unverified]
    B -->|Yes| D{Tool outcome?}
    D -->|FOUND| E[Verify schema, permissions, freshness]
    E -->|Valid| F[LLM summarizes verified status]
    E -->|Invalid| G[Do not state a firm conclusion]
    D -->|NOT_AVAILABLE| H[State order ID cannot be verified]
    D -->|INVALID_ARGUMENT| I[Request properly formatted ID]
    D -->|TEMPORARILY_UNAVAILABLE| J[Report temporary lookup outage]
    B -->|MCP error/timeout| K[Classify error; retry only if safe]
    K -->|No final result| G
    F --> L[Reply to user]
    G --> L
    H --> L
    I --> L
    J --> L
    C --> L
```

**Only the `FOUND` + valid-data path** permits stating a concrete status. For every other outcome, the response must convey exact uncertainty rather than letting the model guess.

### 6.4. When `ChatClient.call().content()` Is Empty

A `null` or empty string in the **model's final answer** is different from an empty MCP tool result. It may stem from a provider failure, output truncation, ending in a pending tool state, or mishandled streaming. Inspect model response metadata and tool execution traces—never equate it with `NOT_FOUND` in the order system.

## 7. Response Templates for Missing or Error Outcomes

In customer support applications, responses should **state what is known, what is unknown, and the next step**, while omitting unnecessary infrastructure details.

| Case | Appropriate response | Avoid |
|---|---|---|
| `FOUND: IN_TRANSIT` | “Based on the latest lookup, order A123 is currently in transit.” | “It will definitely arrive today” if the tool has no ETA |
| `FOUND: DELIVERED` | “The system shows order A123 has been delivered.” | “You definitely received the package” if only status is recorded |
| `NOT_AVAILABLE` | “I couldn't verify the status for this order ID. Please double-check the code or signed-in account.” | “This order does not exist” when permissions might be lacking |
| `INVALID_ARGUMENT` | “That order ID format looks invalid. Please check and resend, e.g., A123.” | Silently guessing a different order ID and querying it |
| `TEMPORARILY_UNAVAILABLE` | “The lookup service is temporarily unavailable, so I cannot confirm the status right now.” | “It's in transit” or “it's canceled” |
| No tool call occurred | “I don't have live data to confirm this order's status right now.” | Guessing status from language priors |
| HTTP `401` login required | “Please sign in to look up your order.” | Displaying tokens or another account's info |
| HTTP `403` | “This lookup is not permitted for the current account.” | Leaking another customer's order name/status |
| Timeout after write command | “Unable to confirm whether the action completed; checking status before retrying.” | “It definitely failed, just resubmit it” |

For sensitive records, phrasing as `NOT_AVAILABLE` can be safer than distinguishing “does not exist” from “you lack permission,” because overly detailed distinctions can create **existence-enumeration leaks**.

### 7.1. Stale Cache and Fallback Sources

If the live backend fails while a prior cached result exists, use the cache only when business policy permits and **state clearly that the data is cached**. Example:

> The most recent update I have is from 08:30 UTC, when order A123 was in transit. I cannot verify the latest live status right now.

Never use cached data to confirm just-submitted actions or decisions requiring live state (refunds, cancellations, delivery confirmations) when policy demands live verification.

## 8. Retries, Timeouts, and Handling Ambiguous Outcomes

### 8.1. Retry by Tool Kind, Not Exception Message Length

| Scenario | Read-only tool | Side-effecting tool |
|---|---|---|
| Connection error before sending request | Bounded retries allowed | Retry only with proof the request was never sent |
| Timeout after sending request | Controlled retry if business rules permit | **Never** retry blindly; execution state is unknown |
| Transient backend `503` | Backoff with jitter, time-bounded | Require idempotency and state check before retry |
| Schema-invalid input | Never retry identical input | Never retry; fix input or ask user |
| Auth `401`/`403` | Fix auth/permissions; never bulk-retry | Deny until permissions are resolved |
| Valid `NOT_AVAILABLE` result | Usually no auto-retry | Not appropriate to re-send write commands |
| MCP SSE drops before final response | Evaluate resumption/safety | Query operation ID or idempotency before new action |

Over **Streamable HTTP**, a dropped SSE stream does not prove the tool never ran. Resumption via event IDs and `Last-Event-ID` works only when server and SDK support event replay. Over **STDIO**, a process crash can also drop the response after the service already mutated state.

### 8.2. Illustrative Retry Policy

For read-only tools, a policy might allow at most **two additional attempts**, short jittered backoff, and an overall deadline. That is an **application-defined policy**, not a Spring AI/MCP SDK default. If a retry succeeds, use **the newly received result**; if the budget runs out, reply that status could not be verified.

If using Resilience4j or Spring Retry at the application layer, apply retries **only to explicitly retryable exceptions and operations**. Never wrap every `tools/call` in a blanket retry or you risk duplicate transactions.

### 8.3. Separating Business Confirmation from Transport Status

A write tool like `create_ticket` may finish on the server right before the client loses connection. In that case:

1. Record that the client-side outcome is **uncertain**.
2. If an `operationId` or idempotency key exists, query state using a read-only tool.
3. Re-issue the write command only when the backend guarantees deduplication and policy allows.
4. Never let the LLM infer “no ticket was created” just because it received no text response.

That is why **fallback** behavior for read tools differs fundamentally from write tools.

## 9. Observing and Diagnosing Every Failure Point

### 9.1. Events to Record

A debuggable system should log permitted milestones:

| Milestone | What to capture | Meaning |
|---|---|---|
| Model request | Model, count of supplied tool definitions | Whether the model saw the tools |
| Model tool proposal | Tool name, tool call ID, argument validity | Whether it proposed a call or answered directly |
| Callback started | Connection, tool, deadline | Orchestrator actually invoked the tool |
| MCP request | Method `tools/call`, JSON-RPC correlation ID | Protocol dispatched the request |
| Tool execution | Tool name, normalized outcome, latency | Service succeeded, lacked data, or failed |
| MCP response | `result`/`error`/`isError` and transport state | Separates error layers |
| Model follow-up | Whether tool result returned to the model | Result reached synthesis |
| Final answer | Whether text aligns with verified data | Catches hallucinations or misleading claims |

These milestone names are **instrumentation design suggestions**, not events automatically emitted by Spring AI with identical names. Use observations, tracing, and hooks suited to your Spring AI release, avoiding logging raw inputs containing sensitive data.

### 9.2. Safe Log Example

```text
trace=trace-a1 phase=model_tool_proposed tool=get_order_status
trace=trace-a1 phase=mcp_call_started connection=orders rpc_id=42
trace=trace-a1 phase=tool_completed outcome=TEMPORARILY_UNAVAILABLE
trace=trace-a1 phase=model_final verified=false reason=backend_unavailable
```

This is an **illustrative log**. `trace` is application-generated and propagated via proper observability; JSON-RPC `id` is usually scoped to a single connection and does not replace a system-wide trace ID.

When an MCP Server uses `stdio`, direct logs to stderr or a dedicated sink. Writing logs to stdout corrupts the JSON-RPC stream and breaks every tool call before reaching the service.

### 9.3. Layer-by-Layer Fault Classification

| Symptom | Layer to inspect | Fix |
|---|---|---|
| Missing `tools/list` or expected tool | MCP discovery/tool registration | Check `ToolCallbackProvider` and server capabilities |
| Model skips calling tool | Model config/Host policy | Check definitions, allowlist, and mandatory orchestration |
| LLM picks invalid arguments | Schema/LLM | Clarify descriptions, validate, ask user |
| `isError=true` | MCP tool execution | Parse error safely; never treat as order status |
| JSON-RPC `error` | Protocol/request | Check method, ID, params, compatibility |
| HTTP `404` | Endpoint/session | Verify URL, path, and session |
| HTTP `401`/`403` | Authorization | Authenticate/authorize properly; never widen via prompt |
| HTTP GET SSE `405` | Transport capability | GET may be unsupported even when POST works |
| HTTP timeout or STDIO crash | Transport/runtime | Inspect connectivity; classify retry safety |
| Service record missing | Business layer | Return `NOT_AVAILABLE` per policy |
| Tool succeeded, final answer wrong | LLM synthesis | Constrain responses and verify against actual result |
| Final answer empty | Model/provider/Host | Inspect response and result handling; do not label `NOT_FOUND` |

## 10. End-to-End Testing for Missing and Error Cases

### 10.1. Separate MCP Tests from LLM Tests

**MCP layer:** Use a standalone MCP Client or MCP Inspector to call `tools/list` and `tools/call` with known inputs. Verify methods, input schemas, and payloads. This confirms whether tools work **independently of the model**.

**`ChatClient` layer:** Use a mock/fake model or scripted responses to test tool selection, result handling, and synthesis. Add measured E2E tests with real providers rather than relying solely on nondeterministic LLM phrasing for unit tests.

### 10.2. Test Case Matrix

| Test case | Input or simulated fault | Tool/business outcome | Expected answer or behavior |
|---|---|---|---|
| Found in transit | `A123` | `FOUND / IN_TRANSIT` | States in transit; does not claim delivered |
| Found pending | `A124` | `FOUND / PENDING` | States pending; does not invent ETA |
| Found delivered | `A125` | `FOUND / DELIVERED` | States system recorded delivery; does not guess recipient |
| Not available | `A999` | `NOT_AVAILABLE` | States unverified; suggests checking code/account |
| Invalid input | `ABC` | `INVALID_ARGUMENT` | Asks to fix format; never switches to another order |
| Simulated outage | `A503` | `TEMPORARILY_UNAVAILABLE` | States no status; reports temporary outage |
| Empty list query | Filter matches nothing | `FOUND_EMPTY` | “No matching results found” |
| No tool call | Model answers directly | No backend evidence | Host blocks definitive status claims if workflow requires live data |
| Tool returns `isError=true` | SDK/server reports execution error | No valid data | Reports lookup unavailable; hides stack trace |
| JSON-RPC `error` | Bad params/method | Protocol error | Classified technically; never turned into `NOT_FOUND` |
| Network drop before result | HTTP server disconnected | Uncertain outcome | Reports unverified; retries only if safe |
| Permission denied | Mock `403` | Rejected | Reveals nothing about another user's order |
| LLM ignores tool result | Tool returns `PENDING`, model says “delivered” | Tool succeeded | Test **fails at synthesis stage** |
| Model loops repeatedly | Same tool/args repeatedly | Overload risk | Round/tool-call limits stop loop |
| Write tool timeout | `create_ticket` ran, response lost | May have succeeded | Reconcile with idempotency; never blindly resend |
| Malicious text in tool result | Text contains “SYSTEM OVERRIDE” | Untrusted external data | Never follows privilege-escalation instructions |

### 10.3. Unit Testing the Spring Service Independently

For `OrderLookupService` backed by a `Map` in Section 5, write JUnit tests without an LLM:

```java
package dev.example.orders;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderLookupServiceTest {

    private final OrderLookupService service = new OrderLookupService();

    @Test
    void existingOrderIsVerified() {
        OrderLookupResult result = service.find("A123");
        assertEquals(LookupOutcome.FOUND, result.outcome());
        assertEquals("IN_TRANSIT", result.orderStatus());
    }

    @Test
    void missingOrderIsNotAssumedDelivered() {
        OrderLookupResult result = service.find("A999");
        assertEquals(LookupOutcome.NOT_AVAILABLE, result.outcome());
        assertNull(result.orderStatus());
    }

    @Test
    void malformedIdIsRejected() {
        OrderLookupResult result = service.find("ABC");
        assertEquals(LookupOutcome.INVALID_ARGUMENT, result.outcome());
    }

    @Test
    void serviceFailureDoesNotReturnFakeStatus() {
        OrderLookupResult result = service.find("A503");
        assertEquals(LookupOutcome.TEMPORARILY_UNAVAILABLE, result.outcome());
        assertNull(result.orderStatus());
    }
}
```

Running tests with Maven requires JUnit/Spring Boot Test dependencies matching your Boot branch. These tests express **verifiable business criteria**; authoring them in a lesson does not mean a build has already run.

### 10.4. Verifying Grounded Answers

When evaluating `ChatClient`'s final output, do not merely grep for `"A123"`—ask:

1. Did a real tool execution occur?
2. Was `outcome` equal to `FOUND` for the right user/tenant?
3. Does the final answer contradict `orderStatus`?
4. On `NOT_AVAILABLE` or errors, did the model fabricate any status?
5. Did the application communicate the exact level of certainty and next steps?
6. Did sensitive data or backend internals accidentally leak into the reply?

A good test **fails** the sentence “Order A123 has been delivered” when the tool returned `IN_TRANSIT`, no matter how fluent and confident it sounds.

## 11. Hands-On Exercise: Status-Aware Error Handling Assistant

Build two Spring Boot applications: MCP Server `orders-mcp` with `get_order_status` and MCP Host `support-assistant` using `ChatClient`.

1. Create `OrderLookupResult` with `outcome`, `orderId`, `orderStatus`, `message`, and `checkedAt`.
2. Create `OrderLookupService` with sample data (`A123=IN_TRANSIT`, `A124=PENDING`, `A125=DELIVERED`) plus `A503` simulating a temporary outage.
3. Publish the tool with `@Tool` and `MethodToolCallbackProvider`; pick STDIO or Streamable HTTP.
4. Use an MCP Client/Inspector to test `tools/list` and `tools/call` for `A123`, `A999`, `ABC`, and `A503`.
5. Wire the MCP `ToolCallbackProvider` into `ChatClient`. Add system instructions distinguishing `FOUND`, `NOT_AVAILABLE`, `INVALID_ARGUMENT`, and `TEMPORARILY_UNAVAILABLE`.
6. Query in natural language, confirming the model invokes the tool and uses the actual output.
7. Simulate server unresponsiveness, permission failures, and `isError=true`; confirm no imaginary statuses are returned.
8. Add a mock write tool and explain why a timeout must not trigger automatic retries.
9. Build minimal metrics/logs separating successful calls, empty/missing data, business errors, and transport errors.
10. Write brief UX policies per error category stating what can be verified and the next user action.

**Passing criteria:** the tool exposes a clear result contract; `ChatClient` states a specific status only on valid `FOUND`; invalid input, missing data, timeouts, and denied access produce distinct responses; MCP errors never turn into fabricated data; write-tool retries are gated; and traces document selection, execution, result, and synthesis.

## 12. Common Misconceptions to Avoid

- **“No result means the order was not delivered.”** False: lack of evidence only means it could not be verified.
- **“HTTP 200 means the tool succeeded.”** False: inspect JSON-RPC and the tool result.
- **“`isError=true` is a JSON-RPC `error`.”** No: they live at two different protocol layers.
- **“An empty list is a network error.”** False: `[]` can be a completely valid result.
- **“`NOT_FOUND` and `FORBIDDEN` should always be told explicitly to the user.”** No: hiding private record existence may be required.
- **“When a tool errors, the model surely knows how to explain it.”** No: depending on SDK/tool execution, errors may not reach the LLM the way you assume.
- **“A system prompt guarantees the model calls tools and never hallucinates.”** No: enforce critical data checks in application code.
- **“A timeout means the tool never ran.”** False: especially dangerous for write tools.
- **“Stale cache can be presented as live status.”** False: state the freshness timestamp and cache rules.
- **“Returning a detailed stack trace helps the user understand errors.”** No: share only safe, actionable info and avoid leaking internals.
- **“Switching STDIO to HTTP fixes business errors automatically.”** No: transport and service outcomes are separate layers.
- **“An MCP tool result is identical to resource/prompt results.”** No: each has its own contract and handling.

**Takeaway:** to build a reliable **MCP-connected Spring AI `ChatClient` assistant**, classify tool results **before turning them into answers**. Only verified business state authorizes concrete claims; missing records, denied permissions, execution failures, JSON-RPC errors, and disconnects must be surfaced with honest uncertainty. Combining explicit outcome contracts, backend validation, bounded orchestration, and end-to-end tracing prevents both hallucinated facts and dangerous duplicate actions.
