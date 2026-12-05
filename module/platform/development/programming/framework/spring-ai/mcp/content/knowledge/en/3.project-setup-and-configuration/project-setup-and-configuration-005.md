# Organizing `spring.ai.mcp.server` and `spring.ai.mcp.client` Configuration

## 1. Purpose and Context

When integrating the **Model Context Protocol (MCP)** with Spring AI, an application can **expose tools, resources, and prompts** to other systems or **connect to an MCP Server** to bring those capabilities into `ChatClient`. Those two responsibilities correspond to the two configuration branches **`spring.ai.mcp.server.*`** and **`spring.ai.mcp.client.*`** in Spring Boot.

This lesson belongs to the **Project Setup and Configuration** chapter of the **SPRING_AI_MCP** module. After this lesson, you will be able to:

1. Explain the role and scope of both MCP configuration branches.
2. Choose the right starter, `SYNC`/`ASYNC` mode, and **STDIO** or **Streamable HTTP** transport.
3. Configure a server exposing tools/resources/prompts and a client connecting to multiple servers.
4. Use profiles, environment variables, and secrets outside source control.
5. Attach MCP tools to `ChatClient`, enforce per-request authorization, and debug handshake, discovery, and tool calling issues.

> **Version constraint:** Spring AI MCP starter names and property names change across release branches, especially as MCP shifted from HTTP+SSE to Streamable HTTP. The examples below illustrate the configuration style of the `spring-ai-starter-mcp-*` starter family. Verify the Spring AI BOM, Spring Boot version, MCP Java SDK, and documentation for your **actual release** before running. Version-dependent parts are noted explicitly; do not treat illustrative examples as a guarantee across all Spring AI releases.

## 1. Two Roles and Configuration Boundaries

An **MCP Server** provides an endpoint or STDIO process; it declares its identity, transport, and capability to serve `tools/list`, `tools/call`, `resources/list`, `prompts/list`, and so on depending on implemented features. An **MCP Client** connects, initializes a session, discovers capabilities, and feeds tools into the AI application. **ChatClient** belongs to the model-interaction layer, not an MCP transport.

~~~mermaid
flowchart LR
    U["User"] --> A["support-assistant\nChatClient"]
    A --> C["MCP Client\nspring.ai.mcp.client"]
    C <-->|"MCP over HTTP"| S["orders-service\nspring.ai.mcp.server"]
    S --> T["get_order_status"]
    T --> P["Policy and business logic"]
    P --> D[("Orders DB")]
~~~

Running example throughout: the **`orders-service`** process (illustrative port 8090) exposes a tool to read order status; **`support-assistant`** (illustrative port 8080) calls that tool over MCP to answer questions.

| Component | Primary Configuration Keys | Responsibility |
| --- | --- | --- |
| `orders-service` | `spring.ai.mcp.server.*` | Expose the server, register tools, and enforce execution permissions |
| `support-assistant` | `spring.ai.mcp.client.*` | Declare connections and fetch tools from MCP Servers |
| Assistant's ChatClient | Model config + tool callbacks | Let the model pick tools and synthesize answers |
| Optional registry/discovery | System-specific contract | Provide endpoints and server metadata for the client to select |

Both property groups can coexist in one application, though combining roles should only be done when necessary. Separating the two processes makes permission paths and transport failures clearer to observe.

## 2. Choosing Role-Appropriate Dependencies

In the recent Spring AI starter ecosystem, common mappings are:

| Need | Typical Artifact | When Used |
| --- | --- | --- |
| STDIO MCP Server | `spring-ai-starter-mcp-server` | Local process communicating over stdin/stdout |
| HTTP/Spring MVC MCP Server | `spring-ai-starter-mcp-server-webmvc` | Web service on the Servlet stack |
| HTTP/WebFlux MCP Server | `spring-ai-starter-mcp-server-webflux` | Web service on the Reactive stack |
| MCP Client | `spring-ai-starter-mcp-client` | Spring Boot application consuming MCP |
| WebFlux MCP Client | `spring-ai-starter-mcp-client-webflux` | When the runtime stack requires WebFlux |
| Language model | e.g. `spring-ai-starter-model-openai` | Only for applications calling a model/`ChatClient` |

