# Injecting McpSyncClient or McpAsyncClient via unified configuration

## Context and objectives

In **Spring AI MCP**, an AI application can connect to multiple **MCP Servers** to discover and invoke **tools**, read **resources**, or retrieve **prompts** through a unified contract. On the client side, the MCP Java SDK provides two key APIs: **`McpSyncClient`** (synchronous calls) and **`McpAsyncClient`** (asynchronous calls). With Spring Boot, the most maintainable approach is usually to **let the MCP Client starter create and manage the clients**, then inject them into the application layer rather than having each service manually construct transports, handshakes, and child processes.

The chapter **Building an MCP Client and Managing Its Lifecycle** explains client architecture from initialization to shutdown. This lesson focuses on **injecting `McpSyncClient` or `McpAsyncClient` via unified configuration**, enabling you to switch execution models without hardcoding connection details into business logic.

After this lesson, you will be able to:

1. Distinguish **SYNC/ASYNC APIs** from **STDIO/Streamable HTTP transports**.
2. Configure connections under `spring.ai.mcp.client.*` and select `type` according to the execution model.
3. Inject one or more `McpSyncClient`/`McpAsyncClient` beans, accounting for bean registration differences across versions.
4. Invoke `tools/list`, `tools/call`, inspect schemas, and classify errors.
5. Design initialization, readiness, timeouts, reconnection, and shutdown with clear ownership.
6. Integrate MCP tool callbacks into `ChatClient` while enforcing server-side permissions.
7. Test configuration, transport, lifecycle, concurrency, and tool error scenarios.

> **Version note:** Spring AI, Spring Boot, and the MCP Java SDK evolve independently. Artifacts, properties, `CallToolRequest` constructors, methods, and **how the starter exposes Spring beans** can vary across releases. The examples below illustrate the common `spring.ai.mcp.client.*` configuration family and APIs; before applying them, lock your Spring AI BOM, choose the appropriate starter, and inspect the documentation and bean graph of **that exact version**. In some releases, the starter registers individual client beans; others may expose a single `List<McpSyncClient>` or `List<McpAsyncClient>` bean. Do not assume every injection pattern works identically across all releases.

## 1. Three independent choices: transport, API, and web stack

A common misconception is that "ASYNC equals WebFlux" or "Streamable HTTP is only for `McpAsyncClient`." These are three separate axes of choice:

| Axis | Options | What does it decide? |
| --- | --- | --- |
| **MCP Transport** | STDIO, Streamable HTTP; legacy HTTP+SSE for compatibility | Does JSON-RPC travel over pipes or network connections? |
| **MCP Client API** | `McpSyncClient`, `McpAsyncClient` | Does Java receive results synchronously or via an async/reactive model? |
| **Spring Application** | CLI/batch, WebMVC, WebFlux | How does the application layer receive requests and wait on I/O? |

A **WebMVC** application can call a **Streamable HTTP** server via `McpSyncClient`. A **WebFlux** application can call that same server via `McpAsyncClient`. A batch job with no HTTP server can still use `McpSyncClient` over **STDIO**.

~~~mermaid
flowchart LR
    App["Spring Boot / ChatClient"] --> Type{"MCP Client API"}
    Type --> Sync["McpSyncClient"]
    Type --> Async["McpAsyncClient"]
    Sync --> Transport{"MCP transport"}
    Async --> Transport
    Transport -->|"STDIO"| Process["MCP Server process"]
    Transport -->|"Streamable HTTP"| Http["MCP Server HTTP"]
~~~

**Rule:** `spring.ai.mcp.client.type` selects the client model in starter releases that support this property; `stdio` or `streamable-http` configuration defines the connection channel. Changing `type` does not change URLs or commands, nor does it turn blocking SDKs into non-blocking ones.

## 2. What does the Spring AI MCP Client starter do?

An MCP Client has a longer lifecycle than a single tool call. When a Spring Boot application starts, auto-configuration typically:

1. Binds `spring.ai.mcp.client.*` configuration from YAML, profiles, and environment variables.
2. Reads the connection list and builds the matching transport for each connection.
3. Creates clients of the selected `SYNC` or `ASYNC` type.
4. Performs or orchestrates **`initialize`**, negotiating protocol version and capabilities per the starter's contract.
5. Exposes client instances/collections for Spring Dependency Injection (DI).
6. Manages closing starter-owned transports and clients when the application context stops.

