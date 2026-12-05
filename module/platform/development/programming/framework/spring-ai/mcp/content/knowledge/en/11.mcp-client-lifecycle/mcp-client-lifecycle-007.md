# Listing tools and calling tools/call with valid arguments

> **Chapter:** Building an MCP Client and Managing Its Lifecycle  
> **Module:** `SPRING_AI_MCP`  
> **Context:** Spring AI integrates the Model Context Protocol (MCP) so AI applications can discover **tools**, **resources**, and **prompts** through a common contract. This lesson focuses on the specific responsibilities of an **MCP Client**: connecting to the right server, **listing tools**, understanding `inputSchema`, constructing valid `arguments`, executing `tools/call`, and handling responses/errors before passing results into `ChatClient`.

## Learning objectives

After this lesson, you will be able to:

1. Describe the MCP Client lifecycle from connecting/discovering capabilities to `tools/list`, `tools/call`, and closing resources when needed.
2. Read tool listings including `name`, `description`, `inputSchema`, `outputSchema`, and relevant metadata, including paginated responses.
3. Distinguish **JSON Schema metadata** from the actual **`arguments` values** sent when invoking a tool.
4. Construct an `arguments` object with the right types, required fields, and constraints—without fabricating IDs or coercing everything to strings.
5. Call `McpSyncClient` or `McpAsyncClient` in the MCP Java SDK and understand how it differs from the modern client API.
6. Handle `CallToolResult.content`, `structuredContent`, `isError`, JSON-RPC errors, HTTP/transport errors, and timeouts.
7. Expose MCP tools to `ChatClient` via `ToolCallbackProvider`, while verifying blocking boundaries, identity propagation, and permission-scoped catalogs.
8. Design integration tests and failure scenarios proving a tool was discovered, invoked with valid arguments, and returned trustworthy results.

## 1. The problem: from user question to a controlled tool call

A customer support assistant receives the question:

> "Where is order DH-42 in delivery right now?"

The model cannot know the live order status on its own. The application has an MCP Server exposing the `get_order_delivery_status` tool. The MCP Client must:

1. Connect to the MCP Server using the configured **transport/protocol revision**.
2. Check whether the server declares `tools`.
3. Call `tools/list` to learn the tool name, description, and input schema.
4. Select the right tool (or let the model propose it), then build arguments `{"orderId":"DH-42"}`.
5. Validate arguments and permissions before execution.
6. Call `tools/call`, distinguishing valid results from errors.
7. Supply verified data to the model/`ChatClient` or answer "unable to look up" if it fails.

```mermaid
flowchart TD
    U["User: Where is DH-42?"] --> H["Spring AI Host / ChatClient"]
    H --> C["MCP Client"]
    C --> D["Discovery: tools/list"]
    D --> V{"Matching tool and schema?"}
    V -->|"No"| N["Do not call; ask for clarification / report missing capability"]
    V -->|"Yes"| A["Build arguments from permitted data"]
    A --> G{"Valid JSON Schema and policy?"}
    G -->|"No"| N
    G -->|"Yes"| T["tools/call"]
    T --> R{"CallToolResult or error?"}
    R -->|"Success"| S["Validate, sanitize, pass result to host"]
    R -->|"Error"| E["Classify error; do not fabricate status"]
    S --> H
    E --> H
```

**Core principle:** `tools/list` states *which tools the server exposes and what parameter shape they accept*; `tools/call` says *execute this specific tool with these values*. Seeing a tool name in the catalog **does not mean** the current user has permission to invoke it, nor does it guarantee arguments emitted by the model are valid.

## 2. Layers along the path of a single call

```text
User / API request
    ↓
ChatClient / ChatModel / tool orchestrator
    ↓
Spring AI ToolCallbackProvider (adapter)
    ↓
MCP Client (sync or async; legacy or modern)
    ↓
MCP transport (stdio / Streamable HTTP / supported transport)
    ↓
MCP Server: receives JSON-RPC tools/list, tools/call
    ↓
Tool handler → Spring service → REST/DB
    ↓
CallToolResult → ChatClient → model → user
```

Distinguish clearly:

| Concept | Role |
|---|---|
| **`tools/list`** | Discovers available tools and metadata for selection/execution |
| **`tools/call`** | Requests execution of a specific tool by `name` and `arguments` |
| **`ToolCallbackProvider`** | Adapter in the Spring AI host exposing MCP tools to the runtime as callbacks |
| **`ChatClient`** | Orchestrates exchanges with the model; not the MCP Client |
| **MCP transport** | How JSON-RPC messages travel over processes/HTTP |
| **JSON Schema** | Constraints on argument shape, **not** business authorization |
| **MCP Server** | Enforces permissions, validation, business execution, and returns results |

An application can call `tools/call` directly from Java **without a language model**. Conversely, when using `ChatClient`, the model can propose a tool call, but the runtime and server remain the authorities deciding whether execution is permitted.

## 3. Client lifecycle: pick the revision before calling `tools/list`

The MCP Java SDK supports two protocol generations with **different APIs** that must not be mixed:

| Aspect | Legacy (2025-11-25 and earlier revisions) | Modern (2026-07-28) |
|---|---|---|
| Startup | Client `initialize()`, negotiates version/capabilities | Stateless, no `initialize()` handshake |
| Server discovery | `InitializeResult` / capabilities | `server/discover` |
| Tool listing | `listTools()`, optionally with cursor | `listTools().list()` or `tools().list()` |
| Tool invocation | `callTool(CallToolRequest)` | `tool(name).arguments(...).call()` |
| Java SDK package | `io.modelcontextprotocol.client` (legacy) | `io.modelcontextprotocol.modern.client` |
| Request metadata | Follows legacy lifecycle/transport | Requires `_meta` per modern revision |
| Session | Client maintains protocol session | Each request is independent, no protocol session |
| Pagination and caching | Cursor, list-change notifications per legacy | Cursor, `ttlMs`/`cacheScope`, listen/invalidation per modern |

