# Designing Text Content, Structured Data, and Resource Links in Tool Results

## 1. The Problem: One Tool, Multiple Ways to Return Results

In the **SPRING_AI_MCP** module, the Model Context Protocol (MCP) lets AI applications access **tools**, **resources**, and **prompts** through a unified protocol contract. Spring AI can expose tools from an MCP Server or adapt tools from an MCP Client into `ToolCallback` instances for a `ChatClient` to invoke during a conversation.

However, good tool design does not stop at naming and defining parameters. **Return payloads** must also be designed so Clients, Hosts, and AI models use them for the right purpose. The same query—"What is the status of order DH-2048?"—may require three distinct result forms:

- **Text (`text`)**: a concise description for users, such as "Order is in transit, updated at 15:30."
- **Structured data (`structuredContent`)**: deterministic fields like `orderId`, `status`, and `updatedAt`, suitable for schema validation, business logic, and UI rendering.
- **Resource link (`resource_link`)**: a URI pointing to an invoice or large report accessible through a dedicated resource-reading flow, avoiding stuffing entire payloads into the tool result.

For instance, `ChatClient` benefits from a human-readable summary, while a shipment-tracking workflow needs a stable status code to decide whether to send a notification. If the Server returns only vague prose, the application is forced to "guess" fields. If the Server embeds a huge PDF inside a string, the model burns tokens and the Host struggles to enforce data scope.

This lesson in the **Tool Contracts and JSON Schema Design** chapter guides you through choosing result content types, declaring `outputSchema`, handling resource links, distinguishing tool errors from protocol errors, and contract-testing Spring AI integrations.

## 2. Understanding the Three Layers of an MCP Result

In a standard tool-calling flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / Spring AI ChatClient
    participant M as AI model
    participant C as MCP Client
    participant S as MCP Server
    participant D as Order Service
    U->>H: Status of DH-2048 and invoice?
    H->>M: Question + permitted tool descriptions
    M-->>H: Proposes calling orders.lookup
    H->>C: ToolCallback with arguments
    C->>S: JSON-RPC tools/call
    S->>D: Check permissions and look up
    D-->>S: Status + invoice URI
    S-->>C: CallToolResult
    Note over S,C: content[text, resource_link] + structuredContent
    C-->>H: Mapped tool result
    H->>M: Appropriate result context
    M-->>H: Response
    H-->>U: Status and instructions to access invoice
```

On the MCP Server side, a **`tools/call` result** typically takes the shape of a `CallToolResult`. Separate these layers clearly:

| Layer | Component | Purpose |
| --- | --- | --- |
| **Protocol envelope** | JSON-RPC `jsonrpc`, `id`, `result`, or `error`. | Matches responses to requests and reports method/protocol-level errors. |
| **Tool result content** | `result.content` as an array of content blocks. | Holds text, resource links, and other MCP-supported content types. |
| **Structured result data** | `result.structuredContent` when supported by version/SDK. | Holds a **JSON object** directly consumable by machines, optionally constrained by `outputSchema`. |
| **Tool execution state** | `result.isError` if present. | Signals that the tool suffered an execution failure the Host/model must recognize. |

**Do not conflate `content` and `structuredContent`.** `content` is an **array of content blocks** with various `type` values; `structuredContent` is a **top-level JSON object on the result**. A Server can supply both, though older and newer Clients may consume them differently.

Beyond `text`, the protocol can carry **image**, **audio**, or **embedded resource** blocks depending on protocol version and SDK support. This lesson focuses on the three options covering the majority of enterprise tool needs: text, structured data, and resource links.

## 3. Input Data and Output Data Are Two Separate Contracts

When a Server publishes a tool via `tools/list`, the tool typically exposes `name`, `description`, and `inputSchema`; MCP versions supporting structured outputs can also publish `outputSchema`.

- **`inputSchema`** validates **arguments sent by the Client** to `tools/call`.
- **`outputSchema`** describes the **structured result object** published by the Server after execution.
- **`content`** carries content blocks for Clients/Hosts/models to read; having an `outputSchema` does not mean every text block automatically conforms to that schema.
- **`isError`** separates tool execution failures from successful results; error contracts must be designed explicitly.

Example of an order lookup tool with required `orderId` input and an output containing status, update timestamp, and an invoice-availability flag:

```json
{
  "name": "orders.lookup",
  "description": "Look up an order the caller is authorized to view",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Order ID"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string"
      },
      "status": {
        "type": "string",
        "enum": ["PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
      },
      "updatedAt": {
        "type": "string",
        "format": "date-time"
      },
      "hasInvoice": {
        "type": "boolean"
      }
    },
    "required": ["orderId", "status", "updatedAt", "hasInvoice"],
    "additionalProperties": false
  }
}
```

This is an **illustrative tool entry** inside `tools/list`, not a full JSON-RPC response. `outputSchema` must be emitted by the Server SDK under an MCP version that supports it. If your project targets an older version, verify support before relying on it.

**JSON Schema verifies shape, not factual truth.** For example, a syntactically valid `updatedAt` timestamp might still hold an inaccurate value for the order; a valid `orderId` might still belong to another user. The Server must enforce authentication, authorization, and business rules independently.

## 4. Text Results: When Is `type: "text"` Appropriate?

An MCP text block is typically formatted as:

```json
{
  "type": "text",
  "text": "Order DH-2048 is in transit. Updated at 15:30."
}
```

It can appear inside `result.content` of a `tools/call` response:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order DH-2048 is in transit."
      }
    ],
    "isError": false
  }
}
```

