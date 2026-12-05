# Configuring a Streamable HTTP Server with WebMVC

> **Chapter:** Deploying an MCP Server over HTTP  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** Build an MCP Server running on Spring Boot WebMVC, expose a tool via **Streamable HTTP**, connect from an MCP Client and `ChatClient`, and design endpoints, transport, authentication, and error testing. The example focuses on a read-only order status lookup service.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain the roles of Spring AI MCP Server, Spring MVC, and Streamable HTTP on the path from the model to business logic.
2. Select the WebMVC starter, dependencies, and `spring.ai.mcp.server.*` configuration appropriate for the Spring AI version in use.
3. Expose a Java tool using `@Tool` and `ToolCallbackProvider`, run the HTTP server, and verify it with an MCP Client.
4. Distinguish Streamable HTTP from legacy SSE transport, stdio, and legacy/modern protocol modes.
5. Interpret the MCP lifecycle, the `initialize` request in legacy mode, HTTP header usage, and the meaning of `tools/list` and `tools/call`.
6. Handle security, access control, request timeouts, protocol errors, connection management, and deployment behind a reverse proxy.
7. Design a test suite covering everything from Java tools to real MCP interactions and `ChatClient` integration.

## 1. Why Do You Need an HTTP MCP Server?

Suppose an internal assistant application receives the question:

> “Check the status of order DH-42 and tell me what stage the order is in.”

The language model does not know the latest order data. Instead of coupling a separate REST client directly into every chatbot, the team deploys an **MCP Server** that exposes the `get_order_status` tool so multiple AI hosts can discover and invoke it according to the MCP contract.

```mermaid
flowchart LR
    U["User"] --> H["Assistant Application<br/>Spring AI ChatClient"]
    H --> M["Language Model"]
    M -->|"Requests tool call"| H
    H --> C["MCP Client"]
    C <-->|"JSON-RPC / Streamable HTTP"| S["Spring Boot WebMVC<br/>MCP Server"]
    S --> T["ToolCallbackProvider"]
    T --> B["OrderService / REST / DB"]
    B --> T
    T --> S
    S --> C
    C --> H
    H -->|"Tool result for model"| M
    M --> H
    H --> U
```

**Spring AI MCP Server** is responsible for exposing and executing MCP capabilities. **Spring WebMVC** provides the HTTP infrastructure on the Servlet stack. **Streamable HTTP** defines how MCP messages are exchanged over HTTP, including JSON-RPC request/response pairs and streamed responses when required.

The different roles are:

- **Tool**: an action with a name, description, and input schema, for example `get_order_status(orderId)`.
- **Resource**: content readable via a URI, such as `orders://policies/returns`.
- **Prompt**: a named prompt template with parameters exposed by the server.
- **MCP Client**: connects to, discovers, and requests the capabilities provided by the server.
- **`ChatClient`**: the Spring AI application API for orchestrating the model; a tool provider/adapter converts MCP tools into callbacks that the runtime can invoke.

An MCP Server **can use a REST API** to look up orders behind the scenes; MCP and REST are not mutually exclusive. The REST API can continue serving web/mobile clients while MCP exposes a convenient contract for AI applications.

## 2. Why Choose WebMVC and Streamable HTTP?

There are multiple ways to run an MCP Server in the Spring AI ecosystem. Choose based on deployment topology, I/O style, and the clients to be served.

| Option | Operational Model | Best Suited When | Things to Check |
|---|---|---|---|
| **WebMVC + Streamable HTTP** | Spring Boot Servlet server, HTTP endpoint | Standalone service, Java/JPA backend, or existing Spring MVC infrastructure | WebMVC starter, endpoint, protocol, session, TLS, and permissions |
| **WebFlux + Streamable HTTP** | Reactive HTTP stack | High concurrent I/O requests, reactive backend and processing | Avoid blocking operations on the event loop |
| **stdio** | Client communicates with process via stdin/stdout | Local tools or IDE environments | Process lifecycle, OS permissions, stdout reserved exclusively for MCP |
| **Legacy HTTP + SSE** | Legacy event channel and message-posting endpoint | Compatibility with clients/servers not yet migrated to Streamable HTTP | Different endpoint and request model from Streamable HTTP |

