# Configuring a Streamable HTTP Server with WebFlux

In the **Deploying an MCP Server over HTTP** chapter of the **SPRING_AI_MCP** module, we build an **MCP Server using Spring WebFlux and Streamable HTTP**. The server exposes an order lookup tool, receives MCP requests over an HTTP endpoint, exchanges JSON-RPC messages with an MCP Client, and establishes security, observability, and testing measures before production operation.

Spring AI implements the **Model Context Protocol (MCP)** so AI applications can access **tools**, **resources**, and **prompts** through a unified contract. Configuring the server is half of the integration: the MCP Client connects to the server, while `ChatClient` in the host application can use tool callbacks to forward model-suggested calls to the MCP Server. **Streamable HTTP** defines the MCP transport path; it does not replace the AI model provider's API and does not automatically grant access to business resources.

> **Version scope:** Examples use dependency and property conventions familiar from **Spring AI 1.x** combined with the corresponding MCP Java SDK. Artifact names, `protocol` property values, default endpoints, and configuration APIs may differ between releases. When using code in your project, always check the exact BOM, release notes, and installed starters. All URLs, order IDs, and credentials in this lesson are illustrative data.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain the **Streamable HTTP** message flow and why to choose **WebFlux** for a networked MCP Server.
2. Select appropriate dependencies, create a Spring Boot WebFlux application, and configure server name, version, transport, and endpoint.
3. Register `@Tool` via `ToolCallbackProvider` so the server exposes `tools/list` and handles `tools/call`.
4. Distinguish **synchronous tool callbacks**, **WebFlux reactive HTTP**, and asynchronous tasks in the backend.
5. Verify `initialize`, `notifications/initialized`, `tools/list`, and `tools/call` per the MCP protocol.
6. Connect a Spring AI MCP Client to an HTTP endpoint, then supply authorized tool callbacks to `ChatClient`.
7. Determine how to handle sessions, streaming, TLS, authentication, authorization, timeouts, and communication errors.
8. Design tests to ensure the server behaves properly when connections drop, parameters are invalid, or tools fail.

## 2. WebFlux MCP Server Architecture

Streamable HTTP uses **HTTP as the transport for MCP messages**. The MCP Client sends JSON-RPC to an MCP endpoint; the server may reply with a JSON response or a **Server-Sent Events (SSE)** stream as appropriate for the protocol version and implementation. Accepting requests, returning responses, and managing streams belong to the transport; what the tool does belongs to business logic.

```mermaid
flowchart LR
    U[User] --> H[Host Application / ChatClient]
    H --> M[ChatModel]
    H --> C[Spring AI MCP Client]
    C -->|HTTPS: Streamable HTTP| W[Spring WebFlux MCP Server]
    W --> P[MCP Protocol Handler]
    P --> T[ToolCallbackProvider]
    T --> B[OrderTools]
    B --> D[(Order Data)]
```

Three layers to distinguish:

- **Spring WebFlux:** the web server and HTTP/reactive processing pipeline. It provides request ingestion, response handling, and streaming, typically on Reactor Netty.
- **Spring AI MCP Server starter + MCP Java SDK:** maps endpoints into the MCP lifecycle, initializes sessions, parses JSON-RPC, advertises capabilities, and dispatches calls to tool/resource/prompt handlers.
- **Business service:** validates parameters and permissions, accesses data, and returns results for the tool.

When an MCP Client connects, it typically performs `initialize`, completes initialization, and discovers capabilities such as `tools/list`. Only then does the host decide which tools to provide to the model. WebFlux does not automatically inject all resources and prompts into the `ChatClient` context window.

### 2.1. How Streamable HTTP Differs from Legacy HTTP+SSE

