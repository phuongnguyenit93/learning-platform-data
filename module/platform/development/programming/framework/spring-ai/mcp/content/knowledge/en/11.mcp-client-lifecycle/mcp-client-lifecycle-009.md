# Configuring timeouts and behavior when servers are unavailable

> **Chapter:** Building an MCP Client and Managing Its Lifecycle  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI connects AI applications to MCP Servers to access tools, resources, and prompts, and can wire tool callbacks into `ChatClient`. When a server boots slowly, loses connectivity, or is not yet ready for requests, choosing **timeouts** and **degradation policies** determines whether the application fails startup, hangs indefinitely, or continues operating safely.

## Learning objectives

After this lesson, you will be able to:

1. Describe the MCP Client lifecycle from connection config through initialization/capability discovery, invocation, disconnection, and resource closure.
2. Distinguish **connect timeout**, **MCP request timeout**, **total call timeout**, **proxy timeout**, and **`ChatClient` request timeout**.
3. Configure `spring.ai.mcp.client.request-timeout`, `initialized`, and STDIO/Streamable HTTP transports for your exact Spring AI version.
4. Understand the differences between **legacy** MCP clients and **modern** HTTP clients, especially behavior when servers are unavailable at application startup.
5. Design **fail-fast** policies for required services or **graceful degradation** when an MCP Server is an optional dependency.
6. Implement bounded retry/backoff while preventing automatic duplicate invocations of side-effecting tools.
7. Verify readiness, metrics, and realistic failure cases with MCP Client/`ChatClient`.

## 1. Why do timeouts shape the MCP Client lifecycle?

Consider a customer support application using `ChatClient` and two MCP Servers:

- `orders`: provides the `get_order_status` tool, essential for order lookup functionality.
- `knowledge`: provides resources and prompts to assist answers, which may temporarily go down.

At the moment the Spring Boot application starts, the `orders` server might still be connecting to its database, while `knowledge` is deploying a new version. If the MCP Client tries to initialize both connections immediately, one unready server can slow down or break application startup.

Conversely, if configuration skips initialization or stretches every timeout to extreme lengths, the application may open its HTTP port yet leave `ChatClient` calls hanging for a long time without telling users which feature is degraded.

**Two key design questions:**

1. **At startup:** Is the MCP Server a **mandatory** dependency for the application to be considered ready to serve traffic?
2. **At runtime:** If a server disconnects after already running, should the client retry, reject requests, or omit unavailable tools?

Good configuration answers both questions. A single `request-timeout` value cannot govern the entire lifecycle.

## 2. Connection states of an MCP connection

You can model a connection's lifecycle as follows:

~~~mermaid
stateDiagram-v2
    [*] --> Configured
    Configured --> Connecting: Start contacting/initializing
    Connecting --> Ready: Valid protocol, discovery succeeded
    Connecting --> Unavailable: Network error or timeout
    Ready --> Unavailable: Server lost connection / response failed
    Unavailable --> Recovering: Per retry/recovery policy
    Recovering --> Ready: Check succeeded
    Recovering --> Unavailable: Still failing
    Ready --> Closed: Application closing
    Unavailable --> Closed: Application closing
    Closed --> [*]
~~~

This is an **application-level logical model** for design and monitoring, not a standard state enum exposed by every Spring AI MCP SDK.

| Logical state | What is happening | Application action |
| --- | --- | --- |
| `Configured` | Transport, endpoint, or command is declared but unverified | Do not advertise "MCP ready" yet |
| `Connecting` | Opening connection and/or running handshake/discovery | Apply bounded timeout |
| `Ready` | Can send requests per negotiated MCP version and capabilities | Allow use of genuinely supported features |
| `Unavailable` | Unreachable, request timed out, or transport closed | Report accurate status; apply fallback per policy |
| `Recovering` | Reconnecting, rediscovering, or probing on schedule | Use backoff, rate limits, and observe progress |
| `Closed` | Client and transport resources released | Stop sending requests over that connection |

Distinguish **connection state** from **individual tool state**. A connection can be completely healthy while `get_order_status` returns business error `ORDER_NOT_FOUND`. Conversely, a server may be reachable yet omit the tool the client expects.

## 3. Two version branches: legacy MCP and modern HTTP

Spring AI integrates MCP across multiple revisions. Before picking timeouts or startup strategies, determine your **protocol version** and **library version**.

### 3.1. Legacy MCP

For legacy connections (such as STDIO or Streamable HTTP under the legacy protocol):

1. The client builds the transport, connects to the server, or spawns a child process.
2. The client performs `initialize` to negotiate protocol version and capabilities if configured to initialize.
3. The client completes initialization per contract (typically including `notifications/initialized`).
4. The client can call `tools/list`, `resources/list`, `prompts/list`, and supported requests.
5. When the application shuts down, transport/client resources are cleaned up.