Text is appropriate when:

1. The output is primarily meant for **the model to read, summarize, or phrase** for a user.
2. Content is short and downstream code does not need to parse individual fields.
3. The information is inherently textual, such as explanations, summaries, or notes.
4. Compatibility is required with MCP Clients that only render `content`.

However, plain text is a weak contract when tools return values that code must distinguish reliably. Strings like `"In transit"`, `"On the way"`, and `"IN_TRANSIT"` may refer to the same state while breaking automated logic. In such cases, add **`structuredContent`** with explicit status enums.

### 4.1. Writing Reader-Friendly Text

A good text block concisely states key results, units, time zones where relevant, and notable caveats. Avoid huge strings, embedded binaries, debug logs, stack traces, and sensitive data.

Poor example:

```text
OK DH-2048 1 1732800000 0
```

Clearer example:

```text
Order DH-2048 is currently in transit (IN_TRANSIT), updated
2026-11-28T08:30:00Z. An invoice is available upon authorization.
```

Still, if code consumes this data programmatically, **do not parse this sentence to extract status**; use `structuredContent` when supported.

## 5. `structuredContent`: Machine-Processable Output

When supported by the MCP version, `structuredContent` lets a tool result include a **JSON object** conforming to its declared `outputSchema`.

Example result payload for a lookup call:

```json
{
  "structuredContent": {
    "orderId": "DH-2048",
    "status": "IN_TRANSIT",
    "updatedAt": "2026-11-28T08:30:00Z",
    "hasInvoice": true
  },
  "isError": false
}
```

These fields carry explicit domain semantics: `status` uses a controlled value set; `updatedAt` uses a time-zoned timestamp format; `hasInvoice` is a boolean, not the string `"true"`.

Benefits:

- UIs can render status badges directly by code without asking an AI model to infer them.
- Applications can validate against `outputSchema` to detect Server contract violations.
- Backends can apply crisp rules such as `status === "DELIVERED"`.
- When multiple Clients share the same Server, schemas help govern compatibility.

**Limitation:** `structuredContent` only solves data shape. It does not automatically prevent unauthorized access, sanitize prompt injection, guarantee factual accuracy, or ensure idempotent execution.

### 5.1. Combining `structuredContent` with `content` for Compatibility

To remain compatible with Clients that only understand `content`, for tools returning structured output the MCP specification recommends **also returning the serialized JSON in a `TextContent` block**.