| Criterion | Streamable HTTP | Legacy HTTP+SSE |
|---|---|---|
| Primary MCP communication | Client sends JSON-RPC messages over HTTP, typically `POST` to a single MCP endpoint | Separate SSE connection channel and message-posting path under the legacy transport |
| Responses | Can be `application/json` or `text/event-stream` depending on the case | Relies on the legacy transport's SSE/HTTP mechanism |
| Sessions and streaming | Depends on MCP version and server mode | Depends on legacy implementation |
| New deployments | Usually the option to evaluate first | Used when compatibility with legacy servers/clients is required |

Do not treat Streamable HTTP as “one REST endpoint per tool”. `tools/call` is an **MCP method** inside JSON-RPC sent to the shared MCP endpoint. Likewise, do not equate Streamable HTTP with HTTP+SSE merely because both can use SSE.

## 3. Preparing Environment and Dependencies

To build the illustrative server, you need:

- Java and a Spring Boot version compatible with your chosen Spring AI version.
- A Spring Boot project with the **MCP Server WebFlux starter** dependency—do not accidentally use the MCP Client starter for the server role.
- Network access to the HTTP endpoint from a compatible MCP Client.
- A business class providing the tool; the example uses static data so no real database connection is needed.
- Appropriate security configuration when remote users are involved.

### 3.1. Maven

Key part of `pom.xml`:

```xml
<properties>
    <!-- Replace with a Spring AI version tested with Spring Boot. -->
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-ai.version>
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
        <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
    </dependency>
</dependencies>
```

This snippet extracts only the **relevant dependencies**, not a full project-initialization POM. In Spring AI lines that use the artifact above, the starter integrates MCP Server with WebFlux; the required WebFlux dependencies are typically managed by the starter. If your project selects another release, verify the supported artifacts and dependencies for that release.

**You do not need a model provider just to run an MCP Server.** The `lookup_order` tool can receive requests and query a database without ever calling an LLM. The model provider belongs to the **host** application, where `ChatClient` decides to invoke the tool.

### 3.2. Illustrative Source Structure

```text
orders-mcp-server/
├── pom.xml
└── src/
    └── main/
        ├── java/example/mcp/
        │   ├── OrdersMcpServerApplication.java
        │   ├── OrderTools.java
        │   └── McpToolsConfiguration.java
        └── resources/
            └── application.yml
```

This is the structure of a **standalone server application**. Another application can use the MCP Client starter to connect to this server.

## 4. Configuring the Streamable HTTP Endpoint

### 4.1. application.yml

Illustrative configuration for a Spring AI release line supporting the `server.protocol` and `server.streamable-http.mcp-endpoint` properties:

```yaml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: ${MCP_SERVER_PORT:8080}
```

Explanation of entries:

| Property | Meaning |
|---|---|
| `spring.ai.mcp.server.name` | Server name sent to clients in initialization metadata |
| `spring.ai.mcp.server.version` | Server application version, **not** the MCP protocol version |
| `spring.ai.mcp.server.type` | Synchronous or asynchronous server registration/execution style per starter/SDK |
| `spring.ai.mcp.server.protocol` | Selects protocol/transport variant if the starter version supports `STREAMABLE` |
| `spring.ai.mcp.server.streamable-http.mcp-endpoint` | MCP endpoint path, e.g., `/mcp` |
| `server.port` | HTTP port of the Spring Boot application |

**Important:** Exact configuration keys may change across versions. Before assuming the endpoint is `/mcp`, verify that Spring Boot has actually mapped the handler using the configuration of your starter version. If your starter supports a dedicated **stateless** mode, that is a state-management option; do not assume `STATELESS` and `STREAMABLE` are interchangeable across all versions.

Do not set `stdio: true` in an application deployed as an HTTP server just to enable MCP. `stdio` is a different transport with strict constraints on stdout and startup behavior.

### 4.2. Separating Configuration by Environment

In local development, use port `8080` and loopback addresses. For networked environments, use an ingress or API gateway, HTTPS, and secret injection; avoid hard-coding credentials into `application.yml`.

Example variables:

```text
MCP_SERVER_PORT=8080
MCP_PUBLIC_BASE_URL=https://mcp.example.internal
MCP_AUTH_ISSUER=https://identity.example.internal/realms/commerce
```