Per the Spring AI MCP Client Boot Starter documentation, the property:

~~~yaml
spring:
  ai:
    mcp:
      client:
        initialized: true
~~~

enables **auto-initializing legacy clients upon creation**; in documented releases, this is the default.

**Critical note:** `initialized: false` only changes automatic initialization. It **does not automatically add retries**, does not guarantee startup succeeds in every situation, and does not turn an uninitialized client into a ready MCP connection. If you disable auto-initialization, the application must proactively complete the lifecycle before calling tools.

### 3.2. Streamable HTTP under modern MCP

In Spring AI supporting MCP protocol revision **2026-07-28 ("modern")**, an HTTP connection is marked as:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8080
              protocol: MODERN
~~~

For modern MCP:

- The protocol is **stateless** and has **no `initialize` handshake** like legacy.
- Creating the client **does not require contacting the server at startup**.
- `spring.ai.mcp.client.initialized` **does not apply** to modern connections.
- By default, no requests are sent to a modern server at startup when `listen=false`.
- The connection's tools are discovered when a request needs to resolve the tool list; an unready server can cause only that connection's tools to be temporarily omitted from the list, via SDK-supported mechanisms.
- Dedicated modern properties exist for total call timeout and the cool-down window before re-querying an unreachable server.

**Do not apply the legacy `initialize` flow to modern** merely because both use Streamable HTTP. HTTP transport and MCP protocol version are two independent axes. Conversely, in this Spring AI line, `spring.ai.mcp.client.stdio.connections` still creates **legacy** connections; modern STDIO requires a different transport setup via SDK APIs.

### 3.3. Comparison matrix

| Criterion | Legacy client | Modern HTTP client |
| --- | --- | --- |
| Protocol initialization | `initialize` and legacy lifecycle | No `initialize` handshake |
| `spring.ai.mcp.client.initialized` | Effective in supporting versions | Not applicable |
| Contacts server when client is created | May occur due to auto-initialization | Not by default; exception when using listen stream |
| Tool discovery | Tied to legacy client/session | Can run whenever tools are resolved, subject to caching |
| Single-exchange timeout | `spring.ai.mcp.client.request-timeout` | Uses the same property |
| Total call budget | Must be designed/verified per SDK and app | Has `spring.ai.mcp.client.modern.call-timeout` in supporting lines |
| Recovery when server unreachable | Do not assume built-in retry/reconnect for all errors | Has `modern.unreachable-cool-down` for specific discovery mechanisms |
| Identity | Legacy clients are commonly shared | Has `PER_REQUEST`, `SHARED`, `CUSTOM` scopes |
| Resource cleanup | Close client/transport on shutdown | Close client/transport/listen stream per SDK model |

**Both branches** must still enforce access permissions, timeout bounds, tool result validation, and mid-call disconnect handling.

## 4. Separating timeouts by layer

Timeout names can sound alike while measuring completely different things.

| Limit | When timer starts | When it ends | What happens if exceeded? |
| --- | --- | --- | --- |
| **DNS/connect timeout** | When connecting to the server address | Network connection established | Backend unreachable |
| **Protocol initialization timeout** | When legacy client must `initialize` | Init response received and processed | Client never reaches ready state |
| **MCP request timeout** | When sending one MCP exchange | Corresponding response received | Request fails or times out |
| **Total call timeout** | When an entire tool call starts | All exchanges/waits of the call finish | Cancelled or timed out per SDK |
| **Proxy read/idle timeout** | While reverse proxy waits for data | Data/response arrives in time | Proxy may sever HTTP/SSE stream |
| **Model timeout** | When calling LLM via `ChatClient` | Model replies or stream finishes | Model call times out |
| **Application SLA deadline** | When HTTP/API request enters the app | App returns final response | End user gets end-to-end timeout |

Increasing `spring.ai.mcp.client.request-timeout` **does not automatically raise** the transport connect timeout, reverse proxy timeout, or model provider timeout. An API endpoint with a 30-second deadline will still cut off responses even if an MCP tool is configured to allow 2 minutes.

### 4.1. Spring AI MCP Client `request-timeout`

In Spring AI MCP Client Boot Starter lines supporting this property:

~~~yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 25s
~~~

`25s` is an **illustrative value**, not a default recommendation. Spring AI documentation states a default of `20s` for `spring.ai.mcp.client.request-timeout`; it governs the wait time for one MCP request/exchange per your version's API.

This affects operations such as initialization, tool calls, or resource reads when dispatched as corresponding requests. However, **do not treat it as the total duration limit across multi-step interactions**. For multi-exchange or interactive flows, inspect SDK and application deadlines too.