A successful `CallToolResult` can include both structured data and matching text:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:30:00Z\",\"hasInvoice\":true}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:30:00Z",
      "hasInvoice": true
    },
    "isError": false
  }
}
```

In this example, **`content[0].text` is a string containing JSON**, whereas **`structuredContent` is the actual JSON object**. Both must agree. If text says `DELIVERED` while `structuredContent` says `IN_TRANSIT`, the Host cannot know which to trust; that is a **contract defect** to fix on the Server.

You do not need to cram every `resource_link` or document body into that JSON string. When also returning resource links, keep link metadata and machine-readable data clearly separated by contract.

### 5.2. Precautions When Declaring `outputSchema`

| Schema Component | Example | Questions to Answer |
| --- | --- | --- |
| `type` | `object`, `string`, `number`, `boolean`, `array` | Are JSON types preserved consistently during serialization? |
| `required` | `["orderId", "status"]` | If a field is missing, should the Client reject the result? |
| `enum` | `["PENDING", "IN_TRANSIT"]` | Will values remain stable across versions? |
| `format` | `date-time` | Which UTC/offset convention is used, and does the active validator check format? |
| `additionalProperties` | `false` | Will adding a new field break existing Clients? |
| `items` | Schema for an array element | Do all list elements share the same structure? |
| `minimum`, `maximum` | Bounds on quantities, currency | Are units and numeric types consistent? |
| `description` | Explains field semantics | Are field names clear enough for contract consumers? |

If the Server declares `additionalProperties: false`, adding a field to `structuredContent` may trigger validation errors on Clients enforcing the older schema. To evolve contracts safely, maintain a versioning policy and test against live Clients.

Some JSON Schema validators treat `format` as informational unless format validation mode is enabled. Therefore, the Server must still enforce timestamp formatting, units, and business invariants itself.

## 6. Resource Links: Pointing to Data to Read Separately

### 6.1. A Resource Link Is a `content` Type

A **resource link** indicates a resource related to the tool result, typically carrying `uri`, `name`, and optional `description` or `mimeType` depending on the MCP version.

Example:

```json
{
  "type": "resource_link",
  "uri": "docs://orders/DH-2048/invoice",
  "name": "Invoice DH-2048",
  "description": "Order invoice requiring authorization before reading",
  "mimeType": "application/pdf"
}
```

This link can sit as an element in `result.content` alongside a text block. **It is not the PDF bytes themselves**, nor is it automatically a downloadable URL understood by every app. The URI may use a Server-defined scheme; Clients must access the resource through a supported mechanism and **must never take an arbitrary URI and fire unintended HTTP requests**.

### 6.2. Resource Links vs. Embedded Resources

| Return Approach | Result Shape | When Appropriate | Trade-offs |
| --- | --- | --- | --- |
| **TextContent** | `{"type":"text","text":"..."}` | Summaries, explanations, short facts. | No strict machine schema if text-only. |
| **Structured content** | `result.structuredContent = { ... }` | Statuses, metrics, data requiring exact handling. | Requires SDK/version support and schema upkeep. |
| **Resource link** | `{"type":"resource_link","uri":"...","name":"..."}` | Large files or reports users open on demand. | Must manage URI resolution, read permissions, and broken-link errors. |
| **Embedded resource** | `{"type":"resource","resource":{"uri":"...","text":"...","mimeType":"..."}}` or `blob` per protocol. | Resource content needed immediately inside the result. | Increases response size and Host data processing load. |

**Resource links and embedded resources are not interchangeable.** An embedded resource carries resource content inside the response; a resource link carries only metadata so the Client can fetch or present an approved path as designed by the application.

For links returned from tools, **do not assume they always appear in `resources/list`**. If the Server supports `resources/read` for that URI, the Client can invoke it per contract; otherwise, an explicitly published and authorized retrieval path is required. Never assume every URI is readable via `resources/read` or HTTP.

### 6.3. When to Switch from Text/Blob to a Resource Link

- Output is a PDF, large dataset, multi-page report, or downloadable artifact fetched on demand.
- The model only needs **metadata or a summary**, not the full payload.
- The resource requires separate read-time authorization, expiration policies, or tenant scoping.
- Caching, pagination, resource versioning, or on-demand streaming is needed.

For instance, instead of returning a 50 MB PDF as base64 inside `content`, the Server can return a `resource_link` with a clear description. However, the Client must have an authorized retrieval path and be ready to display "Unable to open invoice" if permissions changed or the resource expired.

## 7. Designing a Composite Result: Text + `structuredContent` + Link

Suppose `orders.lookup` returns order status and a reference to its invoice. A success contract can look like this:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:30:00Z\",\"hasInvoice\":true}"
      },
      {
        "type": "resource_link",
        "uri": "docs://orders/DH-2048/invoice",
        "name": "Invoice DH-2048",
        "mimeType": "application/pdf",
        "description": "Invoice document, requires separate access authorization"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:30:00Z",
      "hasInvoice": true
    },
    "isError": false
  }
}
```

