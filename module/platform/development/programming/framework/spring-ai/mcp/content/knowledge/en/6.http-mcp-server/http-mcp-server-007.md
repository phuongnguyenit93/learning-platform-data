# Integrating a Reverse Proxy with Streaming and Appropriate Timeouts

> **Chapter:** Deploying an MCP Server over HTTP  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI implements the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts. When an MCP Server is exposed over HTTP behind Nginx, an ingress, or a load balancer, reverse proxy configuration determines whether clients receive streamed data on time, retain sessions, and handle timeouts reliably.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the request/response path between MCP Client, reverse proxy, and MCP Server over **Streamable HTTP**.
2. Distinguish regular JSON responses from **SSE (Server-Sent Events)** and explain why proxy buffering can break streaming.
3. Configure connection, read, send, and session timeouts aligned with tool behavior.
4. Write a sample Nginx configuration and understand how to test when running behind an ingress or load balancer.
5. Handle sessions, headers, authentication forwarding, and security boundaries when exposing an MCP Server.
6. Verify with an MCP Client and event-arrival timing measurements, including mid-stream drops and long-running tools.

## 1. Where Does a Reverse Proxy Sit in an HTTP MCP Architecture?

In real systems, a Java application rarely opens ports directly to all MCP Clients. A reverse proxy such as Nginx, a gateway, or a Kubernetes ingress accepts public connections and forwards them to the MCP Server.

~~~mermaid
flowchart LR
    U["AI Application<br/>Spring AI ChatClient"] --> C["Spring AI MCP Client"]
    C -->|"HTTPS POST/GET"| P["Reverse proxy<br/>TLS, auth, routing, timeouts"]
    P -->|"Internal HTTP"| S["Spring AI MCP Server"]
    S --> T["Tools, resources, prompts"]
    T --> S
    S -->|"JSON or SSE"| P
    P -->|"JSON or SSE"| C
~~~

A reverse proxy can provide TLS, routing, access restrictions, and traffic observability. However, it can also:

- **Buffer responses** before forwarding them to the client.
- Close idle connections if no bytes arrive within a configured interval.
- Alter or strip headers related to sessions, content types, or authorization.
- Route a request to a different backend while the session lives in the previous backend's memory.
- Compress or transform payloads so data is not delivered immediately when emitted by the server.

For MCP, these issues commonly appear as **hanging tool calls, abrupt stream drops, missing sessions, or client timeouts**. They are easily mistaken for Spring AI or JSON-RPC bugs.

## 2. Understanding Streamable HTTP and SSE Properly

**Streamable HTTP** is an MCP transport where the client sends JSON-RPC to an HTTP endpoint via requests, typically `POST`. Depending on the message type and server capabilities, the response can be:

- **`application/json`**: a standard single JSON-RPC response.
- **`text/event-stream`**: an SSE stream capable of carrying multiple JSON-RPC messages within the same response.
- **HTTP success with no response body** in protocol-defined situations, such as an accepted one-way notification.

The server may support `GET` to open an SSE stream for server-initiated messages; this capability depends on the MCP/server version deployed, and **not every GET is required to return SSE**. A server may reject GET per the specification. Clients must handle JSON responses, SSE, and valid transport status codes.

An illustrative initialization request:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-chat-client",
      "version": "1.0.0"
    }
  }
}
~~~

The response may be JSON:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"orders","version":"1.0.0"}}}
~~~

Or, when the server chooses streaming for an appropriate request, the HTTP body uses SSE format:

~~~text
event: message
data: {"jsonrpc":"2.0","id":12,"result":{"content":[{"type":"text","text":"Completed"}]}}

~~~

In SSE, an event ends with a **blank line**. `data:` carries the payload; `id:` or `event:` appear only when used by the server. The snippet above illustrates SSE framing; a real client must rely on an appropriate MCP parser and transport rather than ad-hoc line concatenation.

