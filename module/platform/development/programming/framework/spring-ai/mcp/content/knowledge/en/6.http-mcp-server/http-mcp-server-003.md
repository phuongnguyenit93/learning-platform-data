# MCP Endpoint Routing and Checking Content-Type with Accept

## Lesson Objectives

In the **Deploying an MCP Server over HTTP** chapter of the **SPRING_AI_MCP** module, we clarify a group of errors that frequently appear when moving from an MCP Server over STDIO to an MCP Server served over HTTP: **the client calls the right tool, yet hits the wrong endpoint, uses the wrong HTTP method, or fails to send the right content-negotiation headers**.

After completing this lesson, you will be able to:

- Identify the **MCP endpoint**, distinguishing the protocol path from business REST paths and from legacy transport SSE endpoints.
- Explain the distinct roles of the **`Content-Type`** and **`Accept`** request headers, as well as the response `Content-Type` in **Streamable HTTP**.
- Analyze the `POST`, `GET`, and `DELETE` handling paths of an MCP endpoint without assuming every method must be supported by the server.
- Configure a Spring AI MCP Server over HTTP, register a tool, and determine the URL the client must connect to.
- Use `curl` to verify session initialization, call `tools/list`, receive JSON or an SSE stream, and identify 400/401/403/404/405/406/415 error groups.
- Verify routing through a reverse proxy, CORS, authentication, sessions, and response stream continuity in real deployments.

The focus of this lesson is the **HTTP contract around the MCP Server**. Specific Spring AI starter names, configurations, and behaviors may vary across releases; you must use a compatible combination of Spring Boot, Spring AI, and MCP SDK versions. The messages in the examples illustrate the syntax of a specific MCP protocol version and do not claim to represent the latest version.

## 1. MCP over HTTP Is Not an Arbitrary REST API

The **Model Context Protocol (MCP)** defines a contract for AI applications to discover and use **tools, resources, and prompts**. When using **Streamable HTTP**, business payloads remain wrapped in **JSON-RPC** messages; HTTP is the transport layer providing URLs, methods, request/response headers, connections, and optionally **Server-Sent Events (SSE)** streams.

For example, a `lookup_order` tool is an MCP capability. The client does not automatically send:

```http
GET /orders/ORD-1001 HTTP/1.1
```

Instead, the client typically sends a JSON-RPC request to the **MCP endpoint**, such as:

```http
POST /mcp HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"lookup_order","arguments":{"orderId":"ORD-1001"}}}
```

In this case, **`/mcp` is a protocol address**, while `tools/call` and `lookup_order` are the MCP method name and tool name inside **the JSON-RPC body**. Do not create extra URLs like `/mcp/tools/call` or `/mcp/lookup_order` if the framework does not expose such routes.

### Connection Point Diagram

```mermaid
flowchart LR
    U["User"] --> H["Host application<br/>ChatClient"]
    H --> C["Spring AI MCP Client"]
    C -->|"HTTP POST /mcp<br/>JSON-RPC"| E["MCP endpoint"]
    C <-->|"HTTP GET /mcp if supported<br/>SSE events"| E
    E --> S["Spring AI MCP Server"]
    S --> T["ToolCallbackProvider"]
    T --> B["Tool / business service"]
    S --> R["Resources / Prompts"]
    E -.-> P["Spring Security, reverse proxy,<br/>Origin, session, logging"]
```

A Streamable HTTP endpoint can serve multiple kinds of MCP requests. The **HTTP router** selects the handler by path, method, and transport conditions; the **MCP server** reads the JSON-RPC payload and decides how to handle `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get`, or other notifications.

### Three Boundaries to Distinguish

| Layer | What Must Be Right | Error Example |
| --- | --- | --- |
| HTTP routing | Scheme, host, port, path, method, and proxy configuration. | Client calls `/api/mcp` while server exposes `/mcp` → 404. |
| HTTP content negotiation | Request `Content-Type` and client `Accept` compatible with the endpoint's handling. | `POST` with `Content-Type: text/plain` or `Accept` missing required response media types. |
| MCP contract | Valid JSON-RPC, protocol version, capabilities, session, tool name, and schema. | HTTP succeeds, but `tools/call` invokes a non-existent tool. |

