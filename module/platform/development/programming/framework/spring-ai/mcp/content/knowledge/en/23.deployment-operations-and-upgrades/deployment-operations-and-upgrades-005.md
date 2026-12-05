# Horizontal Scaling Based on Protocol Version Session Requirements

## Context and Objectives

In **Spring AI MCP** (`SPRING_AI_MCP`), a Spring AI application uses an MCP Client to consume tools, resources, and prompts and integrate tool calls into `ChatClient`. When many users invoke MCP tools concurrently, an MCP Server may need **horizontal scaling** from a single process to multiple replicas behind a load balancer. However, increasing `replicas` does not automatically guarantee protocol correctness: a request may depend on a **session stored on a previous replica**, or it may already be **stateless under a newer revision**.

This lesson in the **Deployment, Operations, and Upgrades** chapter guides decisions on **session affinity, stateless operation, distributed state, and failover** based on the exact MCP protocol version in use. Our running scenario is `orders-mcp`, a server providing `get_order_status` (read-only) and `create_return_request` (side-effecting), serving multiple `ChatClient` instances.

After this lesson, you will be able to:

1. Distinguish the MCP **handshake era (`2025-11-25` and earlier)** from **modern stateless (`2026-07-28`)**.
2. Explain `initialize`, `Mcp-Session-Id`, HTTP 400/404, `DELETE`, sticky routing, and legacy SSE mechanics.
3. Decide when to use session affinity, an owner directory, Spring AI `STATELESS`, or `MODERN`.
4. Design modern `_meta`, `server/discover`, MRTR sealed `requestState`, and `subscriptions/listen` across multiple replicas.
5. Store business state via explicit handles and shared databases rather than accidentally coupling it to a process.
6. Design rollouts, graceful draining, authentication/tenant isolation, concurrency, idempotency, and observability.
7. Test cross-pod calls, failover, protocol mismatches, continuations, catalog consistency, and crash-after-commit recovery.

> **Key Protocol Milestone:** MCP `2026-07-28` has been released, **removing `initialize` and protocol-level sessions** so each request carries everything it needs. Spring AI provides `STATELESS` (a stateless server deployment variant for legacy) and `MODERN` (supporting the `2026-07-28` revision); **they are not the same thing**. The modern MCP Java SDK added modern support starting in 2.2.0 per official docs, though you must verify support in your project's actual dependencies/BOM. Never apply 2025 session rules to 2026 or vice versa.

## 1. Version Map: Different Session Requirements

| Aspect | MCP `2025-11-25` & Handshake Era | MCP `2026-07-28` Modern |
| --- | --- | --- |
| Logical connection start | `initialize` → `notifications/initialized` | **No** initialize handshake |
| Capability discovery | `InitializeResult` | `server/discover` if the client wants it |
| Protocol session | HTTP server **may** issue `Mcp-Session-Id` | **`Mcp-Session-Id` removed** |
| Protocol version | Negotiated during initialize; HTTP version header per contract | Every request carries version in `_meta` and HTTP header |
| Client capabilities | Exchanged during initialize | Included in `_meta` per request |
| Server-to-client input | Legacy server-to-client requests/streams | MRTR: `input_required` + `inputResponses` |
| HTTP transport | POST; GET SSE if supported | POST returning JSON or short-lived SSE response |
| Update notifications | Legacy notifications, GET SSE if supported | `subscriptions/listen` |
| SSE resumability | `Last-Event-ID` if implementation supports it | Legacy `Last-Event-ID` mechanism not used |
| Scale-out | If sessions live in-process, requires affinity/state recovery | Protocol requests can hit any pod |
| Business state | May live in DB or session; avoid process coupling | Explicit handles + shared durable storage |

**Two false claims:** "MCP always requires sticky sessions" and "using HTTP makes MCP automatically stateless." You must check the **actual protocol revision + server transport implementation + capabilities** for your real versions.

### 1.1. MCP Sessions Differ from HTTP Connections and Business Sessions

- **MCP protocol session:** logical session between MCP Client and Server in the handshake era, optionally identified via an HTTP session ID.
- **HTTP/TCP connection or SSE stream:** transport channel; a single legacy MCP session may span many HTTP requests/streams.
- **Business state:** shopping carts, drafts, orders, jobs, and approvals; these can persist **even in sessionless modern mode**.
- **`ChatClient` conversation:** chat history and model–tool loops; distinct from MCP sessions or user IDs.

Never use `Mcp-Session-Id` or JSON-RPC `id` for business authorization in place of an authenticated actor.

## 2. Legacy Streamable HTTP: How Sessions Are Issued

A `2025-11-25` client may initialize:

~~~http
POST /mcp HTTP/1.1
Host: orders.example.test
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"support-app","version":"1.0"}}}
~~~

The server **may** respond with a session ID in the HTTP response carrying `InitializeResult`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: opaque-7c19

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"orders-mcp","version":"1.0"}}}
~~~

The session ID here is illustrative; production requires unpredictable, spec-compliant IDs that reveal no internal details. If the server **issues** an ID, the client must include it on subsequent HTTP requests:

~~~http
POST /mcp HTTP/1.1
Mcp-Session-Id: opaque-7c19
MCP-Protocol-Version: 2025-11-25
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"get_order_status","arguments":{"orderId":"ORD-101"}}}
~~~

This `tools/call` occurs after the client sends `notifications/initialized`. Not every legacy server issues a session header; if none is issued, the client **must not fabricate** one and treat it as server-owned.

### 2.1. Distinguishing 400, 404, and 405

| `2025-11-25` Scenario | Protocol Behavior | Handling |
| --- | --- | --- |
| Server requires session but header missing (outside initialize) | Server **should** return HTTP 400 | Inspect client/proxy and lifecycle |
| Session terminated or non-existent | Server **must** return HTTP 404 | Client **must** re-run `initialize` without the old ID |
| Client sends `DELETE` to end session | May return 405 if unsupported | Do not treat 405 as a backend tool failure |

**404 due to an expired session** is not the same as 404 from a wrong URL path. Classify using HTTP context, session headers, and lifecycle phase; never infinitely retry with a dead session ID.

### 2.2. Losing a Session Does Not Prove Business Failure

If `create_return_request` committed on the server before a proxy severed the response, the client may lose its session and receive 404 on the next call. **Never assume "the transaction rolled back".** Query backend idempotency/status records to confirm the outcome.

## 3. Why Round-Robin Load Balancing Breaks Legacy Mode

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as pod-A
    participant B as pod-B
    C->>LB: initialize without session ID
    LB->>A: Forward
    A-->>C: 200 + Mcp-Session-Id = S7
    C->>LB: tools/call + S7
    LB->>B: Round-robin
    B-->>C: 404 unknown session
    Note over C: B does not know S7 stored in A's memory
~~~

If the MCP Server keeps runtime sessions in process memory, a request carrying `S7` routed to `pod-B` will not find the runtime session created on `pod-A`. Scaling from 1 to 3 replicas can **reduce reliability** even while every pod is healthy.

### 3.1. Which Types of State Must Be Shared?