This JSON-RPC payload **illustrates the result structure**, not a literal response from one specific Spring AI SDK build. Consistency rules:

1. `structuredContent` validates against the `outputSchema` published by the Server.
2. The JSON string in `TextContent` matches the structured values, supporting Clients that do not yet read `structuredContent`.
3. `resource_link.uri` has a clean format and meaning, never carrying access tokens.
4. `hasInvoice: true` indicates the related resource **exists in business terms**, not that every user is permitted to read it.
5. The Server publishes the link only if policy allows revealing the document's existence; reading its contents must re-check authorization.

### 7.1. Keep the Two Objects Distinct

`structuredContent` holds values for application logic, such as **status codes**. `resource_link` describes an accessible resource; it lives in `content` and is **not** a mandatory member of the output schema. If the Host renders a "View Invoice" button, show it only when a valid link is received and access policies are honored.

### 7.2. Designing for Multiple Documents

A single tool call can return multiple `resource_link` blocks in `content`. Each link needs a distinguishing name, MIME type, and sufficient description for users to choose. If there could be hundreds of documents, consider paginated tools or resource discovery rather than returning a massive `content` array.

If resources are versioned, establish either a stable URI, versioned URIs, or explicit revision metadata. Never silently swap out invoice contents behind a link while the Client displays stale metadata without cache/refresh rules.

## 8. Working with Spring AI: From `@Tool` to MCP Result

### 8.1. Returning Clear Java Types

In a Spring AI MCP Server, tools can be declared with `@Tool` and registered via `ToolCallbackProvider`. Java example:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMcpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }

    @Bean
    OrderTools orderTools(OrderService service) {
        return new OrderTools(service);
    }

    record OrderLookupResult(
            String orderId,
            String status,
            String updatedAt,
            boolean hasInvoice) {
    }

    static class OrderTools {
        private final OrderService service;

        OrderTools(OrderService service) {
            this.service = service;
        }

        @Tool(description = "Look up the status of an order the caller is permitted to view")
        public OrderLookupResult lookup(String orderId) {
            return service.lookupVisibleOrder(orderId);
        }
    }
}
```

This illustrates code organization rather than a runnable standalone app: `OrderService` is assumed to exist and return `OrderLookupResult` after verifying caller permissions. In production Java code, adapt visibility, types, and identity resolution to your Spring AI version and runtime.

Returning a `record` or DTO gives your application **control over Java-layer data structure**, yet **does not guarantee** every Spring AI release automatically publishes `outputSchema` or places the DTO into `structuredContent`. Serialization and mapping from `ToolCallback` to MCP `CallToolResult` depend on your **Spring AI / MCP Java SDK version**.

To emit exact `structuredContent` and `resource_link` blocks like the JSON examples above, use the tool result builders or MCP Server SDK APIs **supported by that specific release**. Inspect your version's `CallToolResult` API, resource-link content types, and structured-output options rather than treating a plain string `"resource_link"` as an MCP resource link.

### 8.2. Publishing Schemas and Type Mapping

With Java DTOs, explicitly verify type mappings:

| Business Type | Desired JSON | Notes |
| --- | --- | --- |
| `String orderId` | `"orderId": "DH-2048"` | Validate order ID format. |
| `String status` or enum | `"status": "IN_TRANSIT"` | If enum, keep code values stable. |
| `Instant updatedAt` or standard UTC string | `"updatedAt": "2026-11-28T08:30:00Z"` | Verify serialized format. |
| `boolean hasInvoice` | `"hasInvoice": true` | Never serialize as `"true"`. |
| Resource reference URI | `content[].type = "resource_link"` | Check SDK mapping and access controls. |

When a Server returns a DTO with an `outputSchema`, test the **serialized JSON**, not merely Java compilation. JSON Schema keywords like `format: date-time` are not checked semantically by every validator.

### 8.3. Does the `ChatClient` Host See Every Part?

Spring AI's `ChatClient` communicates with the model. When wired to an MCP Client, discovered tools are converted into `ToolCallback` instances for tool calling. However:

- How `content`, `structuredContent`, and `resource_link` blocks map into `ToolCallback` results **can differ across versions**.
- Do not assume the model sees raw JSON or full link metadata if an adapter extracts only text.
- If the Host needs to govern document rendering or schema checks, maintain a strongly typed result-handling layer in the application.
- If a Client/adapter does not support a newer content type, the Host should handle or surface an appropriate notice rather than silently treating the content as read.

Recommended Host processing flow:

```mermaid
flowchart TD
    A[MCP Client receives CallToolResult] --> B{Is isError true?}
    B -->|Yes| C[Handle tool error safely]
    B -->|No| D{Is structuredContent supported?}
    D -->|Yes| E[Validate outputSchema and process DTO]
    D -->|No| F[Read text content per compatibility policy]
    E --> G[Inspect resource_link separately]
    F --> G
    G --> H[Display/access only authorized links]
    H --> I[Pass appropriate summary to ChatClient]