`MCP_PUBLIC_BASE_URL` and `MCP_AUTH_ISSUER` in this listing are **application/infrastructure-defined variables**, not properties automatically recognized by the Spring AI MCP starter by default. If you use them, map them into your actual gateway/Spring Security configuration.

Do not treat `server.port` as sufficient to expose a service safely. Bind addresses, firewalls, load balancers, and TLS must be configured for the target network.

## 5. Creating the Spring Boot Application

Create the startup class:

```java
package example.mcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersMcpServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersMcpServerApplication.class, args);
    }
}
```

This class starts the Spring context. Both the WebFlux and MCP Server starters must be present with valid configuration for the MCP endpoint to be registered. `@SpringBootApplication` alone exposes no capabilities; you must register tools/resources/prompts.

### 5.1. Writing the Order Lookup Tool

Create `OrderTools.java`:

```java
package example.mcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    @Tool(
        name = "lookup_order",
        description = "Look up order status by ID; does not modify data"
    )
    public String lookupOrder(
        @ToolParam(
            description = "Order ID formatted as DH-1001"
        ) String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-\\d{4}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        if (!"DH-1001".equals(orderId)) {
            return "{\"orderId\":\"" + orderId
                    + "\",\"status\":\"NOT_FOUND\"}";
        }

        return """
            {
              "orderId": "DH-1001",
              "status": "DELIVERED",
              "deliveredAt": "2026-11-10"
            }
            """;
    }
}
```

The method annotated with `@Tool` has a clear name and description to help clients/models understand how to use it. `@ToolParam` supplies parameter metadata. **Validation of `orderId` must live on the server**, rather than relying solely on the tool description or JSON Schema on the model side.

The code returns a JSON string for readability. In real projects, you can return DTOs/records and structured data if supported by your Spring AI/MCP SDK version, while controlling serialization and sensitive fields. With real data, you must check **user permissions on each order**, because knowing an order ID does not mean being authorized to read that order.

### 5.2. Registering ToolCallbackProvider

Create `McpToolsConfiguration.java`:

```java
package example.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbackProvider(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(orderTools)
            .build();
    }
}
```

The `ToolCallbackProvider` bean lets the starter discover tools from `@Tool` methods and expose them via the MCP Server. This step is distinct from declaring `@Component`: a Java bean alone is not guaranteed to appear in the MCP catalog without version-appropriate callback registration.

**Success criteria:** when a client calls `tools/list`, the catalog includes `lookup_order` with a matching `inputSchema`, and when calling `tools/call` with `orderId=DH-1001`, the handler returns status `DELIVERED`.

### 5.3. If the Server Needs Resources or Prompts

An MCP Server can also expose:

- Resource `policy://returns/v1` so clients can read policies via `resources/read`.
- Prompt `reply_about_return` so clients can retrieve response templates via `prompts/get`.

These capabilities must be registered separately using the MCP Java SDK resource/prompt APIs or the corresponding Spring AI mechanism in your version. **`@Tool` and `ToolCallbackProvider` only cover tools**; they do not create resources or prompts automatically.

In this lesson's hands-on steps, a single tool is enough to verify the HTTP transport. You can later expand to resources and prompts without changing Streamable HTTP fundamentals.

## 6. Understanding WebFlux Reactive Execution Model

**WebFlux** can accept HTTP requests and provide response streams using a reactive model. However, **an MCP Server using WebFlux does not mean every tool is non-blocking**.

Distinguish between:

1. **Reactive transport:** the HTTP server can handle many connections and streams without holding a blocked thread per I/O-waiting connection.
2. **Synchronous tool callback:** for example, `lookupOrder(String)` returning `String`; this logic runs under the sync callback mechanism supported by the starter/SDK.
3. **Tool performing blocking I/O:** for example, calling synchronous JDBC or a synchronous HTTP client inside the callback. If executed on the event loop, blocking operations can severely degrade throughput.
4. **Asynchronous tool:** some SDKs/starters allow registering reactive/async handlers; exact registration depends on the version.

