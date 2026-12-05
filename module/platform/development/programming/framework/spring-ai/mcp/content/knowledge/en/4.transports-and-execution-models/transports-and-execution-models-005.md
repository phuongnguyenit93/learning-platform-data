# Choosing Stateful or Stateless Servers Based on SDK Support

## 1. Framing the Problem in Spring AI MCP Architecture

In the **SPRING_AI_MCP** module, an AI application uses the Model Context Protocol (MCP) to access **tools**, **resources**, and **prompts** through a unified contract. When building an MCP Server with Spring AI, in addition to choosing **STDIO**, **Streamable HTTP**, and the **Spring MVC/WebFlux** web stack, you must decide whether the server needs to **maintain MCP session state (stateful)** or can **handle independent requests (stateless)**.

For example, the same order service can be deployed in two ways:

- A chatbot invokes `orders.lookup` to read an order's status. Each invocation can authenticate and query data independently; **stateless** processing is typically a strong candidate.
- An assistant tracks a long-running task and needs resource-change notifications, pending request tracking, or message correlation per connected client. A **stateful** model may be required, depending on the features and transports the SDK actually supports.

This decision is not merely a performance toggle. It impacts **session contracts, protocol behavior, server-initiated notifications, multi-instance scaling, error recovery, and security**. You must verify the capabilities of the **exact MCP SDK/Spring AI version in use** before deciding, because not every combination of server starter, transport, and capability supports both modes.

After this lesson, you will know how to:

1. Distinguish stateful/stateless at the MCP layer from conversation state and business data.
2. Recognize the meaning of sessions, `Mcp-Session-Id`, `initialize`, and connection lifecycles.
3. Choose an appropriate model for STDIO or HTTP and for your tools/resources/prompts needs.
4. Evaluate Spring AI SDK support, write illustrative configurations, and test critical failure cases.

## 2. What Do Stateful and Stateless Actually Refer To?

### 2.1. Stateful MCP Server

A **stateful** MCP Server retains information tied to a client/session across protocol exchanges. That information may include a session identifier, active connections, negotiated capabilities, resource subscriptions, pending notifications, or temporary state required by a feature.

Example: Client A and Client B both watch resources, but each subscribes to a different set of URIs. The server needs a way to know which client should receive which notification. This involves **session- or subscription-bound state**, not just independent database queries.

Not every stateful server stores **chat history**. In a system using Spring AI `ChatClient`, conversation history is typically managed by the **Host**. The MCP Server sees only what the client sends in MCP messages and what the server retains for its own features.

### 2.2. Stateless MCP Server

A **stateless** MCP Server does not rely on MCP session state stored between requests to process a new call. Each invocation carries sufficient context from the message, authenticated identity, and shared data sources.

Example: `orders.lookup({ "orderId": "DH-2048" })` can validate the token, enforce permissions, and read the order from the database on every request. Once the request finishes, no per-session MCP object needs to remain in RAM to handle the next request.

**Stateless does not mean "no persistent storage."** The service can still use databases, distributed caches, queues, or audit logs. The difference is that a request's outcome does not depend on **protocol session state held in memory on the exact same instance as the previous request**.

### 2.3. Three State Layers That Must Be Separated

| State Layer | Example | Primary Owner |
| --- | --- | --- |
| **AI conversation state** | Chat history, system prompt, model choice. | Host/application using `ChatClient`. |
| **MCP protocol session state** | Session ID, subscriptions, client-bound notifications, in-flight requests. | MCP Server and MCP Client/SDK. |
| **Business state** | Orders, accounts, payment history, background job progress. | Business service and data stores. |

Having a business database **does not automatically make** an MCP Server stateful at the protocol layer. Conversely, enabling MCP sessions **does not automatically make** business operations safe, consistent, or retryable.

## 3. Choose the Transport Before Evaluating Session State

MCP defines messages and methods such as `initialize`, `tools/list`, `tools/call`, `resources/read`, and `prompts/get`; the transport determines how those messages move between Client and Server.

