# Migrating from Legacy HTTP SSE Transport and Verifying Compatibility

In the **SPRING_AI_MCP** module, Spring AI connects AI applications to an **MCP Server** to use tools, resources, and prompts through the Model Context Protocol (MCP) contract. When deploying an MCP Server over HTTP, a common challenge arises when a system already runs **HTTP+SSE (legacy)** while upgraded Clients or Spring AI/MCP Java SDK support **Streamable HTTP**. Both transports use HTTP and can use Server-Sent Events (SSE), yet **they do not share the same endpoint structure, request/response delivery, or session management**.

This lesson belongs to the **Deploying an MCP Server over HTTP** chapter. Its goal is to clarify the differences, design a rollback-safe migration plan, verify Client–Server compatibility, and confirm that business capabilities keep working through `ChatClient` after swapping transports. Examples use a simulated MCP Server providing the `lookup_order_status` tool, a shipping-policy resource, and a customer-reply prompt.

> **Version scope:** MCP has protocol versions and implementations that evolve over time. HTTP+SSE was the transport for earlier MCP implementations; Streamable HTTP was introduced in the **2025-03-26** MCP specification. In production deployments, pin the Spring Boot, Spring AI, MCP Java SDK, and `protocolVersion` supported by both sides, and consult documentation for that exact release. Never assume a property, path, or compatibility behavior from one version applies universally to every version.

## 1. Distinguishing Transport from MCP Capabilities

Transport answers **how MCP messages are carried**. Capabilities answer **which request types a Server or Client supports**. Replacing HTTP+SSE with Streamable HTTP does not by itself alter the business contract of `lookup_order_status` or grant extra permissions to the LLM.

```mermaid
flowchart TD
    H["AI Application<br/>Spring AI ChatClient"] --> A["MCP Client / ToolCallback adapter"]
    A --> T{"HTTP transport"}
    T --> O["Legacy HTTP+SSE<br/>GET SSE + POST message endpoint"]
    T --> N["Streamable HTTP<br/>Single MCP endpoint<br/>POST, optional GET"]
    O --> S["MCP Server<br/>tools · resources · prompts"]
    N --> S
    S --> B["OrderService / PolicyResource / Prompt"]
```

Example capabilities that both implementations can expose:

| Capability | MCP Method | Behavior to Preserve During Migration |
| --- | --- | --- |
| List tools | `tools/list` | `lookup_order_status` present with matching schema |
| Call tool | `tools/call` | `orderId=A-1001` returns expected status; tenant permissions enforced |
| List/read resources | `resources/list`, `resources/read` | URIs and policy content remain unchanged except as planned |
| List/get prompts | `prompts/list`, `prompts/get` | Prompt templates and argument schemas stay consistent |
| Change notifications, progress | Matching notifications when capability enabled | Client receives the expected message types if implemented |

A Client that connects successfully yet discovers no tools may be encountering **unadvertised server capabilities**, bean registration issues, authorization filtering, or a session mismatch. Never conclude a transport does not support tools merely because `tools/list` returns empty.

## 2. How Does Legacy HTTP+SSE Operate?

With **legacy HTTP+SSE**, the Client typically opens **a long-lived GET connection** to the Server's SSE endpoint. The Server emits an `endpoint` event containing the URI the Client must **POST** client-to-server messages to. JSON-RPC responses and server-to-client notifications travel back over the open SSE stream.

```mermaid
sequenceDiagram
    participant C as Legacy MCP Client
    participant S as HTTP+SSE MCP Server
    C->>S: GET /sse
    S-->>C: HTTP 200 text/event-stream
    S-->>C: event: endpoint; data: /messages?sessionId=...
    C->>S: POST /messages?sessionId=... (initialize)
    S-->>C: HTTP acknowledgment
    S-->>C: SSE event: message (initialize result)
    C->>S: POST /messages?sessionId=... (tools/list)
    S-->>C: SSE event: message (tools/list result)
    C->>S: POST /messages?sessionId=... (tools/call)
    S-->>C: SSE event: message (tools/call result)
```

Illustrative message format over the legacy SSE stream (endpoint path is illustrative):

```text
event: endpoint
data: /messages?sessionId=demo-123

event: message
data: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"orders","version":"1.0.0"}}}
```

These are two events arriving at **different times** on the same SSE stream—not a single static JSON response. The URI sent in the `endpoint` event is supplied by the legacy Server; it need not be `/messages` and should never be hard-coded in a Legacy Client.

