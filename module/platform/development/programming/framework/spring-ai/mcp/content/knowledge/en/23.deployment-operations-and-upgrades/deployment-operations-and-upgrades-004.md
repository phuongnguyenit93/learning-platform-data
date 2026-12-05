# Deploying Behind a Streaming-Capable Gateway or Load Balancer

An **MCP Server** written in **Spring AI** can work smoothly when an MCP Client calls its internal HTTP port directly, yet fail immediately once placed behind an **API gateway, reverse proxy, ingress controller, or load balancer**. Common failures include: the client connects but receives no SSE events until the request ends; streams drop after an idle period; the client receives `Mcp-Session-Id` from node A while the next request is routed to node B; requests time out after the backend already committed a write operation; or an edge proxy strips protocol and authentication headers.

The lesson **"Deploying Behind a Streaming-Capable Gateway or Load Balancer"** belongs to the **Deployment, Operations, and Upgrades** chapter of the **SPRING_AI_MCP** module. This module explores how Spring AI implements the **Model Context Protocol** so AI applications access **tools, resources, and prompts** via a unified contract, build MCP Servers/Clients, integrate `ChatClient`, select transports, and test tool invocation errors. This lesson focuses on the **production network boundary**: **Streamable HTTP**, JSON-RPC, SSE, TLS, proxy buffering, session affinity, scaling, timeouts, rolling upgrades, and observability.

**Core principle:** a gateway that "supports HTTP" does not necessarily support **true streaming**. You must verify **chunked incremental delivery, no unbounded buffering, preserved headers, accurate session routing, bounded timeouts and connection lifecycles, and per-request authorization checks**. At the same time, **Streamable HTTP is not the legacy HTTP+SSE transport**: every requirement must be grounded in your **actual protocol revision, MCP Java SDK, and Spring AI configuration**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Trace the path **Spring AI ChatClient → MCP Client → gateway/load balancer → MCP Server → backend**.
2. Distinguish **HTTP POST** carrying JSON-RPC requests from **SSE responses** and **GET streams** when supported by the revision/mode.
3. Distinguish **legacy HTTP+SSE** from **Streamable HTTP**, avoiding mismatched endpoints/headers.
4. Diagnose **response buffering, gzip/compression, caching, proxy timeouts, connection resets, and slow consumers**.
5. Choose between **stateless** and **stateful** servers and understand multi-pod session routing requirements.
6. Explain the **`hash(Mcp-Session-Id)`** trap and the limits of cookie-based stickiness.
7. Allocate **connect/request/read/idle/write/drain deadlines** accurately per hop.
8. Read sample **NGINX reverse proxy** and **Kubernetes ingress** configurations without mistaking them for universal standards.
9. Secure TLS termination, **Origin/Host/Forwarded**, CORS, OAuth bearer tokens, and per-tool authorization.
10. Design **readiness, graceful draining, rolling updates, reconnect, and resumption** per actual capabilities.
11. Apply **idempotency/reconciliation** for write tools to avoid duplicate execution after timeouts.
12. Design **metrics, tracing, structured logs, and alerts** for HTTP and MCP streams.
13. Test live through the gateway using **MCP Client SDK, an SSE streaming test client, and fault injection**.
14. Apply an operational and acceptance checklist for safe releases.

## 2. Scenario: Warehouse Assistant Behind Multiple Proxy Tiers

The **warehouse-assistant** system consists of:

| Component | Example | Role |
|---|---|---|
| **ChatClient/host** | `warehouse-host` | Interprets user tasks and coordinates `ToolCallbacks`. |
| **MCP Client** | Spring AI-managed client | Sends JSON-RPC requests to MCP Servers. |
| **API gateway** | Organizational edge gateway | Initial auth, quotas, TLS, and routing. |
| **L7 LB/ingress** | NGINX, cloud LB, or ingress | Backend selection and HTTP stream handling. |
| **`inventory-mcp`** | Multiple Spring Boot pods | `get_stock`, `reserve_stock` over Streamable HTTP. |
| **`docs-mcp`** | Separate MCP Server | `resources/read` and `prompts/get`. |
| **`stock-backend`** | Database/services | Business source of truth. |

The user asks:

> How many units of SKU-18 are left in the HCM warehouse? If enough, reserve five units for request R-105.

Diagram:

~~~mermaid
flowchart LR
    USER["User"] --> CHAT["Spring AI ChatClient"]
    CHAT --> CLIENT["MCP Client / ToolCallback"]
    CLIENT --> GW["API gateway / TLS"]
    GW --> LB["L7 load balancer / ingress"]
    LB --> A["inventory-mcp pod A"]
    LB --> B["inventory-mcp pod B"]
    A --> DB[("Inventory database")]
    B --> DB
    CLIENT --> DOCS["docs-mcp / separate server"]
~~~

Requests for the same workflow may travel over **HTTP/2 to the edge**, **HTTP/1.1 from edge to ingress**, and **HTTP/1.1 to Spring Boot**. This protocol hop translation works if every hop preserves proper framing, streaming, and timeouts. Any single hop buffering or prematurely severing streams breaks the entire path.

### 2.1. Two Tool Types Differ on Retries

- **`get_stock`** (read): may perform bounded retries on connection errors within permission, version, and deadline constraints.
- **`reserve_stock`** (write): must use a host/backend-controlled operation ID/idempotency key; **a timeout does not prove the transaction failed to commit**.

MCP results are parsed and validated before entering `ChatClient`. Never let the gateway or model assume a write request failed and submit a brand-new reservation.

## 3. Streamable HTTP, SSE, and Legacy HTTP+SSE

**SSE (Server-Sent Events)** is a mechanism for streaming events over HTTP. **Streamable HTTP** is an MCP transport that can return **`application/json`** or **`text/event-stream`** responses in supporting revisions. **Legacy HTTP+SSE** is an older transport with a different endpoint layout.

| Aspect | Streamable HTTP | Legacy HTTP+SSE |
|---|---|---|
| Client request | JSON-RPC via POST at the MCP endpoint. | Legacy POST message mechanism, typically a separate endpoint. |
| Response | JSON or SSE depending on request/negotiation. | Typically uses a separate SSE connection. |
| GET | May open a server→client stream if supported. | SSE is typically the primary receive channel in legacy transport. |
| Session | Stateful or stateless per protocol revision. | Follows legacy transport mechanics. |
| Gateway | Must preserve exact methods, paths, headers, and streaming. | Cannot reuse all Streamable HTTP rules/endpoints verbatim. |

### 3.1. HTTP Methods to Test per Revision

In Streamable HTTP revisions with corresponding behavior:

- **POST** accepts JSON-RPC requests, notifications, and responses from the client per contract.
- **GET** may open an SSE stream for server-initiated messages if supported by server/mode.
- **DELETE** may terminate a session when the server issues sessions and supports termination.
- If **GET/DELETE are unsupported**, the server may return **405 Method Not Allowed** per contract; do not conclude POST is broken.

**Never reduce every POST to "HTTP 200 with a JSON body".** Notifications carry no JSON-RPC request ID and have distinct HTTP acknowledgements; tests must inspect message types and protocol revisions.

### 3.2. JSON-RPC Payloads Stay Intact Through the Gateway

Illustrative `tools/call` request:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.invalid
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer <opaque-test-token>
MCP-Protocol-Version: <negotiated-version>

{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM"
    }
  }
}
~~~

**This is an illustrative example**, not a literal template to hardcode: bearer tokens, version headers, session headers, and initialize/discovery steps must match your specific revision/mode and MCP Java SDK.

Illustrative JSON response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {"type": "text", "text": "SKU-18 has 42 units remaining."}
    ],
    "structuredContent": {
      "sku": "SKU-18",
      "availableQuantity": 42
    },
    "isError": false
  }
}
~~~

If the response streams as SSE, JSON-RPC messages appear inside transport event framing; the gateway must never inject banners/logs or arbitrarily alter payloads.

## 4. Headers and HTTP Policies Crossing the Gateway

| Attribute | Common Failure | Remedy |
|---|---|---|
| **Path `/mcp`** | Rewritten to the wrong path. | Verify exact routing; never collide with other endpoints. |
| **Method** | Valid POST/GET/DELETE blocked. | Allow methods matching revision and requirements. |
| **`Content-Type`** | Rewritten from `application/json` to form encoding. | Preserve JSON-RPC bodies untouched. |
| **`Accept`** | Strips `text/event-stream`. | Preserve negotiation headers. |
| **`MCP-Protocol-Version`** | Proxy drops custom header. | Forward when required by revision. |
| **`Mcp-Session-Id`** | Stripped or altered. | Preserve/validate when stateful. |
| **`Authorization`** | Dropped or forwarded to wrong resource server. | Forward across trusted hops with matching audience/scope. |
| **`Origin`/`Host`** | Ignored or blindly trusted from client. | Validate per threat model. |
| **`Forwarded`/`X-Forwarded`** | Trusting client-supplied IP/scheme. | Edge overwrites and restricts trusted proxies. |
| **Response `Content-Type`** | SSE rewritten to `text/html`. | Preserve JSON/SSE response types. |
| **Response body** | Gateway wraps JSON payload. | Keep raw JSON-RPC intact. |
| **Streaming flush** | Buffered until EOF. | Flush events immediately. |
| **Cache** | Caching JSON-RPC responses by path. | Disable caching for streaming/sensitive endpoints. |
| **Request/response size** | Misaligned limits. | Bounded yet sufficient for tool/resource contracts. |