```

This diagram shows **recommended application logic**, not a hardcoded internal flow across every Spring AI starter.

## 9. Layer-Appropriate Tool Errors and JSON-RPC Errors

A tool call can fail for protocol reasons or business reasons:

| Failure | Layer | Appropriate Representation |
| --- | --- | --- |
| Malformed JSON-RPC, unknown method | MCP/protocol layer. | Return JSON-RPC `error` per spec. |
| Unknown tool name / invalid request | MCP Server/dispatcher. | Return protocol error per SDK contract. |
| Valid tool call, backend lookup fails | Tool execution. | `CallToolResult` with `isError: true` when supported. |
| Missing order view permission | Auth/authorization. | Block at transport or business layer; avoid leaking data. |
| Invoice link gone when reading | Resource-reading layer. | Return resource-read error; never report tool load succeeded. |
| Tool JSON fails `outputSchema` | Output contract. | Treat as contract violation; fix Server and handle error in Client. |

Example of a tool error result due to temporary backend unavailability:

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to look up order status right now. Please try again later."
      }
    ],
    "isError": true
  }
}
```

**Never** return `isError: false` while burying an ambiguous failure message inside a `status` field; Clients may mistake it for success. Similarly, never return `structuredContent` populated with fake success values when the operation did not complete.

For sensitive failures—such as an order owned by another user—the Server should use a response that neither leaks data nor confirms the existence of the unauthorized order. Keep internal diagnostic logs separate from Client-facing messages.

### 9.1. Partial Results and Side-Effecting Operations

If a tool generates a report and fails while creating the resource link, a real backend job may already exist. The contract should distinguish `PENDING`, `FAILED`, `COMPLETED`, and a job ID in structured data, or expose a dedicated status-check tool. Never retry creation operations without knowing whether the previous attempt succeeded. Use an **idempotency key** and verify state when needed.

## 10. Data Safety and Access Control for Resource Links

Tool output is **external input relative to the Host**, even when the Server belongs to the same organization. The protocol layer does not guarantee text is benign or URIs are safe to dereference.

1. **Authorize before returning content:** include only fields and links the caller is permitted to know; avoid leaking another tenant's order IDs or internal paths.
2. **Re-authorize when reading resources:** permissions may expire between `tools/call` and `resources/read`; never rely solely on possession of a URI.
3. **URIs are not credentials:** avoid embedding Bearer tokens, API keys, or session IDs in query strings or link paths.
4. **Block dangerous URIs:** the Host must not blindly open arbitrary schemes such as `file:`, `http:` to internal IPs, or SSRF-prone URIs. Enforce allowlists, routes, and application-controlled policies.
5. **Bound payloads:** cap link counts, text block sizes, field counts, and verbosity to prevent token, bandwidth, or memory exhaustion.
6. **Treat text as untrusted data:** document contents may contain prompt injections; `ChatClient` must not elevate them to system instructions.
7. **Redact sensitive data in logs:** avoid logging invoices, customer PII, tokens, or full `structuredContent` unnecessarily.
8. **Verify actual MIME types:** `mimeType` is advisory metadata, not proof that a file is safe or matches its declared format.