### Practical Limitations of the Legacy Model

- The Client must hold an SSE stream for responses while knowing where to POST, creating **two HTTP communication paths** per session.
- Proxies, idle timeouts, dropped SSE connections, or buffering can prevent the Client from receiving responses even when POST requests reached the Server.
- The SSE-advertised endpoint mechanism must be understood by the Client; a Client supporting only Streamable HTTP typically **cannot simply swap the URL** and work.
- Sessions, reconnection, and authentication depend on the protocol/SDK version and the specific legacy Server. Never assume HTTP+SSE sessions behave identically to Streamable HTTP sessions.

Legacy HTTP+SSE can still run tools, resources, and prompts correctly. The migration challenge lies in **transport protocol and HTTP lifecycle**, not an inability of SSE to carry JSON-RPC.

## 3. How Does Streamable HTTP Change the Message Flow?

In **Streamable HTTP**, the Server exposes a single **MCP endpoint** for HTTP message exchange. The Client sends JSON-RPC requests, notifications, and permitted responses via **HTTP POST** to this endpoint. When the Client sends a **request**, the Server may reply with a single JSON-formatted JSON-RPC message or a `text/event-stream` stream depending on the contract/implementation. For client-sent notifications or responses, the Server may acknowledge without producing a JSON-RPC response.

When supported by the version/Server, a **GET to the MCP endpoint** can open an SSE stream for server-to-client messages; the Server may also reject GET per the contract. **GET is not mandatory** in every Streamable HTTP deployment. Never apply a blanket rule that “using Streamable HTTP means there is always a background GET SSE stream”.

```mermaid
sequenceDiagram
    participant C as Streamable HTTP MCP Client
    participant S as Streamable HTTP MCP Server
    C->>S: POST /mcp (initialize)
    S-->>C: HTTP + JSON-RPC result (or SSE response)
    C->>S: POST /mcp (notifications/initialized)
    S-->>C: HTTP 202/no JSON-RPC response as appropriate
    C->>S: POST /mcp (tools/list)
    S-->>C: JSON-RPC result
    C->>S: POST /mcp (tools/call)
    S-->>C: JSON-RPC result or SSE stream
    opt Server supports GET SSE
        C->>S: GET /mcp (Accept: text/event-stream)
        S-->>C: SSE stream per session and policy
    end
```

**Note on the diagram:** `/mcp` is an illustrative URL. Exact paths, allowed HTTP methods, streaming support, and sessions must come from your concrete Server/SDK configuration. The `HTTP 202` line simply illustrates accepting a message needing no JSON-RPC response per transport rules.

### HTTP Communication Comparison Table

| Aspect | Legacy HTTP+SSE | Streamable HTTP |
| --- | --- | --- |
| Client starting point | Typically opens GET SSE | Typically sends POST `initialize` |
| How Client finds POST target | Receives `endpoint` event via SSE | Uses configured MCP endpoint |
| Client sends JSON-RPC request | POST to separate message endpoint | POST to the MCP endpoint |
| Server sends response to request | Typically over the open SSE stream | JSON HTTP response or SSE response per contract |
| Server sends notifications | Over the open SSE stream | Depends on stream, lifecycle, capabilities, and version |
| GET SSE | Required by legacy interaction model | Optional; Server may decline to support |
| Session management | Per legacy implementation mechanism | May use `Mcp-Session-Id` when Server supports/issues sessions |
| Protocol version signaling | `initialize` and legacy conventions | `initialize`; some versions also require `MCP-Protocol-Version` header |
| Client compatibility | Requires legacy-transport Client | Requires Streamable-HTTP Client |

**Common pitfall:** an HTTP `200` response does not prove the tool succeeded. JSON-RPC may contain `error`, or `tools/call` may return `result.isError=true`. Always classify errors at the right layer.

## 4. Moving from HTTP+SSE to Streamable HTTP Is More Than Changing a URL

Migrating from:

```text
GET  https://old.example.internal/sse
POST https://old.example.internal/messages?sessionId=...
```

to:

```text
POST https://new.example.internal/mcp
GET  https://new.example.internal/mcp   (only when Server supports SSE GET)
```

requires updating the following components:

1. **HTTP Client transport:** how the Client sends messages, receives JSON responses or SSE streams, correlates JSON-RPC `id`s, and tracks connections.
2. **HTTP Server transport:** endpoint receiving POSTs, handling `Content-Type`/`Accept`, replying to requests/notifications, and managing SSE when applicable.
3. **Initialization and sessions:** `initialize`, `protocolVersion`, capabilities, session headers if issued, initialized notifications, and session termination.
4. **SDK and Starters:** Spring AI/MCP Java SDK must supply the matching transport implementation and auto-configuration for the chosen version.
5. **Infrastructure:** gateway, proxy, ingress, TLS, timeouts, request limits, streaming, authentication, metrics, and logs.
6. **Business testing:** tools, resources, prompts, tenant isolation, schemas, errors, and idempotency must continue functioning.

Never perform a migration by changing the Spring AI version, transport, tool schemas, authorization policy, and AI model all in a single release: when errors occur, isolating the responsible layer becomes very difficult. Capture a contract snapshot before switching transports and roll out verifiable batches of changes.

## 5. Client–Server Compatibility Matrix Before Deployment

**Transports must match on both ends.** The table below is design guidance; actual support depends on SDK versions and per-app configuration.

| MCP Client | Legacy HTTP+SSE Server | Streamable HTTP Server | Dual-Transport Server |
| --- | --- | --- | --- |
| **Legacy HTTP+SSE only** | Compatible when version, auth, and endpoints align | **Directly incompatible at transport layer** | Use legacy endpoint while still exposed |
| **Streamable HTTP only** | **Directly incompatible at transport layer** | Compatible when version and capabilities align | Use Streamable HTTP endpoint |
| **Supports both transports** | Use legacy adapter | Use Streamable HTTP | Select transport explicitly by config/policy; never guess implicitly |
| **Spring AI MCP Client Starter** | Verify Client version includes legacy transport and matching config | Verify Streamable HTTP is supported in that version | Test each connection; never infer solely from artifact name |

A connection requires two compatibility layers:

- **Transport compatibility:** Client and Server agree on connection setup, URLs, HTTP methods, content types, streams, and sessions.
- **Protocol compatibility:** both ends negotiate a valid MCP version and understand the methods/capabilities and schemas used in the session.

If transport is incompatible, `initialize` may never be reached. If transport works yet `initialize` is rejected or capabilities mismatch, the root cause lies in **contract/protocol**. If `initialize` and `tools/list` succeed yet a tool fails, inspect the **tool result** and business logs.

### Recording Actual Runtime State

Each Client–Server pair deserves its own inventory sheet:

```yaml
# Project custom inventory sheet (not Spring AI application.yml)
connectionId: orders-gateway
client:
  springAiVersion: "<version>"
  mcpJavaSdkVersion: "<version>"
  transportsSupported: ["streamable-http"]
server:
  springBootVersion: "<version>"
  springAiVersion: "<version>"
  mcpJavaSdkVersion: "<version>"
  transportsEnabled: ["http-sse-legacy", "streamable-http"]
  endpoints:
    legacySse: "/sse"
    legacyMessage: "<server-published-endpoint>"
    streamableHttp: "/mcp"
negotiatedProtocolVersion: "<actual-initialize-value>"
capabilitiesVerified: ["tools", "resources", "prompts"]
authModel: "<verified-auth-mechanism>"
```

This is tracking metadata for migration; these keys are **not** read automatically by any Spring Boot Starter. Never store real tokens, cookies, or sensitive session IDs in inventory files.

## 6. Inventorying Spring AI Starters and MCP Java SDK

Spring AI integrates with the **MCP Java SDK** to run MCP Servers/Clients and expose callable tools to `ChatClient`. Spring Boot Starters assemble SDK components and beans from configuration.

Common starter families include:

| Role | Common Artifact | What to Verify |
| --- | --- | --- |
| HTTP MCP Server with Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Which HTTP transports that version supports; endpoints, sessions, sync/reactive modes |
| HTTP MCP Server with WebFlux | `spring-ai-starter-mcp-server-webflux` | Streamable HTTP, SSE, lifecycle, and backpressure support in that version |
| Basic MCP Client | `spring-ai-starter-mcp-client` | Supported Client transports and exact connection properties |
| WebFlux MCP Client | `spring-ai-starter-mcp-client-webflux` | HTTP transports and streaming support in the installed version |
| Tool integration | `ToolCallbackProvider`/MCP adapters, `ChatClient` | Whether discovered callbacks from Server are wired into `ChatClient` |

