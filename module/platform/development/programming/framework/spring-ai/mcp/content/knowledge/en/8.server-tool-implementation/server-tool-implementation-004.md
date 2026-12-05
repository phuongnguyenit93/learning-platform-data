# Registering Tools via the MCP Java SDK Programmatic API

## Lesson Objectives

In the **Server-Side Tool Implementation and Registration** chapter of **SPRING_AI_MCP**, we examine how to expose tools using the **MCP Java SDK programmatic API**—creating metadata, JSON Schema, and handlers in Java code and registering them directly with the MCP Server. This approach fits cases where you need explicit control over the tool catalog, custom handler packaging, or connecting an existing service to the Model Context Protocol (MCP).

After this lesson, you will be able to:

- Distinguish **direct tool registration with the MCP Java SDK** from Spring AI's `@Tool`/`ToolCallbackProvider` declaration approach.
- Explain the roles of **`McpSchema.Tool`**, **`inputSchema`**, **tool specifications**, **call handlers**, **`McpServer`**, and **transport providers**.
- Outline a **synchronous MCP Server** with an inventory lookup tool, featuring a JSON Schema-described input and an MCP-contract-compliant output.
- Recognize when to choose **sync vs async handlers**, how to handle tool results, and how error reporting works.
- Design a startup registration strategy or runtime catalog management, accounting for capabilities and backward client compatibility.
- Test the full **`initialize` → `tools/list` → `tools/call`** path through an MCP Client, alongside direct Java logic tests.

This lesson focuses on the **server-side tool registration layer**, while still framing it inside a Spring AI system using **MCP Client, `ChatClient`, resources, prompts, STDIO/HTTP transports, and access control**. The MCP Java SDK has multiple release lines; **class names, constructors, builders, request handler shapes, and tool update APIs may change**. Therefore, the direct SDK code snippets below are presented as **illustrative API patterns** and must be checked against your project's pinned dependency versions before building. The tool contract principles and verification responsibilities apply regardless of version.

## 1. Why Need a Programmatic API When Spring AI Already Has `@Tool`?

The common approach in Spring AI is writing a Java method:

```java
@Tool(name = "lookup_stock", description = "Look up inventory stock by SKU")
public StockView lookupStock(String sku) {
    return inventory.lookupVisibleSku(sku);
}
```

Then creating a `MethodToolCallbackProvider` and letting the Spring AI MCP Server starter publish the callbacks. This is convenient when tools map directly to business methods.

The **MCP Java SDK programmatic API** solves a different problem: you want to **construct tool definitions and handlers yourself and feed them into the server** without requiring every tool to originate from an annotated Java method. Practical needs include:

- Generating a tool catalog from business configuration or approved plugins.
- Controlling exact tool names, descriptions, input schemas, and result packaging.
- Integrating multiple data sources behind one stable MCP interface.
- Using the MCP SDK directly without relying on Spring AI's annotation scanning.
- Building servers whose tool catalog registration or updates follow operational policies.

| Criterion | Spring AI `@Tool` / callback provider | MCP Java SDK programmatic |
| --- | --- | --- |
| Contract source | Annotations and Java types; SDK generates schema per supported features. | Metadata and JSON Schema described explicitly via Java API. |
| Handler location | Java method annotated with `@Tool`. | Callback/handler function inside the tool specification. |
| Registration | `ToolCallbackProvider` and MCP Server starter integration. | Pass tool specifications to MCP Server builder or server registration API. |
| Schema control | Convenient, though dependent on schema generator/annotations. | Finer-grained schema control if supported by version API. |
| Implementation effort | Less boilerplate code. | More code and lifecycle/validation responsibility. |
| Best suited for | Fixed business tools in a Spring application. | Dynamically generated tools, adapters, catalogs, custom protocol needs. |

Both approaches can target the exact same MCP contract. **An MCP Client does not care whether a tool was built from annotations or the Java SDK**; the client only cares what metadata the server publishes in `tools/list` and how it handles `tools/call`.

Avoid **registering duplicate tool names** when combining Spring AI callbacks with tools registered directly via the MCP SDK. If startup code already constructs a dedicated MCP Server, do not leave starter auto-configuration enabled to spin up a second server on the same transport/endpoint.

## 2. Components in MCP Java SDK Tool Registration

Architecture flow:

