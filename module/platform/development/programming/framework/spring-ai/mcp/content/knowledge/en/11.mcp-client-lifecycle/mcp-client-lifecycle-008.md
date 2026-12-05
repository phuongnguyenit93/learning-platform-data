# Customizing clients per connection with customizers

In the **Building an MCP Client and Managing Its Lifecycle** chapter of the **SPRING_AI_MCP** module, we explore how to customize **MCP Clients per individual connection** rather than applying one identical configuration to every server. In a Spring AI architecture, one application might simultaneously connect to a local MCP Server over `stdio` to read documents, a remote MCP Server over Streamable HTTP to query orders, and another internal server to fetch prompt templates. Each server has its own speed, trust level, capabilities, and risks.

A **Customizer** is an extension point for tuning the MCP Client builder specification—such as timeouts or certain client capability settings—by the **connection name** the application is instantiating. It is especially useful when Spring Boot auto-configuration manages multiple MCP Clients. However, **a customizer does not replace transport configuration, authentication systems, authorization checks, or business logic**. Used properly, it keeps the application stable across multiple MCP Servers, governs tool callback behavior in `ChatClient`, and isolates diagnostics by source.

> **Version note:** This lesson presents the common pattern of **Spring AI MCP Client Boot Starter 1.x** with the two extension points `McpSyncClientCustomizer` and `McpAsyncClientCustomizer`. Import packages, builder/spec types, callback signatures, configuration properties, and post-initialization mutability can differ across Spring AI/MCP Java SDK releases. Configuration snippets illustrate design patterns; Java customizer code in the practice sections **must be checked against the exact API of your installed dependencies** before compiling. Do not ship metadata or methods unsupported by your version into production.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **MCP Client**, **transport**, **client builder/spec**, **customizer**, and **`ToolCallbackProvider`**.
2. Explain the client creation lifecycle: read config → create transport → apply customizer → build client → initialize protocol → discover capabilities → use → close.
3. Configure two distinctly named MCP connections using `stdio` and Streamable HTTP without placing secrets in source code.
4. Define per-connection timeout and capability policies via `McpSyncClientCustomizer` or `McpAsyncClientCustomizer` when supported by your version.
5. Distinguish **client-creation-time** configuration from data that varies **per request/user**, especially OAuth/access tokens.
6. Decide when to construct transports/clients manually rather than trying to force everything into a customizer.
7. Integrate clients into `ChatClient` via tool callbacks without accidentally exposing out-of-scope server tools.
8. Test customization ordering, failing servers, timeouts, reconnection, credential rotation, and tool name collisions.
9. Design operations, observability, and security when a single host uses multiple MCP Servers.

## 2. Context: an application with multiple MCP Servers

Suppose a sales operations assistant connects to two sources:

- **`orders-http`**: Remote MCP Server exposing `lookup_order` and `get_order_history` over **Streamable HTTP**. It accesses business systems, may require user/tenant authentication, and incurs network latency.
- **`policy-local`**: Local MCP Server exposing documents and prompt templates over **stdio**. Launched by the application itself, it accesses a packaged policy repository.

The two connections have different requirements. `policy-local` can use a short response deadline and needs no HTTP token. `orders-http` needs network-appropriate timeouts, TLS, permission bounds, and token management. Using one global setting creates two extremes: the local server waits far too long on failure, while the remote server cuts off prematurely on slower business queries.

```mermaid
flowchart LR
    U[User] --> H[Spring AI Host Application]
    H --> CC[ChatClient]
    CC <-->|model API| M[ChatModel]
    H --> A[MCP Client: policy-local]
    H --> B[MCP Client: orders-http]
    A -->|stdio| S1[Docs MCP Server]
    B -->|HTTPS / Streamable HTTP| S2[Orders MCP Server]
    S1 --> R[Resources / Prompts]
    S2 --> T[Tools]
    H -.-> P[Customizer / Policies per connection]
    P -.-> A
    P -.-> B
```

**Two kinds of customization must stay separate:**

- **MCP Client properties:** request timeout, client metadata, and certain callbacks/capabilities advertised or handled by the client, depending on supported APIs.
- **Transport properties:** command and arguments to spawn a `stdio` process; URL, TLS, proxy, HTTP headers, OAuth, connection pool, and sessions for Streamable HTTP.

Not every transport setting can be changed inside `McpSyncClientCustomizer`; many must be set **before** creating the client, at the transport or HTTP client builder level.

## 3. Where in the lifecycle does a customizer run?

The Spring AI MCP Client starter typically reads Spring Boot configuration and builds MCP Client objects from declared connections. A customizer is an **intervention hook into the spec/builder while the client is being constructed**, not an automatic callback loop executed before every `tools/call`.

