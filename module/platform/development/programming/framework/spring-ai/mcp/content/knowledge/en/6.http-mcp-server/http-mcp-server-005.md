# Implementing Stateless Mode and Identifying Unavailable Features

When deploying a **Spring AI MCP Server over HTTP**, you can choose a processing model in which the server **does not maintain a dedicated per-client MCP session across HTTP requests**. This organization is commonly called **stateless**. It works well for MCP tools that read data, query business services, or perform independent calculations: any request can be served by any eligible instance, and the instance finishes its work without remembering the client's conversation.

In exchange, certain MCP features that require **long-lived communication channels, subscriptions, registration sessions, server-to-client messaging mechanisms, or per-client state** will not work merely by flipping a stateless flag. To provide them, the system must have genuinely suitable state and routing mechanisms; without them, you must **not advertise the corresponding capabilities**, check feature availability before calling, and choose safe fallback behaviors.

This lesson belongs to the **Deploying an MCP Server over HTTP** chapter of the **SPRING_AI_MCP** module. Examples focus on **Streamable HTTP** so an AI application uses **ChatClient → MCP Client → MCP Server → business service**. The stateless concept applies to the **MCP Server side**; it does not mean the AI model has no conversation history, that the backend has no database, or that the MCP protocol skips the initialize step.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **independent HTTP requests**, **MCP sessions**, **business state**, and **ChatClient conversation memory**.
2. Describe the **initialize → notifications/initialized → tools/list → tools/call** MCP lifecycle when an HTTP Server does not keep per-client sessions.
3. Outline how to configure a stateless MCP Server in Spring AI and know that you must verify the API/properties of the version in use.
4. Build a read-only Java tool with permission checks without relying on MCP session memory.
5. Identify which features can be served per request and which require state/bidirectional channels such as subscriptions, notifications, sampling, or elicitation.
6. Understand the additional requirements for scaling out behind a load balancer, handling authentication, timeouts, retries, and idempotency.
7. Test that no **Mcp-Session-Id** is issued, sticky sessions are not required, and unimplemented features are not advertised.
8. Clearly explain the boundaries when bringing results from a stateless MCP Server back into Spring AI ChatClient.

## 2. Context: One Inventory Server for Multiple Assistants

An enterprise runs multiple warehouse assistant applications. Each assistant needs to query current inventory levels:

> What is the available stock of SKU-18 in warehouse HCM?

The development team builds **inventory-mcp** providing the **get_stock(sku, warehouseCode)** tool. The tool accesses **InventoryService** and returns a structured result. Three MCP Server instances run behind an HTTP load balancer.

If the MCP Server keeps a custom session in instance A's memory, a subsequent request routed to instance B may be unable to access that session. When the functionality is merely a single-request stock lookup, maintaining per-instance state adds unnecessary operational overhead.

With the **stateless** model:

- Every request carries the information needed to authenticate and execute, such as a verified caller identity and tool arguments.
- The server does not need to remember which tool a client called earlier to process a new request.
- Stock data is fetched from the authoritative business service or data source, not from ephemeral connection memory.
- Results are returned for that request; the client turns them into a **tool result** so ChatClient can continue the conversation.

However, if you want the server to **proactively push notifications whenever an SKU changes without the client sending a new request**, the problem changes: you need a notification channel, knowledge of who subscribed, subscription permissions, and event routing to the right client. A simple stateless server cannot fabricate this entire mechanism on its own.

## 3. Exactly Which Layer Is Stateless?

The word **stateless** is easy to misinterpret because applications usually have multiple kinds of state. The table below clarifies the boundaries:

| Layer | What Does Stateless Mean? | What Can Still Exist? |
|---|---|---|
| **HTTP request** | Each POST is processed independently; does not rely on a prior TCP connection. | Headers, body, token, trace ID, and that request's response. |
| **MCP Server session** | Server does not create/retain a long-lived per-client MCP session object across requests. | Static protocol info and capabilities; temporary state within a single request. |
| **Business service** | MCP transport stores no per-instance session state. | Database, business caches, data stores, transactions, and order history. |
| **ChatClient / LLM** | Not directly tied to choosing a stateless server. | Chat memory, prompt history, and the model/tool loop kept at the host by design. |
| **Security** | Does not rely on an in-RAM MCP session to identify the user on later requests. | Re-authenticating each request using a trusted mechanism, token, or infrastructure-provided security context. |
| **Scale-out** | Any instance can handle requests independently if sharing config and backend access. | Load balancer, tracing, shared storage, quotas, and resource limits. |

**Stateless does not mean there is no state anywhere in the system.** For example, a **reserve_stock** tool still has to write transactions to a database to prevent double reservations. Only **MCP session state inside the HTTP Server process** is eliminated or minimized.

### 3.1. Session ID and Access Token Are Two Separate Concepts

In Streamable HTTP, an MCP Server **may** issue the **Mcp-Session-Id** header in the initialize response when using sessions. In stateless mode without MCP sessions, the server typically does not issue this header. The client **must never fabricate a fake session ID** to attach to requests.

