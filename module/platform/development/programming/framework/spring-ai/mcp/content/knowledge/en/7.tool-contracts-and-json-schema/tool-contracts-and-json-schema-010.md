# Maintaining Compatibility When Changing Tool Names, Parameters, and Outputs

## 1. Why Do MCP Tool Contracts Need Version Management?

In **Spring AI MCP**, an MCP Server can publish tools for consumption by multiple MCP Clients and AI applications. An assistant built with `ChatClient` may discover `get_order_status`, rely on the tool's description and JSON Schema to build arguments, and call it over the MCP protocol. As business requirements evolve, a seemingly minor tweak to a Java method can break existing clients or cause the model to pick the wrong tool.

For example, suppose a tool initially accepts `orderId` and returns `{ "status": "SHIPPED" }`. The engineering team wants to rename it to `track_order`, rename `orderId` to `orderCode`, and change the output to `{ "deliveryState": "IN_TRANSIT" }`. Even though the new names are cleaner, a client sending `orderId` to the old tool name will fail, and downstream code reading `status` will break.

This lesson belongs to the **Tool Contracts and JSON Schema Design** chapter. Its goal is to teach how to preserve compatibility when evolving **tool names, input parameters, JSON Schemas, and output payloads**, across the MCP Server, MCP Client, Spring service, and `ChatClient`.

After this lesson, you will be able to:

1. Identify which parts of a tool form the public contract that clients may depend on.
2. Distinguish backward-compatible changes, conditional changes, and breaking changes.
3. Use JSON Schema to specify inputs/outputs and diff versions.
4. Run legacy and new tools side by side using Spring AI `@Tool` and `ToolCallbackProvider`.
5. Plan controlled deprecation, client migration, and legacy tool removal.
6. Write test scenarios covering contracts, permissions, and tool-call errors over STDIO or HTTP.

## 2. What Makes Up a Tool Contract?

### 2.1. From MCP Discovery to Live Invocation

```mermaid
sequenceDiagram
    participant H as MCP Host / ChatClient
    participant C as MCP Client
    participant S as Spring AI MCP Server
    participant B as Spring Service
    H->>C: Prepare tool callbacks
    C->>S: tools/list
    S-->>C: name, description, inputSchema, outputSchema if present
    H->>C: Call get_order_status with orderId
    C->>S: tools/call(name, arguments)
    S->>B: Verify inputs and permissions, execute
    B-->>S: Business result
    S-->>C: Tool result / JSON-RPC error
    C-->>H: Result content for model/application
```

MCP tools are advertised via `tools/list`. A tool definition typically includes:

| Component | Example | Compatibility Impact |
|---|---|---|
| `name` | `get_order_status` | Key used by clients in `tools/call`; renaming prevents legacy clients from finding the tool |
| `description` | "Look up the current status of a permitted order" | Affects how LLMs select the tool, even when the schema stays unchanged |
| `inputSchema` | Object with `orderId: string`, `required: ["orderId"]` | Defines accepted argument shape |
| `outputSchema` (optional) | Object with `orderId`, `status` | Describes output structure for supporting clients; not all tools publish one |
| Business semantics | `SHIPPED` means handed off to carrier | Can break clients even while JSON still parses cleanly |
| Errors and access control | Order not found, unauthorized, timeout | Clients need to know when outputs are trustworthy or retryable |

A real contract also encompasses details that schemas cannot fully capture: currency units, time zones, ID normalization rules, not-found behavior, what data may be disclosed, and whether the tool has side effects.

### 2.2. Example Initial Tool Version

Here is an example of **a single element in a `tools/list` result**, not a full JSON-RPC response:

```json
{
  "name": "get_order_status",
  "description": "Look up the status of an order the caller is permitted to view",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Order ID, e.g., A123"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" },
      "status": {
        "type": "string",
        "description": "Business status code"
      }
    },
    "required": ["orderId", "status"],
    "additionalProperties": false
  }
}
```

`outputSchema` is an optional MCP capability, and how the framework generates/registers output schemas depends on the MCP SDK and Spring AI version. This example shows a **target contract** for compatibility analysis, rather than claiming every `@Tool` emits this exact schema automatically.