`server.version` is the server product version, **not** the MCP protocol revision. `spring.ai.mcp.client.type=SYNC`/`ASYNC` is the execution API style, also not the protocol revision.

In the Spring AI MCP Client starter, HTTP connections can specify `protocol: MODERN` when using a supporting SDK/starter; omitting this property usually selects **legacy** per the corresponding starter documentation. `stdio` through the standard starter is typically legacy; using modern over another transport requires explicit SDK configuration.

**Rule:** Before copying `initialize()` or `client.tool(...).call()` code, verify the exact SDK package, the server's protocol revision, and the Spring AI BOM version. The sections below explain general semantics; Java snippets explicitly note the API generation.

## 4. `tools/list`: a discovery request, not business execution

In legacy MCP, the client sends a JSON-RPC request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

Example response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "get_order_delivery_status",
        "title": "Check Delivery",
        "description": "Read-only delivery status lookup for an order with orderId. Does not cancel or modify the order.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^DH-[0-9]{1,8}$",
              "description": "Exact order ID, e.g., DH-42."
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      },
      {
        "name": "search_orders",
        "description": "Search viewable orders by status and result limit.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "status": {
              "type": "string",
              "enum": ["PENDING", "PAID", "CANCELLED"]
            },
            "pageSize": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100,
              "default": 20
            }
          },
          "additionalProperties": false
        }
      }
    ]
  }
}
```

The snippet above is an **example of a complete legacy JSON-RPC response**. A server may advertise fewer, more, or zero tools; `tools` may be an empty array. `title` and several other metadata fields are optional. In modern MCP, `tools/list` responses add other fields/mechanisms such as `resultType` and cache hints; never reuse a legacy payload verbatim to craft a modern request.

### 4.1. What to read from metadata?

- `name`: **exact** name used to invoke the tool, case-sensitive and routed to the exposing server.
- `description`: guidance on when to use the tool, limits, side effects, and result meaning; metadata is untrusted if coming from an untrusted server.
- `inputSchema`: JSON Schema describing the `arguments` object; the single most important contract before building a request.
- `outputSchema` if present: describes the expected structured result, letting the client validate structured outputs against the schema.
- `annotations` if present: behavioral hints such as read-only, never enforceable security guarantees.
- `nextCursor` on the result if present: indicates the next page must be fetched.
- `icons`, `title` if present: for UI display, not execution prerequisites.

### 4.2. Tool names must route to the right server

Within a single MCP Server, tool names must be unique. However, two different servers may both expose `search_orders`. If the host merges lists, it must distinguish the **source connection**, such as prefixing tool names by server name or keeping a metadata mapping. Changing only a UI display label without updating routing can invoke the wrong server.

Newer versions of the Spring AI MCP Client starter support customizing prefixes/filters on tool callbacks. Inspect the actual callbacks `ChatClient` receives, especially when multiple connections are active.

## 5. Reading the entire list: cursors, caches, and updates

`tools/list` supports pagination. If `result.nextCursor` is non-empty, the client must send another request:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {
    "cursor": "opaque-cursor-from-previous-page"
  }
}
```

`cursor` is an **opaque token** returned by the server; never guess it or construct page numbers manually. When a server returns multiple pages:

- Combine tool lists in the expected order/application policy.
- Detect repeated cursors or excessive page counts to avoid infinite loops if a server misbehaves.
- Never treat the first page as the complete catalog if `nextCursor` is still present.
- For permission-scoped catalogs, never share user A's tool list with user B.

### 5.1. Legacy Java SDK: reading all pages

```java
// Illustrates legacy MCP Java SDK API.
// Assumes the client has already initialized or its lifecycle is managed by the starter.
List<McpSchema.Tool> allTools = new ArrayList<>();
String cursor = null;

do {
    McpSchema.ListToolsResult page = client.listTools(cursor);
    allTools.addAll(page.tools());
    cursor = page.nextCursor();
} while (cursor != null);

// Then locate the matching tool by name and inspect its schema.
```

In some legacy versions, `client.listTools()` fetches the first page or offers overloads; the example uses `listTools(cursor)` per modern legacy-SDK docs. When copying into a project, verify imports and method signatures against your locked BOM.

### 5.2. Modern Java SDK: full list

```java
// Modern MCP Java SDK 2026-07-28.
var result = modernClient.listTools().list();
var tools = result.tools(); // Already traverses pages per SDK.
```

Modern clients can cache tool lists according to `ttlMs` and `cacheScope`. There is a `skipCache()` API to refresh on demand, or stream listeners for catalog updates if supported by both server and client. Never serve stale cached entries after permissions or server lists change without checking cache policy.

### 5.3. Per-user catalogs and authorization info

This is a critical design detail in multi-user systems:

- A legacy Spring AI starter may create a **singleton client per connection**, with a single MCP session and one discovery pass at startup. The tool list may reflect the connection-time identity rather than each subsequent caller's identity.
- A modern client in the MCP Java SDK represents a single caller; the Spring AI starter supports `client-scope=PER_REQUEST`/`SHARED`/`CUSTOM` in versions supporting modern MCP. `PER_REQUEST` fits cases where tool catalogs differ per user.
- A callback provider may cache tool definitions; audit caching against identity and revision.
- Even when a tool appears in `tools/list`, **the server must still enforce authorization at `tools/call` time**, as permissions may change after discovery.

Never store bearer tokens in a mutable field on a singleton client/provider shared across users. Identity must flow through explicit, safe request/transport context mechanisms.