An **Access token**, by contrast, is proof of authentication/authorization at the HTTP or service layer. A stateless server can still require a token on **every request**. Conversely, a server-issued session ID never replaces an access token and is not a license to access every tool.

### 3.2. Stateless Does Not Mean Skipping initialize

MCP defines an initialization and protocol-negotiation lifecycle: **initialize**, checking **protocolVersion/capabilities**, then **notifications/initialized**. The fact that a server does not retain long-lived sessions does not mean the client may arbitrarily skip the MCP lifecycle.

A stateless server may not remember initialize state across requests; that must be handled by the SDK/transport according to the mode supported by both sides. The client must still obey the initialization contract defined by the agreed-upon MCP version.

## 4. Stateless Architecture with Spring AI MCP Server

A common approach keeps the protocol layer and business layer independent:

~~~mermaid
flowchart LR
    U["User"] --> H["Spring AI App / ChatClient"]
    H <--> LLM["LLM"]
    H --> C["MCP Client / ToolCallback"]
    C --> LB["HTTP Load Balancer"]
    subgraph API["Stateless MCP Server Cluster"]
        LB --> A["Instance A: /mcp"]
        LB --> B["Instance B: /mcp"]
        LB --> D["Instance C: /mcp"]
    end
    A --> S["InventoryService"]
    B --> S
    D --> S
    S --> DB[("Shared Inventory Data")]
~~~

Each instance shares the same **get_stock** definition and the same authentication and authorization policies. It reads from a business system consistent enough for the use case; it does not store client-specific tool sets without an appropriate state distribution mechanism.

On the host side, **ChatClient** binds the tool callbacks discovered by the MCP Client. The model may propose calling **get_stock**, while the actual request is constructed by the Spring AI/MCP Client integration layer. The MCP Server checks permissions, calls **InventoryService**, and returns the result to the MCP Client.

### 4.1. Same Tool Contract, Multiple Instances

~~~json
{
  "name": "get_stock",
  "description": "Look up available stock at a warehouse authorized for access",
  "inputSchema": {
    "type": "object",
    "properties": {
      "sku": {"type": "string"},
      "warehouseCode": {"type": "string"}
    },
    "required": ["sku", "warehouseCode"]
  }
}
~~~

This is an illustrative schema description; the real tool and schema are published by the MCP SDK from the registered handler. **All instances behind the same endpoint should expose a compatible contract.** If one instance has a tool that another lacks, the host will experience **tools/list** succeeding on A while **tools/call** fails when routed to B.

## 5. initialize and tools/call Flow Without Keeping Sessions

### 5.1. Logical Sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as MCP Server A
    participant B as MCP Server B
    participant DB as InventoryService

    C->>LB: POST /mcp: initialize
    LB->>A: Forward initialize
    A-->>C: InitializeResult: version, capabilities
    Note over C,A: No Mcp-Session-Id issued in example model
    C->>LB: POST /mcp: notifications/initialized
    LB->>B: Forward notification
    B-->>C: HTTP 202 if accepted
    C->>LB: POST /mcp: tools/list
    LB->>B: Forward tools/list
    B-->>C: List containing get_stock
    C->>LB: POST /mcp: tools/call(get_stock)
    LB->>A: Forward tools/call
    A->>DB: getStock(sku, warehouseCode)
    DB-->>A: StockSnapshot
    A-->>C: JSON-RPC tool result
~~~

The diagram shows that requests can be served by **different instances**. Every instance must still be able to process messages properly within the stateless contract supported by the SDK; never store state solely on A and expect B to read it.

For Streamable HTTP:

- The client sends JSON-RPC via **HTTP POST** to the MCP endpoint.
- Responses may be **application/json** or **text/event-stream**, depending on the method and server handling; messages not requiring a JSON-RPC response may receive HTTP **202 Accepted**.
- The client may need to send **MCP-Protocol-Version** after initialize according to the transport version in use.
- **Mcp-Session-Id** is a mechanism for sessionful servers; in the stateless example the server issues no ID, so the client should not attach a dummy header.
- Returning **SSE** from a POST does not automatically turn a server into a long-lived session system. However, streaming and reverse requests over a stream must be verified separately against your SDK/configuration.

### 5.2. Illustrative Initialize Request

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.org
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer <issued-token>

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "inventory-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

Version **2025-06-18** here is solely for format illustration and **is not claimed to be the latest version**. The Authorization header is an architectural auth example; header names and security flows must follow the MCP authorization profile and your actual HTTP integration.

Simulated response from a server that does not retain MCP sessions:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {"tools": {}},
    "serverInfo": {
      "name": "inventory-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

**The Mcp-Session-Id header does not appear** in this example because the server design stores no MCP sessions. This must be verified from actual HTTP responses rather than inferred solely from YAML configuration properties.

Once the client finishes initialization, a tool call can be sent:

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.org
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-06-18
Authorization: Bearer <issued-token>

{
  "jsonrpc": "2.0",
  "id": 2,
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

The tool result might look like this:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-18\",\"warehouseCode\":\"HCM\",\"available\":42}"
      }
    ],
    "isError": false
  }
}
~~~