**Decisive difference:** a JSON response completed all at once can tolerate some buffering. With SSE, the client needs **each event promptly as the server emits it**, so proxy buffering breaks streaming even if the final byte count is intact.

### 2.1. Streaming Does Not Mean Every Tool Returns Incremental Results

An MCP Server can use SSE to send multiple messages, notifications, or updates depending on protocol capabilities. However, a Java tool that returns a single final value after 40 seconds **does not magically turn into 40 seconds of continuous SSE events**. To avoid idle timeouts, check whether client/server genuinely emit valid events or heartbeats during the wait.

Never print arbitrary keep-alive characters or random JSON into a response stream managed by Spring AI. Any heartbeat/event emission must conform to HTTP/SSE and the MCP transport in use.

## 3. Three Common Sources of Proxy Latency and Drops

### 3.1. Response Buffering

Many reverse proxies accumulate chunks from upstream into a buffer before flushing downstream to the client. This benefits static assets, yet defeats SSE.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Reverse proxy
    participant S as MCP Server
    C->>P: POST /mcp (Accept: JSON, SSE)
    P->>S: Forward request
    S-->>P: SSE event A
    Note over P: Buffering enabled: holds event A
    S-->>P: SSE event B
    Note over P: Waits for full buffer or end of stream
    P-->>C: A + B arrive late
~~~

What to measure is the **time from when the server flushes an event to when the client receives it**, not merely total request completion time.

### 3.2. Idle Timeouts

A proxy or load balancer may wait at most N seconds **between consecutive reads** from upstream. If a tool works silently for a long period with no bytes transmitted, the intermediary may sever the connection even while the server is still computing.

Distinguish among:

| Timeout Type | What Does It Measure? | Risk to MCP |
| --- | --- | --- |
| **Connect timeout** | Time to establish proxy → backend connection | Slow backend startup or network loss causes connect failures |
| **Read/idle timeout** | Gap with no data read from backend | SSE is cut while waiting for the next event |
| **Send timeout** | Wait between writes when forwarding to backend/client depending on device | Slow request bodies or slow clients trigger connection closure |
| **Request/total duration timeout** | Maximum total lifetime of a single request | Long tools may be cut even when heartbeats are sent |
| **Session timeout** | Duration an MCP session sits idle or expires | Later requests fail with missing/expired session |
| **Client tool timeout** | Time the MCP Client waits for a tool result | Client cancels before proxy/server finish |

Exact names and timer semantics differ across Nginx, ingresses, CDNs, gateways, and MCP SDKs. For instance, Nginx `proxy_read_timeout` measures the interval **between two successive read operations from upstream**, not a cap on total response duration.

### 3.3. Routing a Session to the Wrong Backend

If the server stores sessions in memory, `initialize` may hit backend A while `tools/list` lands on backend B. Backend B has no knowledge of the created `Mcp-Session-Id`, causing a session error.

The solution must fit the architecture: **session-sticky routing**, genuinely supported shared state, or stateless mode if supported by that version's transport/server and suited to the workload. Never assume putting multiple pods behind a load balancer automatically provides distributed sessions.

## 4. Example Nginx Configuration for MCP Server over Streamable HTTP

Assume:

- The Spring AI MCP Server listens on `127.0.0.1:8080` with illustrative endpoint `/mcp`.
- Nginx sits in front as a reverse proxy.
- Both processes reside within a trusted test network.
- In public environments, TLS and authentication are enforced at the edge.

Example `nginx.conf` or equivalent server block:

~~~nginx
upstream spring_ai_mcp {
    server 127.0.0.1:8080;
    keepalive 16;
}