## 6. `inputSchema`: the contract for `arguments`

The most important step before sending `tools/call` is understanding **`inputSchema`**. Per MCP Tools, this is a JSON Schema object—not free-form prose for the model to guess formats from.

Example for a single-order lookup tool:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^DH-[0-9]{1,8}$"
    },
    "includeHistory": {
      "type": "boolean",
      "default": false
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

Valid `arguments`:

```json
{
  "orderId": "DH-42",
  "includeHistory": false
}
```

Another valid `arguments` object with only `orderId`, since `includeHistory` is optional:

```json
{
  "orderId": "DH-42"
}
```

**Do not misunderstand `default`:** JSON Schema provides default value annotations, but does not guarantee every client validator injects missing fields automatically. The MCP Server must handle defaults when optional fields are omitted.

### 6.1. Common enforceable keywords

| Keyword | Meaning | Common mistake |
|---|---|---|
| `type` | JSON data type | Sending `"5"` instead of integer `5` |
| `properties` | Allowed/described fields | Sending `id` when schema expects `orderId` |
| `required` | Mandatory fields on the current object | Omitting `orderId` and fabricating data to fill it |
| `enum` | Allowed set of values | `"delivered"` when only `"DELIVERED"` is valid |
| `pattern` | String regex | `"42"` failing `^DH-[0-9]+$` |
| `minimum`/`maximum` | Numeric bounds | `pageSize=5000` |
| `minLength`/`maxLength` | String length | Empty or oversized strings |
| `additionalProperties` | Whether fields outside `properties` are allowed | Injecting `userId` when disallowed |
| `items` | Schema for array elements | Sending a string instead of an array |
| `format` | Extended format hints such as date | Assuming every validator checks strictly |
| `oneOf`/`anyOf` | Alternative schema constraints | Mixing fields that satisfy no branch |

Per MCP Tools revision 2025-11-25, if `$schema` is omitted, JSON Schema defaults to draft 2020-12; validators should behave consistently with the version. A server may declare another draft explicitly; clients should not assume all providers enforce every JSON Schema keyword identically.

### 6.2. `required` does not mean non-empty string

A schema with `"required":["orderId"]` only requires the field to **exist**. To forbid `""`, add `minLength` or `pattern`; to verify the ID exists and the user may view it, server-side business validation and authorization are still mandatory.

### 6.3. Tools taking no parameters

A `get_server_time` tool may declare:

```json
{
  "type": "object",
  "additionalProperties": false
}
```

When calling it, pass an empty object `{}` or omit arguments via the SDK builder. **Do not send `"arguments":"{}"`** (a string) or `"arguments":[]` (an array) when the contract expects an object. Absent/`null` values for `arguments` should only be used when supported by the server and revision and when no arguments are intended.

## 7. Distinguishing JSON types: never "stringify" all arguments

MCP `tools/call` has an `arguments` field holding a **JSON object**. Every property must match its schema type.

Example search tool schema:

```json
{
  "type": "object",
  "properties": {
    "status": {
      "type": "string",
      "enum": ["PENDING", "PAID", "CANCELLED"]
    },
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "includeArchived": {
      "type": "boolean"
    },
    "tags": {
      "type": "array",
      "items": {"type": "string"},
      "maxItems": 5
    }
  },
  "additionalProperties": false
}
```

Valid `arguments`:

```json
{
  "status": "PAID",
  "pageSize": 10,
  "includeArchived": false,
  "tags": ["vip", "online"]
}
```

The following errors **must not be auto-corrected by guesswork**:

```json
{
  "status": "paid",
  "pageSize": "10",
  "includeArchived": "false",
  "tags": "vip"
}
```

Here `paid` is not in the enum, `"10"` is a string, `"false"` is a string, and `tags` is not an array. Some serializers coerce types, but for a rock-solid MCP contract you should produce schema-accurate JSON and reject invalid inputs instead of relying on backend coercion.

For `null`, only send it if the schema explicitly permits `null` (such as `type: ["string","null"]`). Do **not** assume an optional property automatically accepts `null`.

## 8. `tools/call`: sending the exact name and valid arguments object

Example legacy request after confirming `get_order_delivery_status` exists:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": {
      "orderId": "DH-42"
    }
  }
}
```

`params.name` must match the exact tool name advertised by the **connected server**, not a client-side display label. `params.arguments` is validated against that tool's `inputSchema`.

Distinguish three error classes:

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": {
      "orderId": "42"
    }
  }
}
```

`"42"` violates `pattern`, so the caller should catch it if client-side validation runs, or the server rejects it before/inside the business handler.

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": {
      "orderId": "DH-42",
      "customerId": "someone-else"
    }
  }
}
```

`customerId` is disallowed because `additionalProperties:false`. Even if a schema allowed a customer identifier field, **authorization must never rely on an ID supplied by the model**. The server must use the authenticated identity from transport/request context.

```json
{
  "jsonrpc": "2.0",
  "id": 6,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": []
  }
}
```

`arguments` is an array instead of an object; the payload violates the contract. Structural errors like this may be reported by the server as a JSON-RPC error.

### 8.1. Who decides to invoke a tool?

MCP models tools as capabilities the model may request, but **does not require** letting the model decide every action autonomously. Valid patterns include:

- The application calls `McpSyncClient.callTool()` directly in a deterministic workflow.
- `ChatClient`/model chooses a tool from a permitted list, and the runtime invokes the callback.
- The UI displays the proposed tool and arguments for user confirmation before execution.
- The application exposes only an allowlist of tools per role or use case.

For operations such as creating orders, cancelling orders, sending emails, or issuing refunds, **user consent and policy** matter more than JSON Schema validity. A completely schema-valid request can still be rejected for lacking permissions or confirmation.

## 9. Legacy MCP Java SDK: synchronous list and call

Example using the **legacy MCP Java SDK**. The transport is built via the appropriate stdio/HTTP class, potentially managed by the Spring AI starter. The snippet below focuses on client calls; imports and transport builders must match your BOM version.

```java
// Legacy MCP Java SDK — pseudocode close to SDK 2.2.x signatures.
// "transport" is a compatible McpClientTransport created beforehand.
McpSyncClient client = McpClient.sync(transport)
        .requestTimeout(Duration.ofSeconds(5))
        .build();