~~~mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Auto as MCP Client auto-configuration
    participant Server as MCP Server
    participant Service as Service receiving injected client
    Boot->>Auto: Read client type + connections
    Auto->>Server: initialize (per starter/version)
    Server-->>Auto: protocolVersion + capabilities
    Auto-->>Boot: Spring beans for MCP Client
    Boot->>Service: Dependency injection
    Service->>Server: tools/list, tools/call
    Server-->>Service: Result or error
    Boot->>Auto: Context shutdown
    Auto->>Server: Clean up owned connections/processes
~~~

**Do not call `initialize()` a second time out of habit** if the Spring AI starter has already initialized the client. Conversely, a client bean present in the context **does not guarantee the server stays alive forever**; HTTP sessions can expire, STDIO processes can exit, and tokens can lose permissions.

| State | What is verified | What is NOT guaranteed |
| --- | --- | --- |
| Client injected successfully | Bean wiring is correct | Transport/server is healthy |
| `initialize` succeeded | Protocol/capabilities negotiated | Every tool is always callable |
| `tools/list` succeeded | Catalog at fetch time | Business operations will succeed |
| `tools/call` returns result | One call was processed | Subsequent calls will not fail |
| Context shutdown | Application is stopping | Side effects were rolled back |

## 3. Dependencies and shared configuration

In the Spring AI MCP Client family, the standard starter is:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
~~~

This is a dependency snippet inside a Maven POM managed by the Spring AI BOM, **not a complete POM**. Some Spring AI branches also provide `spring-ai-starter-mcp-client-webflux` for reactive stack/transport support; choose based on version, transport, and application environment. Do not add both starters without understanding which auto-configurations will be activated.

### 3.1. A single configuration point for shared settings

`application.yml`:

~~~yaml
spring:
  application:
    name: support-assistant
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant-mcp
        version: 1.0.0
        type: SYNC
        request-timeout: 30s
~~~

This is a common illustrative set of properties; confirm their presence and exact semantics in the Spring AI version you use. `name` and `version` are client metadata, **not** the MCP `protocolVersion`.

To use the asynchronous API in another deployment, set:

~~~yaml
spring:
  ai:
    mcp:
      client:
        type: ASYNC
~~~

Declare `type` explicitly rather than relying on an implicit default. In standard starter configurations, `type` is a **shared choice** across the connections managed by that auto-configuration: do not set `type: SYNC` and expect an `McpAsyncClient` as well.

### 3.2. Connection over STDIO

~~~yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            calculator:
              command: java
              args:
                - -jar
                - /opt/mcp/calculator-mcp.jar
~~~

`calculator` is a **logical connection name in configuration**, not a tool name or necessarily a Java bean name. When establishing the connection, the client can launch the JAR as a child process; the path is illustrative and must be replaced with your built JAR.

With STDIO:

- Reserve the server's stdout strictly for protocol messages; send logs and banners to stderr or disable the banner.
- Do not spawn a new process for every tool call.
- Avoid putting secrets in command arguments whenever possible; use environment variables or secret management.
- Manage the child process's working directory, runtime, and OS permissions.
- Ensure shutdown cleans up pipes, threads, and child processes per the supported API/starter.

### 3.3. Connection over Streamable HTTP

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            catalog:
              url: ${MCP_CATALOG_URL}
~~~