### 4.2. Connect timeout differs from request timeout

For **modern HTTP** on the MCP Java SDK using the JDK HTTP transport, Spring AI docs note a default transport connect timeout of roughly **10 seconds** with no direct Spring Boot property equivalent.

In Spring AI versions supporting this builder type, for example:

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;

// Add imports for McpClientCustomizer and HttpClientMcpTransport
// from the exact Spring AI/MCP Java SDK version in use.
@Bean
McpClientCustomizer<HttpClientMcpTransport.Builder>
connectTimeoutCustomizer() {
    return (connectionName, builder) ->
            builder.connectTimeout(Duration.ofSeconds(3));
}
~~~

This is a **modern API configuration snippet described in Spring AI docs**, though package imports must match your dependencies. It tunes the **connect timeout**—it neither replaces `request-timeout` nor enables retries. If the server never completes the TCP handshake, connect timeout governs how long the client waits; if the server connects via TCP yet fails to respond to an MCP method, request timeout applies.

Do not assume `McpClientCustomizer<HttpClientMcpTransport.Builder>` exists across all legacy/WebFlux Spring AI lines; verify transport types and customizer APIs individually.

### 4.3. Total call timeout in modern MCP

Modern Spring AI supports:

~~~yaml
spring:
  ai:
    mcp:
      client:
        modern:
          call-timeout: 90s
~~~

`modern.call-timeout` caps the **entire call**, spanning multiple exchanges and protocol-mandated input waits—unlike `request-timeout`, which caps a **single exchange**.

For example, for a multi-turn tool asking follow-up questions or interactions: `request-timeout: 20s` and `modern.call-timeout: 90s` bound each exchange and the overall call respectively. If a single exchange takes 35 seconds with no intermediate response expected by the SDK, it can still expire at 20 seconds despite a 90-second call-timeout.

When using a legacy client or a Spring AI version without `modern.call-timeout`, do not add this property expecting it to take effect. Verify actual APIs and enforce application deadlines.

## 5. Legacy MCP Client config: controlled initialization

Example Spring Boot setup using legacy MCP Client over STDIO and Streamable HTTP:

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: customer-support
        type: SYNC
        initialized: true
        request-timeout: 20s
        toolcallback:
          enabled: true
        stdio:
          connections:
            knowledge:
              command: java
              args:
                - -jar
                - /opt/mcp/knowledge-server.jar
        streamable-http:
          connections:
            orders:
              url: http://localhost:8080
              endpoint: /mcp
~~~

**Assumptions:** the `knowledge` server exists at the path shown and `orders` speaks a compatible legacy protocol. This is a conceptual configuration example, not a standalone runnable system without real MCP Servers.

| Property | Role |
| --- | --- |
| `client.enabled` | Enables/disables the MCP Client starter |
| `client.type` | Selects SYNC or ASYNC per library mechanism |
| `client.initialized` | Controls whether legacy clients auto-initialize when created |
| `client.request-timeout` | Time limit for an MCP request |
| `client.toolcallback.enabled` | Exposes MCP tools via Spring AI tool callbacks when enabled |
| `stdio.connections.knowledge` | Runs an MCP Server as a child process |
| `streamable-http.connections.orders` | Declares an HTTP connection to an MCP Server |
| `endpoint` | MCP path on the HTTP server |

### 5.1. If the STDIO Server takes a long time to boot

With STDIO, the client may spawn `java -jar knowledge-server.jar` and then initialize. Common startup bottlenecks include:

- Slow JVM/Spring Boot startup or dependency loading.
- Server waiting on databases or external APIs not yet ready at startup.
- Invalid command, working directory, or sandbox settings causing immediate exit.
- On Windows, commands like `npx` are `.cmd` batch files requiring `cmd.exe /c` depending on `ProcessBuilder`.
- Server printing banners/logs to stdout, corrupting STDIO JSON-RPC.
- Missing execute permissions or required environment variables.

**How to diagnose:** capture child process stderr logs, verify stdout carries only JSON-RPC, and check exit codes, process start timestamps, when the server answers `initialize`, and actual timeouts. If the server cannot start at all, lengthening timeouts will not fix broken paths or missing dependencies.

### 5.2. If you want to defer legacy initialization

You may encounter:

~~~yaml
spring:
  ai:
    mcp:
      client:
        initialized: false
~~~

This is **not an "auto-reconnect when server comes online" switch**. In supporting versions, it only suppresses auto-initialization at client creation time. The application must explicitly trigger initialization and manage errors/readiness before using MCP capabilities.

When dependencies are optional, a clean design separates optional MCP Clients/`ToolCallbackProvider`s from mandatory startup paths, introduces an availability manager, connects deliberately under policy, and exposes tools only once truly ready. Exact bean registration and bootstrap hooks vary by SDK/version; **never assume auto-configuration includes all this fallback logic out of the box**.

