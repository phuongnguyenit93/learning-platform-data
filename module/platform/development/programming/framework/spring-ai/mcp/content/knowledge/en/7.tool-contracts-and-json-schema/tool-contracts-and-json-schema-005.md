# Input Validation at the Schema Layer and Business Layer

> **Chapter:** Tool Contracts and JSON Schema Design  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI implements the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts under a unified contract. When `ChatClient` or an MCP Client invokes a tool, incoming arguments may originate from an AI model, a user, or an external system. The MCP Server must validate both **data structure** and **business rules** before performing any action.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish JSON Schema validation from business validation, authentication, and authorization.
2. Design an `inputSchema` for an MCP tool with type constraints, required fields, bounds, and formats.
3. Understand why publishing schema metadata via `tools/list` does not mean every input is automatically validated on the server.
4. Apply checks at both the tool boundary and the service layer in a Spring AI application.
5. Classify JSON-RPC errors, tool argument errors, and business errors; return actionable information without leaking sensitive data.
6. Test scenarios covering missing/invalid parameters, exhausted resources, insufficient permissions, concurrency, and duplicate calls.

## 1. Two Validation Layers Answer Different Questions

Suppose an inventory-management MCP Server exposes a `reserve_stock` tool to hold stock before creating an order. The client sends:

- `sku`: product code such as `SKU-001`.
- `warehouseId`: warehouse code such as `WH-A1`.
- `quantity`: quantity to reserve.
- `requestKey`: key preventing duplicate execution of a side-effecting request.

JSON Schema can reject `quantity: "4"` because it is a string rather than an integer, or reject `quantity: -1` because it falls below the minimum. However, a schema cannot know how much inventory remains in the warehouse, whether that SKU exists, or whether the caller is authorized to operate on that warehouse.

| Layer | Question Answered | Example |
| --- | --- | --- |
| **Schema validation** | Do arguments match the shape and static rules of the contract? | `quantity` is an integer from 1 to 50 |
| **Business validation** | Are arguments valid against current domain state and rules? | The warehouse has enough stock to reserve 4 units |
| **Authentication/authorization** | Who is calling and are they permitted to perform this operation? | Staff member in the tenant managing warehouse `WH-A1` |
| **Transaction/idempotency** | Is the operation safe under concurrency or retries? | Two retries do not reserve stock twice |

~~~mermaid
flowchart TD
    A["ChatClient / MCP Client"] --> B["MCP Server receives tools/call"]
    B --> C{"Valid against input schema?"}
    C -- "No" --> D["Reject: invalid input data"]
    C -- "Yes" --> E["Resolve identity from trusted source"]
    E --> F{"Authorized to act?"}
    F -- "No" --> G["Reject per policy"]
    F -- "Yes" --> H{"Business rules satisfied?"}
    H -- "No" --> I["Return business error"]
    H -- "Yes" --> J["Execute atomically / deduplicate"]
    J --> K["Return structured MCP result"]
~~~

**Core point:** the schema describes the contract and can assist structural validation; the service layer must safeguard domain correctness and access control at execution time. Neither layer can replace the other.

## 2. JSON Schema in MCP Tools

An MCP Server publishes tool metadata via `tools/list`. Each tool has a name, description, and `inputSchema`; clients read the schema to construct valid arguments.

Example `reserve_stock` tool:

~~~json
{
  "name": "reserve_stock",
  "description": "Reserve stock quantity at a warehouse the caller is authorized to manage.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "sku": {
        "type": "string",
        "description": "Product SKU, e.g., SKU-001.",
        "minLength": 3,
        "maxLength": 32,
        "pattern": "^[A-Z0-9-]+$"
      },
      "warehouseId": {
        "type": "string",
        "description": "Warehouse ID, e.g., WH-A1.",
        "pattern": "^WH-[A-Z0-9]{2,12}$"
      },
      "quantity": {
        "type": "integer",
        "description": "Quantity to reserve.",
        "minimum": 1,
        "maximum": 50
      },
      "requestKey": {
        "type": "string",
        "description": "Unique key for the business request.",
        "minLength": 8,
        "maxLength": 80
      }
    },
    "required": ["sku", "warehouseId", "quantity", "requestKey"],
    "additionalProperties": false
  }
}
~~~

This is a **deliberate target schema** to teach contract design; it does not claim Spring AI automatically derives all `pattern`, `minimum`, and `additionalProperties` keywords from a Java method. When using auto-generated schemas, inspect the actual `inputSchema` published by the MCP Server.