| Transport / Stack | Lifecycle Characteristics | Relationship to Stateful / Stateless |
| --- | --- | --- |
| **STDIO** | Host typically spawns a server process and communicates via stdin/stdout. | Connection/process lives for the session; much state is tied to the process. HTTP statelessness does not apply directly. |
| **Streamable HTTP** | Client talks to an HTTP endpoint; responses can be JSON or SSE streams depending on content and protocol. | Can be implemented as sessionful or stateless **when supported by the protocol version and SDK**. |
| **Legacy HTTP + SSE** | Uses a dedicated SSE connection and separate send endpoint under the older model. | Typically bound to connection/session; do not assume it offers a stateless mode like Streamable HTTP. |
| **WebMVC / WebFlux** | Spring Boot's Servlet or reactive web stack, respectively. | HTTP runtime choices, **not synonyms for stateful/stateless**. |

Thus, two applications both using `spring-ai-starter-mcp-server-webmvc` do not necessarily manage sessions the same way. Similarly, switching from WebMVC to WebFlux does not automatically turn a stateful server into a stateless one.

**Important note:** a server may omit issuing an HTTP session ID and still have to implement the proper MCP message sequence. Stateless does not mean skipping `initialize`, JSON-RPC, or capability negotiation.

## 4. Stateful Server Lifecycle over Streamable HTTP

### 4.1. Session ID and Continuity

In Streamable HTTP versions that support session management, the server **may** generate a session ID while handling `initialize` and return it via the `Mcp-Session-Id` HTTP header. When issued by the server, the client must send that value back on subsequent requests in the session, per the version's contract.

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant S as Stateful MCP Server
    participant B as Business Service
    C->>S: POST /mcp initialize
    S-->>C: initialize result + Mcp-Session-Id
    C->>S: initialized notification (with session ID)
    C->>S: POST tools/list (with session ID)
    S-->>C: Tool list
    C->>S: POST tools/call (with session ID)
    S->>B: Authenticate and invoke business logic
    B-->>S: Result
    S-->>C: Tool result
    Note over C,S: Session may be closed or expire
```

**Illustrative** example; do not assume a fixed endpoint or response format across all Spring AI releases:

```http
POST /mcp HTTP/1.1
Host: mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"orders-host","version":"1.0"}}}
```

A stateful server **may** respond with:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: s_opaque_example

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"orders-server","version":"1.0"}}}
```

After initialization completes, a subsequent client request can carry these headers:

```http
POST /mcp HTTP/1.1
Host: mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: s_opaque_example
MCP-Protocol-Version: 2025-06-18

{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

These HTTP examples show only the basic request/response flow. Depending on version and transport, responses may use **SSE** instead of a direct JSON body; JSON-RPC notifications without an `id` also follow different HTTP response rules than regular requests. The Client SDK should manage sending headers and handling valid formats.

### 4.2. Session ID Is Not a Credential

`Mcp-Session-Id` identifies a protocol session; **it does not replace authentication tokens or authorization checks**. A server must never treat knowledge of a session ID as sufficient proof of authority to call a tool or read a resource.

For HTTP servers, protect session IDs against guessing or leakage, bind them to authentication context where appropriate, enforce per-tool authorization, and avoid leaking session IDs or tokens into logs. Behind a reverse proxy, verify MCP-related headers are forwarded intact.

### 4.3. Session Termination and Expiration

If the server manages sessions, define a lifecycle policy:

- When is a session created and what is its expiration TTL?
- When a client disconnects or expires, which subscriptions, buffers, and resources does the server release?
- Does the SDK support explicit session termination via HTTP `DELETE`, or only passive expiration?
- When a session becomes invalid, what error does the client receive and how does it re-initialize?
- With multiple server instances, how do requests sharing a session ID reach the instance holding that state?

Under the session-capable Streamable HTTP contract, when a server rejects a non-existent session ID, `404 Not Found` may indicate an invalid session; the client must establish a new session per protocol rules. Never automatically replay mutating operations just because the previous session was lost.

## 5. Stateless Server Lifecycle over Streamable HTTP

### 5.1. No Session State Retained Between Requests

When the SDK and transport support stateless mode, the server can handle each request without **issuing or looking up durable session IDs**. A `tools/call` request is parsed, authorized, executed against the service, and returned without depending on session data stored in a specific instance's RAM.

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as MCP Server A
    participant B as MCP Server B
    participant DB as Shared Database
    C->>LB: initialize per MCP contract
    LB->>A: Route request
    A-->>C: Version and capabilities
    C->>LB: tools/list
    LB->>B: Route next request
    B-->>C: Tool list
    C->>LB: tools/call
    LB->>A: Route request
    A->>DB: Authorize and query
    DB-->>A: Result
    A-->>C: Tool result
```