## 6. Modern HTTP config: no server dependency at startup

Example for Spring AI supporting MCP 2026-07-28 modern:

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        modern:
          call-timeout: 90s
          unreachable-cool-down: 30s
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8080
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
              listen: false
~~~

Key points to understand:

- `protocol: MODERN` requires a **modern MCP Server**. If the server only speaks legacy, the connection does not fall back to legacy `initialize` negotiation.
- `PER_REQUEST` creates a dedicated client per tool-resolution turn, fitting per-call user identity propagation.
- `listen: false` avoids opening a change-notification stream at startup.
- `unreachable-cool-down: 30s` avoids hammering an unreachable server during tool discovery.
- `request-timeout` and `call-timeout` govern **two distinct time scopes**.

**Important:** these capabilities apply to **modern connections** in supporting library releases; older Spring AI releases lack `protocol`, `client-scope`, `modern.call-timeout`, or `unreachable-cool-down`.

### 6.1. Unready server: how do modern connections behave?

Per Spring AI modern documentation:

1. The application can boot without **contacting** the modern server yet.
2. When `ChatClient` needs the tool list, the client attempts to reach the server.
3. On connection failures, timeouts, lost responses, or HTTP `5xx`, `408`, or `429`, the server is temporarily marked unreachable in discovery; its tools may be **temporarily omitted from the list** for the duration of `unreachable-cool-down`.
4. Tools from other healthy modern connections remain usable.
5. Once cool-down expires, the client can probe the list again on a subsequent request.

By contrast, HTTP `401`, `403`, or `404` are not lumped into "server temporarily unreachable": errors surface to the caller so the application can fix credentials or bad endpoint paths. **Never swallow authentication failures as "server offline."**

`unreachable-cool-down` is not a general retry policy for every tool call. When an actual tool invocation fails mid-execution, application retry and idempotency policies must still govern recovery.

### 6.2. Enabling `listen` when tool list changes matter

You can configure:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            tickets:
              url: http://localhost:8080
              protocol: MODERN
              listen: true
~~~

In this modern line, `listen=true` opens a stream after startup to receive tool-list change notifications. If connecting fails, opening the stream **does not fail startup**; the client retries with bounded exponential backoff.

However, the listen stream **does not replace tool discovery**, and a server might not support that stream. Check reverse proxy/SSE buffering, idle timeouts, and identity for the listen connection: the stream may open outside any user request, so it does not automatically carry a user principal.

If you do not rely on cached tool lists or the server does not emit change notifications, do not turn on `listen` mechanically as a "fix for unready servers."

### 6.3. Modern endpoint paths differ from legacy

Spring AI modern docs specify that `endpoint` is **appended to `url`**; therefore:

~~~yaml
url: http://localhost:8080
endpoint: /mcp
~~~

targets `http://localhost:8080/mcp`.

If misconfigured as:

~~~yaml
url: http://localhost:8080/mcp
endpoint: /mcp
protocol: MODERN
~~~

the client may mistakenly hit `/mcp/mcp`. A `404` from this misconfiguration **is not evidence that the server is unready**, and increasing timeouts will never fix it. Legacy HTTP URL resolution can differ; check the exact transport you use.

## 7. Choosing fail-fast vs. graceful degradation

No single policy fits every MCP Server. Classify dependencies by business impact.

### 7.1. Mandatory dependencies: fail-fast or fail readiness

For example, a financial order-processing service must not operate if a mandatory MCP Server required to verify transaction states is unreachable.

**Sound policy:**

- If a mandatory dependency cannot be verified, reject requests that require it.
- The Boot app may stay running to serve health/diagnostics, provided feature or instance readiness accurately reflects it cannot serve full traffic.
- If the architecture requires aborting startup altogether, perform a bounded availability check during startup and fail explicitly under policy.
- Never report "ready" simply because the HTTP port is listening.

Distinguish **liveness** from **readiness**. An application can be alive and answering health checks while still unfit to serve workflows dependent on an MCP Server.

### 7.2. Optional dependencies: degraded mode with disclosure

For example, if the knowledge documentation server is temporarily down, the app can still answer general queries not relying on internal docs.

**Sound policy:**

- Keep independent features running.
- Hide or disable unavailable MCP tools/resources from the model flow if your client mechanism supports it.
- Inform the user that a data source is currently unavailable—**never guess** lookup results.
- Never fabricate a "fake success result" for `get_order_status` when the server is unreachable.
- Once the server recovers, refresh tool/resource catalogs and restore full mode.

