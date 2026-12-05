# Server Discovery and Capability Negotiation by Protocol Version

## 1. The Problem: Connected Does Not Mean Usable

In the **Spring AI MCP** (Model Context Protocol) architecture, an AI application can access **tools**, **resources**, and **prompts** from multiple MCP Servers through a unified protocol contract. However, the Host must not assume that every Server supports the same set of methods, transports, or protocol versions.

For example, a customer support chatbot may need to look up orders from one MCP Server and read support documentation from another Server. Both connect successfully, yet the orders Server might expose only `tools`, while the documentation Server exposes `resources` and `prompts`. The two Servers might even implement different MCP versions. If the Host calls `resources/read` simply because the connection succeeded, the request may fail immediately at the protocol layer.

This lesson in the **Protocol Contract and Version Compatibility** section focuses on four questions:

1. How does the Host find, configure, and establish a connection to an MCP Server?
2. How do the MCP Client and Server select the protocol version for a session?
3. What `capabilities` exist, and how do you determine exactly which methods are supported?
4. How does Spring AI turn that discovery information into tools for `ChatClient`, while handling incompatible versions or features?

**Guiding principle:** you must verify the **agreed protocol version**, **declared capabilities**, and **caller permissions** before using a feature. These three pieces of information mean different things and cannot substitute for one another.

## 2. Two Layers of "Server Discovery" to Distinguish

The word "discovery" in an MCP system can refer to two activities:

| Discovery Layer | Question | Example | Who Is Responsible? |
| --- | --- | --- | --- |
| **Endpoint discovery (server discovery)** | Which Servers exist, where do they run, and which transport do they use? | Configuring the command to launch a local Server via `stdio`; configuring the URL of a remote Server via Streamable HTTP. | Host or administrative integration system. |
| **Capability discovery** | Once connected, what does the Server support? | `initialize` returns `capabilities.tools`; Client calls `tools/list` to fetch the tool list. | MCP Client and MCP Server. |

MCP standardizes **message exchange within a session**; one should not assume that every MCP implementation inherently has a mechanism to discover all Servers on the network. The Server list source can be application configuration, admin-approved selections, an internal registry, or a user-defined list. That source only helps **select the endpoint**; it does not replace the `initialize` step and actual capability discovery.

The following diagram shows the flow from configuration to tool usage:

```mermaid
flowchart TD
    A[Host selects Server config] --> B{Transport?}
    B -->|stdio| C[Start local process]
    B -->|Streamable HTTP| D[Connect to remote endpoint]
    C --> E[MCP Client sends initialize]
    D --> E
    E --> F[MCP Server returns protocolVersion and capabilities]
    F --> G{Is response version supported by Client?}
    G -->|No| X[Stop session / report compatibility error]
    G -->|Yes| H[Client sends notifications/initialized]
    H --> I[List supported tools, resources, prompts]
    I --> J[Host registers allowed capabilities]
    J --> K[ChatClient / application invokes appropriate capabilities]
```

Connecting to a Server does not mean automatically trusting every piece of content or action the Server advertises. The Host must still enforce policies for Server selection, tool selection, and data governance.

## 3. Initialization Lifecycle and Version Negotiation

### 3.1. `initialize` Is the First Contract

After establishing the transport, the MCP Client sends an `initialize` JSON-RPC request. Key fields include:

- `protocolVersion`: the MCP version the Client proposes to use;
- `capabilities`: capabilities that the **Client side** offers to the Server;
- `clientInfo`: name and version of the Client software, used to identify the implementation.

Illustrative example using **version `2025-06-18`**; this is a concrete version value used for illustration, not a claim that it is always the latest MCP version:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "spring-ai-orders-host",
      "version": "1.0.0"
    }
  }
}
```

The Server returns an `initialize` response containing the **selected protocol version**, **Server capabilities**, and **serverInfo**:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      },
      "resources": {
        "subscribe": true,
        "listChanged": true
      },
      "prompts": {
        "listChanged": false
      }
    },
    "serverInfo": {
      "name": "orders-mcp-server",
      "version": "2.3.0"
    }
  }
}
```