A client call may send this JSON-RPC payload:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": { "orderId": "A123" }
  }
}
```

Clients can receive tool output in `result.content` (such as text) and, on supporting servers, in `result.structuredContent` per the output contract. The **business payload** `{ "orderId": "A123", "status": "SHIPPED" }` is distinct from the full JSON-RPC response envelope. If legacy clients only read text content, switching solely to `structuredContent` without keeping the legacy format can break compatibility.

## 3. Change Matrix: Safe, Conditional, and Breaking

No single syntax check settles every compatibility question: clients may enforce strict validators, cache tool definitions, or depend on domain semantics outside the schema.

| Change | Initial Assessment | Cause / Condition |
|---|---|---|
| Fix typo in description while preserving meaning | Usually code-compatible | Must re-test whether the model still selects the right tool; descriptions guide the LLM |
| Add a new tool while keeping existing tools untouched | Usually compatible | LLM routing may shift with more tools; test prompt/tool selection |
| Add an **optional** parameter preserving old default | Usually compatible | Legacy requests stay valid and legacy semantics must remain intact |
| Add a **required** parameter | **Breaking** | Legacy requests omitting the new field get rejected |
| Rename, remove, or change parameter type | **Breaking** | Legacy client payloads no longer match JSON Schema |
| Narrow `enum`, length limits, or `pattern` | Potentially breaking | Previously accepted values may now be rejected |
| Widen inputs, e.g., accept an extra `enum` value | Usually compatible for legacy clients | Must still check internal handling, security, and LLM choice of the new value |
| Add an **optional** output field | Conditional | Safe if clients tolerate new fields; validators with `additionalProperties: false` may reject it |
| Remove, rename, or retype a used output field | **Breaking** | Legacy client parsers and business logic fail |
| Change returned status code set | Conditional or breaking | Clients matching closed `enum` values may fail on new codes |
| Switch from text to structured content and drop legacy text | Potentially breaking | Clients reading `content` lose their data |
| Change tool behavior from read-only to mutating | **Severe breaking change** | Alters permissions, approvals, and side effects; do not reuse the legacy contract |

**Example:** adding an optional `locale` parameter to `get_order_status` defaulting to `vi` when omitted is a backward-compatible **input** change if legacy requests stay valid and preserve legacy output semantics. However, changing output `status: "SHIPPED"` to `status: "Shipped"` on the same field can break conditional logic comparing against `"SHIPPED"`.

### 3.1. Three Dimensions of Compatibility to Distinguish

1. **Request compatibility:** are requests valid under the old contract still accepted by the new server?
2. **Response compatibility:** can legacy clients still parse and interpret outputs returned by the new server?
3. **Behavior compatibility:** does the tool preserve its promised meaning, side effects, permissions, units, and error rules?

For instance, changing a price from VND to thousands of VND still passes a JSON Schema `number` check, yet causes a severe contract bug because the value's meaning changed.

## 4. Using JSON Schema to Define Change Boundaries

### 4.1. `required`, `properties`, and `additionalProperties`

Consider the legacy `inputSchema`:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string", "minLength": 1 }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

A new revision adding display-language support can introduce an **optional** field:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "locale": {
      "type": "string",
      "enum": ["vi", "en"],
      "default": "vi",
      "description": "Language for status labels; omit to use vi"
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

Because `locale` is **not** in `required`, the legacy request `{"orderId":"A123"}` remains valid under the new schema. However, `"default": "vi"` is a JSON Schema **annotation**; it does not force every validator or MCP SDK to inject the default automatically. The server must handle the omitted field itself and default to `vi` to preserve legacy behavior.

Changing `required` to `["orderId", "locale"]` breaks legacy requests. Renaming `orderId` to `orderCode` while dropping the old field breaks every client still sending `orderId`, especially with `additionalProperties: false`.

### 4.2. Distinguishing Missing Properties, `null`, and Empty Strings

These three requests can carry different meanings:

```json
{ "orderId": "A123" }
```

```json
{ "orderId": "A123", "locale": null }
```

```json
{ "orderId": "A123", "locale": "" }
```

A `locale` schema with `type: "string"` and `enum: ["vi", "en"]` rejects both `null` and empty strings. If `null` must be permitted, declare it explicitly in the schema—such as `"type": ["string", "null"]`—while adjusting `enum`/rules and Java handling accordingly. **Optional does not mean nullable**.

### 4.3. JSON Schema Bounds Do Not Replace Business Checks

JSON Schema can express types, allowed values, lengths, or patterns, yet cannot verify whether the caller owns order `A123`, holds read permission, or can only cancel an order in an eligible state. Those checks live in Spring services and security layers.

Likewise, editing a schema does not guarantee Java methods enforce the contract accurately. Test both **the actual JSON sent by clients** and **the actual objects returned by Java/the server**. Never rely solely on IDE compilation or `@ToolParam` declarations.

### 4.4. Designing Consumer-Friendly `outputSchema`

A stable output revision should clarify:

| Rule | Recommended Representation | Purpose |
|---|---|---|
| Machine status code | `statusCode: "SHIPPED"` | Avoid branching logic on translated prose |
| Human display label | `statusLabel: "Shipped"` | Allow localization changes without altering codes |
| Update timestamp | `updatedAt: "2026-11-28T08:30:00Z"` | Clarify time zone and temporal comparisons |
| Identifier | `orderId: "A123"` | Correlate with the original query |
| Not-found result | Explicit error contract or well-defined status field | Avoid treating missing data as a valid business status |

Example `outputSchema` for a new tool version:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string" },
    "statusCode": {
      "type": "string",
      "description": "Stable status code for application logic"
    },
    "statusLabel": { "type": "string" },
    "updatedAt": { "type": "string", "format": "date-time" }
  },
  "required": ["orderId", "statusCode", "statusLabel", "updatedAt"],
  "additionalProperties": false
}
```