If a real tool needs to call a slow API, pick the mechanism matching the callback type and runtime. For blocking operations, consider offloading from the event loop onto a bounded executor/scheduler or using reactive drivers/clients where appropriate. **Do not arbitrarily mix `SYNC`, `ASYNC`, and `Mono` just because WebFlux is used.**

### 6.1. Shared Resources and Backpressure

An MCP Server may need to serve many MCP Clients concurrently. A handler querying a database needs:

- Timeouts and connection pool limits.
- Concurrency limits per tool/user/tenant.
- Reasonable maximum request/response sizes.
- Cancellation/load-shedding behavior when clients disconnect.
- Separate retry policies for read-only vs. side-effecting operations.

Reactive transport helps handle streams efficiently, but **it does not automatically cap CPU, database queries, or external API calls**. Safe scaling requires load measurement and business-level limits.

## 7. Testing the Streamable HTTP Protocol

### 7.1. Connection Initialization

MCP uses **JSON-RPC 2.0**. Before calling tools, the client must negotiate the version and capabilities via `initialize`, then send `notifications/initialized` as appropriate.

Illustration of a low-level HTTP request with cURL; the example assumes the server is listening at `http://localhost:8080/mcp` and supports version `2025-06-18`:

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
      "protocolVersion": "2025-06-18",
      "capabilities": {},
      "clientInfo": {
        "name": "manual-smoke-test",
        "version": "1.0.0"
      }
    }
  }'
```

A successful response contains `protocolVersion`, `capabilities`, and `serverInfo`. Depending on transport mode and version, the server may send results as **JSON** or **SSE**; do not force every response to parse as plain JSON if the header is `text/event-stream`.

For session-based servers, the initialization response may include a header such as `Mcp-Session-Id`. The client must retain and echo the ID as required by the server. In stateless mode, this header may be absent. **Do not fabricate a session ID** or reuse an ID from another session.

### 7.2. Completing Initialization and Sending the Version

Next, the client sends the `notifications/initialized` notification, without an `id`:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

In Streamable HTTP, subsequent requests may require these headers:

```text
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-06-18
Mcp-Session-Id: <actual value from initialize response, if any>
```

Header names and requirements depend on the negotiated protocol version. In modern Streamable HTTP implementations, the client must send the appropriate protocol version header after initialize and the session ID when required by the server. **Do not mix arbitrary versions simultaneously**; both sides must agree on one supported MCP version.

A valid notification may be acknowledged by the server with an HTTP status code containing no JSON-RPC result, such as `202 Accepted`. This differs from a JSON-RPC request that carries an `id` and expects a result or error.

### 7.3. Listing Tools

After the handshake, the MCP Client can send:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "lookup_order",
        "description": "Look up order status by ID; does not modify data",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

This is a **shortened** example: the actual schema generated by `ToolCallbackProvider`/SDK may contain additional metadata. If the server returns `nextCursor`, the client must continue calling `tools/list` with `params.cursor` until all pages are retrieved. Do not stop merely because the first page already contains `lookup_order`.

### 7.4. Calling a Tool

The client sends next:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    }
  }
}
```