```mermaid
flowchart LR
    A["Business info<br/>tool name, description"] --> T["McpSchema.Tool<br/>inputSchema"]
    V["Validation + business logic"] --> H["Call handler"]
    T --> S["Tool specification"]
    H --> S
    S --> B["McpServer builder<br/>serverInfo, capabilities"]
    P["Transport provider<br/>STDIO / HTTP"] --> B
    B --> RUN["McpSyncServer / McpAsyncServer"]
    C["MCP Client / ChatClient"] <-->|"MCP JSON-RPC"| RUN
```

Key components:

| Component | Responsibility | What to Verify |
| --- | --- | --- |
| **`McpSchema.Tool`** | Describes the published tool: name, description, input schema, and version-supported metadata. | Stable name, clear description, schema matches handler. |
| **`inputSchema`** | JSON Schema describing the arguments object in `tools/call`. | `type`, `properties`, `required`, enums, arrays, type/data bounds. |
| **`SyncToolSpecification` / `AsyncToolSpecification`** | Binds tool metadata to the execution handler. | Handler type matches server mode, safe error returns. |
| **Call handler** | Receives arguments and exchange context from MCP SDK and invokes the business service. | Validation, authentication, authorization, side-effect limits, timeouts. |
| **`McpServer.sync(...)` / `McpServer.async(...)`** | Builds a sync or async MCP Server on the provided transport. | Accurate capabilities, clear init/shutdown lifecycle. |
| **Transport provider** | Communicates MCP over STDIO or HTTP. | JSON-RPC framing, HTTP headers/sessions, clean stdout for STDIO. |
| **`CallToolResult`** | Returns tool content or execution error indicator per MCP contract. | No sensitive data leaked, business errors separated from protocol errors. |

A **tool specification** pairs two things that must stay aligned:

1. **Published contract:** "What is the tool's name, what does it do, and what do valid arguments look like?"
2. **Execution mechanism:** "When a client calls this tool, what does the server do with the arguments and what does it return?"

If the published schema requires `sku` as a string while the handler reads `productId`, registration may still succeed; the failure only surfaces at runtime. Therefore, test both **the published schema** and **the running handler**.

## 3. Designing the Tool Contract Before Writing Java

The running example is the **`lookup_stock`** tool, which looks up the viewable inventory quantity of a product. A request may contain:

- `sku`: product code, required, e.g. `"BOOK-01"`.
- `warehouse`: warehouse code, optional, accepts only `"HCM"` or `"HAN"`.
- `includeReserved`: optional boolean; business default is `false`.

### Input JSON Schema

```json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "pattern": "^[A-Z0-9-]{3,32}$",
      "description": "Product SKU, e.g., BOOK-01"
    },
    "warehouse": {
      "type": "string",
      "enum": ["HCM", "HAN"],
      "description": "Warehouse to query; omit to aggregate across permitted warehouses"
    },
    "includeReserved": {
      "type": "boolean",
      "description": "Whether to include reserved stock; defaults to false"
    }
  },
  "required": ["sku"],
  "additionalProperties": false
}
```

Payloads valid under the schema:

```json
{"sku":"BOOK-01"}
```

```json
{"sku":"BOOK-01","warehouse":"HCM","includeReserved":true}
```

Invalid payloads:

```json
{"warehouse":"HCM"}
```

```json
{"sku":"BOOK-01","warehouse":"DANANG"}
```

```json
{"sku":"BOOK-01","includeReserved":"true"}
```

Semantics table:

| Argument | Rule | Pitfall to Avoid |
| --- | --- | --- |
| `sku` | Required string, check format and length. | Passing empty string, whitespace, or overly long SKUs to service. |
| `warehouse` | Optional enum string. | Treating an unknown warehouse value as permission to view all warehouses. |
| `includeReserved` | Optional boolean. | Treating string `"true"` as boolean or inferring extra privileges from parameter. |
| Extra fields | `additionalProperties: false`. | Accepting a spoofed `userId` and using it as caller identity. |

**Note:** `required` only governs whether a field may be omitted. It does **not** mean `null` is accepted. For instance, `warehouse` has `type: "string"`; sending `"warehouse": null` violates this schema even though the field is optional. Default values must also be applied by the handler/service rather than relying on validators to fill them in.

### Result Contract

Suppose the server returns permitted data:

```json
{
  "sku": "BOOK-01",
  "warehouse": "HCM",
  "available": 12,
  "reservedIncluded": false
}
```