This schema illustrates the **new output shape**. Because v1 returned `status`, dropping `status` is a breaking change. Publish a differently named/versioned tool or keep emitting the legacy field during a transition period if client compatibility allows.

## 5. Strategies for Preserving Compatibility Across Renames and Contract Changes

### 5.1. Keep the Old Name for Safe Additive Extensions

When only adding an optional input field while preserving existing behavior and outputs, you can keep `get_order_status` so current clients keep working. Still, verify whether the model starts mis-supplying `locale` or formatting responses differently after description/schema updates.

**Never treat "same tool name" as proof of non-breaking changes.** Changing a Java method's semantics or renaming an output field still breaks clients even when `tools/list` returns the exact same `name`.

### 5.2. Version Tool Names for Breaking Changes

For incompatible changes, a transparent approach is publishing both side by side:

- `get_order_status_v1`: accepts `orderId`, returns `orderId` and `status` as before.
- `get_order_status_v2`: accepts `orderId` and optional `locale`, returns `statusCode`, `statusLabel`, and `updatedAt`.

Legacy clients keep calling `_v1`; updated clients switch to `_v2`. MCP **does not require** `_v1`/`_v2` suffixes on every tool; that is a team convention for managing major contract shifts. For an initially unversioned API, you can keep the original name as the v1 alias during transition.

### 5.3. Aliases and Adapters to Avoid Duplicating Business Logic

```mermaid
flowchart LR
    C1[Legacy MCP Client] -->|get_order_status| T1[Tool adapter v1]
    C2[New MCP Client] -->|get_order_status_v2| T2[Tool adapter v2]
    T1 --> S[OrderCatalogService<br/>shared business logic]
    T2 --> S
    S --> DB[(Order Data)]
    T1 --> O1[Response v1]
    T2 --> O2[Response v2]
```

Adapters differ in names, parameters, or DTOs, yet delegate to a single Spring service for authorization and lookup rules. This prevents business logic from drifting across versions. **Never create metadata-only aliases** without registering an actual server handler under that name; `tools/call` on an alias must be executed by the server.

### 5.4. Deprecation and Removal Timeline

There is no guaranteed universal `deprecated` attribute on `@Tool` behaving identically across every Spring AI/MCP release. You can note deprecation in tool descriptions and integration docs, yet deprecation still requires a **migration plan**:

1. Publish tool v2 with request/response migration examples.
2. Keep tool v1 active for an agreed window with client owners.
3. Measure v1 traffic by client or authorized identity.
4. Help teams update MCP Clients, tool callback configs, and LLM-guiding prompts.
5. Verify no clients still depend on v1 before removing it in a scheduled release.

With external hosts, account for clients that cannot upgrade immediately or cache `tools/list` aggressively. Abruptly deleting a tool can break workflows invisible to internal test suites.

## 6. Spring AI Example: Running Legacy and New Contracts in Parallel

### 6.1. Shared Business Service

This example uses mock data to focus on **tool compatibility**. The records and classes below can live in package `dev.example.orders` in a Spring Boot application using a Spring AI version supporting `@Tool` and `MethodToolCallbackProvider`.

```java
package dev.example.orders;

import java.util.Locale;
import java.util.Map;
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;

record OrderRecord(String orderId, String statusCode, String updatedAt) {}

@Service
class OrderCatalogService {
    private final Map<String, OrderRecord> orders = Map.of(
            "A123", new OrderRecord("A123", "SHIPPED", "2026-11-28T08:30:00Z"),
            "A124", new OrderRecord("A124", "PENDING", "2026-11-28T09:00:00Z")
    );

    OrderRecord findAuthorized(String rawOrderId) {
        if (rawOrderId == null || !rawOrderId.matches("A[0-9]{3}")) {
            throw new IllegalArgumentException("orderId must match format A123");
        }

        // Demo data has no user identity. In production,
        // authenticate and verify owner/tenant in the service.
        OrderRecord result = orders.get(rawOrderId);
        if (result == null) {
            throw new NoSuchElementException("Permitted order not found");
        }
        return result;
    }

    String label(String status, String rawLocale) {
        String locale = rawLocale == null ? "vi"
                : rawLocale.toLowerCase(Locale.ROOT);
        if (!locale.equals("vi") && !locale.equals("en")) {
            throw new IllegalArgumentException("locale must be vi or en");
        }
        return switch (status) {
            case "SHIPPED" -> locale.equals("vi")
                    ? "Đã bàn giao vận chuyển" : "Shipped";
            case "PENDING" -> locale.equals("vi")
                    ? "Đang chờ xử lý" : "Pending";
            default -> "Unknown";
        };
    }
}
```

Status codes and timestamps above are sample data, not real transactions. Permission checks are noted as a requirement when handling real user data; **never treat a model-supplied `orderId` as proof of ownership**.

### 6.2. Two MCP Tool Adapters with Distinct Outputs

```java
package dev.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record OrderStatusV1(String orderId, String status) {}
record OrderStatusV2(
        String orderId, String statusCode, String statusLabel, String updatedAt) {}

@Component
class OrderToolAdapters {
    private final OrderCatalogService catalog;

    OrderToolAdapters(OrderCatalogService catalog) {
        this.catalog = catalog;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up order status (legacy contract; "
                    + "prefer get_order_status_v2 for new integrations)"
    )
    public OrderStatusV1 getOrderStatusV1(
            @ToolParam(description = "Order ID, e.g., A123") String orderId) {
        OrderRecord order = catalog.findAuthorized(orderId);
        return new OrderStatusV1(order.orderId(), order.statusCode());
    }

    @Tool(
        name = "get_order_status_v2",
        description = "Look up order status code, label, and update timestamp; "
                    + "optional locale vi or en"
    )
    public OrderStatusV2 getOrderStatusV2(
            @ToolParam(description = "Order ID, e.g., A123") String orderId,
            @ToolParam(description = "Label language: vi or en", required = false)
                    String locale) {
        OrderRecord order = catalog.findAuthorized(orderId);
        return new OrderStatusV2(
                order.orderId(),
                order.statusCode(),
                catalog.label(order.statusCode(), locale),
                order.updatedAt());
    }
}
```

When `locale` is omitted, Java receives `null` if that version's binding represents omitted optional arguments as `null`; the service defaults to `vi`. Inspect the **live JSON Schema from `tools/list`** to confirm `locale` is absent from `required` and accepts `vi`/`en` properly. If your Spring AI version generates a different schema, adjust using your version's schema customization API.

