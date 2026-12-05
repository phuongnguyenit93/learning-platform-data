# Designing Size Limits, Pagination, and Business Error Formats

An MCP Server can expose tools to look up orders, search customers, or create support tickets; Spring AI `ChatClient` can weave those tools into the model's response loop. However, if `list_orders` returns thousands of records or an input contains an unusually long string, the application can exhaust memory, overflow the model's context window, slow down responses, or accidentally leak data. When a tool fails, a bare `"Tool failed"` message also gives the Client no basis to decide whether to fix inputs, retry, or escalate to a human agent.

This lesson belongs to the **Tool Contracts and JSON Schema Design** chapter in the **SPRING_AI_MCP** module. The focus is designing three operational pillars of an MCP tool contract: **size limits**, **pagination**, and **consistent business error formatting**. We will build a contract for `list_orders`, illustrate enforcement on the MCP Server, show how Spring AI / MCP Java SDK consumes results, and cover testing both success and failure paths over STDIO or HTTP.

Numbers used in this lesson—such as 50 records per page, 16 KiB output, or a 15-minute cursor TTL—are **sample values chosen by the application**. They are **not** built-in defaults imposed by MCP, Spring AI, or the MCP Java SDK.

## 1. Expected Learning Outcomes

After this lesson, you will be able to:

1. Write a tool `inputSchema` enforcing data types, string lengths, enum values, numeric bounds, and required fields.
2. Distinguish **schema bounds**, **server processing bounds**, **transport byte limits**, and **model token/context budgets**.
3. Design pagination with `nextCursor` and stable ordering, preventing Clients from bypassing tenant permissions or suffering uncontrolled skips/duplicates.
4. Publish compact, consistent business results with a strategy for handling pages that exceed size budgets.
5. Distinguish **JSON-RPC errors**, **tool results with `isError: true`**, **normal business states**, and **transport failures**.
6. Test boundary cases: `pageSize=0`, `pageSize=51`, malformed/expired cursors, Unicode payloads, backend timeouts, oversized responses, and write-tool retries.
7. Assess compatibility across the Client, Server, Spring AI Starter, MCP Java SDK, and protocol version in use.

The running example is an order lookup tool in a mock system with two tenants, `alpha` and `beta`. Users may only view orders belonging to their authenticated tenant; Clients must never self-declare a tenant in arguments to bypass access control.

## 2. Where to Place Limits: Multiple Layers Participate

```mermaid
flowchart LR
    U["User"] --> H["Spring AI ChatClient<br/>tool and context limits"]
    H --> C["MCP Client<br/>deadlines, response handling"]
    C <-->|"STDIO or HTTP"| T["Transport<br/>size, connections"]
    T --> S["MCP Server<br/>schema + validation + quota"]
    S --> D["OrderService<br/>tenant + bounded queries"]
    D --> DB[("Data Store")]
    S --> O["Serialize result<br/>byte cap"]
    O --> T
```

A complete solution requires at least four control layers:

| Layer | Constraints to Enforce | Effect |
| --- | --- | --- |
| **Input JSON Schema** | `type`, `required`, `minLength`, `maxLength`, `minimum`, `maximum`, `enum`, `additionalProperties` | Communicates the contract so Clients/models know how to invoke |
| **MCP Server and business logic** | Re-validate parameters, tenant access, record count, deadlines, quotas, output byte size | Enforces real bounds, even against hand-crafted Client payloads |
| **Transport** | HTTP request/response size caps where applicable, timeouts, connection limits, stream buffering | Prevents overload and message-framing failures |
| **AI Application / `ChatClient`** | Expose only needed tools, cap pages fetched, bound text fed to the LLM | Prevents excessive token burn, infinite loops, and rambling answers |

**Do not treat JSON Schema as a firewall.** A schema is a specification and validation reference; models can still emit invalid arguments, non-Spring-AI Clients may ignore descriptions deliberately, and SDK validation depth varies by version. The Server must **enforce limits and permissions itself**.

Over HTTP, a reverse proxy may return `413 Payload Too Large` before a JSON-RPC request even reaches the Server. Over STDIO there is no equivalent HTTP status code: the application and parser/transport must guard against oversized messages to avoid unbounded memory allocation.

## 3. Business Contract for a Paginated Tool

We define two tools:

| Tool | Responsibility | Key Inputs | Key Outputs |
| --- | --- | --- | --- |
| `list_orders` | Find orders belonging to the current tenant, returning one summary page | `status`, `pageSize`, `cursor` | `items`, `nextCursor`, `hasMore` |
| `get_order_detail` | Fetch details for **one** order by ID and granted permissions | `orderId` | Order details or not-found status |

Never use `list_orders` to dump full order payloads or large document contents. When details are needed, the Client calls `get_order_detail` for the chosen ID. This **list summaries, then fetch details** pattern saves bytes over MCP and tokens in the model context.

Lab conventions:

- `pageSize` defaults to **20**, allowed from **1 to 50**; out-of-range values are **rejected** with a structured error rather than silently clamped.
- `status` is an optional filter accepting `PROCESSING`, `IN_TRANSIT`, `DELIVERED`, or `DELAYED`.
- `cursor` is an opaque string capped at **512 characters**.
- Summary fields are fixed: `orderId`, `status`, `updatedAt`, `estimatedDeliveryAt`.
- Default sort order is fixed: `updatedAt DESC, orderId DESC`. `orderId` acts as a tie-breaker for deterministic total ordering.
- A single serialized business JSON result must not exceed **16 KiB** in this lab.
- Each cursor is scoped strictly to the tenant, filter, and sort order with which it was issued.