| State | Example | Solved by Redis Key-Value Alone? |
| --- | --- | --- |
| Session ID → owner mapping | `S7 → pod-A` | Enables building a session-aware router |
| Negotiated protocol/capabilities | SDK session context | Only if the SDK supports restoring from a store |
| Open HTTP SSE stream | Socket owned by `pod-A` | **No**; live sockets do not move via Redis |
| Pending elicitation/sampling | Server-to-client exchange | Requires session-aware runtime design |
| Progress/event replay | Events for an SSE stream | Requires an event store and replay semantics |
| Business return draft | `draftId` | Should live in a shared backend |
| Idempotency record | Key + payload + outcome | Should live in a shared durable/transactional store |

**Writing a session ID to Redis does not synchronize SDK state or migrate open SSE sockets.** Choose routing or transports with appropriate implementations.

## 4. Strategy A: Session Affinity for Legacy Servers

In this model, all HTTP requests carrying session `S7` are routed to owner `pod-A`, including POST, GET/SSE, and DELETE if used:

~~~mermaid
flowchart TD
    Client["Client with S7"] --> Gateway["Session-aware gateway"]
    Gateway --> Mapping["Lookup owner: S7 to pod-A"]
    Mapping --> A["pod-A handles S7"]
    Gateway -.-> B["pod-B does not own S7"]
    Gateway -.-> C["pod-C does not own S7"]
~~~

**Pros:** compatible when the runtime keeps sessions in memory; minimal handler changes. **Cons:** pinning skews load, active SSE streams are hard to drain, pod crashes destroy sessions, and scale-down needs special policies.

### 4.1. Are Sticky Cookies Enough?

An ingress may support sticky cookies, yet an MCP Client SDK is **not required** to behave like a browser cookie jar. If the client fails to send the cookie from `initialize` onto `tools/call` or GET SSE, affinity breaks. Always **test with the real Client SDK** before choosing cookie-based routing.

### 4.2. Never Arbitrarily Hash Session IDs to Pods

Suppose `pod-A` issues a random session ID. Routing via `hash(sessionId) % replicaCount` **does not guarantee** landing back on `A`. You need a **session owner directory** or a securely designed shard-encoded ID format. An unauthenticated header must never be treated as authorization.

## 5. Strategy B: Session-Aware Gateway with an Owner Directory

A platform-operated gateway can maintain a mapping:

~~~text
On initialize response from pod-A:
    read Mcp-Session-Id = S7
    record S7 -> pod-A with TTL/lease

On next request carrying S7:
    authenticate caller and select correct MCP resource
    validate session binding/known owner
    forward to pod-A

On expired/unknown S7:
    do not choose random backend
    return legacy-expired behavior
    allow client to reinitialize without old ID
~~~

This is **application pseudocode**, not a built-in feature of Kubernetes Service or a Spring AI starter.

Things to verify:

- Session mappings have TTLs, owner generations, and cleanup on session termination.
- When an owner pod dies, its mappings invalidate; never pin permanently to dead endpoints.
- Bind owner lookups to authenticated principals/tenants/contexts.
- Never use raw session IDs as metric labels; keep raw session IDs and secrets out of logs.
- Handle rolling drains for existing sessions, new sessions, and network partitions.
- The gateway must not pretend to reconstruct runtime session state unsupported by the SDK.

### 5.1. Is SDK-Layer Session Sharing Easy?

Verify whether the SDK transport provides a shared session store extension **with full runtime semantics**. Caching `sessionId → metadata` is not enough for open streams, pending server-to-client requests, progress updates, and per-client state. Without a compatible distributed session implementation, **session affinity** can be safer and simpler.

## 6. Strategy C: Spring AI `STATELESS` for Legacy

Spring AI provides a `STATELESS` HTTP server mode geared toward request/response execution without cross-call sessions for cloud-native deployments:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        protocol: STATELESS
~~~

`STATELESS` in Spring AI is a **starter mode**, distinct from `MODERN` per the `2026-07-28` revision. In documented stateless server builds:

- No MCP session is retained across requests.
- Serves request-local tools/resources/prompts.
- Has limitations for server-to-client message requests (such as legacy elicitation, sampling, or ping).
- Cannot store critical business state in singleton/pod fields and expect another replica to read it.
- Must test client/SDK support and stream/notification needs for your exact use case.

Never mistake `protocol: STATELESS` for authentication, distributed transactions, or full feature parity with `STREAMABLE`.

## 7. Legacy SSE, `Last-Event-ID`, and Session Routing

In the handshake era, Streamable HTTP can use GET/SSE and POST response streams. When the server supports resumability, clients may send `Last-Event-ID` to resume the right stream:

~~~http
GET /mcp HTTP/1.1
Accept: text/event-stream
Mcp-Session-Id: S7
MCP-Protocol-Version: 2025-11-25
Last-Event-ID: stream-3-event-57
~~~

**This is a legacy example**; not every SDK/server provides an event store. When resumption is supported:

1. The server persists/retrieves events and identifies the exact originating stream.
2. Never replay an event to another session, stream, or tenant.
3. Event IDs and retention match timeout/reconnect windows.
4. Never re-send the same message across multiple streams outside the contract.
5. A dropped stream does not automatically mean the client canceled the operation.

When `pod-A` holds the SSE socket, Redis can store events yet **cannot transfer the socket**. Reconnecting to `pod-B` works only if the SDK and replay architecture truly support cross-pod resumption.

**Modern `2026-07-28` removed legacy `Last-Event-ID` resumption.** Do not apply identical resume tests across both eras; when a modern stream drops, resolve the outcome and re-issue requests per idempotency/authorization policy rather than assuming stream replay.

## 8. Spring AI Configuration for Legacy Streamable HTTP

Example with the WebMVC starter:

~~~xml
<!-- Requires matching Spring AI BOM / Spring Boot version -->
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
~~~

A `STREAMABLE` server uses legacy transport/protocol mechanics per your supported version. **It does not automatically enable session-aware ingress or a distributed session store.** If using WebFlux, choose `spring-ai-starter-mcp-server-webflux` with proper reactive/non-blocking handling; `type: SYNC/ASYNC` changes the programming model, not session routing.

Documented legacy client configuration can look like:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.test
              endpoint: /mcp
~~~

Never inject a static `Mcp-Session-Id` via a WebClient filter. **The MCP Client transport must manage initialize/headers/lifecycle**, while the gateway routes by owner when the server issues a session ID.

## 9. Modern `2026-07-28`: Every Request Is Self-Describing

In modern mode, **there is no `initialize`, `notifications/initialized`, or `Mcp-Session-Id`**. Clients can call `server/discover` to learn capabilities and versions, though that is not a session-creating handshake.

Abbreviated modern request example:

~~~http
POST /mcp HTTP/1.1
Host: orders.example.test
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2026-07-28
Mcp-Method: tools/call
Mcp-Name: get_order_status

{"jsonrpc":"2.0","id":101,"method":"tools/call","params":{"name":"get_order_status","arguments":{"orderId":"ORD-101"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{},"io.modelcontextprotocol/clientInfo":{"name":"support-app","version":"1.0"}}}}
~~~

Illustrative response when a tool completes:

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "result": {
    "resultType": "complete",
    "content": [
      {
        "type": "text",
        "text": "Order ORD-101 is in transit."
      }
    ]
  }
}
~~~

Modern `resultType: complete` contrasts with `input_required` when additional input is needed. Do not add `resultType` as a mandatory expectation for legacy `2025-11-25` responses.