After receiving a valid response and confirming the version is usable, the Client sends the initialization-complete notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Only at this point is the MCP session ready for normal operations, such as `tools/list` and `tools/call` if the Server advertised the `tools` capability.

### 3.2. What Is Actually "Negotiated"?

MCP uses the `protocolVersion` field to arrive at the session's protocol version:

1. The Client sends the protocol version it supports and proposes.
2. If the Server supports that version, the Server can reply with the same version.
3. If the Server does not support the proposed version, the Server can reply with a version that the Server supports.
4. **The Client must inspect** the version returned by the Server. If the Client does not support it, it must terminate the connection per the protocol contract; do not continue communicating as if compatible.

Example: the Client supports only `2025-06-18`, but the Server selects `2025-03-26`. If the Client does not genuinely have the ability to handle `2025-03-26`, the application must report a compatibility error. Do not label it "negotiated successfully" just because the Server sent a response.

A Client supporting multiple versions can accept a returned version within the set it actually implements. To retry after a compatibility error, initiate a valid connection/session according to the rules of a supported version and transport; **do not silently switch versions on an active session**.

### 3.3. Three Kinds of Versions That Are Easily Confused

| Field / Version | What Does It Mean? | Impact on Compatibility Checks |
| --- | --- | --- |
| `protocolVersion` | The MCP contract version for the communication session. | Determines the corresponding message rules, methods, and features. |
| `clientInfo.version` / `serverInfo.version` | Software version of the Client and Server. | Used for identification and diagnostics; do not use in place of `protocolVersion`. |
| **Spring AI**, MCP SDK, and starter version | Library versions running inside the Java application. | Determines the protocol versions, transports, capabilities, and APIs the application can implement. |

For instance, a Server reporting `serverInfo.version: "2.3.0"` **does not mean** it uses "MCP 2.3.0". When investigating incidents, record all three layers of information separately.

## 4. Capabilities: A Declaration of Support, Not a List of Objects

`capabilities` appears in **both the request and response** of `initialize`. Each side advertises the capabilities it offers to the peer; not every capability type appears on both sides.

### 4.1. Common Server Capabilities

| Server Capability | Primary Function | Example Methods or Notifications |
| --- | --- | --- |
| `tools` | Exposes callable tools. | `tools/list`, `tools/call`, `notifications/tools/list_changed`. |
| `resources` | Provides URI-addressed resources, optionally supporting subscribe. | `resources/list`, `resources/templates/list`, `resources/read`, `resources/subscribe`, update notifications. |
| `prompts` | Provides parameterizable prompt templates. | `prompts/list`, `prompts/get`, `notifications/prompts/list_changed`. |
| `logging` | Provides a log notification stream via the MCP mechanism when supported. | `logging/setLevel` and version-appropriate log notifications. |
| Extensions / experimental features | Provides functionality defined by specific implementations and versions. | Use only when both sides support the exact relevant contract. |

For `tools`, `resources`, and `prompts`, the `listChanged` field indicates whether the Server can emit the corresponding **list-changed notification**. Specifically, `resources.subscribe` represents the ability to subscribe to changes of an individual resource, which is different from tracking changes to the **list** of resources.

A Server declaring `"tools": {}` can still support tools: an empty object means no extra sub-options are enabled, **not** an empty list of tools. You must call `tools/list` to see the concrete tools.

### 4.2. Common Client Capabilities

| Client Capability | Meaning | Notes |
| --- | --- | --- |
| `roots` | Lets the Server know the root scopes exposed by the Client, such as shared working directories. | Does not inherently grant the Server access to all Host files. |
| `sampling` | In versions that support it, the Server can ask the Client to assist with a model generation turn. | The Host must control the model, permissions, and request-handling policy. |
| `elicitation` | In versions that support it, the Server can ask the Client to gather additional input from the user. | Must verify the exact version and interaction handling. |
| Extension features | Additional capabilities declared by the Client. | Do not assume compatibility across two implementations. |

**Capability is not access permission:** a Server having `tools` does not mean every user can invoke every tool. Authentication, object-level authorization, action approval policies, and rate limits must be enforced independently.

### 4.3. Version Determines How Capabilities Are Interpreted