**Starter names alone do not specify which transport is active.** One version may offer properties toggling HTTP+SSE vs. Streamable HTTP; another may use different properties or defaults. Consult configuration docs for your **exact dependency version**, inspect your project's dependency tree in practice (outside this lesson's scope), and confirm behavior with real HTTP requests.

### Transport-Independent Server Configuration and Tool Code Example

A Spring Boot Server can declare business logic with Spring AI tool callbacks:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Look up order status within authorized scope")
    public String lookupOrderStatus(
            @ToolParam(description = "Order ID, e.g., A-1001")
            String orderId) {

        // Illustration: in a real application, extract a trusted principal
        // from the request context, validate, and call OrderService.
        if ("A-1001".equals(orderId)) {
            return "IN_TRANSIT";
        }
        return "NOT_FOUND";
    }
}
```

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMcpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools())
                .build();
    }
}
```

The same tool logic can be exposed by an MCP Server over different transports. However, **a bean does not guarantee exposure**: verify `tools/list` and `tools/call` against the exact endpoint of your Starter version.

Some identity properties in Spring AI Server lines use:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
```

This snippet **has not selected a transport yet**. To run WebMVC/WebFlux Streamable HTTP, add the matching dependencies, transport/endpoint properties, and security configuration per documentation for your chosen version. Never place guessed properties like `spring.ai.mcp.server.transport: streamable` into production without verifying the reference docs.

### Why Test Directly Before ChatClient?

`ChatClient` can still produce an answer from model reasoning even when the MCP Client is broken. Therefore, test in this order:

1. HTTP endpoint and MCP handshake.
2. `tools/list` and `tools/call` with known inputs.
3. `resources/list`/`resources/read` and `prompts/list`/`prompts/get` when supported by the Server.
4. Auth, schema, timeout, and stream error cases.
5. Finally, confirm the model genuinely invokes the tool via `ChatClient`.

## 7. Testing Streamable HTTP with Illustrative Requests

Assume the test MCP endpoint is `https://localhost:8443/mcp`. The examples below illustrate **message shape**, not a command set guaranteed to work against every Server: URLs, TLS, required headers, response formats, and sessions vary by version/config.

### Step 1 — Send initialize

```http
POST /mcp HTTP/1.1
Host: localhost:8443
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer <test-token>

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "migration-checker",
      "version": "1.0.0"
    }
  }
}
```

The Server returns an `initialize` result containing `protocolVersion`, `capabilities`, and `serverInfo`. Depending on configuration, the Server may issue a session ID via `Mcp-Session-Id`. This is an **illustrative handshake for one specific version**; in real runs, use versions supported by the Client and negotiated by the Server.

### Step 2 — Handle Session and Protocol Headers per Version

In Streamable HTTP, if the Server issues `Mcp-Session-Id`, the Client must include that session ID on subsequent requests per the active version contract. Some versions also mandate `MCP-Protocol-Version` on post-initialize HTTP headers; always send the **negotiated** version rather than hard-coding documentation examples.

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: <server-issued-session-id>
MCP-Protocol-Version: 2025-03-26

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

**Note:** only send `Mcp-Session-Id` when a session was actually issued by the Server. How `MCP-Protocol-Version` is required/validated depends on spec version and implementation. Never send the literal `<server-issued-session-id>` string. If the Server rejects an invalid or expired session, the Client must handle re-initialization per contract instead of looping endlessly with the stale ID.

### Step 3 — Call a Tool

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