### 4.1. Do Not Confuse HTTP Status with JSON-RPC Outcome

HTTP **200** can still contain a **JSON-RPC error object**. A tool returning **`isError: true`** is a tool-level error, not automatically HTTP 500. HTTP **401/403** from a gateway or resource server is an auth/permission failure. Logs, traces, and alerts must classify these three layers separately.

### 4.2. Custom Headers for Browser Clients

A browser-based client may require CORS preflight **OPTIONS** and **`Access-Control-Allow-Headers`** for `Authorization`, `MCP-Protocol-Version`, and `Mcp-Session-Id`. If the browser reads returned session headers, **`Access-Control-Expose-Headers`** is also needed per policy. Server-side Spring AI MCP Clients typically do not depend on browser CORS.

CORS does not replace **OAuth/Authorization**. Never allow wildcard origins with credentialed browser access unless explicitly permitted by security policy, and never permit all HTTP methods solely to satisfy browser OPTIONS.

## 5. True Streaming: More Than `Content-Type` SSE

A proxy may return **200 `text/event-stream`** yet buffer the response internally without flushing the first event to the client. Because SSE streams can stay open indefinitely or long-lived, naive tests that read the entire response body before asserting will **hang or produce misleading results**.

### 5.1. Path of a Stream

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant G as Gateway
    participant L as Load Balancer
    participant S as MCP Server
    C->>G: POST/GET per revision
    G->>L: Forward
    L->>S: Forward
    S-->>L: SSE event 1
    L-->>G: Flush event 1
    G-->>C: Flush event 1
    Note over C,S: Stream remains open
    S-->>L: SSE event 2
    L-->>G: Flush event 2
    G-->>C: Flush event 2
~~~

### 5.2. Factors That Break Streaming

- **Proxy response buffering** accumulating chunks until EOF.
- **Compression/gzip** delaying flushes until compression buffers fill.
- **Response caching** incompatible with live streams.
- **WAF body inspection** forcing buffering or duration limits.
- **CDNs/proxies** lacking long-lived stream support in their active config.
- **HTTP/2 ↔ HTTP/1.1 translation** altering flush boundaries.
- **Proxy idle/read timeouts** severing connections during silent intervals.
- **Connection drain timeouts** closing streams during deploys or scale-down.
- **Client HTTP libraries** waiting for full body completion before yielding data.
- **Slow consumers** causing unbounded buffer growth on servers or gateways.

### 5.3. Event-Gate Flush Testing

~~~text
Server:
  Event #1 ready → emit and flush.
  Event #2 blocked behind an unopened latch.

Client:
  Receive event #1 before deadline.
  Verify latch #2 is still closed.

Then:
  Open latch #2.
  Receive event #2.
  Close client stream.
  Assert server activeStreams returns to baseline.
~~~

This test must run through the **actual gateway and LB**, not directly against a pod. Use a real streaming client with finite deadlines; never rely on `Thread.sleep(1000)` to prove flushing works.

### 5.4. Backpressure and Bounded Buffers

An SSE consumer slower than the server's emission rate can bloat memory inside the application, proxy, or socket queues. Enforce bounds on:

1. Concurrent streams per server/tenant.
2. Queued bytes/events awaiting delivery.
3. Write/slow-consumer timeouts.
4. Overflow policy: drop, disconnect, or error per contract.
5. Subscription/emitter cleanup when the client disconnects.
6. Metrics for active streams, queued bytes, dropped events, and latency.

Reactor backpressure in WebFlux **does not automatically provide end-to-end backpressure across every HTTP hop**; Servlet/WebMVC equally requires bounding async emitters, executors, and queues.

## 6. Timeouts and Keepalives Must Be Planned Hop by Hop

~~~text
ChatClient overall deadline
  → MCP Client call deadline
    → Client-to-gateway connect/request timeout
      → Gateway-to-load-balancer idle timeout
        → Load-balancer-to-ingress idle timeout
          → Ingress-to-pod read/write timeout
            → Spring Boot handler/dependency timeout
~~~

**Any shorter timeout in the middle can cut the connection** even when both ends are willing to wait longer.

### 6.1. Timeouts to Distinguish

| Type | Meaning | What to Verify |
|---|---|---|
| **Connect** | Establishing TCP/TLS/upstream connection. | Finite, with bounded retry/backoff. |
| **Overall deadline** | Total budget for one operation. | Fits within business SLA. |
| **Response headers** | Wait time for initial headers. | SSE can flush headers early. |
| **Idle/read** | Interval with zero bytes flowing. | Aligned with heartbeats/streams. |
| **Write/send** | Time sending to a slow consumer. | Never holds sockets indefinitely. |
| **HTTP keepalive** | Reusing idle TCP connections. | Distinct from SSE stream lifetime. |
| **Session TTL** | How long session state stays valid. | Distinct from TCP connection lifetime. |
| **Drain grace** | Window for in-flight requests during rollout. | Sufficient for business work yet bounded. |

### 6.2. Tool Deadlines Differ from GET Stream Lifetimes

A `tools/call` might carry a **60-second** business SLO deadline, whereas a GET SSE stream (if used for server notifications) might stay open much longer and reconnect periodically. Never apply one uniform request timeout to both and consider the issue solved.

### 6.3. Heartbeats Are Not Tool Results

Transport-supported SSE heartbeats/comments can prevent idle cutoffs, provided they:

- Are emitted by the **SDK/transport** in valid format.
- Traverse every proxy unbuffered.
- Occur more frequently than every hop's idle threshold.
- Never fabricate fake JSON-RPC tool results.
- Never extend session/auth lifetimes indefinitely just because heartbeats flow.
- Never replace leak detection and reconnect testing.

No single timeout or heartbeat interval fits every cloud LB; verify your specific provider limits and release settings.

### 6.4. Timeout After a Side Effect Is `UNKNOWN`

If `reserve_stock` COMMITS in the database right before the gateway drops the response, the MCP Client sees only a timeout. The Host must neither declare definite failure nor retry with a new requestId. Enforce **idempotency keys, operation status lookups, and business reconciliation**.

## 7. Stateful vs. Stateless: Horizontal Scaling Decisions

An MCP Server using Streamable HTTP can run as **stateful** or **stateless** depending on the protocol revision, Spring AI/MCP Java SDK, and application features. This is a deployment architecture decision, not merely a config flag.

### 7.1. Stateless Transport

In a suitable stateless profile:

- Each request carries everything required by the contract.
- A pod needs no local MCP session state to serve subsequent requests.
- The gateway/LB can distribute POST requests across healthy pods without sticky sessions.
- Databases, idempotency stores, or workflow state can still live in shared infrastructure.
- The resource server authenticates and authorizes every request.
- Server-initiated notifications, sampling, elicitation, subscriptions, or resumption must be evaluated separately.

~~~text
POST /mcp → Pod A → get_stock(SKU-18)
POST /mcp → Pod B → get_stock(SKU-19)
POST /mcp → Pod C → reserve_stock(operation=R1)
~~~

Stateless **does not mean zero business state**. `reserve_stock` still needs transactions, unique operation keys, and consistent storage. **Never advertise capabilities requiring persistent session/connection state if stateless mode does not support them.**

### 7.2. Stateful Sessions

A server may issue an **`Mcp-Session-Id`** and retain connection, notification, or pending-operation state per deployed revision.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as MCP Pod A
    participant B as MCP Pod B
    C->>LB: Setup per revision
    LB->>A: Initial request
    A-->>C: Response + sessionId S-A
    C->>LB: tools/list + Mcp-Session-Id S-A
    LB->>B: Routed to wrong pod
    B-->>C: Unknown session / contract error
~~~

**The LB does not natively understand MCP session state.** The **`Mcp-Session-Id`** header only has meaning to backends or a session-aware router; an independent pod B cannot see in-memory state held inside pod A.

### 7.3. Session IDs Do Not Replace Credentials

- **`Mcp-Session-Id` is not a bearer token** or proof of authorization.
- Continue authenticating and authorizing every request per security profile.
- Never allow client B to send client A's session ID to hijack data or notifications.
- Session TTL differs from HTTP connection lifetime.
- Never log raw session IDs publicly.
- Never allow stale sessions to be reused after logout, revocation, or server restart unless explicitly designed and safe.

### 7.4. Choosing Based on Product Requirements

| Requirement | Architectural Direction |
|---|---|
| Simple request-response tool calls | Stateless, if supported by SDK/revision and contract. |
| Long-lived server notifications | Stateful or a verified dedicated backplane. |
| Server-side sampling/elicitation | Verify capability and connection/session semantics. |
| Multi-pod scaling without stickiness | Stateless or genuinely supported shared state. |
| Resumable streams | Enable resumption only when transport/revision supports it. |
| Long-running write tools | Use a session-independent operation store and idempotency. |

**Do not conclude Redis solves every stateful MCP Server.** Sharing only session IDs/metadata does not synchronize live SSE subscribers, pending replies, cancellations, or security contexts across nodes.

## 8. Session Affinity and Routing Traps

Common approaches:

1. **LB/ingress sticky cookies** binding a client to its original backend.
2. **Session-aware routing** maintaining a session ID → owner backend mapping.
3. **Shared state store/backplane** if supported by the SDK/application design.
4. **Stateless architecture** when features permit.

### 8.1. Why `hash(Mcp-Session-Id)` Can Fail Immediately

~~~text
Initial request:
  MCP Client has no Session ID yet.
  LB picks Pod A.
  Pod A creates session S-A.

Second request:
  MCP Client sends Mcp-Session-Id: S-A.
  LB hashes S-A → may pick Pod B.

Result:
  Pod B does not know S-A.
  tools/list is rejected / session missing.
~~~

For session hashing to work, **the session allocator and routing scheme must align**, or the gateway must maintain an owner mapping table. You cannot simply write `hash $http_mcp_session_id consistent;` and assume any ID generated by any pod hashes back to that same pod.

### 8.2. Sticky Cookies Do Not Solve Everything Either

- The MCP Client SDK must **store and resend cookies** issued by the LB.
- Cookie `Path`/`Domain`/`Secure`/`SameSite` and expiry must match the client type.
- Cookies never replace Authorization or scopes.
- When a pod is removed after deployment, the cookie points to a vanished backend.
- Multi-replica rolling updates still require draining and reconnect logic.
- If a client library lacks a cookie jar, ingress cookie affinity silently fails.

### 8.3. Shared Session State Has More Layers Than Key-Value Storage

Even when session IDs sit in a database or Redis, you must still resolve:

- Which node actually holds the open stream/connection.
- How server-initiated notifications reach the active connection.
- Request ID correlation, in-flight tool results, and cancellations.
- Tenant/principal ownership across load-balanced requests.
- Cleanup on client disconnects, pod crashes, and session timeouts.
- Concurrent updates to session data.
- Whether the SDK actually supports that storage/backplane.

Without a complete design, **never mark stateful multi-pod scaling ready simply because you can cache a session ID**.

### 8.4. Two-Pod Routing Test

1. Seed two pods with internal test instance IDs behind a **real gateway**.
2. Have the MCP Client establish a session through the gateway.
3. Record the owner pod and session ID safely in test telemetry.
4. Send `tools/list`, `tools/call`, and GET stream if supported.
5. Verify every session request reaches the owning node or valid shared state.
6. Restart the owner pod and verify contract-defined recovery behavior.
7. Have client B replay client A's session with the same or different token and verify rejection.
8. Confirm sessions cannot cross to a different tool/server merely sharing a public hostname.

## 9. TLS Termination and `Forwarded`/`Host` Header Chains

When a client calls **`https://mcp.example.invalid/mcp`** while the Spring Boot pod receives **`http://pod-ip:port/mcp`**, the gateway may attach **`Forwarded`**, **`X-Forwarded-Proto`**, **`X-Forwarded-Host`**, and **`X-Forwarded-For`**.

~~~mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS + Bearer"| EDGE["Trusted edge / TLS termination"]
    EDGE -->|"Internal HTTP/TLS"| INGRESS["Ingress / load balancer"]
    INGRESS -->|"Internal network/mTLS per policy"| MCP["Spring Boot MCP Server"]
    MCP --> AUTH["Resource server + tool policy"]
~~~

### 9.1. Never Trust Spoofed Headers from the Internet

An attacker can send:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: internal-admin.invalid
X-Forwarded-For: 127.0.0.1
~~~

If Spring Boot or the gateway trusts these without a trusted-proxy boundary, clients can spoof scheme, host, or IP—subverting redirects, URL generation, access controls, logs, or Origin checks.

**The edge must strip/overwrite client-supplied forwarded headers**, trusting only the vetted proxy chain. Enabling forwarded-header handling in Spring Boot is safe only when ingress networking strictly enforces trusted proxies.

### 9.2. Protect Every Hop with TLS per Policy

- **Public hop:** HTTPS, valid certificate/hostname, no downgrades.
- **Internal hop:** private network with NetworkPolicy; add TLS/mTLS if required by the trust model.
- **Backend hostname validation:** never disable certificate verification just to "fix" staging errors.
- **Secrets:** never place bearer tokens in query strings, logged URLs, or traces.
- **Authorization forwarding:** forward tokens only to the resource server matching the audience; never fail over to another server.
- **Host/Origin:** validate allowed hosts and Origins per threat model; CORS is not authentication.
- **Ingress management plane:** keep health/config endpoints separate from public `/mcp` routes.

### 9.3. Gateway Authentication Does Not Replace Per-Tool Authorization

A user may be allowed through `/mcp`, yet:

~~~text
get_stock:
  stock:read

reserve_stock:
  stock:reserve + authorized warehouse + approval if required

resources/read:
  documents scoped to matching tenant/clearance
~~~

The MCP Server or application service must still enforce **principal, tenant, object-level permissions, and side effects**. Never trust a role generated by the model inside tool arguments.

### 9.4. Browser CORS Differs from Server-to-Server

Browser clients may need preflight OPTIONS, `Allow-Origin`, `Allow-Headers` for `Authorization`/`MCP-Protocol-Version`/`Mcp-Session-Id`, and `Expose-Headers` for session IDs if genuinely needed. Spring AI backend-to-backend Clients typically do not need CORS.

Never allow wildcard credentialed access, never open all methods unconditionally, and never treat `Origin` as an authentication credential. Enforce genuine **`Origin`/`Host` validation** on local servers exposed to DNS rebinding risks.

## 10. NGINX Reverse Proxy Example for Streamable HTTP

Below is an **illustrative configuration**, not a complete template for every NGINX version or a production-ready security profile. It assumes upstream Spring Boot serves Streamable HTTP on **`/mcp`**, external TLS terminates at the proxy, and the server does not yet require a specific sticky session mechanism.

~~~nginx
upstream inventory_mcp {
    server inventory-mcp-1.internal:8080;
    server inventory-mcp-2.internal:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name mcp.example.invalid;

    # ssl_certificate /path/managed/fullchain.pem;
    # ssl_certificate_key /path/managed/privatekey.pem;
    # TLS policies/headers are managed by infrastructure.

    location = /mcp {
        proxy_pass http://inventory_mcp/mcp;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header Connection "";

        # Allow SSE responses to flush promptly.
        proxy_buffering off;
        proxy_cache off;
        gzip off;

        # Tune per SLO, idle heartbeats, and LB limits.
        proxy_connect_timeout 5s;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;

        # Request body size follows application policy.
        client_max_body_size 1m;
    }
}
~~~

### 10.1. Key Directives Explained

| Directive | Meaning | What to Verify |
|---|---|---|
| **`proxy_buffering off`** | Prevents proxy response buffering. | SSE event #1 reaches client before event #2/EOF. |
| **`proxy_cache off`** | Disables caching dynamic responses. | Each JSON-RPC request gets its own live outcome. |
| **`gzip off`** | Avoids compression-buffer flush delays in this sample. | Do not assume compression must be disabled in every topology. |
| **`proxy_http_version 1.1`** | Uses HTTP/1.1 to the sample upstream. | Upstream framing remains intact. |
| **`Connection ""`** | Avoids forwarding incompatible `Connection` headers upstream. | Test keepalive/streaming on your NGINX version. |
| **`proxy_read_timeout`** | Idle gap limit between upstream reads, not total lifetime. | Streams survive valid heartbeat intervals. |
| **`proxy_send_timeout`** | Timeout for transmitting requests upstream. | Does not by itself resolve slow downstream consumers. |
| **`proxy_connect_timeout`** | Upstream connect timeout. | Enforces a finite connect deadline. |
| **`client_max_body_size`** | Request body cap. | Fits tool/resource contract sizes. |

**Values like `5s`, `3600s`, `1m`, and `32` are examples**, not universal defaults. Align them with external ingress, cloud LBs, application deadlines, infrastructure budgets, and real SLOs. Upstream WAFs or other proxies may still buffer SSE even when this NGINX hop disables buffering.

### 10.2. What This Sample Configuration Does Not Cover

- OAuth/Authorization and token audience checks.
- Origin/CORS/CSRF and security filters.
- Stateful MCP session affinity.
- Rate limits, allowed methods, and request validation.
- Trusted `Forwarded`/Proxy Protocol chains.
- Additional ingress/load balancer hops outside NGINX.
- Health/readiness probes and deploy draining.
- Internal mTLS and NetworkPolicies.
- Replay/resumption, SSE heartbeats, and idempotency.
- Alerting, tracing, log redaction, and incident response.

**Never deploy this configuration as-is for stateful multi-pod production** without proper session routing. If the server stores session-local state, upstream round-robin will send follow-up requests to the wrong node.

### 10.3. `X-Accel-Buffering` Is Not Magic

Some applications return **`X-Accel-Buffering: no`** to ask NGINX not to buffer. However, gateways or controllers can ignore or override that header, and upstream hops in front may still buffer. Always verify **wire-level flushing through the public URL**, not merely by grepping a config line.

### 10.4. Request Buffering Differs from Response Buffering

**`proxy_buffering`** governs upstream responses. **`proxy_request_buffering`** governs whether the proxy buffers the client request body before forwarding. Standard JSON-RPC POSTs carry finite bodies, so disabling request buffering is not always required. Adjust it only when contract/request streaming demands it and after testing security/size caps.

## 11. Kubernetes Service, Ingress, and Controller-Specific Annotations