### 9.1. Per-Request Metadata and HTTP Headers

| Location | Field | Meaning |
| --- | --- | --- |
| HTTP | `MCP-Protocol-Version` | Protocol version; must match `_meta` |
| HTTP | `Mcp-Method` | JSON-RPC method name, aids routing |
| HTTP (when applicable) | `Mcp-Name` | Target tool/prompt/resource name |
| `params._meta` | `io.modelcontextprotocol/protocolVersion` | Request protocol version |
| `params._meta` | `io.modelcontextprotocol/clientCapabilities` | Relevant client capabilities |
| `params._meta` | `io.modelcontextprotocol/clientInfo` | Client identity metadata, if sent |

The server must verify **header/body agreement**. Modern `HeaderMismatch` (`-32020`) is not a business authorization error. `Mcp-Method`/`Mcp-Name` assist gateway routing—they **do not grant permissions** or prove the caller can invoke the tool.

### 9.2. Round-Robin in Modern Mode

~~~mermaid
sequenceDiagram
    participant C as Modern MCP Client
    participant LB as Round-robin LB
    participant A as pod-A
    participant B as pod-B
    C->>LB: POST tools/list + _meta
    LB->>A: Forward
    A-->>C: tools/list
    C->>LB: POST tools/call + _meta
    LB->>B: Forward
    B->>B: Load authorized business state
    B-->>C: Tool result
~~~

**The protocol requires no sticky routing**, because every request carries its own version and capabilities. However, if `pod-A` keeps a business draft in RAM and `pod-B` cannot access it, the app still fails. Modern solves **the protocol-session requirement**, not database synchronization, auth policies, secrets, or business transactions.

## 10. Modern MRTR: Shared Request-State Secret Requirement

Modern uses **Multi Round-Trip Requests (MRTR)** to request further client input without requiring server-initiated requests over a persistent session. A handler may return `resultType: input_required` containing an elicitation prompt and a server-sealed `requestState`; the client submits `inputResponses` on the follow-up call.

~~~mermaid
sequenceDiagram
    participant C as Modern MCP Client
    participant LB as LB
    participant A as pod-A
    participant B as pod-B
    C->>LB: tools/call draft_return
    LB->>A: Forward
    A-->>C: input_required + sealed requestState
    Note over C: UI collects valid input/confirmation
    C->>LB: tools/call with inputResponses + requestState
    LB->>B: Forward
    B->>B: Verify state, actor and domain policy
    B-->>C: complete result
~~~

In documented Spring AI modern servers, there is a `spring.ai.mcp.server.modern.request-state-secret` property. When unconfigured, the server may generate a random **per-instance** key: `pod-B` **cannot** verify a `requestState` sealed by `pod-A`, forcing continuations back to `A`. That reintroduces an **implementation-level affinity requirement despite a stateless modern protocol**.

Example shared secret configuration:

~~~yaml
spring:
  ai:
    mcp:
      server:
        protocol: MODERN
        modern:
          request-state-secret: ${MCP_MRTR_STATE_SECRET}
          request-state-ttl: 10m
~~~

Current library docs require at least 32 bytes for `request-state-secret` in this mechanism; inject via a secret manager or Kubernetes Secret with tight read permissions. All replicas must share **compatible keys** with a rotation/TTL plan, verified against your actual SDK API.

**Never confuse a sealed `requestState` with business approval:** still verify principal, tenant, object ownership, user confirmation, and validity on the second round. If the secret rotates mid-rollout, pending continuations can fail; never assume the SDK supports a multi-key keyring automatically.

### 10.1. Never Use MRTR as a Side-Effecting Probe

When testing `pod-A → pod-B`, use safe fixtures. If a tool issues refunds, keep idempotency, confirmation, and transactions intact; cryptographic verification of a continuation **never authorizes** bypassing financial guardrails.

## 11. Modern `subscriptions/listen` and Catalog Caching

Modern uses `subscriptions/listen` for subscribe/notify updates (such as list-changed or resource-updated notifications), rather than legacy GET SSE sessions broadcasting freely. A listen request can hold an open response stream:

- That open stream belongs to **the instance holding the HTTP response**.
- If the pod dies or the connection drops, the client must **re-subscribe** per contract/SDK; sockets do not migrate between pods.
- If `pod-B` updates the catalog while a subscriber listens on `pod-A`, a shared event bus or cross-replica distribution mechanism is needed so subscribers receive updates.
- Events and subscriptions require lifecycles, authorization, TTLs/caps, and cross-tenant isolation.
- Reverse proxy idle timeouts/keepalives must accommodate long-lived streams, and graceful shutdown must drain streams cleanly.

### 11.1. Modern Cache Hints

`tools/list`, `prompts/list`, and `resources/list` may include `ttlMs` and `cacheScope` under the modern revision. During scale-out:

1. Replicas must expose compatible schemas during mixed-version rollouts.
2. Use `PUBLIC` only when data is genuinely public; tenant-specific catalogs require private scoping.
3. Cache TTLs/invalidation must stay consistent with event notifications and permissions.
4. Catalog caching never replaces server-side authorization during `tools/call`.

**Modern statelessness does not mean zero streaming**: streams are scoped to individual requests rather than protocol-level sessions. Legacy `Last-Event-ID` and modern `subscriptions/listen` are distinct mechanisms.

## 12. Business State Must Live in Explicit Handles and Shared Backends

Example return workflow:

~~~text
prepare_return(orderId) -> {"draftId":"DRAFT-42"}
submit_return(draftId, idempotencyKey) -> {"returnRequestId":"RET-98"}
~~~

`draftId` is an **application handle**, not `Mcp-Session-Id`. Every replica loads the draft by ID from the shared backend and **verifies actor, tenant, ownership, expiry, and state** before reading or updating it.

~~~text
return_draft:
  draft_id
  tenant_id
  owner_subject
  order_id
  status
  version
  expires_at

idempotency_record:
  tenant_id
  actor_id
  operation
  key_hash
  normalized_payload_hash
  outcome_status
  result_reference
~~~

This is a **suggested domain schema**, not an MCP schema. Across multiple replicas, enforce unique constraints, optimistic locking, or transactions/leases; an in-JVM `ConcurrentHashMap` cannot prevent double-submits.

### 12.1. Illustrative Java Service

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReturnDraftService {

    private final ReturnDraftRepository drafts;
    private final ReturnPolicy policy;

    public ReturnDraftService(
            ReturnDraftRepository drafts,
            ReturnPolicy policy) {
        this.drafts = drafts;
        this.policy = policy;
    }

    @Transactional(readOnly = true)
    public ReturnDraftView getDraft(
            AuthenticatedActor actor, String draftId) {
        ReturnDraft draft = drafts
                .findVisibleTo(draftId,
                        actor.tenantId(), actor.subject())
                .orElseThrow(ResourceNotAccessibleException::new);
        policy.requireCanRead(draft, actor);
        return new ReturnDraftView(
                draft.id(), draft.status(), draft.expiresAt());
    }
}
~~~

`ReturnDraftRepository`, `ReturnDraft`, `ReturnPolicy`, `AuthenticatedActor`, `ReturnDraftView`, and the exception are **application-defined types** requiring real implementations. This snippet illustrates why you never look up business objects from an SDK session map. Write operations additionally require confirmation, idempotency, concurrency controls, and auditing.