Therefore, HTTP 200 or 202 **does not prove on its own** that a business tool operation succeeded. You must examine the JSON-RPC content, error details, session state, and tool result.

## 2. `Content-Type` and `Accept` Do Two Different Jobs

These two headers are easy to confuse because both contain MIME types.

**`Content-Type` describes the format of the data being sent.** When a client sends JSON-RPC in the body of a `POST` request, the request `Content-Type` must specify **`application/json`**. When the server returns a JSON-RPC response as JSON, the corresponding response `Content-Type` is **`application/json`**. If the server returns an SSE stream, the corresponding response `Content-Type` is **`text/event-stream`**.

**`Accept` describes the response formats the client is capable of receiving.** For a **Streamable HTTP `POST` request**, the MCP client needs to advertise support for **both `application/json` and `text/event-stream`**:

```http
Accept: application/json, text/event-stream
```

The reason: after receiving a JSON-RPC request, the server may choose to return **a JSON response** or **an SSE stream** for the response and related events. The client must be ready to handle whichever valid form the server selects. The `Accept` value above **does not instruct the server to always return SSE**; it is the list of accepted media types.

### Quick Lookup Table by Data Direction

| Context | Header | Value to Check | Meaning |
| --- | --- | --- | --- |
| Client sends JSON-RPC via `POST` | Request `Content-Type` | `application/json` | Body is a JSON-encoded JSON-RPC message. |
| Client sends `POST` | Request `Accept` | `application/json, text/event-stream` | Client can receive a JSON or SSE response. |
| Server returns a JSON-RPC response | Response `Content-Type` | `application/json` | Response body contains a JSON-RPC object. |
| Server streams ongoing events | Response `Content-Type` | `text/event-stream` | Body is an SSE event stream; client reads incrementally. |
| Client opens `GET` for SSE if supported | Request `Accept` | `text/event-stream` | Client requests an SSE stream over GET. |
| Client sends bodyless `GET` | Request `Content-Type` | Usually unnecessary | There is no JSON request body to describe. |
| Client sends notification/response via `POST` | Request `Content-Type` and `Accept` | Same as normal POST | Server may return 202 Accepted with an empty body. |

**Do not apply the same rule to all HTTP methods.** The requirement “POST must accept JSON and SSE” differs from “GET must accept SSE”. In particular, adding `Content-Type: application/json` to a **bodyless GET** does not turn GET into a `tools/list` call.

### Header Variants to Understand Properly

HTTP media types are case-insensitive according to HTTP rules; header names are also case-insensitive. A response may include parameters such as `Content-Type: application/json; charset=utf-8`. Test assertions should compare **media types** via proper HTTP parsing rather than exact string matching against a hard-coded string that rejects valid parameters.

Still, when crafting manual test requests, send the exact baseline values required by the transport for easier diagnosis. Do not use `Accept: */*` as proof that a client explicitly advertised both JSON and SSE per the Streamable HTTP contract.

## 3. Which HTTP Methods Does a Streamable HTTP Endpoint Handle?

With Streamable HTTP, the server exposes an **MCP endpoint** that receives HTTP requests. The example path is `/mcp`; the concrete URL is determined by the application and deployment configuration.

| Method | Used For | Key Request/Response | Key Point |
| --- | --- | --- | --- |
| **`POST /mcp`** | Sending JSON-RPC requests, notifications, or responses from client to server. | JSON request body, `Content-Type: application/json`; Accept includes JSON and SSE. | For a JSON-RPC **request**, the server may reply with JSON or SSE. |
| **`GET /mcp`** | Opening an SSE stream sent by the server to the client **if supported by the server**. | Client sends `Accept: text/event-stream`; server may respond with `text/event-stream`. | If GET streaming is unsupported, the server may return **405 Method Not Allowed**; do not conclude the whole MCP server is broken. |
| **`DELETE /mcp`** | Requesting termination of an HTTP MCP session **if the server uses sessions and supports this operation**. | Typically carries `Mcp-Session-Id` when applicable. | Session termination support is optional; do not assume every server accepts DELETE. |
| **`OPTIONS /mcp`** | HTTP/CORS preflight in browser environments. | Handled by the HTTP/security/proxy layer depending on config. | Not an MCP JSON-RPC method; do not bind tool logic to OPTIONS. |