In `pom.xml`, import the Spring AI BOM to keep Spring AI modules consistent:

~~~xml
<properties>
    <!-- Replace with a version confirmed compatible with Spring Boot. -->
    <spring-ai.version>CHOSEN_VERSION</spring-ai.version>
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
~~~

`CHOSEN_VERSION` is a placeholder to replace with a valid release, not a real version name. Pick a version based on documentation matching your current Spring Boot version.

Dependency for `orders-service` using Spring MVC:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

Dependencies for `support-assistant` including MCP Client and model provider:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

An MCP Server that only exposes tools typically does not need a model API key. Likewise, an MCP Client does not necessarily need `ChatClient` if it only calls MCP directly. Add a model starter only when the application needs LLM interaction.

## 3. Organizing `spring.ai.mcp.server`

The **`spring.ai.mcp.server`** branch describes **the MCP Server exposed by the current process**, not external servers it wants to call.

| Property / Group | Function | Notes |
| --- | --- | --- |
| `enabled` | Enable/disable MCP Server auto-configuration | Depends on the starter being present |
| `name` | Server identifier during handshake | Not used as an endpoint address |
| `version` | Server software version | Distinct from MCP `protocolVersion` |
| `type` | Execution mode, usually `SYNC` or `ASYNC` | Must match callbacks and actual runtime |
| `protocol` | HTTP transport supported by the starter, e.g. `STREAMABLE` | Not every version has this enum/property |
| `capabilities` | Exposed tool, resource, prompt groups | Does not automatically register business tools |
| Endpoint-specific properties | HTTP/SSE path or STDIO settings | Check keys and defaults for the exact starter |

Example **`orders-service/src/main/resources/application.yml`** for the WebMVC MCP Server starter supporting Streamable HTTP:

~~~yaml
server:
  port: 8090

spring:
  application:
    name: orders-service
  ai:
    mcp:
      server:
        enabled: true
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
          resource: false
          prompt: false
~~~

This is an example configuration; verify that `protocol` and `capabilities` keys are supported by the starter version you are running. An unrecognized property can be silently ignored by the binder without halting Spring Boot immediately; verify behavior through an actual MCP handshake and catalog check.

### 3.1. How Do `SYNC` and `ASYNC` Differ?

- `SYNC`: suited for synchronous tool callbacks, such as querying orders through a standard service.
- `ASYNC`: intended for the asynchronous execution model supported by the corresponding Spring AI starter/MCP SDK.
- Switching from `SYNC` to `ASYNC` **does not automatically make** blocking JDBC/HTTP calls non-blocking. When using WebFlux, handle blocking tasks properly at the application layer.

### 3.2. Capabilities Are Not Tool Registration

Setting `capabilities.tool: true` indicates the server supports the tools group; for `tools/list` to return actual tools, you must register tool callbacks/providers. Example `@Tool` method in Spring AI:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Component
class OrderTools {
    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Read the status of an order allowed to be viewed")
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return orderService.getVisibleStatusForCurrentActor(orderId);
    }
}

