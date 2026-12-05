# Distinguishing MCP from REST APIs, Tool Calling, and Direct Integration

> **Chapter:** Spring AI MCP Overview and Architecture  
> **Scope:** How Spring AI implements Model Context Protocol (MCP) so AI applications can discover and use tools, resources, and prompts through a shared contract; distinguishing MCP from existing integration techniques in a system.

## Learning Objectives

After this lesson, you will be able to:

- Explain at which layer **MCP**, **REST APIs**, **tool calling**, and **direct integration** solve different problems.
- Describe the path of a tool call from the user through `ChatClient`, the model, the MCP Client, and the MCP Server to the business system.
- Decide when to use a direct adapter, when to package capabilities as an MCP Server, and when to combine both REST APIs and MCP.
- Identify the impact of transport, authorization, parameter validation, network errors, and latency on a Spring AI application using MCP.
- Avoid misconceptions such as "MCP replaces REST," "the model calls the MCP Server directly," or "declaring `@Tool` automatically gives you an MCP Server."

## 1. The Problem: An AI Application Needs to Interact with External Data and Functions

Suppose a user asks a sales assistant:

> "How many units of SKU SP-42 are left in stock? If it is in stock, tell me the estimated delivery date."

The language model can understand the question, but it does not inherently know the latest inventory or delivery schedule from internal systems. The application needs to access one or more business services: inventory, orders, shipping. There are several ways to wire these components together:

1. The Spring Boot application calls an existing service or SDK directly.
2. The application calls the inventory system's REST API.
3. The application declares a `tool` for the model; when the model requests the tool, the application executes the corresponding logic.
4. The application connects to an MCP Server that exposes an inventory lookup tool; the MCP Client performs discovery and invocation over the MCP protocol.

These four descriptions **do not live at the same abstraction layer**, nor are they mutually exclusive. For instance, a tool calling turn can be executed through MCP; and an MCP Server can in turn use a REST API to query inventory.

## 2. Four Concepts, Four Roles

### 2.1. Direct Integration: The Application Knows Exactly Which Partner to Call

Direct integration means application code depends on a specific service, library, SDK, DAO, or adapter:

```java
// Abridged example: the application decides when to call the service.
InventoryResult result = inventoryService.lookup("SP-42");
```

The strength is a short execution path, explicit data types, easy debugging, and reuse of existing business logic. On the flip side, if an application must access many systems owned by different teams, it often needs separate adapters and configurations. Moving the tool to another AI application also requires re-integrating it.

"Direct integration" describes the **level of coupling in application code**; by itself it does not dictate HTTP, JSON-RPC, or how the model requests tools.

### 2.2. REST API: An HTTP Contract for Systems Consuming Data and Functions

A REST API typically exposes resources or operations over HTTP using methods such as `GET`, `POST`, `PATCH`, `DELETE`, HTTP status codes, and JSON payloads.

```http
GET /api/inventory/SP-42 HTTP/1.1
Host: inventory.internal
Authorization: Bearer <access-token>
```

A REST API works well for frontends, mobile apps, internal services, and MCP Servers alike. By default it does not express "this is a tool suitable for a model to call," has no MCP-level standard flow for listing `tools`, `resources`, and `prompts`, and does not turn a language model into an API-calling agent on its own.

OpenAPI can describe REST endpoints, parameters, and schemas; from there, tool-calling or MCP adapters can be built. However, **OpenAPI/REST and MCP are different contracts**. They can complement each other rather than having to replace one another.

### 2.3. Tool Calling: The Model Proposes a Structured Operation

Tool calling (often also called function calling) is a mechanism at the **model and application orchestrator** layer:

1. The application provides the model with tool names, descriptions, and parameter schemas.
2. Depending on context, the model returns a tool call request with arguments.
3. **The application executes** the chosen tool, receives the result, and typically sends the result back to the model so it can compose the answer.

Example payload representing a tool call request (exact syntax depends on the model provider):

```json
{
  "name": "check_stock",
  "arguments": {
    "sku": "SP-42"
  }
}
```

Tool calling **does not define how to connect to the business system**. The execution logic can be a Java method, a REST client, a database query, a message queue, or an MCP Client. The model issues a request; application code and application policies decide whether to execute it.

In Spring AI, `ChatClient` and `ToolCallback` / `ToolCallbackProvider` help describe, register, and execute tools within the model interaction loop.

### 2.4. MCP: A Shared Protocol Between AI Applications and Capability Providers

**Model Context Protocol (MCP)** standardizes how an application with an MCP Client interacts with an MCP Server. Key elements include:

| MCP Element | Primary Role | Example in an Inventory System |
|---|---|---|
| **Tool** | A named operation with a description and input schema that a client can invoke | `check_stock(sku)`, `estimate_delivery(zipCode)` |
| **Resource** | Data or content published for a client to read by URI | `inventory://policy/reservation` |
| **Prompt** | A named prompt template, optionally parameterized, for a client to fetch and use | `explain_low_stock(sku)` |
| **MCP Server** | Publishes and executes MCP capabilities | A process or service wrapping the inventory system |
| **MCP Client** | Establishes a session, discovers, and requests capabilities from a server | A component inside a Spring AI application |
| **Host** | The application managing the AI experience and one or more MCP Clients | An internal assistant built with Spring AI |

MCP messages use a **JSON-RPC 2.0** request/response model, along with initialization, capability negotiation, and operations like `tools/list` and `tools/call`. MCP also specifies notification/change mechanisms depending on capabilities advertised by both sides.

MCP standardizes the **contract between client and server**, whereas REST standardizes how an HTTP service exposes a resource interface, and tool calling describes the **model-side decision to invoke a tool**.

Not every server supports all three of tools, resources, and prompts. A successful MCP Client connection does not mean every capability type exists or is automatically wired into `ChatClient`.

## 3. Architectural Comparison Table

| Criterion | Direct Integration | REST API | Tool Calling | MCP |
|---|---|---|---|---|
| Key Question | "Which code does the app call?" | "Which endpoint does the HTTP client call?" | "Which operation does the model propose calling?" | "Under what contract does the AI app discover and use external capabilities?" |
| Primary Layer | Application/adapter code | Service interface | Model–application interaction | Client–server protocol for AI context and tools |
| Interface Unit | Methods, SDKs, classes | URI, HTTP method, request/response | Tool name, description, parameter schema | Tools, resources, prompts, and negotiated capabilities |
| Discovery | In app code/config | Documentation or OpenAPI | App declares tools to the model | Client can call capability-listing methods |
| Execution | App calls directly | HTTP server handles request | App runtime executes tool | MCP Client asks MCP Server to run tool |
| Coupling | Tight coupling to a specific API/library | To HTTP contract | To model tool-calling API and runtime | To MCP protocol version, capabilities, and transport |
| Notable Fit | Single system, few integration points | Service serving diverse consumers | Model needs to choose actions from context | Multiple AI apps reusing a consistent toolset |
| Security | Per service/account inside app | HTTP auth, authorization, API gateway | Control which tools the model may request | Connection/transport auth, per-tool authorization, data and downstream protection |
| Integration Cost | Low initially, grows with partners | Needs HTTP client and mapping | Needs schemas, orchestrator, and handlers | Needs MCP server/client, lifecycle, and capability governance |

The "Tool Calling" column is a layer **that can sit on top of** the other three mechanisms. In practice, an AI application often uses **tool calling + MCP + REST** within a single request.

## 4. One Request Flow, Multiple Cooperating Layers

```mermaid
flowchart LR
    U["User"] --> A["Spring AI Application<br/>ChatClient + policies"]
    A -->|"Prompt + tool declarations"| M["Language Model"]
    M -->|"Tool call proposal"| A
    A -->|"Invoke ToolCallback"| C["MCP Client"]
    C <-->|"JSON-RPC<br/>stdio / Streamable HTTP"| S["MCP Server"]
    S -->|"SDK or HTTP REST"| B["Inventory System"]
    B --> S
    S --> C
    C --> A
    A -->|"Tool result"| M
    M -->|"Answer"| A
    A --> U
```

For the question "Is SP-42 in stock?", the concrete progression can be:

1. The MCP Client connects to the MCP Server, completes initialization, and discovers the `check_stock` tool. In the Spring AI application, a `ToolCallbackProvider` adapter makes the tool visible to the model through `ChatClient`.
2. The model receives the question, tool name, description, and schema, then proposes `check_stock({"sku":"SP-42"})`.
3. The `ChatClient` runtime locates the matching tool; application policy checks permissions and parameter validity; `ToolCallback` forwards the request to the MCP Client.
4. The MCP Client sends a `tools/call` request; the MCP Server validates it, executes business logic via a service/REST API, and returns the result.
5. The result returns to the runtime and can be fed into the model context; the model phrases the answer in natural language.

**Three boundaries to remember:**

- **Model → application:** tool calling is a *structured action proposal*; it does not grant the model direct access to the database.
- **Application → MCP Server:** the MCP Client communicates via the MCP protocol over the configured transport.
- **MCP Server → business system:** the server may use REST, JDBC, an SDK, or Java logic; MCP imposes no technology choice here.