This diagram is **valid only** if the MCP version and SDK implementation support serving requests in this manner. Never simply put a load balancer in front of stateful server replicas and assume the server has become stateless.

### 5.2. Strengths

- Easy horizontal scaling if every instance exposes the same tools, configuration, and shared data access.
- Minimal per-instance RAM spent on session state; ideal for short, independent reads and writes.
- Restarting an instance does not necessarily break *new* requests that would otherwise depend on an old session. In-flight requests may still fail.
- Fits naturally into existing stateless API architectures with established auth, databases, and observability.

### 5.3. Common Limitations

Certain MCP capabilities require correlating requests to a client or holding long-lived notification paths, such as subscriptions, proactive notifications, long-running progress updates, or certain server-to-client interactions. **Never assume** a stateless SDK supports all of them.

Actual support can depend simultaneously on:

1. The negotiated **MCP protocol version**.
2. The **transport provider** implemented by the SDK.
3. Whether **stateful/stateless mode** is genuinely supported by the SDK.
4. The **capability type** (tools, resources, prompts, subscriptions, progress, sampling, elicitation, etc.).
5. **Runtime characteristics** and how the server holds, routes, or rejects client-targeted requests.

There is no blanket rule that "stateless cannot use resources/prompts at all"—many read operations can be independent. Nor is there a blanket rule that "stateless supports every notification"—verify the exact release and feature set.

## 6. Comparison Table for Choosing a Model

| Criterion | Stateful | Stateless |
| --- | --- | --- |
| Session state between requests | May be stored per client in Server/SDK. | Does not depend on per-instance session state. |
| `Mcp-Session-Id` on Streamable HTTP | May be issued and required back when supported by SDK/version. | Typically does not rely on server-issued sessions; verify actual implementation. |
| Independent lookup tools | Supported. | Supported and usually a great fit. |
| Long-lived resource subscriptions/notifications | Easier to model when supported by SDK. | May be restricted or require external mechanisms; verify SDK. |
| Scaling across replicas | Requires session affinity or proper state sharing/routing. | Better suited for arbitrary request distribution if all instances share the contract. |
| Instance loss | In-memory sessions on that instance may be lost unless replicated. | In-flight requests may fail; new requests typically proceed independently. |
| Tracking long-running progress | Can tie progress to the session; requires resource cleanup. | Prefer durable job IDs and business state in storage for later status queries. |
| Resource cleanup | Must manage TTLs, session closure, and subscription/buffer caps. | Usually fewer session resources, though per-request timeouts and cleanup remain necessary. |
| Authorization | Mandatory at transport and tool/service layers. | Mandatory at transport and tool/service layers. |
| Operational complexity | Higher when managing many long-lived sessions or multiple replicas. | Simpler for independent requests, though some features may be constrained. |

**Quick rule of thumb:** if the system only exposes short, independent tools and the SDK supports stateless mode, evaluate stateless first. If you genuinely need session state, subscriptions, or features the SDK supports only in stateful mode, choose stateful and design the session lifecycle explicitly.

## 7. Verify Spring AI SDK Support Before Configuring

### 7.1. Never Infer Features from Starter Names Alone

Spring AI provides MCP Server starters for local and HTTP deployments, such as in the Spring AI 1.x family:

- `spring-ai-starter-mcp-server`: typically used for STDIO servers.
- `spring-ai-starter-mcp-server-webmvc`: provides an HTTP Server on Spring MVC.
- `spring-ai-starter-mcp-server-webflux`: provides an HTTP Server on Spring WebFlux.

**Starter names indicate role and web runtime**, not whether a specific server version supports stateless mode. Beyond the starter, inspect the MCP Java SDK and transport implementations bundled by your Spring AI release. Some releases expose a `stateless` setting; others lack that mode or restrict specific capabilities.

Before deploying, confirm from your release's documentation:

| Area to Verify | Specific Question |
| --- | --- |
| Spring AI / MCP SDK version | Which SDK version does the starter pull in, and is it compatible with your Spring Boot version? |
| Transport | Does the SDK support Streamable HTTP, legacy SSE, or STDIO in the needed pattern? |
| Server mode | Is there an official stateful/stateless mode? Enabled via property or builder/transport provider? |
| Web stack | Is the option available on WebMVC, WebFlux, or only one of them? |
| MCP capabilities | How do tools, resources, prompts, notifications, subscriptions, and server-to-client calls behave in each mode? |
| Client interoperability | Does the actual client support how the server initializes sessions and handles HTTP messages? |
| Multi-replica deployment | Does the SDK support shared state/session affinity, or must you provide it externally? |
| Execution style | Does SYNC/ASYNC align with your tool callbacks and chosen runtime? |