WebMVC is a good fit when the application already uses Spring MVC and business tools follow a sequential programming style. HTTP transport lets you deploy the MCP Server as a separate service and allow network connections, but it also requires responsible configuration of security, ingress, and timeouts.

**Do not confuse “Streamable HTTP” with “returning `text/event-stream` in every response”.** Depending on the method and specification/transport revision, the server may reply with a JSON object, an HTTP stream, or an appropriate HTTP status. The MCP Client must handle the transport contract rather than parsing every response as plain REST JSON.

## 3. Check Versions Before Configuring

Spring AI, the MCP Java SDK, and the MCP specification have **three separate versioning systems**. When deploying a WebMVC Server, record the following:

| Axis | What to Check | Why |
|---|---|---|
| Spring Boot | Version compatible with the Spring AI release and Java runtime | Determines WebMVC, auto-configuration, and Servlet stack |
| Spring AI | BOM, `spring-ai-starter-mcp-server-webmvc` starter, server properties | Starter names, beans, and configuration may change between releases |
| MCP Java SDK | Exact version resolved by the BOM | Determines APIs, serialization, transport, and capabilities |
| MCP protocol revision | Legacy or modern, list of revisions understood by both sides | Prevents mismatched handshakes and message formats |
| Transport | Streamable HTTP, legacy SSE, stateless variant | Selects the right endpoint and lifecycle |
| MCP capabilities | Tools, resources, prompts, and auxiliary features | Not every server exposes all types |

In Spring AI releases that offer `spring.ai.mcp.server.protocol`, you may encounter values such as `SSE`, `STREAMABLE`, `STATELESS`, or `MODERN`. **They are not synonymous**:

- `STREAMABLE` typically refers to Streamable HTTP under the **legacy contract** with its corresponding lifecycle and session rules.
- `STATELESS` in some starters refers to an HTTP mechanism without maintaining session state in the **legacy line**; it does not automatically mean the modern protocol.
- `MODERN` refers to the newer MCP contract in Spring AI/SDK versions that support it; its messages and lifecycle have important differences from legacy.
- `SSE` is the HTTP/SSE transport from earlier implementations; it cannot be replaced simply by renaming the endpoint.

The hands-on example below uses **`protocol: STREAMABLE` in the legacy style**. When deploying modern, you must update the configuration and testing procedures to match the documentation of that specific release instead of reusing legacy handshake commands verbatim.

## 4. Project Structure of an MCP Server with WebMVC

The example uses Spring Boot, Java, and Maven. Illustrative structure:

```text
orders-mcp-server/
  pom.xml
  src/main/java/com/example/ordersmcp/
    OrdersMcpServerApplication.java
    OrderStatus.java
    OrderTools.java
    McpToolsConfiguration.java
  src/main/resources/
    application.yml
    application-dev.yml
    application-prod.yml
  src/test/java/com/example/ordersmcp/
    OrderToolsTest.java
```

This is a suggested layout diagram, not files generated by the lesson. Packages, dependencies, and versions should be aligned with your project.

### 4.1. Declaring Dependencies

In `pom.xml`, use the Spring AI BOM along with the WebMVC HTTP starter:

```xml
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
        <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
    </dependency>
</dependencies>
```

`spring-ai.version` is a project-managed property and must be set to **a specific chosen Spring AI version**. A complete `pom.xml` also needs the appropriate Spring Boot parent/BOM configuration, Java version, Maven plugins, and repositories. Do not manually add an MCP Java SDK version that diverges from the BOM without verifying binary compatibility.

The MCP Server WebMVC starter is different from the **MCP Client starter**. On the server side, you do not need a model SDK to expose a Java tool unless the server itself also performs internal AI tasks. The consuming application can use the MCP Client starter in a separate service.

### 4.2. Main Application

```java
package com.example.ordersmcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersMcpServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersMcpServerApplication.class, args);
    }
}
```

Unless there is a specific reason, keep HTTP configuration in `application*.yml` and business logic in `@Service`; do not hard-code endpoints or tokens in the main application class.

## 5. Configuring Spring AI MCP Server with YAML