Never allow the LLM to pass `tenantId` into the tool to choose its query scope; the Server resolves tenant identity from the authenticated principal. If exposing tenant-specific resources or prompts, enforce access checks during `resources/read` and `prompts/get` as well.

## 4. Describing Inputs with JSON Schema

Below is an MCP tool entry inside a `tools/list` response. The example uses standard JSON Schema keywords:

```json
{
  "name": "list_orders",
  "description": "List one page of authorized orders; does not return full payloads",
  "inputSchema": {
    "type": "object",
    "properties": {
      "status": {
        "type": "string",
        "enum": [
          "PROCESSING",
          "IN_TRANSIT",
          "DELIVERED",
          "DELAYED"
        ],
        "description": "Filter by one status; omit to view all"
      },
      "pageSize": {
        "type": "integer",
        "minimum": 1,
        "maximum": 50,
        "default": 20,
        "description": "Maximum records per page"
      },
      "cursor": {
        "type": "string",
        "minLength": 1,
        "maxLength": 512,
        "description": "Opaque cursor from the previous page; omit on the first page"
      }
    },
    "additionalProperties": false
  }
}
```

Key details to note:

- `type: object` makes clear that arguments form an object; `additionalProperties: false` blocks out-of-contract fields like `tenantId` or `admin`.
- `pageSize.minimum` and `pageSize.maximum` state valid bounds; `default` is primarily descriptive metadata in JSON Schema. **The application must still apply 20 when omitted**, never assuming validators/SDKs populate defaults automatically.
- `cursor.maxLength` limits string length per JSON Schema semantics; add separate **UTF-8 byte** limits and overall request size caps when guarding memory.
- `status.enum` lists supported values. When extending enums, evaluate legacy Client behavior and prompts the model might generate.
- Omitting `required` makes all three fields optional. Using `"required": []` carries the same meaning here; keep the declaration simple and consistent.

### Avoid Ambiguous Schemas

Example to avoid:

```json
{
  "type": "object",
  "properties": {
    "limit": {"type": "number"},
    "sort": {"type": "string"},
    "query": {"type": "string"}
  }
}
```

Why?

- `number` permits decimals, which makes no sense for integer record counts.
- Without `maximum` on `limit`, a Client can ask for millions of rows.
- Free-form `sort` invites unstable ordering, expensive queries, or SQL injection if concatenated directly.
- Unbounded `query` lacks length caps and clear search rules.

If the domain needs `query`, add `minLength`/`maxLength`, validation, and quotas; normalize Unicode per policy, filter sensitive terms, and use parameterized queries. **Never concatenate raw input strings into SQL.**

## 5. Enforcing Limits on the Server, Not Only in the Schema

An MCP Server may use Spring AI `@Tool` and `ToolCallbackProvider` to publish tools, or register MCP Java SDK handlers directly. How tools are published never replaces validation in the service layer.

Illustrative Java application-layer validation, decoupled from transport APIs:

```java
import java.util.Set;

public final class OrderQueryPolicy {
    public static final int DEFAULT_PAGE_SIZE = 20;
    public static final int MAX_PAGE_SIZE = 50;
    public static final int MAX_CURSOR_CHARS = 512;

    private static final Set<String> ALLOWED_STATUS = Set.of(
            "PROCESSING", "IN_TRANSIT", "DELIVERED", "DELAYED");

    public static int requirePageSize(Integer requested) {
        int size = requested == null ? DEFAULT_PAGE_SIZE : requested;
        if (size < 1 || size > MAX_PAGE_SIZE) {
            throw new DomainValidationException(
                    "INVALID_PAGE_SIZE", "pageSize must be between 1 and 50");
        }
        return size;
    }

    public static String requireStatus(String status) {
        if (status != null && !ALLOWED_STATUS.contains(status)) {
            throw new DomainValidationException(
                    "INVALID_STATUS", "Invalid status filter");
        }
        return status;
    }

    public static String requireCursor(String cursor) {
        if (cursor != null &&
                (cursor.isEmpty() || cursor.length() > MAX_CURSOR_CHARS)) {
            throw new DomainValidationException(
                    "INVALID_CURSOR", "Invalid cursor");
        }
        return cursor;
    }
}
```

`DomainValidationException` is an **application-defined type**; this snippet demonstrates policy logic rather than a complete runnable Java program. In production, separate Unicode checks, byte-length checks, and cursor decoding into explicit steps.

In Java, `String.length()` counts **UTF-16 code units**, whereas JSON Schema `maxLength` counts **Unicode code points**. With emojis or supplementary-plane characters, those two counts diverge. To enforce schema-aligned character bounds on the Server:

```java
int codePoints = cursor.codePointCount(0, cursor.length());
if (codePoints > 512) {
    throw new DomainValidationException(
            "INVALID_CURSOR", "Cursor exceeds character limit");
}
```

When protocol/message byte caps matter too, measure **UTF-8 bytes** separately:

```java
import java.nio.charset.StandardCharsets;

int bytes = serializedJson.getBytes(StandardCharsets.UTF_8).length;
if (bytes > 16 * 1024) {
    throw new DomainValidationException(
            "OUTPUT_TOO_LARGE", "Result exceeds size budget");
}
```

`serializedJson` is the **serialized JSON string** (a placeholder variable in this example); never use Java object size or pre-serialization character counts as a proxy for wire bytes.

### Commonly Confused Limit Types