`MCP_CATALOG_URL` is an environment variable supplied at runtime (such as the server's actual HTTPS endpoint). Some starter versions accept a base URL, while others expect a full endpoint or provide a separate path property; check the documentation. **Do not treat a Spring Boot homepage URL as an MCP endpoint**.

In production, use TLS, auth headers via starter-supported mechanisms, timeouts, connection pools, and session controls. Never embed bearer tokens in URIs. If using an older SDK supporting HTTP+SSE, do not blindly rename the config key to `streamable-http` if that transport is not present.

### 3.4. Separating client type selection from connection configuration

One profile-based organization:

~~~text
application.yml              -> name, version, timeout, connections
application-mcp-sync.yml     -> spring.ai.mcp.client.type: SYNC
application-mcp-async.yml    -> spring.ai.mcp.client.type: ASYNC
~~~

This is a **recommended configuration split**, not a list of files you must create for this lesson. Activate one profile matching your stack, such as `spring.profiles.active=mcp-sync`. Do not activate both profiles with conflicting values for the same property and assume Spring creates both client types side by side.

## 4. Injecting `McpSyncClient` via Dependency Injection

When `type: SYNC` is selected and the Spring AI starter exposes sync client beans, a service can inject the list:

~~~java
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class SyncMcpToolService {

    private final List<McpSyncClient> clients;

    public SyncMcpToolService(List<McpSyncClient> clients) {
        this.clients = List.copyOf(clients);
    }

    public McpSchema.ListToolsResult listTools() {
        return requireOneClient().listTools();
    }

    public McpSchema.CallToolResult calculateBoxes(
            int itemCount, int itemsPerBox) {
        var request = new McpSchema.CallToolRequest(
                "calculate_boxes",
                Map.of("itemCount", itemCount,
                       "itemsPerBox", itemsPerBox));
        return requireOneClient().callTool(request);
    }

    private McpSyncClient requireOneClient() {
        if (clients.size() != 1) {
            throw new IllegalStateException(
                "This demo requires exactly one MCP client");
        }
        return clients.get(0);
    }
}
~~~

The imports, `listTools()`, `callTool()` signatures, and `McpSchema.CallToolRequest` constructor illustrate common MCP Java SDK APIs. **Other SDK versions may use builders or different result types**; verify against your actual dependencies. The example also assumes individual `McpSyncClient` beans are exposed by type for list injection.

**Wiring note:** If your Spring AI starter exposes a **single bean of type `List<McpSyncClient>`** rather than individual `McpSyncClient` beans, match the exact bean type/injection contract documented for your release. Spring constructor injection of `List<McpSyncClient>` is not guaranteed to behave identically across both registration styles. Without matching beans, Spring may fail at startup before `requireOneClient()` is ever reached.

### 4.1. Can a single client be injected directly?

~~~java
public OrderGateway(McpSyncClient client) {
    this.client = client;
}
~~~

Only use this pattern when the ApplicationContext contains **exactly one `McpSyncClient` bean** or one clearly designated via `@Qualifier`/`@Primary`. If multiple client beans of the same type exist, Spring may throw `NoUniqueBeanDefinitionException`. Do not assume the YAML key `calculator` is automatically the bean name for `@Qualifier("calculator")` unless the starter guarantees it.

### 4.2. Why should you not create a client per HTTP request?

An anti-pattern:

~~~text
Per request:
    spawn MCP Server process
    -> create transport
    -> initialize
    -> tools/call
    -> close
~~~

This multiplies processes/connections, handshake overhead, and leak risks. With auto-configured clients, let Spring manage instances and lifecycle at the application scope; services simply receive the dependency and invoke it within sensible concurrency bounds.

## 5. Injecting `McpAsyncClient` in an asynchronous pipeline

When `type: ASYNC` is selected, services can inject `McpAsyncClient`. SDK versions built on Reactor typically return `Mono` for single-result calls:

~~~java
import io.modelcontextprotocol.client.McpAsyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class AsyncMcpToolService {

    private final List<McpAsyncClient> clients;

    public AsyncMcpToolService(List<McpAsyncClient> clients) {
        this.clients = List.copyOf(clients);
    }

    public Mono<McpSchema.ListToolsResult> listTools() {
        return Mono.defer(() -> requireOneClient().listTools())
                .timeout(Duration.ofSeconds(15));
    }

    public Mono<McpSchema.CallToolResult> calculateBoxes(
            int itemCount, int itemsPerBox) {
        var request = new McpSchema.CallToolRequest(
                "calculate_boxes",
                Map.of("itemCount", itemCount,
                       "itemsPerBox", itemsPerBox));

        return Mono.defer(() -> requireOneClient().callTool(request))
                .timeout(Duration.ofSeconds(30));
    }

    private McpAsyncClient requireOneClient() {
        if (clients.size() != 1) {
            throw new IllegalStateException(
                "This demo requires exactly one MCP Async client");
        }
        return clients.get(0);
    }
}
~~~

**Assumptions:** your project's MCP Java SDK returns `Mono<McpSchema.ListToolsResult>` and `Mono<McpSchema.CallToolResult>`, and the starter exposes async clients for injection. `timeout()` is an application-layer deadline alongside `request-timeout`/transport timeouts. Design deadlines so they do not conflict and accurately surface status.

### 5.1. Avoid `block()` on the WebFlux event loop

~~~java
// Anti-pattern if running on the WebFlux event loop:
// McpSchema.CallToolResult result = asyncClient.callTool(request).block();
~~~

`block()` turns an async pipeline into a synchronous wait, which can stall the event loop or be rejected by Reactor on non-blocking threads. If most of your codebase is imperative and already uses blocking JDBC/SDKs, the **SYNC client** may be simpler and easier to operate. If you have chosen WebFlux/reactive end-to-end, keep publishers reactive throughout and avoid unnecessary manual subscriptions.

### 5.2. Do not confuse concurrency with unlimited capacity

`Mono` does not increase server quotas, database pools, or downstream limits. When multiple MCP calls execute concurrently, enforce bulkheads/concurrency limits, timeouts, rate limiting, and retry strategies tailored to business semantics. `McpAsyncClient` does not speed up CPU-bound tools, and cancellation does not prove server-side side effects were rolled back.

## 6. Selecting beans by `spring.ai.mcp.client.type`

In a codebase containing both SYNC and ASYNC adapters, you can use Spring Boot conditions to instantiate only the matching adapter:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.McpAsyncClient;
import java.util.List;

@Configuration
class McpAdapterConfiguration {

    @Bean
    @ConditionalOnProperty(
            prefix = "spring.ai.mcp.client",
            name = "type",
            havingValue = "SYNC")
    SyncOrderAdapter syncAdapter(List<McpSyncClient> clients) {
        return new SyncOrderAdapter(clients);
    }

    @Bean
    @ConditionalOnProperty(
            prefix = "spring.ai.mcp.client",
            name = "type",
            havingValue = "ASYNC")
    AsyncOrderAdapter asyncAdapter(List<McpAsyncClient> clients) {
        return new AsyncOrderAdapter(clients);
    }
}
~~~

`SyncOrderAdapter` and `AsyncOrderAdapter` are **project-implemented classes**; the snippet illustrates conditional bean selection rather than a compile-ready example with complete class definitions. With an explicit `type` setting, each deployment only needs the matching adapter; do not require a service to inject a sync adapter in an app running only the async profile.

### 6.1. Define a clear application boundary

To keep the entire business layer from coupling directly to the MCP SDK:

~~~mermaid
flowchart TD
    Workflow["Business workflow"] --> UseCase["OrderLookup use case"]
    UseCase --> Port["Application port"]
    Port --> SyncAdapter["SyncOrderAdapter"]
    Port --> AsyncAdapter["AsyncOrderAdapter"]
    SyncAdapter --> SyncClient["McpSyncClient"]
    AsyncAdapter --> AsyncClient["McpAsyncClient"]
    Config["spring.ai.mcp.client.type"] --> SyncClient
    Config --> AsyncClient
~~~

A synchronous interface and an asynchronous interface may need **two different return signatures**; do not return `Object` or force `Mono.block()` just to pretend they are identical. The orchestration layer should choose the primary execution model or define explicit boundary adapters.

### 6.2. If both SYNC and ASYNC are needed simultaneously

Auto-configuration's `type` may apply globally. If a system genuinely needs both models, options include:

- Choosing one primary MCP execution model and converting cleanly at the boundary.
- Running two applications or two application contexts with separate configurations.
- Instantiating client factories directly via the SDK for the specialized branch; in that case, the application **owns** initialize, transport, and close, and must avoid double registration with the starter.

Do not assume writing two YAML blocks with different `type` values will make the starter create both client types in a single context.

## 7. Multiple connections: never route by list index

When configuration defines `calculator` and `catalog`, `clients.get(0)` is not a safe routing policy. Bean ordering must never be treated as a business identifier key.

~~~yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            calculator:
              command: java
              args: ["-jar", "/opt/mcp/calculator-mcp.jar"]
        streamable-http:
          connections:
            catalog:
              url: ${MCP_CATALOG_URL}
~~~

**Connection key**, **`serverInfo.name`**, and **Spring bean name** are three values that can differ. A server can self-report any metadata name; it is not guaranteed to match the YAML key or serve as trustworthy identity proof.

To route safely:

1. Use the starter's or client factory's authoritative connection registry/mapping as supported by your version.
2. Tie the mapping to the application's logical ID and configured server identity/endpoint.
3. Verify capabilities and tool names before invoking; never fall back to a different server if a sensitive tool is missing.
4. When multiple servers share tool names like `search`, use naming/namespacing or filter catalogs by use case.
5. Key tool metadata caches by **server identity + tool name**; avoid mixing results across sources.

If the SDK/starter only exposes a list of clients with no stable connection ID mapping, **do not use list indexing in production**. Build an explicit registry or adjust the architecture so connection identity is guaranteed.

## 8. Lifecycle: initialize, readiness, reconnection, and shutdown

### 8.1. Initialize is a protocol step

When an MCP Client connects, both sides negotiate `protocolVersion` and `capabilities`. Illustrative request:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-assistant-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

`2025-06-18` is an example, not a mandatory value in Spring AI. The client must use the actually negotiated version; an older SDK and newer server can still interoperate if they share a common feature set. After the initialize response, the client sends `notifications/initialized` per lifecycle rules. Let the starter orchestrate this if the starter is the owner.

### 8.2. Readiness and fail-fast

If an MCP Server is a required dependency, readiness should reflect connectivity and a lightweight check with a timeout. If the server only provides supplemental features, you can serve in degraded mode with clear messaging. **An injected bean is not a readiness check**.

Avoid calling `tools/list()` with network I/O inside every constructor or `@PostConstruct` without a timeout: a slow server could hang the entire application while building the bean graph. You can use a health indicator or post-startup check, ensuring the starter has already finished initializing.

### 8.3. Reconnection and stale state

A lost HTTP session or crashed STDIO child process does not mean every client version automatically reconnects seamlessly. When establishing a new session:

- Re-run the lifecycle per the SDK; do not reuse an old session ID.
- Refresh tool/resource/prompt catalogs as needed.
- Distinguish an offline server from a non-existent tool name.
- Use backoff/jitter and a retry cap; avoid reconnect storms.
- For write tools, verify the outcome before retrying.

### 8.4. Who closes the client?

**Ownership principle:** the component that creates and owns a resource is responsible for closing it.

| How the client is created | Lifecycle owner | How to handle |
| --- | --- | --- |
| Created by MCP Client starter | Spring container/starter | Inject and let the starter clean up per contract |
| App invokes MCP client factory manually | Factory/application | Initialize and close/dispose explicitly via version API |
| Client shared across Spring services | Shared owner | Do not close after a single tool call |
| STDIO transport spawns child process | Transport/client owner | Close pipes/process on shutdown |

**Do not close an auto-configured client inside a `finally` block of each business call.** Nor should you assume the SDK always has `closeGracefully()` or the same shutdown method name across every version; verify against your chosen API.

## 9. Timeouts and retries in MCP calls

| Error category | Example | Strategy |
| --- | --- | --- |
| Transport startup | `java` command not found; bad URL | Report config/runtime error; do not retry forever |
| Handshake | Incompatible protocol/capabilities | Check versions and SDK |
| Tool input | Missing or mistyped `arguments` | Validate; do not retry with the same input |
| JSON-RPC error | Method `tools/list` unsupported | Classify as protocol error, not a tool business error |
| Tool error | `tools/call` returns `isError: true` | Read result; do not equate with transport exception |
| Permission | Invalid scope/tenant | Reject; never escalate privileges automatically |
| Timeout/EOF | Slow server or dropped connection | Evaluate side effects before retrying |
| Rate limit | 429, full queue, downstream quota | Backoff/bulkhead and limit concurrency |

### 9.1. Layered timeouts

Illustrative deadlines:

~~~text
Overall UI/API deadline:       40s
Application MCP operation:     30s
MCP transport/request timeout: 25s
~~~

Do not use these numbers as universal defaults. Set deadlines based on SLOs, p95/p99 latency, cancellation support, and business semantics. If the client times out, a write tool on the server may already have completed with its response lost in transit.

### 9.2. Retries by tool semantics

**Read-only:** bounded retries after transient errors may be acceptable if allowed by policy.

**Create/update:** only safe to retry with a durable idempotency key, status checks, and conflict rules.

**Refund/payment/email:** never retry blindly when the outcome is uncertain; require reconciliation and audit.

**Invalid argument/forbidden:** do not retry with the same input.

With `McpAsyncClient`, attaching a global `retryWhen` to all tool calls is an anti-pattern when side effects exist. Policies must be per operation, not driven by the fact that the API returns a `Mono`.

### 9.3. Limiting concurrency

Reactive streams do not mean unlimited downstream capacity. Bound in-flight calls, connection pools, queue lengths, and token/model budgets; monitor active requests, timeouts, latency, and saturation. Cancelling a `Mono` does not guarantee the server rolls back work already performed.

## 10. Security when using shared MCP clients

DI provides a dependency, **not automatic authorization to access data**. A Spring service injected with `McpSyncClient` does not mean every user may invoke every tool over that connection.

Two boundaries to protect:

1. **App → MCP Server:** the connection carries a service identity or end-user token depending on the transport.
2. **User → App:** the end user has specific scopes, roles, tenants, and per-resource permissions.

If a shared client connects using a service account, the app/server must still enforce trusted identity and per-request authorization. Never trust `tenantId`/`actorId` parameters injected into `tools/call` by the model.

For HTTP, configure auth headers/TLS via the SDK and a secret manager; never put bearer tokens in URLs. For STDIO, inspect the child process's OS permissions, filesystem access, working directory, and environment. For async/reactive pipelines, ensure security context is not lost across schedulers/dispatchers.

**Never cache private results solely by tool name or resource URI.** In multi-tenant systems, caches must isolate by server, actor/tenant, and permissions whenever content is sensitive.

## 11. MCP Client and ChatClient are not the same object

In Spring AI, there are two ways to use an MCP Client:

- **Direct API:** business workflows explicitly call `listTools()`, `callTool()`, read resources, or fetch prompts for a defined purpose.
- **Tool callback bridge:** the MCP Client exposes tool definitions/callbacks to `ChatClient` so the model can select tools and the application executes calls under framework controls.

~~~mermaid
sequenceDiagram
    participant User as User
    participant Chat as ChatClient
    participant Model as LLM
    participant Bridge as MCP ToolCallbackProvider
    participant MCP as MCP Client
    participant Server as MCP Server
    User->>Chat: "Calculate boxes needed for 23 items"
    Chat->>Model: Prompt + tool definitions
    Model-->>Chat: call calculate_boxes
    Chat->>Bridge: Invoke callback
    Bridge->>MCP: tools/call
    MCP->>Server: JSON-RPC request
    Server-->>MCP: CallToolResult
    MCP-->>Bridge: Tool content
    Bridge-->>Chat: Tool response
    Chat->>Model: Tool result
    Model-->>User: Answer
~~~

A common Spring AI configuration when the MCP Client starter exposes a `ToolCallbackProvider`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {
    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpCallbacks) {
        return builder
                .defaultToolCallbacks(mcpCallbacks)
                .build();
    }
}
~~~