@Configuration
class ToolConfiguration {
    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
~~~

**`OrderService` is a business component you must implement yourself**, determining the request's principal, checking scopes/tenants, and returning only statuses of orders allowed to be viewed. Never take identity from model-generated arguments or assume hiding a tool from a client is sufficient protection.

When adding **resources** or **prompts**, enable the corresponding capability **and** register the provider/handler required by the MCP SDK. Do not cram everything into a tool if your real goal is serving a resource URI or prompt template.

## 4. Organizing `spring.ai.mcp.client`

The **`spring.ai.mcp.client`** branch describes the MCP Client the application uses **to connect to other servers**.

| Property / Group | Role | Misconfiguration Risk |
| --- | --- | --- |
| `enabled` | Enable client auto-configuration | Wrong profile or missing starter |
| `name`, `version` | Client software identification | Mistaken for protocol version |
| `type` | Synchronous or asynchronous client | Mismatch with project API/stack |
| `request-timeout` | Wait limit if supported by the starter | Set too short or unbounded |
| `streamable-http.connections` | Map of HTTP connections | Confusing base URL with MCP endpoint |
| `stdio.connections` / `stdio.servers-configuration` | Child process declarations | Wrong executable, path, or stdout pollution |
| `toolcallback.enabled` | MCP callback bridge, if supported by the starter | Model sees no tools even though MCP Client connected |

Example **`support-assistant/src/main/resources/application.yml`**:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: support-assistant
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant-mcp-client
        version: 1.0.0
        type: SYNC
        request-timeout: 30s
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL:http://localhost:8090}
~~~

`orders` is just the **connection configuration name**; it does not have to match `orders-mcp` advertised by the server. Depending on the version and transport, `url` may be interpreted by the starter as a **base URL** or full endpoint URL. Never conclude MCP works just because the HTTP root path returns 200; verify `initialize` and `tools/list` at a compatible endpoint (for example `/mcp` in many Streamable HTTP deployments).

### 4.1. Client Connecting to Multiple Servers

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL:http://localhost:8090}
            catalog:
              url: ${MCP_CATALOG_URL:http://localhost:8091}
~~~

Use stable connection IDs: `orders`, `catalog`, `billing`. Watch for **duplicate tool names** when merging callbacks from multiple servers. Two servers both exposing `search` can make the model or adapter unable to tell which tool to call; pick clear names like `search_orders` and `search_catalog`, or use a namespacing mechanism supported by your SDK version.

Depending on auto-configuration, the client may initialize connections at startup or on demand. Test behavior when an MCP Server is unavailable: does the application fail fast or run in degraded mode missing one group of tools?

### 4.2. What Client Configuration Actually Triggers

~~~mermaid
sequenceDiagram
    participant A as support-assistant
    participant C as MCP Client
    participant S as orders-mcp
    participant P as Policy

    A->>C: Load orders connection
    C->>S: initialize(version, client capabilities)
    S-->>C: serverInfo + server capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: tool descriptions + inputSchema
    A->>C: Call get_order_status(orderId)
    C->>S: tools/call
    S->>P: Check actor and orderId permissions
    P-->>S: ALLOW / DENY
    S-->>C: Result / error
~~~

`initialize.capabilities` shows **which feature groups** the server supports; `tools/list` shows **specific tools**; authorization on **each `tools/call` request** is a separate step. Execution permissions cannot be inferred from `capabilities.tool: true`.

## 5. Choosing Transport and Configuration by Deployment Model

### 5.1. Streamable HTTP

Suited when the MCP Server is a standalone service serving multiple applications. The HTTP server uses the WebMVC/WebFlux starter, the client configures `streamable-http.connections`, and you must handle:

- Endpoint/URL with the exact MCP path and matching transport version.
- TLS, token authentication, authorization, session handling, and connection limits.
- Appropriate timeouts and retry strategies; tools with side effects need idempotency.
- Proxy/gateway settings that do not break streaming or SDK sessions.

**HTTP+SSE** in older MCP releases and **Streamable HTTP** are not automatically interchangeable. If you have an older SSE server, use the matching SSE adapter/starter for that version or perform a controlled upgrade on both sides.

### 5.2. STDIO

STDIO fits when the MCP Server runs as a **child process** on the same machine. The server usually needs no HTTP port. Example STDIO-style configuration (verify keys for your version):

~~~yaml
spring:
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        name: local-orders-mcp
        version: 1.0.0
        type: SYNC
        stdio: true
~~~

On the client side, some starters accept a path to a server processes config file:

~~~yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          servers-configuration: classpath:mcp-servers.json
~~~

Example contents of the referenced STDIO config file (this is a **template for learners to create in their own project**, not a file to create while reading):

~~~json
{
  "mcpServers": {
    "local-orders": {
      "command": "java",
      "args": ["-jar", "/opt/mcp/local-orders-server.jar"]
    }
  }
}
~~~

Some starter releases support declaring `stdio.connections` directly instead of `servers-configuration`. Pick **one** approach actually supported by your current version.

**Important:** STDIO uses **stdout to transmit JSON-RPC**. Do not print banners, `System.out.println`, application logs, or arbitrary stack traces to stdout. Redirect logs to stderr or another logging destination, and verify the command, arguments, file path, env, and process execution permissions.

| Criterion | STDIO | Streamable HTTP |
| --- | --- | --- |
| Where the server runs | Child process on the client machine | Standalone HTTP service |
| Connection config | Command, arguments, env/working directory | URL, endpoint, HTTP transport/auth |
| Security | OS/process permissions, filesystem limits | TLS, tokens, sessions, network policies |
| Operations | Child process lifecycle, clean stdout | Health/readiness, networking, timeouts, gateway |
| Best-fit scenarios | Local tools, dev tooling, sandboxes | Microservices, multi-user systems |

Do not configure `server.port` expecting it to control a STDIO server's address; STDIO does not use an HTTP port.

## 6. Environment-Specific Configuration with Profiles

A project can have this layout:

~~~text
orders-service/
  pom.xml
  src/main/resources/
    application.yml
    application-local.yml
    application-prod.yml

support-assistant/
  pom.xml
  src/main/resources/
    application.yml
    application-local.yml
    application-prod.yml
~~~

Separate configuration into three categories:

- **Shared:** application name, role, client/server type, connection names, default timeouts.
- **Environment-specific:** URLs, ports, logging levels, profiles, transports when infrastructure genuinely differs.
- **Sensitive:** model API keys, bearer tokens, client secrets, credentials. Load from a secret manager/environment variables; never commit real values.

Example `application.yml` in the assistant holding shared keys and requiring an environment variable:

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant
        type: SYNC
        request-timeout: 30s
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL}
~~~

`application-local.yml` overrides the endpoint for local runs:

~~~yaml
spring:
  config:
    activate:
      on-profile: local
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: http://localhost:8090
~~~

`application-prod.yml` reads the real address from the environment:

~~~yaml
spring:
  config:
    activate:
      on-profile: prod
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL}
~~~