server {
    # Illustrative HTTP port for test environments.
    # When exposing externally, use HTTPS and standard TLS configuration.
    listen 8081;
    server_name localhost;

    location = /mcp {
        proxy_pass http://spring_ai_mcp;
        proxy_http_version 1.1;

        # Preserve host/protocol info and proxy forwarding chain.
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        # Do not arbitrarily forward client Connection: close/upgrade headers.
        proxy_set_header Connection "";

        # Critical when upstream responds with SSE.
        proxy_buffering off;
        proxy_cache off;
        gzip off;

        # Sample values; tune for actual workload and limits across all layers.
        proxy_connect_timeout 10s;
        proxy_read_timeout 600s;
        proxy_send_timeout 120s;
    }
}
~~~

**Meaning of key directives:**

| Directive | Effect | Important Note |
| --- | --- | --- |
| `proxy_buffering off` | Prevents Nginx from accumulating responses before forwarding | Essential for timely SSE event delivery to clients |
| `proxy_cache off` | Disables caching for dynamic MCP responses | Prevents replaying responses across sessions/requests |
| `gzip off` | Disables Nginx compression for this location | Reduces risk of chunks getting stuck in compression buffers |
| `proxy_http_version 1.1` | Uses HTTP/1.1 to upstream | External clients may still connect over HTTP/2; both sides are independent |
| `proxy_set_header Connection ""` | Avoids forwarding wrong `Connection` headers upstream | Do not inject `Connection: upgrade` for SSE |
| `proxy_read_timeout 600s` | Allows up to 600s of silence while reading from upstream | Not a maximum tool runtime; choose based on workload |
| `proxy_send_timeout 120s` | Wait limit between writes from proxy to upstream | Distinct from response read timeout |
| `proxy_connect_timeout 10s` | Proxy-to-backend connection timeout | Match realistic network latency |

**Do not copy these timeout numbers as universal defaults for every system.** They only illustrate how to configure directives. Base values on actual tool durations, event/heartbeat intervals, and limits across all intermediaries. An outer CDN cutting connections at 60 seconds will not be saved by `proxy_read_timeout 600s` on an inner Nginx.

Some MCP Servers or SSE apps emit `X-Accel-Buffering: no` to ask Nginx not to buffer responses. Treat this as a supplementary hint where supported, not a substitute for verifying real proxy/ingress configuration. **Do not turn arbitrary HTTP headers into MCP messages.**

### 4.1. When Should Request Buffering Be Disabled?

`proxy_request_buffering off` governs the **client-to-upstream request body**, unlike `proxy_buffering off` on responses. In typical MCP Streamable HTTP, JSON-RPC POST requests are bounded in size, so response buffering is usually the primary focus. Disable request buffering only for concrete request-streaming needs after evaluating performance and resource risks.

### 4.2. Do Not Turn SSE into WebSockets

SSE is a continuous HTTP response and **does not require** WebSocket upgrade. Never add `Upgrade: websocket` or `Connection: upgrade` just to “enable streaming”. WebSocket headers do not help SSE and can confuse proxies/servers.

## 5. Sizing Timeouts Around Tool Behavior

There is no single ideal timeout for every MCP Server. Start with two questions:

1. Which tool takes the longest on typical calls? For example, a doc search tool may be fast, whereas a report compiler may run much longer.
2. While waiting, does the server send valid events/heartbeats, and what is the maximum request duration permitted by intermediate layers?

### 5.1. Sizing Example

Suppose in a test environment:

- `lookup_order` usually completes in under 2 seconds.
- `generate_report` can take 90 seconds.
- In an appropriate streaming mode, the server emits a valid event every 20 seconds while working.
- A front load balancer drops connections after 60 seconds **without receiving data**.

If heartbeats genuinely reach the client **before 60 seconds**, the connection can survive the load balancer's idle cap. However, if `generate_report` produces only a single final response at second 90, the request will be severed at second 60. In that case, raise intermediary limits (if permitted) or redesign long tasks—for example, returning a job ID and letting the client poll status with another tool.

Example choices based on measured assumptions:

| Component | Illustrative Value | Rationale |
| --- | --- | --- |
| Heartbeat/event interval | 20 seconds | Shorter than the 60s idle timeout, if genuinely supported by server |
| Load balancer idle timeout | 60 seconds | Existing limit in the illustrative infrastructure |
| Nginx `proxy_read_timeout` | 120 seconds | Margin for jitter between events; still constrained by LB limits |
| MCP Client tool timeout | 150 seconds | Accommodates 90s tool execution plus network overhead |
| Total request timeout across layers | Must verify | Heartbeats cannot bypass a hard total-duration cap |

These numbers are **not default recommendations**. Thresholds and timeout ordering must come from real measurements, API policies, and task characteristics. If a request has side effects, do not automatically replay it on client timeout: the server may have succeeded even though the return path broke.

### 5.2. Heartbeats Must Actually Traverse Every Layer

SSE can use comment lines to keep connections alive:

~~~text
: keep-alive

~~~

This is an **SSE syntax** example, not a standalone JSON-RPC message. Emitting heartbeats is the responsibility of a supporting transport/server; never inject comments manually into bodies managed by the Spring AI MCP SDK.

If buffering is enabled, heartbeats may get trapped inside the proxy and **fail their purpose**. Always test both server flush behavior and proxy settings. If the backend emits no heartbeats, do not assume clients receive keep-alive bytes just because `proxy_read_timeout` is large.

## 6. Headers, Sessions, and HTTP Semantics That Must Be Preserved

A proxy can forward JSON intact while breaking session or authentication semantics. When deploying Streamable HTTP, inspect these headers:

| Header | Purpose | Proxy Handling |
| --- | --- | --- |
| `Content-Type` | `application/json` or `text/event-stream` depending on response | Preserve accurately; never force all responses to JSON |
| `Accept` | Client accepts JSON and SSE | Forward to backend |
| `Mcp-Session-Id` | Session ID when server uses sessions | Forward in both response and subsequent requests |
| `MCP-Protocol-Version` | Announces MCP version on post-init requests per applicable spec | Preserve when sent by client |
| `Authorization` | Credentials when deployment uses token auth | Handle per auth policy and proxy trust rules |
| `Origin` | Supports origin validation and DNS rebinding protection per transport | Never bypass Origin checks at security boundaries |
| `Last-Event-ID` | Supports stream resumption when server implements resumability | Forward when resumption is deployed |

Exact names and whether certain headers are mandatory depend on **MCP version and server mode**. Never fabricate a fake `Mcp-Session-Id` or assume every MCP Server is stateful.

### 6.1. Session Lifecycle

A session may begin when the client sends `initialize`. If the server issues `Mcp-Session-Id`, the client must store it and send it back on subsequent requests per the active spec version. The server may reject invalid, expired, or missing IDs; the proxy must not strip the header.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Reverse proxy
    participant S as MCP Server
    C->>P: POST initialize
    P->>S: POST initialize
    S-->>P: Result + Mcp-Session-Id (if any)
    P-->>C: Forward headers/session intact
    C->>P: POST tools/list + Mcp-Session-Id
    P->>S: Route to matching session
    S-->>P: JSON or SSE
    P-->>C: JSON or SSE
~~~

With multiple instances, common options are:

- **Sticky routing** when sessions live inside a single process; requires a strategy when pods rotate.
- **Shared session management** when genuinely supported by framework/server; do not bolt a database onto sessions if the SDK lacks a matching mechanism.
- **Stateless** in scenarios supported by the transport and application; still requires authentication and tool access controls.

Never use `Mcp-Session-Id` in place of an authorization token. A session ID does not prove the caller is allowed to run every tool.

### 6.2. Endpoints and Paths

This lesson uses `/mcp` as an example, though the actual path depends on your chosen Spring AI starter, web stack, and server config. If the proxy adds or strips a prefix, verify that `POST`, `GET` (if used), `DELETE` (if used), and related API paths reach the right endpoint. Never change a path only in the proxy while forgetting to update the client.