The presence of a JSON key is not enough to conclude both sides share the same understanding. As the protocol evolves, a capability may be added, change shape, or apply only to certain versions.

Instead of writing logic like "if key `sampling` is present, all sampling features can always be called", determine:

`Usable feature = protocol version supported by both sides + appropriate capability declared + implementation actually supports it + policy permits`.

Cross-reference the specification for the **exact negotiated protocol version**, along with the documentation of the Spring AI / MCP SDK library in use. Do not extrapolate that a feature from a newer version will behave equivalently on an older Server.

## 5. Discovering Lists After Initialization

After `notifications/initialized`, the Client can begin calling listing methods matching the declared capabilities.

### 5.1. Discovering Tools and Schemas

Tool listing request:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Abbreviated example response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Look up order status within caller's authorized scope",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Order ID"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

The Client uses `name`, `description`, and `inputSchema` to represent the tool to the Host. With Spring AI, MCP tools can be wrapped into a **ToolCallback** so `ChatClient` can supply them to the model during the tool-calling loop.

The tool list is **protocol-level public metadata**; the Server must still enforce authorization when receiving an execution request:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "orders.lookup",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

A valid JSON Schema does not prove the user is authorized to view `DH-2048`. The Server and business layer must check identity, scope, and permissions on each individual order.

### 5.2. Discovering Resources and Prompts

If the Server advertises `resources`, the Client can call `resources/list` to fetch concrete resources, use `resources/templates/list` for parameterized URI templates if supported, and then call `resources/read` for permitted URIs.

If the Server advertises `prompts`, the Client can call `prompts/list` and then `prompts/get` with the appropriate arguments to retrieve prompt content.

Example roles in a chatbot:

| Step | Content | Application Role |
| --- | --- | --- |
| `tools/list` | List of lookup and ticket-creation tools. | Host selects which tools are exposed to the model. |
| `resources/list` | List of policy document and guide URIs. | Host selects resources to inject into context after checking permissions. |
| `prompts/list` | Templates for summarizing orders or drafting replies. | Host selects templates suited to the conversation flow. |

Do not automatically stuff every resource or prompt into the context just because the Server advertises them: doing so can leak unintended data or inflate token costs.

### 5.3. Pagination and List Changes

A Server may have hundreds of tools or resources. Listing methods can paginate using a **cursor**. The Client needs to keep querying when the response contains `nextCursor`, while handling errors or enforcing reasonable bounds to avoid infinite loops.

Abbreviated listing response example:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Look up order",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": { "type": "string" }
          }
        }
      }
    ],
    "nextCursor": "page-2"
  }
}
```

The Client fetches the next page using the `cursor` parameter:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/list",
  "params": {
    "cursor": "page-2"
  }
}
```

When `"tools": {"listChanged": true}` is present, the Server can notify that the tool list has changed:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

This notification **is not** the new list itself: the Client needs to re-list and the Host needs to consider updating the corresponding `ToolCallback` set. Whether the Spring AI starter automatically syncs dynamic lists into an already-created `ChatClient` depends on the version and how the application integrates it. If the Server **does not** advertise `listChanged`, the Host should not rely on that notification; it can apply a refresh policy on re-initialization or at controlled points.

For resources and prompts, similar logic applies to `notifications/resources/list_changed` and `notifications/prompts/list_changed` when those features are supported.

## 6. How Does Spring AI Use the Discovery Steps?

In a system using Spring AI MCP, there are typically two distinct layers:

- **MCP Client** (managed by the MCP SDK/starter) connects to the Server, executes `initialize`, discovers metadata, and sends MCP requests.
- **Spring AI `ChatClient`** interacts with the model. The `ToolCallback` bridge enables the model to use tools obtained from the MCP Server.

An **illustrative** configuration for a local MCP Server running via `stdio` in the Host application might look like this:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

This configuration expresses the idea of **selecting an allowed MCP Server to connect to and letting the client starter initialize the session**. Starter names, properties, client initialization, transport support, and dynamic list handling depend on the actual Spring AI version. When deploying, consult the documentation for your exact release, verify the JAR file exists, and ensure the Server actually speaks MCP over `stdio`. The Server program must not print arbitrary logs to stdout because that is the protocol data channel.