A successful response may be a JSON-RPC result:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IN_TRANSIT"
      }
    ],
    "isError": false
  }
}
```

If the Server responds via SSE, the Client must **read individual events and reconstruct the JSON-RPC message**, rather than treating the entire SSE stream as one JSON string. With `Accept: application/json, text/event-stream`, the Server may pick whichever valid format fits the request and transport.

### Step 4 — Distinguish Three Error Layers

| Observation | Error Layer | Remediation Path |
| --- | --- | --- |
| Connection failure, TLS failure, HTTP 502 with no MCP response | Transport/infrastructure | Check ingress, ports, certificates, upstream, timeouts |
| JSON-RPC response with `error.code=-32601` | Protocol/unsupported method | Check version, capabilities, method name |
| JSON-RPC response with `error.code=-32602` | Parameters/contract error | Cross-check schema and version |
| JSON-RPC `result.isError=true` | Tool returned a controlled error result | Inspect business handling; evaluate retry based on tool nature |
| HTTP 401/403 before MCP processing | HTTP authentication/authorization | Check identity, scopes, policies, token |
| HTTP 404 when sending an expired session ID | Session/transport invalidated | Check response per spec/version; create a new session when appropriate |
| SSE produces no events or drops | Streaming/lifecycle | Check proxy buffering, idle timeouts, sessions, listeners |

**Important:** a lost response after a write tool **does not prove the operation never occurred**. Before retrying, verify state or use an idempotency key.

## 8. Controlled Migration Path with Rollback

A migration should be structured into clear verification gates using the legacy Server's data and behavior as the baseline.

```mermaid
flowchart TD
    A["1. Inventory Client/Server,<br/>versions, endpoints, capabilities"] --> B["2. Record legacy baseline<br/>tools/resources/prompts, auth, errors"]
    B --> C["3. Stand up Streamable HTTP<br/>on a separate endpoint"]
    C --> D["4. Test contract directly<br/>via compatible MCP Client"]
    D --> E{"Do all mandatory checks<br/>PASS?"}
    E -->|No| F["Fix or roll back to legacy;<br/>keep active route intact"]
    F --> D
    E -->|Yes| G["5. Switch pilot Client group"]
    G --> H["6. Monitor and ramp traffic"]
    H --> I{"Do legacy Clients<br/>still depend on it?"}
    I -->|Yes| J["Maintain legacy endpoint<br/>with deadline and controls"]
    I -->|No| K["7. Decommission legacy endpoint<br/>after final verification"]