This example assumes **one callback provider belonging to the MCP Client**. If the ApplicationContext contains multiple providers or server-side tool providers, use qualifiers, aggregation, or adapters matching the actual API. **`ToolCallbackProvider` does not automatically feed every MCP resource or prompt into the model.** Those capability types may need to be read and mapped separately by the application.

With `McpAsyncClient`, verify whether the callback bridge/version supports async execution; do not insert `block()` on the WebFlux event loop to force compatibility.

## 12. Observing and diagnosing lifecycle behavior

A system with multiple MCP connections needs logs/metrics clear enough to distinguish:

- Verified connection ID/endpoint, transport, and `SYNC`/`ASYNC`.
- `protocolVersion` and server capabilities during initialize.
- MCP methods: `tools/list`, `tools/call`, `resources/read`, or `prompts/get`.
- Tool name and outcome, without logging raw payloads containing PII.
- Correlation ID, call duration, p50/p95/p99, in-flight calls, queues, and errors.
- Reconnect counts, timeouts, expired sessions, and client shutdowns.
- Separate classification of transport, JSON-RPC, binding, permission, and business errors.

A `tools/call` can return **JSON-RPC success with `isError: true` in the tool result**. Therefore, "HTTP 200" or "method did not throw an exception" does not mean the business operation succeeded.