Never put an undocumented property into YAML and assume it took effect just because the application booted cleanly.

### 7.2. HTTP Server Configuration Example

A baseline configuration for an **HTTP Server** might look like:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        protocol: STREAMABLE
        type: SYNC
```

This is an **example for releases supporting those property names and values**; check the reference docs for your active version. Pick the matching WebMVC or WebFlux starter accordingly.

Only if your release provides a **documented stateless property**, add the configuration specified by its docs. Illustrative snippet:

```yaml
spring:
  ai:
    mcp:
      server:
        protocol: STREAMABLE
        # Enable only when confirmed by docs for your active release:
        # stateless: true
```

`stateless: true` is **intentionally commented out** because not every release interprets this key identically. When the SDK does not support stateless mode, you cannot "make it stateless" merely by disabling session cookies on a controller or load balancer.

**`type: SYNC` does not mean stateless.** SYNC/ASYNC describes the execution model or callback API exposed by the SDK; stateful/stateless describes session-state retention. These are two independent axes that must be verified separately.

### 7.3. Business Tool Code Can Stay the Same Across Both Modes

Illustrative example on the MCP Server side:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMcpConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderService service) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools(service))
                .build();
    }

    static final class OrderTools {
        private final OrderService service;

        OrderTools(OrderService service) {
            this.service = service;
        }

        @Tool(description = "Look up status of an order the user is authorized to view")
        public OrderStatus lookupOrder(String orderId) {
            return service.findVisibleOrderForCurrentUser(orderId);
        }
    }
}
```

`OrderService`, `OrderStatus`, and caller-identity resolution are hypothetical application components not supplied by the example. This illustrates tool organization; to compile and run, provide the service, bean wiring, dependencies, and security configuration matching your release.

The same `lookupOrder` implementation can serve either a stateful or stateless server if the SDK supports it, because **business rules and authorization do not depend on whether MCP sessions are stored**. Over HTTP, ensure caller identity propagates reliably into the business layer; never assume blocking `ThreadLocal` state automatically survives across reactive pipelines or async callbacks.

## 8. Three Practical Selection Scenarios

### Scenario A — Catalog Lookup Across Multiple Replicas

An e-commerce system exposes `catalog.search`, `inventory.check`, and `orders.lookup`. Every request is independent, the backend reads from a database, and the Host simply calls tools and reads results.

**Recommended choice:** evaluate **stateless Streamable HTTP** if your Spring AI/MCP SDK supports it, especially behind a load balancer with multiple replicas.

Rationale: there is no need for per-client subscriptions; requests can land on any replica. Keep tool schemas consistent, enforce authorization on every request, and configure proper timeouts. Statelessness does not remove the need to decide whether write actions are safe to retry.

### Scenario B — Per-Session Document Change Tracking

An assistant needs to subscribe to multiple resources and receive notifications when documents change, while each user has permission to view a different subset of documents.

**Recommended choice:** prefer **stateful** if your SDK version supports the needed subscription/notification mechanism over the chosen transport. Store subscriptions scoped by session and permissions, clean them up on expiration, and plan notification routing across replicas.

If the SDK does not support subscriptions under your desired transport/mode combination, revise the requirement or pick an alternate design instead of advertising a capability the server cannot fulfill.

### Scenario C — Long-Running Report Export Job

Tool `reports.startExport` starts a job that may take several minutes; the user later checks job status.

A sound design uses **stateless tool calls** for `startExport` and `getExportStatus`, storing job IDs and state in a database or queue. Conversely, if you want to push live progress directly to the client via ongoing interaction or session-bound notifications, you may need **stateful** mode or another SDK-supported streaming mechanism.

**Lesson:** having a long-running business process does not automatically mandate a stateful MCP session; distinguish durable job state from protocol session state.

## 9. Multi-Instance Deployments and Session Errors

### 9.1. Stateful Behind a Load Balancer

```mermaid
flowchart LR
    C[MCP Client] --> LB[Load Balancer]
    LB --> A[Replica A<br/>Session S in RAM]
    LB --> B[Replica B<br/>No Session S]
    A --> DB[(Business Data)]
    B --> DB
```