In MCP, tool results can be represented via **`content`** (such as text) and, in supporting versions, **`structuredContent`**. Verify the exact result shape exposed by your SDK/server. If the host needs machine-parseable output, establish a stable output contract and test it explicitly rather than relying on an LLM to parse arbitrary prose.

## 4. Assembling the Java SDK: Metadata, Handler, and Server

The APIs below introduce the **construction sequence** a developer follows. The MCP Java SDK evolves across release lines with changes to constructors, builders, handler argument shapes, and JSON Schema handling. Thus, snippets are marked as **API-level patterns**; when integrating into a codebase, verify exact methods/constructors in your **pinned `io.modelcontextprotocol` version**. The goal is understanding each object's responsibility rather than claiming a single snippet compiles unchanged across all versions.

### 4.1. Describing the Tool with `McpSchema.Tool`

Common MCP Java SDK API namespaces:

```java
import io.modelcontextprotocol.server.McpServer;
import io.modelcontextprotocol.server.McpServerFeatures;
import io.modelcontextprotocol.server.McpSyncServer;
import io.modelcontextprotocol.spec.McpSchema;
```

With builder APIs in supporting SDK lines, metadata construction looks like:

```java
// API PATTERN: method names may vary by MCP Java SDK version.
McpSchema.Tool tool = McpSchema.Tool.builder()
        .name("lookup_stock")
        .description("Look up inventory stock the caller is permitted to view")
        .inputSchema(
            // JsonSchema is constructed from properties + required
            // according to the SDK version's API.
            stockInputSchema
        )
        .build();
```

Here `stockInputSchema` represents the Java schema object built from the JSON Schema in the previous section. Some SDK versions use `McpSchema.JsonSchema` with a builder/constructor, while others provide conversion from maps or other schema structures. **Do not confuse a raw JSON `Map<String,Object>` with the typed `JsonSchema` object required by a specific builder API.**

In actual implementation, verify:

- The corresponding API to construct `McpSchema.Tool`.
- The input schema type expected by the builder/constructor.
- Which JSON Schema keywords serialize accurately, especially `pattern`, `enum`, and `additionalProperties`.
- How `annotations` or `outputSchema` metadata (if any) are handled by your MCP version.

Once the server is built, `tools/list` is the authoritative verification of the schema clients see.

### 4.2. Writing Business Logic Decoupled from MCP

To keep the handler testable and independent of how the SDK passes arguments, extract logic into a standalone Java class. Example:

```java
import java.util.Map;
import java.util.Set;

public final class StockQuery {

    private static final Set<String> WAREHOUSES = Set.of("HCM", "HAN");

    private final InventoryService inventory;

    public StockQuery(InventoryService inventory) {
        this.inventory = inventory;
    }

    public StockResult lookup(Map<String, Object> args, Caller caller) {
        Object rawSku = args.get("sku");
        if (!(rawSku instanceof String sku)
                || !sku.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid sku");
        }

        Object rawWarehouse = args.get("warehouse");
        String warehouse = null;
        if (rawWarehouse != null) {
            if (!(rawWarehouse instanceof String wh)
                    || !WAREHOUSES.contains(wh)) {
                throw new IllegalArgumentException("Invalid warehouse");
            }
            warehouse = (String) rawWarehouse;
        }

        Object rawReserved = args.get("includeReserved");
        boolean includeReserved = false;
        if (rawReserved != null) {
            if (!(rawReserved instanceof Boolean flag)) {
                throw new IllegalArgumentException(
                    "includeReserved must be a boolean");
            }
            includeReserved = (Boolean) rawReserved;
        }

        if (!args.keySet().stream().allMatch(
                Set.of("sku", "warehouse", "includeReserved")::contains)) {
            throw new IllegalArgumentException("Unexpected field outside contract");
        }

        // Important: principal must be supplied by the authentication infrastructure.
        return inventory.findVisibleTo(
                caller, sku, warehouse, includeReserved);
    }
}
```

`InventoryService`, `StockResult`, and `Caller` are **application-defined domain types**. `Caller` must never be constructed from `args.get("userId")`, prompt contents, or model-sent fields. It must come from an authenticated identity, or from a tightly scoped service account appropriate to the architecture.

The pattern above shows that argument validation still runs on the server, even when tool metadata carries a schema. If you need to **distinguish an omitted field from a `null` field**, use `containsKey(...)`: with `Map#get`, both cases can return `null`. The example treats `null` as omitted for illustration, yet the Section 3 schema **forbids null**; in production, explicitly reject `null` when strict contract compliance is needed.