### 12.1. Common injection troubleshooting table

| Symptom | First hypothesis | How to resolve |
| --- | --- | --- |
| Missing `McpSyncClient` bean | `type: ASYNC` / starter did not create bean / missing connections | Check `type`, auto-config, and bean contract |
| Missing `McpAsyncClient` bean | `type: SYNC` or missing transport implementation | Select compatible `type` and starter |
| `NoUniqueBeanDefinitionException` | Injecting single client when multiple beans exist | Use collection/qualifier/proper registry |
| Empty `List<McpSyncClient>` | No connections configured or beans exposed differently | Inspect property binding and context |
| `java`/JAR not found | Wrong STDIO command or working directory | Verify Java runtime and file path |
| STDIO parse error | Server prints logs/banner to stdout | Redirect logs to stderr |
| Connection refused | Wrong HTTP endpoint or server not running | Verify actual MCP URL |
| Initialize error | Incompatible protocol or transport | Check SDK and `protocolVersion` |
| Empty `tools/list` | Server registered no tools or filtered out | Inspect server/tool provider |
| Tool routed to wrong server | Using `clients.get(0)` arbitrarily | Route by server/connection ID |
| Slow WebFlux | Blocking SDK call on event loop | Use async pipeline or isolate blocking work |
| `Mono` never executes | Not subscribed/composed properly | Return publisher to reactive boundary |
| Tool executed twice | Retried after timeout | Implement idempotency and business-state checks |
| ChatClient sees no tools | Missing/wrong provider bridge | Inspect provider and model tool calling |
| Child process leak | Manually created client unclosed or wrong ownership | Manage lifecycle by owner |