With Streamable HTTP, a single MCP endpoint typically serves the transport's methods. Older HTTP/SSE transports may use different paths; **do not treat legacy SSE configs as equivalent to Streamable HTTP** without checking versions and documentation.

## 7. Integrating with Spring AI MCP Server

Spring AI MCP Server can run on WebMVC or WebFlux depending on the starter and version. When using HTTP instead of STDIO, you need to:

1. Select a Spring AI/MCP starter supporting **Streamable HTTP** in your target release line.
2. Configure the endpoint and server/transport properties per docs for **that exact dependency version**.
3. Register the tools (e.g., `get_order_status`), resources, and prompts the server is responsible for exposing.
4. Configure authentication and authorization for remote access; enforce permissions at tool execution time.
5. Configure the reverse proxy to forward HTTP/SSE per contract and measure actual behavior.

Example of a minimal business tool:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(
        name = "get_order_status",
        description = "Look up order status."
    )
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return "Order " + orderId + " is in transit.";
    }
}
~~~

This Java snippet illustrates **tool logic**. Registering beans/tool callbacks with the MCP Server and configuring HTTP/WebMVC/WebFlux properties must use the API of your actual Spring AI version. Specifically, never infer from a normal Java method that it will emit partial SSE events. The tool above returns a single result upon completion.

When the server sits behind Nginx or an ingress, observe the same request across all three tiers: **MCP Client → proxy → MCP Server**. Streaming bugs may remain hidden if you only test the client directly against the internal backend address.

## 8. Testing with curl and a Real MCP Client

### 8.1. Sending an initialize Request Through the Proxy

In an authorized test environment, use curl to inspect headers, statuses, and response types:

~~~bash
curl --http1.1 --no-buffer -i \
  -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"proxy-diagnostic","version":"1.0.0"}}}'
~~~

Things to check:

- HTTP status and response `Content-Type`.
- Body is **JSON** or **SSE** as chosen by the server.
- `protocolVersion` and capabilities negotiated by the server.
- `Mcp-Session-Id` header if the server actually created a session.
- Absence of proxy HTML error pages, banners, logs, or cached responses.

**Note:** when a request opens a long SSE stream, curl keeps the connection open. `--no-buffer` only disables buffering in **curl**; it **does not disable buffering on the reverse proxy**.

To complete the lifecycle, the MCP Client must send `notifications/initialized` and then perform `tools/list` or `tools/call`. If the server uses sessions, subsequent requests must include the returned session ID; depending on version, the MCP protocol version header is also required. Thus, a standalone curl for initialize **does not replace end-to-end testing**.

### 8.2. Testing SSE via GET When Supported

~~~bash
curl --http1.1 --no-buffer -i \
  -H 'Accept: text/event-stream' \
  'http://localhost:8081/mcp'
~~~

If the server requires `Mcp-Session-Id` and `MCP-Protocol-Version`, add valid values from an initialized session. If the server does not support GET SSE, an appropriate HTTP rejection status is acceptable behavior; **never conclude the proxy is misconfigured simply because GET does not open a stream**.

### 8.3. Detecting Buffering via Event Arrival Timestamps

Set up a test MCP Server capable of emitting at least two valid SSE events spaced several seconds apart. Check:

- **Direct connection** to the backend.
- **Proxied connection** to the same endpoint with the same request.
- Event timestamps logged by the server vs. arrival timestamps observed by the client.

If direct clients see steady events while proxied clients receive one final burst at the end, suspect response buffering, compression, CDN, or gateway interference. Do not judge solely by final byte counts: a delayed response can still hold valid JSON content.

For SSE, verify that each event ends with a blank line and remains uncorrupted. When multiple requests are in flight, correlate JSON-RPC `id`s to match responses to requests.

### 8.4. Practical Test Matrix