### 2.1. Keywords to Know

| Keyword | Function | Example |
| --- | --- | --- |
| `type` | JSON data type | `object`, `string`, `integer`, `number`, `boolean`, `array` |
| `properties` | Fields inside an object | `sku`, `quantity` |
| `required` | List of mandatory property names | `["sku", "quantity"]` |
| `additionalProperties` | Controls undeclared properties | `false` to reject unknown fields |
| `enum` | Set of permitted values | `["NORMAL", "PRIORITY"]` |
| `minimum` / `maximum` | Numeric bounds | 1 to 50 |
| `minLength` / `maxLength` | String length bounds | 8 to 80 |
| `pattern` | String regex constraint | `^[A-Z0-9-]+$` |
| `items` / `minItems` / `maxItems` | Array element schema and size bounds | List of SKUs |
| `description` | Explains semantics to clients and models | "Warehouse ID you are permitted to manage" |
| `default` | Declarative default value | `false` for optional flag |

**`description` does not enforce validation.** `default` also does not guarantee a validator or MCP SDK injects missing values. If you rely on defaults, server code must apply them explicitly.

`format` values like `date` or `date-time` describe intended formatting, yet automatic enforcement depends on dialect, validator library, and configuration. When dates or times affect business logic, parse and validate them on the server.

### 2.2. Distinguishing Missing Fields, Null, and Wrong Types

Compare:

~~~json
{"sku": "SKU-001"}
~~~

~~~json
{"sku": "SKU-001", "quantity": null}
~~~

~~~json
{"sku": "SKU-001", "quantity": "4"}
~~~

~~~json
{"sku": "SKU-001", "quantity": 0}
~~~

If `quantity` is in `required`, the first object is missing the field. The second includes the field, but `null` is not `integer`. The third passes a string. The fourth passes an integer that violates `minimum: 1`. A schema-compliant validator marks each of these invalid under its corresponding constraint.

Do not assume a Java mapper rejects or coerces values exactly as you expect. Some mappers convert numeric strings into `Integer`; test actual behavior on the MCP endpoint instead of relying on implicit coercion.

### 2.3. Adding Optional Fields

If `lookup_stock` adds `includeReserved`:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "includeReserved": {
      "type": "boolean",
      "description": "Whether to include reserved stock.",
      "default": false
    }
  },
  "required": ["sku"]
}
~~~

Legacy clients can still send only `sku`. The server must assign `false` as the default in code rather than assuming the schema does it automatically. Adding a new field to `required` usually breaks legacy requests that omit it.

## 3. Data Flow from `tools/call` to the Business Layer

An MCP Client may send:

~~~json
{
  "jsonrpc": "2.0",
  "id": "request-21",
  "method": "tools/call",
  "params": {
    "name": "reserve_stock",
    "arguments": {
      "sku": "SKU-001",
      "warehouseId": "WH-A1",
      "quantity": 4,
      "requestKey": "reserve-2026-001"
    }
  }
}
~~~

Meaning:

- `method: "tools/call"` belongs to the MCP protocol.
- `params.name` is the business tool name.
- `params.arguments` holds the payload to validate against `inputSchema`.
- `id` is the JSON-RPC ID correlating request and response—**distinct** from the reservation operation's `requestKey`.

**Never use the JSON-RPC request ID as an idempotency key.** Clients may retry with a fresh ID; JSON-RPC IDs have protocol-level correlation scope and lack transaction semantics.

### 3.1. Must the Server Validate the Full Schema Itself?

MCP requires publishing an accurate contract, yet **you must not assume** every MCP SDK or Spring AI version automatically enforces every JSON Schema keyword you publish. Sometimes the framework performs basic type/parameter checks; additional constraints require a dedicated validator or custom logic.

| Location | Purpose | What Is Still Missing |
| --- | --- | --- |
| MCP Client/model | Helps build valid arguments | Other callers may bypass it; models still make mistakes |
| JSON-RPC decoder | Validates syntax and message framing | Unaware of domain state |
| Server schema validator | Checks `arguments` against published schema | Cannot verify stock levels or permissions |
| Tool adapter / service | Enforces domain boundaries | Must actually be implemented |
| Database/transaction | Protects data under concurrency | Does not replace explicit argument validation |

Because a server may receive calls from other clients or newer models, **server-side validation is mandatory for safe design**, even when clients have already read `tools/list`.