Specifically for **POST**, distinguish the message type in the body:

1. **JSON-RPC request** with `id` (e.g., `tools/list`): the server returns a valid response with **`application/json`** or **`text/event-stream`** according to transport behavior.
2. **JSON-RPC notification** (e.g., `notifications/initialized`): has no `id`, so there is no corresponding JSON-RPC response; the server may acknowledge with **HTTP 202 Accepted** and no body.
3. **JSON-RPC response sent from client to server** in supported flows: typically acknowledged appropriately by the server rather than treated as a new tool call.

Therefore, any test that **forces every POST to return HTTP 200 and a JSON body** will misdiagnose a properly implemented Streamable HTTP server.

### Basic Call Sequence

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant H as HTTP router / Security
    participant M as MCP Server
    participant T as Tool handler
    C->>H: POST /mcp: initialize (JSON, Accept JSON+SSE)
    H->>M: Forward valid JSON-RPC
    M-->>C: JSON or SSE: protocolVersion, capabilities, serverInfo
    Note over C,M: If server issues Mcp-Session-Id, client stores it for subsequent requests
    C->>H: POST /mcp: notifications/initialized
    H->>M: Notification
    M-->>C: HTTP 202, empty body
    C->>H: POST /mcp: tools/list
    H->>M: MCP request
    M-->>C: JSON or SSE: tools and inputSchema
    C->>H: POST /mcp: tools/call
    H->>M: tools/call(name, arguments)
    M->>T: Validate input, permissions, execute
    T-->>M: Tool result
    M-->>C: JSON or SSE: result / error
```

The diagram shows the **flow rules**, while exact status codes and session delivery depend on configuration/protocol version. A successful `initialize` must be handled according to the MCP version lifecycle negotiated by both sides.

## 4. Building an HTTP MCP Server with Spring AI

To illustrate, build a Spring Boot MCP Server exposing the `get_shipping_status` tool. The tool reads the status of an order; in a real system, permissions must be checked per user/tenant.

### Choosing the Starter

A Spring AI release line supporting MCP Server on Spring Web MVC typically provides a starter along the lines of:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

If using WebFlux, select the MCP Server starter compatible with the reactive stack instead of mixing both routing styles out of habit. For a complete build, the project must manage the right **Spring Boot version, Spring AI BOM**, and required release dependencies. The XML snippet above is only the dependency added to an existing Spring Boot POM.

**Distinction from the STDIO starter:** an HTTP server needs a web stack and HTTP endpoint; a STDIO server communicates over pipes. Merely changing `server.stdio` from `true` to `false` in an app without a web starter will not create a Streamable HTTP endpoint.

### Illustrative Configuration for Streamable HTTP

In some Spring AI releases supporting Streamable HTTP configuration, the setup may look like:

```yaml
server:
  port: 8080

spring:
  ai:
    mcp:
      server:
        name: shipping-mcp-server
        version: 1.0.0
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

This configuration expresses three choices: the server uses HTTP, the transport is **Streamable HTTP**, and the MCP endpoint is **`/mcp`**. **Property names and enum values must be confirmed against the Spring AI version in use.** Another version may have different defaults or configuration options; when applying it, check the actual endpoint registered by the starter after startup.

Do not add `spring.main.web-application-type: none` from STDIO configs into this HTTP application. Disabling the web application prevents the server from starting an HTTP listener on port 8080.

### Exposing the Tool