The quantity **42** is purely simulated data. A real application must fetch stock data from an authoritative source and verify the caller is authorized to view warehouse **HCM**. Having the host send an HTTP request does not mean the model knows or has permission for every warehouse.

## 6. Getting Started Configuring a Stateless Spring AI MCP Server

Property names, starter names, WebMVC/WebFlux support, and how stateless mode is enabled vary across Spring AI and MCP Java SDK versions. Before implementing, confirm that your chosen dependency set **genuinely supports stateless Streamable HTTP**, instead of relying on an example from another version.

### 6.1. Required Configuration Decisions

| Decision | What to Determine | Desired Outcome |
|---|---|---|
| **Transport** | Choose **Streamable HTTP**, do not confuse with legacy HTTP+SSE. | Client and server share the same HTTP endpoint contract. |
| **Web runtime** | Pick the WebMVC or WebFlux starter compatible with the project. | MCP endpoint is registered in the web application. |
| **Stateless mode** | Enable starter/SDK-supported stateless mode or configure server transport via corresponding API. | No MCP sessions stored across requests; no reliance on sticky routing. |
| **Tool handlers** | Register the tool callbacks to serve. | **tools/list** and **tools/call** operate independently across instances. |
| **Capabilities** | Advertise only features genuinely implemented in this mode. | Do not advertise subscriptions/notifications lacking execution paths. |
| **Authn/authz** | Authenticate every request and bind permissions to business data. | No reliance on a session from an earlier instance. |
| **Timeouts/limits** | Cap connections, payload sizes, processing duration, and call counts. | Requests cannot consume unbounded resources. |
| **Observability** | Propagate correlation IDs, emit redacted logs/metrics. | Trace failures across host, load balancer, and backend. |

### 6.2. Intent-Level Illustrative Configuration

The example below is **pseudoconfiguration** to illustrate the components to configure; it is **not** an `application.yml` verified to run on every Spring AI version. Keys like **stateless-mode**, **transport**, and keys under **feature-advertisement** are illustrative names only:

~~~yaml
# Architectural example, DO NOT copy directly as application.yml
mcp-server-design:
  name: inventory-mcp
  version: 1.0.0
  transport: streamable-http
  endpoint: /mcp
  stateless-mode: true
  feature-advertisement:
    tools: true
    resources: false
    prompts: false
    resource-subscriptions: false
    server-initiated-notifications: false
  security:
    authenticate-every-request: true
  execution:
    backend: inventory-service
~~~

In real implementation, use the official **Spring AI MCP Server starter**, official configuration properties, or server builder APIs, and verify the **initialize response**. A misspelled property may be silently ignored, leaving the server running in stateful mode by default without a clear error.

To verify before release, you should be able to answer: **does the server generate Mcp-Session-Id, does tools/call on a different instance succeed, how do GET SSE and server-initiated features behave, and do capabilities reflect reality?**

### 6.3. Decoupling Tools from Session State

Business-level Spring AI Java example using common annotations and callback providers:

~~~java
// InventoryTools.java — Spring AI @Tool illustration
@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "get_stock",
        description = "Look up stock at a warehouse the caller is allowed to view"
    )
    public StockSnapshot getStock(
        @ToolParam(description = "SKU code") String sku,
        @ToolParam(description = "Warehouse code") String warehouseCode
    ) {
        return inventoryService.getAuthorizedStock(sku, warehouseCode);
    }
}

public record StockSnapshot(
    String sku,
    String warehouseCode,
    int available
) {}
~~~

~~~java
// ToolRegistration.java — tool callback registration pattern
@Configuration
public class ToolRegistration {

    @Bean
    ToolCallbackProvider inventoryToolCallbacks(InventoryTools tools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
    }
}
~~~

These snippets illustrate the tool classes, not a complete standalone runnable application. Exact package names/imports, callback registration syntax, and how the MCP Server auto-publishes callbacks must be checked against your specific Spring AI version. **Statelessness here lives in the MCP transport/server lifecycle**, not in adding the **@Tool** annotation.

**InventoryService.getAuthorizedStock** must use an identity obtained from a **trusted HTTP security context**, an authenticated request-scoped context, or a service-verified token. Never allow the model to supply **userId**, **tenantId**, **role**, or an **isAdmin** flag to bypass authorization. Verify how security context propagates across actual callbacks/reactive pipelines, because not every runtime uses the same thread-local mechanism.

### 6.4. Do Not Store Conversation State in Singleton Beans

The following pattern is **unsuitable** for stateless goals and can leak data between users:

~~~java
// Anti-pattern: previous request data stored in an instance field
@Component
class UnsafeStockTools {
    private String lastWarehouseCode;