## 4. How Does Business Validation Differ from Schema Validation?

| Rule | Primary Layer | Reason |
| --- | --- | --- |
| `quantity` is an integer | Schema | Static type rule |
| `quantity` is between 1 and 50 | Schema + server | Static range |
| `sku` matches code pattern | Schema | String syntax |
| `warehouseId` must be present | Schema | Required field |
| SKU exists in the database | Business | Dynamic state |
| Warehouse stocks that SKU | Business | Cross-entity relationship |
| Caller has permission to manage warehouse | Authorization | Identity-dependent |
| Warehouse has sufficient available stock | Business/database | Changes over time |
| Request was not already processed for this key | Idempotency | Depends on transaction history |
| Two concurrent reservations cannot oversell stock | Transaction | Requires atomicity |

A schema only verifies that `warehouseId` looks like a warehouse code; it does not determine which tenant owns the warehouse. A regex-matching `sku` might not exist at all. And a schema-valid `quantity: 4` still cannot proceed when only 2 units remain.

## 5. Spring AI Example: `@Tool` and Service Layer

In Spring AI releases supporting `@Tool` and `@ToolParam`, a tool can be structured as follows:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class InventoryTools {

    private final InventoryService inventoryService;
    private final CallerContext callerContext;

    public InventoryTools(
            InventoryService inventoryService,
            CallerContext callerContext) {
        this.inventoryService = inventoryService;
        this.callerContext = callerContext;
    }

    @Tool(
        name = "reserve_stock",
        description = "Reserve stock at an authorized warehouse."
    )
    public ReservationOutcome reserveStock(
            @ToolParam(description = "Product SKU") String sku,
            @ToolParam(description = "Warehouse ID") String warehouseId,
            @ToolParam(description = "Quantity") Integer quantity,
            @ToolParam(description = "Idempotency request key") String requestKey) {

        InputChecks.validate(sku, warehouseId, quantity, requestKey);

        // Obtain trusted identity from the application, never from arguments.
        String tenantId = callerContext.requireTenantId();

        // Service must verify permissions, stock, and execute atomically.
        return inventoryService.reserveAtomically(
                tenantId, sku, warehouseId, quantity, requestKey);
    }
}
~~~

`InventoryService`, `CallerContext`, `ReservationOutcome`, and `InputChecks` in this example are **application classes you define yourself**, not built-in Spring AI types. The tool must be registered with the MCP Server using the API of your starter/SDK version.

Static server-side checks can be written as:

~~~java
final class InputChecks {

    private InputChecks() {}

    static void validate(
            String sku, String warehouseId,
            Integer quantity, String requestKey) {

        if (sku == null || !sku.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("INVALID_SKU");
        }

        if (warehouseId == null
                || !warehouseId.matches("WH-[A-Z0-9]{2,12}")) {
            throw new IllegalArgumentException("INVALID_WAREHOUSE_ID");
        }

        if (quantity == null || quantity < 1 || quantity > 50) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        if (requestKey == null || requestKey.length() < 8
                || requestKey.length() > 80) {
            throw new IllegalArgumentException("INVALID_REQUEST_KEY");
        }
    }
}
~~~

In production, you can use a JSON Schema validator or Jakarta Bean Validation. However, **`@ToolParam` is descriptive parameter metadata**; do not assume it enforces `minimum`, `pattern`, or `additionalProperties` automatically. Similarly, putting `@Min` or `@NotNull` on a parameter object does not guarantee validation triggers through MCP unless you configure and test where `Validator` is actually invoked.

The snippet above illustrates validation placement and semantics; it is not a standalone Spring Boot application ready to run without implementing the missing service classes.

### 5.1. Verifying the Published Schema

After registering the tool:

1. Call `tools/list` from an MCP Client or diagnostic inspector.
2. Save the actual `inputSchema`.
3. Compare it against your design constraints: `required`, `type`, `minimum`, `pattern`, and `additionalProperties`.
4. If the generated schema omits constraints, use the custom schema mechanism supported by your **specific SDK version** or reinforce with explicit application descriptions and validation.
5. Invoke `tools/call` with intentionally invalid inputs; verify the server rejects them before any side effects occur.

Never assume that because Java accepts `Integer quantity`, every string `"4"` is automatically rejected. You may need raw-argument validation prior to binding or a properly configured validator.

## 6. Checking Permissions and Business State

### 6.1. Identity Must Come from a Trusted Source