Kubernetes **Service** distributes traffic across pods; **Ingress** (or Gateway API) defines HTTP routing. **SSE behavior depends on the specific ingress controller/gateway implementation and configuration**, not merely on having a Kubernetes `Ingress` resource.

### 11.1. Service and Ingress Example for NGINX Ingress Controller

~~~yaml
# ILLUSTRATIVE example for an NGINX ingress controller supporting
# the annotations below. Not portable YAML.
apiVersion: v1
kind: Service
metadata:
  name: inventory-mcp
spec:
  selector:
    app: inventory-mcp
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: inventory-mcp
  annotations:
    nginx.ingress.kubernetes.io/proxy-buffering: "off"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "3600"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "3600"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - mcp.example.invalid
      secretName: inventory-mcp-tls
  rules:
    - host: mcp.example.invalid
      http:
        paths:
          - path: /mcp
            pathType: Exact
            backend:
              service:
                name: inventory-mcp
                port:
                  number: 80
~~~

**These annotations are specific to one NGINX ingress controller line**, not standard Kubernetes fields, nor guaranteed to work across every product branded "NGINX". Verify your actual **controller documentation, version, organizational policy, and `ingressClassName`**.

### 11.2. Constraints to Watch For

- Some ingress controllers have different default response buffering or idle timeouts.
- Annotations may be disallowed or ignored by cluster policies.
- A gateway/LB in front of the ingress may enforce a shorter idle timeout.
- TLS secrets protect only the declared TLS hop, not pod-to-pod traffic automatically.
- Ingress rules may rewrite paths or handle subpaths differently than clients expect.
- Service round-robin has no awareness of MCP session state.
- HPA scale-down can sever active streams without proper draining.
- NetworkPolicies and authentication typically belong at separate layers.

### 11.3. Gateway API Does Not Automatically Guarantee Streaming

Gateway API provides structured routing and policy resources, yet **streaming support, timeouts, retries, session affinity, and filters still depend on the underlying controller**. Never copy NGINX expectations straight to Envoy, Traefik, or cloud LBs. Create a **provider-specific overlay** and run contract tests per infrastructure target.

## 12. Cloud Load Balancers and Limits to Verify

Different cloud L7 load balancers vary in:

- Idle timeouts and maximum connection durations.
- HTTP/2 vs. HTTP/1.1 behavior across client and upstream hops.
- Cookie stickiness and target-group semantics.
- Health check behavior and deregistration/drain delays.
- WAF/response inspection and buffering policies.
- Concurrent connection limits and header/body size caps.
- TLS/certificate handling, access logs, and tracing.
- WebSocket support, which does **not** guarantee SSE behaves identically.

No universal `"SSE=true"` flag exists across cloud providers. Build a matrix of **required capabilities → verified features → test evidence** rather than trusting product marketing names.

### 12.1. Do Not Leave Retry Policies Solely to the LB

A gateway may automatically retry an HTTP POST after an upstream reset. For side-effecting **`tools/call`** requests, the server may have already executed and committed before the response dropped. **Never blindly enable POST retries on `/mcp`** under generic HTTP rules without accounting for JSON-RPC semantics and operation keys.

If infrastructure-level LB retries are enabled, prove **the request never reached upstream** or that backends guarantee idempotency. Otherwise, keep retry and reconciliation decisions in the host/business layer per tool type.

### 12.2. Load Balancing an SSE Stream Differs from Independent POSTs

An open SSE connection stays pinned to one upstream connection/route for its lifetime, while subsequent POSTs can land on different pods. If pod A holds session state for the stream while a follow-up POST hits pod B, you need session-aware routing or a shared backplane; **never mistake a persistent GET stream for full-session stickiness**.

### 12.3. When Should Sessions Live in Infrastructure?

Only when you have verified answers for:

1. When is a session issued and by whom?
2. How does the LB identify the session owner?
3. Does the client send the required affinity cookies/headers?
4. When a backend leaves the pool, is the session migrated, invalidated, or reconnected?
5. Can two principals ever share the same cookie/header?
6. Across multiple regions/AZs, does session routing remain consistent?
7. Does the SDK truly support resumption or externalized state?

Without clear answers, treat stateful scale-out as an **incomplete design**, not an untuned LB setting.

## 13. Rate Limits, WAFs, and Preventing Streaming Abuse

Once a gateway serves as the public boundary of an MCP Server, a single **`/mcp`** endpoint carries vastly different operations: **`tools/list`** is discovery; **`tools/call`** may read or write; **`resources/read`** may return large files; **`GET SSE`** may hold long-lived connections. Generic HTTP requests-per-second quotas alone are insufficient.

### 13.1. What Resources Should Be Bounded?

| Resource | Risk | Suggested Guardrail |
|---|---|---|
| **POST request rate** | Request storms, token/DB overload. | Quotas per principal/client/server with burst budgets. |
| **Concurrent tool calls** | Exhausting workers/connections. | Semaphores/bulkheads per tool and tenant. |
| **Concurrent SSE streams** | Exhausting file descriptors, sockets, memory. | Concurrent stream caps per user/client/tenant. |
| **Request body size** | Oversized JSON causing memory pressure. | Byte, nesting-depth, and field-size limits per schema. |
| **Resource output size** | Transferring oversized files/docs. | Byte caps, pagination, or streaming limits. |
| **Notification rate** | Unbounded SSE queue growth. | Bounded queues with drop/disconnect policies. |
| **Session count/TTL** | Session leaks. | TTLs, cleanup, quotas, and idle reaping. |
| **Retry concurrency** | Client retry storms after 503s. | Backoff + jitter, shared retry budgets/circuit breakers. |
| **Tool-specific cost** | Expensive writes or external APIs. | Action-specific rate limits, approvals, and budgets. |

### 13.2. HTTP 429 Does Not Prove a Tool Never Ran

If the gateway rejects a request **before forwarding**, topology evidence can prove the server never received it. Yet if **`429`** originates from a downstream service or traverses retries/transformations across hops, the client cannot infer execution state from the status code alone. For write tools, verify **error origin and execution point**.

### 13.3. WAF Body Inspection Can Cause Buffering

A WAF/gateway often inspects JSON request bodies before forwarding, which works well for finite JSON-RPC POST bodies. However, if the WAF tries to **read the entire response body before sending**, SSE streams will stall until EOF. Therefore:

1. Bound request body sizes and validate JSON-RPC at the server.
2. Scope WAF rules strictly to what needs inspection.
3. Configure controlled streaming-response bypass profiles if supported.
4. Keep authn/authz/Origin checks active at gateway and server.
5. Test both malicious/malformed payloads and SSE flushing end-to-end.

**Disabling response inspection does not mean disabling security.** Replace it with appropriate guardrails: server-side validation, path/header allowlists, per-tool policies, and network isolation.

### 13.4. Classifying Overload for `ChatClient`

When the gateway throttles requests, the host should receive a clean **error category** such as `RATE_LIMITED` or `UNAVAILABLE` rather than a fake tool result. For `get_stock`, bounded retries honoring deadlines and `Retry-After` may fit the contract. For `reserve_stock`, rely on idempotency, operation status, and side-effect checks—never let the LLM decide retry counts.

## 14. Spring Boot WebMVC and WebFlux Behind a Proxy

A Spring AI MCP Server can run on **Spring WebMVC/Servlet** or **Spring WebFlux/reactive** depending on starters and dependencies. Both implement Streamable HTTP per contract, yet their runtime characteristics differ.

### 14.1. WebMVC/Servlet

An SSE response may use **Servlet async**, emitters, or SDK-specific streaming writers. Monitor:

- Are Servlet request threads released once the stream enters async mode?
- Does the streaming executor bound threads and queues?
- Do client disconnects trigger cleanup and remove emitters/sessions?
- Are response buffers flushed promptly before hitting the ingress?
- Does the security context propagate cleanly into async worker threads?
- Is the proxy idle timeout shorter than quiet intervals between events?
- Can blocking backend calls saturate the thread pool under load?

**Never assume Spring MVC automatically provides end-to-end reactive backpressure.** Slow streaming writers can consume threads and queues unless bounded.

### 14.2. WebFlux/Reactive

For Reactor/Netty pipelines, verify:

- Never invoke blocking JDBC or synchronous HTTP clients directly on the event loop.
- Offload unavoidable blocking APIs to bounded schedulers or switch to reactive drivers.
- Does HTTP stream cancellation propagate to publishers/gateway adapters when supported?
- Does Reactor context/security principal survive scheduler hops?
- Is buffering bounded when an SSE consumer is slow?
- Are active subscriptions and queue depths monitored and alerted?
- Never promise cancellation will roll back an already committed transaction.

### 14.3. A Shared Pitfall: Context Propagation

Consider two concurrent clients:

~~~text
Client A:
  tenant = tenant-a
  call get_stock(SKU-18)

Client B:
  tenant = tenant-b
  call get_stock(SKU-18)
~~~

Whether WebMVC uses MDC/`ThreadLocal` or WebFlux uses Reactor context/instrumentation, results and logs **must never mix tenants or principals**. Never read tenants from model-generated tool arguments. Gateway auth, resource-server verification, and execution-time authorization must resolve the exact same identity.

### 14.4. Spring Boot Graceful Shutdown Configuration

Common Spring Boot configuration snippet:

~~~yaml
# ILLUSTRATIVE application.yaml; verify your Boot release.
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

This can help the server **stop accepting new requests on shutdown and let active ones finish within a budget**, depending on the web server/release. However, it does not automatically manage all long-lived SSE streams, session state, or LB deregistration. Test real behavior rather than trusting YAML alone.

### 14.5. Managing Lifecycle of MCP Client/Server Beans

If MCP Server/Client or `ToolCallbackProvider` beans manage their own lifecycles, shutdown must:

- Stop starting new tool calls when **`DRAINING`**.
- Allow accepted requests to finish within budget.
- Cancel SSE/subscriptions per policy.
- Close DB/external clients and child processes in order.
- Preserve idempotency operation statuses.
- Never reconnect or republish catalogs once context shutdown (`CLOSED`) begins.

Do not assume a specific Spring AI starter performs every step above in every version; verify via integration tests.

## 15. Rolling Updates, Readiness, and Graceful Draining

A Kubernetes rollout can terminate a pod holding a long-lived SSE stream. Without draining, clients hit connection resets; with unbounded draining, deployments can stall indefinitely.

### 15.1. Pod States Serve Different Purposes

| Signal / State | Means | Does NOT Prove |
|---|---|---|
| **Liveness** | Process can still run or needs restart. | MCP tools, auth, and streams are healthy. |
| **Readiness** | Ready to accept new traffic. | Every backend dependency always succeeds. |
| **Startup probe** | Gives the app time to boot. | Does not replace ongoing readiness. |
| **MCP capability check** | Server version exposes required capabilities. | Old connections survive rollout. |
| **`DRAINING`** | Pod refuses new traffic; finishes in-flight work per policy. | Every SSE stream will close cleanly within budget. |
| **`CLOSED`** | Resources and processes closed. | Backend transactions need no reconciliation. |

### 15.2. Sound Drain Sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant K as Orchestrator
    participant LB as Load balancer
    participant S as MCP Pod A
    participant C as MCP Client
    K->>S: Begin termination / preStop signal
    S->>S: Mark DRAINING / readiness false
    LB->>LB: Stop routing NEW requests to A
    Note over LB,S: Requires propagation window
    S->>S: Finish bounded in-flight tools/call
    S-->>C: Close/end supported streams by policy
    C->>C: Reconnect/discover as needed
    S->>S: Cleanup sessions/resources
    K->>S: Shutdown after grace period
~~~

This is a **design sequence**, not a guarantee that Kubernetes and every ingress synchronize steps automatically. Races exist between readiness flipping false, endpoint propagation, LB deregistration, and active traffic—leave margin and test it.

### 15.3. Rolling Updates with Sessions

If pod A owns session `S-A` and is terminated:

- Cookie affinity to pod A stops working.
- Clients must handle disconnects and **re-establish or invalidate sessions** per revision.
- The Host must refresh catalogs/capabilities if the server version changed.
- Never confuse reconnecting with a guarantee that prior write requests did not run.
- If resumption is supported, verify last event IDs, retention, and ownership.
- If unsupported, clients must open a new session and resume business flows using verified state.

### 15.4. Illustrative Kubernetes Deployment Strategy

~~~yaml
# ILLUSTRATIVE rollout strategy snippet; incomplete as a full
# production Deployment.
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: mcp
          image: example.invalid/inventory-mcp:tested-release
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
~~~

**This YAML is an illustrative fragment, not deployable standalone.** It also assumes the Actuator readiness path is properly configured and secured; do not assume every Spring Boot release exposes it identically. More importantly, **`terminationGracePeriodSeconds=60` does not force the LB to stop routing new traffic on time or manage SSE streams automatically**. Coordinate readiness, drain controllers, proxy deregistration, and host reconnection.

### 15.5. Use Time Budgets Instead of Waiting Forever

Define realistic time budgets:

~~~text
T_readiness_propagation
T_load_balancer_deregistration
T_max_inflight_tool_call
T_stream_close_notification
T_k8s_termination_grace

Design sensible timing relationships among these,
though simple addition cannot guarantee outcomes if infrastructure
enforces hard deadlines or streams stay open forever.
~~~

Long-lived GET SSE streams may need **proactive close-and-reconnect** rather than waiting passively for them to finish before termination. For committed write tools, closing the stream does not roll back the commit.

## 16. Reconnect, Replay, and Resumption: Never Infer from SSE Alone

Streaming connections drop due to mobile networks, gateway idle timers, pod restarts, or expired tokens. Clients need reconnect policies, while **replay** support depends on your MCP revision and mode.

### 16.1. Reconnect Is Not Replay

- **Reconnect:** open a new connection/session or restore transport per profile.
- **Resumption:** fetch missed events/messages via a protocol mechanism.
- **Retry `tools/call`:** re-send an operation, risking duplicate side effects.
- **Idempotency:** backend guarantees the same operation key never creates a second transaction.
- **Reconciliation:** verify whether an operation completed.

These five concepts are distinct. In particular, **`Last-Event-ID`** (when supported for SSE resumption) is not `reserve_stock`'s idempotency key.

### 16.2. When the Server Supports Event Resumption

If the protocol revision and SDK support **event IDs/resumption**:

1. The server emits properly formatted, stream-scoped event IDs.
2. The client persists the last event ID per policy.
3. After disconnecting, the client reconnects per SDK rules.
4. The gateway preserves required headers and event IDs.
5. The server replays within a bounded retention window.
6. Replaying a notification never re-executes side-effecting commands.
7. Cross-tenant event ID/session ownership is enforced.
8. Expired replay windows return a clear error/fallback rather than fabricating events.

If unsupported, **never craft a custom `Last-Event-ID` header and claim resumption works**.

### 16.3. Limiting Retry Storms

Many clients may reconnect simultaneously during a gateway deploy or regional blip. Hosts and gateways need:

- Exponential backoff with jitter.
- Per-server retry budgets and circuit breakers.
- Bounded concurrent reconnect attempts.
- Token refresh via valid OAuth flows without sharing tokens across servers.
- Single-flight catalog refreshes to avoid `tools/list` storms.
- Separate deadlines for connects vs. tool operations.
- Logs/metrics categorizing reconnect reasons.

### 16.4. Data May Change After Reconnect

A restarted server may advertise new tools, updated `inputSchema`/`outputSchema`, or changed resources/prompts. Hosts must never cling forever to a **stale `ToolCallback` snapshot from an old connection**. On invocation, validate **server identity, connection generation, schema, and authorization**, refreshing the catalog per policy.

## 17. Safe Retries, Idempotency, and Transaction State

### 17.1. Three Points of Network Failure

~~~text
A. Gateway rejects the request before forwarding.
B. Backend receives the request but has not/did not finish.
C. Backend COMMITTED, and the response is lost before reaching the client.
~~~

In A, strong transport evidence may show the server never executed the request. In B and C, the client may not know the outcome. **Never use a generic timeout or HTTP 502/503 to assert transaction state.**

### 17.2. Retry Matrix by Tool

| Tool | Side Effect | Appropriate Retry Policy |
|---|---|---|
| **`get_stock`** | Read; idempotent per contract. | Bounded retries while auth and deadlines hold. |
| **`list_documents`** | Read; potentially costly on backend. | Policy- and quota-bounded; avoid retry storms. |
| **`reserve_stock`** | Writes a reservation. | Use operation ID/idempotency; query status. |
| **`create_shipment`** | May create a physical shipment. | Never blindly retry after `UNKNOWN` outcome. |
| **`charge_payment`** | Financial side effect. | Mandatory approval, idempotency, and reconciliation. |
| **`delete_records`** | Irreversible. | Retry only with explicit backend guarantees. |

### 17.3. Example: Timeout After `COMMIT`

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant LB as Gateway/LB
    participant S as MCP Server
    participant DB as Database
    C->>LB: tools/call reserve_stock(operation R1)
    LB->>S: Forward request R1
    S->>DB: Reserve transaction R1
    DB-->>S: COMMIT success
    S-->>LB: Tool success result
    LB--xC: Connection reset/timeout
    C->>C: UNKNOWN completion
    C->>S: Query operation status R1 if API supports it
    S-->>C: SUCCEEDED
~~~

The **idempotency key** should be issued by the host/backend for **one business intent**, persisted alongside a payload fingerprint/status, and reused consistently during reconciliation. A **JSON-RPC request ID** correlates protocol messages on a wire—it does not replace an `operationId`.

### 17.4. Gateway Retry Policies Must Respect Execution Points

An HTTP `POST /mcp` may carry `tools/list` (read) or `reserve_stock` (write); an L7 gateway rarely understands the JSON-RPC method inside the body. Without business-aware inspection, the safest policy is **avoiding automatic POST retries once a request may have reached the backend**, or retrying only with proven infrastructure/idempotency guarantees.

**Never "fix" 504s by increasing LB retry counts** when a write tool could already have committed.

### 17.5. Honest Messaging for Uncertain Results

Appropriate user-facing message:

> The reservation request was sent, but the connection to the warehouse system dropped before the outcome could be verified. I have not submitted another request to avoid duplicate reservations. Please check the status using the request ID before proceeding.

Never claim "reservation succeeded" without evidence; equally, never claim "not reserved" solely because the response dropped.

## 18. Observability: Logs, Metrics, and Distributed Traces

