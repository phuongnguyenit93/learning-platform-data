# Setting Timeouts, Quotas, and External Dependency Limits

In **SPRING_AI_TOOL_CALLING**, a language model can request calls to `@Tool`, `ToolCallback`, or tools on an MCP server. However, the Java application is what executes them and bears responsibility when a downstream service is slow, runs out of quota, returns errors, or goes down. A seemingly simple user request can trigger multiple **model turns**, each with multiple **tool calls**, and each tool call in turn calls an HTTP API, database, or third-party provider.

This topic belongs to the **Operations** section: setting limits so that an issue in one dependency does not exhaust threads, connections, shared resources, token costs, or the experience of the entire application. The examples are based on **Spring AI 2.1.0**, and the timeout/limit values below are **illustrative values for design and testing**, not default configurations or guaranteed SLAs.

After this lesson, you will be able to:

- Distinguish between connection timeout, single HTTP request timeout, single tool call timeout, and the **entire user request** deadline.
- Apply Spring AI 2.1's tool call limits alongside per-tenant/user quotas and application-level concurrency limits.
- Design retries, error responses, loop termination, monitoring, and tests when external APIs return `429`, `5xx`, hang, or slow down abnormally.

## 1. Seeing the True Path of a Request

```mermaid
flowchart LR
    U[User] --> A[App: authenticate and allocate budget]
    A --> C[ChatClient / ToolCallingAdvisor]
    C --> M[LLM provider]
    M -->|Tool request| T[ToolCallingManager]
    T --> G[Tool callback + policy]
    G --> E[External API / DB / MCP]
    E --> G
    G --> C
    C -->|Next round or finish| U
```

Every arrow can be slow or fail. Furthermore, when the model requests a tool, `ChatClient`'s `ToolCallingAdvisor` may repeat the cycle of calling the model → executing tools → returning results to the model until the model stops requesting tools. Calling `ChatModel.call(...)` directly in Spring AI 2.1 only returns the tool call requests; the application must handle orchestration itself when using the low-level path.

Three categories of limits **solve three different problems**:

| Layer | What to Limit | Failure Prevented |
| --- | --- | --- |
| **Time (timeout/deadline)** | Connection wait time, single I/O operation, entire chain | Thread/request starvation from unresponsive dependencies |
| **Rate and capacity (quota/bulkhead)** | Requests/min, tokens/day, concurrent calls, connections | Exceeding provider limits, overloading dependencies |
| **Step count (tool/model loop limit)** | Tool calls, model round-trips, retry attempts | Runaway model loops, multiplied operations, uncontrolled cost |

A strong limit at one layer does not automatically protect the other layers. For example, `max-total-tool-calls: 6` does not stop **a single** HTTP call from hanging forever if I/O timeouts are not configured.

## 2. Designing Deadlines from the Outside In

### 2.1. Four Timing Boundaries to Distinguish

| Boundary | Start – End | Enforcement Mechanism |
| --- | --- | --- |
| **Connect timeout** | Opening a TCP/TLS connection to an external service | HTTP client/SDK or transport |
| **Request/response timeout** | Sending a request and receiving a response, per client semantics | `HttpRequest.timeout`, provider SDK, or MCP `request-timeout` |
| **Tool-call timeout** | From invoking the callback until a result or error is returned | Dependency client, propagated deadline, operation timeout |
| **End-to-end deadline** | From when the app receives the user request until replying/stopping | Application policy; must cover all model turns, tools, retries, and queuing |

In an HTTP-serving system, the overall deadline must include queuing and response-sending time. If an external request times out after 2 seconds, but is retried three times with backoff between attempts, **that single** tool can still consume over 6 seconds. If the model subsequently performs two more reasoning rounds, total latency climbs even further.

An **illustrative** budget for an endpoint needing to respond within roughly 15 seconds:

| Component | Design Budget |
| --- | ---: |
| Receive request, authenticate, orchestrate, and return response | 1 second |
| Initial model call | 5 seconds |
| Wait for order API (including retries if any) | 2 seconds |
| Final synthesis model call | 5 seconds |
| Variance buffer | 2 seconds |
| **Total** | **15 seconds** |

This is a **per-stage budget**, not a guarantee that every model will respond within 5 seconds. Measure real numbers and accept degraded responses when remaining time is insufficient.