| Limit | Unit | Where Checked | Example |
| --- | --- | --- | --- |
| Records per page | Integer | Before querying and in data access | `pageSize <= 50` |
| Name/string length | Unicode code points or business rule | JSON Schema + Server | `cursor.maxLength=512` |
| Request bytes | Encoded bytes | Proxy/transport/parser/Server | Reject requests above configured cap |
| Response bytes | Serialized bytes | Server and transport | Max 16 KiB for lab results |
| LLM tokens | Model tokenizer tokens | AI application | Avoid stuffing all pages into context |
| Execution deadline | Milliseconds/seconds | Client, Server, backend | Per-`tools/call` deadline |
| Total pagination steps | Request count or user budget | Host/`ChatClient` | Fetch extra pages only when needed |

**There is no universal fixed ratio from bytes to tokens.** Non-ASCII text, JSON escaping, long keys, and repeated field names affect token counts differently per model. Measure actual tokens at the model layer when APIs allow, and always reserve headroom for system prompts, conversation history, and generated replies.

## 6. Designing Pagination: Offset or Cursor?

When lists change over time, pagination design affects both consistency and performance.

| Criterion | Offset / Limit | Cursor / Keyset |
| --- | --- | --- |
| Request | `offset=100, limit=20` | `cursor=...` and `pageSize=20` |
| Query ordering | Needs deterministic `ORDER BY` | Needs unique ordering and resume key |
| Deep pages | Large offsets get expensive | Can stay efficient with matching indexes |
| Inserts/deletes between calls | May duplicate or skip rows due to shifting offsets | Less sensitive to offset shifts; still bounded when sort keys change |
| Jumping straight to page 50 | Easier | Not the primary goal |
| Scope/filter protection | Must re-check on every request | Cursor must bind tenant/filter and re-verify permissions |
| Fit for LLM-driven MCP tools | Simple, but invites huge offsets | Well-suited for controlled page-by-page traversal |

For `list_orders`, this lab chooses **keyset-based cursors** rather than unbounded page numbers. Clients iterate sequentially without recalculating offsets. However, a cursor **does not automatically create a consistent snapshot**: if a record's `updatedAt` changes between calls, its position in the order can shift. When strict zero-duplicate/zero-skip guarantees are required, use snapshot/as-of semantics or server-side query sessions.

### Keyset Query with Unique Ordering

Orders are sorted by two keys:

```sql
SELECT order_id, status, updated_at, estimated_delivery_at
FROM orders
WHERE tenant_id = :tenantId
  AND (:status IS NULL OR status = :status)
  AND (
        :cursorUpdatedAt IS NULL
        OR updated_at < :cursorUpdatedAt
        OR (updated_at = :cursorUpdatedAt AND order_id < :cursorOrderId)
      )
ORDER BY updated_at DESC, order_id DESC
LIMIT :limitPlusOne;
```

The SQL above is an **illustrative pattern**; parameter binding, timestamp comparisons, indexes, and limit syntax depend on your database dialect. `tenantId` comes from the server-side security context. `limitPlusOne = pageSize + 1` detects whether another page exists without issuing a separate `COUNT` query.

To avoid issuing broken cursors:

1. Fetch up to `pageSize + 1` rows under a **unique, deterministic** order.
2. Return at most `pageSize` rows in `items`.
3. If the `(pageSize + 1)`-th row exists, set `hasMore=true` and build `nextCursor` from the **last row actually returned**, never from the extra lookahead row.
4. If no extra row exists, return `hasMore=false` and `nextCursor=null`.
5. For large or rapidly changing datasets, evaluate snapshot/as-of reads and TTL policies to avoid unexpected skips or duplicates.

Never let the presence of a `(pageSize+1)`-th row leak row counts from other tenants; queries must filter by tenant authorization from the start.

## 7. Contract for a Single Result Page