### 5.1. Server Using Streamable HTTP in Dev

```yaml
# src/main/resources/application-dev.yml
server:
  port: 8081

spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

Meaning:

- `server.port` is the Spring Boot WebMVC port, here `8081`.
- `name` and `version` are MCP Server identity/software metadata; **not** the protocol revision.
- `type: SYNC` selects the server-side API in starters that support the sync/async option.
- `protocol: STREAMABLE` selects the **legacy** Streamable HTTP mode in supported versions.
- `streamable-http.mcp-endpoint: /mcp` is an example endpoint path configuration; **verify the exact property name for your pinned release**.

Typically, the full endpoint in the dev environment is `http://localhost:8081/mcp`, assuming the server applies the exact configured path and there is no `server.servlet.context-path` or gateway rewrite.

Only set properties genuinely supported by your project's starter. When a property is no longer valid or has been renamed between releases, Spring Boot may still start up while retaining default values; therefore, you must **verify the actual endpoint and MCP responses** rather than drawing conclusions from a “Started” log alone.

### 5.2. Shared Configuration and Deployment Profiles

A system can place server metadata in `application.yml`, and endpoint/network settings per profile:

```yaml
# application.yml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

```yaml
# application-dev.yml
server:
  port: 8081

logging:
  level:
    org.springframework.ai.mcp: DEBUG
```

```yaml
# application-prod.yml
server:
  port: ${SERVER_PORT:8080}

logging:
  level:
    root: INFO
```

Activate with `SPRING_PROFILES_ACTIVE=dev` or `SPRING_PROFILES_ACTIVE=prod` in the appropriate environment. Do not activate conflicting environment profiles simultaneously. In production, use TLS at the application or reverse proxy, authenticate callers, and restrict access.

**Note:** With `protocol: MODERN` in newer versions, handshake behavior and protocol metadata fields may differ; do not reuse all of the legacy test cases in section 8 below as-is.

## 6. Exposing a Real Tool with `@Tool`

The MCP Server needs a concrete capability for clients to discover. We will build a tool that **reads order status** using mock data, allowing hands-on practice without touching real data.

### 6.1. Result Type

```java
package com.example.ordersmcp;

// Plain data example; can be placed in OrderStatus.java.
public record OrderStatus(
        String orderId,
        String status,
        String updatedAt
) {}
```

### 6.2. Java Service Defining the Tool

```java
package com.example.ordersmcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class OrderTools {

    @Tool(
        name = "get_order_status",
        description = "Look up mock order status by order ID; read-only."
    )
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID, e.g., DH-42") String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-[0-9]{1,8}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        if ("DH-42".equals(orderId)) {
            return new OrderStatus(
                "DH-42", "IN_TRANSIT", "2026-11-28T08:00:00Z"
            );
        }

        return new OrderStatus(orderId, "NOT_FOUND", null);
    }
}
```

This is a business mock for learning purposes. `NOT_FOUND` does not mean every application should be allowed to probe the existence of arbitrary order IDs. In a real product, the server/backend must authenticate identity and check permissions for each order before returning data.

Notes:

- `@Tool` describes the tool at the Spring AI layer; `@ToolParam` describes the input for the schema.
- Tool names should be stable and distinct from other tools, especially when an MCP Client connects to multiple servers.
- Descriptions help the model choose a tool, but **they are not an authorization mechanism**.
- Validation here only illustrates formatting; the backend must enforce business rules and permissions.
- Exceptions thrown from code may be converted by the SDK into a tool error result or another error depending on the handling path; do not assume it becomes an HTTP 400 like in a REST controller.

### 6.3. Registering the Tool for the MCP Server to Expose

```java
package com.example.ordersmcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

In Spring AI lines that support this mechanism, the MCP Server starter can use a `ToolCallbackProvider` registered in the Spring context to expose `@Tool` methods as MCP tools. Automatic collection of providers/annotations depends on the starter version and configuration, so verify with `tools/list`.

**Key distinction:** Having a method annotated with `@Tool` does not guarantee that the MCP Server has exposed it. You need to register the callback/provider and verify that the server receives the expected schema. Conversely, a `ToolCallback` running inside the same `ChatClient` application does not automatically create an HTTP MCP Server.