When the `local` profile is active, profile properties can override URLs according to Spring Boot's precedence rules. If CI/CD overrides values using environment variables, know which configuration source takes higher precedence. Avoid defaulting to `localhost` in production, as the app could connect to the wrong target if configuration is missing.

### 6.1. Protecting Secrets and Request Context

Example model provider key loaded from an env var (this is the model's key, **not automatically an MCP token**):

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

MCP HTTP authorization may require a transport request customizer, header provider, OAuth integration, or gateway, depending on the SDK version. **Do not invent an `authorization` YAML property** if the starter documentation does not list one. Test actual requests to confirm tokens reach the right server. With multiple users, avoid using one high-privilege service token and assuming every tool call is authorized per user.

If an MCP endpoint is discovered from a registry, validate its source, hostname/scheme, and allowlist before attaching a bearer token; this is a common spot for SSRF or sending tokens to a rogue server.

## 7. Integrating MCP Tools with `ChatClient`

Once your Spring AI MCP Client starter exposes `ToolCallbackProvider`, a basic setup looks like:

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
            ToolCallbackProvider mcpToolCallbacks) {
        return builder
                .defaultSystem("""
                    You assist with order status lookups.
                    Use tools only when needed.
                    When a tool returns an error, do not guess data.
                    """)
                .defaultToolCallbacks(mcpToolCallbacks)
                .build();
    }
}
~~~