## 13. Configuring Modern Spring AI MCP Server and Client

Per Spring AI docs supporting MCP revision `2026-07-28`, a WebMVC server may use:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 2.0.0
        type: SYNC
        protocol: MODERN
        modern:
          mcp-endpoint: /mcp
          request-state-secret: ${MCP_MRTR_STATE_SECRET}
          request-state-ttl: 10m
          list-ttl: 0
~~~

Pick `spring-ai-starter-mcp-server-webmvc` or `spring-ai-starter-mcp-server-webflux` matching your execution model. Spring AI modern relies on newer SDK APIs, so pin compatible Spring AI and MCP Java SDK versions and test `@McpTool`/`@McpResource`/`@McpPrompt` registration over the real transport.

A modern client in Spring AI versions supporting this property can use:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.test
              endpoint: /mcp
              protocol: MODERN
~~~

Key points to watch:

- `protocol: MODERN` is a **connection protocol choice**, not a directive to "strip session headers" when talking to a legacy server.
- In modern mode, clients do not wait for `initialize` and servers must not require `Mcp-Session-Id`.
- If an older Spring AI starter ignores this property, **do not assume** the client switched to modern.
- Fetch `request-state-secret` from a secret manager; never hardcode literals in source control.
- Verify `server/discover` and client capabilities per version; never assume all MCP SDKs fall back identically.
- Connect over TLS and enforce authority, audience, Origin, and domain authorization independently of transport sessions.

### 13.1. Can Modern Run Over STDIO?

Yes, with supporting starters/SDKs. However, **STDIO is not HTTP round-robin load balancing**: the client/host spawns a child process and talks over pipes. Scaling STDIO horizontally means scaling host processes or shifting the workload to an orchestrated HTTP service. Even in modern mode, never assume every request passing over an STDIO process belongs to the same conversation or user session.

### 13.2. Do Not Judge Modern Health by `initialize` Metrics

A dashboard showing `initialize_success_rate=0` can be **completely normal in modern mode**, because the protocol omits `initialize`. Measure `server/discover` (if used), per-request validation, model tool calls, in-flight operations, errors, and business outcomes instead.

## 14. Version-Aware Gateway When Serving Both Legacy and Modern

During a migration, both client eras may coexist. A clean, testable architecture separates endpoints or pools:

~~~mermaid
flowchart TD
    L["Legacy clients 2025"] --> Gateway["Gateway / Ingress"]
    M["Modern clients 2026"] --> Gateway
    Gateway -->|"Legacy endpoint + owner routing"| Legacy["Legacy STREAMABLE pool"]
    Gateway -->|"Modern endpoint + round robin"| Modern["Modern pool"]
    Legacy --> DB["Shared business database"]
    Modern --> DB
~~~

Paths such as `/mcp/legacy` and `/mcp/modern` are **suggested routes**, not endpoints automatically created simultaneously by Spring AI. If a single endpoint must speak both eras, verify the SDK/server/gateway **genuinely supports** version negotiation/routing and back it with thorough integration tests.

### 14.1. Dispatch Rules by Request Type

| Request | Sound Rule |
| --- | --- |
| Legacy `initialize` without session ID | Pick a replica able to accept a new session |
| Legacy request carrying session ID | Route to owner or compatible distributed session runtime |
| Legacy missing ID when server requires it | Do not auto-assign a session; reject per policy |
| Legacy session unknown/expired | Return 404 / reinitialize; never try a random pod |
| Valid modern `2026-07-28` POST | Any healthy compatible replica |
| Modern MRTR continuation | Any replica **provided** sealed-state secret and backend state match |
| Modern `subscriptions/listen` | Keep single-request response stream; re-subscribe on disconnect |
| Body/header/version mismatch | Reject; never silently downgrade |

The gateway must preserve security context and verify the target resource endpoint. In modern mode, `Mcp-Method`/`Mcp-Name` are convenient headers for routing/metering, **yet the server must verify they match the JSON body**. A self-asserted `Mcp-Name: approve_refund` header does not authorize that tool.

### 14.2. Avoid Routing on Cookies That Clients Never Send

If legacy uses session-affinity cookies, run a real MCP Client test:

~~~text
initialize on A
  -> inspect Set-Cookie and MCP-Session-Id
tools/list
  -> verify client returned cookie/session header
tools/call
  -> verify target pod
GET/SSE (if enabled)
  -> verify target pod and stream continuity
~~~

If the transport SDK drops cookies between calls, use owner-aware routing via session mapping or change the architecture. **Never assume "ingress sticky cookies enabled" means session routing works.**

### 14.3. Distinguishing Session Owners from Pod Health

An owner directory may still point `S7 → pod-A` right after `pod-A` OOMs or restarts. Verify:

1. Can the owner still accept traffic?
2. Does session `S7` still genuinely exist on the server?
3. Did `pod-A` restart under the same name with wiped in-memory state?
4. Could `S7` accidentally be routed to a new pod generation?

Use **pod UIDs/instance generations and lease TTLs** rather than IP/name alone where appropriate; never trust a stale cache to confirm session existence.

## 15. Kubernetes: Sample Three-Replica Modern Deployment

This example targets **modern stateless HTTP**. Images, resource budgets, secrets, and endpoints are illustrative; replace them with verified environment configs:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp-modern
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-mcp-modern
  template:
    metadata:
      labels:
        app: orders-mcp-modern
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: server
          image: registry.example.invalid/orders-mcp:2.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: MCP_MRTR_STATE_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-mcp-mrtr-key
                  key: shared-key
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              cpu: "2"
              memory: 1024Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-mcp-modern
spec:
  selector:
    app: orders-mcp-modern
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**What this YAML does NOT provide:**

- Does not create the Kubernetes Secret; provision it with valid key length and tight RBAC.
- Does not enable Spring Boot Actuator readiness/liveness probes automatically; if those endpoints are missing, all pods will stay unready.
- Does not configure OAuth, TLS, Origin/DNS rebinding defenses, NetworkPolicies, rate limits, or Ingress.
- Does not configure HPA; `replicas: 3` is a fixed replica count.
- Does not guarantee shared business state, idempotent transactions, or SSE survival across crashes.
- Does not guarantee signed/digest-pinned images; production requires supply-chain controls and secret rotation.

**Never apply this exact template to legacy `STREAMABLE` with in-memory sessions.** Kubernetes Service round-robin knows nothing about `Mcp-Session-Id` and will trigger 404s. Add owner-aware routing/affinity or switch to an appropriate mode/protocol.

### 15.1. Scale on More Than CPU

Consider metrics such as:

- Active in-flight tool calls and bulkhead rejections.
- p95/p99 MCP handler latency.
- DB pool saturation, queue lengths, and downstream rate limits.
- Open legacy sessions per pod.
- Open SSE/subscription streams.
- Memory/GC, CPU, process restarts, and error rates.
- Business success rate and unknown-outcome writes.

HPA custom metrics require real metrics adapters/configs; they do not appear automatically from Spring AI/Actuator. With legacy affinity, scale-down must respect **active sessions**, not just CPU.

## 16. Graceful Draining and Rolling Shutdown

When a deployment needs to terminate `pod-A`:

~~~text
Legacy stateful:
  stop assigning NEW sessions to A
  keep existing S7 requests routed to A while draining
  wait within a bounded drain window
  close/expire sessions according to policy
  clients reinitialize if state cannot survive

Modern:
  stop accepting NEW requests on A
  finish in-flight requests if possible
  close streaming subscriptions gracefully
  clients can send NEW requests to B/C
  MRTR continuation survives only if keys/backend state match
~~~

**`Readiness=false` is not session draining.** An ingress may immediately stop routing **existing sessions too** once the pod leaves endpoints. If legacy mode needs sessions preserved during draining, configure gateway handling specifically for existing sessions, or treat session drop/reinitialize as a tested trade-off.

### 16.1. Pod Crashes Differ from Planned Drains

Planned drains provide time and notifications for clean recovery; crashes, OOMs, or node losses destroy in-memory sessions, SSE responses, and pending tasks instantaneously. Never promise "zero downtime" solely because `terminationGracePeriodSeconds` is high. Test **`SIGKILL`/node failures** and verify backend state.

### 16.2. When an Action Is Writing Data

With `create_return_request`, a pod may die right after `COMMIT` but before sending the response. A modern client can retry on `pod-B`; a legacy client may need to reinitialize first. **Both require shared idempotency and outcome reconciliation**, not just session pinning.

## 17. Rolling Upgrades, Canaries, and Compatibility

Migrating from the handshake era to modern is a **breaking wire-level migration**:

~~~text
Stage 0: inventory clients, sessions, tools and protocol versions
Stage 1: pin current Spring AI/MCP Java SDK versions
Stage 2: build and test modern server pool separately
Stage 3: create version-aware endpoints/routing
Stage 4: canary supported modern clients
Stage 5: measure routing, MRTR, subscriptions, auth, tool correctness
Stage 6: migrate clients by cohorts
Stage 7: drain legacy sessions, then decommission legacy pool
~~~

### 17.1. Compatibility Matrix

| Client | Legacy `STREAMABLE` | Legacy `STATELESS` | `MODERN` |
| --- | --- | --- | --- |
| `2025-11-25`-only | Compatible per handshake/SDK | Compatible if client/feature set aligns | Not automatically compatible |
| `2026-07-28`-only | Not automatically compatible | Not automatically compatible | Compatible when versions/capabilities align |
| Dual-era SDK client | Requires selecting legacy mode | Requires legacy stateless mode | Requires selecting valid modern/negotiation |

This table states **principles**, not guarantees for every SDK release. Some SDKs offer controlled negotiation/downgrades while others require explicit configuration. Verify the connection mode of **each deployed client** rather than inferring from Spring Boot version.

### 17.2. Preventing Schema Drift Across Pods

Example:

~~~text
tools/list -> pod A:
  create_return_request(reason: string)

tools/call -> pod B:
  create_return_request(reasonCode: enum)
~~~

If catalogs/contracts diverge, modern round-robin can trigger invalid arguments even without sessions. Legacy hits the same issue when reinitializing onto a newer version. Options:

- Maintain backward-compatible handlers and catalogs during mixed-version windows.
- Route by version to homogeneous pools.
- Revalidate `tools/list` caches whenever metadata changes.
- Run `list on A → call on B` contract tests.
- Canary by tenant/client cohort; never make surprise breaking schema edits.

### 17.3. MRTR Secret and Version Rotation

If pods hold different secrets, an `input_required` continuation from A to B will be rejected. If the SDK supports a key ring, retain the old key during a grace period; if **unsupported**, explicitly refresh pending workflows. Never log sealed state, and never store plaintext secrets in images or public ConfigMaps.

### 17.4. Version Errors Never Justify Bypassing Auth

Modern `-32022 UnsupportedProtocolVersion` and legacy negotiation failures must follow a transparent compatibility policy. Never downgrade to bypass token audiences, Origin checks, or authorization, and never send credentials scoped for one resource to another unauthorized server.

## 18. Security Across Every Replica

`Mcp-Session-Id` in legacy is a session identifier, **not a bearer authorization token**. Modern `clientInfo`, `clientCapabilities`, and `Mcp-Name` do not grant permissions either. Across both eras:

1. Authenticate callers on HTTP transport via an appropriate mechanism (e.g., OAuth2 Resource Server).
2. Validate token issuer, audience, expiry, scopes, and principal per policy.
3. Enforce tenant/object authorization on **every `tools/call`**.
4. Enforce Origin, DNS rebinding, and TLS boundaries at the right layers.
5. Never allow users to swap tenants inside tool arguments to escalate privileges.
6. Enforce resource URIs, confirmations, and idempotency on side-effecting tools.
7. Never trust self-asserted routing headers without verifying body agreement.
8. Keep policies and required key material consistent across all pods.

### 18.1. Session Hijacking / Misrouting

A legacy session owner directory requires:

- Unpredictable, opaque session IDs.
- Binding to authenticated principal/tenant and policy-defined TTLs.
- Immediate invalidation on session termination or owner generation change.
- Never leaking tenant-specific data across another user's session.
- Never attaching raw session IDs to metric labels.

An access token expiring mid-session **must still be rejected on the next request**. Sticky routing is not authentication.

### 18.2. MRTR Does Not Replace Confirmation

A sealed `requestState` proves the server previously emitted that state, **not that an authorized human confirmed a refund**. You must still verify the approval record bound to actor/operation/object, TTL, segregation of duties, and idempotency.

### 18.3. Modern Request Headers Require Validation

Gateways using `Mcp-Method` and `Mcp-Name` to meter or route by tool group must block spoofing and preserve canonical headers. Modern backends must catch headers differing from JSON-RPC `method`/`params.name`, preventing alias spoofing to higher-privilege pools.

## 19. Idempotency and State After Sudden Pod Crashes

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant A as pod-A
    participant DB as Shared Database
    participant B as pod-B
    C->>A: create_return_request(key=req-17)
    A->>DB: Commit return request
    DB-->>A: Committed
    Note over A: Pod crash before response
    C--xA: EOF or timeout
    C->>B: Query outcome / safe retry with same key
    B->>DB: Check idempotency record
    DB-->>B: Already committed
    B-->>C: Stored logical result
~~~

The idempotency key must bind to **trusted actor, tenant, operation, and normalized payload** in durable storage. If the same key arrives with a different payload, reject it. If the operation is in-progress, return pending or conflict per policy; never run two concurrent transactions across two pods.

### 19.1. Suggested Policy

~~~text
start logical operation
  -> authenticate + authorize
  -> claim idempotency key atomically
  -> if already committed with same payload:
         return stored result
  -> if in progress:
         return pending/conflict as policy defines
  -> verify confirmation and state in transaction
  -> execute write with unique business constraint
  -> commit outcome and idempotency record
  -> reply
~~~

This is pseudocode; real implementations must handle lock ordering, rollbacks, external payment calls, and outboxes. Never automatically retry write tools solely because `Mcp-Session-Id` expired or a modern request stream dropped.

### 19.2. Long-Running Jobs and Task Handles

Instead of holding a session open just to monitor a slow report:

~~~text
start_report(parameters) -> jobId
get_report_status(jobId) -> PENDING | COMPLETE | FAILED
read_report(jobId) -> authorized result
~~~