If `initialize` lands on Replica A and creates Session S, but the next request is routed to Replica B, B may have no record of that session. Sharing the same business database **does not necessarily** solve this, because protocol session state may live in memory or inside the transport provider.

Design options to evaluate:

- **Session affinity / sticky routing:** route a session's requests to the same replica. Simpler in some setups, though sessions still vanish if that replica restarts.
- **State/session routing or shared store:** viable only if the SDK/transport supports externalizing or recovering that state; never assume Redis alone solves active SSE streams and in-memory callbacks.
- **True stateless mode:** when features allow and the SDK supports it, keep each request self-contained to minimize replica affinity.
- **Lifecycle bounds:** timeouts, TTLs, cleanup, and session caps to prevent resource leaks.

### 9.2. Errors That Must Be Handled Transparently

| Observed Error | Likely Interpretation | Client / Host Action |
| --- | --- | --- |
| Non-existent/expired Session ID; Server returns 404 per session contract | Server session expired or request hit a replica lacking state. | Re-initialize a valid session; distinguish unexecuted calls from calls that may have run. |
| Server rejects request missing session ID | Client dropped header or middleware/proxy stripped it. | Inspect headers, SDK, transport, and reverse proxy rules. |
| Server returns 401/403 | Missing or insufficient authentication/authorization. | Fix credentials/authorization; never treat a session ID as a login token. |
| Connection drops mid-stream | Transport/proxy timeout, replica restart, network glitch. | Surface status and reconnect per version rules; never claim the job succeeded. |
| Request unsupported in stateless mode | SDK/transport lacks features requiring session state. | Switch to stateful mode or redesign the capability. |
| `tools/call` returns `isError: true` | Tool failed at the business level. | Handle tool errors separately from handshake/session failures. |
| Duplicate orders appear after retry | Write operation lacked idempotency. | Introduce idempotency keys/transactions and safe retry rules. |

Depending on the spec and SDK, terminating sessions via HTTP `DELETE` may or may not be supported. If the server does not support active termination, rely on expiration and cleanup policies. Never assume `DELETE /mcp` works universally on every MCP Server.

## 10. Security in Stateful and Stateless Modes

MCP standardizes the tool-calling contract, not user authentication or business-object authorization. Both models must obey these principles:

1. **Authenticate every necessary request:** over HTTP, use proper authentication; never treat prompt contents or session IDs as caller identity.
2. **Authorize inside the tool/service:** `orders.lookup("DH-2048")` must verify the caller can view that order, even if the input schema is completely valid.
3. **Restrict trusted Clients and Origins:** internal/local HTTP servers must configure host binding, `Origin` validation, and protections against unintended access per transport security guidance.
4. **Protect session state:** if a stateful server issues session IDs, generate unpredictable IDs, enforce expiration, and keep them out of logs, URLs, and analytics.
5. **Never let tool output dictate policy:** resources or tool results may contain prompt injection; the Host must treat them as untrusted data.
6. **Guard side effects:** writes/deletes require validation, permission checks, confirmation when warranted, and idempotency; statelessness does not guarantee safe retries.
7. **Cap resources:** enforce timeouts, connection limits, session limits, payload size caps, and subscription/streaming bounds.

Never hardcode tokens or API keys in source code or logs. With WebFlux, verify that security context propagates reliably across asynchronous operators.

## 11. Test Matrix for SDK Support and Runtime Behavior

Test using an MCP Client or test harness matching **your exact protocol version** and transport; not every test needs a live LLM call. What matters is observing actual behavior of `initialize`, `tools/list`, `tools/call`, and sessions.