## 7. HTTP Lifecycle of an MCP Server

MCP uses **JSON-RPC 2.0** messages. HTTP is only the transport layer; each tool does not correspond to a separate REST endpoint such as `GET /orders/{id}`.

In legacy Streamable HTTP, a client typically:

1. Sends `initialize` to negotiate the protocol revision and capabilities.
2. Reads the server response; uses a protocol revision supported by both sides.
3. Sends `notifications/initialized` following the handshake sequence.
4. Calls `tools/list` to retrieve the names, descriptions, and schemas of available tools.
5. Calls `tools/call` with the tool name and arguments.
6. Receives the tool result or error signal; continues with other requests or closes the connection according to transport/session rules.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant W as WebMVC /mcp
    participant T as OrderTools
    C->>W: POST initialize
    W-->>C: protocolVersion + capabilities + serverInfo
    C->>W: notifications/initialized
    C->>W: POST tools/list
    W-->>C: get_order_status + inputSchema
    C->>W: POST tools/call(orderId=DH-42)
    W->>T: getOrderStatus("DH-42")
    T-->>W: OrderStatus
    W-->>C: CallToolResult
```

### 7.1. HTTP Headers and Methods

With legacy Streamable HTTP, the client must respect transport requirements:

| Component | Role | Notes |
|---|---|---|
| `POST /mcp` | Send JSON-RPC requests/notifications | Example endpoint; configurable |
| `Content-Type: application/json` | Identifies the request body | Required when sending JSON |
| `Accept: application/json, text/event-stream` | Client is ready to receive JSON or an event stream | Proper transport formatting may be added automatically by the SDK |
| `MCP-Protocol-Version` | Carries the protocol revision where required by the spec | Do not confuse with `server.version` |
| `Mcp-Session-Id` | Session identifier if the server initiates/issues a session | Must be sent back on subsequent requests when required by transport |
| `GET /mcp` | Can be used to open a stream when supported by the server | Not every server allows GET |
| `DELETE /mcp` | Can be used to terminate a session when supported by the server | Does not apply uniformly to every mode/SDK |

A response may be plain JSON or an event stream, depending on the method, message type, and server. For example, a notification might receive an acknowledging HTTP status without a JSON-RPC result body; do not force every HTTP response into a `CallToolResult`.

### 7.2. Why You Should Not Test with `curl GET /mcp` and Conclude the Server Is Broken

An MCP Server only handles specific HTTP methods, headers, and lifecycle steps. `GET /mcp` may return `405 Method Not Allowed` when GET streaming is not enabled. `POST /mcp` missing the appropriate `Accept`, content type, or session may be rejected even when the server is functioning properly.

**Criteria to confirm an MCP Server is working:** an MCP Client using the right revision/transport completes the connection, `tools/list` returns the expected tool, and `tools/call` returns the expected data.

### 7.3. Illustrating a Legacy Initialization Request

A JSON-RPC initialization request looks like:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "orders-lab-client",
      "version": "1.0.0"
    }
  }
}
```

`2025-06-18` is only **an illustrative protocol revision**. Your server/SDK may support another revision. To test from a terminal in dev, you can send:

```bash
curl -i -X POST http://localhost:8081/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"orders-lab-client","version":"1.0.0"}}}'
```

This command illustrates the **first message**, not a complete MCP Client. It may receive JSON or SSE, may be issued a session header by the server, and still needs to send `notifications/initialized` and use the negotiated protocol revision before calling a tool. On PowerShell, use `curl.exe` if you want standard curl syntax, avoiding the `curl` alias in older Windows PowerShell.

For reliable hands-on testing, prefer an MCP Inspector or an MCP Client SDK that supports the right revision; it will manage the handshake, session, and headers automatically.

## 8. Integrating an MCP Client with the WebMVC Server

The WebMVC MCP Server knows nothing about the model or `ChatClient` of the consuming application; it only accepts MCP requests from authorized clients. An external Spring AI application needs a compatible MCP Client starter/adapter.

Example Streamable HTTP client configuration (verify the prefix/endpoint for your Spring AI version):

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