```mermaid
flowchart TD
    A[Spring Boot reads application.yml and environment] --> B[Identify each connection]
    B --> C[Initialize stdio / HTTP transport]
    C --> D[Initialize MCP Client builder/spec]
    D --> E{Matching customizer?}
    E -- Yes --> F[Apply policy by connection name]
    E -- No --> G[Keep starter / SDK defaults]
    F --> H[Build MCP Client]
    G --> H
    H --> I[Initialize protocol if required by version]
    I --> J[Discover tools, resources, prompts]
    J --> K[Client active: RPC / callbacks]
    K --> L[Disconnect, cleanup, close client]
```

| Stage | Task | Suitable for a customizer? |
|---|---|---|
| Before transport creation | Select URL, command, TLS, credential provider | Mostly in dedicated transport config |
| While building client spec | Set request timeout or supported client-level settings | **Yes** |
| During MCP handshake | Negotiate protocol version and capabilities | Affected by spec/config; outcome must be verified |
| After handshake | `tools/list`, `resources/list`, `prompts/list` | Uses MCP Client; not a customizer's default job |
| Each tool request | User identity, permissions, tracing, dynamic tokens | Handle in request/transport/security layer |
| Reconnect / shutdown | Close session, reinitialize, release processes/connections | Managed by lifecycle manager and SDK; customizer may influence config |

**Core point:** a customizer typically runs **once per created client**. It does not replace token refresh mechanisms, per-user authorization, or refreshing tool catalogs when a server changes.

### 3.1. Architectural lifecycle

```mermaid
sequenceDiagram
    participant Boot as Spring Boot Auto-config
    participant Policy as Client Customizer
    participant SDK as MCP Client
    participant Server as MCP Server
    participant Host as ChatClient Host
    Boot->>Boot: Read connections
    loop Each connection
        Boot->>Policy: customize(connectionName, clientSpec)
        Policy-->>Boot: Adjust timeout/capabilities
        Boot->>SDK: Build client with matching transport
        SDK->>Server: initialize / discovery per version
        Server-->>SDK: Capabilities + metadata
    end
    Host->>SDK: tools/list or tools/call
    SDK->>Server: Request on selected connection
    Server-->>SDK: Result / error
    SDK-->>Host: MCP result
    Boot->>SDK: close() per lifecycle
```

The diagram depicts the general pattern of protocol generations that use `initialize`. If using a newer MCP generation with a different discovery flow, the handshake step is replaced by the corresponding flow. **Never assume every version calls `initialize` identically.**

## 4. Configuring two named connections

### 4.1. Dependencies needed for the host application

The **host** application needs an appropriate MCP Client starter, and if it actually uses `ChatClient`, a starter for a model provider. Illustrative Maven snippet:

```xml
<properties>
    <spring-ai.version>REPLACE_WITH_TESTED_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

This is a **partial POM**, not a complete project file. `spring-ai-starter-mcp-client` does not run an MCP Server. Across Spring AI versions, artifact names and client customization styles may change.

### 4.2. application.yml

Example configuration for two connections in one host using synchronous clients:

```yaml
spring:
  application:
    name: sales-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            policy-local:
              command: java
              args:
                - -jar
                - ${POLICY_MCP_JAR_PATH}
        streamable-http:
          connections:
            orders-http:
              url: ${ORDERS_MCP_URL}
```

In this example:

- `policy-local` and `orders-http` are **application-chosen connection names** for governance and policy matching.
- `POLICY_MCP_JAR_PATH` must point to an actual server JAR on the **host machine/container**.
- `ORDERS_MCP_URL` is the **full Streamable HTTP endpoint**, e.g., `https://orders-mcp.example.internal/mcp`.
- `OPENAI_API_KEY` is the model provider credential, **not an MCP Server token**.
- `AI_CHAT_MODEL` must be a model supporting tool calling if the system expects the model to invoke MCP tools.

If your starter version only supports one transport/configuration style per application context, split configurations or build clients manually via supported APIs. **Do not treat a YAML snippet as proof that every Spring AI release automatically starts both transports simultaneously.** Verify the actual number of initialized clients/connections.

### 4.3. Keep secrets out of config files

Supply values via environment variables or a secret manager:

```text
OPENAI_API_KEY      = <runtime-supplied model secret>
AI_CHAT_MODEL       = <valid model ID>
POLICY_MCP_JAR_PATH = <JAR path on host>
ORDERS_MCP_URL      = https://orders-mcp.example.internal/mcp
ORDERS_MCP_TOKEN    = <MCP token if required by infrastructure>
```

`ORDERS_MCP_TOKEN` is only a **suggested application variable name**; declaring it does not automatically turn it into an `Authorization` header. To use a token, configure HTTP transport/auth per SDK mechanisms with proper refresh. Never embed tokens in URLs, logs, command lines, or prompts.

## 5. Connection identifiers: do not confuse three distinct names

In a multi-server MCP application, at least three distinct names exist:

| Name type | Source | Example | Purpose |
|---|---|---|---|
| **Connection name** | Spring Boot config key or host registry | `orders-http` | Policy selection, logging, transport/client management |
| **Server info name** | Metadata returned by server during handshake/discovery | `commerce-orders-mcp` | Identifying the server at the MCP layer |
| **Tool name** | Definition from `tools/list` | `lookup_order` | Selecting and invoking a specific tool |