| Test Case | Execution | Expected Result |
| --- | --- | --- |
| Stateful initialization | Send `initialize` to a stateful-configured HTTP server. | Response has expected version/capabilities and session header if used by SDK. |
| Subsequent call in same session | Send `tools/list` and `tools/call` with the issued session ID. | Server recognizes the session and responds validly. |
| Missing or invalid session ID | Omit or alter `Mcp-Session-Id` on session-requiring requests. | Server rejects per contract without leaking into another user's session. |
| Session close or expiration | Close session via supported API or wait for test TTL. | Session is released; subsequent requests follow session-error rules. |
| Stateless initialization | Send `initialize` to the SDK's stateless mode. | Handshake succeeds without relying on per-replica stored sessions. |
| Cross-replica routing | Send consecutive requests via LB across multiple independent replicas. | Stateless handles requests consistently; stateful enforces proper routing/state. |
| Client requests unsupported capability | Inspect capabilities and invoke an unadvertised feature. | Clear rejection without pretending the feature works. |
| Subscriptions/notifications | Subscribe to resources if SDK, mode, and server support it. | Notifications reach the right client/URI and clean up on close. |
| Expired token / insufficient permissions | Call a tool reading data belonging to another caller. | Rejected at authn/authz layer with zero data leakage. |
| Timeout during write call | Sever connection after sending command before receiving reply. | Client/Host does not blindly retry; verifies state and idempotency. |
| Replica restart | Restart an instance holding state. | Sessions drop or recover as designed; errors are surfaced clearly. |

### Minimum Observability During Testing

Log non-sensitive fields: server name, transport, negotiated MCP version, intended server mode, actual server mode, active session count, `tools/list`/`tools/call` method, latency, timeouts, 4xx/5xx codes, and business errors. Use a correlation ID to trace a request across Host, MCP Client, Server, and backend. Redact tokens, session IDs, and user data in logs.

**Passing criterion:** runtime testing confirms the SDK behaves properly under your chosen combination of **Spring AI version + MCP SDK version + server starter + transport + state mode + capabilities**. Seeing a `stateless` key in YAML alone is insufficient proof.

## 12. Selection Decision Tree

```mermaid
flowchart TD
    A[Which transport will the MCP Server use?] --> B{STDIO or HTTP?}
    B -->|STDIO| C[Follow STDIO process lifecycle and SDK API]
    B -->|HTTP| D{Does the SDK/release support stateless?}
    D -->|No / unverified| E[Use an SDK-supported mode or upgrade deliberately]
    D -->|Yes| F{Need long-lived sessions/subscriptions/notifications?}
    F -->|No, independent requests| G[Evaluate stateless first]
    F -->|Yes| H[Evaluate stateful and matching capabilities]
    G --> I[Test handshake, tools, auth, and LB]
    H --> J[Test session lifecycle, replicas, TTL, and security]
    E --> K[Check exact version docs and run tests]
    C --> K
```

This is a decision aid, not a rigid rule across every SDK. If the main requirement is streaming within **a single request**, check which modes your SDK supports for that stream before assuming stateful is mandatory. If business data must persist long-term, store it in proper business storage rather than relying on MCP sessions.

## 13. Case Study Exercises

**Case 1.** A team builds an authenticated exchange-rate MCP Server; each tool call only reads from an external API. The service must scale across multiple Kubernetes replicas. The current SDK supports stateless Streamable HTTP, and subscriptions are not needed.

- Which mode do you choose, and why?
- If the second request hits a different replica, what must remain consistent across both replicas?
- If the external API fails, how should the tool result report it?

**Case 2.** A document server lets clients subscribe to URIs and pushes notifications when documents change. The SDK supports subscriptions only in stateful mode.

- Can you enable stateless mode just to scale while still advertising subscriptions?
- How must session management, notification routing, and cleanup work?
- Does a session ID replace checking whether the user can view a document?

**Case 3.** An invoice-generation job can take 30 seconds. The HTTP Client times out after 10 seconds, even though the server may have completed the job.

- Does stateful or stateless mode automatically solve this problem?
- Should `invoices.create` be retried immediately?
- How can you design job IDs, idempotency keys, and a status-polling tool?

**Answer guidelines:** (1) stateless fits well if supported by the SDK; replicas must share identical schemas, permissions, and data sources; backend errors must be surfaced clearly; (2) you must use a mode that supports subscriptions or adjust requirements, manage session lifecycle, and enforce independent authorization; (3) no—this is a business execution and retry problem requiring idempotency and status checks before re-invoking.

## 14. Key Takeaway

**Stateful vs. stateless is a decision about MCP session state and transport/SDK capabilities, not the presence or absence of a database.** In Spring AI, verify your exact starter, MCP SDK version, server mode, and supported capabilities before configuring. Stateful fits when the server must retain per-session state and interactions; stateless fits independent requests and usually simplifies horizontal scaling. Whichever you choose, thoroughly test `initialize`, tool contracts, security, failure lifecycles, and `ChatClient` integration on the Host side.