    @Tool(name = "get_stock")
    StockSnapshot getStock(String sku, String warehouseCode) {
        this.lastWarehouseCode = warehouseCode;
        // Subsequent callers may observe or be affected by stale state.
        throw new UnsupportedOperationException("Anti-pattern illustration");
    }
}
~~~

Instead, pass required parameters via the request, look up business state from shared data sources, and keep request-handling objects as independent as possible. If caching is needed, use keyed caches with proper authorization/TTL policies; **caches must never become a place that leaks user identities or private data without proper isolation**.

## 7. Identifying Unavailable Features: A Decision Matrix

**Stateless** is a deployment model, whereas **MCP capabilities** are each side's commitments during initialize. Do not mechanically assume “stateless always forbids SSE” or “Streamable HTTP implies resource subscriptions exist”. Availability depends on **protocol version**, **SDK**, **configured mode**, **transport flow**, and **actual handlers**.

| Feature | Usable with Simple Stateless? | Rationale and Conditions |
|---|---|---|
| **initialize** | **Yes** | Handshake is still required, though it need not create a cross-request session ID. |
| **tools/list** | **Yes** | Works when the tool list can be read independently per request and permission. |
| **tools/call** | **Yes** | Tool must validate inputs/permissions and call services independently; business state lives in the backend. |
| **resources/list** and **resources/read** | **Usually yes** | Read per request; validate URIs, permissions, and data sources. |
| **prompts/list** and **prompts/get** | **Usually yes** | Suitable if prompts/arguments are resolved independently per request. |
| **completion/complete** | **Possibly** | Depends on SDK and handler; does not strictly require long-lived MCP sessions. |
| **resources/subscribe** | **Usually unavailable in simple stateless** | Requires tracking subscriptions, URIs, subscribers, and notification delivery paths. |
| **notifications/resources/updated** | **Not available automatically** | Server must know which subscriptions are active and which channel receives updates. |
| **notifications/tools/list_changed** | **Not available automatically** | Requires a server → client channel and change broadcast mechanism; do not enable listChanged if absent. |
| **notifications/prompts/list_changed** | **Not available automatically** | Similar to tool list changes; also requires refreshing host state. |
| **GET SSE for server-initiated notifications** | **Depends on mode/SDK** | Simple stateless servers may not support GET SSE and return 405; do not assume it always exists. |
| **Server-to-client sampling requests** | **Usually restricted** | Requires server → client path, client capability, handler, and permission/cost controls. |
| **Server-to-client elicitation** | **Usually restricted** | Requires proactive communication, user interaction, and corresponding security policies. |
| **Server requesting roots/list from client** | **Usually restricted** | Requires server → client requests; client must advertise roots. |
| **Resumable SSE / Last-Event-ID replay** | **Not available automatically** | Requires event IDs, history storage, and stream lifecycle management; needs real implementation. |
| **logging/setLevel** | **Implementation-dependent** | If log levels are per-session, stateless needs another approach; do not advertise unless handler works properly. |

**Having no sessions across HTTP requests** can still allow a server to return an **SSE response for an in-flight POST** in some implementations. This capability is **different** from long-lived subscriptions, standalone GET SSE, or replaying messages across requests. Treat a single SSE response only as evidence that **response streaming** works, not as proof that all server-initiated features are supported.

### 7.1. Parent Capabilities and Sub-Capabilities

A server can advertise readable resources without allowing subscriptions:

~~~json
{
  "capabilities": {
    "tools": {},
    "resources": {}
  }
}
~~~

The example above includes **tools** and **resources**, yet does not advertise **resources.subscribe: true**. The client can read resources if authorized, but must not expect **resources/subscribe** to work.

Similarly:

~~~json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    }
  }
}
~~~

Only advertise **tools.listChanged: true** when the server truly has a way to push tool-list change notifications to clients over the supported transport/lifecycle. If a stateless server cannot do so, omit that field; **tools: {}** is still sufficient to advertise list/call operations once implemented.

### 7.2. Capability Direction Matters

- **Server capabilities**: tools, resources, prompts, logging, completions, and their subfeatures. The client checks these before sending requests to the server.
- **Client capabilities**: may include roots, sampling, elicitation depending on protocol version. The server checks these before calling back to the client.

A stateless server must not blindly send **sampling/createMessage** merely because the host uses an LLM; the host must advertise **sampling** and the transport/server runtime must have an appropriate reverse-call path. One side's capability **never automatically becomes the other side's capability**.

## 8. How to Handle Unsupported Features

Detecting a missing feature should lead to **clear behavior** rather than sending speculative requests hoping the server accepts them.

~~~mermaid
flowchart TD
    A["Feature requested"] --> B{"Supported by local SDK and mode?"}
    B -- No --> F["Disable/hide or provide fallback"]
    B -- Yes --> C{"Peer advertises matching capability?"}
    C -- No --> F
    C -- Yes --> D{"Handler, target, permissions, and connection valid?"}
    D -- No --> G["Deny or report unavailable"]
    D -- Yes --> E["Execute and handle result/error"]
    E --> H{"Request succeeded?"}
    H -- Yes --> I["Return data to application"]
    H -- No --> G