try {
    // Only legacy performs the initialize handshake.
    McpSchema.InitializeResult init = client.initialize();

    McpSchema.ListToolsResult listed = client.listTools();
    boolean exists = listed.tools().stream()
            .anyMatch(tool -> "get_order_delivery_status"
                    .equals(tool.name()));
    if (!exists) {
        throw new IllegalStateException("Tool has not been exposed");
    }

    McpSchema.CallToolRequest request =
            McpSchema.CallToolRequest
                    .builder("get_order_delivery_status")
                    .arguments(Map.of("orderId", "DH-42"))
                    .build();

    McpSchema.CallToolResult result = client.callTool(request);
    if (Boolean.TRUE.equals(result.isError())) {
        throw new IllegalStateException(
                "Tool execution failed: " + summarizeSafely(result));
    }

    handleToolResult(result);
} finally {
    client.closeGracefully();
}
```

`summarizeSafely` and `handleToolResult` are application helpers you implement. If `tools/list` is paginated, `listed.tools()` from a single page is insufficient; replace it with the cursor loop from Section 5.

**Lifecycle:** This snippet intentionally constructs and closes the client manually for demonstration. In a Spring Boot application using the starter, the client is typically a Spring-managed bean **reused across calls on that connection**. Do not create and close clients per tool call when the starter manages them. Never call `initialize()` arbitrarily on every business request.

### 9.1. Separating tool selection from tool execution

A production-grade service should maintain clear boundaries:

```text
ToolCatalogService:
  - fetch tool list
  - filter by allowlist and role
  - look up metadata/name/schema

ArgumentPolicy:
  - build arguments from trusted input
  - validate JSON Schema and business constraints

ToolExecutor:
  - invoke the right MCP Client/server
  - apply timeout, correlationId, identity
  - classify CallToolResult and exceptions
```

Never allow arbitrary code to run `client.callTool(new CallToolRequest(userProvidedToolName, arbitraryMap))` when tool names or arguments come from uncontrolled input. In multi-server systems, store the source connection of each tool in the catalog to prevent misrouting.

## 10. Legacy MCP Java SDK: asynchronous calls

`McpAsyncClient` provides Reactor `Mono` types. When coordinating I/O across multiple sources, calls can run without blocking a thread per tool.

```java
// Legacy MCP Java SDK async — illustrates Reactor chain.
// "client" is already set up and initialized per SDK lifecycle.
Mono<McpSchema.CallToolResult> result =
        client.listTools()
              .flatMap(list -> {
                  boolean exists = list.tools().stream()
                      .anyMatch(t -> "get_order_delivery_status"
                          .equals(t.name()));
                  if (!exists) {
                      return Mono.error(
                          new IllegalStateException("Tool does not exist"));
                  }

                  McpSchema.CallToolRequest request =
                      McpSchema.CallToolRequest
                          .builder("get_order_delivery_status")
                          .arguments(Map.of("orderId", "DH-42"))
                          .build();
                  return client.callTool(request);
              })
              .timeout(Duration.ofSeconds(4));
```

This assumes `listTools()` returns enough in one page and arguments were validated earlier; if the server returns a cursor, the client must paginate.

Never call `.block()` on a Netty event loop; if a `ToolCallback` adapter ultimately requires an immediate value, a **blocking boundary** may still exist even with an async SDK client. Measure thread behavior and adapters instead of assuming non-blocking execution solely from the name `McpAsyncClient`.

With Reactor, Publishers only execute when subscribed. Let Spring WebFlux/the host manage subscriptions whenever possible; do not call `subscribe()` ad-hoc and return "success" before the tool actually finishes.

## 11. Modern MCP Java SDK: request specs differ from legacy

With **modern MCP Java SDK 2026-07-28**, do not use `client.initialize()` or legacy `CallToolRequest`. Example modern HTTP client:

```java
// Modern MCP Java SDK 2026-07-28.
// Import classes from io.modelcontextprotocol.modern.*.
HttpClientMcpTransport transport =
        HttpClientMcpTransport
            .builder("http://localhost:8081/mcp")
            .build();

McpSyncClient client = McpClient.sync(transport)
        .clientInfo(
            Implementation.builder("orders-client", "1.0.0").build())
        .build();

// listTools().list() collects all pages per client SDK.
var listed = client.listTools().list();

boolean available = listed.tools().stream()
        .anyMatch(t -> "get_order_delivery_status".equals(t.name()));
if (!available) {
    throw new IllegalStateException("No permitted tool available");
}

var result = client.tool("get_order_delivery_status")
        .arguments(Map.of("orderId", "DH-42"))
        .call();

if (Boolean.TRUE.equals(result.isError())) {
    // Tool execution failed; handle separately, do not auto-retry.
}
```

In modern MCP, a client does not need `close` as in legacy; **the transport has its own lifecycle** managed by its creator and can be shared. Modern clients are lightweight to instantiate and represent a single caller; never share one client holding a private cached catalog across multiple users in violation of policy.

Corresponding modern async code:

```java
Mono<CallToolResult> result = modernClient
        .listTools().list()
        .flatMap(listed -> {
            boolean exists = listed.tools().stream().anyMatch(
                tool -> "get_order_delivery_status".equals(tool.name()));
            if (!exists) {
                return Mono.error(
                    new IllegalArgumentException("Tool does not exist"));
            }
            return modernClient.tool("get_order_delivery_status")
                    .arguments(Map.of("orderId", "DH-42"))
                    .call();
        });