~~~mermaid
flowchart TD
    A["Receive user request"] --> B{"Does this feature need an MCP Server?"}
    B -- "No" --> C["Handle normally"]
    B -- "Yes" --> D{"Is the dependency ready?"}
    D -- "Yes" --> E["Invoke tool/resource via MCP Client"]
    D -- "No" --> F{"Required dependency?"}
    F -- "Yes" --> G["Return unavailable / ask to retry later"]
    F -- "No" --> H["Use standalone features only<br/>and clearly state limitations"]
    E --> I["Return verified result"]
~~~

**Principle:** graceful degradation does not mean "ignoring all errors." It must preserve access controls, accuracy, and transparency about missing data sources.

### 7.3. Health checks must not cause accidental side effects

To check whether an MCP Server is ready, use a lightweight probe matching the server's capabilities and transport—such as a discover/list operation or `ping` **if actually supported by the server**—with a short timeout.

Never use a write `tools/call` as a health check. Avoid overly aggressive polling that overloads dependencies or hits every server on every readiness probe. With modern MCP, active health checks alter the "no startup contact" assumption; make that choice intentionally.

Spring Boot Actuator's `/actuator/health` does not automatically understand full MCP state unless the application defines and registers the necessary health indicators and availability policies.

## 8. Combining MCP ToolCallbackProvider with ChatClient

The Spring AI MCP starter can provide a `ToolCallbackProvider` backed by discovered MCP tools.

Integration example in supporting Spring AI releases:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Import SyncMcpToolCallbackProvider from the Spring AI version in use.
@Configuration
class ChatWithMcpConfiguration {

    @Bean
    ChatClient customerChatClient(
            ChatModel chatModel,
            SyncMcpToolCallbackProvider toolCallbackProvider) {

        return ChatClient.builder(chatModel)
                .defaultToolCallbacks(toolCallbackProvider)
                .build();
    }
}
~~~

**Meaning:** pass the **provider** to `ChatClient` so tools can be resolved via the appropriate mechanism. With modern `PER_REQUEST`, tool lists/callbacks are resolved per request, respecting scope and live server availability.

Never snapshot `toolCallbackProvider.getToolCallbacks()` **once at bean creation** and reuse it forever across all requests and users. In modern MCP, an early snapshot can bind to the first resolution's client/caller and fail to reflect servers coming back online or updated tool lists.

In other API releases, `ToolCallbackProvider` signatures, bean names, and `ChatClient` wiring methods may differ. Check resolved dependencies and docs before copying code.

### 8.1. If the server goes down between two model tool calls

A common scenario:

1. The model receives the `get_order_status` tool definition.
2. The model decides to call the tool.
3. The MCP Server restarts right before `tools/call` arrives.
4. The tool call fails with a transport/timeout error.

This is normal in distributed systems: seeing a tool at discovery time does not guarantee the server stays online forever. The client must classify the error, never return fabricated business data, avoid infinite retries, and define clearly what to report to the model and user.

Some tool errors can be surfaced by Spring AI back to the model as error content, while some transport errors throw exceptions before that layer; **never assume the model automatically recovers or retries every failure**.

## 9. Retries, backoff, and circuit breakers

When a server is unready, retries aid recovery—but can worsen outages if too many clients reconnect simultaneously.

### 9.1. Classify errors before retrying

| Error / symptom | Safe to retry? | Reason |
| --- | --- | --- |
| Connection refused while server is booting | Yes, with bounded backoff | Likely transient startup phase |
| Transient DNS failure or connection reset | Depends on network conditions | May recover |
| HTTP `503`, `502`, `504` | Possibly, per policy and `Retry-After` if present | Backend temporarily unavailable |
| HTTP `429` | Wait per rate-limit policy | Avoid piling on traffic |
| HTTP `401` | Do not retry blindly | Usually needs re-authentication |
| HTTP `403` | Never retry to bypass permissions | Policy issue must be resolved |
| HTTP `404` | Usually requires fixing endpoint/path | Retrying will not fix bad config |
| Tool returns `INVALID_ARGUMENT` | No, unless input changes | Parameters must be corrected |
| Tool returns `INSUFFICIENT_STOCK` | No, unless business state changes | Not a network error |
| Timeout on a side-effecting tool | **Not automatically** | Server may already have executed it |

**Never lump permission errors or bad inputs into "server unavailable."** Doing so hides misconfigurations and creates unnecessary server load.

### 9.2. Backoff and jitter

An illustrative retry policy for **read-only discovery operations with no side effects**:

~~~text
Initial attempt: try immediately
Retry 1 after failure: wait ~1 second + jitter
Retry 2: wait ~2 seconds + jitter
Retry 3: wait ~4 seconds + jitter
Afterward: stop this retry burst, return unavailable, and schedule another probe window
~~~