With many starter versions, `url` is the base URL and the default endpoint is `/mcp`; some versions have a dedicated endpoint property or different URL joining rules. Therefore, **inspect actual requests and version docs**, avoiding accidental `/mcp/mcp` paths. If the server uses legacy, the MCP Client must also speak legacy rather than simply enabling `MODERN`.

On the `ChatClient` side, tools discovered from the MCP Client must be wired into the Spring AI runtime. A conceptual wiring example:

```java
// Conceptual example: exact provider type depends on the Spring AI version.
@Bean
ChatClient assistant(ChatClient.Builder builder,
                     ToolCallbackProvider mcpToolProvider) {
    return builder
            .defaultToolCallbacks(mcpToolProvider)
            .build();
}
```

The MCP Client initializes the connection and performs `tools/list`; the provider creates callbacks from the discovered tools. When the model issues a `get_order_status` request, `ChatClient` can invoke the callback to translate it into `tools/call` toward the WebMVC server.

**A successful TCP/HTTP connection is not enough:** verify that the tool name is passed to the model, the model actually issues a tool call, and the result makes the round trip. For resources/prompts, the fact that the client can read them does not mean they are automatically attached as tool callbacks.

## 9. Exposing Resources and Prompts over HTTP

An MCP Server can expose:

| Capability Type | Example | Methods Client Typically Needs |
|---|---|---|
| Tools | `get_order_status`, `estimate_delivery` | `tools/list`, `tools/call` |
| Resources | `orders://policies/returns` | `resources/list`, `resources/read` |
| Prompts | `explain_delivery_issue` | `prompts/list`, `prompts/get` |

Registering resources/prompts typically uses the corresponding MCP Server feature APIs or starter adapters, which is different from simply putting `@Tool` on a Java method. Classes such as resource specifications, prompt specifications, and callback providers vary across MCP Java SDK and Spring AI releases; follow official examples for your **exact version** instead of assuming all resources/prompts are registered like Java tools.

For URI-based resources, validate permissions per caller and context; do not allow predictable URIs to leak private order data. Prompt templates retrieved from an MCP Server are also external content; the host application must decide how to use them, guard instructions, and avoid injecting sensitive data into prompts without authorization.

**A good follow-up exercise once the tool works:** add a read-only return policy resource, then test `resources/list` and `resources/read` separately. Do not treat a successful `tools/list` as proof that the server already supports resources/prompts.

## 10. Securing a Streamable HTTP Server Before Network Exposure

An HTTP MCP Server is a tool execution surface that can access data or call backends. Configuring a `/mcp` endpoint is not enough to make the server secure.

### 10.1. HTTPS, Authentication, and Authorization

In production:

- Use HTTPS at the ingress/gateway or directly on the application, verify certificates, and protect connections to the server.
- Validate tokens/identity using supported infrastructure mechanisms and MCP version capabilities, such as OAuth2 access tokens. Never place tokens in URLs or logs.
- Enforce permissions **per tool and per record**; a user authorized to view their own order status is not implicitly authorized to view all orders.
- Scope down the service account used when the MCP Server calls internal REST APIs/DBs.
- Do not treat the fact that the server exposed `get_order_status` or that the client saw the tool as authorization to execute it.
- For tools with side effects, add action confirmation, idempotency, rate limits, and auditing.

HTTP `401` and `403` statuses typically reflect the security/operational layer; an authenticated request that violates business policy may also be represented as a tool error depending on server design. Do not conflate these two error layers when building a client.

### 10.2. Origin Validation, CORS, and CSRF

A Streamable HTTP Server should validate requests from allowed sources per the MCP transport security guidance, especially when an endpoint runs locally to mitigate DNS rebinding risks or malicious web pages abusing local servers.

- Validate `Origin` when present and configure an allowlist of valid origins per environment.
- Configure CORS strictly for the browser applications that need access; CORS does not replace authentication and authorization.
- With Spring Security, configure CSRF based on the authentication model (cookie/browser vs. bearer tokens on non-cookie requests). Do not disable all CSRF protection just to “make MCP work”.
- Do not blindly set `Access-Control-Allow-Origin: *` on endpoints serving sensitive data/resources.
- Account for `Host` headers, proxy forwarding, and ingress rules to prevent bypassing origin checks.