Never allow clients to claim they belong to another tenant:

~~~json
{
  "sku": "SKU-001",
  "warehouseId": "WH-A1",
  "quantity": 4,
  "tenantId": "another-tenant",
  "isAdmin": true
}
~~~

Caller-supplied `tenantId` and `isAdmin` fields prove nothing about permissions. Under a closed schema (`additionalProperties: false`), they are also undeclared properties.

The business layer should resolve identity from the application's authenticated request context or trusted security context, then enforce:

~~~text
caller = securityContext.requireAuthenticatedCaller()
requirePermission(caller, "stock:reserve", warehouseId)
product = productRepository.findVisible(caller.tenantId, sku)
warehouse = warehouseRepository.findAccessible(caller, warehouseId)
require(product != null && warehouse != null)
require(product.allowedAt(warehouse))
~~~

This is **pseudocode**, not a Spring Security API. When exposing an MCP Server over HTTP, enforce authentication and scopes per policy. Over STDIO, understand process trust boundaries. Regardless of transport, the service layer must enforce operation permissions.

Sometimes a generic error should be returned for unauthorized entities to avoid revealing that another tenant's SKU or warehouse exists.

### 6.2. Avoiding Concurrency Bugs When Checking Inventory

The following pattern suffers from a race condition:

~~~text
available = readStock(sku, warehouseId)  // reads 5
if available >= 4:
    writeStock(available - 4)
~~~

Two concurrent requests can both read 5 and both conclude 4 units are available. To prevent this, the service must use transactions, conditional updates, or appropriate locking.

Atomic update example:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND warehouse_id = :warehouse_id
  AND available_quantity >= :quantity;
~~~

Then inspect the affected row count. If 0, do not blindly assume the SKU does not exist; stock may be exhausted, permission may be missing, or another condition may not match. Design responses according to policy and permitted visibility.

The SQL above is an **illustrative fragment**, omitting reservation row insertion, auditing, and full transaction boundaries. Production systems require transactions matching their database and inventory model.

### 6.3. Preventing Duplicate Execution

`reserve_stock` has side effects. If the connection drops after the server commits the reservation, the MCP Client may miss the response and retry.

`requestKey` works only when the server guarantees:

- The key is scoped to identity/tenant and operation type.
- Same key + same payload returns the previously recorded state or outcome **without writing a second time**.
- Same key + different payload is rejected as a conflict.
- Checking and recording the key is atomic with the underlying mutation; never keep it solely in one instance's RAM across multi-instance deployments.
- The application manages keys reliably; never expect the AI model to always remember and reuse the exact key.

The JSON-RPC `id` only pairs requests and responses. It never replaces `requestKey` at the business layer.

## 7. Representing Input Errors and Business Errors

Distinguish three error categories:

| Error Category | Examples | Meaning |
| --- | --- | --- |
| Protocol error | Malformed JSON, unknown JSON-RPC method | Request could not be processed properly at protocol level |
| Tool argument error | Wrong type for `quantity`, missing `sku` | Input fails contract requirements |
| Business/permission error | Out of stock, unauthorized for warehouse | Valid shape, but operation is invalid |

JSON-RPC defines a protocol-level `error` object, for example:

~~~json
{
  "jsonrpc": "2.0",
  "id": "request-22",
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
~~~

Code `-32602` is the standard JSON-RPC code for invalid parameters. **Do not assume** every invalid tool input automatically produces `-32602`; some MCP SDKs or adapters map validation errors into tool execution results instead.

When a tool is invoked but business execution fails, MCP can represent execution failure via `CallToolResult` with `isError: true`:

~~~json
{
  "jsonrpc": "2.0",
  "id": "request-23",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "INSUFFICIENT_STOCK: Not enough inventory to reserve the requested quantity."
      }
    ],
    "isError": true
  }
}
~~~

This illustrates the **wire message when an adapter builds a failed tool result**. If a Java method simply returns a DTO like `ReservationOutcome`, the SDK may serialize it as a normal tool result; emitting `isError: true` requires using your MCP SDK's error/result API. Likewise, throwing `IllegalArgumentException` does not guarantee a specific JSON-RPC error structure by itself.

### 7.1. Guidelines for Designing Error Responses