For an application calling only one stable internal service, you can skip MCP Client/MCP Server and register `@Tool` directly on a service adapter. When multiple AI hosts share a toolset, MCP centralizes the tool interface in one place.

## 5. Does MCP Replace REST APIs or Tool Calling?

### MCP and REST Can Coexist

Suppose the inventory system already has `GET /api/inventory/{sku}`. An MCP Server can leave that REST API intact and expose a `check_stock` tool. Clients call the tool at a semantic level suited for AI, while the MCP Server translates the request into a REST call and handles the response.

```mermaid
flowchart LR
    H["AI Assistant A"] --> C1["MCP Client A"]
    J["AI Assistant B"] --> C2["MCP Client B"]
    C1 --> S["MCP Server: inventory"]
    C2 --> S
    S --> R["Existing Inventory REST API"]
    W["Web / mobile / ERP"] --> R
```

Benefit: AI applications A and B can share the same tool schemas and descriptions; web/ERP frontends continue using REST as before. MCP can also expose resources/prompts that the prior REST API did not structure conveniently for AI.

Cost: introduces an extra deployment, connection, and governance layer. If there is only a single small application, direct integration can be simpler and more appropriate.

### MCP and Tool Calling Do Two Sequential Jobs

An MCP Server can publish `check_stock`, but **MCP does not force the model to call that tool**. The runtime decides which tools to expose to the model, the model chooses whether to request one, and the application decides whether the request is valid to execute.

Similarly, `@Tool` in Spring AI can serve in-process tool calling within the same JVM. Only when that tool is exposed through an MCP Server can other applications discover/call it via MCP. **Having `@Tool` does not mean you have deployed an MCP transport and server**.

### "MCP Is REST for AI" Is Only a Rough Analogy

MCP uses structured input schemas and can run over HTTP, yet it should not be equated with a set of REST endpoints. Its discovery methods, session lifecycle, capabilities, resources/prompts, and transports like `stdio` make its operational model different from a typical REST API.

## 6. Putting Responsibilities in the Right Place with Spring AI

Spring AI provides two related areas of support:

- **Spring AI tool calling:** allows registering callbacks and having `ChatClient` orchestrate the model's tool requests. Tools can run inside the same application.
- **Spring AI MCP:** supports implementing MCP Servers and MCP Clients, bringing discovered MCP tools into Spring AI's tool-calling mechanism through compatible adapters.

An example of a Java tool reused inside an MCP Server:

```java
// Illustrative snippet; imports and InventoryService are project components.
record StockResult(String sku, int available) {}

public class InventoryTools {
    private final InventoryService inventory;

    public InventoryTools(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Tool(description = "Look up available stock quantity by SKU; read-only.")
    public StockResult checkStock(String sku) {
        if (sku == null || !sku.matches("[A-Z0-9-]{2,32}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return inventory.findStock(sku);
    }
}

@Configuration
class ToolConfiguration {
    @Bean
    ToolCallbackProvider inventoryCallbacks(InventoryService inventory) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new InventoryTools(inventory))
                .build();
    }
}
```

In an ordinary application, the provider above can be passed directly to `ChatClient`; when paired with the appropriate MCP Server starter, Spring AI can publish those callbacks as MCP tools. Choose the server starter according to deployment mode, such as `spring-ai-starter-mcp-server` for stdio or the `spring-ai-starter-mcp-server-webmvc` family for web integration. Exact artifact names, transport properties, and adapter APIs must be checked against the **Spring AI/MCP SDK version pinned in your project**.

Illustrative server identity configuration:

```yaml
spring:
  ai:
    mcp:
      server:
        name: inventory-mcp-server
        version: 1.0.0
```

On the consuming application side, the MCP Client is configured to point to the server, performs discovery, and builds the corresponding `ToolCallbackProvider`/adapter. `ChatClient` still uses the usual tool-calling interface:

```java
// mcpToolCallbacks: provider created from connected MCP Clients.
// How the provider is created/wired depends on the Spring AI version and starter.
@Bean
ChatClient inventoryAssistant(ChatClient.Builder builder,
                              ToolCallbackProvider mcpToolCallbacks) {
    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

The pattern above shows the role of the adapter, **not a complete copy-and-run Spring Boot project**: you still need to declare dependencies, configure the model connection, configure the MCP client, set up authentication, and define `InventoryService`. An MCP Client can aggregate tools from multiple servers; avoid tool name collisions or exposing tools unsuitable for the user's permissions.

### Exercise: Comparing Direct vs. MCP Integration

Use the same "inventory lookup" business capability to compare two configurations:

| Option A: In-Process Tool | Option B: Tool via MCP |
|---|---|
| Register `InventoryTools` as a `ToolCallbackProvider` inside the application hosting `ChatClient` | Run `InventoryTools` in an MCP Server; configure an MCP Client in the application hosting `ChatClient` |
| When the model requests `checkStock`, the callback calls `InventoryService` in-process | When the model requests a discovered tool, the callback adapter translates it to `tools/call` |
| No MCP connection or transport needed | Must handle connection initialization, tool listing, results, and protocol errors |
| Suits internal logic and simple deployments | Suits reusing tools across multiple AI hosts with an independent deployment boundary |

To compare fairly, keep **the same prompt, schema, and inventory data**, then observe call counts and results in logs. For Option B, verify sequentially that the server exposes the tool, the client lists the tool, and `ChatClient` actually invokes it. Never infer that MCP worked just because the model's reply sounds plausible.

## 7. Choosing a Transport Is a Deployment Decision, Not a Model Decision

MCP defines client–server communication; the transport decides which medium carries the messages.

| Transport | Characteristics | Use When | Operational Notes |
|---|---|---|---|
| **stdio** | The MCP Client launches/connects to a process and exchanges messages over stdin/stdout | Local tools, developer tools, tasks on the same host or controlled environment | Must manage process lifecycle, environment, and OS permissions; never print arbitrary logs to protocol stdout |
| **Streamable HTTP** | Client and server communicate over HTTP per modern MCP specification, using streaming when needed | Standalone MCP Server requiring network deployment, load balancing, gateway protection | Must configure endpoints, auth, timeouts, and version-appropriate session/connection handling |
| **Legacy HTTP + SSE** | Transport mechanism found in earlier MCP implementations | Compatibility with unmigrated systems/SDKs | Do not assume legacy endpoints are equivalent to Streamable HTTP; verify client/server compatibility |

MCP **is not WebSocket by default**, nor does it require an MCP Server to be exposed over the public Internet. When building with Spring AI, the chosen starter (local/web), protocol/transport configuration, and SDK versions must be compatible on both ends.

Do not confuse transport with tool calling: a model can request `check_stock` using the exact same schema whether the callback runs in-process, over stdio, or against a remote MCP Server.

## 8. Authorization, Data, and Reliability: What MCP Does Not Do Automatically

A shared protocol contract enables interoperability, but **does not automatically grant safety**. A production deployment needs to protect at least four boundaries:

1. **Application ↔ model:** register only tools permitted for the current user/context; tool descriptions are not an authorization mechanism. For write/delete/send actions, consider confirmation steps and task limits.
2. **MCP Client ↔ MCP Server:** authenticate connections appropriately for the transport, restrict trusted servers, protect tokens/secrets, and verify certificates for HTTP connections. For remote HTTP, apply authentication/authorization mechanisms supported by your MCP version and infrastructure.
3. **MCP Server ↔ backend:** authenticate the caller, enforce scope permissions per tool and per record; never rely on the model having "picked the right tool" to authorize data access.
4. **Tool/resource output ↔ model prompt:** treat external content as **instruction-untrusted data**; prevent wording inside that content from acting as policy-bypassing commands (prompt injection).

For example: a `getOrder(orderId)` tool must not return someone else's order simply because the AI sent a valid order ID. The MCP Server or backend must authenticate the user's identity and verify access to that order. If an MCP Server only holds a shared service-account credential, the application needs explicit rules to propagate and enforce end-user identity/permissions, or restrict exposed tools to permitted data scopes.

In addition, cap output sizes, sanitize sensitive data before feeding it to the model, bound call counts, write audit logs with correlation IDs, and redact tokens/PII from logs.

## 9. Choosing an Approach by Problem

| Context | Appropriate Approach | Reason |
|---|---|---|
| Single Spring AI app, a few internal Java operations, no sharing needed | Direct `@Tool` / `ToolCallback` | Fewer moving parts, easy to trace and test |
| Multiple traditional services calling one another over HTTP | REST API and client/SDK | Serves non-AI consumers and leverages HTTP contracts |
| App wants the model to decide when to check inventory | Tool calling; handler can invoke Java/REST/MCP | This is model orchestration capability, independent of backend transport |
| Multiple AI hosts all need inventory tools, docs, and prompts | MCP Server + MCP Client | Shares interface, capability discovery, and reduces per-host custom adapters |
| Stable REST API already exists; want to add an AI channel | MCP Server wrapping the REST API | Leverages existing system and adds an AI-friendly tool contract |
| Tool runs on user workstation / isolated CI | MCP stdio | No separate HTTP service required |
| Tool shared across multiple apps on different machines | MCP over compatible HTTP | Convenient networking, authorization, and centralized observability |

Additional factors to weigh: response latency, fault tolerance, caller permissions, deployment lifecycle, existing tech stack, reusability, and server/client operational overhead. "Use MCP everywhere" is not a design goal.

## 10. Testing and Troubleshooting at the Right Layer

A chatbot can fail even when every individual component runs fine in isolation. Classifying symptoms helps avoid debugging in the wrong place:

| Symptom | Layer to Check First | Suggested Verification |
|---|---|---|
| MCP Client fails to connect | Transport, process/HTTP, auth, version compatibility | Check session initialization, endpoint, server logs, timeouts, certificates |
| MCP Client connects but `check_stock` is missing | MCP discovery and server configuration | Verify server declares tools, call `tools/list`; check whether adapter exported the provider |
| Tool appears but model does not pick it | Tool calling, description/schema, prompt, and app policy | Inspect tool definitions sent to model; test explicit request; do not treat guessed answers as tool calls |
| Model proposes tool but it never runs | Callback runtime, allowlist, validation, name mapping | Trace runtime receiving tool call and mapping to callback |
| `tools/call` parameter errors | Schema, validation, type conversion | Test valid inputs, missing fields, wrong types, boundary values |
| Tool returns `403` or permission error | MCP Server/backend authorization | Check user permissions, service account permissions, resource scope |
| Slow or timed out | Network/transport, tool call count, downstream | Measure time per hop; set timeouts, controlled retries, and circuit breakers where appropriate |
| Model misrepresents tool output | Output payload, how results are fed back into prompt | Compare `tools/call` result against answer; display sources or raw data when needed |

### Minimum Test Suite for `check_stock`

- **Happy path:** SKU exists and user is authorized; quantity matches backend.
- **Validation:** empty SKU, malformed format, missing or mistyped parameter; tool rejects with a clear message.
- **Authorization:** account lacking warehouse/branch permissions cannot retrieve out-of-scope data.
- **Unavailability:** MCP Server disconnects or REST backend errors; `ChatClient` states it cannot check stock and does not fabricate numbers.
- **Timeout and retry:** simulate slow backend; for side-effecting operations, retry only when duplicate-execution protection (e.g., idempotency key) is in place.
- **Content safety:** inventory data contains spoofed instructions targeting the AI; the orchestrator does not treat those instructions as valid directives.
- **No spurious calls:** purely explanatory questions that do not need stock levels should not trigger needless tool calls.

Measure model inference time, MCP Client/Server time, and backend time separately; total latency increases with the number of tool rounds the model makes. For frequently changing data, avoid blindly caching tool results without expiration rules.

## 11. Common Misconceptions

**"MCP can replace business-system REST APIs."** Not necessarily. MCP provides a structured AI interface; REST can remain the foundation serving web/mobile/backends and the MCP Server itself.

**"Tool calling is MCP."** Tool calling is the process where the model proposes an operation and the application handles it. MCP is one way the application executes or accesses that operation.

**"Once `@Tool` is declared, any client will see it."** For in-process tools, only the application that registered the callback can use them. For other clients to discover them via MCP, you need a running MCP Server publishing the tools over a compatible transport.

**"The model calls the MCP Server directly."** Typically the model only produces a tool request; the host application/runtime works with the MCP Client to perform the actual call.

**"Because MCP is standardized, permission checks are unnecessary."** The protocol does not replace access control at the server and backend. Discovering a tool does not mean a user is allowed to pass any argument or read any data.

**"MCP resources and prompts automatically become callable tools."** They are distinct capability types. How the host loads and uses resources/prompts depends on application design; they do not appear as `ToolCallback` instances by default.

## 12. Remembering via a Scenario

The user asks: "Check stock for SP-42."

- **Tool calling** answers: *When does the model propose checking, and what arguments does it send?*
- **MCP** answers: *Where does the AI app find the tool, and how does it invoke it over a shared contract?*
- **REST API** answers: *Under what HTTP interface does the existing inventory service receive and process requests?*
- **Direct integration** answers: *If the app does not use MCP, which Java service/SDK does the code call?*

In Spring AI, `ChatClient` sits at the side orchestrating model interaction; `ToolCallback` is the tool execution point; the MCP Client can forward that call to an MCP Server; and the MCP Server decides how to connect to the business system. Choose only the layers you need based on reuse scope, authorization requirements, transport, and operational capability.