This example assumes the application has **one suitable MCP provider**. When multiple `ToolCallbackProvider` beans exist, use qualifiers or an appropriate aggregation strategy to avoid Spring bean ambiguity. Some library versions provide dedicated adapter/callback provider APIs; verify the actual class names. If the tool list can change dynamically, also set up a refresh mechanism matching that version's notification/support capabilities.

Request flow:

~~~text
User asks "Where is order ORD-1001?"
    -> ChatClient sends request to the model
    -> Model selects get_order_status(orderId="ORD-1001")
    -> MCP ToolCallback sends tools/call
    -> MCP Server authenticates actor and checks permission for order ORD-1001
    -> Service returns status or access denied error
    -> ChatClient generates response from the result
~~~

**`ChatClient` is not an authorization layer.** The client can filter callbacks per user to reduce tool exposure, yet a caller could still invoke raw `tools/call`; the server itself must reject unauthorized requests.

## 8. Startup, Version Negotiation, and Observability

There are three distinct version groups:

| Group | Example | Why Separate |
| --- | --- | --- |
| Spring Boot and Spring AI | Spring AI/Spring Boot BOM | Governs starters, auto-configuration, property binding |
| MCP Java SDK | Transitive dependency via Spring AI | Governs APIs, transports, lifecycle |
| MCP protocol | `protocolVersion` in `initialize` | Governs methods and wire-level contract |

`spring.ai.mcp.server.version`/`spring.ai.mcp.client.version` describe the **software** version; they do not set `protocolVersion`. The MCP Client and Server must agree on a protocol version supported by both sides before listing tools/resources/prompts according to capabilities.

With two HTTP processes, a practical verification sequence is:

1. Start `orders-service` and confirm the MCP endpoint actually listens on the right transport.
2. Start `support-assistant` with the correct URL, secrets, and active profile.
3. Verify `initialize` succeeds, checking server info and `protocolVersion`.
4. Verify `tools/list` returns `get_order_status` with a valid `inputSchema`.
5. Call from `ChatClient` and confirm a `tools/call` request arrives at the server.
6. Test a user from another tenant and a user lacking required scopes: the server rejects the call immediately.

If the MCP Server is down at startup, the application may fail fast or start without tools depending on the starter. Decide explicitly whether the server is a **required dependency** or an **optional dependency**: for a required dependency, readiness should reflect MCP connectivity; for an optional dependency, provide degraded-mode reporting and bounded retry/backoff.

## 9. Common Configuration Errors Table

| Symptom | Common Cause | How to Verify / Fix |
| --- | --- | --- |
| No MCP Server bean | Missing starter, wrong `enabled`, or property not bound | Inspect dependencies, startup logs, and effective config |
| MCP Client connection not created | Mistake in `client.*`, profile inactive, or missing env var | Check `connections` map and resolved URL |
| HTTP 404 calling MCP | Wrong port/endpoint or transport | Check the MCP endpoint instead of HTTP `/` |
| HTTP 401 or 403 | Missing/expired token or wrong scope | Inspect auth flow; never disable authorization to bypass errors |
| `-32601 Method not found` | Method unsupported by server/version | Check `protocolVersion`, capabilities, and method name |
| `tools/list` returns empty | Tool callback not registered, capability off, or list filtered | Check beans/providers and filtering policies |
| Model does not call tools | Callbacks not attached, weak description/schema, or model lacks tool calling | Inspect `ChatClient` config and model request payload |
| Model calls tool yet tool errors | Invalid arguments or business denial | Check `inputSchema`, validation, and resource permissions |
| STDIO reports invalid JSON parse | Logs/banner polluting stdout or wrong command | Redirect logs to stderr; inspect child process |
| Duplicate tool names | Multiple servers expose the same tool name | Use clear business names or SDK-supported namespacing |
| Tool call takes too long | Timeout, network, proxy/session, or slow backend service | Measure latency; tune timeouts and safe retries |
| User sees wrong tenant's data | Server checks scopes only without resource authorization | Block cross-tenant access in tools/services |