**Do not assume they always match.** An `orders-http` connection may receive server info `commerce-orders-mcp`. Two different MCP Servers may both expose a tool named `search`; the host needs a strategy to prevent collisions when merging tool callbacks.

In versions where the customizer interface receives a name parameter, verify **which connection/client name** auto-configuration passes. Never use this name directly as security identity proof; the real server must be verified via TLS, credentials, and connection channel.

### 5.1. Policy mapping by name

For the hands-on scenario, we want:

| Connection | Illustrative request timeout | Usage | Related policies |
|---|---:|---|---|
| `policy-local` | 3 seconds | Local public docs/prompts | Grant only needed file permissions; handle process exit |
| `orders-http` | 15 seconds | Business data lookup tools | HTTPS, OAuth/tokens, tenant and quota checks |
| Other connections | 8 seconds | Only when validly configured | Default limits; never auto-enable sensitive capabilities |

These numbers are **illustrative values**, not thresholds prescribed by Spring AI or MCP. In production, tune using p95/p99 latency, backend processing times, network latency, and total request budgets.

## 6. Separating policy from the customizer

To simplify testing, create a plain Java component responsible for looking up policies by name. The customizer simply fetches that policy and applies it to the spec.

### 6.1. Policy record

```java
package example.client;

import java.time.Duration;

public record McpConnectionPolicy(
    Duration requestTimeout,
    boolean allowSampling,
    boolean allowRoots
) {
    public McpConnectionPolicy {
        if (requestTimeout == null || requestTimeout.isNegative()
                || requestTimeout.isZero()) {
            throw new IllegalArgumentException(
                "requestTimeout must be positive"
            );
        }
    }
}
```

`allowSampling` and `allowRoots` are **application policy flags**, not properties automatically enabled by the SDK. They separate security decisions from spec mutation; register callbacks/capabilities only when the SDK genuinely supports them and policy approves.

### 6.2. Registry by connection name

```java
package example.client;

import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class McpConnectionPolicies {

    public McpConnectionPolicy forConnection(String connectionName) {
        return switch (connectionName) {
            case "policy-local" ->
                new McpConnectionPolicy(
                    Duration.ofSeconds(3), false, false
                );
            case "orders-http" ->
                new McpConnectionPolicy(
                    Duration.ofSeconds(15), false, false
                );
            default ->
                new McpConnectionPolicy(
                    Duration.ofSeconds(8), false, false
                );
        };
    }
}
```

This policy lookup has no dependency on transports or builders, so it is unit-testable. If the application must **only accept an approved allowlist of connections**, replace `default` with an explicit configuration error instead of generating a fallback policy for unknown servers.

### 6.3. Externalizing values out of source code

For projects that vary timeouts per environment, create an **application-owned** namespace:

```yaml
app:
  mcp:
    policies:
      policy-local:
        request-timeout: 3s
      orders-http:
        request-timeout: 15s
```

`app.mcp.policies` is **not a built-in Spring AI property**. It only works if the application defines `@ConfigurationProperties` or custom binding to read the map into `McpConnectionPolicy`. Do not invent a property in YAML and expect the MCP starter to recognize it.

Validate at startup: positive timeouts, no duplicate names, every declared connection has a valid policy, and secret configs come from protected sources.

## 7. McpSyncClientCustomizer: customizing synchronous clients

In Spring AI MCP Client starter releases supporting this extension point, `McpSyncClientCustomizer` lets you apply settings to a **synchronous client spec** before the client is built. Some APIs define the callback as `(name, syncSpec)`; verify exact package names, spec types, and available methods against your actual dependency version.

### 7.1. Example customizer by connection name

```java
package example.client;

import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Import McpSyncClientCustomizer from the Spring AI version package in use.
// Illustrative signature: customize(String connectionName, SyncSpec spec).
@Configuration
public class McpClientCustomization {

    @Bean
    McpSyncClientCustomizer mcpSyncClientCustomizer(
            McpConnectionPolicies policies) {

        return (connectionName, spec) -> {
            McpConnectionPolicy policy =
                policies.forConnection(connectionName);

            spec.requestTimeout(policy.requestTimeout());
        };
    }
}
```

**How to read this example:**

- `@Bean` registers the customizer for **synchronous client** auto-configuration.
- `connectionName` looks up the policy, e.g., `policy-local` or `orders-http`.
- `spec.requestTimeout(...)` illustrates the method supported by the MCP SDK client builder family to configure the **client request timeout**.
- `policy.allowSampling()` and `policy.allowRoots()` are deliberately unused here because **sensitive capabilities stay off by default**. Enable them only via verified APIs when explicitly required.

This snippet deliberately **does not pin the `McpSyncClientCustomizer` import**: its package varies across some Spring AI auto-config versions. When implementing, let your IDE resolve the exact interface from your dependency. If the customizer API uses a different type name or lacks `requestTimeout(...)`, use the builder methods supported by **that exact version**; never invent non-existent methods.