Multi-hop gateway/LB deployments are hard to debug from MCP Server logs alone. Observe **every hop** to pinpoint latency, buffering, disconnects, and auth failures.

### 18.1. Fields to Attach to Requests

| Field | Purpose |
|---|---|
| **`serverId`** | Identifies the MCP Server. |
| **`publicToolName`/`mcpToolName`** | Routes tools, separating public names from internal names. |
| **`transport`** | `streamable-http`, never confused with stdio/legacy. |
| **`protocolRevision`** | Diagnoses upgrade mismatches. |
| **`correlationId`** | Links user requests across host and backend. |
| **`traceId`/`spanId`** | Connects spans across network hops. |
| **`jsonRpcId`** | Matches responses within a connection/protocol context. |
| **`httpStatus`** | HTTP-layer status code. |
| **`mcpErrorCategory`** | Protocol/tool/business error classification. |
| **`durationMs`** | Step-level latency. |
| **`streamTerminationReason`** | `client_cancel`, `idle_timeout`, `upstream_reset`, etc. |
| **`connectionGeneration`** | Distinguishes reconnects from stale catalogs. |

**Never log raw bearer tokens, verbatim session IDs, full JSON-RPC arguments, or private document contents.** Session/request IDs are not trace IDs; never turn unbounded IDs into metric labels.

### 18.2. Useful Metrics for Gateways and Servers

| Conceptual Metric | Purpose |
|---|---|
| **`mcp_http_requests_total`** | Request rate and HTTP status classes. |
| **`mcp_http_request_duration_seconds`** | p50/p95/p99 HTTP latency. |
| **`mcp_tool_call_duration_seconds`** | `tools/call` latency by tool and outcome. |
| **`mcp_active_sse_streams`** | Currently open streams. |
| **`mcp_sse_stream_disconnects_total`** | Disconnect counts by reason. |
| **`mcp_sse_event_flush_delay_seconds`** | Delay from server emit to client receipt (tests/telemetry). |
| **`mcp_gateway_upstream_reset_total`** | Upstream hop reset failures. |
| **`mcp_sessions_active`** | Live stateful sessions. |
| **`mcp_session_not_found_total`** | Session misses routed to wrong backend. |
| **`mcp_client_reconnect_total`** | Reconnect rate. |
| **`mcp_tool_unknown_completion_total`** | Write tools with unverified outcomes. |
| **`mcp_auth_denied_total`** | Auth/permission denials. |
| **`mcp_request_queue_depth`** | Pressure, backlogs, and slow consumers. |
| **`mcp_retry_total`** | Retry counts by category to detect storms. |

These metric names are **application-definable suggestions**, not default Spring AI/MCP SDK metrics. When using Micrometer/OTel, avoid duplicate instrumentation.

### 18.3. Trace Spans Across Multiple Proxies

~~~text
Chat request trace
  ├─ model/tool selection
  ├─ MCP Client tools/call span
  │   ├─ gateway processing
  │   ├─ LB / upstream connection
  │   └─ MCP Server handler
  │       └─ StockService.getStock
  │           └─ DB query
  └─ final response composition
~~~

Gateways may neither emit spans nor forward trace context unless explicitly configured. Never assume W3C `traceparent` automatically crosses every HTTP/STDIO transport. **Correlation is not authority**—never let client-supplied trace headers influence permissions.

### 18.4. Distinguishing Gateway 504s from Tool Errors

A tool may return **`isError: true`** due to insufficient stock even when HTTP is 200 and the MCP Server is healthy. Conversely, a gateway may return HTTP 504 on an idle timeout even though the backend COMMITTED. Dashboards must keep separate:

- HTTP failures.
- JSON-RPC protocol errors.
- Tool business errors.
- Auth failures.
- Unknown business completions.
- Stream idle disconnects.
- Backpressure/overload.

Lumping every "non-success" into HTTP 5xx leads to tuning timeouts or retries in ways that worsen outages.

## 19. Production Troubleshooting by Symptom

### 19.1. Symptom: `tools/list` Works, SSE Delivers No Events

1. Verify the server actually emits events under its SDK/revision.
2. Test direct-to-pod vs. through-gateway with **event-gate**.
3. Check `proxy_buffering`, gzip, caching, and WAF inspection.
4. Check `Accept`/`Content-Type` and HTTP version translation.
5. Verify the client uses a streaming body reader.
6. Across multiple hops, test each hop individually to isolate where flushing stalls.

**Never crank up all timeouts before checking buffering**; buffered streams and severed streams are completely different problems.

### 19.2. Symptom: Streams Drop Regularly After a Fixed Interval

1. Measure time from the last byte/event to disconnect.
2. Compare idle timeouts across client, CDN, gateway, LB, ingress, and server.
3. Verify heartbeats actually traverse every hop unbuffered.
4. Separate request deadlines from SSE idle lifetimes.
5. Check cloud LB maximum connection lifetime caps.
6. Align timeouts per policy and test reconnect/cleanup.

### 19.3. Symptom: Unknown Session After Opening a Session

1. Confirm the active session mode and issued headers.
2. Verify response headers are forwarded/exposed to the client.
3. Confirm the client sends the session ID/cookie back properly.
4. Log owner pod/route in test telemetry.
5. Look for cross-node routing caused by round-robin or flawed header hashing.
6. Implement true sticky routing, a backplane, or stateless mode if suitable.
7. Test reconnection after terminating the owner pod.

### 19.4. Symptom: 401 After Proxy/TLS Offload

1. Distinguish a gateway 401 from a resource-server 401.
2. Check audience, issuer, expiration, and token forwarding.
3. Verify the proxy does not strip `Authorization`.
4. Verify the trusted `Forwarded`/`Host` chain.
5. Test browser CORS preflight separately from the actual request.
6. Never work around production issues with admin tokens or disabled auth.

### 19.5. Symptom: Pod Restarts Trigger Duplicate Requests

1. Check automatic LB retries on POST.
2. Check host reconnect/retry policies.
3. Inspect the `operationId`/idempotency store and transaction states.
4. Verify the client does not mistake JSON-RPC request IDs for operation keys.
5. Verify graceful draining and outbox/audit records.
6. Disable unsafe write-tool auto-retries and run reconciliation.

## 20. Multi-Layered Pre-Release Testing Strategy

You cannot conclude a gateway "supports streaming" from an HTTP 200 or passing unit tests on tool handlers. Combine:

1. **Domain unit tests:** inventory rules, permissions, and idempotency independent of MCP.
2. **MCP adapter/contract tests:** `tools/list`, `tools/call`, `resources/read`, `prompts/get`, schemas, and error mappings.
3. **Direct-to-pod real HTTP tests:** verify the Streamable HTTP server standalone.
4. **Gateway/LB real HTTP tests:** run the identical contract suite through the full topology.
5. **SSE flush/lifecycle tests:** event-gate, slow consumers, cancellation, and cleanup.
6. **Multi-pod tests:** stateful affinity or stateless load balancing.
7. **Security tests:** authn/authz, Host/Origin/Forwarded spoofing, CORS, session ownership.
8. **Fault injection:** timeouts, resets, 503/429, pod restarts, draining.
9. **Performance/soak tests:** active streams, queues, memory, p95/p99, reconnect storms.
10. **`ChatClient` fake-model tests:** routing and tool policies without requiring a live LLM.

### 20.1. Comparing Direct-to-Pod vs. Through-Gateway

~~~text
Test A: MCP SDK Client → http://pod:8080/mcp
Test B: MCP SDK Client → https://mcp.example.invalid/mcp
            (gateway → LB → ingress → pod)

Use:
  identical protocol revision, caller/tenant,
  tool definitions, and test data.

Compare:
  method, headers, content type
  tools/list, tools/call, result/error
  auth/resource permissions
  SSE flush, disconnect, cancellation
  latency and streaming lifecycle
~~~

If A PASSES while B FAILS, inspect **routing, header stripping, TLS, CORS, buffering, timeouts, or session affinity**. If both A and B FAIL, start with the SDK, server, handlers, security, or backend.

### 20.2. MCP Client SDK Test Driver

~~~java
// PSEUDOCODE — test-team-defined interface.
// Not a Spring AI or MCP Java SDK API.
public interface McpGatewayTestDriver extends AutoCloseable {
    void connectAndNegotiate(
        java.net.URI endpoint,
        TestIdentity identity
    );
    java.util.List<ToolDefinition> listTools();

    ToolResult callTool(
        String name,
        java.util.Map<String, Object> arguments
    );

    StreamProbe openServerStreamIfSupported();

    @Override
    void close();
}
~~~

`TestIdentity`, `ToolDefinition`, `ToolResult`, `StreamProbe`, and the driver itself are test-harness abstractions. Real implementations must use the actual **MCP Java SDK/revision**, handling connection/initialize/session flows, HTTP clients, headers, and subscribers/cancellation.

### 20.3. Raw HTTP for Negative Tests

The MCP SDK Client proves two-sided compatibility. A raw HTTP client is valuable for testing malformed JSON, unknown methods, status codes/headers, Origin/CORS, forwarded-header spoofing, `Content-Type`, and raw SSE streaming. **Never equate HTTP 200 with tool success**; parse JSON-RPC `id`/`result`/`error`, `isError`, and `structuredContent`.

### 20.4. First-Event Flush Test