1. Return clear, stable error codes such as `INVALID_QUANTITY`, `INSUFFICIENT_STOCK`, `REQUEST_CONFLICT`.
2. Guide callers on whether to **fix input**, **request access**, **retry later**, or **check status**.
3. Never return stack traces, SQL, tokens, secrets, or another tenant's data to the model.
4. Never treat a timeout as proof that the operation did not execute.
5. Log tool name, request ID, timestamp, and error code; redact sensitive fields inside arguments.
6. Separate transport errors, JSON-RPC errors, and business errors in metrics and tests.

If an application intentionally returns `{"accepted":false,"code":"INSUFFICIENT_STOCK"}` inside a successful tool result, clients must understand that convention. Do not assume clients automatically interpret `accepted: false` as `isError: true`.

## 8. Keeping Contracts Consistent Across Upgrades

When altering a schema, assess impact on legacy clients.

| Change | Assessment |
| --- | --- |
| Add optional field with default preserving current behavior | Usually compatible |
| Require a brand-new field | Breaks legacy requests |
| Change `quantity` from integer to string | Breaks type compatibility |
| Tighten `maximum` from 50 to 20 | May break existing calls |
| Add `additionalProperties: false` | May break callers previously sending extra fields |
| Change meaning of result status codes | Breaks semantics even though JSON still parses |
| Change access permissions | Must migrate per policy; never skip permission checks |
| Change transport or MCP capabilities | May prevent older clients from connecting |

For major changes, keep v1 running and publish `reserve_stock_v2`. Both versions can share the underlying business service with proper authorization and transactions. What must be tested is that **legacy requests still perform their promised behavior**, not merely that legacy JSON still parses.

The Spring AI BOM manages library dependency versions; it does not guarantee tool `inputSchema` or business validation remains unchanged. On upgrades, re-check `tools/list` and run `tools/call` against live MCP Client/Server builds.

## 9. Testing Validation Layer by Layer

A test suite should include:

| Case | Input or Condition | Expectation |
| --- | --- | --- |
| S1 | Missing `sku` | Reject input; write logic not called |
| S2 | `quantity: "4"` | Reject type mismatch per schema |
| S3 | `quantity: null` | Reject when contract requires integer |
| S4 | `quantity: 0` | Reject below minimum |
| S5 | `quantity: 51` | Reject above maximum |
| S6 | `sku: "sku 001"` | Reject pattern mismatch |
| S7 | Undeclared `isAdmin` present | Reject if `additionalProperties: false` is enforced |
| S8 | `requestKey` too short | Reject length violation |
| B1 | Schema-valid input, non-existent SKU | Business error; no reservation written |
| B2 | Schema-valid input, unauthorized caller | Denied per policy |
| B3 | Schema-valid input, quantity exceeds stock | `INSUFFICIENT_STOCK`; no write |
| B4 | Two concurrent calls exceeding remaining stock | Never creates negative inventory |
| B5 | Retry with same key and payload | No duplicate execution |
| B6 | Same key with different payload | `REQUEST_CONFLICT` error |
| B7 | Timeout after write committed | Safe status lookup / retry behavior |
| B8 | Legacy client omitting new optional field | Preserves backward-compatible default behavior |

### 9.1. Standalone JSON Schema Testing

Fetch the actual `inputSchema` from `tools/list` and test both objects with a compatible validator:

~~~json
{"sku":"SKU-001","warehouseId":"WH-A1","quantity":4,"requestKey":"reserve-2026-001"}
~~~

~~~json
{"sku":"SKU-001","warehouseId":"WH-A1","quantity":"4","requestKey":"reserve-2026-001"}
~~~

Under the example schema, the first object is valid while the second fails type checking. If a client-side validator rejects the second payload yet the server still accepts it, inspect the mapper/validator at the server boundary.

### 9.2. Testing with a Real MCP Client

1. Connect and call `initialize`; verify MCP version and capabilities.
2. Call `tools/list` and capture the published `inputSchema`.
3. Call `tools/call` with valid payloads and verify results.
4. Execute cases S1–S8 and record the actual SDK error shapes.
5. Execute cases B1–B8 and verify database state and permissions rather than just comparing text.
6. Test two concurrent requests as well as timeout/retry flows on side-effecting tools.
7. Test via `ChatClient` with natural-language prompts, observing selected tools and model-generated arguments.

`ChatClient` tests vary across models. Direct JSON-RPC contract tests must remain the authoritative baseline for schema validation.

### 9.3. Cross-Checking Published Rules Against Enforcement