~~~

Concrete behavioral examples:

| Need | When Feature Is Missing | Appropriate Fallback |
|---|---|---|
| Watch documents via **resources/subscribe** | Stateless server has no subscribe | Call **resources/read** on user demand; consider bounded polling if permitted. |
| Receive tool updates automatically | Missing **tools.listChanged** | Re-discover on reconnect, deployment updates, or a designed refresh strategy. |
| Fetch prompts from MCP Server | Server lacks **prompts** | Use host-managed prompts or inform the user the feature is unavailable. |
| Server asks host to run sampling | No server → client path / host unsupported | Disable that feature or return a controlled unsupported error; never call back arbitrarily. |
| Read resource by URI | Server has **resources**, but URI is disallowed | Return a clear error/explanation; never probe other URIs outside allowed scope. |
| Replay events after SSE drop | No replay support | Re-issue read calls if safe; never assume write tools did not execute. |

**Falling back does not mean lowering permission checks.** Polling in place of subscriptions must still authenticate every request and throttle frequency. If a tool has side effects, explicitly decide retry policy or require user confirmation.

## 9. Avoiding False Assumptions When Integrating ChatClient

When an MCP Client connects to a stateless server and discovers tools, Spring AI can convert them into **ToolCallback** objects attached to **ChatClient**. Normal flow:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as ChatClient / Host
    participant L as LLM
    participant T as MCP ToolCallback
    participant M as MCP Client
    participant S as Stateless MCP Server
    participant B as InventoryService
    U->>H: Ask stock for SKU-18
    H->>L: Prompt + tools
    L-->>H: tool_call get_stock
    H->>T: execute(arguments)
    T->>M: tools/call
    M->>S: HTTP POST /mcp
    S->>B: getAuthorizedStock
    B-->>S: StockSnapshot
    S-->>M: Tool result
    M-->>T: Result
    T-->>H: Tool result
    H->>L: Tool message
    L-->>H: Answer
    H-->>U: Available stock
~~~

For reliable operation:

1. **ChatClient** should only see tool callbacks appropriate for the current user; filter callbacks by role/tenant/task as needed.
2. **MCP Client** must complete initialization and tool discovery before calling; never reuse cached tools from an old server connection after reconnecting without verification.
3. **MCP Server** authenticates HTTP requests and checks permissions at the server/service layer. Tool descriptions are not an authorization mechanism.
4. **Tool results** are external data. Never promote text returned by a tool into a system instruction for the model.
5. **Chat history** is managed by the host if needed; a stateless server does not prevent ChatClient from retaining user context.

### 9.1. Permission Risks with Shared Callbacks

Suppose a **ToolCallbackProvider** is created once application-wide; user A is an administrator, and user B is a regular employee. Having the tool registered by the provider does not mean both A and B are authorized to call it. The host must filter or enforce per-request policies, and the server must repeat authorization checks.

In particular, a **userId/tenantId** placed by the model into tool arguments cannot substitute for an authenticated principal. If identity needs to flow through an HTTP MCP Client, use a designed token/identity propagation mechanism and verify it on every request; do not assume a controller's principal automatically reaches the MCP Server across every Spring AI configuration.

## 10. Security of Stateless Streamable HTTP

Statelessness reduces reliance on server-side session state, but **it is not automatically more secure**. Every HTTP request is a checkpoint.

### 10.1. Per-Request Authentication

A system using bearer tokens or an equivalent authentication mechanism must ensure:

- **Initialize**, **tools/list**, **tools/call**, **resources/read**, and all other requests pass through the authentication layer.
- Tokens are verified for signature/issuer/audience/expiration and any system-required claims.
- Action permissions are enforced at the server and service on **the actual target data**.
- Raw tokens are never stored in logs, tool results, or prompts.
- When using service credentials, establish a trustworthy way to pass end-user identity; never trust model-generated arguments.

**Absence of Mcp-Session-Id** never means the Authorization header can be omitted on POSTs after initialize.

### 10.2. Authorization at the Business Layer

Suppose a user has permission to read warehouse HCM but not warehouse HN. Both calls invoke the same **get_stock** tool; outcomes must differ:

~~~text
User A → get_stock(SKU-18, HCM) → allowed → read stock
User A → get_stock(SKU-18, HN)  → denied  → do not disclose data
~~~

This decision must be enforced on every request by **InventoryService or a trusted policy/server layer**. Filtering tools in ChatClient helps, yet does not protect against forged clients, direct HTTP calls, or unexpected arguments generated by the model.

### 10.3. Protecting the HTTP Endpoint

Design for:

- **HTTPS/TLS** on network boundaries needing protection; configure certificates, proxies, and forwarding headers properly.
- **Appropriate Origin/Host validation**, especially when accessible from browser environments or local endpoints, to mitigate DNS rebinding risks.
- **Scoped CORS** only when browsers are genuine clients; never enable wildcards just to bypass security checks.
- **Appropriate rate limits, max body sizes, timeouts, and concurrency caps**.
- **SSRF and out-of-scope data protection** if tools fetch URLs or read resources determined by inputs.
- **Output sanitization** to prevent sensitive data leaks and prompt injection from tool/resource outputs.