### 4.3. Creating the Tool Specification and Call Handler

This is where the MCP Java SDK binds `McpSchema.Tool` to the handler function. Synchronous API pattern:

```java
// API PATTERN: illustrates role, adjust signature per SDK version.
McpServerFeatures.SyncToolSpecification lookupSpec =
    McpServerFeatures.SyncToolSpecification.builder()
        .tool(tool)
        .callHandler((exchange, request) -> {

            // SDK version determines whether handler receives CallToolRequest
            // or the arguments map directly.
            Map<String, Object> args = readArguments(request);

            Caller caller = resolveTrustedCaller(exchange);
            StockResult result = stockQuery.lookup(args, caller);

            // Must use CallToolResult factory/builder matching the SDK version.
            return textToolResult(result.toPublicJson());
        })
        .build();
```

`readArguments(...)`, `resolveTrustedCaller(...)`, and `textToolResult(...)` above are **hypothetical adapter helpers**, not standard SDK methods. Implement them using your pinned SDK version's API and your application's security policy. For instance, `textToolResult` should construct a `McpSchema.CallToolResult` containing `McpSchema.TextContent` or a supported structured result. Do not return an arbitrary `StockResult` directly from the handler if the signature expects `CallToolResult`.

In some earlier SDK lines, callbacks took `Map<String,Object>` arguments directly; others pass a request object exposing `arguments()`. Use the exact signature of `SyncToolSpecification` at build time. **API signature differences do not alter the `tools/call` JSON-RPC contract sent by clients.**

### 4.4. Building the Server and Publishing the Tool

Assembly pattern:

```java
// API PATTERN: transportProvider and lookupSpec created in previous steps.
McpSyncServer server = McpServer.sync(transportProvider)
        .serverInfo("stock-mcp-server", "1.0.0")
        .capabilities(
            McpSchema.ServerCapabilities.builder()
                .tools(true)
                .build()
        )
        .tools(java.util.List.of(lookupSpec))
        .build();
```

Some SDKs offer `tool(lookupSpec)` or `tools(List<...>)` with different naming or constructors. **Declaring the tools capability advertises the feature**, while passing specifications **registers concrete tools**. Setting `tools(true)` without `lookupSpec` will not make `lookup_stock` appear.

The code above assumes a compatible `transportProvider`, such as the MCP Java SDK STDIO provider. With HTTP, the provider and endpoint setup differ, while the `tool → handler → server` core stays the same.

**Lifecycle management:** the server should be initialized once per transport/connection by design, closed via the SDK API on process/application shutdown, and protected against registering the same tool name twice. Inside Spring Boot, this lifecycle can live in a Spring-managed bean, provided you clearly decide whether the server is built by **the starter** or **your manual builder** to avoid duplicate endpoints or transports.

### 4.5. Distinguishing Metadata vs Handler with a Quick Thought Experiment

If you change:

```java
.name("lookup_stock")
```

to `lookup_inventory`, while an MCP Client still calls `lookup_stock`, requests will be rejected because the tool does not exist. That is a **published contract** break.

If you keep `lookup_stock` yet change the handler from "sellable stock" to "total stock including reserved", clients still find the tool but receive data with altered meaning. That is a **semantic contract** break. Both require backward-compatibility consideration.

## 5. How an MCP Call from a Client Reaches the Handler

Once transport and server are ready, the MCP Client completes initialization and fetches the tool list. Typical JSON-RPC messages:

### Tool Discovery

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Illustrative partial response:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "lookup_stock",
        "description": "Look up inventory stock the caller is permitted to view",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sku": { "type": "string" },
            "warehouse": {
              "type": "string",
              "enum": ["HCM", "HAN"]
            },
            "includeReserved": { "type": "boolean" }
          },
          "required": ["sku"]
        }
      }
    ]
  }
}
```

This is a **condensed response to show flow**, omitting full constraints from the Section 3 schema. When testing, compare actual `tools/list` output against the **complete schema**, not condensed examples.

### Calling the Registered Tool

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "lookup_stock",
    "arguments": {
      "sku": "BOOK-01",
      "warehouse": "HCM"
    }
  }
}
```