| Field | Published Schema | Service Must Enforce |
| --- | --- | --- |
| `sku` | String, pattern, length 3–32 | Valid format, exists, belongs to tenant |
| `warehouseId` | String matching warehouse pattern | Warehouse exists and caller is authorized |
| `quantity` | Integer 1–50 | Sufficient stock, atomic update |
| `requestKey` | String length 8–80 | Unique key bound to context and payload |

Both columns require tests. Never publish one constraint in the schema while the service silently enforces a different static rule unknown to clients.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "The LLM read the schema so no validation is needed" | Invalid arguments reach the server | Server-side validation |
| Writing only `description` or `@ToolParam` | Constraints may remain metadata-only | Verify published schema and enforcement |
| Trusting `tenantId`/`isAdmin` from `arguments` | Privilege escalation | Resolve identity from trusted auth context |
| Separate stock read followed by stock write | Race condition | Transactions or atomic conditional updates |
| Deduplicating by JSON-RPC `id` | Retries can reserve stock twice | Business-layer idempotency key |
| Returning exception stack traces to the model | Leaks system internals | Return stable error codes; log redacted details |
| Conflating business errors with `-32602` | Client mishandles errors | Separate error layers and test |
| Changing required/schema rules without testing old clients | Breaks compatibility | Regression tests on realistic requests |
| Ignoring unknown fields | Unexpected parameters slip through | Server-side allowlist/validator |

## 11. Hands-On Exercise

Build a **Spring AI MCP Server** exposing `reserve_stock` and an **MCP Client + `ChatClient`** application to assist sales staff.

**Requirements:** the tool accepts `sku`, `warehouseId`, `quantity`, and `requestKey`. The schema rejects wrong types, missing fields, malformed codes, quantities outside 1–50, and unknown fields. The service permits only warehouses authorized for the caller, existing SKUs, sufficient inventory, and atomic execution. Retrying the same request must not write twice. Errors must be clear and leak no secrets.

**Steps:**

1. Design `inputSchema` and a suite of valid/invalid requests.
2. Register the tool with Spring AI MCP Server for your SDK version.
3. Call `tools/list` and compare the returned schema against your design; configure explicit schema overrides if auto-generation omits constraints.
4. Implement static validation on the server; add service logic for authorization, SKU-warehouse association, and stock checks.
5. Verify atomic writes and `requestKey` binding to tenant and payload.
6. Run cases S1–S8 and B1–B8, specifically testing concurrent calls and timeout retries.
7. Invoke via `ChatClient`, inspect model-generated arguments, and handle errors properly on the client.
8. Emit diagnostic logs with sensitive data masked. If using STDIO transport, write logs to stderr so stdout stays clean.

**Completion criteria:** `tools/list` publishes the intended schema; invalid inputs never execute; the service preserves invariants under concurrency and retries; unauthorized callers are blocked; and the MCP Client receives actionable error details.

## 12. Self-Check

**1. `quantity: 4` is schema-valid; why might the tool still reject it?**  
Because stock may be insufficient, the caller may lack warehouse permission, the SKU may not be stocked there, or the request was already processed. Those are business and authorization checks.

**2. If `required` includes `quantity`, is `quantity: null` valid?**  
No. The field is present, yet `null` does not satisfy `type: "integer"`.

**3. Does `@ToolParam` guarantee every JSON Schema rule is enforced?**  
No. Verify the schema actually published by the server and run server/service validators matching your SDK version.

**4. Must out-of-stock always return `-32602 Invalid params`?**  
No. Inputs can be syntactically valid while business logic fails; adapters may represent this as a tool result with `isError: true` or a consistent business error contract.

**5. Two concurrent requests both read 5 items in stock and reserve 4; which layer needs fixing?**  
The service/database layer must guarantee atomic updates or proper transactions.

**6. Can the JSON-RPC `id` serve as the default idempotency key?**  
No. `id` only correlates responses; duplicate prevention requires a business key persisted across retries and bound to identity and payload.

**7. Can `tenantId` or `isAdmin` sent inside `arguments` be trusted?**  
No. Authorization must rely on a trusted authentication context, never self-asserted client/model fields.

## Key Takeaways

In Spring AI MCP, `inputSchema` describes **what data a tool accepts** so clients and models construct valid arguments. The MCP Server must enforce validation at the input boundary, while the business layer checks **permissions, live state, atomicity, and idempotency**. Verify the schema published by `tools/list`, distinguish protocol errors from tool errors, and test both malformed inputs and concurrent execution. A reliable tool protects data even when a model or MCP Client sends unexpected arguments.