An initial request can look like:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "tools/call",
  "params": {
    "name": "list_orders",
    "arguments": {
      "status": "IN_TRANSIT",
      "pageSize": 2
    }
  }
}
```

Example **business payload** returned by the Server:

```json
{
  "items": [
    {
      "orderId": "A-1008",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-02-03T09:00:00Z",
      "estimatedDeliveryAt": "2026-02-05T17:00:00Z"
    },
    {
      "orderId": "A-1001",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-02-03T08:30:00Z",
      "estimatedDeliveryAt": "2026-02-05T10:00:00Z"
    }
  ],
  "pageSize": 2,
  "hasMore": true,
  "nextCursor": "<opaque-cursor-issued-by-server>"
}
```

`<opaque-cursor-issued-by-server>` stands for an actual Server-issued token, not a literal string to reuse in production. The example assumes more `IN_TRANSIT` records for `alpha` follow `A-1001`.

A Client fetching the next page passes the cursor back verbatim—**never constructing timestamps itself**:

```json
{
  "status": "IN_TRANSIT",
  "pageSize": 2,
  "cursor": "<opaque-cursor-issued-by-server>"
}
```

Final page response:

```json
{
  "items": [
    {
      "orderId": "A-1000",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-02-02T15:00:00Z",
      "estimatedDeliveryAt": "2026-02-06T09:00:00Z"
    }
  ],
  "pageSize": 2,
  "hasMore": false,
  "nextCursor": null
}
```

This is an **application-chosen business structure**. Depending on version/SDK, an MCP `tools/call` response may carry it inside `content` (e.g., text containing JSON) or inside `structuredContent` if supported. Never assume `items` and `nextCursor` are built-in top-level JSON-RPC protocol fields.

### Meaning of Each Field

- `items` is always an array, possibly empty.
- `pageSize` is the maximum page size applied, not the count of returned items.
- `hasMore` signals whether more data exists under the current snapshot/filters.
- `nextCursor` is populated when `hasMore=true` and **`null` on the final page**. Keep both fields consistent.
- `totalCount` is optional, often expensive, and can leak information; omit it unless clearly needed and authorized.

Avoid APIs that return `nextCursor` while omitting `hasMore` and expecting the LLM to guess. Explicit flags let the Host decide cleanly whether to fetch another page or stop.

## 8. Securing Cursors: Opaque, Scoped, and Expiring

A cursor may encode (or reference) pagination state: `lastUpdatedAt`, `lastOrderId`, filters, schema version, and expiration. Yet Clients must treat it as an **opaque token**: store and return it unmodified.

Internal representation before signing:

```json
{
  "v": 1,
  "tenant": "alpha",
  "filterHash": "sha256-of-normalized-filter",
  "lastUpdatedAt": "2026-02-03T08:30:00Z",
  "lastOrderId": "A-1001",
  "issuedAt": "2026-02-03T10:00:00Z",
  "expiresAt": "2026-02-03T10:15:00Z"
}
```

**Never send the object above raw to the Client as a trusted token.** For self-contained cursors, the Server must encode and protect integrity with a signature/MAC, manage signing keys, and cap size. If it contains sensitive metadata, encrypt it or store state server-side and issue a random opaque token. Base64URL **is not security encryption**.

Upon receiving a cursor, the Server must:

1. Validate length/format and verify the signature (or look up the token in server state).
2. Check cursor version and expiration.
3. Resolve the current principal from authentication and match tenant/scope—**never use the cursor's tenant claim to grant access**.
4. Verify the normalized filter hash, sort order, and bound parameters.
5. Verify snapshot/as-of state if used by the contract, rejecting stale tokens against new ordering rules.
6. If invalid or expired, return a stable business error telling the Client to restart from page 1 if appropriate.

An `alpha` cursor presented by principal `bob` in `beta` must be rejected **before querying data**. Even with a valid signature, a pagination token never substitutes for authorization.

### Consistency Options

| Strategy | Achievable Guarantee | Trade-offs |
| --- | --- | --- |
| Keyset on live data | Clear ordering, efficient for many workloads | Updates to sort keys can cause rows to reappear or be skipped |
| Keyset with DB-enforced `asOf` | Bounds dataset to a point in time | Requires temporal history queries or real snapshots; a simple timestamp filter does not guarantee a true snapshot |
| Server-side snapshot/materialized results | Iterates a consistent set | Consumes memory/storage; needs TTL, cleanup, and quotas |
| Event/log sequence | Ideal for ordered change streams | Requires a different data model and tooling than plain lists |

Never promise that cursors "never duplicate or miss records" unless backed by real snapshot guarantees. Document the consistency model clearly so Clients know when to restart from page 1.

## 9. Output Size Caps and Pagination Loops

`pageSize <= 50` alone does not guarantee compact responses. A single record with an unusually long text field can push a page past 16 KiB. For LLM-facing tools, **return only the fields actually required for the task**, omitting full street addresses, internal notes, or complete order histories.

### Designing Output Byte Caps

Recommended process:

1. Fetch up to `pageSize+1` rows after tenant filtering and column projection.
2. Map into published DTOs; truncate or cap per-field text lengths.
3. Serialize the **planned business result** to measure UTF-8 bytes, including `items`, `hasMore`, and `nextCursor`.
4. If it exceeds the budget, shrink the returned item count in a **forward-progressing** way and recompute the cursor from the last returned item.
5. If **even a single item** exceeds the budget, return a clear error like `OUTPUT_TOO_LARGE` or a contract-defined compact summary. **Never truncate a JSON string mid-payload.**
6. Account for additional wire overhead added by SDK/transport envelopes, metadata, or escaping.

Pseudocode algorithm:

```text
requestedSize = validatePageSize(arguments.pageSize)   # 1..50
page = queryAuthorizedRows(limit=requestedSize + 1)
candidateItems = projectSummary(page.first(requestedSize))

while candidateItems is not empty:
    cursor = cursorAfter(candidateItems.last) if moreRowsExist else null
    response = encodePage(candidateItems, cursor, hasMore)
    if utf8Bytes(response) <= MAX_BUSINESS_RESULT_BYTES:
        return response
    candidateItems.removeLast()
    hasMore = true

return TOOL_ERROR(
    code="OUTPUT_TOO_LARGE",
    message="Unable to build summary page within size budget"
)
```

This is an **algorithmic model**, omitting some cursor/consistency branches and not representing an MCP API. When trimming items, `hasMore` must reflect rows already fetched yet held back—even if the initial query had no `(pageSize+1)`-th row. The cursor must point to the **last item actually returned**, never skipping dropped items. If a single item still exceeds the cap, fail explicitly instead of returning the previous cursor and causing an infinite loop.

### Note on `ChatClient` Context Limits

Even if each 16 KiB page is valid on the Server, 20 consecutive pages can blow past the LLM's context budget. The Host application should govern:

- Maximum `list_orders` calls allowed per user turn.
- Maximum pages/records injected into the prompt.
- Application-layer summarization or filtering before passing data to the model.
- Stop conditions when `hasMore=false` or sufficient data is found.
- Loop protection if a buggy Server returns an unchanged cursor or empty `items` with `hasMore=true`.

**Transport streaming does not replace pagination.** SSE can stream responses when appropriate, yet sending unbounded data still causes memory, token, and access-control issues.

## 10. Standard Response Shapes and Output Schema

On the tool side, the **application contract** should define two distinct payload shapes:

1. **Success result** of `list_orders` with `items`, `pageSize`, `hasMore`, and `nextCursor`.
2. **Business error result** with a structured error code and safe message.

Some MCP versions support publishing `outputSchema` and returning structured data via `structuredContent`. When using this feature, verify that your **MCP Java SDK, Spring AI Starter, and Client** support and validate it. For Clients reading text `content` only, include a consistent JSON text representation when appropriate for your protocol version/contract.

Example successful MCP `tools/call` payload in an implementation supporting `structuredContent`:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"items\":[],\"pageSize\":20,\"hasMore\":false,\"nextCursor\":null}"
      }
    ],
    "structuredContent": {
      "items": [],
      "pageSize": 20,
      "hasMore": false,
      "nextCursor": null
    },
    "isError": false
  }
}
```