~~~java
// PSEUDOCODE with a test hook controlling the event source.
GatewayStreamProbe probe =
    fixture.openSseStreamViaGateway();

probe.serverEmit("event-one");
assertTrue(
    probe.clientSaw(
        "event-one",
        java.time.Duration.ofSeconds(5)
    )
);

// Event #2 has not been emitted yet. Client already saw #1,
// proving the proxy did not wait for EOF or event #2.
assertFalse(probe.serverHasEmitted("event-two"));

probe.serverEmit("event-two");
assertTrue(
    probe.clientSaw(
        "event-two",
        java.time.Duration.ofSeconds(5)
    )
);

probe.clientClose();
assertTrue(
    probe.serverEventuallyHasNoActiveStream(
        java.time.Duration.ofSeconds(5)
    )
);
~~~

These helpers are test abstractions you must implement. In real MCP tests, the event source must **emit messages valid for your protocol revision**; never inject arbitrary plain text into JSON-RPC responses. Run the test **through the gateway** with bounded deadlines and clean up even when assertions fail.

## 21. Gateway / Load Balancer Test Matrix

Each case records preconditions, protocol revision, server mode, gateway/controller version, request, expected outcome, and evidence. **`NOT_APPLICABLE`** is valid only when an optional capability is not required by the product.

| ID | Scenario | Expected Outcome |
|---|---|---|
| **G01** | Direct `tools/list`. | Valid MCP result. |
| **G02** | Gateway `tools/list`. | Contract matches direct call. |
| **G03** | Gateway `get_stock`. | Accurate `availableQuantity`. |
| **G04** | Authorized gateway `reserve_stock`. | Exactly one reservation created. |
| **G05** | `resources/read` if supported. | URI/data scoped by permissions. |
| **G06** | `prompts/get` if supported. | Valid prompt, zero leaks. |
| **G07** | Wrong path rewrite. | Routing mismatch caught. |
| **G08** | POST blocked by gateway. | Transport not reported healthy. |
| **G09** | GET SSE when supported. | Stream receives events and closes cleanly. |
| **G10** | GET unsupported. | 405/behavior matches revision. |
| **G11** | DELETE session when supported. | Closes the targeted session. |
| **G12** | `MCP-Protocol-Version` stripped. | Version mismatch caught. |
| **G13** | `Mcp-Session-Id` stripped. | Session failure caught. |
| **G14** | `Authorization` dropped. | Safely rejected. |
| **G15** | `Accept` altered. | Clear negotiation mismatch. |
| **G16** | `Content-Type` altered. | Input validation/protocol failure. |
| **G17** | Unknown JSON-RPC method. | Protocol error at correct layer. |
| **G18** | Unknown tool name. | Not confused with method-not-found. |
| **G19** | Notification POST without `id`. | HTTP acknowledgement per contract. |
| **G20** | `application/json` response. | `id`/`result`/`error` parsed cleanly. |
| **G21** | First SSE event. | Reaches client before EOF. |
| **G22** | Compression delayed flush. | Test flags misconfiguration. |
| **G23** | Proxy buffering enabled. | First-event test FAILS. |
| **G24** | WAF holds full response. | Fails streaming SLO. |
| **G25** | SSE across multiple LB hops. | No hop holds events until EOF. |
| **G26** | Slow SSE client reader. | Bounded queues/memory. |
| **G27** | Many concurrent SSE streams. | Concurrency caps and cleanup hold. |
| **G28** | Client closes stream. | Zero leaks, no fake success. |
| **G29** | Short gateway idle timeout. | Pinpoints offending hop. |
| **G30** | Heartbeats through gateway if supported. | Heartbeats are not buffered. |
| **G31** | Tool request deadline. | Finite timeout enforced. |
| **G32** | Long GET SSE lifetime. | Separate reconnect/idle policy. |
| **G33** | HTTP/2 client, HTTP/1.1 upstream. | Transport stays valid. |
| **G34** | Bad TLS certificate/hostname. | Connection rejected. |
| **G35** | Spoofed `Forwarded` header. | Client data untrusted. |
| **G36** | Disallowed `Host`/`Origin`. | Rejected per policy. |
| **G37** | Browser CORS OPTIONS. | Valid preflight without widening permissions. |
| **G38** | Browser needs session header. | `Expose-Headers` set only when permitted. |
| **G39** | Token wrong issuer/audience. | Rejected before side effects. |
| **G40** | Read-only caller invokes `reserve_stock`. | Zero DB writes. |
| **G41** | Tenant A reads tenant B resource. | Object-level denial. |
| **G42** | Stateful session created on pod A. | Follow-up reaches owner/shared state. |
| **G43** | Session hash sends request to pod B. | Test catches unknown session. |
| **G44** | Client SDK drops LB cookie. | Test catches affinity failure. |
| **G45** | User B replays User A's session. | Access denied. |
| **G46** | Stateless mode across multiple replicas. | Requests independent of pod-local state. |
| **G47** | Owner pod restarts. | Clean reconnect/re-establishment. |
| **G48** | New server version alters tool schema. | Refreshes catalog/`ToolCallbacks`. |
| **G49** | Scale-down while SSE open. | Bounded drain and cleanup. |
| **G50** | Readiness false. | New routing stops after propagation. |
| **G51** | Graceful shutdown with in-flight read. | Finishes or fails clearly at deadline. |
| **G52** | `reserve_stock` COMMITS then loses response. | Marked `UNKNOWN` and reconciled. |
| **G53** | Gateway auto-retries POST. | Zero duplicate writes. |
| **G54** | HTTP 503/502. | Bounded retry/breaker per server. |
| **G55** | HTTP 429. | Rate/backoff obeys policy. |
| **G56** | Connection refused. | Finite connect timeout. |
| **G57** | Upstream reset mid-stream. | No fake partial success parsed. |
| **G58** | Log collector fails. | Optional telemetry never hangs tools. |
| **G59** | Two concurrent tenants. | Zero principal/context mixing. |
| **G60** | Two MCP Servers share tool name. | Routed to correct `serverId`. |
| **G61** | Token/session ID in logs. | Redacted; zero secret leaks. |
| **G62** | Malformed/oversized request. | Bounded rejection, no OOM. |
| **G63** | Post-rollout reconnect storm. | Jitter/backoff/quotas hold. |
| **G64** | Event resumption when supported. | Scope, replay window, and ownership hold. |
| **G65** | Event resumption unsupported. | No false PASS reported. |
| **G66** | Gateway deploy while SSE open. | Clear drain/close behavior. |
| **G67** | Browser CORS allowlist changes. | Never enables wildcard credentials. |
| **G68** | Cloud LB timeout shorter than ingress. | Isolates exact disconnecting hop. |
| **G69** | Multiple pods share backend data. | Consistent behavior and authorization. |
| **G70** | MCP SDK upgrade. | Zero protocol/transport regressions. |

**This is a proposed test matrix, not 70 tests already executed.** Mandatory test groups depend on your product; if server notifications/SSE are core features, event flushing, session routing, and reconnection belong in P0—not left until release day.

## 22. Safe Release and Upgrade Process

### 22.1. Before Deployment

1. Pin **Spring AI, MCP Java SDK, Spring Boot, and MCP protocol revision**.
2. Choose stateful vs. stateless and prove actual capabilities.
3. Document gateway/LB/ingress topology and per-hop timeouts.
4. Test both JSON POSTs and SSE through a public-like hostname.
5. Verify TLS, audience, `Origin`/`Host`/`Forwarded`, and CORS if required.
6. Lock down tools/resources/prompts schemas and migration plans.
7. Verify metrics, tracing, and redaction per server/stream.
8. Verify WAF, size, rate, and backpressure budgets.
9. Test session routing across at least two pods if stateful.
10. Test timeout-after-commit and idempotency/reconciliation.

### 22.2. During Deployment

~~~mermaid
flowchart TD
    BUILD["Build / version pin"] --> CANARY["Canary deployment"]
    CANARY --> CHECK["SDK contract + gateway SSE tests"]
    CHECK --> GATE{"Health/auth/stream/drain PASS?"}
    GATE -- No --> ROLLBACK["Hold/rollback"]
    GATE -- Yes --> SHIFT["Shift traffic gradually"]
    SHIFT --> DRAIN["Drain old pods"]
    DRAIN --> VERIFY["Verify streams, sessions, reconnects"]
    VERIFY --> DONE["Release complete"]
~~~

A canary with green liveness is not enough; verify MCP methods and stream delivery through the proxy, especially when upgrading transport SDKs or altering ingress configs.

### 22.3. After Deployment

- Compare 401/403, 429, HTTP 5xx, JSON-RPC errors, and tool business errors.
- Monitor p95/p99 latency, active streams, idle disconnects, and reconnect storms.
- Monitor unknown-session rates and cross-pod traffic.
- Monitor per-hop latency to gateway and backend.
- Monitor memory, CPU, thread, and scheduler saturation.
- Monitor `UNKNOWN` operations and reconciliation backlogs.
- Monitor tool catalog versions and schema drift.
- Never close an incident merely because the health endpoint returns 200.

### 22.4. Rollback Does Not Restore Sessions or Undo Transactions

A newer server may have issued session IDs or executed transactions before rollback. Hosts must **re-discover/re-authenticate** and reconcile operation status. Rollbacks neither cancel committed reservations nor move sessions back to old nodes.