**Distinguish three error layers:** HTTP/transport errors, JSON-RPC errors, and tool business-logic errors. A tool can return `isError: true` inside an MCP result; this differs from HTTP 401/403 occurring before the tool executes. Avoid blindly retrying a tool with side effects when you do not know whether it already ran.

## 10. Minimal Configuration Test Suite

Prepare two accounts: `reader` with `orders:read` in tenant A, and `approver` additionally having `refund:approve`. Prepare orders belonging to tenant A and tenant B. Valuable tests to run:

1. **Handshake:** client/server agree on `protocolVersion` and advertise expected capabilities.
2. **Tool discovery:** `tools/list` returns a schema named `get_order_status` with required `orderId`.
3. **Valid request:** `reader` viewing a tenant A order gets the accurate result.
4. **Cross-tenant request:** same user changes `orderId` to a tenant B order; server denies it.
5. **Privilege escalation request:** call `tools/call` directly for a hidden or unauthorized tool; server still blocks it.
6. **Permission revocation:** revoke scopes after `tools/list`, then call again on the same connection; the new call is denied.
7. **Connection failures:** stop server, wrong URL, wrong transport, bad token; errors are logged clearly without hanging.
8. **Catalog changes:** if the server supports `listChanged`, verify the client refreshes tool descriptions/schemas.
9. **STDIO if used:** clean stdout, child process starts cleanly, child process shutdown is handled.
10. **Multiple servers:** no unintended tool name collisions occur.

Testing over the real transport catches principal propagation bugs, URL misconfigurations, lifecycle issues, and callback wiring defects that unit tests calling the service directly miss.

## 11. Comprehensive Practice Exercise

**Requirements:** Build an `orders-service` MCP Server and a `support-assistant` MCP Client. The server exposes `get_order_status(orderId)`; the assistant uses `ChatClient` to answer "What is the current status of order ORD-1001?".

Steps:

1. Lock a Spring AI BOM compatible with Spring Boot; choose the WebMVC MCP Server starter and the MCP Client + model starters for the assistant.
2. Configure `spring.ai.mcp.server` in `orders-service` using Streamable HTTP, and register `@Tool` and `ToolCallbackProvider`.
3. Configure `spring.ai.mcp.client` in `support-assistant`, defining the `orders` connection, timeout, and URL via environment variables/profiles.
4. Wire MCP tool callbacks into `ChatClient`; verify `initialize`, `tools/list`, and `tools/call` in sequence.
5. Add user, scope, and tenant checks in the business layer; test accessing an unauthorized order and verify the server denies it.
6. Intentionally misconfigure the URL, transport, and token, then identify which layer fails. Do not disable authorization to make tests pass.
7. If extending further, add a second server or switch to local STDIO, testing duplicate tool names and noisy stdout.

**Completion criteria:** The server accurately exposes the tool and schema, the client connects over the right transport, `ChatClient` invokes the tool; local/prod configs are cleanly separated; secrets live outside source control; configuration errors are diagnosed accurately; all unauthorized calls are rejected by the server.

## 12. Key Takeaways

- **`spring.ai.mcp.server`** is for **exposing an MCP Server**; **`spring.ai.mcp.client`** is for **connecting to MCP Servers**. The two branches are not interchangeable.
- **Starters, transports, and properties must match the same Spring AI version**. Do not infer endpoints solely from `server.port`.
- Advertised capabilities, the `tools/list` catalog, and **per-request execution authorization** are three separate concepts.
- With **STDIO**, keep stdout clean; with **Streamable HTTP**, handle URLs, TLS, tokens, sessions, and timeouts properly.
- Use **profiles, environment variables, and a secret manager** to manage multi-environment configuration.
- `ChatClient` can invoke tools via MCP callbacks, yet **the server must authorize every `tools/call`**.

**Reference docs for version verification:** Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; MCP Specification — https://modelcontextprotocol.io/specification. Read the transport, auto-configuration, authentication, and protocol lifecycle sections for the exact version your project uses.