A Java snippet on the Host side showing how provided `ToolCallback` instances are wired into `ChatClient`:

```java
// Illustrative example of Spring AI API supporting ToolCallbackProvider.
// Bean creation and provider selection depend on the starter version.
@Bean
ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks) {

    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

Here `ToolCallbackProvider` is the bridge to the tools discovered and mapped by the MCP Client. `ChatClient` itself does not directly send `initialize` or `tools/list` messages; that is the MCP Client layer's job. If the application has multiple `ToolCallbackProvider` beans, select the desired provider according to the application's bean configuration.

For remote transports, the Host typically configures a Streamable HTTP endpoint along with authentication, timeouts, and connection policies. Moving from `stdio` to HTTP does not remove the requirement for version negotiation and capability checks. MCP versions may specify additional headers or HTTP-layer session management; you must use the exact mechanism of the implemented version.

### 6.1. What If There Are Multiple Servers?

A Host can connect concurrently to an orders Server and a documentation Server:

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant O as MCP Client: Orders
    participant SO as Orders Server
    participant K as MCP Client: Knowledge
    participant SK as Knowledge Server
    H->>O: Open connection
    O->>SO: initialize
    SO-->>O: version + tools
    O-->>H: Discovered orders.lookup
    H->>K: Open connection
    K->>SK: initialize
    SK-->>K: version + resources, prompts
    K-->>H: Discovered resources and prompt templates
    H->>H: Select valid capabilities per Server
```

**Compatibility must be evaluated per Server connection/session.** There is no basis for taking the capabilities or `protocolVersion` of Server A and applying them to Server B. If Server B cannot connect, the application may continue using Server A by design; clearly report which functions are temporarily unavailable.

## 7. Compatibility Matrix: Deciding to Call or Reject

Suppose a Host has an MCP Client supporting `2025-06-18` and `2025-03-26`. The cases below are illustrative design scenarios, not a claim that every feature differs between those two versions:

| Post-Connection Scenario | What to Check | Appropriate Behavior |
| --- | --- | --- |
| Server selects a version within the Client's supported set | How that version's contract is interpreted. | Complete initialization and use only compatible features. |
| Server selects a version the Client does not support | Returned `protocolVersion`. | Disconnect or report a clear error; do not assume compatibility. |
| Valid version, Server does not advertise `tools` | `capabilities.tools` is absent. | Do not register or call tools by assumption. |
| Server advertises `tools: {}` | Tools capability exists, but the list is not yet known. | Call `tools/list`, handle pagination; do not assume specific tools exist yet. |
| Server has `tools`, no `resources` | That specific Server's capabilities. | Use tools when permitted; do not call `resources/read` assuming it exists. |
| Server advertises `listChanged: true` | Ability to receive list-changed notifications. | Listen for notifications and re-list when needed. |
| Server does not advertise `listChanged` | No guarantee of update notifications. | Have a refresh policy at appropriate intervals or events. |
| `tools/list` includes a tool name, but caller lacks permission | Server authentication and authorization. | Reject `tools/call` based on permissions without leaking data. |
| Tool name exists, but schema changed after refresh | New schema and compatibility with current callers. | Update callback mappings and validate inputs before calling. |

A Host validation rule can be expressed in pseudocode:

```text
connect(server)
init = initialize(clientSupportedVersion, clientCapabilities)

if init.protocolVersion not in versionsSupportedByClient:
    closeConnection()
    report("Unsupported MCP protocol version")
    stop

sendInitializedNotification()

if init.serverCapabilities supports tools:
    tools = collectEveryPage("tools/list")
    allowedTools = filterByHostPolicy(tools)
    registerToolCallbacks(allowedTools)

if init.serverCapabilities supports resources:
    resources = collectEveryPage("resources/list")
    exposeOnlyApprovedResources(resources)

if init.serverCapabilities supports prompts:
    prompts = collectEveryPage("prompts/list")
    exposeOnlyApprovedPrompts(prompts)
```

This is conceptual logic, **not directly runnable Java API code**. Beyond capability checks, a real application must handle errors, session lifecycle, timeouts, authentication, and metadata refresh.