**Diagnostic order:** property binding → Spring bean registration → transport → initialize → catalog → tool execution → model selection → shutdown.

## 13. Required test matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| C01 | `type: SYNC` with ready server | Sync client injects; `tools/list` returns catalog |
| C02 | `type: ASYNC` with same server | Async client injects; returns `Mono` results |
| C03 | `type: ASYNC` while service injects only sync client | Clear startup failure or adapter excluded conditionally |
| C04 | Two servers sharing same tool name | Never routed by index; uses exact server identity |
| C05 | STDIO server logs to stdout | Protocol error detected; fixed via stderr |
| C06 | Wrong HTTP endpoint | Clear connection error; never fakes tool results |
| C07 | Mismatched MCP version | Handshake error classified |
| C08 | Tool called with invalid arguments | Input/binding error; dangerous logic not executed |
| C09 | Tool returns `isError: true` | Not counted as business success |
| C10 | Server disconnects mid-call | Bounded timeout/degraded/reconnect behavior |
| C11 | Spring context stops | Clients and child processes closed by owner |
| C12 | Many concurrent async calls | Concurrency limit enforced; downstream not exhausted |
| C13 | Actor A reads tenant B's data | Server denies request; no data leakage |
| C14 | Token expires after initialize | Auth failure handled on subsequent call |
| C15 | ChatClient wired with MCP callbacks | Model calls right tool; errors reported honestly |
| C16 | Switching `SYNC` to `ASYNC` | Only the matching adapter type activates |
| C17 | Upgrading Spring AI/MCP SDK | Re-verify bean registration and RPC contracts |