A valid result shape might be:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"BOOK-01\",\"warehouse\":\"HCM\",\"available\":12}"
      }
    ],
    "isError": false
  }
}
```

The server can return structured data through channels supported by the version. The example above uses text content for readability. Never assume every MCP Client treats a JSON string inside `text` as a typed object; if the host requires structured data, declare and test an appropriate output contract.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant H as Tool handler
    participant D as InventoryService
    C->>S: initialize and complete session
    C->>S: tools/list
    S-->>C: lookup_stock + inputSchema
    C->>S: tools/call(lookup_stock, arguments)
    S->>H: Dispatch lookupSpec handler
    H->>H: Read arguments, validate contract
    H->>D: Query by authenticated caller
    D-->>H: Permitted data
    H-->>S: CallToolResult
    S-->>C: JSON-RPC tool result
```

Tools are published and executed on the MCP Server, **which does not need an AI model in the same process**. When an MCP Client connects to Spring AI `ChatClient`, the model proposes the tool name and arguments; the host decides whether the call proceeds.

## 6. Synchronous and Asynchronous in the Java SDK

The MCP Java SDK typically offers **sync server** and **async server** builders with matching tool specifications. Choosing the right model helps control blocking, concurrency, and slow responses.

| Aspect | Synchronous | Asynchronous |
| --- | --- | --- |
| Common startup API | `McpServer.sync(...)`, `McpSyncServer`. | `McpServer.async(...)`, `McpAsyncServer`. |
| Tool specification | `SyncToolSpecification`. | `AsyncToolSpecification`. |
| Handler return | Usually returns result directly. | Usually returns an async type, e.g. `Mono<CallToolResult>` in Reactor-based SDK lines. |
| Best suited for | Fast tools, simple business logic, synchronous code paths. | High concurrency, non-blocking I/O, streaming/async orchestration supported by SDK. |
| Risks | Long-blocking handlers hold threads and raise latency. | Blocking event-loop threads with JDBC/blocking HTTP inside async callbacks degrades throughput. |

Architectural pattern for async API:

```java
// API PATTERN, signature not guaranteed across all SDK versions.
McpServerFeatures.AsyncToolSpecification lookupAsync =
    McpServerFeatures.AsyncToolSpecification.builder()
        .tool(tool)
        .callHandler((exchange, request) ->
            quoteOrStockService.lookupAsync(readArguments(request))
                .map(result -> textToolResult(result.toPublicJson()))
        )
        .build();

McpAsyncServer asyncServer = McpServer.async(transportProvider)
        .serverInfo("stock-mcp-server", "1.0.0")
        .capabilities(
            McpSchema.ServerCapabilities.builder().tools(true).build()
        )
        .tools(java.util.List.of(lookupAsync))
        .build();
```

`lookupAsync(...)` above is a **hypothetical async service**. Apply timeouts, cancellation, and concurrency limits using real APIs. **Do not pretend synchronous code is non-blocking by wrapping a blocking call in `Mono.just(...)`**; if the backend is blocking, use an appropriate execution policy to avoid starving event-loop threads.

In both server styles, clients still see the same MCP method names like `tools/list` and `tools/call`. The difference lies in the server execution model and callback signatures, not a different MCP protocol.

## 7. Startup Registration vs Runtime Tool Changes

Static registration at startup is easiest to manage: the server knows the catalog upfront, clients discover it once after initialize, and schemas stay stable.

However, some applications change tool catalogs dynamically by plugin or policy. Certain MCP Java SDK versions allow adding/removing/updating tools after server initialization. When using dynamic updates, check:

1. **Actual API:** does your SDK version support adding/removing tools at runtime, and how is synchronization/concurrency handled?
2. **Capabilities:** does the server advertise catalog change notifications (`listChanged`)?
3. **Notifications:** if the server emits `notifications/tools/list_changed`, does the client handle it and refresh its catalog when needed?
4. **Compatibility:** could an in-flight tool call have its tool removed or schema changed mid-call?
5. **Authorization:** publishing a shared catalog to clients does not mean every user may execute every tool.

Pattern illustrating **the concept**:

```text
Startup:
  build fixed tool specifications
  build MCP Server with initial catalog
  advertise change notification capability if SDK/transport supports it

When tool configuration changes:
  validate changes and check for name/schema conflicts
  update catalog using current SDK API
  emit catalog changed notification if supported
  client receives notification → calls tools/list again
  keep compatibility path for still-valid legacy tool calls
```