### 7.2. What can a customizer configure?

Depending on the MCP Java SDK generation, the client builder may support settings such as:

- RPC wait duration (`requestTimeout`).
- MCP Client name and version in protocol metadata (`clientInfo`).
- Callbacks for logging, progress, or notifications.
- Client-side capabilities such as roots, sampling, or elicitation when supported and authorized.
- Other custom filters/callbacks on the SDK spec.

**Not every version provides all APIs or allows customizing every setting from Spring Boot auto-config.** Use only methods confirmed by the IDE/compiler for your dependency version.

### 7.3. When `clientInfo` needs customization

If the library supports per-spec `clientInfo`, you may want distinct metadata across two connections for diagnostics:

```java
// Illustrates the idea, not the guaranteed full API across all versions:
if ("orders-http".equals(connectionName)) {
    spec.clientInfo(/* verified client implementation metadata */);
}
```

Client name/version sent to the MCP Server is **descriptive metadata**, not an authentication mechanism. A client claiming `name="trusted-admin"` is never granted admin privileges for that reason.

## 8. McpAsyncClientCustomizer: principles for asynchronous clients

If the application selects `type: ASYNC` in a supporting starter line, the matching mechanism may use `McpAsyncClientCustomizer`. Async client specs have different capabilities and callback types than sync clients; replacing `Sync` with `Async` does not automatically make the rest of the code compatible.

### 8.1. Directional example

```java
package example.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Import McpAsyncClientCustomizer from your actual Spring AI version.
// Sample illustrates the callback concept by connection name.
@Configuration
public class AsyncClientCustomization {

    @Bean
    McpAsyncClientCustomizer mcpAsyncClientCustomizer(
            McpConnectionPolicies policies) {

        return (connectionName, spec) -> {
            McpConnectionPolicy policy =
                policies.forConnection(connectionName);

            spec.requestTimeout(policy.requestTimeout());
        };
    }
}
```

Only create the async bean if the application **genuinely uses async client auto-config** and the dependency supports it. When `spring.ai.mcp.client.type: SYNC`, an async customizer may never run. Conversely, a sync customizer will not affect an async client.

### 8.2. Synchronous vs. asynchronous is not the transport

| Aspect | SYNC | ASYNC |
|---|---|---|
| SDK invocation style | Typically waits for results via blocking API | Typically returns reactive/async types |
| Customizer | `McpSyncClientCustomizer` (if supported) | `McpAsyncClientCustomizer` (if supported) |
| Transport | Can be stdio or HTTP | Can be stdio or HTTP |
| Best suited for | Synchronous business logic, sync `ChatClient` integration | Reactive pipelines with explicit concurrency control |
| Risk | Prolonged blocking, waiting threads | Context loss, complex cancellation and backpressure |

**Never run long blocking logic on the Reactor event loop** just because the client/transport is asynchronous. Conversely, if the MCP Server handler uses blocking JDBC, an async client on the host **does not automatically make the backend faster**.

## 9. What should NOT be put into a client customizer

This section determines safe operability.

### 9.1. HTTP authentication and per-user tokens

An MCP Client may be managed by Spring as a shared bean. If a customizer runs at bean creation time and bakes in user A's token, user B's requests risk executing under the **wrong principal/tenant**.

**Broken design:**

```text
Create singleton MCP Client:
    read access token from first user's request
    store that token inside spec
    reuse client for all users
```

**Right approach:** separate concerns:

1. The client customizer sets stable client-level properties per connection.
2. The HTTP transport or security layer supplies credentials per verified identity/session, as supported by SDK APIs.
3. The MCP Server enforces authorization on every `tools/call`, `resources/read`, or `prompts/get`.
4. If per-user/per-tenant clients must be created, use a lifecycle-managed registry with resource bounds and cleanup; never share sessions unconditionally.
5. Token refresh must work **after the client has been created**, without waiting for an application restart to pick up new credentials.

Do not assume `requestTimeout` or `clientInfo` can solve `Authorization`, TLS, or OAuth. **Transport customization and security customization belong to different layers**.

### 9.2. TLS, proxies, and HTTP headers

These needs belong to the HTTP connection layer:

| Need | Where it should be handled |
|---|---|
| Selecting the MCP Server URL | Connection configuration |
| TLS certificates / truststore / mTLS | HTTP client/transport/security layer |
| Proxies and connection pools | HTTP transport |
| `Authorization` header | Credential provider / secure HTTP interceptor |
| OAuth token rotation | Authentication client / token manager |
| MCP request timeout | Client spec/customizer if supported by SDK |
| TCP/TLS connect timeout | HTTP client/transport |
| Selecting command and args for stdio | Stdio transport configuration |
| Process OS limits and sandboxing | Host and server deployment/operations |