Java example:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class ShippingTools {

    private final ShippingService shipping;

    public ShippingTools(ShippingService shipping) {
        this.shipping = shipping;
    }

    @Tool(
        name = "get_shipping_status",
        description = "View shipping status of an order the caller is authorized to access"
    )
    public ShippingView getShippingStatus(
            @ToolParam(description = "Order ID, e.g., ORD-1001")
            String orderId) {

        if (orderId == null || !orderId.matches("ORD-[0-9]{4,12}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        // Enforce authorization in the service based on the authenticated principal.
        return shipping.findVisibleToCurrentCaller(orderId);
    }
}
```

`ShippingService` and `ShippingView` are hypothetical business classes. When building a real API, there must be authentication and reliable permission context propagation into `ShippingService`; never use a `userId` written by the model in a prompt as identity.

Registering the tool method with the MCP Server:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ShippingToolConfig {

    @Bean
    ToolCallbackProvider shippingToolCallbacks(ShippingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

The Spring AI MCP Server starter can expose configured callbacks via `tools/list`. HTTP routing and tool registration are **two separate concerns**: `POST /mcp` can respond while `tools/list` remains empty if callbacks are not registered or the server is misconfigured.

### Do Not Create a Conflicting REST Controller on the Same Route

Once the starter registers the `/mcp` MCP endpoint, avoid writing:

```java
// Do not create this endpoint manually to "try receiving tool calls".
@PostMapping("/mcp")
public Object handle(@RequestBody String json) {
    return "...";
}
```

A `@RestController` with a duplicate path/method can cause **route conflicts**, or worse, intercept requests before they reach the MCP transport handler. A plain REST controller returning a JSON string will not properly handle initialization, sessions, notifications, streaming, MCP errors, or header rules. To add capabilities, register **tool callbacks** or resources/prompts using the APIs supported by the MCP starter.

## 5. Testing Headers and Endpoints with curl

The goal of `curl` here is to **observe HTTP requests/responses** to spot routing and media-type errors. A real MCP Client/Inspector remains the recommended tool to test the entire JSON-RPC lifecycle and server functionality.

The examples below assume:

- The server is listening at **`http://localhost:8080/mcp`**.
- The endpoint supports **Streamable HTTP** and the illustrative protocol version **`2025-06-18`**.
- Running a local lab without OAuth; when authentication is enabled, a valid `Authorization` header must be included.
- Session values, protocol version, and response types must come from the **actual server response**. Never invent IDs or assume every server emits a session header.

### 5.1. Sending initialize with Correct Media Types

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl-lab","version":"1.0"}}}'
```

Options explained:

- `-i` displays the **status line and response headers** so you can inspect `Content-Type` and `Mcp-Session-Id` (if present).
- `-N` (no buffering) lets you observe SSE data in real time.
- `--data-binary` sends the raw illustrative JSON body; `Content-Type` must still be explicitly declared.
- The request includes **`Accept: application/json, text/event-stream`** because the server is allowed to reply with either JSON or SSE.

A valid result may be a JSON-RPC response with response `Content-Type: application/json`, or a streamed `text/event-stream` response, depending on server implementation and method. Illustrative JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{"listChanged":true}},"serverInfo":{"name":"shipping-mcp-server","version":"1.0.0"}}}
```

If the server uses stateful sessions, the `Mcp-Session-Id` header may appear in the initialize response. The client must retain and send that session ID on subsequent requests per transport rules. If **no** session ID is returned, do not fabricate one to add to requests.

**Note:** the example uses the version string `2025-06-18` to illustrate syntax. A server running another version may negotiate a different value or reject an unsupported version.

### 5.2. Completing Initialization

After receiving the initialize response, the client sends the `notifications/initialized` notification. With a stateful server, include the `Mcp-Session-Id` received in the previous step; when required by the protocol, also send the negotiated `MCP-Protocol-Version`.

Example **without session header**:

```bash
curl -i \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  --data-binary '{"jsonrpc":"2.0","method":"notifications/initialized"}'
```

If a session header is needed, add:

```http
Mcp-Session-Id: <server-issued-session-id>
```

Angle-bracket text is a placeholder; you must supply the **real ID**, not the literal placeholder in the request. For a notification, an **`HTTP 202 Accepted` response with an empty body** is normal. Do not require the server to return JSON with an `id` for a notification that inherently has no `id`.

### 5.3. Calling tools/list

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  --data-binary '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

In session-based systems, include `Mcp-Session-Id` from initialize. The returned tool list typically contains `get_shipping_status`, its description, and `inputSchema`. If you get 200 but an empty list, inspect callback provider configuration or tool publication permissions rather than assuming HTTP routing is broken.

### 5.4. Calling a Tool

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  --data-binary '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_shipping_status","arguments":{"orderId":"ORD-1001"}}}'
```

In production, attach appropriate authentication and the session ID if required by the server. **A valid `Content-Type` only ensures JSON-RPC is transmitted properly**; the server still validates tool existence, input schema, order access permissions, and business errors.

### 5.5. Checking GET According to Server Capabilities

```bash
curl -i -N \
  -X GET "http://localhost:8080/mcp" \
  -H "Accept: text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18"
```

If the server supports SSE over GET and requires a session, provide the real session ID. The response may keep the connection open with `Content-Type: text/event-stream`. Some servers **deliberately do not support GET streaming** and return `405 Method Not Allowed`; this can be valid transport behavior and does not mean `POST /mcp` is broken.

**Do not use `GET /mcp?method=tools/list` as a substitute for `POST` JSON-RPC.** Sending tool queries that way is not part of the standard Streamable HTTP contract.

## 6. Properly Receiving JSON or SSE Responses

Both response modes of Streamable HTTP serve the same purpose: delivering JSON-RPC content to the client. The difference lies in **HTTP framing and connection lifecycle**.

### Single JSON Response

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}
```

The client parses the body as a JSON-RPC response. If the body is a valid object but `id` does not match the request, that is a request/response correlation or implementation bug, not a media-type error.

### SSE Stream Response

A response looks like:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: message
data: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

```

The `event:`, `data:`, and blank lines form SSE framing. **Do not parse the entire SSE body with a single `JSON.parse(...)`** as though it were a plain JSON object. The client reads individual events and extracts the JSON-RPC payload from event data according to transport/SDK rules.

SSE also involves proxy buffering, idle timeouts, reconnection, and stream management. Merely adding `Accept: text/event-stream` does not guarantee the server will return SSE: **the actual response `Content-Type` dictates how to parse**.

### Header Diagnostic Table

| Request | Typical Expected Outcome | Explanation |
| --- | --- | --- |
| POST JSON body, Content-Type JSON, Accept JSON+SSE | Server processes JSON-RPC; may return JSON/SSE. | Standard invocation for Streamable HTTP. |
| POST JSON body but Content-Type text/plain | Likely rejected for wrong media type. | Change request Content-Type to application/json. |
| POST Accept only application/json | Client does not advertise SSE per contract. | Fix Accept to include both media types. |
| POST Accept only text/event-stream | Client does not advertise JSON per contract. | Fix Accept to include both media types. |
| GET with Accept text/event-stream | SSE if supported by server; or 405 if not. | No JSON body or Content-Type needed. |
| POST valid notification | HTTP 202 with empty body can be the right outcome. | Do not mistake this for “server returned nothing due to error”. |
| POST returns SSE but client uses plain JSON parser | Client-side parse failure. | Choose parser based on response Content-Type. |

`Content-Type` and `Accept` belong to the **HTTP protocol**. They do not replace `protocolVersion`, `capabilities`, or MCP schemas; both layers must be right.

## 7. HTTP Statuses Differ from JSON-RPC Errors and Tool Errors

An MCP error can appear in the body even after the HTTP request was accepted by the transport. Conversely, routing or HTTP authentication failures can happen **before JSON-RPC is ever processed**.

| Symptom | Possible Error Source | Where to Check |
| --- | --- | --- |
| **404 Not Found** | Wrong path, incorrect proxy rewrite; or referenced session lost depending on implementation. | Compare public URL and internal URL; check session ID and actual routes. |
| **405 Method Not Allowed** | Method not accepted by endpoint, e.g., unsupported GET streaming. | Check method and transport contract; do not assume all POSTs fail. |
| **400 Bad Request** | Malformed JSON, missing/invalid headers or session, unsuitable request content. | Inspect body, request headers, initialized session, and server logs. |
| **401 Unauthorized** | Unauthenticated or invalid token. | Check Spring Security/token config, audience, and expiration. |
| **403 Forbidden** | Authenticated but unauthorized, or blocked by HTTP protection. | Check scopes, policies, and Origin/CSRF if applicable. |
| **406 Not Acceptable** | No response media type matches Accept under server policy. | Inspect Accept and JSON/SSE support of client/server. |
| **415 Unsupported Media Type** | Request Content-Type not accepted by endpoint. | JSON-RPC POST must declare application/json. |
| **200 OK + JSON-RPC error** | HTTP accepted request, but MCP processing failed. | Read the `error` object with `code` and `message`. |
| **200 OK + tool result with `isError: true`** | Tool executed, but reported execution failure per tool contract. | Check business cause, permissions, and execution state. |
| **202 Accepted, empty body** | Client notification/response accepted. | May be completely valid; server is not required to return JSON. |
| **502/503/504** | Proxy/upstream failure or timeout. | Check reverse proxy, server process, backend, and timeouts. |

Status codes **406** and **415** are standard HTTP codes for content-negotiation errors; **do not assume every Spring AI MCP Server returns these exact two codes**. Frameworks, MCP SDK versions, and security/proxy layers may choose other codes. Inspect actual responses, logs, and deployment contracts before concluding.

### JSON-RPC Error Example

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

This is a **JSON-RPC layer** error, distinct from an HTTP 404 on the `/mcp` route. A tool name missing from `tools/list` may be reported with another error depending on how the MCP Server handles `tools/call`; do not hard-code every “tool not found” check to `-32601`.

## 8. Reverse Proxies: Public Endpoints and Internal Endpoints

In practice, Spring Boot may listen internally on `http://shipping-service:8080/mcp` while the MCP Client uses the public URL `https://ai.example.com/agent/mcp`.

```mermaid
flowchart LR
    C["MCP Client<br/>https://ai.example.com/agent/mcp"]
    P["Gateway / reverse proxy<br/>TLS, auth, routing"]
    S["Spring AI MCP Server<br/>http://shipping-service:8080/mcp"]
    C -->|"POST/GET/DELETE as supported"| P
    P -->|"rewrite /agent/mcp → /mcp"| S
    S -->|"JSON or SSE"| P
    P -->|"intact headers and stream"| C
```

Common deployment mistakes:

- **Path prefix:** proxy forwards `/agent/mcp` verbatim to a backend registered only at `/mcp`, so the backend returns 404. Intentionally rewrite or align the context path/router.
- **Not forwarding all methods:** gateway only allows GET while the MCP client sends POST.
- **Stripped/lost headers:** gateway drops `Accept`, `Content-Type`, `Mcp-Session-Id`, or `MCP-Protocol-Version`.
- **Altered response Content-Type:** proxy stamps `application/json` onto an SSE body, causing the client to pick the wrong parser.
- **SSE buffering:** proxy buffers SSE chunks, making the client appear hung or time out.
- **Idle timeout:** proxy closes long-lived connections while the server is streaming.
- **Inconsistent session routing:** requests sharing a session hit an instance unaware of the session, causing 404/400 or lost state.

When testing, use both the **internal backend URL** and the **public URL** (per network policy), comparing HTTP statuses, request/response headers, and SSE event arrival times. A request that succeeds on the backend but fails on the public URL usually points to **proxy/security configuration**, not necessarily a tool bug.

### CORS and Origin

Browsers may send `OPTIONS` preflight requests when calling the MCP endpoint from JavaScript. CORS is handled by the web stack/security/gateway; backend-to-backend MCP Clients do not necessarily require it.

**Origin validation** is critical for HTTP MCP Servers, especially those bound to localhost, to prevent **DNS rebinding** risks. Allow only expected origins and implement proper authentication. Do not fix CORS errors by granting every origin access to every tool; CORS configuration never replaces business authorization.

When using OAuth or tokens, the server must validate tokens per deployment security requirements; never pass tokens arbitrarily into prompts, tool descriptions, or logs. In particular, tools fetching customer data must enforce per-object/tenant authorization in the business service.

## 9. Sessions and Other Relevant MCP Headers

Beyond `Content-Type` and `Accept`, Streamable HTTP uses headers that maintain session consistency.

### `Mcp-Session-Id`

A server may choose to manage sessions. When it issues a session ID in the initialize response, the client must send that ID back on subsequent requests per the transport contract. A missing or invalid session ID may cause the server to reject the request even when `Content-Type` and `Accept` are valid.

**Do not assume every server issues a session ID.** A stateless deployment may not require sticky HTTP sessions. Session handling must be verified from actual responses and the MCP SDK release documentation.

### `MCP-Protocol-Version`

After initialization, the client uses the negotiated MCP version and sends the version-indicator header according to the corresponding protocol rules. If the client sends a value unsupported by the server, the failure stems from **version compatibility**, not MIME types.

### `Authorization`

Remote HTTP servers require appropriate authentication. If an endpoint requires a token, a curl request without one may receive 401/403 before reaching the MCP router. When debugging header failures, distinguish **missing credentials** from **incorrect Content-Type/Accept**.

### Reliable Diagnostic Order

1. Do the URL and method reach the right endpoint?
2. Is a proxy/security layer rejecting the request before MCP?
3. Does POST include `Content-Type: application/json` and `Accept` covering JSON + SSE?
4. Are the session ID and protocol version correct?
5. Is the JSON-RPC body valid and consistent with the initialization phase?
6. Is the tool exposed, do arguments match the schema, and is the caller authorized?
7. Is the response `Content-Type` JSON or SSE, and is the client parsing it accordingly?

This order prevents fixing the wrong thing: for instance, when getting a 404 from the gateway, editing the Java `@Tool` method will not solve it.

## 10. Building Your Own Header and Route Test Suite

A useful test suite should cover **success cases**, **controlled rejections**, **streamed responses**, and **session cases**. The examples below apply to a server exposing `/mcp` with Streamable HTTP support.

| Test Case | Request | What to Verify |
| --- | --- | --- |
| Valid URL | POST `/mcp` with valid initialize. | Route exists; returns JSON/SSE per contract, not another REST handler. |
| Wrong URL | POST `/mcp/typo`. | Rejected at routing layer; no tool invoked. |
| Wrong method | PUT `/mcp` with JSON-RPC. | Tool does not execute; appropriate unsupported-method response. |
| GET with SSE | GET `/mcp` with `Accept: text/event-stream`. | SSE if supported; 405 if GET streaming is not implemented. |
| POST valid media types | JSON-RPC body, Content-Type JSON, Accept JSON+SSE. | Server processes up to MCP layer; response has valid Content-Type. |
| POST wrong Content-Type | JSON body declared as `text/plain`. | Request rejected or reports clear media-type error; tool not called. |
| POST insufficient Accept | Only sends `application/json`. | Detects Accept mismatch against contract; inspect stack-specific error code. |
| POST missing Accept | Does not advertise JSON + SSE. | Detects non-compliant transport request; do not assume standard client behavior. |
| Notification | POST `notifications/initialized` after initialize. | 202 empty-body response is valid. |
| JSON result | Response Content-Type `application/json`. | Client parses JSON-RPC properly and matches `id`. |
| SSE result | Response Content-Type `text/event-stream`. | Client reads individual SSE events rather than parsing entire stream as one JSON object. |
| Missing session | On stateful server, post-initialize request lacks ID. | Handled by session rules; never reaches tools unauthorized. |
| Wrong version | Incompatible `MCP-Protocol-Version`. | Reports version negotiation error instead of masking as success. |
| Missing token | Call protected endpoint without authentication. | Appropriate 401/403; leaks no sensitive data or tools. |
| Proxy rewrite | POST via prefixed public URL. | Request reaches same handler; headers and SSE stay intact. |
| Unauthorized tool | Call `get_shipping_status` for an out-of-scope order. | Server/service denies even though HTTP and JSON-RPC are valid. |

### Pseudotest for Spring AI MCP Server

```text
Given  Spring AI MCP Server is running over Streamable HTTP at /mcp
And    tool get_shipping_status is registered

When   client sends POST /mcp with initialize
And    Content-Type = application/json
And    Accept includes application/json, text/event-stream
Then   client reads a valid initialize response (JSON or SSE)
And    stores Mcp-Session-Id if issued by the server

When   client completes notifications/initialized
And    sends POST /mcp with tools/list using appropriate session/protocol headers
Then   list contains get_shipping_status

When   client sends POST /mcp with tools/call and a valid orderId
Then   result conforms to caller permissions

When   client sends POST /mcp with Content-Type = text/plain
Then   no tool is executed
And    a controlled error is returned

When   client calls an unrouted URL
Then   the error belongs to the HTTP routing layer, not the tool result
```

This is a behavioral test script, not an directly executable test framework. Real integration tests should use an MCP SDK client or a test harness supporting initialize/sessions in addition to standalone curl commands.

### What Should Inspecting an HTTP Response Include?

For thorough diagnostics, record **method, path, request Content-Type, request Accept, status, response Content-Type, and JSON-RPC message type**. If sessions exist, use a correlation identifier instead of logging raw session IDs. Never store access tokens or sensitive customer data.

A monitoring system may classify errors into:

- `route_not_found`, `method_not_allowed`;
- `unsupported_request_media_type`, `unacceptable_response_media_type`;
- `invalid_json_rpc`, `unsupported_protocol_version`;
- `missing_session`, `unauthenticated`, `forbidden`;
- `tool_not_found`, `tool_validation_error`, `tool_execution_error`;
- `stream_timeout`, `proxy_disconnect`.

These category names are operational suggestions; they are not mandatory official MCP error codes.

## 11. Scenario Exercise: “Client Connects but Calling the Tool Fails”

A development team runs a Spring AI MCP Server over HTTP. Locally, `get_shipping_status` works; in an environment behind a gateway, clients report errors. You capture four traces:

**Trace A**

```http
POST /api/mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream

HTTP/1.1 404 Not Found
```

The backend actually registers `/mcp`, and the gateway has not configured path rewriting.

**Trace B**

```http
POST /mcp HTTP/1.1
Content-Type: text/plain
Accept: application/json, text/event-stream

HTTP/1.1 415 Unsupported Media Type
```

The body is JSON-RPC, but the client declared the wrong format.

**Trace C**

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json

HTTP/1.1 406 Not Acceptable
```

The client advertised only JSON, whereas the transport requires both JSON and SSE; note that exact HTTP codes depend on the server.

**Trace D**

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream

HTTP/1.1 200 OK
Content-Type: text/event-stream

event: message
data: {"jsonrpc":"2.0","id":10,"result":{"content":[{"type":"text","text":"In transit"}]}}
```

The client tries to `JSON.parse` the entire body and fails on the leading `e` of `event`.

**Requirements:** for each trace, identify the **responsible layer** (routing, request media type, Accept, or response parser), fix the request/gateway/client according to the Streamable HTTP contract, and state a regression test case. Also answer: if the server returns 202 with an empty body after `notifications/initialized`, is that an error?

**Solution direction:** A—fix path mapping at the gateway or client; B—declare JSON Content-Type; C—send Accept JSON + SSE; D—process SSE event by event and parse the inner JSON-RPC payload. An empty 202 after a notification is a valid response.

## Key Takeaways

With a **Spring AI MCP Server over Streamable HTTP**, the MCP endpoint (e.g., `/mcp`) is the entry point for **JSON-RPC messages**, not a separate set of REST URLs per tool. `POST` sends an `application/json` body and advertises the ability to receive **both `application/json` and `text/event-stream`** via the `Accept` header. The server may reply with JSON or SSE depending on the message and transport capability; `GET` is used to receive SSE if supported, while an empty-body 202 can be the right response to a notification. When troubleshooting errors, check **route → method → headers → session → JSON-RPC → tool/business rules → response parser** in order, especially across proxies and authentication layers.