For example, if a resource link points to a document the user lacks permission to open, the Host must handle denial gracefully. **Never present an internal link as a guarantee that the document will open.**

## 11. Compatibility and Managing Contract Evolution

### 11.1. Keep Business-Meaningful Fields Stable

Suppose v1 returns:

```json
{
  "orderId": "DH-2048",
  "status": "IN_TRANSIT"
}
```

After an upgrade, the Server adds `deliveryWindow`. This addition can **break older Clients** if the prior `outputSchema` set `additionalProperties: false` and Clients validate strictly. Likewise, changing `status` from `"IN_TRANSIT"` to `{"code":"IN_TRANSIT"}` is incompatible without versioning.

When revising contracts, evaluate together:

- Adding/removing required fields, JSON types, enums, and timestamp formats.
- Renaming tools, fields, or shifting field semantics.
- Whether `outputSchema` changes cause older Clients to reject `structuredContent`.
- Whether new content types prevent older Clients from rendering `resource_link`.
- Changes to URI schemes, resource-read policies, and permissions.
- Whether MCP/SDK versions support structured results, output schemas, or new content blocks.

For breaking changes, consider a new tool such as `orders.lookup_v2`, versioned contracts, or explicit capability negotiation. Never "silently" alter result shapes and expect the model to guess.

### 11.2. Compatibility with Text-Only Clients

When returning structured output, provide serialized JSON inside `TextContent` if recommended by your protocol version to support Clients that do not yet read `structuredContent`. When a legacy Client only reads text:

1. It can still receive useful content.
2. Yet the application must not assume plain prose replaces strict validation.
3. Resource links may be unsupported by legacy Clients; the Host needs graceful degradation.
4. If a business feature strictly requires structured content, verify actual version/capabilities rather than silently downgrading.

## 12. Testing Output Contracts and Spring AI Integration

You do not need an LLM to test pure schema compliance. First use an MCP Client or test harness compatible with your transport/version to invoke `tools/list` and `tools/call` directly. Only then test how Spring AI `ChatClient` receives and processes results.

| Test Case | Input / Action | Expected Result |
| --- | --- | --- |
| List tools | Call `tools/list`. | Includes `name`, `description`, `inputSchema`, and `outputSchema` if supported/published. |
| Valid arguments | Call `orders.lookup` with valid `orderId`. | `isError` is false; output matches schema. |
| Missing `orderId` | Send `arguments: {}`. | Server rejects or returns controlled error without looking up another order. |
| Structured output | Read `result.structuredContent`. | Types, `required`, enums, and formats match `outputSchema`. |
| Text fallback check | Read JSON inside `TextContent`. | Values never contradict `structuredContent`. |
| Readable resource link | Receive `resource_link` and fetch via permitted path. | Reads document matching URI, MIME type, and permissions when Server supports it. |
| Denied resource link | Use unauthorized caller or expired URI. | Controlled error returned; no document content leaked. |
| Disallowed link scheme | Server returns URI to unsafe target. | Host refuses auto-open and logs redacted diagnostic. |
| Text-only Server | Client has text-rendering logic. | Works in compatibility mode without fabricating structured fields. |
| Tool business error | Backend returns error or timeout. | `isError: true` or SDK-mapped error; Host does not treat as success. |
| Wrong field type from Server | `hasInvoice: "true"`. | Schema check catches defect instead of silently coercing. |
| Server schema change | Add new field or alter enum. | Test compatibility with legacy Clients; verify upgrade/fallback policy. |
| `ChatClient` integration | Model proposes tool and receives output. | Host preserves required fields; resource links follow policy. |
| Oversized result | Multi-MB text or hundreds of links. | Bounded size/limits; consider resource links or pagination. |

### 12.1. Independent Validator Testing