### 22.5. Upgrading Tool Contracts While Old and New Pods Coexist

If `tools/list` on pod A advertises **`reserve_stock` v1** while pod B advertises **`reserve_stock` v2** with different required fields, a non-session-affine load balancer can mismatch the catalog the model sees against the server executing the call.

Choose a verified strategy:

1. Keep schemas backward-compatible across the deployment window.
2. Version tool names/aliases with matching semantics and permissions.
3. Deploy backends supporting both versions during transition.
4. Partition traffic by client/contract version or session if needed.
5. Refresh the `ToolCallback` catalog/generation on version changes.
6. Never auto-map tools via fuzzy name matching.
7. Never fail over a write POST to another version after a timeout without checking operation status.

## 23. Lab: Deploying `warehouse-mcp` Behind a Gateway

Prepare **two MCP Server pods** exposing **`get_stock`** and **`reserve_stock`** against a fake/test database, plus optional resources/prompts if supported by your revision, a test gateway/NGINX ingress, and an MCP Client SDK test client.

### 23.1. Part A — Baseline

1. Pin library versions and protocol revision.
2. Run the internal Streamable HTTP endpoint, e.g. `/mcp`.
3. Use an MCP Client to test connect/negotiation per revision.
4. Seed SKU-18 with `onHand` 70, `reserved` 28 → `available` 42.
5. Call `tools/list` and `get_stock`, validating `structuredContent`.
6. Call `reserve_stock` with a host-managed operation ID.
7. Verify permissions, schemas, and database side effects.
8. Save baseline traces/latencies for comparison through the gateway.

### 23.2. Part B — Proxy and Streaming

1. Place a gateway/LB in front of pods with test TLS.
2. Preserve HTTP methods, request/response headers, and paths.
3. Configure response streaming and limits.
4. Test `tools/list` and `tools/call` through the gateway.
5. Verify event #1 arrives before event #2/EOF.
6. Test compression/WAF and check for buffering.
7. Simulate a slow consumer and verify bounded memory/queues.
8. Test idle timeouts and heartbeats if supported.
9. Close the client stream and verify cleanup.
10. Document any unsupported capabilities transparently.

### 23.3. Part C — Multi-Pod and Security

1. Run at least two backend pods and verify readiness.
2. If stateless: confirm requests succeed across any healthy pod.
3. If stateful: log the owner pod when a session is issued.
4. Test follow-up routing via headers/cookies; avoid the hash-only trap.
5. Restart the owner pod and verify reconnect/session behavior.
6. Test two tenants, a wrong token audience, and a read-only user.
7. Send spoofed `Origin`/`Host`/`Forwarded` headers and verify edge rejection/overwriting.
8. Test browser CORS OPTIONS if browser clients are supported.
9. Verify zero raw tokens, session IDs, or sensitive tool payloads appear in logs.
10. Verify per-resource and per-tool authorization directly at the backend.

### 23.4. Part D — Fault Injection and Rolling Updates

1. Open a long SSE stream alongside an active `tools/call`.
2. Transition the pod to `DRAINING` and flip readiness false.
3. Observe LB deregistration propagation and in-flight behavior.
4. Start a new pod, reconnect, and refresh the catalog.
5. Simulate `reserve_stock` COMMITTING with a severed response.
6. Query status using the same operation ID; confirm no second reservation is created.
7. Inject 429, 502, 503, idle timeouts, and TCP resets.
8. Verify backoff/jitter, retry budgets, and circuit breakers.
9. Verify `docs-mcp` or other MCP Servers stay healthy while inventory fails.
10. Verify logs/metrics/traces pinpoint which hop failed.
11. Upgrade schemas across two pod versions and confirm write tools never run under a mismatched contract.
12. Re-run tests via the public-like URL after rollback.

### 23.5. Acceptance Criteria

~~~text
Criterion                                                    | Expected
-------------------------------------------------------------+---------
MCP SDK client succeeds direct and through gateway           | PASS
tools/list & tools/call schemas and results consistent       | PASS
Path/method/headers match protocol revision                  | PASS
First SSE event reaches client before EOF                    | PASS
Legacy SSE never confused with Streamable HTTP               | PASS
No unbounded buffering across gateway/LB/ingress             | PASS
Idle/request/write deadlines properly separated              | PASS
Stateful affinity or stateless scale-out proven              | PASS
Session ID never substitutes for OAuth/authorization         | PASS
TLS/Origin/Host/Forwarded enforced at trusted boundary       | PASS
Bearer audience and tool/object scopes accurate              | PASS
Browser CORS valid if browser clients supported              | PASS
Rolling updates coordinate readiness/drain/reconnect         | PASS
Write-tool timeout creates zero duplicate transactions       | PASS
LB never retries side-effecting POSTs without guarantees     | PASS
Slow consumers and active streams bounded                    | PASS
Client cancel/close releases streams and sessions            | PASS
Observability distinguishes gateway, MCP, and backend errors | PASS
Other servers stay isolated when inventory fails             | PASS
Unsupported capabilities marked NOT_APPLICABLE               | PASS
~~~

### 23.6. Self-Check Questions

**Q1.** Does `tools/list` returning 200 through a gateway prove SSE streaming works?

**Hint:** No; `tools/list` may return plain JSON. You must test SSE flushing before EOF.

**Q2.** Why might `proxy_buffering off` at the ingress not be enough?

**Hint:** An upstream WAF, CDN, or cloud LB in front may still buffer; test across all hops.

**Q3.** Why can hashing `Mcp-Session-Id` route a pod A session to pod B?

**Hint:** The initial request has no ID yet, and the ID generated by pod A does not necessarily hash back to A.

**Q4.** Do sticky cookies replace authentication?

**Hint:** No; session affinity never grants permissions.

**Q5.** Should a GET SSE stream share the same deadline as `reserve_stock`?

**Hint:** Not necessarily; stream idle/reconnect lifetimes and write operations have different time profiles.

**Q6.** Does a timeout after `reserve_stock` guarantee it never COMMITTED?

**Hint:** No; reconcile via the operation ID.

**Q7.** Why can retrying every HTTP `POST /mcp` be dangerous?

**Hint:** The JSON-RPC body may contain a write tool that already committed.

**Q8.** Does readiness flipping false stop all traffic instantaneously?

**Hint:** No; endpoint propagation delays and in-flight requests still exist.

**Q9.** Does WebFlux backpressure guarantee a cloud LB won't buffer?

**Hint:** No; each hop maintains its own queues and buffers.

**Q10.** Are GET, DELETE, and resumption mandatory in every revision?

**Hint:** No; verify against your pinned capabilities and mode.

**Q11.** Does CORS replace OAuth and per-tool authorization?

**Hint:** No; CORS governs browser cross-origin access, not authorization.

**Q12.** Why must gateway integration tests re-run after upgrading MCP Java SDK even if unit tests pass?

**Hint:** Transport framing, session mechanics, and headers can change independently of business logic.

## 24. Summary

1. **True streaming means clients receive events while the stream stays open**, not merely seeing `Content-Type: text/event-stream`.
2. **Streamable HTTP differs from legacy HTTP+SSE**; test methods, paths, and headers against your revision.
3. **Gateways/LBs/ingresses must preserve JSON-RPC semantics**, never rewriting or wrapping payloads arbitrarily.
4. **Buffering, compression, WAFs, and idle timeouts** are top causes of broken SSE.
5. **Timeouts must be planned hop by hop**, separating operation deadlines from stream lifetimes.
6. **Heartbeats help only when they pass unbuffered through every hop**, and never replace security.
7. **Stateless mode enables horizontal scaling when contracts permit**, without eliminating business state.
8. **Stateful sessions require true owner routing or a backplane**, not just a header or cache.
9. **Simple session-header hashing can fail right after session creation**; sticky cookies also require client SDK support.
10. **TLS, trusted `Forwarded`/`Host`/`Origin`, token audiences, and per-tool authorization** must be enforced independently.
11. **NGINX/Kubernetes annotations depend on controller and version** and are not portable.
12. **Never blindly retry `POST /mcp`**, as write tools may commit before responses drop.
13. **Readiness, draining, rolling updates, and reconnection must coordinate**, rather than relying solely on grace periods.
14. **SSE resumption is neither `tools/call` retry nor idempotency**.
15. **WebMVC/Servlet and WebFlux/reactive have distinct lifecycles** requiring async, cancellation, and context checks.
16. **WAFs, rate limits, bounded buffers, and quotas** must protect both streaming and security.
17. **Per-hop logs, metrics, and traces** separate gateway timeouts from business errors.
18. **Comparing direct-to-pod vs. through-gateway** isolates network/proxy faults quickly.
19. **Multi-pod session, timeout-after-commit, and rollout tests** matter more than a single happy-path check.
20. **The goal is a reliable, recoverable, authorized MCP contract**, not merely an endpoint returning 200.

In the **SPRING_AI_MCP** module, `ChatClient` and MCP Client let AI applications invoke tools, resources, and prompts under a unified contract—and **the gateway or load balancer is part of that operational contract**. Production success requires **valid JSON-RPC, real SSE flushing, isolated multi-node sessions/tenants, safe drain-and-reconnect upgrades, and timeouts that never duplicate side effects**. Verify all of these across the full network path, not just in config files on paper.