This illustrates a **capability/version-dependent representation**; not every Server must emit both `content` and `structuredContent`. Whenever both are emitted, keep their values identical so different Clients never read conflicting results.

### Example Success Output Schema

```json
{
  "type": "object",
  "properties": {
    "items": {
      "type": "array",
      "maxItems": 50,
      "items": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string", "maxLength": 32},
          "status": {
            "type": "string",
            "enum": [
              "PROCESSING",
              "IN_TRANSIT",
              "DELIVERED",
              "DELAYED"
            ]
          },
          "updatedAt": {"type": "string", "format": "date-time"},
          "estimatedDeliveryAt": {
            "type": ["string", "null"],
            "format": "date-time"
          }
        },
        "required": [
          "orderId",
          "status",
          "updatedAt",
          "estimatedDeliveryAt"
        ],
        "additionalProperties": false
      }
    },
    "pageSize": {"type": "integer", "minimum": 1, "maximum": 50},
    "hasMore": {"type": "boolean"},
    "nextCursor": {
      "type": ["string", "null"],
      "maxLength": 512
    }
  },
  "required": ["items", "pageSize", "hasMore", "nextCursor"],
  "additionalProperties": false
}
```

This is the **schema for success payloads**. Handling of `type: ["string", "null"]` and `format` depends on the chosen JSON Schema dialect and validator. The `format` keyword may act purely as an annotation in some setups; the Server must still ensure timestamps parse cleanly and follow policy.

**Do not** expect every MCP Client to validate outputs against this schema automatically. The Server must guarantee its serializer conforms, backed by contract tests.

## 11. Three Failure Classes: Transport, Protocol, and Tool

In an MCP flow, not every failure looks the same on the wire.

```mermaid
flowchart TD
    A["Client calls tools/call"] --> B{"Valid JSON-RPC<br/>response received?"}
    B -->|No| T["Transport/connection failure<br/>EOF, timeout, 502, 413..."]
    B -->|Yes| C{"Has error field?"}
    C -->|Yes| P["JSON-RPC error<br/>Request/protocol error"]
    C -->|No| D{"result.isError = true?"}
    D -->|Yes| E["Tool execution error result<br/>Business error code"]
    D -->|No| S["Normal tool result<br/>Possibly found=false"]
```

| Category | Signal | Examples | Response Strategy |
| --- | --- | --- | --- |
| **Transport failure** | No valid MCP response received | STDIO server exits, HTTP timeout, gateway `413` without JSON-RPC | Check channel, quotas, and side-effect state |
| **JSON-RPC error** | Response contains `error` | `-32602 Invalid params` during request handling | Inspect schema, version, method/params |
| **Tool error result** | `result` has `isError: true` | Backend unavailable; expired cursor normalized by handler | Act on business error code and retry policy |
| **Normal business outcome** | `result` has no tool error | Empty list, order not found per lookup contract | Report "no results found," not a system error |

In JSON-RPC, `error` and `result` are mutually exclusive response shapes. For a protocol-valid tool invocation, a `CallToolResult` can still carry `isError=true`. Never assume "HTTP 200 means the tool succeeded."

Whether a specific bad input surfaces as a JSON-RPC error or a tool error result depends on **where it is caught** and how the Server registers handlers. For instance, structurally invalid arguments before dispatch may yield `-32602`, whereas an expired cursor checked inside the tool may yield a **business error**. Define, implement, and test that mapping explicitly.

## 12. Designing a Business Error Envelope

To standardize error representation across tools, an application can define a **custom error envelope**:

```json
{
  "success": false,
  "error": {
    "code": "CURSOR_EXPIRED",
    "message": "Pagination session has expired. Please restart from the first page.",
    "retryable": false,
    "details": {
      "restartFromFirstPage": true
    }
  },
  "requestId": "req-7f29"
}
```

This structure is an **application-defined business contract**, not a built-in MCP error object. MCP JSON-RPC protocol errors use a numeric `error.code`; here `error.code` is a **string** inside the tool's return payload. Keep the two layers distinct.