| Scenario | Expectation |
| --- | --- |
| `initialize` through proxy | Returns valid version/capabilities; session header preserved if present |
| `tools/list` after init | Client sees permitted tools without losing session |
| `tools/call` under 1 second | Accurate result, never cached across sessions |
| Tool running longer than default idle timeout | Not severed if architecture guarantees appropriate streaming/timeouts |
| Multi-event SSE | Client receives events in order and on time |
| GET SSE unsupported | Client handles HTTP status cleanly without calling it a streaming failure |
| Backend drops mid-stream | Client detects error and applies retry/resume policy appropriately |
| Missing token or insufficient permissions | Rejected per policy; no proxy bypass allowed |
| Invalid/expired session ID | Clear error; never switches into another user's session |
| Backend A/B target swap | Session preserved or client receives diagnosable error |
| Slow network link | No lost events due to mismatched buffers or timeouts |
| Side-effecting tool times out | No automatic replay causing duplicate operations |

## 9. Common Errors and Diagnostics

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| SSE arrives all at once at the end | Proxy buffering or compression | `proxy_buffering`, gzip, CDN, event timestamps |
| Connection drops after a fixed interval | Idle/total timeout at an intermediate hop | Nginx, ingress, load balancer, client timeout |
| Client receives HTTP 502/504 | Backend failure or proxy wait timeout | Upstream connectivity, proxy error logs, timeouts |
| Client receives HTML instead of JSON/SSE | Redirect, login page, or gateway error page | Status, `Content-Type`, route/auth configuration |
| Client loses session after `initialize` | Stripped header or unstable backend routing | Bidirectional `Mcp-Session-Id`, load balancing |
| Client fails parsing SSE | Proxy altered body or backend emitted malformed events | `Content-Type`, framing, newlines, compression |
| GET returns 405 or rejection status | Server does not support GET streaming | Check server spec and transport config |
| POST notification has no JSON response | Likely valid notification acknowledgement | Check message type and HTTP status |
| `tools/call` works directly but fails via proxy | Differing headers, session, auth, or timeouts | Compare requests across both paths |
| `401`/`403` | Missing permissions or bad token | Auth at proxy and backend; tool scopes |

Useful diagnostic sequence:

~~~mermaid
flowchart TD
    A["MCP HTTP error / sluggish stream"] --> B["Capture status, headers, and timeline"]
    B --> C{"Does calling backend directly fail?"}
    C -- "Yes" --> D["Inspect MCP Server, tool, and protocol"]
    C -- "No" --> E["Compare against proxy path"]
    E --> F{"Are events bunched or delayed?"}
    F -- "Yes" --> G["Check buffering / compression"]
    F -- "No" --> H{"Cut at fixed timestamp?"}
    H -- "Yes" --> I["Check idle/total timeouts at every hop"]
    H -- "No" --> J["Check session, headers, and auth"]
    D --> K["Retest through real client"]
    G --> K
    I --> K
    J --> K
~~~

Inspect **both proxy logs and MCP Server logs**, redacting tokens and sensitive data. Record start time, event send time, client receipt time, backend duration, status, tool name, and valid request IDs. Never log full arguments or secret-bearing resource contents.

## 10. Security When Exposing an MCP Server over HTTP

The reverse proxy is network-facing, so beyond streaming it must enforce:

- **TLS/HTTPS:** protect public traffic; internal plaintext HTTP is only suitable inside controlled trusted boundaries.
- **Authentication:** apply the mechanism used by your product; never strip or alter `Authorization` in a way that drops or confuses backend identity.
- **Authorization:** check tool execution and resource read permissions at the backend, even when the proxy already authenticated the caller.
- **Origin validation:** per spec and deployment model, enforce `Origin` checks to mitigate DNS rebinding risks; avoid overly broad wildcards.
- **Resource limits:** cap concurrent streams, body sizes, rate limits, connection lifetimes, and tool cost.
- **Session protection:** never treat session IDs as sufficient proof of authorization; keep sessions out of logs.
- **Do not cache/mutate dynamic responses:** especially when data varies per user, tenant, and session.