A successful result may contain:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-1001\",\"status\":\"DELIVERED\",\"deliveredAt\":\"2026-11-10\"}"
      }
    ],
    "isError": false
  }
}
```

This is an illustrative response shape. Some SDKs/MCP versions support `structuredContent` or other content types; the client must parse according to the **actual schema received** instead of assuming every tool returns a JSON string.

### 7.5. How to Perform a Reliable Smoke Test

Using **MCP Inspector or a compatible MCP Java SDK Client** is simpler than chaining manual cURL requests, because the client handles handshake, version, sessions, and streaming. If testing with cURL, you must forward valid version/session headers yourself and distinguish JSON responses from SSE.

Sensible test sequence:

1. Start the server and confirm the process is running and the HTTP route is ready.
2. Send `initialize`; verify server metadata and capabilities.
3. Send `notifications/initialized` using the compatible flow.
4. Send `tools/list`; confirm `lookup_order` appears and the schema includes `orderId`.
5. Send `tools/call` with a valid ID, a malformed ID, and a non-existent ID.
6. Stop the server or induce a controlled timeout; verify the client reports a clear error.

Seeing HTTP `200 OK` alone does not prove the entire MCP flow works; you must check the **JSON-RPC result**, tool content, and error behavior.

## 8. Connecting from a Spring AI MCP Client

In the **host** application (another Spring Boot application), use an MCP Client starter compatible with Spring AI/MCP Server. Example configuration for a synchronous client connecting via Streamable HTTP:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders-http:
              url: ${ORDERS_MCP_URL:http://localhost:8080/mcp}
```

In production, supply `ORDERS_MCP_URL` from external configuration, preferring `https://` and proper authentication. For token/OAuth-protected servers, the client must attach credentials through the transport/security mechanism supported by the **SDK version in use**. Never treat the model provider's API key as an MCP Server access token.

### 8.1. Wiring Tools into ChatClient