Never fabricate a `tools/list_changed` notification with arbitrary names or payloads. Use the **official method names and notification APIs** supported by your MCP SDK version.

**Business warning:** a newly registered tool should not automatically be exposed to every user's `ChatClient`. The host should enforce an allowlist per session, and the server must still check permissions at execution time.

## 8. Validation and Error Handling in Call Handlers

The MCP SDK may help advertise or validate schemas, but **do not rely on metadata as your sole line of defense**. A caller could use a different SDK, hand-craft JSON requests, or pass well-typed arguments they lack permission to use.

### Error Layers to Separate

| Layer | Example | How to Handle |
| --- | --- | --- |
| JSON-RPC protocol | Unknown method, malformed request. | Return MCP/JSON-RPC error via SDK mechanisms, never hand-rolled invalid JSON. |
| Tool catalog | Client invokes `lookup_unknown`. | Server does not dispatch another handler; returns appropriate error. |
| Schema/arguments | Missing `sku`, wrong type for `includeReserved`. | Reject cleanly without calling service. |
| Authorization | Caller cannot view warehouse `HAN`. | Enforce permissions on server/service; avoid leaking warehouse counts. |
| Business logic | Unknown SKU or backend temporarily down. | Distinguish not-found, denied, and system error. |
| Transport | STDIO process died, HTTP session expired, timeout. | Report connection/session error; never treat tool as succeeded. |

For tool handlers, the SDK may support **error results** via `CallToolResult.isError` or exception-to-error mapping. Choose the approach matching your library; never return stack traces, internal URLs, or tokens inside `content`.

### Be Careful with Access Control

The following call is **syntactically valid** but proves no authorization:

```json
{
  "name": "lookup_stock",
  "arguments": {
    "sku": "BOOK-01",
    "warehouse": "HAN",
    "includeReserved": true
  }
}
```

Even for a read-only tool, `includeReserved=true` could expose reserved inventory figures the user is not permitted to see. The handler/service must check both **warehouse access** and **permission to view reserved stock**. If a service account is used, restrict its privilege scope explicitly.

In multi-tenant systems, **model-generated arguments are not a principal**. The SDK `exchange` context may provide session info or metadata, which is not automatically equivalent to an authenticated end-user identity. Design authentication, authorization, and trusted identity propagation tailored to your transport and stack.

### Write Operations Require Extra Protections

When moving from `lookup_stock` to `reserve_stock` or `refund_payment`, add:

- Execution permission checks and tenant ownership checks on the resource.
- Business validation of limits, quantities, and current state.
- Idempotency keys or deduplication guards against client retries.
- Host-side confirmation when actions carry significant impact.
- Explicit outcome states: executed, rejected, in-progress, failed, or unknown due to timeout.

A timeout occurring **after the backend wrote data** does not mean the operation never ran. Never let the model conclude "it failed so retry" without verifying state.

## 9. Choosing a Transport for SDK-Registered MCP Servers

The tool registration API is **conceptually independent** of transport; major differences appear in startup configuration and lifecycle.

### STDIO

The MCP Client typically launches the Java program as a child process. The transport reads requests on `stdin` and writes MCP responses on `stdout`. Log lines, Spring Boot banners, or `System.out.println(...)` pollute stdout and break JSON-RPC framing. Configuration guidance:

- Disable banners when running under Spring Boot.
- Route logs to `stderr`; never use stdout for diagnostics.
- Grant the process minimal filesystem/environment privileges.
- Close the server/transport cleanly on application shutdown.
- Do not expect an independently spawned process to attach to the current pipe automatically.

### Streamable HTTP

The MCP Client sends JSON-RPC over an HTTP endpoint registered by the server/transport, such as `/mcp`. Additional concerns include:

- HTTP methods, `Content-Type: application/json`, and `Accept: application/json, text/event-stream` for POST per the Streamable HTTP contract.
- Sessions, protocol version negotiation, transport lifecycle, and SSE streaming capability.
- TLS, authentication, authorization, appropriate Origin checks, proxy routing, and timeouts.
- Concurrent connection limits and payload size limits.

Whether using STDIO or HTTP, **tool `McpSchema.Tool` metadata and JSON Schema must maintain a consistent contract** so MCP Clients can discover and invoke tools reliably.

## 10. Combining Direct MCP Java SDK with Spring Boot and Spring AI

There are two primary deployment models; choose one lead model to avoid overlapping responsibilities.