`jitter` is a small random delay preventing multiple instances from flooding the server simultaneously upon recovery. Attempt counts, total elapsed time, and wait durations must stay within the feature's budget. With many clients, use circuit breakers and concurrency limits to prevent retry storms.

Modern MCP has `unreachable-cool-down` for Spring AI's tool discovery mechanism; **do not layer another custom retry loop on top of cool-down** without understanding how they interact. For legacy clients, implementing retries may require a dedicated coordinator service and version-appropriate lifecycle APIs.

### 9.3. Preventing duplicate calls to write tools

Suppose `create_order` or `charge_payment` is sent, and the client times out before receiving a response. The server may have committed the operation.

Do not do this:

~~~text
try:
    call create_order()
except Timeout:
    call create_order()  // Risk of creating two orders
~~~

Instead, design a stable idempotency key across retries, persist transaction outcomes by key, and expose a status-check mechanism. Having a JSON-RPC `id` does not substitute for domain-level idempotency.

For read-only tools, retries carry lower risk though still need bounds. For write tools, verify **business state** before resending.

## 10. Setting timeouts based on a time budget

Do not pick an arbitrary single number for the entire application. Base budgets on SLAs, p95/p99 latencies, and tool characteristics.

### 10.1. Illustrative budget

Suppose a Chat API has a 120-second end-to-end limit:

| Component | Illustrative budget |
| --- | --- |
| Prep / context / validation | 5 seconds |
| Model tool selection | 25 seconds |
| MCP tool including network and business processing | 45 seconds |
| Model final response synthesis | 25 seconds |
| Forwarding / logging buffer | 20 seconds |
| **Total** | **120 seconds** |

These values illustrate budget addition only, not universal defaults. One request may invoke multiple tools or multiple model turns and require broader accounting.

If `generate_report` is expected to take 45 seconds, `request-timeout: 20s` will be too short if all work happens inside one exchange without appropriate intermediate responses. Raising it also requires checking client SLAs, reverse proxy idle/total timeouts, and cancellation support.

### 10.2. Timeouts must respect the dependency chain

Conceptual diagram:

~~~mermaid
flowchart LR
    A["Web client / API timeout"] --> B["Application / ChatClient deadline"]
    B --> C["MCP client request/call timeout"]
    C --> D["Transport connect timeout"]
    C --> E["Proxy / LB idle timeout"]
    E --> F["MCP Server / tool processing"]
~~~

Downstream execution can continue even after an upstream caller expires; thus, timeouts are not automatic transaction/rollback mechanisms.

When a server emits SSE events or progress notifications, proxies can keep connections open if configured appropriately; yet the MCP Client's `request-timeout` still carries its own semantics. **Do not rely on heartbeats to bypass every total timeout budget.**

## 11. Diagnosing unavailable servers per transport

### 11.1. STDIO

| Symptom | What to check | Fix |
| --- | --- | --- |
| Process spawn fails | `command` path, execute permissions, working directory | Fix command/args; do not just raise timeout |
| Process exits immediately | Exit code and stderr | Fix JVM config, dependencies, env vars |
| Client reports JSON-RPC parse error | Whether STDIO stdout contains banners/logs | Route logs to stderr; disable banner |
| `initialize` times out | JVM boot time, server transport setup, init errors | Measure startup and adjust architecture/timeouts |
| `npx` fails on Windows | `npx.cmd` requires `cmd.exe /c` | Use the proper wrapper |
| Process dies later | Server crash/OOM, closed stdin | Clean up connection; apply bounded restart policy |

The MCP Client owns or manages the child process per transport, so it must close processes/streams on shutdown. Never keep references to a closed client/transport and keep sending requests.

### 11.2. HTTP / Streamable HTTP

| Symptom | What to check | Fix |
| --- | --- | --- |
| Connection refused | Host/port not open yet, server booting | Connect timeout + bounded retry/backoff |
| Connects but requests hang | MCP endpoint/capability, slow upstream | Measure `request-timeout` and processing time |
| HTTP 401/403 | Expired token, scope/permission | Fix auth/permissions; do not label as server offline |
| HTTP 404 | Wrong path or legacy/modern endpoint mismatch | Fix route, `url`, and `endpoint` |
| HTTP 502/503/504 | Gateway cannot reach backend or timed out | Inspect LB/ingress and backend readiness |
| SSE events arrive late or batched | Proxy buffering/encoding | Check `proxy_buffering off` and intermediaries |
| Session present yet next calls fail | Session header / backend routing | Check `Mcp-Session-Id` and sticky/session store policy |
| Tools missing on one modern connection | Cool-down or discovery error | Inspect actual error and refresh interval |
| Stale tool list after deploy | TTL / listen / invalidation mechanism | Refresh list per protocol |