```

### Phase 1 — Dependency Inventory

Collect **live runtime evidence** for every Client:

- Spring AI version, MCP Java SDK version, and negotiated `protocolVersion`.
- Transport type: legacy HTTP+SSE, Streamable HTTP, or SDK supporting both.
- Legacy GET SSE URL and advertised message endpoint; or new MCP endpoint.
- Authentication mechanism, sessions, timeouts, proxies, access rights, and tenants.
- Tool/resource/prompt sets, argument schemas, content structures, notifications, and error shapes.

Identify legacy Clients that cannot upgrade immediately, such as desktop apps bundled with a legacy SDK. For those, retain a compatible endpoint during the transition window or ship an updated Client build.

### Phase 2 — Capture Protocol Baseline

Use a real MCP Client over HTTP+SSE to record:

| Baseline Check | Expected Sample |
| --- | --- |
| `initialize` | Succeeds with clear protocol version |
| `tools/list` | Contains `lookup_order_status` with exact schema |
| `tools/call` for `A-1001` | `IN_TRANSIT` |
| `resources/read` policy | Authorized fixed content |
| `prompts/get` | Expected template and arguments |
| Unauthorized tenant | Leaks no out-of-scope data |
| Invalid input | Rejected with observable error shape |
| Backend tool error | Error result or mapped failure recorded |
| SSE connection loss | Client and Server log error and release resources |

Also capture **latencies, session lifecycles, and reconnect patterns**. The baseline proves the migration preserved behavior—not merely that the new Server booted.

### Phase 3 — Run Streamable HTTP in Parallel

If your SDK/Starter version permits, keep the legacy route running and expose a **separate Streamable HTTP endpoint** for pilot Clients. This is a project operational choice, **not** a guarantee that a single Starter automatically serves both transports simultaneously.

Deployment options:

1. **One process serving both transports:** use only when that SDK/Starter version genuinely supports such configuration and you have tested sessions, beans, and security.
2. **Two HTTP adapters fronting the same business service:** can run as separate apps/instances; tool handlers must share business logic to avoid contract drift.
3. **Upgrade both Client and Server in an isolated scope:** viable when no legacy Clients must remain active; still keep rollback and restart plans.

Never let two experimental Servers write concurrently to production data before verifying idempotency and authorization. In lab environments, use fixtures, test accounts, and isolated backends.

### Phase 4 — Direct Testing and ChatClient Integration

First test `initialize`, `tools/list`, `tools/call`, `resources/read`, and `prompts/get` directly. Next, verify the Spring AI app binds tool callbacks from the MCP Client into `ChatClient`, and that the model actually selects the tool, receives the tool result, and answers accurately.

Resources and prompts do not become `ToolCallback`s by default; the application must invoke the appropriate MCP APIs explicitly and inject results into its workflow when needed.

### Phase 5 — Migrate Clients and Monitor

Migrate one pilot Client first, then expand gradually. Monitor:

- `initialize` success rate by transport/version.
- `tools/call` success rate, JSON-RPC errors, tool `isError`, and timeouts.
- HTTP 401/403/404/5xx counts, expired sessions, reconnects, and SSE disconnects.
- Response latency, concurrent sessions/streams, and active in-flight tasks.
- Count of Clients still hitting the legacy endpoint and the deprecation cutoff date.

If protocol or authorization bugs appear, switch the pilot Client back to the **verified legacy endpoint** and investigate; never casually reverse persisted write records.

### Phase 6 — Retiring the Legacy Transport

Shut down the legacy route only when:

- Zero supported Clients remain connected to the legacy endpoint.
- Capabilities, security, and write operations have all PASSED on Streamable HTTP.
- Active sessions have a draining plan and deprecation notices were issued.
- Gateways/monitoring have updated URLs and metrics, leaving no forgotten side routes.
- A final check confirms new Clients have zero dependency on the old SSE endpoint.

With active legacy sessions, abruptly deleting the endpoint can sever sessions and leave write operations in an **unknown state**. Use graceful draining alongside proper retry/idempotency policies.

## 9. Security Controls When Opening a New HTTP Endpoint

Changing transports never removes the MCP Server's authentication and authorization duties. When opening a new HTTP endpoint, verify both **transport security** and **business permissions**.

### 9.1. HTTP-Layer Auth and Tool-Level Permissions

For `lookup_order_status` on tenant `alpha`:

- Gateway/Server authenticates the request and resolves the caller.
- Tool handler reads principal/tenant from the **authenticated context**, never from prompts or LLM-generated arguments.
- Server verifies the order belongs to that tenant and returns only authorized fields.
- When Clients move from legacy to Streamable HTTP, cross-tenant requests must continue to be denied.

In Streamable HTTP, multiple POSTs can share one session. Never rely **solely** on Session ID as proof of identity; enforce authentication and permissions per system HTTP/MCP policy even when a request carries a valid session ID.

### 9.2. Preventing Unintended Access and DNS Rebinding

If the HTTP endpoint runs on user workstations or internal networks, restrict bind addresses, validate `Origin` per transport requirements and product policy, authenticate callers properly, and block disallowed hosts/origins. Never use wide-open CORS as a substitute for authentication. Ensure internal endpoints are never accidentally exposed to the Internet via ingress or reverse proxy.

When deploying over networks in production, enforce standard TLS, protect tokens, and manage credential lifecycles. Avoid logging full `Authorization` headers, cookies, secret-bearing URLs, sensitive arguments, or private resource contents.

### 9.3. SSE, Proxies, and Timeouts

For SSE streams (legacy or when Streamable HTTP uses SSE):

- Configure proxies not to buffer events, avoiding delayed delivery while respecting environment limits.
- Set idle timeouts suited to stream lifetimes and implemented reconnect/keep-alive mechanisms.
- Cap concurrent streams/sessions to prevent exhausting connections, threads, and memory.
- Verify the gateway does not rewrite `text/event-stream` to `application/json` or cut responses mid-event.
- Log correlation IDs and stream open/close timestamps to match requests with responses.

**Do not assume** a Streamable HTTP Server must offer SSE GET. If GET returns a spec-compliant rejection, that does not mean POST `tools/call` is broken.

### 9.4. Side Effects and Retries

During transport migration, HTTP 502, connection resets, SSE disconnects, or expired sessions can surface. If a ticket-creation tool already wrote data before the response dropped, **the Client cannot be certain whether the write committed**. Use a `requestId`/idempotency key and a status-query API before retrying. Never delegate unlimited retry decisions to the model inside `ChatClient`.

## 10. Pre-Cutover Compatibility Test Matrix

Use the same data fixtures across both the legacy Server and Streamable HTTP Server, running with **transport-matched Clients**. The cases below validate protocol, capabilities, business logic, and infrastructure.

| Test ID | Scenario | PASS Condition |
| --- | --- | --- |
| `MIG-01` | Legacy Client → Legacy Server | `initialize` succeeds; SSE receives expected `endpoint` event |
| `MIG-02` | New Client → Streamable HTTP endpoint | `initialize` succeeds with compatible `protocolVersion` |
| `MIG-03` | Streamable HTTP Client hits legacy endpoint by mistake | Does not silently succeed off-contract; clear diagnostic error |
| `MIG-04` | Legacy Client hits Streamable HTTP endpoint by mistake | Clear transport diagnostic error; never hangs indefinitely |
| `MIG-05` | Check post-initialize session issuance | Client echoes session ID when required; handles expiry cleanly |
| `MIG-06` | Server lacks GET SSE on Streamable HTTP | Client still uses POST per contract when GET is optional |
| `MIG-07` | Server returns `application/json` response | Client reads matching JSON-RPC `id`, `result`/`error` |
| `MIG-08` | Server returns SSE response when applicable | Client parses events without forcing the whole stream into one JSON |
| `MIG-09` | Compare `tools/list` across both transports | Names, descriptions, and input schemas match baseline |
| `MIG-10` | `tools/call` with `A-1001` | Accurate tool output with real invocation logs |
| `MIG-11` | Call resource and prompt | `resources/read`/`prompts/get` obey capabilities and permissions |
| `MIG-12` | Cross-tenant user calls tool/resource | Zero cross-tenant data leakage |
| `MIG-13` | Send schema-invalid arguments | Rejected by validation with zero side effects |
| `MIG-14` | Call unsupported MCP method | Proper JSON-RPC error, not confused with a tool result error |
| `MIG-15` | Controlled backend tool failure | Distinguishes `result.isError=true` from protocol/HTTP errors |
| `MIG-16` | Drop HTTP or SSE mid-request | Bounded timeout/reconnect; never hangs |
| `MIG-17` | Write tool finishes, response lost | Retrying with same idempotency key creates no duplicate side effects |
| `MIG-18` | Test 401/403/404/5xx from gateway | Client classifies HTTP/auth/session/availability errors accurately |
| `MIG-19` | Use `ChatClient` with MCP tool | Tool callback invoked; answer matches fixture |
| `MIG-20` | Roll back to legacy endpoint after pilot error | Legacy Client still works without data loss |
| `MIG-21` | Test proxy streaming and connection duration | No policy-violating buffering or stream cuts |
| `MIG-22` | Disable legacy endpoint after migration finishes | No valid Clients depend on legacy; logs/monitoring updated |

For capabilities not exposed by the Server (such as resources or prompts), explicitly record **N/A — not implemented** rather than treating them as HTTP failures. If the project requires that capability, N/A means **project requirements are not yet met**. For negative test cases, PASS means **the system properly rejects and logs the attempt**, not that the request succeeded.

### Minimum Evidence Package

Each test needs at least:

1. Client/Server pair, versions, transport, and endpoint tested.
2. MCP method, request ID or correlation ID, and sanitized inputs.
3. Relevant HTTP status/headers; JSON-RPC `result` or `error`; `isError` flag for tools.
4. Authorization and side-effect outcomes where relevant; backend logs for cross-checking.
5. PASS/FAIL verdict and remediation plan if FAIL.

Never use a single screenshot of `ChatClient` “giving the right answer” as sole proof that a transport upgrade succeeded.

## 11. Common Post-Migration Issues

| Symptom | Cause to Investigate | Resolution Step |
| --- | --- | --- |
| GET `/sse` returns 404 after upgrade | Client still hits retired legacy endpoint | Migrate Client to Streamable HTTP or keep legacy endpoint temporarily |
| POST `/mcp` returns 404/405 | Wrong URL/method; or session/Server doesn't recognize request | Check routes/versions, session ID, and Server logs; do not assume all 404s mean the same thing |
| Client reports missing SSE `endpoint` event | Legacy Client pointed at Streamable HTTP | Select matching adapter/transport on Client |
| `initialize` fails despite HTTP connecting | Incompatible protocol version or JSON-RPC shape | Compare `protocolVersion`, capabilities, and message schemas |
| POST returns 200 yet tool never runs | Client sent wrong MCP method/tool or misread response | Cross-check `tools/list`, `tools/call`, and handler traces |
| GET SSE rejected on new Server | Streamable HTTP endpoint may not support GET | Verify contract; use POST for valid requests |
| SSE drops through ingress | Proxy idle timeout/buffering, heartbeats, or capacity | Inspect gateway, event delivery, and reconnects |
| HTTP 401/403 while legacy Client still works | New endpoint uses different token, scope, or policy | Compare auth across both routes and tenant contexts |
| HTTP 404 after session expires | Invalid/expired session ID | Re-initialize per protocol/version instead of looping old session ID |
| `tools/list` missing new tool | Bean registration/auto-config or permissions | Check MCP Server registration and capabilities |
| Tool returns different content despite valid JSON-RPC | Business schema/data or mapper changed alongside upgrade | Compare fixtures and legacy snapshot; fix business layer |
| Resources/prompts missing in `ChatClient` | App did not explicitly fetch resources/prompts | Use matching Client APIs; never treat resources/prompts as tools |
| Unclear error layer after SDK upgrade | Transport, protocol, or tool mapping may all be affected | Capture wire metadata, JSON-RPC errors, dependency versions, and correlation |

### Analysis Exercise

The upgraded app sends `POST /mcp` and receives HTTP 200 containing:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Warehouse under maintenance"
      }
    ],
    "isError": true
  }
}
```