The backend job store needs TTLs, tenant scoping, leases/fencing, and retry budgets. If using the modern **Tasks extension**, verify actual SDK/capability support; never assume every MCP Server supports `tasks/*`.

### 19.3. Cancellation Does Not Guarantee Rollback

Dropped SSE streams, HTTP timeouts, or client cancellations do not automatically halt backend work. If a pod dies, external jobs may keep running; use worker lease fencing, idempotency, and reconciliation. An error response **does not prove** the database failed to commit.

## 20. Observability and Era-Specific SLOs

| Metric (Illustrative Name) | Meaning |
| --- | --- |
| `mcp_requests_total{era,method,outcome}` | Traffic and errors by revision |
| `mcp_legacy_sessions_active{pod}` | Active legacy sessions per pod |
| `mcp_legacy_session_route_miss_total` | Sessions misrouted away from owner |
| `mcp_legacy_reinitializations_total` | Client reinitializations after 404 |
| `mcp_sse_open_streams{pod}` | Long-lived streams/subscriptions |
| `mcp_inflight_requests{pod,tool_group}` | Concurrency and capacity |
| `mcp_mrtr_continuation_reject_total` | Secret/TTL/authorization mismatches |
| `mcp_catalog_schema_mismatch_total` | Contract drift across pods |
| `mcp_unknown_write_outcome_total` | Side-effecting writes with unknown outcome |
| `mcp_tool_duration_seconds` | Latency p50/p95/p99 |
| `mcp_retry_attempts_total` | Retry amplification |
| `mcp_pod_drain_duration_seconds` | Time cost of rolling shutdowns |

These are **illustrative custom metrics**, not guaranteed defaults exported by Spring AI/MCP Java SDK. Keep labels low-cardinality; raw `userId`, `orderId`, bearer tokens, session IDs, MRTR sealed state, and request IDs do not belong in metric labels.

### 20.1. Tracing

~~~text
HTTP user request
  -> ChatClient / model selects tool
  -> MCP Client POST /mcp
  -> Gateway selects pod/version pool
  -> MCP handler authenticates and authorizes
  -> Domain DB transaction
  -> MCP response or timeout
  -> ChatClient final response
~~~

Record spans and correlation IDs without logging raw tool arguments or PII. JSON-RPC `id` correlates request–response pairs on a connection, not global distributed traces.

### 20.2. Different SLOs

For **legacy stateful**: initialize success rate, 404 session miss/reinitialize rate, SSE continuity, drain duration, and active sessions matter most.

For **modern stateless**: per-request protocol validation, cross-pod latency, MRTR continuation success rate, subscription reconnects, catalog cache accuracy, and business consistency matter most. Seeing "modern sessions = 0" **is expected**, not an error.

## 21. 44-Case Test Matrix for Sessions and Scale-Out

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| H01 | Legacy `initialize` on A, server issues `S7` | Client receives session header `S7` |
| H02 | Legacy `tools/list` with `S7` hits A | Succeeds |
| H03 | `S7` routed to B unaware of `S7` | Rejected / 404 session expired |
| H04 | Legacy missing header when server requires it | HTTP 400 per contract |
| H05 | Legacy request with expired ID returns 404 | Client reinitializes without old ID |
| H06 | Legacy `DELETE` supported | Session cleaned up |
| H07 | Legacy `DELETE` unsupported | 405 handled cleanly |
| H08 | Legacy SSE GET hits right owner | Events delivered to right client |
| H09 | Legacy SSE drops, server lacks event store | Does not fake replay success |
| H10 | Legacy `Last-Event-ID` supported | Replays strictly within matching stream |
| H11 | Two sessions share one connection pool | Zero cross-message mixing |
| H12 | Sticky cookie ignored by SDK | Caught by integration test |
| H13 | Owner directory stale after restart | TTL/generation invalidation |
| H14 | `pod-A` crashes mid read-only tool | Bounded error and cleanup |
| H15 | `pod-A` crashes after write commit | Zero double-submit |
| H16 | New `initialize` while A is draining | No new session assigned to A |
| H17 | Existing session during drain window | Routed to owner or clean expire/reinit |
| H18 | Spring AI `STATELESS` read-only tool | Works without session memory |
| H19 | `STATELESS` used with unsupported legacy feature | Caught by test |
| H20 | Modern `tools/list` on `pod-A` | Succeeds with per-request `_meta` |
| H21 | Modern `tools/call` on `pod-B` | Succeeds without MCP session ID |
| H22 | Modern `server/discover` | Returns supported versions/capabilities |
| H23 | Modern receives `initialize` instead of discover | Rejected as invalid handshake |
| H24 | Modern missing required `_meta` fields | Rejected per contract |
| H25 | Modern HTTP version conflicts with body `_meta` | Header mismatch error |
| H26 | Modern `Mcp-Method` conflicts with JSON body | `HeaderMismatch` error |
| H27 | Modern `Mcp-Name` conflicts with `params.name` | `HeaderMismatch` error |
| H28 | Modern `resultType=complete` | Parsed accurately |
| H29 | Modern MRTR A→B with shared secret | Continuation succeeds |
| H30 | MRTR secret differs between A and B | Continuation rejected |
| H31 | MRTR `requestState` tampered or expired | Rejected |
| H32 | MRTR actor/tenant changes between rounds | Cannot bypass permissions |
| H33 | Modern `subscriptions/listen` stream drops | Re-subscribes per protocol |
| H34 | Event on B for subscriber on A | Delivered via shared event bus when needed |
| H35 | Mixed-version pods `tools/list`/schema drift | Caught by contract test |
| H36 | Legacy client hits modern-only endpoint | Clear failure or versioned routing |
| H37 | Modern client hits legacy-only endpoint | Clear failure or versioned routing |
| H38 | Modern 3 replicas with shared backend | Consistent business state |
| H39 | Two replicas submit same draft concurrently | Idempotency/constraints prevent duplicates |
| H40 | Client token expires on reconnect | 401/403 per policy; zero bypass |
| H41 | Tenant B replays Tenant A's session ID | Zero data leaked |
| H42 | Tenant A catalog cache used by Tenant B | Zero leaks |
| H43 | HPA scale-down with active legacy sessions | Policy prevents abrupt session loss |
| H44 | Rollout/rollback, shutdown | Zero orphan streams, jobs, or secrets |

### 21.1. Forced Cross-Pod Test

**Legacy:**

~~~text
1. Start A, B with separate in-memory legacy sessions.
2. Force initialize to A and capture Mcp-Session-Id S7.
3. Force next tools/list to B using S7.
4. Expect session rejection, not a normal result.
5. Enable session-aware routing and call with S7 again.
6. Expect gateway forwards to A and succeeds.
~~~

If step 3 still succeeds, check whether the server is running `STATELESS`, using a shared-session runtime, or if the ingress still routed back to A.

**Modern:**

~~~text
1. Start modern replicas A/B/C with same API and backend.
2. Send tools/list to A.
3. Send tools/call to B.
4. Send prompts/list to C.
5. All succeed with valid per-request metadata, no MCP session ID.
6. Kill A and verify authorized read continues on B/C.
~~~

### 21.2. Assert Underlying Data, Not Just HTTP 200