The WebMVC starter may provide certain transport behaviors, but **deployment security remains the responsibility of the application and infrastructure**. Test each actual endpoint after integrating Spring Security and a reverse proxy.

### 10.3. Limiting Load and Input/Output Data

- Bound request body size, parameter counts, and response sizes to prevent tools from flooding the model context.
- Apply validation in both the tool callback and the backend; never trust arguments generated by the model.
- Cap concurrent requests, thread/connection pool sizes, and queues when the server serves multiple clients.
- Set timeouts on downstream REST/JDBC calls, deadlines on MCP calls, and clear error reporting when backends are unavailable.
- Redact sensitive data in logs, traces, and results returned to the model.
- Treat text coming from resources/backends as **untrusted data with respect to instructions** to reduce prompt injection risk on the host side.

## 11. Choosing Stateful/Stateless Modes and Operating Behind a Proxy

A WebMVC Server may be deployed behind a reverse proxy or load balancer. Distinguish between:

| Configuration or Concept | Things to Keep in Mind |
|---|---|
| **Legacy Streamable HTTP with sessions** | The server may issue `Mcp-Session-Id`; the client sends it back per transport rules. If state resides in-instance, the proxy must ensure proper routing/session affinity. |
| **Legacy stateless transport** | Does not maintain session state according to the SDK-supported variant. This can still be the **legacy protocol**, not automatically modern. |
| **MCP modern** | A different protocol generation with its own metadata/lifecycle; removing sessions does not automatically convert legacy into modern. |
| **WebMVC Servlet threads** | Blocking backend requests hold threads; resource limits and load testing are required. |
| **HTTP streaming** | Proxies/gateways must support appropriate streaming and sufficient timeouts for the server's response mode; buffering can disrupt streams. |

Do not simply scale up replicas and expect all legacy stateful sessions to work: sessions, connections, notifications, and event streams must be handled according to the specification, SDK version, and concrete deployment. If you want stateless behavior, pick the right configuration and verify both client and server agree on semantics.

Likewise, if Spring MVC handles business logic using blocking HTTP/JDBC calls, slow requests can tie up worker threads. Switching the transport to Streamable HTTP does not automatically make handlers async. To handle higher concurrency, consider tuning the Servlet thread pool, backend pools, and bounded offloading/bulkheads.

## 12. Observability, Errors, and Recovery

A system can start up and return `200 OK` on health checks while still failing MCP calls. Diagnose layer by layer:

| Symptom | Suspected Layer | First Thing to Check |
|---|---|---|
| `Connection refused` | Server not running, port/firewall, service discovery | Check process, port, DNS/route |
| `404` on `/mcp` | Wrong endpoint/context path/proxy rewrite | Inspect configured route and actual request URL |
| `405` on GET | Method not supported / GET stream not enabled | Test with a proper transport-aware MCP Client instead of treating GET as a health check |
| `400`/`406`/`415` | Headers, JSON body, Accept, protocol/session | Compare request against transport and version requirements |
| `401`/`403` | Authentication/authorization | Check token, audience, scopes, tool permissions |
| Initialization fails | Client/server do not share a common protocol revision | Check `initialize` logs and negotiated version info |
| `tools/list` returns empty | Tool not registered or filtered out | Check `ToolCallbackProvider` beans and capabilities configuration |
| `tools/call` reports tool not found | Wrong tool name or list changed | Compare against actual names from `tools/list` |
| Tool parameter error | Schema/validation | Check `orderId` and JSON payload against `inputSchema` |
| Timeout calling tool | Slow backend, pool exhaustion, proxy timeout | Measure each hop: MCP, Java handler, REST/DB |
| Client misreads response | Trying to parse event stream as JSON or missing session handling | Verify SDK/transport compatibility |
| Chatbot does not call tool | Tool callbacks not wired to `ChatClient` or model doesn't pick it | Compare `tools/list` with runtime tool definitions |

**Distinguish three error layers:**