A tool handler can emit this business error as follows (example text carrying JSON envelope):

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"success\":false,\"error\":{\"code\":\"CURSOR_EXPIRED\",\"message\":\"Pagination session has expired. Please restart from the first page.\",\"retryable\":false,\"details\":{\"restartFromFirstPage\":true}},\"requestId\":\"req-7f29\"}"
      }
    ],
    "isError": true
  }
}
```

Where `structuredContent` is supported, applications can also represent errors as structured objects per contract. Test how your SDK/adapter translates error results into Spring AI `ToolCallback`, as runtimes vary in how they forward `isError` payloads to the LLM.

### Field Design Rules

| Field | Role | Guideline |
| --- | --- | --- |
| `success` | Clearly separates success/error shapes when needed | Keep consistent; never emit `success=true` alongside an error |
| `error.code` | Stable machine-readable code | `UPPER_SNAKE_CASE` or consistent convention; never change semantics silently |
| `error.message` | Safe message for users or models | No stack traces, SQL, tokens, or other tenants' data |
| `error.retryable` | Hint that retrying may help | **Insufficient** on its own to auto-retry side-effecting tools |
| `error.details` | Bounded metadata helping Clients fix requests | Filtered to safe, essential fields only |
| `requestId` | Correlation ID for internal tracing | Never replaces authorization or idempotency keys |

Restrict `details`: omit full input objects, other users' real IDs, internal paths, and credentials. Free-form `debugInfo` fields often leak sensitive data into LLM prompts and logs.

### Stable Error Codes for the Lab

| Code | Condition | What the Client Should Do |
| --- | --- | --- |
| `INVALID_PAGE_SIZE` | `pageSize` outside 1–50 | Fix arguments; do not retry verbatim |
| `INVALID_FILTER` | Unsupported `status` | Pick a valid enum or omit filter |
| `INVALID_CURSOR` | Malformed token, bad signature, or filter mismatch | Restart from page 1 after showing an appropriate notice |
| `CURSOR_EXPIRED` | Token past TTL | Restart the query |
| `FORBIDDEN` | Principal lacks query permission | Do not retry with same credentials; guide through proper access request |
| `OUTPUT_TOO_LARGE` | Single record exceeds output budget | Use a specialized summary/detail tool or contact support |
| `RATE_LIMITED` | Principal/tenant quota exceeded | Respect policy backoff; bound retries |
| `UPSTREAM_UNAVAILABLE` | Temporary backend outage | May retry read-only tools with deadline/backoff |
| `IDEMPOTENCY_CONFLICT` | Same request key with different write payload | Do not auto-retry; reconcile operation state |

**Authorization note:** many systems return the same `NOT_FOUND` response for non-existent IDs and cross-tenant IDs to avoid leaking record existence. That differs from lacking permission to invoke the capability at all, which can return `FORBIDDEN`.

## 13. Handling "Not Found" and Empty Results

Fewer results than expected is not an error. For `list_orders`:

```json
{
  "items": [],
  "pageSize": 20,
  "hasMore": false,
  "nextCursor": null
}
```

This is a valid success payload when no orders match the filter within authorized scope. If the Server sets `isError=true` on empty lists, `ChatClient` may treat it as a failure and retry fruitlessly.

For `get_order_detail(orderId)`, two conventions are valid depending on your contract:

- **Missing order as a query state:** return `found=false` or `code=NOT_FOUND` in a normal result.
- **Missing order as a business error:** return a `NOT_FOUND` error envelope with `isError=true`.

Pick **one** convention, document it on the tool, keep it stable across upgrades, and test it. Not every MCP application has to choose the same convention.

To prevent data leaks, when principal `alpha` requests an order belonging to `beta`, the response must follow your existence-hiding policy even if the Client passed the exact order ID.

## 14. Retries, Rate Limiting, and Write Operations

Pagination produces chains of requests. When the model decides whether to "fetch the next page," a small bug can trigger dozens of calls unless the Host bounds the loop. Define two distinct budgets:

1. **Technical budget:** max requests, overall timeout, total bytes, backoff, and concurrency.
2. **Business budget:** which data a principal may view, max records searchable, and which tools may produce side effects.

Example application-defined per-turn policy:

```yaml
# Illustrative application-managed config, NOT Spring AI built-in properties
lab:
  tools:
    list-orders:
      default-page-size: 20
      max-page-size: 50
      max-business-result-bytes: 16384
      max-pages-per-user-request: 5
      cursor-ttl-seconds: 900
      timeout-millis: 3000
```

Keys under `lab.*` are **illustrative application config**; you must write property-binding classes and enforce the policy yourself. Do not assume Spring AI Starters understand these keys automatically.

When a Client hits a timeout on a read-only page, bounded retries can be safe. For tools creating support tickets or payments, a post-request timeout **does not prove nothing was written**. Use an idempotency key and status verification before retrying. `error.retryable=true` is merely an input signal to the Host's retry policy—never a license to bypass permissions, user confirmation, or idempotency.

### Managing Quotas per Tenant

A sensible quota covers calls per minute, total records per minute, total bytes per minute, and concurrent requests per principal/tenant. Capping `pageSize` without capping page count still lets a Client download the entire dataset through many calls.

The Server must enforce quotas **before or immediately at** query execution; checking only after querying and serializing still overloads the backend. Return `RATE_LIMITED` and bounded retry-after guidance if policy permits; never expose another tenant's quota usage.

## 15. Spring AI and MCP Java SDK Integration

When building an MCP Server with Spring Boot Starter and Spring AI tool callbacks, Java methods are commonly exposed via `@Tool`/`ToolCallbackProvider`. Separate the adapter from the service so limits can be tested independently.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

// Illustrative adapter.
// OrderSearchService and OrderPage are application-defined types.
public final class OrderToolAdapter {
    private final OrderSearchService search;

    public OrderToolAdapter(OrderSearchService search) {
        this.search = search;
    }

    @Tool(description = "Read a page of orders within authorized scope")
    public OrderPage listOrders(
            @ToolParam(description = "Status filter, optional")
            String status,
            @ToolParam(description = "Records per page, default 20, max 50")
            Integer pageSize,
            @ToolParam(description = "Opaque cursor from previous page, optional")
            String cursor) {

        int size = OrderQueryPolicy.requirePageSize(pageSize);
        String validStatus = OrderQueryPolicy.requireStatus(status);
        String validCursor = OrderQueryPolicy.requireCursor(cursor);

        // Search service must resolve tenant from trusted security context,
        // verify cursor, and enforce max output bytes.
        return search.listAuthorizedOrders(validStatus, size, validCursor);
    }
}
```

Here `OrderSearchService` and `OrderPage` are mock application types. The annotations illustrate tool metadata; **the final schema generated by Spring AI can vary by version and registration method**. Never infer from a Java parameter description that `maximum: 50` or `additionalProperties: false` actually appears in `tools/list`. Inspect the published schema and add explicit schema/validation configuration as needed.