If the backend is meant only for internal network access, prevent clients from bypassing the reverse proxy to hit it directly. Also inspect how the server handles `Forwarded` or `X-Forwarded-*` headers: trust values only from trusted proxies, never arbitrary client-supplied headers.

## 11. Practice Scenario

A `support-chat-client` app uses Spring AI `ChatClient` and MCP Client to call an MCP Server at `https://mcp.example.test/mcp`. The server exposes a fast `search_docs` tool and a `compile_report` tool that occasionally runs for 90 seconds. After placing Nginx in front, fast calls still succeed, but long calls get cut around 60 seconds; direct-to-backend clients rarely fail.

### Tasks

1. Diagram the client → proxy → backend path, marking each layer with its own timeout.
2. Check whether the proxy is buffering SSE or compressing responses, and record client event arrival times.
3. Measure whether `compile_report` emits valid events/heartbeats during processing or only returns a final result.
4. Tune `proxy_read_timeout` and ingress/LB/client limits from measured data; if the LB enforces an unchangeable total cap, propose a background-task design with a status-query tool.
5. Verify `Mcp-Session-Id`, protocol version, authorization, and multi-backend routing work properly through the proxy.
6. Test timeouts during side-effecting steps; avoid retrying before verifying whether the action already completed.
7. Test `initialize`, `tools/list`, and `tools/call` after updates, confirming timely event delivery to the client.

### Completion Criteria

A configuration passes when: valid MCP requests succeed through the proxy; SSE responses stream progressively when the server emits events; headers/sessions are preserved; timeouts match workload and infrastructure; authentication and authorization remain enforced; and stream-drop scenarios are diagnosable and safely recoverable where supported.

## 12. Self-Check

**Question 1.** Why does calling the backend directly show steady SSE updates while going through Nginx delivers everything at the end?  
**Answer:** Suspect response buffering or compression at Nginx or another intermediary. Check `proxy_buffering off`, caching/compression layers, and event arrival timestamps.

**Question 2.** Does `proxy_read_timeout 600s` guarantee a tool can run for 600 seconds?  
**Answer:** No. It primarily limits silent gaps between upstream reads; client, load balancer, and total request-duration limits still apply at other layers.

**Question 3.** Does SSE require the `Upgrade: websocket` header?  
**Answer:** No. SSE streams over a standard HTTP response. Never configure WebSocket upgrades for SSE.

**Question 4.** Can the proxy strip `Mcp-Session-Id` if an auth token is already present?  
**Answer:** No—if the server uses MCP sessions, the client must pass the session ID properly. Auth tokens and sessions serve two distinct purposes.

**Question 5.** Must every MCP Server return SSE on `GET /mcp`?  
**Answer:** No. GET SSE support depends on the transport/implementation version; a server may reject it per spec.

**Question 6.** A tool runs for 90 seconds, proxy idle timeout is 60 seconds, and no events are sent. Is disabling buffering enough?  
**Answer:** No. Disabling buffering only forwards events that actually exist. You need valid timeout limits, protocol-compliant streaming/heartbeats, or an asynchronous job design.

**Question 7.** After a timeout, should the client immediately resend a money-transfer or order-cancellation command?  
**Answer:** Never automatically. A timeout does not prove the backend failed to execute. Query status and enforce idempotency before retrying.

## Key Takeaways

In the **Spring AI MCP Server over HTTP** architecture, the reverse proxy must **forward JSON and SSE promptly**, preserve essential headers/sessions, and size timeouts around workload and limits across **all** network hops. With Nginx, `proxy_buffering off` is crucial for streaming; `proxy_read_timeout` addresses only one wait type and does not replace client, ingress, or load balancer settings. Test with a real MCP Client, compare direct vs. proxied paths, and maintain HTTPS, authentication, authorization, and safe retry practices.