Here the **v1 tool name stays `get_order_status`** so legacy clients need no reconfiguration. `get_order_status_v2` returns richer structured data. Both methods merely adapt inputs/outputs around the shared `OrderCatalogService`.

### 6.3. Registering the Provider for the MCP Server

```java
package dev.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMcpToolConfiguration {
    @Bean
    ToolCallbackProvider orderCallbacks(OrderToolAdapters adapters) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(adapters)
                .build();
    }
}
```

Use the MCP Server starter matching **STDIO, WebMVC HTTP, or WebFlux HTTP** and import a Spring AI BOM compatible with your project's Spring Boot and JDK versions. Because this snippet focuses on tool/service layers, Maven files, security configuration, transport settings, and the full application class are omitted. None of those choices alter the core principles of naming and contract management.

### 6.4. Verifying the Published Contract

After the MCP Client completes initialization and calls `tools/list`, verify that **both names** are present:

```text
get_order_status
get_order_status_v2
```

Next, invoke each tool with `tools/call`:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": { "orderId": "A123" }
  }
}
```

Expected v1 business payload:

```json
{ "orderId": "A123", "status": "SHIPPED" }
```

Tool v2:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "get_order_status_v2",
    "arguments": { "orderId": "A123", "locale": "vi" }
  }
}
```

Expected v2 business payload:

```json
{
  "orderId": "A123",
  "statusCode": "SHIPPED",
  "statusLabel": "Đã bàn giao vận chuyển",
  "updatedAt": "2026-11-28T08:30:00Z"
}
```

Both outputs above represent **expected business payloads**, not a claim that the SDK returns them directly at the JSON-RPC top level. When testing, extract data from `result.content` or `result.structuredContent` according to your MCP SDK version's actual format.

## 7. Compatibility with `ChatClient` and Different MCP Clients

### 7.1. LLMs Select Tools Using Name, Description, and Schema

In a Spring AI application, `ChatClient` can receive tool callbacks wired from an MCP Client. The model sees tool names, descriptions, and parameters, and proposes matching calls. Therefore, when publishing v1 and v2 side by side, decide **which tools appear in each assistant's toolset**.

For example, a migrated assistant should receive only v2 so the model does not alternate unpredictably between v1 and v2, while legacy assistants continue using v1 until upgraded. Control this in your host/MCP tool callback wiring using your Spring AI version's APIs; never blindly feed every callback into a single `ChatClient`.

### 7.2. Discovery Caching and Tool-List Updates

An MCP Client may cache discovered tools for a session. If the server enables tool-list change notifications, it can emit `notifications/tools/list_changed`; supporting clients refresh discovery via SDK mechanisms. However, **never assume** every client listens to notifications or updates callbacks instantaneously.

Therefore, when deploying v2 or retiring v1:

- Test whether clients reload `tools/list` on reconnect/restart or upon receiving supported notifications.
- Evaluate tool-callback cache lifetimes against server versions.
- Test both already-running clients from before the rollout and newly started clients.
- To minimize disruption, keep both versions running while hosts have not yet refreshed discovery.

### 7.3. Same Contract, Different Transport

Switching an MCP Server from **STDIO** to **Streamable HTTP** requires clients to update transport, endpoint, and authentication settings, yet **does not require changing tool names or JSON Schemas**. Conversely, keeping the same transport does not guarantee tool API compatibility.

Run contract tests at the `tools/list`/`tools/call` level over the actual transport. HTTP status codes, JSON-RPC errors, and tool results with `isError` represent distinct error layers; test all of them so clients never confuse "order not found" with "MCP connection failed."

## 8. Safe Contract-Change Workflow in Projects

### 8.1. Recommended Workflow