```

Never mix the legacy `io.modelcontextprotocol.client.McpSyncClient` class with the modern `tool(...).call()` method; despite sharing the simple class name, packages and semantics differ.

### 11.1. The `resultType` field in modern MCP

In modern MCP, a completed result typically has `"resultType":"complete"`; some flows can return `"resultType":"input_required"` to request additional input across multiple turns. The host must decide how to solicit input safely with timeouts; never treat `input_required` as completed and fabricate a final answer for the user.

Legacy JSON-RPC examples in Section 8 do **not** include the required modern `_meta`; when using the modern Java SDK, let the client construct spec-compliant metadata/headers instead of hand-crafting an incomplete JSON-RPC request.

## 12. Spring AI MCP Client Starter: managing connections and discovery automatically

With Spring Boot, you typically do not build `McpSyncClient` manually. The starter creates clients, manages connections, runs initialization if enabled, and supplies tool callbacks.

Maven dependency snippet:

```xml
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
    <artifactId>spring-ai-starter-mcp-client</artifactId>
  </dependency>
</dependencies>
```

`spring-ai.version` must be set to a concrete version compatible with Spring Boot and the MCP Java SDK. The XML snippet is a dependency extract, not a full runnable `pom.xml`. When WebFlux transport is required, use the matching WebFlux starter instead of the standard starter per release compatibility.

### 12.1. Spring Boot configuration

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: orders-assistant-client
        version: 1.0.0
        type: SYNC
        initialized: true
        request-timeout: 5s
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
              endpoint: /mcp
```

Explanation:

- `type: SYNC` instructs the starter to build sync clients for configured connections. A single starter instance generally does not mix SYNC and ASYNC arbitrarily.
- `initialized: true` applies to **legacy** clients. In modern MCP, there is no corresponding `initialize` handshake.
- `request-timeout` bounds a single MCP request; transport **connect timeout** and overall workflow deadlines may be separate thresholds.
- `toolcallback.enabled` enables adapting tools into Spring AI callbacks; you must still **register the provider with `ChatClient`**.
- `url` is the base URL and `endpoint` is the suffix in the starter; this example resolves to `http://localhost:8081/mcp`. Never include `/mcp` in `url` while also setting `endpoint=/mcp`, which doubles the path.
- Never put bearer tokens in YAML and commit them to a repository.

### 12.2. A modern connection if supported by the server

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders-modern:
              url: https://mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
```

This configuration targets **Spring AI versions supporting modern MCP 2026-07-28**. `PER_REQUEST` instantiates a client per request when resolving tools, fitting cases where tool catalogs or identity differ per user; per-request authentication must be propagated accurately. Do not add `protocol: MODERN` if the server only supports legacy.

With multiple connections, assign clear names like `orders`, `billing`, and `docs` for observability. Do not assume every server is trusted or dump all tools from every server into `ChatClient` when unnecessary.

## 13. Exposing discovered tools to `ChatClient`

When `spring.ai.mcp.client.toolcallback.enabled=true`, the Spring AI MCP starter can provide `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider`, depending on client type. The provider converts MCP tools into callbacks carrying names, descriptions, JSON schemas, and invocation logic delegating to the MCP Client.

Bean wiring example:

```java
// Spring AI host example. Select provider matching your starter/type.
@Bean
ChatClient supportAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
) {
    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

**Do not assume** that creating MCP Clients via the starter automatically attaches tools to every `ChatClient`. Register the provider/callbacks on the right builder or request.

### 13.1. Prefer passing the provider rather than snapshotting callbacks early

If the tool list can change, or if modern client scope depends on the user, prefer passing **`ToolCallbackProvider`** via the API `ChatClient` supports rather than calling `getToolCallbacks()` once at startup and caching a static array. Snapshotting too early can make the client query the server, build sessions/caches under the wrong identity, or miss catalog updates.

With a `PER_REQUEST` modern connection, the list can be resolved for the active caller; verify how security context is preserved both during tool resolution and during tool callback execution (which may run on a different scheduler thread).

### 13.2. The model does not always have to call a tool

`ChatClient` sends tool definitions to the model, yet the model is allowed **not to select a tool** when a question needs no lookup. Tests must isolate each step:

- **Was the tool discovered?** Did `tools/list` return the exact name?
- **Was the tool exposed to the model?** Were callbacks registered?
- **Did the model propose calling the tool?** Does the trace show a tool request?
- **Did the callback invoke MCP?** Was an actual `tools/call` sent with a matching response?
- **Is the answer grounded in the tool result?** Does the model avoid fabricating data when the tool fails?

When a workflow must deterministically invoke a tool according to business rules, the application can call the MCP Client directly rather than hoping the model picks it.

## 14. `CallToolResult`: success is more than HTTP 200

A valid `tools/call` request can return a text result:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-42\",\"deliveryStatus\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:00:00Z\"}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-42",
      "deliveryStatus": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:00:00Z"
    },
    "isError": false
  }
}
```

This is a **legacy** example shape; a server may return only `content` without `structuredContent`. If the tool defines an `outputSchema` and returns structured data, the server must conform to the output schema, and the client should validate structured outputs before consuming them. Do not equate MCP `structuredContent` with the model's "structured output mode."

### 14.1. Content types you may encounter

| Type | Payload | How to handle |
|---|---|---|
| `text` | Plain text, Markdown, or JSON string | Parse safely if JSON; enforce length limits |
| `image` | Base64 data and MIME type | Route only to image-capable pipelines; never inline as prompt text |
| `audio` | Base64 and media type | Handle via compatible audio model/pipeline |
| `resource_link` | URI pointing to a resource | Check permissions before reading; never blindly fetch arbitrary URIs |
| `resource` | Embedded resource content | Enforce size limits and verify source/format |
| `structuredContent` | Structured JSON object | Validate against output schema if declared by server |

`content` can be a **multi-item list**; never read `content.get(0).text()` and assume every result is a single string. Inspect the type of each content item and filter according to application goals.

### 14.2. `isError=true` signals a tool execution error

Example response:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Invalid orderId format, expected DH-<number>."
      }
    ],
    "isError": true
  }
}
```