### 13.1. Integration test for bean wiring

A test can verify that an app configured for SYNC actually receives clients matching the expected contract:

~~~java
import io.modelcontextprotocol.client.McpSyncClient;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = "spring.ai.mcp.client.type=SYNC")
class McpSyncClientWiringTest {

    @Autowired(required = false)
    List<McpSyncClient> clients;

    @Test
    void syncClientsAreConfigured() {
        assertNotNull(clients, "MCP sync client dependency not found");
        assertFalse(clients.isEmpty(), "No MCP connections configured");
    }
}
~~~

This test is only valid when the test profile has a **real simulated/fixture MCP Server** and the starter exposes clients as shown. If starter startup initializes connections, the test server must be available; **never run tests against production servers** or tools with side effects. If your release exposes a `List<McpSyncClient>` bean differently, adapt the test accordingly.

### 13.2. Using Inspector to isolate issues

MCP Inspector can test a server independently (`initialize` → `tools/list` → `tools/call`). If Inspector succeeds while the Spring AI app fails, focus on **client config, bean wiring, transport, or authentication**. If both fail, inspect the server/protocol first. Inspector does not replace testing Spring DI or shutdown inside the real application.

## 14. Hands-on exercise: one server, two injection styles

**Scenario:** An MCP Server `calculator` provides `calculate_boxes(itemCount, itemsPerBox)`. The `support-assistant` application will run both SYNC and ASYNC variants via shared configuration, then integrate with `ChatClient`.