Every test should assert HTTP status, JSON-RPC result/error, `CallToolResult.isError` where applicable, target pod, request counts, and **DB state**. Especially for timeout-after-commit, HTTP may report failure while the business operation succeeded.

## 22. Plain Java: A Unit-Testable Policy Router

The Java snippet below is an **illustrative routing policy**, not an MCP Java SDK API, HTTP parser, or production gateway:

~~~java
import java.util.Optional;

enum RouteKind {
    MODERN_ANY_REPLICA,
    LEGACY_CREATE_SESSION,
    LEGACY_ROUTE_OWNER,
    LEGACY_MISSING_SESSION,
    LEGACY_UNKNOWN_SESSION,
    UNSUPPORTED_VERSION
}

record IncomingMcpRequest(
        String protocolVersion,
        String rpcMethod,
        String sessionId) {}

record RouteDecision(RouteKind kind, String targetPod) {}

@FunctionalInterface
interface SessionOwnerDirectory {
    Optional<String> findOwner(String sessionId);
}

final class McpRoutingPolicy {

    RouteDecision decide(
            IncomingMcpRequest req,
            SessionOwnerDirectory directory) {

        if ("2026-07-28".equals(req.protocolVersion())) {
            return new RouteDecision(
                    RouteKind.MODERN_ANY_REPLICA, null);
        }

        if ("2025-11-25".equals(req.protocolVersion())) {
            String session = req.sessionId();
            if (session == null || session.isBlank()) {
                if ("initialize".equals(req.rpcMethod())) {
                    return new RouteDecision(
                            RouteKind.LEGACY_CREATE_SESSION, null);
                }
                return new RouteDecision(
                        RouteKind.LEGACY_MISSING_SESSION, null);
            }

            return directory.findOwner(session)
                    .map(owner -> new RouteDecision(
                            RouteKind.LEGACY_ROUTE_OWNER, owner))
                    .orElseGet(() -> new RouteDecision(
                            RouteKind.LEGACY_UNKNOWN_SESSION, null));
        }

        return new RouteDecision(
                RouteKind.UNSUPPORTED_VERSION, null);
    }
}
~~~

**Limitations of this example:** this policy assumes the legacy pool **requires a session ID** after initialize, so it does not apply to legacy servers that issue no sessions or run `STATELESS`. It recognizes only two versions, does not parse/validate JSON-RPC bodies/headers, authenticates no callers, and tracks no owner leases or SSE socket routing. Modern mode still needs decoders/servers to reject out-of-protocol methods (such as `initialize`). Never drop this class straight into a production gateway.

### 22.1. JUnit 5 Routing Branch Tests

~~~java
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class McpRoutingPolicyTest {

    private final McpRoutingPolicy policy =
            new McpRoutingPolicy();
    private final Map<String, String> owners =
            Map.of("S7", "pod-A");
    private final SessionOwnerDirectory directory =
            id -> Optional.ofNullable(owners.get(id));

    @Test
    void modernDoesNotRequireProtocolSession() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2026-07-28", "tools/call", null),
                directory);
        assertEquals(RouteKind.MODERN_ANY_REPLICA,
                result.kind());
        assertNull(result.targetPod());
    }

    @Test
    void legacyKnownSessionGoesToOwner() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "tools/call", "S7"),
                directory);
        assertEquals(RouteKind.LEGACY_ROUTE_OWNER,
                result.kind());
        assertEquals("pod-A", result.targetPod());
    }

    @Test
    void legacyUnknownSessionNotRoutedRandomly() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "tools/call", "bad"),
                directory);
        assertEquals(RouteKind.LEGACY_UNKNOWN_SESSION,
                result.kind());
    }

    @Test
    void legacyInitializeCreatesNewOwnerRoute() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "initialize", null),
                directory);
        assertEquals(RouteKind.LEGACY_CREATE_SESSION,
                result.kind());
    }

    @Test
    void legacyMissingIdIsNotInitialize() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "tools/call", null),
                directory);
        assertEquals(RouteKind.LEGACY_MISSING_SESSION,
                result.kind());
    }

    @Test
    void unknownVersionDoesNotSilentlyDowngrade() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "future", "tools/call", null),
                directory);
        assertEquals(RouteKind.UNSUPPORTED_VERSION,
                result.kind());
    }
}
~~~

These tests do not prove Spring AI transports initialized sessions or that the ingress routed properly. Production requires real parsers/validators, auth, owner mapping, and network integration tests with the real MCP SDK.

### 22.2. Required Integration Assertions

- Proxy preserves `MCP-Protocol-Version` and `_meta`.
- Modern `Mcp-Method`/`Mcp-Name` match the JSON body; mismatches are blocked.
- Legacy owner lookups recover properly across pod restarts and generation changes.
- Authenticated requests retain exact principal/tenant through the proxy.
- Legacy GET/SSE never misroutes to another replica.
- MRTR continuations work cross-pod when configured with a shared secret.
- Zero false successes and zero double commits when a pod crashes mid-tool-call.

## 23. Lab: Scaling `orders-mcp` from One to Three Pods

**Goal:** compare two deployments—`STREAMABLE` (legacy with sessions) and `MODERN`—inject controlled faults, and prove safety and reliability across three replicas.

### Step 1. Prepare Fixtures

- Pin Java/Spring Boot/Spring AI/MCP Java SDK versions supporting the target modes.
- Seed test database orders `ORD-A-1` for tenant A and `ORD-B-1` for tenant B.
- Expose `get_order_status` and idempotent `create_return_request`.
- Configure identical test credentials and auth policies across all pods.
- Set up a test reverse proxy capable of forcing requests to A/B/C and counting per-pod requests.

### Step 2. Single-Pod Legacy Baseline

~~~text
initialize
notifications/initialized
tools/list
tools/call get_order_status
close / terminate session
~~~

Record the negotiated protocol version, whether the server issued `Mcp-Session-Id`, exact tool output formats, and cleanup. **Never fabricate a session ID if the server does not issue one.**

### Step 3. Prove 404 on Wrong-Owner Routing

Run at least two replicas with separate in-memory sessions. Force `initialize` to A, then send `tools/list` with `S7` to B. Verify 404/session rejection per implementation; enable affinity and confirm requests to A succeed. If unable to reproduce, verify the server truly holds stateful sessions rather than running `STATELESS` or accidentally sharing state.

### Step 4. Test Legacy Drain

Put A into draining while a session is active; verify no new sessions land on A, while existing sessions still route properly within the drain window or clients handle controlled expiration/reinitialization. Test SSE GET and cleanup if enabled.

### Step 5. Modern with Three Replicas

Configure a `MODERN` server/client on a separate endpoint. Test:

~~~text
server/discover (optional)
tools/list -> pod-A
tools/call get_order_status -> pod-B
prompts/list -> pod-C
~~~

Zero `initialize` or MCP session IDs. Verify `2026-07-28` headers and `_meta` across all requests.

### Step 6. MRTR Across Two Pods

Have a test tool use `input_required`, `requestState`, and `inputResponses`. Round 1 on A and continuation on B must succeed when sharing the secret. Test negative cases: mismatched secrets, tampered state, expired TTL, and changed actor/tenant. **Never use real financial operations** for fault injection.

### Step 7. Crash After DB Commit

Send `create_return_request` with an idempotency key; after `pod-A` commits, cut the connection or kill `pod-A` before it responds. On `pod-B`, query status and confirm **one** logical mutation—no guessed rollback and no duplicate record.