A safe design uses an **absolute deadline** (for example, an end timestamp based on the process's monotonic clock); whenever calling downstream dependencies, compute the remaining time and take the **minimum** of the dependency's configured timeout and the remaining budget. When remaining time is insufficient for the next operation, stop early. Never allow a retry to start if it would exceed the deadline.

```text
outbound HTTP timeout = min(configured HTTP timeout, remaining deadline - reserve)
a single step's deadline must not exceed the overall request deadline
```

In Java, `System.nanoTime()` is suitable for measuring elapsed durations; do not use `System.currentTimeMillis()` to compute elapsed time because the system clock can be adjusted. Across multiple processes, propagate the deadline at system boundaries using an appropriate timestamp or TTL, then convert back to remaining time in each process.

### 2.2. Timeout Does Not Mean Work Was Cancelled

Returning `TIMEOUT` to the user does not guarantee the HTTP request or server-side operation has stopped. A write command might **have already succeeded on the external service** while the response was lost. `CompletableFuture.orTimeout(...)` and controller-layer timeouts also do not automatically cancel blocking I/O on another thread. Cancellation support from the SDK/transport, real I/O timeouts, pending task limits, and transaction status checks when the outcome is uncertain are all required.

Specifically, tools executing state-changing actions (canceling orders, transferring money, creating bookings) must use an **idempotency key** or a mechanism to verify whether the operation already occurred before retrying.

## 3. Concrete Configuration in Spring AI 2.1

### 3.1. Properties for OpenAI, Tool Calls, and MCP

Example `application.yml` for a deployment using OpenAI Chat and an optional MCP connection:

```yaml
spring:
  ai:
    openai:
      timeout: 12s
      max-retries: 1
    tools:
      limits:
        max-calls-per-tool-default: 3
        max-calls-per-tool:
          getOrderStatus: 2
          estimateShipping: 2
        max-total-tool-calls: 5
        on-limit-exceeded: THROW
    mcp:
      client:
        request-timeout: 3s
        modern:
          call-timeout: 6s
```

Meaning:

- `spring.ai.openai.timeout` is the request timeout for the **OpenAI Java SDK**; `spring.ai.openai.max-retries` is the **OpenAI SDK** retry limit, not the number of times a `@Tool` callback is invoked. This setting does not establish a 15-second deadline for the entire conversation chain.
- `spring.ai.tools.limits.*` caps **the number of tool calls within a single turn**, even across multiple model calls. Both a global cap and tighter caps for expensive tools can be set.
- `spring.ai.mcp.client.request-timeout` is the timeout for **a single exchange** with the MCP server. `spring.ai.mcp.client.modern.call-timeout` applies to **an entire MCP call** on connections using the `MODERN` protocol (including exchanges and input waits). Configuring `modern` does not turn a `LEGACY` transport into `MODERN`.

Properties depend on which starter/provider is actually loaded; merely adding keys to YAML does not automatically impose limits on a custom REST client inside a `@Tool`. On the OpenAI Responses API, verify the endpoint's specific options, while Anthropic uses `spring.ai.anthropic.timeout` and `spring.ai.anthropic.max-retries`. For other models, check provider documentation; do not assume one "global" property applies to every SDK.

**Distinguishing retry policies:** In Spring AI 2.1, some integrations use Spring AI's retry mechanism under `spring.ai.retry.*`, whereas OpenAI/Anthropic use their respective SDK retries. Verify the integration and version in use and avoid accidentally stacking two retry layers. When receiving `429` or `503`, even automatic client retries must remain within the overall deadline and remaining quota.

### 3.2. Tool Call Limits as a Spring AI 2.1 Feature

`DefaultToolCallingManager` in Spring AI 2.1 defaults to **40 calls per tool per turn** and **150 total calls per turn**. These are broad safety nets, usually **too high** for a business workflow like checking order status. Each turn counts from the latest `UserMessage`; the counter is not an hourly/daily tenant quota, and **does not** limit token counts or execution duration.

Besides YAML, limits can be configured programmatically:

```java
// Assume chatModel is an already-configured ChatModel.
var manager = ToolCallingManager.builder()
    .maxCallsPerTool(3)
    .maxCallsPerTool("getOrderStatus", 2)
    .maxTotalToolCalls(5)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();

var advisor = ToolCallingAdvisor.builder()
    .toolCallingManager(manager)
    .build();

var client = ChatClient.builder(chatModel)
    .defaultAdvisors(advisor)
    .build();
```

In this example, import the corresponding classes from Spring AI 2.1; `ToolCallingAdvisor` is configured explicitly to replace the default advisor. Do not register two `ToolAdvisor`s on the same `ChatClient`. When an application configures its own `ToolCallingManager`, choose **one** source of truth for limit configuration so you do not assume YAML is taking effect while a custom bean overrides it.

Two behaviors when the ceiling is hit:

| `onLimitExceeded` | Spring AI 2.1 Behavior | When to Use |
| --- | --- | --- |
| `THROW` (default) | Manager throws `ToolCallLimitExceededException`; `ToolCallingAdvisor` catches it and returns a **final response** indicating termination due to limit exceeded, along with metadata of previously completed tool calls if any | When the loop must not continue |
| `RETURN_ERROR_RESPONSE` | Skips the limit-exceeding call, creates an error `ToolResponse`, and feeds it back into the conversation; the model may continue | When you want the model to explain the limit was reached, with an **additional stop guard** |

Do not assume `THROW` bubbles out as an exception to the HTTP controller: when routed through `ToolCallingAdvisor`, it is converted into a terminating response. The application layer must inspect the finish reason/metadata and present a controlled error instead of treating it as a successful business answer.

## 4. Protecting a `@Tool` That Calls an External HTTP Service

Consider an order lookup assistant. "In-transit order" data must come from the order system, never guessed from the prompt. The execution chain has two rings of control:

1. **Before the callback:** the request is authenticated, the permitted tool set is selected, and quota and deadline are allocated.
2. **Inside the callback:** tenant and parameters are validated, concurrent calls are bounded, the API is invoked with timeouts, and responses are handled by error category.

The example below illustrates overload protection using a local `Semaphore` and obtaining a trusted tenant via `ToolContext`:

```java
import java.util.concurrent.Semaphore;
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

interface OrderGateway {
    // Validates tenant + orderId permissions and calls the API with its own timeout.
    String statusFor(String tenantId, String orderId);
}

public final class OrderTools {

    private final OrderGateway orders;
    private final Semaphore inFlight = new Semaphore(8);

    public OrderTools(OrderGateway orders) {
        this.orders = orders;
    }

    @Tool(name = "getOrderStatus",
          description = "Read the status of an order belonging to the current tenant")
    public String getOrderStatus(
            @ToolParam(description = "Order ID, for example DH-102") String orderId,
            ToolContext toolContext) {

        Object tenant = toolContext.getContext().get("tenantId");
        if (!(tenant instanceof String tenantId) || tenantId.isBlank()) {
            throw new SecurityException("UNAUTHORIZED");
        }
        if (orderId == null || !orderId.matches("DH-[0-9]{1,10}")) {
            return "INVALID_ORDER_ID";
        }
        if (!inFlight.tryAcquire()) {
            return "UPSTREAM_BUSY"; // Fail fast; do not build an unbounded queue.
        }
        try {
            return orders.statusFor(tenantId, orderId);
        }
        finally {
            inFlight.release();
        }
    }
}
```

The `Semaphore(8)` above only caps **eight concurrent calls within a single application instance**; it is not a per-tenant quota, cluster-wide QPS limit, or web server thread limit. In production, use a rate limiter/bulkhead at the API gateway or a shared store (e.g., Redis) across multiple instances, and apply timeouts on the actual HTTP calls. `OrderGateway` must verify that the tenant is authorized to view **that specific order**, rather than only validating the `orderId` format.

The application extracts `tenantId` from the authentication context and passes it into `toolContext`; never let the model supply it freely:

```java
String reply = ChatClient.create(chatModel)
    .prompt("Check the status of order DH-102")
    .tools(new OrderTools(orderGateway))
    .toolContext(java.util.Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
```

This is the place to pass trusted identity without placing `tenantId` in the model-generated JSON schema. Likewise, never put API keys, access tokens, or the entire security principal into tool results sent back to the LLM.

### 4.1. Timeouts Inside `OrderGateway`

A standard Java 17+ HTTP client can bound **connection** and **request** times as follows; this snippet demonstrates transport setup and does not include business auth or JSON parsing:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .build(); // Reuse across calls; do not instantiate per tool call.

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://orders.internal.example/api/orders/DH-102"))
    .timeout(Duration.ofSeconds(2))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response =
    http.send(request, HttpResponse.BodyHandlers.ofString());

// Afterward: check status code, access rights, and response schema.
```

In production code, handle `HttpTimeoutException`, `IOException`, and `InterruptedException`; if catching `InterruptedException`, restore the interrupt flag with `Thread.currentThread().interrupt()` before returning. Avoid returning raw exception messages or large raw JSON payloads to the model. Enforce limits on payload size, record counts, and allowed fields; strip PII, auth headers, and internal errors.

**Note:** `HttpRequest.timeout` bounds a single request according to Java client semantics; it does not establish a conversation-wide deadline and does not guarantee rollback of work already accepted by the server. With Spring `RestClient`/`WebClient`, timeouts must also be configured on the underlying HTTP transport; a `@Tool` annotation does not create timeouts on its own.

### 4.2. MCP Servers as External Dependencies Have Two Timing Layers

For MCP tools, distinguish between:

- `spring.ai.mcp.client.request-timeout`: wait time for a single exchange with the MCP server (Spring AI 2.1 docs list `20s` as default).
- `spring.ai.mcp.client.modern.call-timeout`: caps **the entire MCP call** on modern transports, including multiple exchanges and interactive waits, when configured.
- **Connect timeout** of the MCP transport: independent of `request-timeout`; for the JDK transport, Spring AI 2.1 documents an SDK default of around `10s` and configuration via `McpClientCustomizer<HttpClientMcpTransport.Builder>`.

When an HTTP MCP endpoint disconnects, explicitly decide whether "disconnected" means not executed or already executed with a lost response, especially for side-effecting tools. Enforce the outer deadline in the application instead of relying on MCP settings as the whole-conversation time ceiling.

## 5. Quotas: From Call Counts to Cost and Fairness

"Quota" has multiple units; do not use a single counter for every type:

| Type | Example Scope | Enforcement Approach |
| --- | --- | --- |
| **Request rate** | 30 requests/min/tenant to lookup tool | Token bucket/sliding window rate limiter at ingress |
| **Concurrent calls** | Max 8 in-flight requests to order service/instance | Bulkhead/semaphore, fail fast or small queue |
| **Call budget/turn** | Max 5 tool calls per user turn | `spring.ai.tools.limits.max-total-tool-calls` |
| **Token budget** | N tokens/day/tenant or daily spend cap | Pre-estimate, reconcile actual usage after model call |
| **Provider quota** | RPM/TPM/tokens or credits of external model API | Cap admission by the lower of provider limits and organizational budget |
| **Dependency quota** | 500 requests/min to partner API | Separate bucket per partner/key, allocate capacity across tenants |

**Scope** is the decisive factor. The 5-tool-calls/turn counter in `ToolCallingManager` does not share state across requests, across multiple JVMs, or between today and tomorrow. For daily limits, you need **dedicated counters** per tenant/user/tool with atomic updates and appropriate TTLs. Restrict high-cardinality labels/counters to avoid memory exhaustion and metrics explosion.

Suggested admission control flow:

```mermaid
flowchart TD
    A[Authenticated request] --> B{Tenant budget remaining?}
    B -->|No| X[429 / quota exhausted message]
    B -->|Yes| C{Concurrency slot available?}
    C -->|No| Y[429 or 503 + retry later]
    C -->|Yes| D[Allocate budget and deadline]
    D --> E[LLM / Tool / External API]
    E --> F[Record actual usage and release slot]
```

When multiple requests for the same tenant run concurrently, never use a non-atomic "read counter → check available → increment later" sequence; both requests can exceed the quota. Use **pre-reservation**, adjust based on actual usage afterward, explicitly define whether quotas are refunded on failed requests, and do not double-count internal retries as new user requests.

Do not conflate **user quota** with **provider quota**. Even when a user has 20 turns remaining, the OpenAI or partner account may have exhausted its tokens/minute. In that case, reject/throttle at the app layer, allocate capacity fairly, and protect external services.

## 6. Retries, Backoff, and Circuit Breakers

### 6.1. Only Retry Recoverable Failures

| Signal | Recommended Handling | Why |
| --- | --- | --- |
| `408` / timeout before outcome is certain | May retry **pure reads**, within remaining deadline and attempts | Server state is unknown on timeout |
| `429` rate limit | Respect `Retry-After` if present, slow down globally; do not let all clients retry simultaneously | Prevents traffic thundering herds |
| Transient `502/503/504` | Bounded retries, exponential backoff + jitter, or circuit breaker | Usually temporary faults |
| `400` invalid schema/arguments | Do not retry the same request; fix the input | Repeating will not make bad input valid |
| `401/403` missing permissions | Do not retry with the same identity; stop and report authorization error | Avoids noisy auth failures |
| Write sent but response lost | Check state/idempotency before retrying | Prevents double execution |

Cap retries by both **attempt count** and **remaining time**. For example, an HTTP request capped at 2 seconds, retried twice with 200 ms backoff, can take around 4.2 seconds even before queuing and overhead. If only 2 seconds remain in the tool budget, a second attempt must not be permitted.

Avoid **three-layer nested retries**: SDK auto-retries model → advisor loops tools → tool's HTTP client also retries. If each layer tries 3 times, downstream operations can multiply far beyond expectations. Document who owns retries for each I/O hop and measure actual `attempt` counts.

### 6.2. Circuit Breakers and Bulkheads Serve Different Purposes

- **Circuit breakers** open when a dependency fails continuously, short-circuiting likely-failing calls and allowing controlled probing upon recovery.
- **Bulkheads** cap concurrent tasks or resources allocated to a dependency so a slow order service does not consume every thread needed by other features.
- **Rate limiters** smooth request rates over a time window; they do not by themselves cap long-running in-flight requests.

Spring AI does not automatically attach a circuit breaker to **every** Java method annotated with `@Tool`. Implement them in `OrderGateway`/services using your chosen resilience library, HTTP gateway, or shared infrastructure; remember that timeouts, retries, and circuit breakers must share a single **effective deadline**.

## 7. Behavior When Completion Is Not Possible

When a tool times out or exhausts its limit, do not expose stack traces, internal hostnames, SQL, secrets, or other orders' data in the message received by the model. Standardize results at the service boundary, for example:

```json
{
  "ok": false,
  "errorCode": "UPSTREAM_TIMEOUT",
  "retryable": false,
  "message": "Unable to retrieve order status at this time."
}
```

In this example, `retryable: false` means **do not retry within the current turn** because the budget is exhausted; this is an application policy decision, even though the underlying infrastructure fault might be transient. Returning `UPSTREAM_BUSY` should guide the UI to suggest trying again later rather than pushing the model to immediately call the tool again.

Spring AI 2.1 routes tool exceptions through `ToolExecutionExceptionProcessor`. By default, `RuntimeException` messages may be sent back to the model, whereas checked exceptions and `Error`s are thrown; this strategy can be changed with `spring.ai.tools.throw-exception-on-error=true` or a custom processor. When handling sensitive data, perform **sanitization** before exceptions reach this layer. Quota exhaustion is an operational business state, not something where raw `Exception.getMessage()` should be forwarded blindly.

Classify final user responses:

- **Success:** Tool data is valid, fresh enough, and the user is authorized to access it.
- **Partial success:** A secondary service was slow; present verified parts and clearly note what is missing.
- **Service unavailable:** Deadline/quota/loop limit was reached or a core service is down; return a concise message with next steps.
- **Transaction outcome unknown:** For write operations, check transaction status via the idempotency key; never claim failure or success before verifying.

`returnDirect = true` on a tool can skip an extra model call when the tool result itself serves as the final answer; it is a **per-tool** latency optimization, not a substitute for authorization, quotas, or dependency limits.

## 8. Monitoring Timeouts and Quotas to Verify Limits Work

Observe across every tier: user request → model turn → tool call → outbound API. Spring AI 2.1 emits a Micrometer observation for tools named `spring.ai.tool`; combine HTTP client spans and the request's trace ID to pinpoint which segment is slow.

| Signal | What to Observe | How to Interpret |
| --- | --- | --- |
| Latency | p50/p95/p99 of request, model, tool, and upstream | p99 rises before users begin hitting timeouts |
| Rejections | Quota hits, slot denials, circuit opens | Whether the system is self-protecting or under-provisioned |
| Loops | Tool calls/turn, model requests/turn, finish reasons | Detects abnormal repetitive tool calling by the model |
| Retries | Attempts/operation, backoff, `429`/`503` | Shows whether retries are amplifying an outage |
| Cost | Input/output tokens, consumption per tenant | Detects cost spikes even without higher request volume |
| Dependencies | Connect timeouts, request timeouts, response bytes, active calls | Distinguishes network faults, API errors, and heavy load |

Do not attach `userId`, `orderId`, or raw sensitive arguments/results as metric labels; use bounded-cardinality keys such as `tool.name`, `dependency.name`, `error.code`, and controlled tenant identifiers in a quota accounting system if needed. When debugging a specific incident, search by trace ID using redacted logs.

A useful heuristic: if p95 tool latency rises while `inFlight` slots hit their ceiling, the dependency itself is likely slowing down. If p95 model latency rises alongside `429` rates from the provider, review model quotas and retries before raising tool limits.

## 9. Testing Boundary Conditions

In tests, replace external APIs with HTTP mocks/servers capable of injecting delays, returning `429`, and dropping connections. You do not need to hit real APIs or rely on non-deterministic model outputs to verify operational policies.

| Scenario | Setup | Pass Criteria |
| --- | --- | --- |
| Hanging API | Hold connection past request timeout | Tool stops, slot is released, no thread buildup |
| Connect timeout | Host does not respond to handshake | Fails within the connect timeout bound |
| Per-tenant quota | N concurrent requests exceed threshold | Grant/deny decision is atomic, never exceeds quota |
| Full bulkhead | Occupy all 8 slots in the example | New requests fail fast, never hang indefinitely |
| `429` and `Retry-After` | External API rate-limits calls | Stops or waits within deadline, no "retry storm" |
| Tool calls exceed limit | Model requests more than `max-total-tool-calls` | Loop stops or errors per config; no extra tools run |
| Two tool calls in one response | One succeeds, one exceeds cap | Clearly marks executed result and stop reason |
| Write times out after server commit | Drop connection after commit | Idempotent retry creates no duplicate record |
| Client disconnects mid-flight | Cancel request in UI | No runaway tasks; work cancelled/resources freed per transport |
| Model out of time | Remaining deadline less than minimum for next step | Controlled stop without starting a new round |

Measure **actual elapsed time**, outbound HTTP call counts, callback invocation counts, occupied slots, and application responses. With `ToolCallingAdvisor`, also assert the finish reason for `ToolCallLimitExceededException`; do not merely assert the presence or absence of text.

## 10. Operational Rollout Practice

For an order-lookup assistant, an initial baseline configuration could be:

1. Receive request, authenticate user, allocate per-tenant quota and overall deadline.
2. Include only authorized tools in the request; for read tools, enforce outbound client timeouts and bound concurrency with a bulkhead.
3. Cap tool calls/turn below Spring AI 2.1's defaults; set tighter per-tool caps for expensive tools.
4. Assign retry ownership to **one specific layer**, only for recoverable errors, never exceeding the deadline; give write commands idempotency keys.
5. When quotas, timeouts, or circuit breakers trip, return standardized errors; halt the reasoning loop and preserve status of any transactions already initiated.
6. Monitor p95/p99, error counts, execution counts, tokens, and throttling counts; tune using real measurements.

Key takeaway: **timeouts** bound waiting time, **quotas** bound capacity/cost, and **tool-call limits** bound reasoning steps that can execute. A safe Spring AI tool calling application combines all three with **end-to-end deadlines, domain authorization, and failure-mode behavior**, rather than expecting the model to stop on its own or a single property to govern every dependency.

### References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, `ToolCallingManager`, tool call limits, exception processor, and `ToolContext`.
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): execution loop, custom manager, and termination behavior.
- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): OpenAI SDK timeouts and max retries.
- [Spring AI 2.1.0 — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): Anthropic SDK timeouts and max retries.
- [Spring AI 2.1.0 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `request-timeout`, modern `call-timeout`, and transport connect timeout.
- [Spring AI — Retry (reference by integration)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html): distinguishes models using Spring AI retry vs. self-retrying SDKs; note that the SNAPSHOT page may differ from the deployed 2.1.0 release.
- [Java 17 — HttpRequest.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration)): timeout for a single HTTP request.