With HTTP, separate **connect timeout** from **request timeout**. A server may accept TCP while its app/web routes are still warming up. Likewise, an HTTP 200 on a non-MCP health endpoint does not guarantee tools inside can execute.

## 12. System observability and readiness signals

To pinpoint root causes and incident impact, measure:

| Metric / log | Meaning |
| --- | --- |
| `mcp_connection_attempt_total` | Attempts to contact the server |
| `mcp_connect_duration` | Connect latency, if measurable by transport |
| `mcp_initialize_duration` | Legacy initialization duration |
| `mcp_tool_list_duration` | Tool discovery latency |
| `mcp_tool_call_duration` | Tool execution latency |
| `mcp_request_timeout_total` | MCP timeout count |
| `mcp_unavailable_duration` | Time dependency spent unavailable |
| `mcp_retry_total` | Actual retry count |
| `mcp_fallback_total` | Times the app entered degraded mode |
| `mcp_last_success_at` | Timestamp of most recent success |

These are **suggested metric names to instrument yourself**, not a promise that Spring AI emits metrics with these exact names automatically.

Minimum logs should include: connection name, protocol/transport, MCP method (when applicable), error category, latency, correlation ID, and retry status. Never log raw API keys, tokens, sensitive arguments, or full resource contents. For STDIO, logs must go to stderr rather than stdout.

### 12.1. Readiness must reflect business requirements

- **Application still alive:** liveness may remain `UP`.
- **Order lookup service requiring MCP `orders`:** readiness for that route/feature cannot be `UP` while `orders` is unavailable.
- **General Q&A not requiring MCP `knowledge`:** app can stay ready while advertising degraded mode.

With multiple MCP Servers, do not treat "one server down" as "everything broken." Evaluate availability per feature and per workflow's mandatory dependencies.

## 13. Testing behavior when servers are slow or absent

A solid test suite records **actual observed timings**, not only pass/fail booleans.

| Code | Test condition | Expected behavior |
| --- | --- | --- |
| L1 | Legacy server running before client | Initialization/capabilities and tools succeed |
| L2 | Legacy server fails to start | No infinite hang; startup/init error classified |
| L3 | `initialized: false` | Client not treated as ready before explicit init |
| L4 | STDIO process prints banner to stdout | JSON-RPC error detected instead of raising timeout |
| L5 | Modern server down at app startup | App still builds modern client via supported lazy behavior |
| L6 | Modern server returns `503` during tool resolution | That connection's tools omitted during cool-down |
| L7 | Modern server recovers after cool-down | Next discovery pass picks up tools |
| L8 | Modern server returns `401` or `403` | Caller receives auth error; not masked as normal outage |
| L9 | Modern `url` includes `/mcp` plus `endpoint: /mcp` | Path error detected instead of endless retries |
| L10 | Read-only tool runs slower than `request-timeout` | Request times out within defined budget |
| L11 | Write tool finishes on server but response times out | No duplicate transaction on retry |
| L12 | Two servers, optional server fails | Independent features stay up with warning |
| L13 | Mandatory server unavailable | Route/readiness behaves per mandatory policy |
| L14 | Proxy cuts SSE before tool finishes | Proxy-layer timeout identified accurately |
| L15 | High concurrent load as server restarts | No retry storm; jitter/concurrency limits hold |
| L16 | App shuts down while retries pending | Tasks cancelled per policy; transports/processes cleaned up |
| L17 | Spring AI BOM/MCP SDK upgrade | Properties, protocols, startup, and error mapping verified |

### 13.1. How to rehearse a scenario

1. Run an MCP Server you can start/stop or inject faults into inside a **test environment**—never touch production.
2. Configure the MCP Client with your chosen `request-timeout`; measure init timing, request durations, and connection attempts.
3. Stop the server before booting the client, comparing **legacy** vs. **modern HTTP**.
4. For modern, invoke `ChatClient` to trigger tool resolution and inspect the tool list while the server is down.
5. Restart the server, wait past the cool-down period, send a new request, and confirm tools reappear when available.
6. Simulate `401`, `403`, `404`, `503`, and slow responses; record errors and verify the client does not mis-retry.
7. Test both read-only tools and idempotent write tools; inspect the database after timeouts.
8. Send concurrent requests; observe backoff/jitter/metrics and clean shutdown.

Never judge solely by `ChatClient` returning fluent prose: the model can give a generic answer even when tools are missing. Inspect logs/metrics, actual tool callbacks, and business records to verify whether requests executed.

## 14. Hands-on exercise: two MCP Servers with different availability

**Scenario:** A `support-chat` application uses Spring AI `ChatClient` and MCP Clients to connect to:

- `orders` server (mandatory when users ask for order status).
- `kb` server (optional, provides support documentation).