### Step 8. Mixed-Version Catalog

List tools on `pod-A` and call on `pod-B` while pods run different builds. Maintain backward-compatible schemas or version-route to homogeneous pools. Never silently coerce mismatched argument types just to "keep it running".

### Step 9. Security and Observability

- Missing or wrong-audience access tokens are rejected on every pod.
- Session IDs and `requestState` never substitute for authentication.
- Tenant A cannot read Tenant B's objects.
- Catalog/notification caches never leak private data.
- Metrics separate modern vs. legacy; zero raw tokens or session IDs in logs.
- Capture p95 latency, in-flight requests, and session route misses.

### Step 10. Evidence Report

| Criterion | Evidence |
| --- | --- |
| Protocol/BOM compatibility | Version and mode per endpoint |
| Legacy session behavior | Initialize response headers, 400/404, owner routing |
| Legacy drain | New/old session routing and controlled termination |
| Modern cross-pod | `tools/list`/`tools/call` across pods, zero sessions |
| Modern MRTR | Shared request-state secret and continuation |
| Modern subscriptions | Re-subscribe / event bus if enabled |
| Auth/tenant | Zero cross-pod bypasses |
| Data consistency | Exactly one logical return request after crash |
| Catalog/schema | Zero incompatible mixed-version drift |
| Capacity | p95, active calls, replica load |
| Cleanup | Zero orphan streams, jobs, processes, or secrets |

**Completion criteria:** prove via request traces and backend state that **session routing matches the protocol era**, replicas serve requests safely, failover causes zero duplicate side effects, and rolling upgrades never silently break contracts or user permissions.

## 24. Operational Troubleshooting Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Legacy `tools/call` returns 404 after adding replicas | Wrong pod owner | Session routing/affinity |
| Legacy returns 400 after initialize | Session header stripped/dropped | Sanitized MCP Client/proxy logs |
| Sticky cookie enabled but ineffective | MCP SDK ignores cookies | Test real POST/GET traffic |
| Owner mapping alive though pod restarted | Stale owner generation | TTL/lease/invalidation |
| Legacy SSE loses messages on rollover | Stream closed without event replay | Event store/`Last-Event-ID` if supported |
| `STATELESS` runs yet elicitation fails | Mode omits that legacy feature | Pick compatible transport/mode |
| Modern rejects `initialize` | Legacy client calling wrong endpoint | Match client protocol/URL |
| Modern returns `HeaderMismatch` `-32020` | Headers conflict with body | Proxy rewrites / version metadata |
| Modern MRTR continuation fails on `pod-B` | Secret differs from `pod-A` | Shared secret, TTL, rotation |
| Modern request succeeds yet draft vanishes | Business state stored in pod memory | Durable DB + explicit handles |
| Modern `subscriptions/listen` misses events | Subscriber on A, event on B | Shared pub/sub and re-subscribe |
| `tools/list` schema differs from `tools/call` | Mixed-version replicas | Canary/contract tests/generation routing |
| Ready probes always fail | Missing Actuator endpoints | Enable/configure Spring health probes |
| Scale-down severs active sessions | Readiness breaks routing for existing sessions | Dedicated draining strategy |
| Failover creates duplicate returns | Non-idempotent retries | Transactional dedup/reconciliation |
| Session valid while user token expired | Confusing session with auth | Validate token per request |
| Modern `pod-A` OK, `pod-B` returns 403 | Divergent policies, clocks, or issuers | Auth config parity |
| Only STDIO available yet HTTP Service enabled | Confusing transport with networking | Switch to HTTP deployment or host scaling |
| HPA adds pods yet p95 worsens | DB bottleneck/queues, sticky imbalance | Backend metrics + capacity tests |

### 24.1. 10-Question Runbook

~~~text
1. Active protocol revision: 2025 handshake or 2026 modern?
2. Spring AI server mode: STREAMABLE, STATELESS, or MODERN?
3. Initialize or server/discover? Is a real session ID issued?
4. Does the gateway route to the right owner/era/healthy replica?
5. Do HTTP headers, _meta, and JSON body match?
6. Are legacy SSE, modern subscriptions, or MRTR continuations active?
7. Are shared secrets, database, idempotency, and TTLs synchronized?
8. Do schema catalogs, auth policies, and clocks match across pods?
9. Did the error originate in HTTP, JSON-RPC, tool result, or backend?
10. Did cross-pod, crash-after-commit, and rolling tests PASS?
~~~

Never fix wrong-pod 404 session errors by disabling auth, never fix MRTR secret mismatches with infinite retries, and never fix schema drift by deleting validation.

## 25. Summary

- **MCP version dictates session architecture.** `2025-11-25` and the handshake era use `initialize` and optional HTTP session IDs; `2026-07-28` modern eliminates both.
- Legacy stateful servers holding in-memory sessions need **affinity/session owner routing** or a truly recoverable runtime/store. Round-robin causes 404s.
- **`Mcp-Session-Id` is never an auth token.** When a session expires, clients reinitialize per contract; business mutations may already have committed.
- Spring AI `STATELESS` is a legacy stateless mode; `MODERN` targets the 2026 revision with its own wire contract.
- Modern `_meta` and HTTP version/method/name headers enable **per-request routing**, provided the server validates them and replicas share consistent backend state.
- Modern MRTR still requires a **shared sealing secret** in Spring AI implementations for cross-pod continuations; not everything synchronizes automatically.
- `subscriptions/listen` pins its response stream to one instance, requiring re-subscription on drops and shared event buses when needed.
- Legacy `Last-Event-ID` works only when the server supports resumability; never apply those semantics to modern mode.
- **Business state** requires explicit handles, shared DBs/queues, tenant authorization, concurrency control, and idempotency.
- HPA, rolling upgrades, health, readiness, and draining must account for active sessions/streams and backend load—not just pod counts.
- **Security applies per request**, whether legacy sticky sessions or sessionless modern mode.
- On timeout/crash after commit, **never blindly retry write tools** and never assume rollback.
- Upgrades require version-aware routing/endpoints, schema compatibility, an MRTR secret plan, canaries, and rollbacks.
- **Real proof** comes from cross-pod, failover, auth, schema, and data integration tests—not `replicas: 3` in YAML.

**Primary Reference Documentation for Protocol and Version Verification:**

- MCP `2025-11-25` Streamable HTTP, session management, and resumability: https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- MCP `2026-07-28` core, statelessness, and per-request `_meta`: https://modelcontextprotocol.io/specification/2026-07-28/basic
- MCP `2026-07-28` release announcement: https://blog.modelcontextprotocol.io/posts/2026-07-28/
- Spring AI MCP Server Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI Streamable HTTP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html
- Spring AI Stateless HTTP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-stateless-server-boot-starter-docs.html
- Spring AI Modern MCP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html
- Spring AI MCP Client Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- MCP Java SDK modern: https://java.sdk.modelcontextprotocol.io/latest/server-modern/
- Kubernetes Deployment/rolling updates: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/

In production, **pin exact versions**, verify the capabilities of your exact Spring AI/MCP Java SDK artifacts, and test the protocol era you serve; never apply one blanket sticky-session rule to all MCP servers merely because they all speak HTTP.