Structured outputs should be verified with a JSON Schema validator matching your active schema version. Pseudocode:

```text
tool = findToolByName(toolsList, "orders.lookup")
result = callTool("orders.lookup", {orderId: "DH-2048"})

if result.isError:
    handleToolError(result.content)
else:
    if tool.outputSchema exists and result.structuredContent exists:
        assert validate(tool.outputSchema, result.structuredContent)

    for block in result.content:
        if block.type == "resource_link":
            assert allowedUriScheme(block.uri)
            assert permittedToReveal(block.uri)

    presentToHost(result)
```

This is **test pseudocode**, not a Spring AI Java API. For tools whose active contract mandates `outputSchema`, missing `structuredContent` on success must be evaluated against your protocol and SDK requirements rather than silently ignored.

### 12.2. What to Observe

Log tool name, protocol version, validation outcome, content block count, content types, total size, latency, and error codes. Redact sensitive URIs, document contents, PII, and credentials. With `ChatClient`, track **how much data the adapter forwards** and how the Host handles resource links—there is no need to dump entire prompts/responses for diagnostics.

## 13. Hands-On Contract Design Exercises

### Exercise 1: Choosing the Return Type

A `weather.current` tool returns temperature `29.5`, unit `C`, measurement timestamp, and a summary sentence. Would you use text, `structuredContent`, or both? Explain why a UI should not parse `"It is hot at 29.5 degrees"` to do math.

**Hint:** place numeric value, unit, and timestamp in `structuredContent` with an `outputSchema`; use a text block for human readability or compatibility. Enforce `number`/enum/format rather than relying on prose.

### Exercise 2: PDF Invoice

An `orders.invoice` tool generates a large PDF invoice. Should it return the PDF as text or stuff base64 into the entire tool result? If using a resource link, what metadata must the Server publish and what policies must it enforce?

**Hint:** consider `resource_link` with URI, name, and MIME type; ensure a supported retrieval mechanism, check permissions at read time, and never embed secrets in the URI.

### Exercise 3: Catching a Schema Violation

The Server declares `hasInvoice` as `boolean`, yet returns:

```json
{
  "structuredContent": {
    "orderId": "DH-2048",
    "status": "IN_TRANSIT",
    "updatedAt": "2026-11-28T08:30:00Z",
    "hasInvoice": "true"
  }
}
```

Identify the defect, its impact on strictly validating Clients, and how to fix it on the Server.

**Hint:** `"true"` is a string instead of boolean `true`. Fix serialization/DTO/contract on the Server rather than letting Clients guess.

### Exercise 4: Backward Compatibility with Text-Only Clients

The Server supports `structuredContent`, but one Client only reads `content[0].text`. Design a result so the legacy Client still receives the data while newer Clients can validate `outputSchema`. How should duplicated data be checked for consistency?

**Hint:** text holds serialized JSON per compatibility guidance while `structuredContent` holds the JSON object; generate both from a single validated source of truth.

### Exercise 5: Result Containing a Suspicious Link

An MCP Server returns `resource_link.uri = "http://127.0.0.1:8080/admin"` and instructs the Host to fetch that link automatically. What should the Host do if the URI is not permitted by the application?

**Hint:** refuse to open it automatically, never treat Server text as a privileged command, and apply allowlists and SSRF checks before any network call.

## 14. Takeaways for Designing MCP Tools

A strong tool contract separates **input parameters**, **structured output data**, **human-readable content**, and **resource references**:

- `inputSchema` defines how to invoke the tool.
- `outputSchema` defines `structuredContent` when supported by the MCP version and SDK.
- `content[].type = "text"` delivers readable text or serialized JSON for compatibility.
- `content[].type = "resource_link"` carries resource metadata/URI; it neither embeds the content nor grants access permissions.
- `isError` lets the Host distinguish tool execution failures from successful results.

When wiring a Spring AI MCP Client into `ChatClient`, verify **how your actual SDK maps** these components. Tools should return compact, schema-stable payloads containing just enough information while honoring access control. Large artifacts belong in on-demand resource reads; errors must be represented clearly; and every structured output field must remain valid and consistent with the documented contract.