### Model A: Spring Boot Manages Services, MCP SDK Manages Server

```mermaid
flowchart TD
    BOOT["Spring Boot ApplicationContext"] --> SERVICE["InventoryService / Security"]
    BOOT --> CONF["MCP SDK configuration"]
    CONF --> SPEC["McpSchema.Tool + Tool Specification"]
    SERVICE --> SPEC
    SPEC --> SERVER["McpServer.sync/async(transport)"]
    SERVER --> CLIENT["External MCP Client"]
```

Here Spring Boot primarily handles dependency injection, configuration, logging, and lifecycle. Your code creates `McpServer` directly via the SDK. If you instantiate an MCP Server with `McpServer.sync(...)`, manage starter auto-configuration so you do not launch a second server or collide on the same HTTP endpoint.

This model shines when you need tight control over startup, tool metadata, or dynamic catalogs. In return, the team manages lifecycle, transport configuration, and security integration more explicitly.

### Model B: Spring AI MCP Server Starter Manages Server

In this model, Spring AI provides beans to publish tool callbacks, typically via `MethodToolCallbackProvider` and `@Tool` annotations. This is convenient for many Spring Boot apps.

If custom schemas are needed, inspect the callback APIs and registration mechanisms supported by **the starter in use**. Never copy a `McpServer.sync(...)` snippet into an app with server auto-configuration enabled without checking for conflicts.

### From Server to ChatClient

A Spring AI MCP Client can connect to the server over STDIO or HTTP, retrieve the tool list, and expose callbacks to `ChatClient`. The AI model uses the published metadata to decide tool calls.

Remember three independent decisions:

1. **Server publishes:** `lookup_stock` exists with a schema.
2. **Host permits:** is the chat session allowed to use `lookup_stock`?
3. **Server executes:** is the caller allowed to access that SKU/warehouse?

No step substitutes for another. Registering tools via the Java SDK does not bypass business authorization.

## 11. Testing the Tool Registration Contract via MCP Client

A Java builder succeeding at server creation does not prove the tool works. At least one integration pass from connection to handler is required.

| Test Case | Input / Action | Expected Result |
| --- | --- | --- |
| Initialize | MCP Client completes `initialize` with server. | Valid version negotiation and capabilities. |
| Catalog | Call `tools/list`. | Contains `lookup_stock`, accurate description, and published schema. |
| Required schema | Inspect `required`. | Includes `sku`; `warehouse` and `includeReserved` optional. |
| Enum | Inspect `warehouse` schema. | Only `HCM` and `HAN` per target contract. |
| Minimal valid call | `{"sku":"BOOK-01"}`. | Handler runs, defaults apply properly, returns result. |
| Full valid call | With `warehouse="HCM"`, `includeReserved=true`. | Result reflects caller permissions and business logic. |
| Missing field | `{}`. | Inventory not queried; safe input error. |
| Type mismatch | `{"sku":123}`. | No silent coercion; validation error. |
| Unknown enum | `{"sku":"BOOK-01","warehouse":"XYZ"}`. | Rejected before calling backend; no fallback warehouse. |
| Null value | `{"sku":"BOOK-01","warehouse":null}`. | Follows published schema; rejected if non-nullable. |
| Unexpected field | `{"sku":"BOOK-01","userId":"admin"}`. | Spoofed field ignored; rejected if schema forbids additional properties. |
| Unauthorized | Caller lacks access to warehouse `HAN`. | Denied at service even though request matches schema. |
| Missing tool | `tools/call` with `lookup_admin`. | Does not dispatch another tool; returns error per contract. |
| Backend error | InventoryService unavailable. | Safe execution error, no stack trace/credential leaked. |
| Catalog update | Server adds or removes tool via supported API. | Client notified/refreshed as supported; legacy tools handled per commitment. |
| Disconnect | STDIO process killed or HTTP dropped. | Host reports connection error, never mistakes it for tool output. |

### Test Scenario Ready for an Integration Test

```text
Given  MCP Server has lookupSpec registered via Java SDK
And    MCP Client connects over a supported transport

When   client completes initialize
And    calls tools/list
Then   response contains tool name = lookup_stock
And    inputSchema requires sku of type string
And    warehouse schema allows only HCM and HAN

When   client calls tools/call lookup_stock with {"sku":"BOOK-01"}
Then   handler queries accurately for the authenticated caller
And    returned result has valid CallToolResult shape

When   client calls with {"sku":"BOOK-01","warehouse":"XYZ"}
Then   handler rejects cleanly

When   client calls for an unauthorized warehouse
Then   inventory figures are not leaked
```