When the MCP Client integration provides a `ToolCallbackProvider` containing discovered tools, the host can register them:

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
        ToolCallbackProvider mcpToolCallbacks
    ) {
        return builder
            .defaultSystem(
                "Use only verified tool data; "
                + "if the tool fails, clearly state there is insufficient data."
            )
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

The example assumes the application already has a `ChatClient.Builder` bean from the model provider and **exactly one matching provider**, or selects the provider via a qualifier. This snippet only illustrates the integration point; beans may be constructed differently depending on your Spring AI configuration.

A single usage turn might proceed as follows:

```mermaid
sequenceDiagram
    actor User as User
    participant Host as Spring AI Host
    participant Model as ChatModel
    participant Client as MCP Client
    participant Server as WebFlux MCP Server

    User->>Host: Ask status of DH-1001
    Host->>Model: Prompt + allowed tool definitions
    Model-->>Host: Call lookup_order(DH-1001)
    Host->>Client: Tool callback
    Client->>Server: HTTP tools/call
    Server-->>Client: JSON-RPC result / SSE response
    Client-->>Host: Tool result
    Host->>Model: Tool result
    Model-->>Host: Answer
    Host-->>User: Verified order status
```

**Remember:** `ChatClient` governs how the application uses tool callbacks. **Resources** (`resources/read`) and **prompts** (`prompts/get`) require separate selection/retrieval logic on the host; they do not appear automatically just because HTTP transport is enabled.

## 9. Securing the HTTP MCP Server

An HTTP MCP Server can be accessed by multiple applications; security must be designed from initial deployment, not only when exposed to the public Internet.

### 9.1. Mandatory Boundaries

| Control Point | What to Do |
|---|---|
| Network endpoint | Use HTTPS at the gateway/server in sensitive environments; restrict network access, hostnames, and caller origins |
| Authentication | Verify MCP Client identity using a compatible mechanism, such as OAuth/JWT or service identity when supported |
| Authorization | Check user/tenant and business permissions on **every** `tools/call` or `resources/read` |
| Origin | Validate the `Origin` header where applicable to mitigate DNS rebinding attacks; CORS does not replace authentication |
| Session | Bind sessions to the appropriate context; never confuse a session ID with access authorization |
| Input data | Limit JSON size, validate schemas, and sanitize tool URIs/parameters |
| Output data | Mask sensitive data and never return tokens/secrets to the model |
| Load limits | Enforce rate limits, concurrency caps, timeouts, and resource quotas per user/tenant |

**The Spring AI MCP starter does not replace Spring Security or business authorization rules.** If using Spring Security WebFlux, configure the appropriate reactive filters, such as `SecurityWebFilterChain` and resource server authentication per your architecture. Access control rules must cover the exact MCP endpoint, including all HTTP methods supported by the transport.

### 9.2. Notes on Authentication and Reactor Context

An MCP Server can serve multiple clients concurrently. A singleton `@Tool` bean does not automatically know **which end user** invoked the tool; requests may arrive through a gateway or an MCP Client acting on behalf of a host. If a tool needs to read data scoped by user/tenant:

1. Authenticate requests at the HTTP/transport layer.
2. Propagate identity and permission scopes down to tool execution.
3. Enforce authorization on business objects in the backend.
4. Never trust `orderId`, `tenantId`, or username supplied by the model as proof of authorization.
5. Test context propagation when using reactive/asynchronous code; avoid relying on global variables or `ThreadLocal` without proper context propagation.

The `lookup_order` example in this lesson uses mock data solely for illustration. In production, format validation like `DH-1001` cannot substitute for order-level authorization checks.

### 9.3. Watch Out for Logging, Prompt Injection, and Side-Effecting Tools

Tool descriptions, resource contents, and MCP results can still carry **untrusted data**. The host must never elevate such content into system instructions. On the server, enforce permissions and validation even when the model is expected to “only call valid tools”.

For mutating tools such as `cancel_order`, `issue_refund`, or `create_payment`, require confirmation mechanisms, authorization, and **idempotency**. When a network timeout occurs, the client may not know whether the server completed the operation; unconditional retries can cause duplicate execution.

Never write verbatim `Authorization` headers, access tokens, session IDs, personal data, or full sensitive tool responses into production logs. Log only observability details sufficient for troubleshooting and authorized auditing.

## 10. Sessions, SSE, and Reverse Proxy Infrastructure

Streamable HTTP does not mean every call holds a dedicated TCP connection from start to finish. Understand that **protocol sessions** and **transport connections** are distinct concepts.

### 10.1. Stateful and Stateless Sessions

- For session-managing servers, the `initialize` phase may issue a session ID; the client echoes it on subsequent requests, and the server may terminate sessions via the protocol.
- For properly implemented and supported stateless servers, there may be no session ID for the client to store.
- When a load balancer distributes requests across multiple replicas, stateful servers need shared/accessible state or appropriate routing affinity.
- If a session expires or the server restarts, the client must re-initialize per protocol guidance and refresh capabilities/tools if needed.

**Do not inject a session header** when the server did not issue one; never reuse a session ID across users/tenants or across new sessions.

### 10.2. SSE Streaming and Proxies

If the server responds with `text/event-stream`, the proxy must allow streaming and avoid buffering responses until the request completes. Check:

- Gateway and load balancer idle/read timeouts.
- Connections dropped during long-running handlers.
- Request recovery/cancellation when a client disconnects.
- Actual status codes and content types.
- HTTP connection pools, keep-alive, and connection limits.
- Resumption mechanisms if genuinely supported by server, client, and protocol version.

Do not assume every MCP request opens a long-lived stream, or that every client supports resumption. Streaming behavior, notification handling, and session management depend on the actual protocol version and SDK.

## 11. Common Errors

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `404 Not Found` at `/mcp` | Wrong endpoint, property/version mismatch, gateway path rewrite | Inspect registered MCP routes, actual URL, ingress |
| `405 Method Not Allowed` | Wrong HTTP method sent for the endpoint/transport | Check HTTP methods supported by the MCP version |
| `400 Bad Request` | Missing or invalid JSON-RPC/headers/version/request | Check `Content-Type`, `Accept`, JSON schema, headers |
| `401 Unauthorized` | Missing, expired, or invalid credentials | Check authentication layer and token injection |
| `403 Forbidden` | Insufficient permissions or blocked by Origin/security policy | Check user/tenant, Origin, and secret-redacted security logs |
| `406 Not Acceptable` or media type error | Incompatible `Accept` header, proxy header modification | Ensure client accepts the response media types used by transport |
| `tools/list` is empty | Missing `ToolCallbackProvider`, unregistered tool, permission filtering | Check beans, starter, and capabilities |
| Tool schema differs from expected | Different annotation metadata, SDK/version, or converter | Inspect the actual published `inputSchema` |
| Tool returns data error | Invalid `orderId` or backend failure | Distinguish JSON-RPC errors from tool result `isError` |
| SSE terminates unexpectedly | Proxy buffering/timeout, network drop, server error | Measure streams, timeouts, connections, and distributed logs |
| Slow requests under load | Blocking handler running on wrong context, pool exhaustion | Profile event loop, database pool, concurrency |
| Errors after scaling replicas | Session state not handled consistently | Check session IDs, load balancer, and state store |
| `ChatClient` does not call tool | Model does not support tool calling or host omitted callbacks | Check model provider, callback registration, prompt |

Do not interpret HTTP-layer errors as if they were always `@Tool` bugs; first determine whether the request reached the MCP handler, passed the handshake, and entered business logic.

## 12. Observability, Performance, and Operations

Collect metrics across **three layers**:

1. **HTTP transport:** request counts, HTTP status codes, processing latency, stream lifetime, timeouts, and disconnect errors.
2. **MCP protocol:** `initialize` duration, listed tool count, `tools/call` count, JSON-RPC/session error rates, and capability changes.
3. **Business tools:** per-tool latency, backend call timeouts, validation errors, authorization denials, concurrency limits, and failure rates.

Use correlation IDs/trace IDs where supported across layers to link a request from host to server and backend. However, **never log secrets or full tool payloads** merely for observability convenience.

### 12.1. Cold Starts and Warm Requests

In real measurements, separate:

- Server startup time until ready to serve HTTP.
- Time for the MCP Client to initialize a session and call `tools/list`.
- `tools/call` latency on an already established connection.
- Time the real tool spends querying a database or API.
- Model processing time before and after the tool call (belongs to the host, not the WebFlux server).

Measure p50, p95, and p99 to uncover slow requests caused by networking, pools, backends, or streaming. WebFlux helps handle many connections, but it does not automatically speed up business queries. For blocking tools, evaluate thread pools and resources rather than simply increasing concurrency.

### 12.2. Readiness and Liveness

For production deployments, distinguish:

- **Liveness:** the process/server is still running.
- **Readiness:** the application is ready to accept requests and essential dependencies meet policy.
- **MCP protocol health:** a client can complete `initialize`, discover capabilities, and invoke a safe health/test tool if needed.

An HTTP health check returning `200` does not guarantee business tools work. Spring Boot Actuator can be integrated according to operational policy, but **do not expose all Actuator endpoints to every user**.

## 13. Testing the WebFlux MCP Server

A minimal test suite should use a compatible MCP Client to interact directly with the HTTP endpoint, in addition to unit tests for `OrderTools` logic.

| ID | Scenario | Expected Outcome |
|---|---|---|
| W01 | Boot with WebFlux starter and Streamable HTTP config | Real MCP endpoint is registered |
| W02 | `initialize` with supported version | Returns accurate `serverInfo` and capabilities |
| W03 | `notifications/initialized` after handshake | Server accepts without requiring a result like an ID-bearing request |
| W04 | `tools/list` | Contains `lookup_order` and `orderId` schema |
| W05 | `tools/call` with `DH-1001` | Returns status `DELIVERED` |
| W06 | `tools/call` missing `orderId` | Returns contract-compliant error/failed result without crashing the server |
| W07 | `tools/call` with non-existent ID | Returns `NOT_FOUND` as designed |
| W08 | Unauthenticated request on protected endpoint | Rejected without leaking sensitive details |
| W09 | Tenant lacking permission to access an order | Backend denies even though the tool appears in the catalog |
| W10 | Stateful server loses or expires session | Client handles error and re-initializes cleanly |
| W11 | Proxy cuts SSE stream mid-flight | Client receives error/interruption rather than reporting false success |
| W12 | 50–100 simulated concurrent clients | Load limits and p95 metrics hold without starving the event loop |
| W13 | Server returns paginated tool catalog | Client traverses `nextCursor` completely |
| W14 | Side-effecting tool times out after processing | No blind retry causing duplicate execution |

**Testing with `WebTestClient`** is useful for verifying WebFlux HTTP routes/statuses/headers, but an end-to-end MCP test should include an **MCP Java SDK Client or MCP Inspector** to verify protocol flow, sessions, and real tool execution.

### 13.1. Self-Check Practice Steps

1. Create a server project with `spring-ai-starter-mcp-server-webflux` and configure `protocol: STREAMABLE` per your version.
2. Implement `OrderTools` and the `ToolCallbackProvider` bean.
3. Start the application and verify the server listens on the expected port and path.
4. Connect a compatible MCP Client, complete initialization, and read `tools/list`.
5. Call `lookup_order` with `DH-1001`, then test malformed and non-existent IDs.
6. Place the server behind a reverse proxy in a test environment; verify `Content-Type`, `Accept`, SSE, timeouts, and sessions if used.
7. Add appropriate endpoint protection, verifying credentials and authorization before opening access to other hosts.
8. Configure a Spring AI MCP Client application and verify `ChatClient` invokes only authorized tools.
9. Simulate network failures, tool timeouts, or server restarts, ensuring the host reports honestly and bounds retries.

## 14. Scenario Exercise

**Scenario:** A company runs three AI assistants in separate Spring Boot services. All three need the `lookup_order` tool via a shared MCP Server. The MCP Server uses WebFlux, runs across multiple replicas, and an API gateway terminates TLS. After scaling up to four replicas, several MCP Clients report invalid sessions; meanwhile, queries for another tenant's orders occasionally return data.

**Analysis requirements:**

- Why can **session errors** occur when requests land on different replicas? Propose stateful or stateless operating approaches compatible with the SDK/server.
- At which layers should **authentication and authorization** be placed? How should the tool determine the true principal/tenant instead of trusting model-supplied parameters?
- What happens when a tool executes blocking JDBC directly on the WebFlux event loop? Propose mitigation and impact measurement.
- When a client times out after calling a side-effecting tool, what must happen before retrying?
- Which metrics should be measured to separate gateway errors, MCP protocol errors, and backend query errors?

**Completion criteria:** the solution clearly separates HTTP transport / MCP protocol / tool handler boundaries; resolves session, authentication, and authorization issues; prevents the model from bypassing data permissions; and includes practical verification steps after deployment changes.

## 15. Key Principles to Remember

- Use the **Spring AI MCP Server WebFlux starter** and configure **Streamable HTTP** compatible with your actual Spring AI/MCP Java SDK version.
- MCP Clients typically talk to an endpoint such as `/mcp` using **JSON-RPC** messages; **`tools/list` and `tools/call` are MCP methods**, not standalone REST routes.
- Register `@Tool` through `ToolCallbackProvider` to export tools; resources and prompts require separate registration mechanisms.
- **WebFlux reactive transport** does not automatically make backend/tool handlers non-blocking. Blocking tools must have properly managed threads and resources.
- Verify **handshake, protocol version, headers, sessions, and JSON/SSE responses** using a compatible MCP Client.
- Production requires **TLS, authentication, per-user/tenant tool authorization, load limits, and error observability**; the transport grants no permissions on its own.
- Measure and test disconnects, timeouts, error callbacks, paginated catalogs, and duplicate-call risks before putting the server into multi-user service.

**Self-check question:** A WebFlux MCP Server returns `HTTP 200` when the client calls the endpoint, yet `ChatClient` cannot find the `lookup_order` tool. What should you check? **Answer:** verify the MCP handshake succeeded, the `tools` capability is advertised, the `ToolCallbackProvider` bean is registered, `tools/list` returns all pages, the MCP Client uses the matching transport/version, and the host attached the appropriate tool callbacks to `ChatClient`. HTTP 200 alone does not prove complete tool discovery.