Integration flow:

```mermaid
sequenceDiagram
    actor User as User
    participant Host as Spring AI ChatClient
    participant SDK as MCP Java Client
    participant Server as MCP Server
    participant Repo as OrderRepository
    User->>Host: List two orders in transit
    Host->>SDK: ToolCallback list_orders
    SDK->>Server: tools/call(status, pageSize=2)
    Server->>Server: Validate schema + auth + quota
    Server->>Repo: Query tenant, limit=3
    Repo-->>Server: Filtered rows
    Server-->>SDK: CallToolResult (items, nextCursor)
    SDK-->>Host: Tool result
    Host-->>User: Summary from returned data
    opt Next page needed
        Host->>SDK: tools/call with nextCursor
        SDK->>Server: Fetch next page within budget
        Server-->>SDK: Next page or coded error
    end
```

MCP **resources and prompts** do not automatically become `ChatClient` tool callbacks. If an application loads a large resource into context, it also needs byte caps, permission checks, chunking, or partial reads through the corresponding APIs.

### Behavior When a Tool Returns an Error

Some MCP Java SDK versions surface `CallToolResult` with `isError` and `content`; different Spring AI adapter layers may pass tool errors to the model or throw exceptions depending on configuration. Verify your active contract to ensure:

- The Host knows whether the failure occurred at **transport**, **JSON-RPC**, or **tool result** level.
- Business error codes remain intact so retry policies make accurate decisions.
- Messages passed to the model omit internal data, tokens, and stack traces.
- The model cannot infinitely paginate or autonomously retry write operations.

To normalize errors across multiple MCP Servers, add a host-side translator yielding an application-specific `DomainToolOutcome`. That is an **application abstraction**, not a default MCP SDK class.

## 16. Backward Compatibility When Changing Limits and Schemas

A contract change can break legacy Clients even while transport and `initialize` still succeed.

| Change | Compatibility Risk | Careful Rollout |
| --- | --- | --- |
| Lower `pageSize` `maximum` from 100 to 50 | Legacy Clients keep asking for 100 and fail | Announce clearly, monitor usage, provide transition window |
| Rename `cursor` to `continuationToken` | Legacy Clients send unrecognized field | Support temporary alias or publish new tool version |
| Change ordering | Old cursors return wrong/duplicate pages | Version cursors; invalidate old ones with notice and restart guidance |
| Add optional output field | Strict Clients may reject unknown property | Test schema compatibility; review Client `additionalProperties` |
| Change `items` from array to text | Breaks Client parsers | Never mutate shape arbitrarily; bump tool version |
| Change `NOT_FOUND` from normal result to `isError=true` | Alters retry behavior and model phrasing | Document new behavior and test all Clients |
| Shorten cursor TTL | Increases `CURSOR_EXPIRED` errors | Publish TTL and monitor UX impact |
| Increase `maxPageSize` | Increases latency/bytes/tokens | Load-test quotas, schemas, and LLM budgets |

Never alter `tools/list` for a new version while forgetting that Clients may cache tool metadata. Even when capabilities or schemas change mid-session, `listChanged` notification support varies across Servers, Clients, and protocol versions.

A common strategy for breaking changes is publishing a new tool name like `list_orders_v2` while keeping the legacy contract alive during migration. Base the choice on active Client inventory, change severity, and operational policy.

## 17. Test Matrix for Limits, Pagination, and Errors

Test directly through an MCP Client before testing with `ChatClient`. A plausible-sounding LLM answer never proves that schemas, limits, and authorization are enforced.

| Test ID | Input or Condition | PASS Criteria |
| --- | --- | --- |
| `SC-01` | `tools/list` after initialize | `list_orders` publishes accurate name, types, and bounds |
| `SC-02` | Omit `pageSize` | Server applies default 20 |
| `SC-03` | `pageSize=1` | Returns at most one item and valid cursor |
| `SC-04` | `pageSize=50` | Returns up to 50 items in specified order |
| `SC-05` | `pageSize=0` | Rejected; no unbounded query |
| `SC-06` | `pageSize=51` | Returns stable `INVALID_PAGE_SIZE` or protocol error per contract |
| `SC-07` | `pageSize=2.5` or string | Rejected for type mismatch |
| `SC-08` | `status` outside enum | Controlled rejection |
| `SC-09` | Include `tenantId` in arguments | Schema/Server rejects out-of-contract field |
| `SC-10` | Cursor exceeding 512 code points | Rejected prior to querying |
| `SC-11` | Empty dataset | `items=[]`, `hasMore=false`, `nextCursor=null` |
| `PG-01` | Iterate full dataset with fixed fixture | No duplicates, no missing items, exact ordering |
| `PG-02` | Multiple items share `updatedAt` | `orderId` breaks ties; cursor advances cleanly |
| `PG-03` | Cursor modified by one byte | Rejected; untrusted payload never queried |
| `PG-04` | Expired cursor past TTL | `CURSOR_EXPIRED`; instructs restart |
| `PG-05` | Cursor from `alpha` used by `beta` | Denied without leaking `alpha` data |
| `PG-06` | Reuse cursor with different filter | Rejected or reset per contract |
| `PG-07` | Data mutates between pages | Behavior matches documented snapshot/keyset guarantee |
| `SZ-01` | Response just under 16 KiB limit | Valid JSON returned without trimming items |
| `SZ-02` | Projected response exceeds 16 KiB | Shrinks page/summary with valid `nextCursor` or coded error |
| `SZ-03` | Single item exceeds limit after projection | `OUTPUT_TOO_LARGE`, no infinite cursor loop |
| `SZ-04` | Unicode/emoji text and JSON escapes | Accurate post-serialization UTF-8 byte count |
| `SZ-05` | Client requests many pages consecutively | Host halts at page/token/request budget |
| `ER-01` | Malformed JSON-RPC method/params | Classified as protocol error when Server returns `error` |
| `ER-02` | Simulated backend outage | Tool error result with `UPSTREAM_UNAVAILABLE` when handled this way |
| `ER-03` | Transport EOF / HTTP timeout | Classified as transport failure; does not assume tool did not run |
| `ER-04` | Unauthorized principal | `FORBIDDEN` or existence-hiding policy; no data leaked |
| `ER-05` | Backend error contains sensitive text | Public response sanitized; logs carry correlation ID |
| `ER-06` | Write tool called, then response lost | No blind retry; idempotency and state verified |
| `AI-01` | `ChatClient` requests filtered list | Trace shows real MCP call returning expected fixture |
| `AI-02` | `ChatClient` tries to read too many pages | Call budget enforcement halts loop |
| `COMP-01` | Client uses older SDK or schema | Compatible outcome or diagnosable error |