`orders` sometimes takes 15–25 seconds to boot; `kb` may be down for several minutes during deployments. `support-chat` API requirements: users must never wait forever, must never see fabricated order statuses, and general Q&A must keep working when `kb` fails.

**Tasks:**

1. Choose legacy or modern for each connection based on server capabilities and your Spring AI version; explain why.
2. Write `application.yml` with appropriate `request-timeout` and transports; if using modern, include `modern.call-timeout` and `modern.unreachable-cool-down`.
3. Define **mandatory/optional policies** and state which routes must return unavailable vs. degrade.
4. If using HTTP, configure connect timeout via supported SDK/transport APIs; do not confuse it with `request-timeout`.
5. If using STDIO, verify paths/args, ensure no logs hit stdout, and handle process exit.
6. Wire `ToolCallbackProvider` without freezing modern tool lists at startup.
7. Specify retry/backoff and idempotency rules: bounded retries for reads; never auto-replay writes after timeout.
8. Add metrics/tracing distinguishing connect, initialize, discover, tool call, auth, and proxy failures.
9. Run tests L1–L17 applicable to your transport, recording real timings and data outcomes.
10. Write user-facing guidance for temporary optional-server outages: clearly state unavailability instead of guessing.

**Acceptance criteria:** the app never hangs forever when servers are absent; mandatory dependencies fail fast / report unready properly; optional dependencies degrade safely; server recovery is observable; `401`/`403` errors are not masked as outages; timeouts cause no duplicate business operations.

## 15. Self-check questions

**Q1.** Does `spring.ai.mcp.client.request-timeout` change the TCP connect timeout?  
**Answer:** Not by default. Connect timeout is governed by the transport; modern HTTP provides dedicated connect-timeout customization via SDK APIs.

**Q2.** Does setting `initialized: false` automatically keep retrying until a legacy server comes back online?  
**Answer:** No. It only affects automatic initialization; the application must actively manage initialization, recovery, and readiness.

**Q3.** With modern Streamable HTTP, must the MCP Client send `initialize` when Spring Boot starts?  
**Answer:** No. Modern MCP has no `initialize` handshake; clients are created without contacting the server by default.

**Q4.** Does `modern.unreachable-cool-down` skip `401` errors and retry automatically?  
**Answer:** No. Errors like `401`, `403`, or `404` must surface to the app to fix auth/config; cool-down applies to unreachable servers during tool discovery.

**Q5.** Why should you not call `getToolCallbacks()` once and freeze them for modern `PER_REQUEST`?  
**Answer:** Those callbacks can bind to the first resolution's client/scope and fail to reflect later requests' identities or updated tool catalogs. Pass the provider to `ChatClient` per supported APIs.

**Q6.** Should HTTP 503 and `INSUFFICIENT_STOCK` be retried identically?  
**Answer:** No. HTTP 503 can indicate temporary server unavailability; `INSUFFICIENT_STOCK` is a business condition where retrying the same input normally cannot succeed.

**Q7.** When an order-creation MCP tool times out, can you conclude the order was not created?  
**Answer:** No. The server may already have committed; use idempotency keys and check state before retrying.

**Q8.** If `kb` is temporarily offline while `orders` runs fine, must you shut down all of `support-chat`?  
**Answer:** Not necessarily. Features depending on `kb` can degrade if policy allows, provided limitations are communicated clearly and no data from `kb` is fabricated.

## References and version boundaries

- Spring AI Reference — MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI Reference — MCP Overview: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html
- Spring AI Reference — MCP Client Boot Starter 1.0 line: https://docs.spring.io/spring-ai/reference/1.0/api/mcp/mcp-client-boot-starter-docs.html
- Model Context Protocol — Specification: https://modelcontextprotocol.io/specification/

Use the links above to cross-check configuration per release. `MODERN` examples and `modern.*` properties apply to Spring AI lines supporting MCP 2026-07-28; do not copy them blindly into older projects. Code and properties must be verified against your project's actual **Spring AI BOM, MCP Java SDK, transport, and protocol version** before deployment.

## Key takeaway

Managing an MCP Client takes more than raising a single timeout number. First, identify **legacy vs. modern MCP**, **STDIO vs. HTTP**, and **mandatory vs. optional servers**. `request-timeout` bounds an exchange, connect timeout belongs to the transport, and `modern.call-timeout` and `modern.unreachable-cool-down` serve specific roles in supporting protocol lines. When a server is unready, choose fail-fast/readiness or controlled graceful degradation, apply bounded retry/backoff, never blindly retry side-effecting tools, and test end-to-end through `ChatClient` and real transports. Only advertise capabilities the client has verified; never turn connection errors into fabricated business results.