Also consider a **contract snapshot test** on `tools/list` covering critical public fields such as `name`, `inputSchema`, and data types. Snapshots do not replace behavioral tests: an unchanged schema can still hide a handler that changed the meaning of returned quantities.

## 12. Maintenance and Compatibility Across SDK/Tool Upgrades

Because the MCP Java SDK and Spring AI evolve on separate release tracks, verify two compatibility groups:

**Group 1 — Java programmatic API:** did builders/constructors change, which handler signature does `SyncToolSpecification` expect, did old/new `CallToolResult` shapes shift, how is JSON Schema built/serialized, did transport providers change initialization? This governs **building and running the server app**.

**Group 2 — public MCP contract:** is `lookup_stock` still named the same, did `required`/`properties` change, did any field change type or unit, did error reporting change, can older clients still send older payloads? This governs **connected applications**.

| Change | Typical Impact | How to Handle |
| --- | --- | --- |
| Java builder changed, public tool schema unchanged | Server code requires updates. | Run build and integration tests, keep contract snapshots. |
| Added optional `warehouse` | Usually backward-compatible if default keeps old semantics. | Test legacy clients sending only `sku`. |
| Renamed `sku` to `productId` | Breaks legacy requests. | Introduce a new tool or adapter keeping `sku`. |
| Changed `warehouse` enum removing `HAN` | Legacy clients may send rejected values. | Keep compatibility path or publish a new tool version. |
| Changed `available` from sellable to total including reserved | Breaks semantics despite valid JSON. | Introduce a new field/contract and migration path. |
| Removed a tool while clients cached catalog | Legacy clients fail calling old name. | Notify changes if supported; manage deprecation. |
| Switched STDIO to HTTP without supporting old path | Clients fail to connect. | Plan transport migration and test client/server pairs. |

Document constraints that cannot be seen from schema types alone, such as the meaning of `available`, warehouse permission criteria, per-call limits, and how "SKU not found" vs "not permitted to view" errors are distinguished. For breaking changes, introduce a clear v2 tool name and measured v1 deprecation plan rather than silently altering handler semantics.

## 13. Hands-On Exercise

You have a Spring Boot MCP Server using the MCP Java SDK to publish the **`search_catalog`** tool. The tool accepts:

- `query`: required string of 2 to 100 characters.
- `categories`: optional list, each element an enum of `BOOK`, `TOY`, or `DEVICE`.
- `limit`: optional integer from 1 to 20; default 10.
- `includeInactive`: optional boolean, only admin accounts may pass `true`.

Implement the following design:

1. Construct `McpSchema.Tool` using your API, building an `inputSchema` that fully specifies `type`, `required`, `enum`, `items`, `minimum`, and `maximum`.
2. Create a tool specification binding the schema to a handler; write business logic separated from the MCP callback.
3. Register the tool on a server created with `McpServer.sync(...)` and STDIO or Streamable HTTP transport.
4. Use an MCP Client to call `tools/list`, checking name and schema; then call `tools/call` with valid inputs, wrong types, and invalid enums.
5. Ensure `includeInactive=true` is rejected if the caller lacks permissions, even though the schema permits booleans.
6. Describe how to add `search_catalog_v2` if in the future `categories` needs to become a multi-level filter object; identify impacts on existing clients.
7. If choosing an async server, specify whether the backend supports non-blocking execution and how concurrency/timeouts are bounded.

**Completion Criteria:** the published schema matches the specification, the handler executes under the matching tool name, input/authorization errors are handled safely, and testing runs through an MCP Client rather than calling Java methods directly.

## Takeaways

**Registering tools via the MCP Java SDK programmatic API** consists of creating **`McpSchema.Tool` with an `inputSchema`**, binding metadata to a **handler** inside a **tool specification**, and registering the specification on **McpServer** using the appropriate transport. Its main advantage is explicit control over contracts and execution; in exchange, you take direct responsibility for validation, errors, permissions, lifecycle, and SDK API compatibility. Spring AI can consume this MCP Server through MCP Client and `ChatClient` without caring whether handlers came from annotations or the Java SDK. Always verify **`initialize` → `tools/list` → `tools/call`** against real client/server versions to confirm the entire path works.