This is a **valid `CallToolResult`** reporting a business/tool failure. The client must inspect `isError`, never treating HTTP 200 or a JSON-RPC `result` as automatic tool success.

In many cases, sanitized tool error messages can be returned to the model so it can ask the user for corrected parameters. However, never pass stack traces, tokens, internal data, or messages from untrusted servers as elevated instructions.

### 14.3. JSON-RPC errors differ from tool errors

Calling a non-existent tool name may return:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "error": {
    "code": -32602,
    "message": "Unknown tool: non_existent_tool"
  }
}
```

The `error` object sits outside `result`, at the protocol layer. Receiving HTTP `401`/`403` points to authentication/authorization before reaching the tool handler. On timeout or connection refused, there is no valid `CallToolResult` in which to inspect `isError`.

**Therefore, separate at least three layers:**

1. **Transport/security**: DNS, TCP, TLS, HTTP status, bearer tokens, proxies.
2. **MCP/JSON-RPC**: non-existent method, malformed request, revision/session mismatch.
3. **Tool execution**: validation, business rules, backend failures—represented via `CallToolResult.isError` when handled at the tool level.

## 15. Client-side validation: guard before sending

Even though the MCP Server **must validate inputs and permissions**, the MCP Client should still validate locally to avoid wasted network round-trips and catch host/model errors early.

Design an application layer:

```java
public record PlannedToolCall(
        String serverConnection,
        String toolName,
        Map<String, Object> arguments
) {}
```

Typical validation flow:

```text
PlannedToolCall
  → Select allowlisted server connection
  → Find tool name in that connection's catalog
  → Retrieve valid inputSchema for caller
  → Validate arguments as an object matching schema
  → Check policy: read-only? confirmation needed? permissions?
  → Send MCP tools/call
  → Validate result and output schema
```

For JSON Schema, use a standard validator compatible with the draft declared by the server rather than writing ad-hoc `if` chains for every keyword. The legacy MCP Java SDK supports JSON Schema validation/caching options in certain APIs, though exact mechanisms and coverage vary by version. **Never rely solely on model or SDK validation to enforce authorization.**

### 15.1. Never fabricate missing parameters

The user says: "Check my order," without providing an order ID. If the schema requires `orderId`, then:

- Ask for the order ID; or
- Call an authorized `list_customer_orders` tool to identify the order; or
- Decline the lookup until grounded data exists.

Never invent `DH-42` just because it appears as an example in the tool description. Likewise, `"default"` in JSON Schema never justifies guessing an account ID or delivery date with no source.

### 15.2. Never treat model-generated arguments as trusted data

The model can generate schema-valid JSON that violates user intent, inserts someone else's email, or guesses order IDs. The MCP Server/backend must:

- Obtain authenticated identity from the request/transport context.
- Verify the user is authorized to view **that specific `orderId`**.
- Enforce rate limits, anti-enumeration, and business validation.
- For write tools, enforce idempotency, transactions/confirmation, and auditing.
- Never trust `"readOnly"` descriptions/`annotations` from an untrusted server.

## 16. Timeouts, retries, cancellation, and uncertain outcomes

`tools/call` typically crosses one or more networks and backends. Therefore, define explicit deadlines:

```text
HTTP inbound → ChatClient/ChatModel
             → ToolCallback → MCP Client → transport
             → MCP Server → backend
```

Example in `application.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 5s
```

This is the **MCP request timeout**, distinct from transport connect timeout and overall user-request deadlines. In the modern SDK, you can distinguish `roundTimeout` for a single exchange turn from `callTimeout` for the entire call, especially when tools request additional input. Budget enough time for model inference, tools, and rendering.

### 16.1. A timeout does not mean the backend rolled back

If a cancel-order tool is dispatched and the client times out before receiving a response, the operation may already have succeeded on the server. Uncontrolled retries can cancel, email, or charge twice.

**Retry rules:**

- Read-only tools with transient transport failures: bounded retries with backoff and deadlines may be acceptable.
- Side-effecting tools: retry only with an idempotency key/operation ID and state reconciliation.
- JSON Schema, permission, or protocol errors: **do not retry** the same request.
- Subscription cancellation: do not assume the server immediately halted execution.

### 16.2. Responses with uncertain outcomes

With HTTP timeouts or connection resets, you may not know whether the server received the request. The host should report "status could not be confirmed" and offer a status-recheck flow instead of asserting success or failure.

In modern revisions, some results can request follow-up input (`input_required`). When this occurs, the host must follow the multi-turn lifecycle, bound turn counts, and verify permissions on every turn—never auto-filling sensitive data on the user's behalf.

## 17. Hands-on exercise: an MCP Client reading schemas and invoking tools

**Problem:** An MCP Server exposes `get_order_delivery_status` and `search_orders`. Build `orders-assistant` using the Spring AI MCP Client starter to check the status of `DH-42`, ensuring model-proposed arguments never violate the schema.

### 17.1. Step 1 — Start the client with the right revision/transport

Assume a WebMVC HTTP server is running at `http://localhost:8081/mcp` using **legacy Streamable HTTP**. Apply the starter config from Section 12. Start the Spring Boot app, verify connectivity to the endpoint, and inspect any error logs.