Each test run should record SDK/Starter version, transport (STDIO or HTTP), test principal, sanitized request/response payloads, and PASS/FAIL status. For negative tests sending bad inputs, **PASS means the system rejects properly without side effects**.

### Pagination Invariant Tests

Define fixture-independent invariants:

```text
0 <= items.length <= appliedPageSize <= 50
hasMore == false  =>  nextCursor == null
hasMore == true   =>  nextCursor != null
Every item belongs to the authenticated tenant
Every item satisfies the request filter
Order: updatedAt DESC, orderId DESC
nextCursor must never trap the Client in an infinite loop
serializedBusinessResultUtf8Bytes <= MAX_BUSINESS_RESULT_BYTES
```

The size invariant applies to **successful business results**; error messages need their own corresponding budget. Under concurrent mutations, zero-duplicate/zero-skip guarantees depend on your published consistency level and must be tested under those exact conditions.

## 18. Definition of Done and Practice Exercises

A tool contract is **done** when backed by evidence across every dimension:

| Item | Acceptance Criterion |
| --- | --- |
| Input contract | `tools/list` publishes accurate schema; Server rejects malformed inputs and out-of-bounds limits |
| Bounds | Character, record count, byte, and call-budget caps enforced at appropriate layers |
| Pagination | Deterministic ordering, opaque cursor, TTL, and tenant/filter binding |
| Output | Consistent structured JSON result within byte budget; never truncated mid-JSON |
| Business errors | Stable error codes, safe messages, explicit retry policy |
| MCP error model | Separates JSON-RPC `error`, `result.isError`, and transport failures |
| Security | Zero cross-tenant reads; cursor tokens never substitute for authentication |
| Spring AI integration | `ChatClient` uses live MCP tools without unbounded pagination or blind write retries |
| Compatibility | Tested across active Client/Server versions, transports, and schemas |
| Observability | Correlation ID, item count, byte size, latency, error code, and `nextCursor` state logged without secrets |

### Scenario 1: Model Requests 10,000 Orders

The model generates arguments:

```json
{"pageSize": 10000, "status": "IN_TRANSIT"}
```

The Server must reject this for violating `maximum=50`. Never silently query 10,000 rows and slice them afterward. The Host can guide the model toward narrower filters or paginate within budget, while **never escalating permissions**.

### Scenario 2: Client Presents Another Tenant's Cursor

A Client connected as `bob` in tenant `beta` submits a cursor issued to `alice` in `alpha`. Even if unexpired and validly signed, the Server must compare against the current tenant and scope and reject it. Decoding `tenant=alpha` from the token and querying with it is a **severe authorization flaw**.

### Scenario 3: Exactly 50 Items Exceed 16 KiB

The Server fetches 50 valid items, yet serialized JSON exceeds the budget. The Server should shrink the item count, recompute `hasMore`, and issue a cursor pointing to the **last item actually returned**, or return a contract-defined error. Truncating JSON at byte 16,384 hands the Client broken JSON and obscures which items were read.

### Scenario 4: JSON-RPC Succeeds While Tool Result Errors

The Client receives `tools/call` with `result.isError=true` and code `CURSOR_EXPIRED`. This is a business error returned over MCP by the Server, not proof that HTTP/STDIO transport broke. The Host can suggest restarting from page 1, log the correlation ID, and avoid endlessly replaying the same cursor.

### Self-Check Questions

1. Why does `maxLength` not replace a UTF-8 byte limit?
2. Does `default: 20` in JSON Schema guarantee the Server automatically fills 20 when the Client omits `pageSize`?
3. When multiple orders share `updatedAt`, why must `orderId` be added to the sort key?
4. Does a signed cursor allow skipping tenant authorization checks?
5. When a page exceeds the byte cap, why must the cursor be computed from the last returned item?
6. How does `isError=true` differ from a JSON-RPC `error`?
7. Should "no matching orders" be represented as an empty result or an error? Which would you choose for a search API?
8. How does raising `maxPageSize=100` affect backend load, token budgets, and legacy Clients?
9. Why does an `HTTP 200` response not prove a tool completed its business task?
10. Which tests prove `ChatClient` actually invoked the MCP Server instead of the LLM hallucinating an answer?

**Takeaway:** JSON Schema describes the **input contract**, while the Server must **enforce bounds and permissions**. A production-ready MCP tool for Spring AI needs deterministic pagination, scope-bound cursors, byte/token-budgeted outputs, and coded business errors. Only by separating **protocol errors**, **transport failures**, and **tool error results** can the Host safely invoke tools, retry, halt pagination, and present reliable results to users.