With a custom HTTP client factory, you may need to construct the transport manually and pass it to the MCP client. **Do not try to force a non-existent property or callback** simply because a customizer can tweak a few client options.

### 9.3. Connection names are not security identities

Connection names are easy to confuse with server identity. `orders-http` is only a local label; a malicious endpoint can self-report the same `serverInfo.name` as a real server. Verify endpoints via TLS, credentials, trusted infrastructure, and network access controls.

Never treat tool descriptions received from an external server as a reason to **grant extra permissions by default** to the client, such as filesystem roots or sampling capability.

## 10. Controlled capability customization

Beyond timeouts, a client can **advertise capabilities** or register handlers for certain server-initiated requests. This area requires more caution than adjusting wait times.

### 10.1. Roots

In some MCP versions, the client can provide information about **roots** (resource/directory scopes suggested for the server's attention). This is **not** an automatic OS permission; the MCP Server remains bounded by its process permissions and access architecture.

If the host shares roots with an untrusted server, it may leak internal paths or directory layouts. Apply only when needed and approved by server trust and data policies:

- `policy-local` might be allowed to see a scoped public documentation directory.
- `orders-http` should never receive internal host directory lists just to look up orders.

`roots` support and callback signatures vary by version. Apply only through verified MCP Java SDK APIs and test on the actual transport.

### 10.2. Sampling

**Sampling** lets an MCP Server (when supported by protocol and client) ask the client/host to perform a model-related generation task. Enabling sampling for a server grants an extra interactive privilege that must be governed.

Risks to evaluate:

- The server could issue calls that inflate token costs.
- Sampling requests could exfiltrate sensitive data.
- Server prompts must never bypass host policy boundaries.
- Model choice, quotas, trust levels, and approval workflows must be bounded.

That is why the policy example above sets `allowSampling = false` for both connections. Enable it only when the host implements a safe handler, the SDK supports it, and product requirements explicitly call for it.

### 10.3. Elicitation and reverse-direction requests

Some MCP versions support **elicitation**: the server asks the user for additional information via the client. The host must control confirmation UIs, sensitive inputs, request types, and permissions. Never enable it just because the server claims support.

**General rule:** every client-side capability is power an MCP Server can invoke within the protocol. Enabling one must rely on **the approved scope of each individual connection**, not a convenient global flag.

## 11. Customizers and timeouts: practical design

Setting per-connection timeouts requires accounting for **model latency**, **MCP overhead**, **tool execution time**, and the **overall HTTP request budget** the user is waiting on.

Suppose a single `ChatClient` turn calls the model twice and an MCP tool once:

\[
T_{\mathrm{total}}\approx T_{\mathrm{model1}} + T_{\mathrm{MCP}} + T_{\mathrm{tool}} + T_{\mathrm{model2}} + T_{\mathrm{other}}
\]

Here `T_MCP` is transport/protocol exchange overhead and `T_tool` is server-side business execution time. When measuring in practice, some SDK timeouts already cover tool execution time; do not double-count limits that already nest inside one another.

### 11.1. Illustrative timeout choices

| Connection | Characteristics | Illustrative MCP request timeout |
|---|---|---:|
| `policy-local` | Small docs on host machine | 3 seconds |
| `orders-http` | Order service lookup over internal network | 15 seconds |
| `analytics-http` | Queries that may run slower | 30 seconds, if policy permits |

**Values are illustrative only.** Tune using SLOs, p95/p99 metrics, proxy limits, and backend processing times. Do not raise timeouts to several minutes to hide server bugs, exhausted pools, or deadlocks.

### 11.2. Timeouts do not guarantee cancelling in-flight actions

If the MCP Client times out after sending `tools/call`, the backend may still be running. For **read-only**, idempotent tools, bounded retries may be fine. For tools creating orders, cancelling orders, or processing payments, a timeout **does not prove the action never occurred**.

You must:
- Check business state before retrying.
- Use idempotency keys when supported by the backend.
- Set retry limits and backoff per tool, not merely per connection.
- Return an unverified status if definitive evidence is absent.

A customizer setting `requestTimeout` **does not replace** backend idempotency mechanisms.

## 12. Lifecycle during server failures and reconnection

An MCP Client may be instantiated cleanly yet fail to complete its handshake because the server is down, the transport is wrong, or credentials fail. Or it may connect successfully and later lose its session.

### 12.1. Initialization failures

Scenarios:
- `policy-local` has a bad JAR path or the process lacks execute permissions.
- `orders-http` points to a non-existent endpoint, fails TLS, or the gateway rejects the token.
- Client and server use incompatible versions/transports.
- The server does not advertise capabilities expected by the host.

With Spring Boot auto-config, depending on the version's eager/lazy initialization behavior, **a broken connection may fail application startup** or only surface when used. Do not assume every starter version silently skips unreachable servers. Verify actual behavior in integration tests.

### 12.2. Reconnection

When a `stdio` process dies, the client may have to spawn a new transport/process and reinitialize. With Streamable HTTP, session errors or server restarts may require establishing a new session and rediscovering capabilities. Reconnection is handled by the SDK/lifecycle manager or application code depending on configuration.

**Do not assume** the customizer automatically re-runs or server capabilities stay unchanged after reconnection. If a new client is created, per-connection policies must be reapplied. If only the transport reconnects, inspect SDK behavior to avoid serving stale metadata/tool caches.

### 12.3. Caching tool catalogs

An MCP Client typically discovers tool definitions via `tools/list`. When a server updates its catalog, callbacks cached on the host may go stale. If your version supports catalog-change notifications, use the appropriate refresh mechanism; otherwise, refresh by lifecycle/reconnect or a TTL policy.

Especially when `tools/list` returns `nextCursor`, read every page and never reuse cursors across servers or sessions. A timeout customizer **does not handle** catalog pagination automatically.

### 12.4. Clean shutdown

The application must close MCP Clients, HTTP transports, and child processes when the Spring context stops to prevent connection/process leaks. For manually created per-user/per-tenant clients, maintain explicit ownership and cleanup timing. Never spawn a new client per request without an upper bound.

## 13. Integrating MCP Clients with ChatClient

Customizing connections does not mean every tool from every server belongs in the model's context. `ChatClient` can consume tool callbacks from MCP Client integration, but the host must **select callbacks by business purpose and permissions**.

### 13.1. Integration example

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {

        return builder
            .defaultSystem(
                "Only use authorized tools; "
                + "do not fabricate data if the MCP Server fails."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

This snippet **assumes** `approvedMcpTools` has already been selected by the application from valid clients/connections or via a qualifier. If auto-config creates multiple providers, avoid ambiguous injection. Pulling **all tools** from one shared provider may be inappropriate when users have different privileges.

### 13.2. Tool name collisions

Two MCP Servers may both expose `search`. If the host merges callbacks into one model and distinguishes tools only by name, collisions or wrong-server invocations can happen.

Required policies:

1. Use descriptive tool names such as `lookup_order`, `search_policy`.
2. Apply namespacing/aliasing via mechanisms **genuinely supported** by Spring AI MCP integration.
3. Filter tools based on source connection and user permissions.
4. Never rename a schema on the host while forgetting to keep the adapter mapping `tools/call` back to the original server name.
5. Test two connections with colliding tool names together to catch conflicts at initialization.

A customizer is not inherently responsible for or capable of renaming tools; that belongs to the **tool discovery/adapter** layer.

### 13.3. Resources and prompts use different APIs

A `policy-local` server might expose only resources/prompts and zero tools. Wiring its `ToolCallbackProvider` into `ChatClient` does not automatically load documents or prompts. The host must explicitly invoke:

- `resources/list` / `resources/read` to fetch data.
- `prompts/list` / `prompts/get` to fetch prompt templates.
- `tools/list` / `tools/call` for tools.

Each group may need its own timeouts, caching, and authorization; none of that changes the need for customizers to target the right connection.

## 14. Security when customizing multiple connections

### 14.1. Layered controls

| Layer | Example controls |
|---|---|
| Connection config | URLs/commands restricted to an allowlist; model cannot pick arbitrary endpoints |
| Transport | TLS, certificates, OAuth, proxies, `stdio` sandboxing |
| Client customizer | Per-connection timeouts and client-side capabilities |
| Host | Select tools/resources/prompts by purpose and user permissions |
| MCP Server | Authentication, tool/resource authorization per user/tenant, parameter checks |
| Business logic | Idempotency, transactions, audit, validation |
| Logging | Never emit API keys/tokens, private payloads, or secrets |

A connection name is just a **label**. Never grant higher privileges to an endpoint merely because configuration calls it `trusted-server`. Identity must be verified at the connection/security layer.

### 14.2. Information from an MCP Server is external data

Tool, resource, or prompt descriptions supplied by a server may contain malicious instructions. Adding a new server to config does not automatically make it trusted to:
- Ask the host to enable sampling or roots.
- Exfiltrate private data to a model provider.
- Invoke side-effecting tools without user consent.
- Rewrite `ChatClient`'s system message.

The host must enforce trust boundaries and application policy. **A customizer is not a prompt-injection defense layer**; it only tunes the client spec via available APIs.

### 14.3. Managing secrets per connection

Example:
- `OPENAI_API_KEY` is supplied to the host's model provider.
- `ORDERS_MCP_TOKEN` is supplied for the remote HTTP MCP Server.
- `POLICY_MCP_JAR_PATH` is an executable path—not a secret, but requires integrity controls.
- If a local server needs its own secret, pass only minimal environment variables to the child process.

Never copy a remote token into a `stdio` server's environment if it does not need it. Never embed secrets in `clientInfo` or customizer logs.

## 15. Testing per-connection customizers

### 15.1. Unit-testing policies without an MCP Server

Because `McpConnectionPolicies` is plain Java, you can test it with JUnit without booting the full Spring context:

```java
package example.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class McpConnectionPoliciesTest {

    private final McpConnectionPolicies policies =
        new McpConnectionPolicies();

    @Test
    void localAndRemoteHaveDifferentTimeouts() {
        assertEquals(
            Duration.ofSeconds(3),
            policies.forConnection("policy-local").requestTimeout()
        );
        assertEquals(
            Duration.ofSeconds(15),
            policies.forConnection("orders-http").requestTimeout()
        );
    }

    @Test
    void sensitiveCapabilitiesStayDisabled() {
        var p = policies.forConnection("orders-http");
        assertFalse(p.allowSampling());
        assertFalse(p.allowRoots());
    }
}
```

This unit test proves the **policy mapping** is right, not that the starter actually **invoked the customizer with the expected connection name**.

### 15.2. Auto-configuration integration tests

When running the test application, verify:

1. The expected number of connections/clients exist.
2. The sync customizer is invoked for `policy-local` and `orders-http` in SYNC mode.
3. Each spec receives its distinct timeout per policy.
4. No async customizer bean is misapplied to sync clients.
5. The server receives expected client metadata/capabilities if configured.
6. A non-existent connection or TLS failure surfaces a clear error rather than pulling data from another connection.
7. Clients can run `tools/list` / `resources/list` over the right transport and connection name.
8. When the server updates its tool catalog, the client refreshes per SDK/flow.
9. When the Spring context closes, `stdio` processes and HTTP transports are cleaned up.
10. Config debug logs leak no secrets.

You can run a local **simulated MCP Server** per transport type. Never test retries or network faults against production endpoints.

### 15.3. Practical test matrix

| Code | Scenario | Expected outcome |
|---|---|---|
| C01 | Declare only `policy-local` | Client receives 3-second timeout per policy |
| C02 | Declare only `orders-http` | Client receives 15-second timeout per policy |
| C03 | Both connections present | Exact two policies applied with no cross-talk |
| C04 | Using `type: SYNC` | Only sync customizer applies if auto-config is designed that way |
| C05 | Switch to `type: ASYNC` on supporting version | Corresponding async customizer runs; callback not skipped |
| C06 | Rename connection in YAML | Detects missing policy or applies default per design |
| C07 | HTTP token expired | Auth/transport mechanism handles it; token not leaked |
| C08 | Wrong `stdio` JAR path | Startup/init error surfaced clearly |
| C09 | HTTP endpoint returns `401`/`403` | Auth/permission failure distinguished from timeout |
| C10 | Remote server responds slowly | Per-connection request timeout triggers; host handles error cleanly |
| C11 | Remote MCP Server restarts / loses session | Reinitializes/rediscovers appropriately; no stale cache |
| C12 | Two servers share a tool name | Host detects conflict and applies right mapping |
| C13 | `tools/list` returns `nextCursor` | Client traverses all pages |
| C14 | User A and B share host | No mixed principals, access tokens, or tenants |
| C15 | Side-effecting tool times out | No retry causing duplicate execution |
| C16 | Server requests sampling/roots against policy | Host refuses capabilities outside approved scope |
| C17 | Application shutdown | Processes, sessions, and HTTP clients released |
| C18 | Spring AI/MCP SDK upgrade | Customizer parameters and operational contracts still match |

### 15.4. Real-time observability

Log **non-secret** diagnostics:
- Logical connection name, transport, and system model (if relevant).
- Initialization duration, discovery result, and chosen timeout.
- Invocation counts of `tools/call`, `resources/read`, `prompts/get` per connection.
- p50/p95/p99 latency, timeout rate, reconnect count, and protocol errors.
- Correlation ID linking a user question to model/MCP calls.

Never write tokens, HTTP `Authorization` headers, passwords, private resource contents, or unauthorized user data into logs. A name like `orders-http` is safe to log, whereas connection names embedding sensitive identifiers require masking policies.

## 16. Common design mistakes

### 16.1. Using one timeout for every server

A single global value rarely fits both `stdio` and HTTP. Per-connection customizers establish tailored bounds, though they must still be grounded in measurements and request budgets.

### 16.2. Trying to configure HTTP Authorization via clientInfo

`clientInfo` is descriptive client metadata, not a credential. Passing API keys in metadata or descriptions leaks secrets and **proves no authorization**. Use the security/transport layer.

### 16.3. Assuming config names always equal serverInfo names

They can differ. Before applying a policy, verify **which registry connection name** the customizer receives, instead of comparing against the self-reported remote server name and trusting it.

### 16.4. Enabling sampling/roots for every connection

These capabilities expand how an MCP Server can interact with the host. Enable them only for evaluated connections with controlled handlers.

### 16.5. Applying a sync customizer to an async application

An `McpSyncClientCustomizer` bean may have no effect when running async clients. Verify the active `type` and your version's auto-config conditions.

### 16.6. Scattering customizers with uncontrolled ordering

If two customizers both mutate `requestTimeout`, the winner depends on starter rules and bean ordering. Keep one policy source of truth or use explicit framework-supported ordering and test it—never rely on accidental classpath order.

### 16.7. Assuming a request timeout means the server stopped processing

Not guaranteed. Especially for side-effecting `tools/call` operations, timeouts can happen **after the backend already committed**, requiring idempotency and business-state checks.

### 16.8. Turning the customizer into a per-user policy layer

Customizers normally configure **client connections**, not **user requests**. Whenever principal, token, or tenant varies by user, handle it via security layers, context propagation, or identity-scoped client registries—never store one user's context in a singleton.

## 17. Hands-on exercise: dedicated policies for three MCP Servers

**Scenario:** A Spring AI application uses `ChatClient` for enterprise support. The host must connect to:

1. `policy-local`: `stdio` MCP Server providing public documentation, fast responses.
2. `orders-http`: Streamable HTTP MCP Server for order lookups, requiring per-user/per-tenant authorization.
3. `analytics-http`: Streamable HTTP MCP Server returning aggregated metrics, where queries may run slower.

**Requirements:**

1. Declare clearly named connections with endpoints/executables supplied from environment variables.
2. Create an `McpConnectionPolicies` mapping illustrative timeouts of `3s`, `15s`, and `30s`, keeping sampling/roots disabled for unapproved connections.
3. Write an `McpSyncClientCustomizer` bean for a sync app; if choosing async, use `McpAsyncClientCustomizer` accordingly.
4. Distinguish properties the customizer actually configures on the client spec from properties that belong in HTTP transport or secret managers.
5. Run a local MCP Server and simulated remote servers; confirm each connection receives its expected timeout.
6. Use the MCP Client to discover `tools/list`, `resources/list`, or `prompts/list` based on server capabilities.
7. Supply `ChatClient` with only the user's valid tool callbacks; do not inject documents or prompts into the model without reading and inspecting them first.
8. Simulate an unreachable remote server, bad token, timeout, lost session, tool name collision, and application shutdown.
9. Design safeguards ensuring per-user tokens never leak across requests and retrying side-effecting tools never creates duplicate actions.
10. Save a test report: name → policy mapping, p95 latency, errors, cleanup status, and SDK version-dependent API differences.

**Acceptance criteria:** each client verifiably receives its own policy; protocol/transport settings stay in their proper layers; no secrets appear in source code or logs; the host exposes no unauthorized tools; disconnects are reported honestly; client/process lifecycles clean up properly.

## 18. Pre-deployment checklist

- [ ] Connection names are stable, distinct, and mapped clearly to policies.
- [ ] Spring AI MCP Client starter/BOM matches the MCP Java SDK version.
- [ ] `SYNC` vs. `ASYNC` is decided; matching customizer bean type is registered.
- [ ] Customizer signature and package are verified against the **actual installed version**.
- [ ] Per-connection timeouts and overall user request budgets are defined.
- [ ] Client timeouts are distinguished from transport TCP/TLS/proxy timeouts.
- [ ] User tokens are never stored in singleton clients or `clientInfo`.
- [ ] HTTPS/`stdio` executables and process permissions follow least privilege.
- [ ] Sampling, roots, and elicitation stay disabled outside approved scopes.
- [ ] MCP catalog pagination, reconnection, sessions, and caches are handled properly.
- [ ] Tool callbacks are filtered by connection and permissions; duplicate tool names checked.
- [ ] Errors never fabricate results; bounded retries and idempotency protect side-effecting operations.
- [ ] Shutdown tests verify processes, sessions, and connections are released.
- [ ] Correlation IDs and per-connection metrics are logged without leaking secrets.

## 19. Summary

- **MCP Client customizers** adjust **the client spec at build time**, enabling distinct policies per Spring AI-managed connection.
- `McpSyncClientCustomizer` and `McpAsyncClientCustomizer` are two extension points that must match **the active client type** and starter version.
- An application connection name is a useful policy lookup key; it is **not** the MCP Server's security identity and does not necessarily match `serverInfo.name`.
- **Client-level timeouts/capabilities** differ from **transport-level TLS/OAuth/proxy/`stdio` commands**. Never try to make a customizer handle every layer.
- Customizers generally do not run per request and are unsuitable for holding per-user access tokens or principals.
- When multiple MCP Servers expose tools, the host must manage **permissions, tool names, caching, and errors per connection** before passing callbacks to `ChatClient`.
- Measure p95/p99 latency and test server failures, bad credentials, reconnection, timeouts, and cleanup to prove the customizer delivers reliable operational behavior.

**Self-check question:** In an application with `policy-local` and `orders-http`, you configure customizer timeouts of 3 seconds for `policy-local` and 15 seconds for `orders-http`. Later, two users access `orders-http` and receive cross-tenant data. Should you fix this by adjusting the timeout customizer? **No.** Timeouts only bound wait duration; they do not verify identity. Review per-request authentication/token handling, principal propagation to the backend, authorization checks on the MCP Server, and client/session sharing policies across users.