Do not rely on `curl GET /mcp` as your only check: Streamable HTTP has specific method, header, and lifecycle rules. Use an MCP Client SDK or compatible Inspector for discovery instead of parsing MCP responses like ordinary REST endpoints.

### 17.2. Step 2 — Read the tool catalog

Call `tools/list`. Confirm:

- `get_order_delivery_status` defines `inputSchema.properties.orderId`.
- `orderId` is listed in `required`.
- `pattern` enforces the `DH-*` format.
- `additionalProperties=false` prevents arbitrary fields like `userId`.
- If the server paginates, the client reads all pages via cursor.

### 17.3. Step 3 — Construct a valid request

```json
{
  "name": "get_order_delivery_status",
  "arguments": {
    "orderId": "DH-42"
  }
}
```

This is only the **`params` of `tools/call`**, not the full JSON-RPC request. With the MCP Java SDK, pass the arguments map rather than assembling the JSON-RPC envelope manually.

### 17.4. Step 4 — Compare three invalid requests

| Request | Error | Expected behavior |
|---|---|---|
| `{"arguments":{"orderId":"42"}}` | Fails `pattern` | Validation fails; backend not hit |
| `{"arguments":{"id":"DH-42"}}` | Missing required `orderId` | Reports missing field; does not silently rename `id` |
| `{"arguments":{"orderId":"DH-42","userId":"admin"}}` | `additionalProperties=false` | Rejects unknown field; ignores fake identity |

Next, test a schema-valid request where the user **lacks permission to view DH-42**. Expect the backend to reject it without returning order data—proving schema validation and authorization are two separate layers.

### 17.5. Step 5 — Inspect the result

When the server returns status `IN_TRANSIT`, the host must verify:

- `isError` is not `true`.
- `structuredContent`, if present, conforms to `outputSchema`.
- `orderId` in the result matches the request and user permissions.
- `updatedAt` is treated as the data timestamp, not defaulted to current time.
- No tokens, other users' data, or out-of-scope content appear.

When the tool fails, the model must say "unable to verify right now" instead of inventing `DELIVERED`.

### 17.6. Step 6 — Wire into `ChatClient`

Register the MCP `ToolCallbackProvider` with `ChatClient` and test the prompt:

> "Use the provided tool to check the delivery status of order DH-42 and reply concisely in English."

Traces must confirm the model emitted `get_order_delivery_status`, the adapter invoked `tools/call`, and the real response fed back into the model. Also ask "Explain what status IN_TRANSIT means"—when context already suffices, no unnecessary network tool call needs to occur.

## 18. Automated testing strategy

A complete system must test **protocol**, **schema**, **business policy**, and **host integration** separately.

| Test group | Test case | Expected behavior |
|---|---|---|
| Discovery | Server has registered tools | `tools/list` returns exact `name`/`inputSchema` |
| Empty discovery | Server has no tools or user lacks permission | Host does not fabricate tools |
| Pagination | Server returns multiple pages and `nextCursor` | Client reads all pages without infinite loops |
| Successful call | Valid `orderId=DH-42` | Invoked once accurately; returns status |
| Missing field | Missing `orderId` | Validation fails; backend not called |
| Wrong type | `pageSize="10"` instead of number | No unvalidated implicit coercion |
| Bad enum/pattern | `status="paid"`, `orderId="42"` | Rejected per schema |
| Extra field | `userId=admin` when disallowed | Rejected; never used for authorization |
| Unknown tool | `name=unknown_tool` | Protocol error; never calls another tool |
| Tool execution error | `CallToolResult.isError=true` | Never reported as success |
| Transport error | Server stopped / network lost | Timeout/connection failure classified properly |
| Auth | User A queries User B's data | Server denies despite valid schema |
| Output | `structuredContent` violates `outputSchema` | Malformed data withheld from model |
| Identity concurrency | Two users share client/provider | No mixed tokens or catalogs |
| Retry | Write call times out after server processes it | Not resent without idempotency |
| ChatClient | Model needs tool and calls it | Trace shows MCP `tools/call` and accurate data |
| No-tool | Question needs no lookup | No unnecessary tool call emitted |

### 18.1. Sample unit test for pre-call validation

```java
@Test
void invalidOrderIdDoesNotReachMcp() {
    ToolExecutor executor = mock(ToolExecutor.class);
    OrderToolGateway gateway = new OrderToolGateway(executor);

    assertThrows(IllegalArgumentException.class,
        () -> gateway.getStatus("42"));

    verifyNoInteractions(executor);
}
```

`OrderToolGateway` and `ToolExecutor` are application interfaces/classes to implement. This test verifies the validation layer, **not that the MCP server itself validates schemas**. Add integration tests through the SDK against a simulated or fixture MCP Server.

### 18.2. Testing tool errors vs. protocol errors

In an MCP fixture, create two responses:

- A `CallToolResult` with `isError=true` and message "Order is invalid".
- A JSON-RPC response containing an `error` object for a non-existent tool name.

The client must handle them via **two distinct branches**, rather than catching everything and treating it as `CallToolResult.isError`. If using a fake `ChatModel`, verify the assistant does not reinterpret error payloads as real order statuses.

### 18.3. Testing sync/async boundaries

With WebFlux:

- Ensure neither `McpSyncClient` nor blocking calls run on the event loop.
- With modern tool callback providers, **resolving the tool list** may be a blocking operation even when using an async client; initiate calls on a blocking-capable scheduler if required by the framework.
- `subscribeOn(Schedulers.boundedElastic())` can offload mandatory blocking work from the event loop, though you must still verify thread limits and identity propagation.
- Measure in-flight tool calls and timeouts under load, not just single requests.