```mermaid
flowchart TD
    A[Propose tool change] --> B[Capture tools/list snapshot and v1 call samples]
    B --> C[Compare input/output schemas and semantics]
    C --> D{Breaking for current clients?}
    D -->|No| E[Extend compatibly, keep name]
    D -->|Yes| F[Create v2, keep v1 adapter]
    E --> G[Contract tests + tool routing tests]
    F --> G
    G --> H[Canary rollout with representative clients]
    H --> I[Monitor calls and errors by tool name]
    I --> J{Ready to retire v1?}
    J -->|Not yet| I
    J -->|Yes| K[Announce and remove v1 on published schedule]
```

Concrete steps:

1. **Record the current contract:** tool name, description, input schema, output schema if present, sample requests/responses, error codes, and access controls.
2. **Classify the change:** check whether any client reads the affected fields or validates shapes strictly.
3. **Choose a strategy:** keep the name with compatible extensions, or publish a separate v2 tool/alias.
4. **Keep the Spring service unified:** both legacy and new adapters share validation, authorization, and execution logic.
5. **Verify live tool outputs:** go beyond JSON Schema diffs—inspect `content`, `structuredContent`, error shapes, and data semantics.
6. **Test with `ChatClient`:** verify the model picks the right tool, builds valid arguments, and never hallucinates answers when tools fail.
7. **Roll out gradually:** track remaining v1 callers, schema error rates, and business error rates; confirm v1 removal breaks no workflows.

### 8.2. Example Migration Plan from v1 to v2

| Phase | Server Side | Client Side | Exit Criterion |
|---|---|---|---|
| Preparation | Capture v1 schema snapshot and live results | Identify all hosts calling v1 | Repeatable v1 test suite ready |
| Publication | Add v2 while keeping v1 | Legacy hosts continue calling v1 | Both tools work with proper authorization |
| Migration | Monitor v1/v2 usage | Updated hosts use v2; update parsers/prompts | Zero v2 contract errors in tests and logs |
| Deprecation notice | Mark v1 deprecated in docs/description | Client owners schedule upgrades | Timeline agreed and acknowledged by teams |
| Removal | Remove v1 in planned release | All hosts migrated to v2 | Zero critical v1 traffic during observation window |

## 9. Contract Testing and Error Handling Across Versions

### 9.1. Minimum Test Matrix

| Test Case | Input / Event | Expected Result |
|---|---|---|
| Legacy discovery | `tools/list` after adding v2 | `get_order_status` still present with legacy input schema |
| Legacy client calls v1 | `get_order_status({"orderId":"A123"})` | Succeeds; returns `status: "SHIPPED"` as promised |
| Call v2 omitting optional | `get_order_status_v2({"orderId":"A123"})` | Valid; service defaults `locale=vi` |
| Call v2 with optional | Pass `locale: "en"` | Returns stable `statusCode` and English label |
| Missing required argument | Omit `orderId` | Rejected by schema/validation; query does not run |
| Disallowed parameter value | Pass `locale: "fr"` | Rejected or returns clear input error |
| Unknown tool name | Call `track_order` before published | Unknown-tool error; never routes to another tool |
| Strict v1 output check | v1 consumer uses legacy parser/schema | Zero unexpected field or semantic changes |
| Data not found | Valid `orderId` that does not exist | Proper business error/outcome; never invents status |
| Authorization failure | Tenant A user queries Tenant B order | Server denies access without leaking data |
| Cached tool discovery | Client running prior to v2 deploy | Refresh/reconnect path discovers v2 |
| Network failure mid-call | STDIO/HTTP connection closes | Classified as transport error; does not assume unexecuted |
| LLM picks wrong version | Both tools visible in `ChatClient` | Host restricts visible tools and runs routing tests |

### 9.2. Contract Snapshots Over Java-Only Checks

In practical test suites, store a **normalized snapshot** of `tools/list` as a project test fixture. Compare JSON structurally after stripping irrelevant volatile metadata. Whenever diffs appear in `name`, `required`, `type`, `enum`, `additionalProperties`, or `outputSchema`, assess compatibility impact before approving.

Avoid raw character-by-character JSON string comparisons: object key order is insignificant in JSON, and SDK updates may reorder keys or refine descriptions. Structural and semantic checks are far more valuable than naive text diffs.

### 9.3. Consumer-Driven Testing