This is a **tool error result**, not proof that the new transport failed. Conversely, if a Client POSTs to old `/messages` and waits for a JSON-RPC response directly in the HTTP body while the Server replies over legacy SSE, the Client may report a timeout because it is **reading the wrong response model**. That is why classifying errors across **HTTP + JSON-RPC + tool result** is indispensable during migration.

## 12. Completion Criteria and Migration Handover Report

A migration from legacy HTTP+SSE to Streamable HTTP should be marked complete only when:

- Upgraded Clients and Servers share the same transport, complete `initialize`, and record the negotiated MCP version.
- Required `tools/list`, `tools/call`, resources, and prompts match the baseline with zero regression.
- Principal/tenant permissions, HTTP authentication, origin controls, and secrets remain properly enforced.
- Sessions, POST responses, SSE where supported, proxies, and reconnects pass testing.
- Protocol, transport, and tool errors are accurately classified; write tools enforce idempotency and uncertain-state handling.
- Spring AI `ChatClient` demonstrates real MCP tool calls, not mere model guessing.
- Legacy Clients follow the transition plan, with a verified rollback path before retiring the old endpoint.
- Monitoring and logs capture post-cutover health, with zero remaining clients dependent on retired routes.

Report template:

```markdown
# HTTP MCP Transport Migration — Acceptance Report

System / environment:
Spring Boot version:
Spring AI version:
MCP Java SDK version:
Legacy transport / URL:
Streamable HTTP endpoint:
Negotiated MCP protocolVersion:
Authentication model:
Session model:
Proxy / ingress:

| Test case | Legacy baseline | New transport | PASS/FAIL | Evidence |
| --- | --- | --- | --- | --- |
| MIG-01..MIG-08 | | | | |
| MIG-09..MIG-15 | | | | |
| MIG-16..MIG-19 | | | | |
| MIG-20..MIG-22 | | | | |

Capability differences:
Tool/schema differences:
Resource/prompt differences:
Authorization differences:
Known Client compatibility issues:
Rollback route and owner:
Legacy deprecation date:
Decision: APPROVED / BLOCKED
```