## 19. Common diagnostic issues

| Symptom | Common cause | How to check |
|---|---|---|
| `Connection refused` | Server down, wrong port, firewall | Verify real endpoint/transport, DNS, and routing |
| HTTP `404`/`405` | Wrong `endpoint`, method, or proxy rewrite | Inspect base URL, `/mcp` suffix, and transport requirements |
| Incompatible `initialize` | Client/server protocol generation mismatch | Confirm LEGACY vs. MODERN; do not mix APIs |
| Empty `tools/list` | Server exposes no tools, auth filters them, or callbacks unregistered | Inspect capabilities and server registrations |
| Missing tools on later pages | Ignoring `nextCursor` | Read full pagination |
| Tool exists on server but ChatClient misses it | Provider not registered | Check `defaultToolCallbacks(provider)` wiring |
| Wrong tool name invoked | Confused alias/prefix or multi-server name collision | Compare `tools/list` and routing |
| Missing required `orderId` | Model lacks info or vague schema | Ask for clarification; never invent an ID |
| JSON Schema failure | Wrong type, enum, pattern, or extra field | Validate arguments before calling |
| `isError=true` | Tool ran but reported an error | Handle business error; never equate HTTP 200 with success |
| JSON-RPC `error` | Bad method/name/request metadata | Check protocol and request schema |
| `401`/`403` | Token, audience, scope, permissions | Verify authentication and authorization |
| Timeout | Slow backend, exhausted pool, network | Measure per-hop timeouts; avoid blind retries |
| Model answers without calling tool | Model guesses, provider unregistered, or prompt unclear | Check real tool call traces |
| Cross-user data leak | Client/catalog cache shared across identities | Audit client/provider scope and context |
| Tool returns image/PDF but host treats it as text | Content type not branched | Route media through the right pipeline |

**Effective diagnostic order:** client/transport → protocol capabilities → `tools/list`/cursor → metadata/schema → arguments → `tools/call` → result/error → tool callbacks → `ChatClient`. Fix the failing layer instead of tweaking prompts when the root cause is bean/provider wiring or an HTTP endpoint.

## 20. Implementation checklist for `tools/list` and `tools/call`

- [ ] Client and server use compatible transport, endpoint, and MCP protocol revision.
- [ ] Legacy `initialize()` vs. modern `server/discover` and exact Java SDK packages are clearly identified.
- [ ] `tools/list` returns the right catalog; if `nextCursor` is present, all pages are read.
- [ ] Tools are selected from an allowlist per use case, identity, and server connection.
- [ ] Tool name matches the live catalog without alias or multi-server prefix mistakes.
- [ ] `inputSchema` is inspected and `arguments` is constructed as a correctly typed JSON object.
- [ ] Required fields, enums, regexes, numeric bounds, and `additionalProperties` are checked.
- [ ] Missing IDs/roles/tokens are never fabricated when the model lacks parameters; clarify instead.
- [ ] Authorization, rate limits, and record-level access checks remain enforced by the MCP Server/backend.
- [ ] Side-effecting tools enforce confirmation and idempotency without speculative retries.
- [ ] `CallToolResult.isError` is checked and separated from JSON-RPC/transport errors.
- [ ] `content`/`structuredContent` payloads are processed by type, size limits, and output schema.
- [ ] Timeouts, connections, retries, and cancellations match SLAs, accounting for uncertain outcomes.
- [ ] `ChatClient` receives the right `ToolCallbackProvider`; traces prove tools genuinely run.
- [ ] In multi-user apps, client scope, caching, and credential propagation never leak data across users.
- [ ] Tests cover success, missing fields, wrong types, unknown tools, unauthorized calls, timeouts, schema mismatches, and no-tool queries.

## Conclusion

In `SPRING_AI_MCP`, the workflow of **listing tools and calling `tools/call` with valid arguments** has two clear responsibilities. `tools/list` provides the **tool catalog and JSON Schema** so the host knows what is available; `tools/call` executes the **exact tool name** with a **constraint-compliant JSON `arguments` object**. The MCP Java SDK and Spring AI MCP Client starter provide sync/async APIs, transports, and tool callbacks for direct use or via `ChatClient`.

However, schema validation does not replace authorization, catalog discovery does not guarantee caller permission, and HTTP/JSON-RPC success does not guarantee business tool success. A reliable MCP Client must **read complete catalogs, construct grounded arguments, validate `isError`/output schemas, protect identity, and handle timeouts** without fabricating data.

### References

- [MCP Specification 2025-11-25 — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/list`, `tools/call`, JSON Schema, and `isError`.
- [MCP Specification 2026-07-28 — Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools): modern request metadata, pagination, caching, and `resultType`.
- [MCP Java SDK — Legacy Client](https://java.sdk.modelcontextprotocol.io/latest/client/): `McpSyncClient`, `McpAsyncClient`, `listTools`, `callTool`, and lifecycle.
- [MCP Java SDK — Modern Client](https://java.sdk.modelcontextprotocol.io/latest/client-modern/): `listTools().list()`, `tool(name).arguments(...).call()`.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): client connections, type, callbacks, scope, and protocol.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): wiring MCP tools into `ChatClient`.
- [JSON Schema](https://json-schema.org/): data type constraints and validators.

**Version note:** JSON-RPC examples without `_meta` illustrate **legacy** MCP; modern MCP requires dedicated metadata and a different Java package. Spring AI starters, the MCP Java SDK, and protocol revisions change across releases. Before running examples, lock your BOM/SDK versions, verify signatures, and test against a real compatible server via an MCP Client.