### Step 1. Prepare the shared connection

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant-mcp
        version: 1.0.0
        request-timeout: 30s
        stdio:
          connections:
            calculator:
              command: java
              args: ["-jar", "/opt/mcp/calculator-mcp.jar"]
~~~

Replace the JAR path with your built demo JAR. For HTTP, you can replace `stdio.connections` with `streamable-http.connections` per your starter without changing tool business logic.

### Step 2. Run SYNC

Select `spring.ai.mcp.client.type: SYNC`. Inject clients as exposed by your starter, verify `initialize` and `tools/list`, and call `calculate_boxes(23,10)`. Expected business result is **3 boxes**. Measure completion time and verify no new process spawns per call.

### Step 3. Run ASYNC

Select `spring.ai.mcp.client.type: ASYNC`. Inject `McpAsyncClient`, compose `Mono<CallToolResult>` in a pipeline, and verify the result is also **3 boxes**. Do not call `block()` on the event loop; test 10–50 concurrent calls in a test environment and monitor concurrency/timeouts.

### Step 4. Test errors and lifecycle

1. Intentionally inject the wrong client type when switching profiles: the app should surface the dependency mismatch clearly.
2. Misconfigure the JAR command/path: observe the startup failure.
3. Stop the server mid-call: observe timeouts and uncertain state handling.
4. Send invalid arguments: distinguish schema/binding errors from transport failures.
5. Test reconnection and shutdown: verify no leaked child processes or threads.
6. If multiple servers exist, add explicit connection ID mapping and verify tools are never routed to the wrong server.
7. For write tools, verify idempotency before allowing retries after timeouts.

### Step 5. Connect ChatClient

Attach the appropriate MCP client tool callback provider to `ChatClient`, and ask "For 23 items, max 10 items per box, how many boxes are needed?". Verify the model selects `calculate_boxes`, invokes the right server, and answers 3 boxes. When the server is down, the application must report a controlled error, **never fabricating that the tool succeeded**.

### Step 6. Report results

| Criterion | SYNC | ASYNC |
| --- | --- | --- |
| Dependency type | `McpSyncClient` | `McpAsyncClient` |
| Execution model | Imperative | Reactive/async |
| Shared connection/transport | Record result | Record result |
| Handshake and capabilities | Record result | Record result |
| `tools/list` | Record result | Record result |
| `tools/call`(23,10) | 3 boxes | 3 boxes |
| Timeout/error behavior | Evaluate | Evaluate |
| Cleanup on shutdown | Verify | Verify |
| p95 latency under target load | Measure actual | Measure actual |

**Completion criteria:** Clients are injected by Spring via unified `type` and connections config; both SYNC and ASYNC invoke the server; no client is created per request; errors and shutdown follow clear ownership; routing targets the right server; `ChatClient` uses tool callbacks under proper controls.

## 15. Key takeaways

- **`McpSyncClient` and `McpAsyncClient` are two client APIs**, not two transports.
- `spring.ai.mcp.client.type` selects SYNC/ASYNC in supporting Spring AI releases; `stdio` and `streamable-http` define server connections.
- **Inject according to your actual starter's bean contract**, rather than assuming a single `McpSyncClient` or `List<McpSyncClient>` is always registered identically across versions.
- Do not manually create, initialize, and close a client on every call; **ownership and lifecycle** belong to the starter or factory that created it.
- **Having an injected bean does not mean the server is ready**: you still need handshake, capabilities, catalog checks, and error handling.
- With multiple connections, **never use `clients.get(0)` in production**; route by trustworthy identifiers.
- Avoid `McpSyncClient`/`block()` on the WebFlux event loop; with async, always bound concurrency, timeouts, and retries.
- The callback bridge lets `ChatClient` call tools, but **does not grant permissions automatically** or inject all resources/prompts.
- Test the entire chain: **config → bean wiring → initialize → list/call → ChatClient → shutdown**, including failure cases.

**Version-specific references:** Spring AI MCP Client Boot Starter — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; MCP Specification — https://modelcontextprotocol.io/specification. Check your exact Spring AI, MCP Java SDK, and starter versions before directly applying illustrative property names or APIs.