The condensed report above only illustrates grouping results; for real sign-off, retain evidence **for each mandatory test ID**, especially write operations, authorization, and sessions. The legacy shutdown date must be confirmed by operations based on the live active Client list.

## 13. Self-Check Questions

1. Why does the fact that both transports use SSE not make a legacy HTTP+SSE Client automatically compatible with a Streamable HTTP Server?
2. What problem does the legacy Server solve with the `endpoint` event, and how does Streamable HTTP address it?
3. When a Streamable HTTP Server rejects GET SSE, must `tools/call` over POST fail too? Why or why not?
4. If the Client receives HTTP 200 yet the JSON-RPC result has `isError=true`, how do you classify and handle it?
5. Does `Mcp-Session-Id` replace user permissions? Why must authentication still be enforced on the new endpoint?
6. Which features must be verified directly before integrating into `ChatClient`?
7. Why must you preserve the baseline tool schemas and business errors when upgrading transport?
8. If a Client times out after creating a ticket, what determines whether retrying is safe?
9. When would you keep the legacy endpoint running in parallel, and when can it be retired?
10. What evidence do you need to prove a Spring AI MCP transport migration succeeded?

**Key takeaway:** moving from **legacy HTTP+SSE** to **Streamable HTTP** changes the Client–Server communication mechanism, including endpoints, request/response delivery, sessions, and streaming. A safe migration requires verifying **transport compatibility**, **MCP version/capabilities**, **tool/resource/prompt behavior**, **access permissions**, and **failure scenarios**. Test the protocol directly first, verify Spring AI `ChatClient` next, and retire legacy support only once zero dependent Clients remain.