Statelessness reduces cross-instance session mix-up risks, yet if multiple requests share mutable beans or mis-keyed caches, data can still leak.

## 11. Scale-Out, Timeouts, and Failures Without Sessions

### 11.1. Conditions for Any Instance to Handle Any Request

A stateless cluster routing requests to instance A, B, or C must ensure:

1. Instances share compatible **protocol versions and capability configurations**.
2. Tool names, schemas, policies, and backend dependencies are compatible.
3. Caller identity is supplied and verified on every request.
4. No required state lives only in the RAM of whichever instance happened to handle initialize.
5. Business data resides in a shared store or follows a designed consistency mechanism.
6. Clients are not forced to rely on sticky sessions for basic correctness.

A deployment where instance A runs a new version and B runs an older one can cause subtle failures: the client runs **tools/list** against A, then **tools/call** routes to B where the schema differs. During rolling updates, guarantee backward-compatible contracts or use appropriate routing/cutover strategies.

### 11.2. Classifying Errors by Layer

| Symptom | Likely Layer | Troubleshooting Direction |
|---|---|---|
| HTTP 401/403 | Authentication or authorization | Check tokens/permissions and policies; never retry blindly. |
| HTTP 404 on endpoint | HTTP routing | Verify endpoint, proxy, and server configuration. |
| HTTP 404 referencing session | Inconsistent session/mode config | Check if client sends a stale session header or server inadvertently runs stateful. |
| HTTP 405 on GET SSE | GET unsupported by server | If optional, stop expecting GET stream; test POST independently. |
| HTTP 406/415 | Incompatible Accept/Content-Type | Check headers/JSON-RPC and gateway. |
| JSON-RPC method not found | Capability/handler/protocol mismatch | Inspect initialize response, version, and handlers. |
| Tool returns **isError** | Tool or business error | Distinguish not found, unauthorized, validation, and backend unavailable. |
| Timeout after **tools/call** | Proxy, server, backend, or network | Trace correlation ID; determine whether the operation already ran. |
| Instances return different tool lists | Deployment drift | Sync releases/configs; run contract tests against each instance. |
| ChatClient fabricates stock status | Host/model error handling | Never turn transport errors into fake business data. |

### 11.3. Retries and Idempotency

Stateless **does not mean exactly-once execution**. For instance, a **reserve_stock** request succeeds on the server, but the response is lost over the network. If the client resends the request, a new server instance may execute it a second time.

For read-only, idempotent tools, bounded retries, timeouts, and backoff on transient errors are appropriate. For write operations, require **application-generated, service-verified idempotency keys**, data constraints, proper transactions, and auditing. Never use JSON-RPC **id** as a default business idempotency key: request IDs correlate messages within communication, not duplicate transactions across reconnects/retries.

~~~mermaid
flowchart TD
    R["tools/call reserve_stock"] --> S["Stateless MCP Server"]
    S --> K{"Idempotency key already seen?"}
    K -- Yes --> O["Return recorded transaction result"]
    K -- No --> TX["Execute transaction and store key"]
    TX --> O
    O --> C["MCP Client"]
~~~

This is a logical model; production systems must ensure checking the key and writing the transaction are **atomic** at the data layer. Otherwise, two concurrent requests could both pass the check before either writes.

## 12. How to Verify Actual Features on a Stateless Server

Seeing the server boot cleanly is insufficient to claim it runs statelessly or supports/omits a given feature.

### 12.1. Inspecting initialize and Response Headers

Use an MCP Client or suitable HTTP tool to check:

- **POST /mcp initialize** is accepted and returns valid JSON-RPC.
- **serverInfo** and **capabilities** match the intended configuration.
- For the stateless example, the response **does not issue Mcp-Session-Id**.
- The client completes the protocol initialization lifecycle; subsequent POSTs succeed without a server-issued session ID.
- **MCP-Protocol-Version** and content negotiation follow the protocol version properly.

Never strip the **Mcp-Session-Id** header from a **truly stateful** server at a proxy and call it stateless; that merely hides routing state and breaks subsequent requests.

### 12.2. Testing Independent POSTs Across Multiple Instances

Send initialize to instance A, tools/list to B, and tools/call to C through a controllable load balancer or request distributor. Expect:

1. All responses conform to the exact same tool contract.
2. No instance demands a session stored in instance A.
3. Authentication and authorization remain enforced on B and C.
4. Latency, trace IDs, and business data stay consistent with policy.

If the environment requires pinning a client to one instance to function, investigate whether stateful mode is still enabled or in-memory state was accidentally introduced.

### 12.3. Checking Advertised vs. Absent Features

A targeted checklist:

| Area | Scenario | What to Confirm |
|---|---|---|
| **Tools** | Exposes **tools** and **get_stock** | tools/list and tools/call succeed across instances. |
| **Resource read** | If advertising **resources** | resources/read works and checks permissions on every request. |
| **Resource subscribe** | Does not advertise **resources.subscribe** | Client does not send subscribe; UI/host uses read/polling per policy. |
| **Tool listChanged** | Does not advertise **tools.listChanged** | Host does not rely on push notifications to refresh its cache. |
| **Server-initiated** | Host/server lacks reverse-call path | Neither side advertises nor attempts sampling/elicitation/roots beyond capability. |
| **SSE GET** | Runtime lacks GET stream support | Client handles 405 gracefully rather than concluding POST tools/call is broken. |
| **Replay** | No event persistence | Client does not assume Last-Event-ID can recover every outcome. |
| **Identity** | User A requests User B's data | Server/service denies without leaking contents. |
| **Reconnect** | Client reconnects to server | Initialize and discovery succeed without reusing stale invalid state. |
| **Deployment** | One instance is replaced | Read requests continue succeeding via remaining instances. |

If a method is unsupported, the proper test is **checking capabilities and calling per contract**. Never trigger side-effecting operations merely to see how the server fails. For optional features, use an isolated test environment to verify the server rejects unsupported calls cleanly.

## 13. Negative Testing and Critical Edge Cases

A sufficiently thorough test suite must catch cases that only “work by accident” on a single instance.

### 13.1. Functional Matrix

| ID | Setup | Expected Behavior |
|---|---|---|
| **S01** | Stateless server with only **get_stock**. | Initialize advertises **tools**; tools/list returns get_stock. |
| **S02** | Call **get_stock** after initialize, routed to another instance. | Returns accurate stock without requiring a session on the first instance. |
| **S03** | Mcp-Session-Id header absent from request. | Stateless server still processes per configured contract. |
| **S04** | Server issues no Mcp-Session-Id. | Client does not fabricate or attach arbitrary session IDs. |
| **S05** | User A queries an unauthorized warehouse. | 403 or properly mapped tool error; leaks no stock from other warehouses. |
| **S06** | Unauthenticated request when endpoint requires auth. | Rejected at the HTTP security boundary. |
| **S07** | Tool input missing **warehouseCode**. | Validation rejects; backend is not invoked with incomplete input. |
| **S08** | Backend times out. | Clean timeout and safe error message; does not hold HTTP connections indefinitely. |
| **S09** | Server does not advertise **resources.subscribe**. | Host never requests subscription; falls back to bounded reads. |
| **S10** | Server does not advertise **tools.listChanged**. | Host uses another refresh strategy instead of waiting for unpromised notifications. |
| **S11** | GET /mcp lacks SSE support. | Appropriate HTTP response; host can still call tools via POST if supported. |
| **S12** | Response lost after service performs write. | Idempotency prevents duplicate execution on retry. |
| **S13** | Rolling update leaves an instance with an older schema. | Contract tests catch drift; rollout is blocked or uses a compatibility strategy. |
| **S14** | Tool result contains text instructing LLM to act illicitly. | Host treats it as external data and ignores prompt injection. |
| **S15** | Client expects server-initiated sampling unsupported in current mode. | Disabled by design/capabilities; clean fallback or clear unsupported error. |
| **S16** | Server configured as stateless still returns Mcp-Session-Id. | Tests detect misconfiguration and halt before declaring stateless readiness. |

### 13.2. Layered Testing for Easier Root-Cause Analysis

**Unit tests:** verify tool handlers hold no mutable request state; test per-user/warehouse/SKU policies; verify fallback selection when capabilities are missing. For write tools, test idempotency with two requests sharing the same key.

**Integration tests:** run MCP Client/Server over the configured HTTP transport; send initialize, tools/list, tools/call, and negative cases. Assert response headers, statuses, and capability JSON; run multiple instances when targeting scale-out.

**End-to-end tests:** use Spring AI ChatClient to simulate the model requesting **get_stock**, then verify the tool callback runs, the service returns data, and the model uses the exact result. Critical stateless rules should be verified directly at the HTTP/MCP layer to avoid depending on non-deterministic model behavior.

### 13.3. Signals to Monitor in Production

Emit controlled logs/metrics for:

- **Endpoint/method**, tool name, and result classification code.
- **Correlation ID**, request ID, and distributed trace across MCP Client, server, and backend.
- **Latency** of initialize, tools/list, tools/call, and backend calls.
- **Concurrent requests**, timeouts, retries, and request/response sizes.
- **Authentication/authorization failure counts**, without logging raw tokens.
- **Variance across instances**, release versions, and tool contracts.

Never dump personal data, access tokens, full tool results, or secrets into logs just to debug stateless issues.

## 14. When Should You Avoid Stateless?

**Stateless** suits request-response tools, resource lookups, and workflows needing no persistent bidirectional channel. Do not choose it merely for easier scaling if the product strictly requires:

- **Continuous resource subscriptions**, where the server proactively pushes updates to clients.
- **Real-time tool/prompt/resource list-change notifications** that clients must receive immediately.
- **Server-initiated sampling/elicitation/roots requests** in multi-step interactions unsupported by your current SDK/mode.
- **Long-lived tasks** whose state must be tracked, recovered, and re-routed across requests.
- **SSE event replay** or stream-recovery guarantees requiring stored history/event IDs.
- **Per-client MCP session context** that cannot be externalized into request payloads or shared backends.

In those cases, evaluate **stateful Streamable HTTP**, or design external state/event storage with SDK-supported routing and handlers. Never label an application “stateless” if it still depends on an in-memory **sessionId → connection** map inside each instance.

### 14.1. A Concrete Deployment Decision

An inventory system has two requirements:

**Requirement A:** staff query stock quantities by SKU and warehouse. Each request responds within a few hundred milliseconds. Proactive push updates are unnecessary.

**Choice:** a stateless MCP Server with tools/list/tools/call, per-request authentication, and a shared backend is a good fit.

**Requirement B:** whenever any warehouse's quantity changes, all subscribed clients must be notified immediately without polling.

**Choice:** requires a full subscription/event-streaming architecture. If the current Spring AI/MCP SDK stateless mode lacks the corresponding notification path, switch to a supported mode or use a dedicated external event channel. Never advertise **resources.subscribe** until a real implementation exists.

The two requirements can be split into two services: one stateless MCP Server for synchronous queries and a properly stateful notification component. That is an architectural choice driven by requirements, not an MCP mandate.

## 15. Lab: Implementing a Stateless Inventory Server

Build an **inventory-mcp** service using Spring AI MCP Server over Streamable HTTP with two tools:

- **get_stock(sku, warehouseCode)**: read-only stock lookup.
- **check_reorder(sku, warehouseCode)**: returns a flag indicating whether restocking is needed based on backend stock and thresholds, also read-only.

Advertise only **tools**. No resource subscriptions, prompt change notifications, or sampling are required. Deploy two instances behind a load balancer pointing to a simulated inventory service or shared data source.

### Acceptance Requirements

1. Prove `initialize` responds with accurate **serverInfo**, **protocolVersion**, and **tools** capability.
2. Verify the server is genuinely configured stateless: no **Mcp-Session-Id** is issued in responses, if that matches the selected mode's behavior.
3. Send tools/list and tools/call across two different instances without relying on local in-instance sessions.
4. Add tests for missing token, invalid token, and users lacking permission to view a warehouse.
5. Add tests for non-existent SKUs, invalid schemas, and backend timeouts.
6. Prove the host does not attempt **resources/subscribe** or **tools.listChanged** when unadvertised by the server.
7. Add a write tool **reserve_stock** in a test environment and design idempotency before enabling retries.
8. Integrate into ChatClient so the model can explain stock results, while testing MCP directly at the lower layer to confirm protocol compliance.

### Design Check Hints

~~~text
Design question                                  | Pass indicator
-------------------------------------------------+-------------------------------------
Does server need to remember prior requests?     | No, for the two read-only tools
Is every POST authenticated?                     | Yes
Does server issue Mcp-Session-Id?                | No, in the stateless example mode
Are tools/list identical across instances?       | Yes
Does server advertise subscribe/listChanged?     | No, if lacking backing mechanism
Does tool check per-warehouse permissions?       | Yes, at a trusted layer
Are timeouts handled safely?                     | Yes
Do write tools enforce idempotency?              | Yes, before any retry
~~~

The lab passes when requests can move freely across instances while preserving the exact contract and permissions. Switching transports or modes must never alter business truth or allow bypassing authorization controls.

## 16. Principles to Remember

1. **A stateless MCP Server** keeps no long-lived per-instance MCP sessions; tools can still read/write business state via proper storage systems.
2. **Initialize and capability negotiation still matter.** Do not skip initialization simply because there is no session ID.
3. **Streamable HTTP may return JSON or SSE for a request**, yet an SSE response does not automatically grant subscriptions, GET SSE, or event replay.
4. **tools/list, tools/call, resources/read, and prompts/get** typically suit per-request handling; exact support still depends on SDK, handlers, and permissions.
5. **resources.subscribe, listChanged notifications, server → client sampling/elicitation/roots, and SSE resume** must be checked carefully; many simple stateless implementations lack them.
6. **Advertise only capabilities and subfeatures backed by real handlers**; the host must invoke only permitted features with compatible transport paths.
7. **Every HTTP request needs authentication and authorization**, especially without MCP sessions.
8. **Scale-out is safe only when contracts are uniform and independent of instance RAM**; backends, auth, timeouts, and observability still require careful design.
9. **Stateless does not guarantee exactly-once**: side-effecting tools need transactions, auditing, and idempotency when retried.
10. **Test response headers, capability JSON, multi-instance requests, and negative cases** before putting the server into production.

When applied properly, stateless mode lets a **SPRING_AI_MCP** HTTP Server deliver the tools, resources, and prompts ChatClient needs via a unified contract while avoiding promising proactive or long-lived features that the transport/runtime does not actually implement.