1. **HTTP layer:** cannot reach endpoint, wrong method/headers, insufficient connection authorization.
2. **MCP/JSON-RPC layer:** invalid request, non-existent method, incompatible revision/session.
3. **Tool/business layer:** `get_order_status` executes, but validation, backend, or order-level authorization fails.

A valid JSON-RPC call may carry error details inside `CallToolResult`; do not treat HTTP 200 as a guarantee of business success. Conversely, an HTTP 401 occurs before the server invokes the business handler, so it cannot be fixed by changing the tool schema.

### Production Observability

Record metrics/traces for: MCP request counts, error requests by method, `tools/call` duration, backend duration, in-flight requests, thread pool saturation, response sizes, auth rejections, and retries/timeouts. Propagate a correlation ID across `ChatClient`, MCP Client, MCP Server, and backend where architecture permits. Never log raw bearer tokens, sensitive order parameters, or private resource contents.

## 13. Testing from Unit to End-to-End

### 13.1. Test Tool Logic First

Example unit test for formatting logic:

```java
@Test
void rejectsInvalidOrderId() {
    OrderTools tools = new OrderTools();

    assertThrows(
        IllegalArgumentException.class,
        () -> tools.getOrderStatus("DROP TABLE")
    );
}
```

This test requires JUnit and the appropriate imports. It tests the Java method, **not the MCP protocol, tool schema, or HTTP transport**.

### 13.2. Test MCP Client ↔ WebMVC Server

Use MCP Inspector or a real MCP Client SDK running in a test environment and perform:

1. Connect to the endpoint and complete the revision-appropriate handshake.
2. List tools; verify `get_order_status` is present with the `orderId` parameter.
3. Call `get_order_status({"orderId":"DH-42"})`; verify the result is `IN_TRANSIT`.
4. Call with an invalid order ID; verify the server rejects it or returns a clear tool error.
5. Call a non-existent tool name; verify a protocol/tool routing error is returned.
6. Omit the token or send a token missing scopes in an auth-enabled environment; verify rejection.
7. Test backend failures, slow responses, and dropped connections; verify timeouts and no fabricated data.

When writing automated integration tests, start the Spring Boot test server on a random port and inject the endpoint into the MCP Client. Never let CI accidentally hit a production server via a hard-coded URL. With legacy sessions, use a single SDK client that manages `initialize`, `notifications/initialized`, session headers, and shutdown.

### 13.3. Test via `ChatClient`

Once the MCP Client discovers the tool, register the tool callbacks with `ChatClient` and try the prompt:

> “Please check the status of order DH-42 using the provided tool.”

Check logs/traces to confirm the model **actually** emits a tool call and the adapter sends `tools/call`. Do not mark PASS just because the model replies “in transit” from guessed or context-remembered data.

For repeatable testing, use a fake `ChatModel` capable of emitting deterministic tool calls. Also test when the server is unresponsive; the chatbot should respond that it “cannot look up the status right now” instead of inventing a status.

### 13.4. Load and Streaming Tests

WebMVC runs on a Servlet worker pool; as concurrency increases, measure p95/p99 of `tools/call`, threads waiting on REST/DB, upstream timeouts, and proxy buffering when streaming is used. For read tools, test rate limits and in-flight request counts. For write tools, you must also evaluate idempotency and state after cancellation.

## 14. Comprehensive Hands-On Lab

**Requirement:** Create a Spring Boot MCP Server using WebMVC and Streamable HTTP that exposes `get_order_status` backed by mock data. Connect using an MCP Client SDK and wire the tool into the assistant application's `ChatClient`.

**Steps to complete:**

1. Create a Spring Boot/Java project with `spring-ai-starter-mcp-server-webmvc` and the matching BOM.
2. Create `OrdersMcpServerApplication`, `OrderStatus`, `OrderTools`, and `McpToolsConfiguration`.
3. Enable `type: SYNC`, `protocol: STREAMABLE`, endpoint `/mcp`, port `8081` according to your chosen Spring AI release.
4. Start the application; verify the port, actual path, and error-free configuration logs.
5. Use an MCP Client that speaks legacy Streamable HTTP to complete `initialize` and `tools/list`.
6. Invoke the tool with `DH-42`; verify the result contains order ID, status, and update timestamp.
7. Test invalid inputs, wrong tool names, unavailable backend, and request timeouts.
8. Connect from a Spring AI application with `ChatClient` and the appropriate provider; verify the model → tool → model loop.
9. Enable security in a test environment, test valid/invalid tokens, origins, and resource permissions.
10. Place the server behind a simulated gateway and observe endpoints, headers/sessions, and streams before production rollout.