A server-side test suite proves `tools/call` works, not that live MCP Clients remain compatible. Ask client owners to share sample requests, output-parsing logic, and error-handling expectations so you can test them before upgrades.

Specifically for `ChatClient`, test natural-language prompts too:

> "What is the status of order A123? Briefly explain in Vietnamese."

The updated assistant should pick v2 and rely on the returned `statusCode` and `statusLabel`. When the service denies access or errors, the model must report that the status could not be checked rather than guessing the order was delivered. For legacy assistants, verify they still invoke v1 and read `status`.

### 9.4. Contract Errors vs. Protocol Errors and Business Errors

| Error | Common Symptom | Handling |
|---|---|---|
| Tool not found | `tools/call` references an unpublished `name` | Refresh discovery, use exact published name, or update client |
| Input schema mismatch | Missing `required`, wrong `type`, invalid `enum` | Fix client/schema or use v1 adapter; never disable validation |
| Output schema mismatch | Client cannot find `status` or sees wrong type | Keep v1 response/adapter; migrate client to v2 with tests |
| Business error | Order missing, unauthorized | Return appropriate business error/result; never leak data |
| Transport error | HTTP timeout, STDIO process crash | Check connection/session state; retry based on tool properties |
| Duplicate write submission | Client retries after timeout when prior request succeeded | Use idempotency key and reconcile state in service |

Adding a version suffix to a tool name **does not replace** idempotency, transaction, or authorization policies. When turning a read tool into a write tool, create a separate contract and enforce approval boundaries.

## 10. Operational Rules and Hands-On Exercise

### 10.1. Rules for Durable Contract Design

- Name tools after clear business actions; avoid renaming once clients depend on them.
- Explicitly describe parameters, outputs, and side effects; avoid cramming unrelated tasks into one tool.
- Use stable machine codes for logic; put localized prose in separate fields.
- Model `required`, optionality, nullability, and defaults accurately; do not rely on annotations alone.
- Document units, time zones, ID formats, not-found behavior, and error rules.
- For breaking changes, preserve legacy tools behind adapters on a clear migration schedule.
- Track error metrics by tool name and version; keep sensitive data and tokens out of logs.
- Treat the LLM as an argument proposer; Spring services must enforce permissions before returning data or mutating state.

### 10.2. Exercise: Upgrading a Tool Without Breaking Legacy Clients

Suppose `get_order_status` is running on a Spring AI MCP Server returning v1 outputs. Complete these steps:

1. Capture and document the input/output schemas used by legacy clients alongside a real `tools/call` sample.
2. Add `get_order_status_v2` with optional `locale` and outputs `statusCode`, `statusLabel`, and `updatedAt` as illustrated.
3. Keep `get_order_status` returning exact legacy outputs, backed by the shared `OrderCatalogService`.
4. Register both methods via `MethodToolCallbackProvider` and inspect `tools/list`.
5. Test both versions with `A123`, malformed IDs, non-existent IDs, and `locale: "fr"`.
6. Test via an MCP Client over STDIO or HTTP; if using `ChatClient`, configure legacy assistants to see v1 and new assistants to see v2 where your Spring AI version supports tool filtering.
7. Record v1/v2 call counts, verify discovery refresh behavior, and draft criteria for retiring v1.

| Acceptance Criterion | Evidence |
|---|---|
| v1 remains unbroken | v1 client calls the same name and receives the expected `status` field |
| v2 exposes a real new contract | `tools/list` publishes new name/schema; `tools/call` returns v2 data |
| Optional fields behave properly | Omitting `locale` succeeds and yields Vietnamese labels |
| Data and errors stay accurate | Invalid arguments are rejected; status codes are never translated into other codes |
| Centralized business logic | Both adapters share the same service and authorization policy |
| Rollout plan exists | Deprecation schedule documented, legacy client tested, and v1 usage monitored |

In Spring AI MCP, **tool compatibility is a commitment between the server and every consuming client**. JSON Schema helps express structure, yet true compatibility also depends on tool names, output contents, errors, permissions, and how `ChatClient` selects tools. Keeping adapters for legacy contracts, publishing new versions when needed, and testing both sides enables safe upgrades as your AI ecosystem grows.