## 8. Testing Discovery and Negotiation

To verify compatibility, use test MCP Servers capable of returning controlled responses. You do not need a fully functioning model to test the `initialize` and `tools/list` stages in isolation.

| Test Case | Input Data or Mocked Response | Expected Result |
| --- | --- | --- |
| Successful initialization | Server returns a supported `protocolVersion`. | Client sends `notifications/initialized` and performs capability-based discovery. |
| Unsupported version | Server selects a version outside the supported set. | Stop session, report received version and supported set; do not call tools. |
| Tools not advertised | `capabilities` lacks `tools`. | Host does not expose MCP tools from that Server to the model. |
| Empty tools | Has `capabilities.tools`, `tools/list` returns `tools: []`. | Valid connection, empty tool list; do not report a false error. |
| Paginated results | Page 1 has `nextCursor`, page 2 ends. | Collect full set of tools without omissions or infinite loops. |
| Tool list changes | Server advertises `listChanged`, then sends notification. | Client reloads the list; Host updates per the integration version's mechanism. |
| Invalid schema or wrong arguments | `tools/call` does not match schema. | Controlled rejection; do not execute an invalid action. |
| Insufficient business permissions | Caller requests an order outside their authorized scope. | Server blocks it; Host does not return another user's data. |
| Server error or disconnection | Timeout, HTTP error, or `stdio` process exits. | Host reports integration status rather than fabricating a successful result. |
| Legacy Server using different transport | Client configured only with an incompatible transport. | Report error at connection stage; adjust config/version per docs. |

When troubleshooting, observe at least: **Server connection name, transport, proposed `protocolVersion`, received `protocolVersion`, declared capabilities, method being called, error code, and error timestamp**. Credentials and sensitive data must be masked from logs.

Distinguish three common error groups:

- **Transport/initialization errors:** unable to start process/endpoint, timeout, or failed to complete handshake.
- **Contract errors:** unsupported version, undeclared method, incompatible schema, `method not found`.
- **Business/permission errors:** call reaches the right tool, but parameters are invalid, permissions are lacking, or the target service fails. For `tools/call`, tool execution errors may be represented inside a result with `isError: true`, rather than always as a JSON-RPC error.

Do not automatically retry write operations when you do not know whether they already executed. If a Server provides actions with side effects, the Host needs appropriate confirmation and idempotency policies.

## 9. Scenario Exercise

A Spring AI application connects to two MCP Servers. Server **Catalog** returns `protocolVersion: "2025-06-18"` and `capabilities: {"tools": {"listChanged": true}}`. Server **Docs** returns the same version with `capabilities: {"resources": {}, "prompts": {}}`. Both connect via Streamable HTTP.

Address each requirement in turn:

1. What must the Host do after both Servers return `initialize` successfully?
2. Can `resources/read` be called on Catalog just because Docs supports resources?
3. Is `"tools": {"listChanged": true}` enough to know Catalog has the tool `catalog.search`?
4. If Catalog emits `notifications/tools/list_changed`, what must the Host do next?
5. If Docs sends a version the Client does not support, should the Host continue using Catalog?
6. If `catalog.search` is in `tools/list`, are users automatically allowed to query all internal products?

**Solution hints:** (1) verify the supported version, send `notifications/initialized`, list the applicable objects; (2) no, capabilities belong to each individual Server; (3) no, `tools/list` must be called; (4) re-list and refresh callbacks/metadata according to policy; (5) it can continue using Catalog if the application designs connections independently and Catalog remains valid; (6) no, permissions must be checked at execution time.

## 10. Key Takeaways

A standard MCP discovery flow moves from **selecting Server and transport → connecting → `initialize` → checking `protocolVersion` → `notifications/initialized` → reading `capabilities` → listing tools/resources/prompts → applying Host policy → using capabilities**. In Spring AI, the MCP Client and SDK handle the protocol layer; the `ToolCallback` integration layer enables `ChatClient` to use tools. Safe and compatible design requires independently checking the **protocol version**, **each Server's capabilities**, **actual lists/schemas**, and **user permissions** — even when every component is collectively called "MCP".