**Expected lab output** consists of three independent pieces of evidence: (a) the Java tool returns the expected result; (b) the MCP Client lists and calls the tool properly over HTTP; (c) `ChatClient` routes the tool call over MCP and responds with the result in context. These are three distinct layers and must be verified separately.

## 15. Common Design Mistakes

**“Adding a `POST /mcp` REST controller gives you an MCP Server.”** MCP requires protocol-compliant messages, lifecycle, discovery, and schemas. Using the starter/SDK ensures contract compliance instead of hand-rolling a REST endpoint that merely returns JSON.

**“Once `@Tool` is added, the tool automatically appears to every MCP Client.”** You must register the provider/adapter, enable the MCP Server with the proper transport, and verify `tools/list`.

**“Streamable HTTP must always hold a continuous SSE connection.”** Not every request responds with SSE. Apply the exact response/method forms permitted by the transport and revision.

**“The HTTP endpoint is always `/mcp`.”** This is an example/common value that can change via properties, context path, or gateway. Always check the final URL.

**“The MCP Server automatically handles authentication and authorization for all tools.”** The protocol and starter do not replace security filters, backend authentication, and permission checks against real data.

**“Changing `protocol: STREAMABLE` to `MODERN` is just switching transport.”** Modern is a different protocol generation; you must check revisions, request metadata, sessions, and Java SDK/host capabilities.

**“Because WebMVC supports HTTP streaming, tools become non-blocking automatically.”** If the backend uses a blocking JDBC/REST client, calls still occupy threads. Bound load and monitor processing times.

**“HTTP 200 proves the tool succeeded.”** You must inspect the JSON-RPC result and tool error status, as well as verify that `ChatClient` actually used the result.

## 16. Pre-Deployment Checklist

- [ ] Spring Boot, Spring AI BOM, MCP Java SDK, and protocol revision have been cross-checked.
- [ ] Using the correct `spring-ai-starter-mcp-server-webmvc`; not confusing client and server starters.
- [ ] `protocol: STREAMABLE` is supported by both server and client, not confused with `SSE`, `STATELESS`, or `MODERN`.
- [ ] MCP endpoint, context path, port, and gateway route match the actual URL.
- [ ] `@Tool` is registered via `ToolCallbackProvider` and appears in `tools/list`.
- [ ] Successfully tested `initialize`, `tools/call`, validation, and business errors.
- [ ] For resources/prompts, verified `resources/read` and `prompts/get` separately if used.
- [ ] HTTPS, authentication, authorization, origin/CORS/CSRF, and access restrictions are properly configured.
- [ ] Server/backend enforces timeouts, concurrency limits, input/output sizes, and side-effect controls.
- [ ] If the transport retains sessions, proxies/replicas handle sessions by design.
- [ ] `ChatClient` receives appropriate tool callbacks without exposing tools beyond user permissions.
- [ ] Tests cover invalid input, invalid method, insufficient permissions, backend errors, timeouts, and transport disconnects.
- [ ] Logs/traces aid layer-by-layer debugging without leaking tokens or sensitive data.

## Conclusion

Spring AI WebMVC MCP Server enables exposing Java capabilities through a unified HTTP endpoint. Successful deployment requires combining the **right starter/versions**, **Streamable HTTP with a compatible protocol revision**, **`ToolCallbackProvider` registration**, **an MCP Client capable of discovery and invocation**, and **securing both the HTTP endpoint and business permissions**. When connecting further to `ChatClient`, verify the entire path from the model's request to the tool and back to the final answer.

### References

- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html).
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html).
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html).
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/).
- [MCP Specification — Transports](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports).
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools).
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/).

When consulting reference documentation, select the **exact Spring AI and MCP protocol versions of your project**, as server property names, protocol versions, and transport capabilities may change between releases.
