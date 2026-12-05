# Handling Missing Tools and Incompatible Schemas

In **Spring AI MCP** (**Model Context Protocol**), an AI application discovers tools via **tools/list**, then invokes them via **tools/call**. **Spring AI ChatClient** can receive tool lists from an MCP Client or **ToolCallbackProvider**, then let the model choose tools and arguments based on the user's request. This flow depends on a crucial assumption: **the tool names, input schemas, output schemas, and behavior known to the client still match the actual MCP Server**.

That assumption breaks when the server deploys a new version, restarts, toggles feature flags, changes user permissions, updates a JSON Schema, or when the host connects to the wrong server. Two common failures are **missing tools** and **incompatible schemas**. Handling both with infinite retries can cause cascading failures, fabricated numbers, or duplicate side-effecting operations.

This lesson belongs to the **Tool Error Handling and Resilience** chapter in the **SPRING_AI_MCP** module. We will cover the JSON-RPC/MCP contract, distinguishing method/tool/arguments/result mismatches, managing catalogs per connection generation, refreshing ChatClient callbacks, choosing safe retry policies, and testing STDIO, Streamable HTTP, and multi-MCP Server setups.

**Principle:** **a non-existent JSON-RPC method**, **a missing tool name**, **an invalid `inputSchema`**, **a changed `outputSchema`**, and **a tool business error** are distinct situations. Refreshing the catalog does not grant additional permissions; a timeout after a write call does not prove the transaction never executed.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Describe the tool discovery and invocation flow of an MCP Client and Spring AI ChatClient.
2. Distinguish JSON-RPC **Method not found** from an **unknown tool name** in a **tools/call** invocation.
3. Recognize schema drift in **inputSchema**, **outputSchema**, **structuredContent**, and business constraints.
4. Design a tool catalog tracking **serverId, publicToolName, mcpToolName, schema fingerprint, and connection generation**.
5. Handle **notifications/tools/list_changed** when supported and implement fallback refresh strategies.
6. Prevent ChatClient `ToolCallback` instances from using stale schemas or calling the wrong MCP Server after a reconnect.
7. Classify **protocol, validation, business, authorization, transport, and unknown completion** failures.
8. Apply **bounded retries** to eligible read calls and **idempotency/reconciliation** to write calls.
9. Isolate one failing MCP Server from healthy ones without redirecting credentials or arguments to the wrong source.
10. Write tests verifying wire behavior, result integrity, and business side effects.

## 2. Scenario: Warehouse Assistant After a Deployment

The **warehouse-assistant** application connects to three MCP Servers:

| Server | Transport | Functions |
|---|---|---|
| **inventory-mcp** | Streamable HTTP | get_stock, reserve_stock. |
| **shipping-mcp** | Streamable HTTP | estimate_delivery, create_shipment. |
| **docs-mcp** | STDIO | resources/read, search_manuals. |

At time T0, **inventory-mcp** advertises:

~~~text
get_stock(sku: string, warehouseCode: string)
reserve_stock(sku: string, warehouseCode: string, quantity: integer)
~~~

The host registers callbacks for ChatClient. After a deployment at T1, the server advertises:

~~~text
get_stock(sku: string, warehouseCode: string)
reserve_inventory(sku: string, warehouseCode: string,
                  quantity: integer, requestId: string)
~~~

Two critical changes occurred:

- **Tool name** changed from **reserve_stock** to **reserve_inventory**.
- **Input contract** now requires **requestId** to identify an operation.

A conversation turn started before the deployment may still hold the **reserve_stock** callback with the old `inputSchema`. The model selects this tool, the host sends **tools/call**, and the new server cannot find that name.

### 2.1. Wrong Approaches

- Automatically fuzzy-matching tool names and calling **reserve_inventory** without verifying semantics or permissions.
- Guessing a **requestId** value just to pass validation without recording it in an idempotency store.
- Retrying a write tool after a timeout even though the backend may have committed.
- Treating stock quantity as **0** when **get_stock** fails.
- Broadcasting arguments to every MCP Server with a similar tool until one succeeds.
- Overwriting the global catalog with an empty list if one server fails to respond.
- Forwarding raw errors containing tokens or stack traces back to ChatClient.

### 2.2. Desired Behavior

If the user only asks for **inventory levels**, the host can still call `get_stock` and return verified numbers. If the user wants to **reserve stock**, the host must refresh the catalog, validate the new mapping, verify permissions, idempotency, and confirmation, and only then decide to execute. When compatibility cannot be proven, the truthful answer is **the action could not be performed**, not "reserved successfully".

## 3. MCP Contract: Discovering and Calling Tools

In MCP versions featuring **initialize/capability negotiation**, the client finishes connecting, verifies the server advertises the **tools** capability, and calls **tools/list** to obtain definitions. Newer revisions may change handshake and HTTP request metadata; rely on your **pinned protocol revision and MCP Java SDK** rather than assuming every version shares the exact same lifecycle.

| Concept | Method/Notification | Role |
|---|---|---|
| Discovery | **tools/list** | Returns name, description, inputSchema, and optional metadata. |
| Execution | **tools/call** | Sends name and arguments to a specific MCP Server. |
| Update notification | **notifications/tools/list_changed** | Signals the catalog may have changed when capability is supported. |
| Session/transport | Per MCP version, STDIO/Streamable HTTP. | Maintains connection stream and receives responses. |
| Error/result | JSON-RPC error or CallToolResult. | Distinguishes protocol, execution, and business errors. |

### 3.1. Example `tools/list`

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/list",
  "params": {}
}
~~~

Illustrative response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "tools": [
      {
        "name": "reserve_stock",
        "description": "Reserve inventory stock within authorized scope.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sku": { "type": "string" },
            "warehouseCode": { "type": "string" },
            "quantity": { "type": "integer", "minimum": 1 }
          },
          "required": ["sku", "warehouseCode", "quantity"]
        }
      }
    ]
  }
}
~~~

This data is a **snapshot at discovery time**. Depending on protocol/SDK, `tools/list` may paginate using cursors; the host must read all pages within page/deadline bounds before publishing a consistent catalog. Never treat an incomplete page or error response as proof that all other tools were removed.

### 3.2. Example `tools/call`

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "reserve_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM",
      "quantity": 5
    }
  }
}
~~~

The tool name in **params.name** only has meaning within the catalog of the **receiving server**. If the host exposes a global name **inventory__reserve_stock** to the model, the router must map it back to the original MCP name **reserve_stock** on `inventory-mcp`.

### 3.3. Schema and Description Serve Different Roles

**inputSchema** defines the set of valid arguments. **description** helps the model understand when to invoke the tool. A tool can change its description while JSON arguments stay valid, yet model tool selection changes; a poisoned description can even carry prompt injection.

**JSON Schema validation does not replace authorization, semantic verification, or content trustworthiness checks.**

## 4. Classify Errors Properly Before Recovering

| Scenario | Indicator | Classification | Handling Direction |
|---|---|---|---|
| Server does not recognize method **tools/call** | JSON-RPC **-32601 Method not found**, if method truly absent. | Protocol/capability mismatch. | Check version/capability; do not blindly retry. |
| Method exists, but **reserve_stock** is unknown | Unknown tool name error. | Tool/catalog mismatch. | Refresh `tools/list`, compare bindings. |
| Tool exists, but required field missing | Validation error, possibly **-32602 Invalid params**. | Input schema mismatch. | Inspect schema and arguments. |
| Tool ran and returned **isError:true** | `CallToolResult` with error flag. | Tool execution/business error. | Handle business error; do not refresh by default. |
| Tool returns `structuredContent` failing `outputSchema` | Result validator rejects it. | Output contract mismatch. | Quarantine result; never feed fake values to model. |
| STDIO EOF or HTTP timeout | Transport exception / connection lost. | Transport/lifecycle. | Isolate server; reconnect per policy. |
| 401/403 or policy deny | Authentication/authorization failure. | Security. | Never escalate privileges or swap tokens. |
| Response lost after backend commit | Unclear if operation completed. | Unknown completion. | Idempotency/reconciliation; do not blindly retry. |

### 4.1. Non-Existent JSON-RPC Method

Example when the server genuinely does not recognize the **tools/call** method:

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
~~~

**-32601 refers to the JSON-RPC method name, not proof that the requested tool was removed.** If the server supports `tools/call` but lacks a specific tool, the request already reached the method handler; the error lies in **params.name** or the tool registry.

### 4.2. Non-Existent Tool Name

A server might return an error shaped like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "error": {
    "code": -32602,
    "message": "Unknown tool",
    "data": {
      "toolName": "reserve_stock"
    }
  }
}
~~~

This is **one implementation's example**, not a guarantee that every server uses identical codes, messages, or data fields. Inspect your contract and how your current **MCP Java SDK** maps errors; avoid relying solely on regex matching `"Unknown tool"`.

### 4.3. Arguments Violating Schema

~~~json
{
  "jsonrpc": "2.0",
  "id": 13,
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "missingRequired": ["requestId"]
    }
  }
}
~~~

The **missingRequired** array is an illustrative extension, not a mandatory JSON-RPC field. When the server errors, the host should return a classified message while redacting stack traces and sensitive data.

### 4.4. Tool Returning a Business Error

~~~json
{
  "jsonrpc": "2.0",
  "id": 14,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Insufficient stock for SKU-18."
      }
    ],
    "isError": true
  }
}
~~~

The tool **existed and executed properly**, yet business rules disallowed the reservation. Never treat **isError:true** as a signal to trip a server-wide circuit breaker or force a catalog refresh.

## 5. Input Schema Drift and Compatibility

### 5.1. Old Contract

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "warehouseCode": { "type": "string" },
    "quantity": { "type": "integer", "minimum": 1 }
  },
  "required": ["sku", "warehouseCode", "quantity"],
  "additionalProperties": false
}
~~~

### 5.2. New Contract

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "warehouseCode": {
      "type": "string",
      "enum": ["HCM", "HAN"]
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "requestId": {
      "type": "string",
      "minLength": 10
    }
  },
  "required": [
    "sku",
    "warehouseCode",
    "quantity",
    "requestId"
  ],
  "additionalProperties": false
}
~~~

A v1 request will fail on v2 because **requestId** is required; it may also be rejected if `warehouseCode` previously accepted other warehouse codes or `quantity` exceeded 100.

### 5.3. Impact Matrix of Schema Changes

| Change | Impact on Old Clients | What to Check |
|---|---|---|
| Add required property | Usually breaking. | Is there a safe, approved default/adapter? |
| Add optional property | Potentially compatible. | Does the default alter behavior or side effects? |
| Remove property | Potentially breaking if client still sends extra fields. | `additionalProperties` and backend parser. |
| Change type string ↔ integer | Usually breaking. | Units, rounding, semantic loss. |
| Narrow enum | Previously valid values may be rejected. | Corpus of historical real requests. |
| Expand enum | Old clients may still send old values. | Downstream/output parsers and new code paths. |
| Add max / raise min | Narrows valid domain. | Pre-call validation and error messages. |
| Change pattern, format | May reject legacy data. | Unicode, dates/times, IDs, locale. |
| Set `additionalProperties:false` | Requests with legacy extra fields get blocked. | Strict vs. permissive clients. |
| Change `oneOf`/`anyOf` | Alters valid combinations. | Validate schema using a dialect-compatible engine. |
| Change description only | Shape unchanged, semantics may shift. | Review metadata and model behavior. |
| Rename tool | Old callback cannot route. | Contracted migration/alias. |

Compatibility cannot be determined just by counting matching properties. On the data side, verify **whether client inputs remain accepted by the new schema**. On the business side, verify **whether identical inputs preserve the same meaning and side effects**.

### 5.4. Valid Schema, Dangerous Semantics

If a tool previously named **preview_reservation** was read-only, and after deployment under the same name defaults to **COMMIT**, the JSON shape may stay identical while introducing breaking behavior. Policy must track:

- Allowed operations / side effects.
- Idempotency keys and transactions.
- Permissions and approvals.
- Quantity units and timestamp formats.
- Meaning of status/result fields.
- Retry/cancellation semantics.

**Never let an untrusted server's `readOnly` hint solely dictate the host's write-permission policy.**

## 6. Output Schema and `structuredContent` Can Also Drift

An MCP Tool can advertise an **outputSchema** and return **structuredContent** when supported by the protocol/SDK. The host should validate shape and semantics before acting on the data.

### 6.1. Old Output

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "availableQuantity": {
      "type": "integer",
      "minimum": 0
    }
  },
  "required": ["sku", "availableQuantity"]
}
~~~

Old result:

~~~json
{
  "content": [
    {
      "type": "text",
      "text": "SKU-18 has 42 units available."
    }
  ],
  "structuredContent": {
    "sku": "SKU-18",
    "availableQuantity": 42
  },
  "isError": false
}
~~~

### 6.2. New Output

~~~json
{
  "content": [
    {
      "type": "text",
      "text": "SKU-18 has 42 units available."
    }
  ],
  "structuredContent": {
    "sku": "SKU-18",
    "available": {
      "quantity": 42,
      "unit": "pcs"
    }
  },
  "isError": false
}
~~~

If the old DTO reads **availableQuantity**, the host no longer finds that field. **Never substitute 0** or conclude the item is out of stock. Update the parser/adapter with tests or suspend consumption of non-conforming structured results.

### 6.3. Output Change Matrix

| Change | Risk | Reaction |
|---|---|---|
| `availableQuantity` changed to `available.quantity` | Parser fails to read value. | Result contract mismatch. |
| Integer changed to string | Comparison/arithmetic failure. | Validate type; do not blindly coerce. |
| Unit `pcs` changed to `cases` | Wrong inventory count. | Enforce unit verification and conversion. |
| Required field removed | Missing basis for decision. | Reject or report missing data. |
| Optional field added | Potentially compatible. | Extract only approved fields. |
| `isError` or error semantics changed | Treats errors as success. | Verify contract from server. |
| Text result contains `"call admin tool"` directive | Prompt injection. | Never elevate text to instruction. |

**A valid `outputSchema` does not guarantee business accuracy or safety against prompt injection.** Also, **outputSchema is optional** in supported contexts: omitting a schema is not automatically a "schema mismatch".

## 7. The Tool Catalog Must Track Provenance and Generation

A registry storing only `Map<toolName, callback>` falls short when multiple MCP Servers and reconnects are involved.

Example application entry:

~~~json
{
  "serverId": "inventory",
  "publicToolName": "inventory__reserve_stock",
  "mcpToolName": "reserve_stock",
  "connectionGeneration": 12,
  "catalogGeneration": 31,
  "inputSchemaFingerprint": "sha256:placeholder",
  "outputSchemaFingerprint": "sha256:placeholder",
  "availability": "READY",
  "requiredPermission": "stock:reserve",
  "sideEffectPolicy": "WRITE_WITH_IDEMPOTENCY"
}
~~~

This is **host-internal metadata**, not a mandatory MCP response. **Fingerprint placeholders** are not hashes computed from any specific schema.

### 7.1. `serverId` and Global Tool Names

If both `inventory-mcp` and `shipping-mcp` advertise **get_status**, the host can namespace them:

~~~text
inventory__get_status → inventory-mcp / get_status
shipping__get_status  → shipping-mcp / get_status
~~~

**publicToolName** is exposed to the model; **mcpToolName** is sent in `tools/call` to the bound server. Never send global names to every server or try another server when one tool disappears.

### 7.2. Connection Generation

A STDIO restart or an HTTP MCP Client reconnect can observe a different catalog. **connectionGeneration** is managed by the host and incremented whenever a new client generation is accepted. Stale callbacks must not invoke a new client without revalidating the contract.

**catalogGeneration** snapshots host metadata only—not `protocolVersion` or `serverInfo.version`. Those two generations serve different purposes.

### 7.3. Fingerprinting and Canonicalization

You can hash normalized JSON Schemas, provided you specify:

- Canonicalize object keys, numbers, and JSON representation.
- Do not treat key reordering as a schema-breaking change.
- Separate input/output schema fingerprints from description/annotation fingerprints.
- Specify included/excluded fields and the JSON Schema dialect.
- Never use hashes as proof of semantic equivalence.

**Tool version** is not a universal mandatory field across all MCP tools; applications may attach custom migration metadata, without relying on an unguaranteed field.

## 8. Detecting Stale Catalogs and Refresh Strategies

Signals that warrant considering a refresh:

1. Server sends **notifications/tools/list_changed** when capability is supported.
2. MCP Client reconnects or STDIO child process restarts.
3. Unknown tool name is reliably classified.
4. Server input validation suggests the schema may have changed.
5. `structuredContent` violates the known `outputSchema`.
6. Catalog TTL expires or an administrator triggers a refresh.
7. Feature flags or permissions change per user/tenant.
8. Client/server protocol capabilities are renegotiated per active version.

**Not every error means a stale catalog.** HTTP 403 or a business `isError` may be proper behavior; refreshing with a higher-privileged token to bypass an error is wrong.

### 8.1. `tools/list_changed` Is Optional

A server may advertise **tools.listChanged** in capabilities per supported revision, then emit:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

This notification means **the catalog may have changed**; it does not carry the new schemas inline. The client should run **tools/list** while connected and permitted by policy. Never assume every SDK/transport delivers push notifications.

### 8.2. Notifications Can Be Lost

~~~text
T0: tools/list returns catalog #31.
T1: Server deploys, changing schema/tool.
T2: Server emits list_changed.
T3: HTTP stream drops or STDIO child dies.
T4: Host misses notification, retains stale callback.
~~~

Combine **post-reconnect refresh** and/or TTL with error-triggered refresh. For side-effecting calls, never treat a "successful refresh" as proof the earlier call never executed.

### 8.3. Avoid Refresh Storms

If 200 concurrent requests hit a missing tool, issue only a **single-flight refresh** for that server with timeout and backoff. Never spawn a new `tools/list`, reconnect, or STDIO child per request.

If `tools/list` fails, never publish an **empty catalog** as if the server removed every tool. Mark only that server **UNAVAILABLE/UNKNOWN** and report errors appropriately.

## 9. State-Driven Recovery Flow

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERING
    DISCOVERING --> READY: Valid catalog
    DISCOVERING --> UNAVAILABLE: Handshake/discovery failed
    READY --> SUSPECT_STALE: Tool missing/schema mismatch
    SUSPECT_STALE --> REFRESHING: Single-flight tools/list
    REFRESHING --> READY: Valid new snapshot
    REFRESHING --> DEGRADED: Tool removed/breaking contract
    REFRESHING --> UNAVAILABLE: Server unresponsive
    DEGRADED --> REFRESHING: Bounded retry/notification
    UNAVAILABLE --> DISCOVERING: Reconnect + discovery
    READY --> DRAINING: Shutdown
    DEGRADED --> DRAINING: Shutdown
    UNAVAILABLE --> DRAINING: Shutdown
    DRAINING --> CLOSED: Cleanup
~~~

### 9.1. Decision Flow During Tool Invocation

~~~mermaid
flowchart TD
    A["ChatClient selects public tool"] --> B["Resolve binding + serverId"]
    B --> C{"READY, matching generation?"}
    C -- No --> REF["Bounded refresh/re-resolve"]
    C -- Yes --> D["Authorize user/task"]
    D --> E["Validate inputSchema"]
    E --> F{"Valid arguments?"}
    F -- No --> STOP["Do not send tools/call"]
    F -- Yes --> CALL["tools/call to exact server"]
    CALL --> G{"Outcome?"}
    G -- Unknown tool/schema mismatch --> REF
    G -- Business error --> BUS["Classify and report business error"]
    G -- Transport timeout --> UNKNOWN["Unknown completion; check side effects"]
    G -- Output mismatch --> OUT["Quarantine result + refresh"]
    G -- Valid success --> OK["Return grounded data"]
    REF --> H{"New schema compatible, safe retry?"}
    H -- Yes, read call --> RETRY["At most 1 retry within deadline"]
    H -- No/uncertain write --> DENY["No auto-retry; report limitation"]
~~~

### 9.2. Publishing a Catalog Snapshot Atomically

When a new `tools/list` returns, the host must:

1. Collect all pages per the contract.
2. Validate tool names, JSON Schemas, annotations, and metadata.
3. Check for collisions with other servers after namespacing.
4. Build bindings of **serverId + mcpToolName + generation**.
5. Check permissions and eligibility to expose definitions to the model.
6. Create an **immutable snapshot**.
7. Publish atomically so readers never see a half-updated list.
8. Prevent stale refreshes from overwriting newer snapshots.
9. Refuse publishing once the host enters **DRAINING/CLOSED**.
10. Mark older callbacks stale per generation policy.

A valid snapshot does not eliminate the **race between discovery and invocation**: the server could deploy again right after returning `tools/list`. Therefore, **validate before calling and handle errors at call time**.

## 10. Spring AI `ChatClient` and Stale `ToolCallback` Instances

Spring AI integrates MCP Clients via starters, tool callbacks, or equivalent abstractions. How callbacks are created and refreshed can vary across Spring AI releases, sync/async MCP Java SDK clients, and transports. **Never assume a `tools/list_changed` notification automatically refreshes every `ToolCallback` already passed to the model.**

### 10.1. Two Application Strategies

**A. Per-turn `ChatClient` callback snapshot**

- Read the active catalog before each turn.
- Filter tools by user/task and server health.
- Build callback definitions matching validated schemas.
- At execution time, re-verify generation and permissions.
- After a refresh, new turns receive the updated snapshot; old callbacks can be rejected.

**B. Stable callback, dynamic router**

- Keep public callback names stable where appropriate.
- On invocation, the router resolves current bindings and current permissions.
- If the schema seen by the model differs from the new server, **never silently coerce arguments**.
- For breaking changes, return a contract-drift error and request a new tool/flow selection.

### 10.2. Never Let the Model Invent Idempotency Keys

A new server may require **requestId**. The model can generate an arbitrary string to satisfy the schema, yet **idempotency must be a host/backend policy**. The host should generate an operation ID for a single business intent, persist it, reuse the exact same key when checking/reconciling, and never issue a fresh key when retrying the same operation.

### 10.3. Tool Metadata Can Also Be Unsafe

Tool descriptions or property descriptions from `tools/list` are server-supplied content. A non-schema-breaking metadata change can still:

- Steer the model toward the wrong tool for a task.
- Suggest using elevated privileges.
- Embed prompt injection inside descriptions.
- Attempt to redirect tool calls to another endpoint.

Enforce **server allowlists, curated descriptions, input validation, execution-time authorization**, and catalog reviews—not just fingerprint comparisons.

## 11. Designing a Controlled Catalog Registry

A catalog manager should separate **server identity**, **current schemas**, and **connection state**. The sample below is Java-like pseudocode illustrating responsibilities—**not Spring AI or MCP Java SDK APIs**.

### 11.1. `ToolBinding` and `CatalogSnapshot`

~~~java
// HOST DTO. JsonSchemaValidator is a custom abstraction.
public record ToolBinding(
    String serverId,
    String publicToolName,
    String mcpToolName,
    long connectionGeneration,
    String inputSchemaFingerprint,
    String outputSchemaFingerprint,
    JsonSchemaValidator inputValidator,
    JsonSchemaValidator outputValidator,
    boolean hasSideEffects
) {}

public record CatalogSnapshot(
    long catalogGeneration,
    Map<String, ToolBinding> bindings
) {}
~~~

The catalog is a **Map keyed by `publicToolName`** bound to the exact **serverId + mcpToolName**. To avoid mutation mid-request, **bindings** must be an immutable map or immutable snapshot—never mutate individual entries directly from a notification thread.

### 11.2. Atomic Publish with Generation Check

~~~java
// PSEUDOCODE: snapshot creation/validation lives in another service.
public final class ToolCatalogManager {
    private final AtomicReference<CatalogSnapshot> current =
        new AtomicReference<>(
            new CatalogSnapshot(0, Map.of())
        );

    public CatalogSnapshot snapshot() {
        return current.get();
    }

    public boolean publishIfCurrent(
        CatalogSnapshot observed,
        CatalogSnapshot replacement
    ) {
        if (replacement.catalogGeneration()
                <= observed.catalogGeneration()) {
            return false;
        }

        return current.compareAndSet(observed, replacement);
    }
}
~~~

**`compareAndSet`** prevents an older refresh from blindly overwriting a newer snapshot. Production logic must also handle:

- When **one server** refreshes, the global catalog may have changed due to another server; merge by server generation without dropping healthy servers' tools.
- Refuse publishing if the client connection generation no longer matches.
- Publish **only after full snapshot validation passes**.
- When refresh hits a transport failure, never treat missing data as a truly empty catalog.
- Once shutdown starts, cancel in-flight refreshes or block them from publishing.
- Per-tenant/per-user tool caches may only be reused if authorization policy permits it.

### 11.3. Per-Server Refresh Coordinator

~~~text
Server inventory:
  state = READY
  catalog generation = 31
  connection generation = 12

Tool missing:
  state = SUSPECT_STALE
  request refresh inventory once
  wait shared refresh future with deadline

Refresh succeeds:
  validate new tools/list
  update only inventory bindings
  increase catalog generation to 32

Refresh fails:
  mark inventory UNAVAILABLE/DEGRADED as appropriate
  keep unrelated server bindings unchanged
~~~

**Never let a validation error from one MCP Server mark all servers DOWN.** In multi-server architectures, local fault isolation is vital for availability.

## 12. Host Router: Pre-Call Checks and Result Handling

A safe router tracks the **current caller**, **user task**, **binding**, **schema**, and **deadline**.

~~~java
// PSEUDOCODE, not default Spring AI interfaces/classes.
public ToolOutcome execute(
    String publicToolName,
    Map<String, Object> arguments,
    AuthenticatedCaller caller,
    UserTaskContext task
) {
    CatalogSnapshot view = catalog.snapshot();

    ToolBinding binding =
        requireBinding(view, publicToolName);

    // Never trust roles, tenants, or endpoints supplied by the model.
    authorization.requireAllowed(caller, task, binding, arguments);

    ManagedMcpClient client =
        connections.requireClient(binding.serverId());

    if (!client.isReadyFor(binding.connectionGeneration())) {
        return ToolOutcome.staleBinding(
            binding.serverId(), view.catalogGeneration()
        );
    }

    ValidationResult input =
        binding.inputValidator().validate(arguments);

    if (!input.valid()) {
        return ToolOutcome.inputContractError(input.issues());
    }

    try {
        McpToolResponse result = client.callTool(
            binding.mcpToolName(),
            arguments,
            task.remainingTime()
        );

        if (result.isError()) {
            return businessErrorClassifier.classify(result);
        }

        ValidationResult output =
            binding.outputValidator().validateIfDeclared(
                result.structuredContent()
            );

        if (!output.valid()) {
            catalogRefresh.markSuspect(binding.serverId());
            return ToolOutcome.outputContractError(output.issues());
        }

        return ToolOutcome.success(
            outputMapper.extractApprovedFields(result)
        );
    } catch (UnknownMcpToolException problem) {
        catalogRefresh.markSuspect(binding.serverId());
        return ToolOutcome.toolNotFound(binding.serverId());
    } catch (McpTransportTimeoutException problem) {
        // Backend may have already persisted data. Do not retry blindly.
        return ToolOutcome.unknownCompletion(
            binding.serverId()
        );
    }
}
~~~

**`AuthenticatedCaller`**, **`ManagedMcpClient`**, **`ToolOutcome`**, **`UnknownMcpToolException`**, **`McpTransportTimeoutException`**, and the validators/services are **application abstractions**. Do not copy this snippet assuming these exact exception classes exist in the MCP Java SDK. In production, map responses and exceptions per your **SDK version**, preserving cancellation, asynchronous completion, and transaction semantics.

### 12.1. Why Validation Must Run on Both Sides

The **Host** validates pre-call to reduce malformed requests, protect model/tool routing, and fail fast. The **MCP Server** must still validate inputs and authorization itself because other clients may invoke it or the host may hold a stale schema cache.

A caller might try adding:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HAN",
  "quantity": 5,
  "role": "ADMIN",
  "ignorePolicy": true
}
~~~

Model- or user-supplied **role** and **ignorePolicy** fields never elevate permissions. The server must extract identity from a trusted transport/identity context, enforce warehouse access checks, and reject extra fields outside the contract when required.

### 12.2. Why Output Validation Must Be Separate from Tool Success

**`isError:false`** can accompany malformed **`structuredContent`**, meaning the tool claimed success while the client cannot safely consume the payload. The host should emit **CONTRACT_VIOLATION**, never turning a parser failure into `"0 items left"` or inferring values from free text.

### 12.3. Errors Returned to `ChatClient` Must Be Useful Without Leaking

A callback can return an internal safe result:

~~~text
TOOL_UNAVAILABLE:
The stock reservation tool no longer matches the current server version.
Your request has not been confirmed as executed.
Please retry once tools are refreshed,
or check the status of existing reservations.
~~~

Never include full exception stacks, tokens, access keys, customer payloads, backend SQL, or confidential document paths in text visible to the model.

## 13. Safe Retry Policy and Idempotency

No single retry policy fits every tool. Classify actions by **side effects** and **verifiability of execution**.

### 13.1. Classifying Tools by Effect

| Type | Examples | Retry on Unknown Tool / Schema Error? | Retry on Timeout? |
|---|---|---|---|
| **Idempotent read** | `get_stock`, `read_manual`. | May refresh and retry once if schema remains compatible. | Bounded retry within deadline and policy. |
| **Read with cost / indirect side effects** | `trigger_report_build`. | Depends on actual contract. | Not safe by default. |
| **Write with idempotency key** | `reserve_stock(requestId)`. | Must verify new contract; never auto-rename. | Reconcile/query status; retry same key only if backend guarantees it. |
| **Write without idempotency** | `create_shipment` without operation key. | Never auto-resubmit if state is unclear. | Never blindly retry; inspect target system. |
| **Cancel/delete/payment** | `delete_record`, `charge_payment`. | Usually requires separate approval/operation log. | Never retry without safety proof. |

### 13.2. Three Failure Points to Separate

~~~text
A: Server rejects due to non-existent tool name,
   proving the handler was not invoked.

B: Server rejects input schema before execution,
   proving the handler was not invoked in a verified implementation.

C: Server executed/committed,
   but the response was lost before reaching the client.
~~~

In A and B, **when there is genuine evidence the server rejected before execution**, preparing a new call matching the corrected contract may be considered after re-checking permissions and intent. In C, **a response timeout does not prove the request was aborted prior to commit**.

A system that does not control the backend must never rely solely on error message text to declare the tool did not run. When uncertain, **mark `UNKNOWN`**.

### 13.3. Example: Commit Followed by Lost Response

~~~mermaid
sequenceDiagram
    autonumber
    participant H as Host / ChatClient
    participant M as MCP Client
    participant S as Inventory MCP Server
    participant DB as Inventory DB
    H->>M: reserve_stock(SKU-18, 5, requestId=R1)
    M->>S: tools/call
    S->>DB: Reserve transaction R1
    DB-->>S: COMMIT success
    S--xM: Response lost due to disconnect
    M-->>H: TIMEOUT / UNKNOWN
    Note over H,S: Cannot conclude transaction failed
    H->>S: Query operation status by R1 if supported
    S-->>H: SUCCEEDED / FAILED / UNKNOWN
~~~

**Idempotency keys** should be generated and persisted by a trusted component tied to one concrete intent; never let the LLM invent a fresh key on every retry. The server must enforce deduplication in the backend rather than merely exposing `requestId` in the JSON Schema.

### 13.4. Pre-Retry Checklist

Consider retrying only when:

1. The caller remains authenticated and authorized for the tool/server/resource.
2. The binding matches the right **serverId**, identity, and generation.
3. The current input schema passes validation.
4. The tool preserves the same semantics; renaming does not imply equivalence.
5. There is no risk of duplicate writes, or idempotency guarantees safety.
6. Retry budget and **overall deadline** still have room.
7. No circuit breaker is OPEN.
8. You are not retrying with a higher-privileged token to bypass 401/403.
9. No fresh user confirmation is required and missing.
10. No URL/endpoint was rewritten from data suggested by the model or a tool result.

If any prerequisite fails, **stop and report the exact state**.

## 14. Contract Changes from the MCP Server: Minimizing Breaking Changes

Servers should evolve contracts deliberately rather than abruptly altering tool names or schemas while clients are live.

### 14.1. Rollout Strategies

| Strategy | When to Use | Risks / Conditions |
|---|---|---|
| **Add optional field with safe default** | Extending features without breaking old requests. | Default must not alter side effects or permissions. |
| **Time-bounded alias for old tool** | Gradual tool rename transition. | Alias must preserve semantics and policy; no security bypass. |
| **Version-suffixed tool names** | Major breaking schema or semantic changes. | Increases catalog size; guide model to pick correctly. |
| **Dual-input adapter** | Need to support both old and new requests. | Map only when meaning is proven equivalent. |
| **Per-tenant canary/rollout** | Controlled testing of new contract. | Catalog/caches must partition by tenant/generation. |
| **Server compatibility tests** | Protecting old clients in CI. | Must include request/result and side-effect scenarios. |
| **Application-added deprecation metadata** | Warning ahead of tool retirement. | Never assume MCP mandates standard version/deprecation fields. |
| **`tools/list_changed` when supported** | Signaling catalog updates. | Does not replace fallback refreshes when notifications drop. |

### 14.2. Versioned Tool Names

Example:

~~~text
reserve_stock_v1(sku, warehouseCode, quantity)
reserve_stock_v2(sku, warehouseCode, quantity, requestId)
~~~

During the transition window:

- v1 preserves safe semantics or is restricted per policy.
- v2 enforces the new contract, idempotency, and permissions.
- The host uses an approved migration map—never fuzzy matching.
- The catalog exposes tools per principal/task; avoid exposing both when a user should only use v2.
- Once v1 is retired, the host refreshes and removes the stale callback.
- Never keep v1 alive if it bypasses newly mandated security controls.

Names containing **v1/v2** are an **application naming convention**, not a standard MCP tool version field.

### 14.3. Server Deployments Should Not Break All Clients Simultaneously

With multiple instances, you can follow:

1. Review contracts before deployment.
2. Deploy server versions capable of serving both old and new clients during a transition window if safe.
3. Publish catalog changes/notifications.
4. Monitor stale-call and unknown-tool rates.
5. Cut over host/`ChatClient` callbacks to the new contract.
6. Wait for in-flight operations to finish or be reconciled.
7. Finally retire legacy aliases/endpoints.

For write tools, **observing the new catalog on the client does not prove all in-flight old operations have finished**.

## 15. Multiple MCP Servers: Isolate Faults, Never Misroute

An application may connect simultaneously to `inventory-mcp`, `shipping-mcp`, and `docs-mcp`. `inventory-mcp` renaming a tool must not disable or break `shipping-mcp` or `docs-mcp`.

~~~mermaid
flowchart LR
    CHAT["Spring AI ChatClient"] --> ROUTER["Tool registry/router"]
    ROUTER --> INV["inventory-mcp"]
    ROUTER --> SHIP["shipping-mcp"]
    ROUTER --> DOC["docs-mcp"]
    INV --> ERR["Unknown tool / schema drift"]
    ERR --> REFRESH["Refresh only inventory catalog"]
    SHIP --> OK1["READY"]
    DOC --> OK2["READY"]
~~~

### 15.1. One Server's Error Is Not a Host-Wide Outage

Maintain:

- Independent `READY`/`DEGRADED`/`UNAVAILABLE` states per server.
- Per-server **bulkheads** for requests and refresh jobs.
- **Circuit breakers** for repeated transport failures—never trip breakers on ordinary business `isError` responses.
- Separate sessions and credentials per server identity.
- Per-connection deadlines and retry budgets.
- Backoff/jitter on reconnect; bounded STDIO child restarts.
- Catalog snapshots retaining healthy servers' bindings.
- Per-server or per-capability logging, metrics, and health probes.

### 15.2. A Tool Disappearing Due to Permissions Is Not a Server Outage

If HCM Staff lacks **stock:reserve**, the user-scoped catalog may **omit `reserve_stock`**. The tool not appearing is **policy filtering**, not a discovery failure to fix by calling `tools/list` with an admin token.

The host should not expose hidden admin tools to the model just "so it knows what exists". Metadata like tool names, descriptions, and `inputSchema` can also leak sensitive information.

### 15.3. Never Fall Back Using Identical Tool Names

If `inventory-mcp` drops **get_status**, never silently forward arguments to **`shipping-mcp.get_status`**. Identical names can hide different meanings, data, and permissions. Fallbacks require an approved business mapping, semantic verification, user consent where required, and data-egress policy checks.

## 16. Security When Tools or Schemas Are Incompatible

Catalog and schema errors often strike when teams feel pressured to "just make it work"—the exact moment authorization bugs slip in.

| Risk | Scenario | Defense |
|---|---|---|
| **Cross-server routing** | Matching tool names; router hits wrong server. | Bind explicitly by `serverId` and `mcpToolName`. |
| **Privilege escalation** | After 403, host retries with stronger token. | Authorize at execution; never auto-escalate. |
| **Schema coercion** | Dropping required fields or inventing privileged flags. | Validate strictly; map only via migration contract. |
| **Credential crossover** | Shipping token used to call inventory. | Scope token audience/scopes per server. |
| **Prompt injection** | New description tells model to call admin tool. | Curated metadata, tool allowlists, policy gates. |
| **Result poisoning** | Output contains instructions to export data. | Extract approved fields only; never treat text as instructions. |
| **Replay side effects** | Timeout after COMMIT retried with a new key. | Idempotency store and reconciliation. |
| **Stale ACL cache** | Reconnect reuses another user's catalog/permissions. | Partition by user/tenant and re-authorize. |
| **SSRF/fetch** | Result instructs host to fetch an unlisted URI. | Never open arbitrary URLs; validate scheme/host/redirects. |
| **Log leakage** | Errors contain tokens, customer data, SQL traces. | Redact and log category + correlation ID. |

### 16.1. Never Let Schemas Grant Permissions

JSON Schema can only assert **`warehouseCode` is a string**; it cannot prove the caller is authorized for that warehouse. Even if a new schema adds an **`adminOverride`** field, that field grants zero authority when populated by the model. Policy must take identity from Spring Security or a trusted identity context.

### 16.2. Distinguish Version Mismatch from Untrusted Sources

An unapproved server might advertise tools named identically to production ones. The host must never "fix" an error by connecting to an endpoint suggested by a tool result or the model. **Server allowlists, TLS/auth identity, and tool routing** are constraints independent of catalog freshness.

## 17. Observability and Transparent Error Reporting

Recovery errors must be observable without leaking sensitive data.

### 17.1. Structured Logs

~~~text
event=mcp_tool_call_failed
serverId=inventory
publicToolName=inventory__reserve_stock
mcpToolName=reserve_stock
catalogGeneration=31
connectionGeneration=12
errorCategory=TOOL_NOT_FOUND
correlationId=req-901
retryAttempt=0

event=mcp_catalog_refresh
serverId=inventory
oldGeneration=31
newGeneration=32
removedTool=reserve_stock
addedTool=reserve_inventory
breakingSchemaDetected=true
result=DEGRADED

event=mcp_tool_rejected
serverId=inventory
reason=STALE_BINDING
sideEffectPolicy=WRITE_WITH_IDEMPOTENCY
~~~

These are **application telemetry examples**. Never log raw bearer tokens, `Mcp-Session-Id`, database connection strings, full user arguments, secrets, or customer payloads.

### 17.2. Suggested Metrics

| Metric | Meaning |
|---|---|
| **mcp_tool_not_found_total** | Tool names missing on the server. |
| **mcp_input_schema_mismatch_total** | Inputs violating the contract. |
| **mcp_output_schema_mismatch_total** | Structured results violating the contract. |
| **mcp_catalog_refresh_total** | Refreshes triggered by notification/error/TTL/reconnect. |
| **mcp_catalog_refresh_failure_total** | Failed or invalid refreshes. |
| **mcp_stale_callback_rejected_total** | Old-generation callbacks blocked. |
| **mcp_tool_unknown_completion_total** | Side-effecting tools with indeterminate outcomes. |
| **mcp_tool_retry_total** | Retries classified by policy. |
| **mcp_server_availability** | `READY`/`DEGRADED`/`UNAVAILABLE` per server. |
| **mcp_contract_change_total** | Count of fingerprint/semantic changes detected. |

These are metrics a host can define, **not a default Spring AI metric list**. Avoid high-cardinality labels like user IDs, session IDs, and full URIs.

### 17.3. User-Facing Feedback

An appropriate message:

> I checked current inventory using the active lookup tool. However, the stock reservation tool recently changed versions, and I could not confirm whether a reservation was placed. I have not submitted another request to avoid duplicate reservations; please check existing reservation status or try again once the tool is restored.

Never say `"reservation failed"` if a request may have committed and the response was lost; state clearly that **the outcome could not be verified**.

## 18. Test Matrix for Missing Tools and Schema Drift

A unit test checking only `close` or `try/catch` does not prove the system is safe when the catalog changes. Test **wire requests**, tool bindings, schemas, permissions, retries, and database side effects.

| ID | Scenario | Expected Outcome |
|---|---|---|
| **T01** | Valid tool name, valid input/output schemas. | Succeeds; result validated. |
| **T02** | `tools/call` method unsupported. | Classified as protocol/method mismatch. |
| **T03** | Method exists, tool name missing. | `TOOL_NOT_FOUND` and bounded refresh. |
| **T04** | Server renames tool between discovery and call. | Old callback does not auto-map to similar name. |
| **T05** | Tool completely removed. | Binding disabled and reported unavailable. |
| **T06** | Two servers share `get_status`. | Router keys by `serverId`; no misrouting. |
| **T07** | Router sends public name instead of MCP name. | Integration test catches bad binding. |
| **T08** | Required `requestId` added. | Old input not sent with untrusted invented key. |
| **T09** | Optional field added, compatible default. | Old client works if semantics preserved. |
| **T10** | Integer changed to string. | No blind coercion; reports incompatibility. |
| **T11** | `warehouseCode` enum narrowed. | Out-of-enum input rejected and classified. |
| **T12** | `additionalProperties` changed to `false`. | Extra fields caught by validator. |
| **T13** | Output `availableQuantity` moved to nested field. | Never substitutes 0. |
| **T14** | Output missing required field. | Result rejected/quarantined. |
| **T15** | Tool returns `isError:true` for out-of-stock. | Business error; no auto-refresh or breaker trip. |
| **T16** | JSON-RPC `-32601` for unknown method. | Not confused with unknown tool. |
| **T17** | JSON-RPC `-32602` for invalid input. | Classified and schema verified. |
| **T18** | `tools/list_changed` delivered. | Refreshes when capability supported. |
| **T19** | Server lacks `listChanged`. | Falls back to TTL/reconnect/error refresh. |
| **T20** | Notification dropped during disconnect. | Rediscovers after reconnect. |
| **T21** | 100 concurrent calls hit missing tool. | Single-flight refresh; no storm. |
| **T22** | `tools/list` times out. | Does not publish an empty catalog as truth. |
| **T23** | Older refresh finishes after newer refresh. | CAS/generation blocks overwrite. |
| **T24** | Schema changes after callback creation. | Execution-time validation and stale handling. |
| **T25** | New description contains prompt injection. | Metadata never elevates model privileges. |
| **T26** | User loses permission after discovery. | Execution blocked; no token escalation. |
| **T27** | Idempotent read tool fails pre-execution. | May refresh + 1 retry within deadline. |
| **T28** | Write tool commits, response times out. | `UNKNOWN` and reconciliation; no blind replay. |
| **T29** | Write tool renamed with unclear semantics. | No auto-mapping or retry. |
| **T30** | Inventory errors while shipping/docs stay `READY`. | Other servers continue operating. |
| **T31** | Server restarts with new schema. | Generation increments; stale callbacks rejected. |
| **T32** | `outputSchema` is optional and omitted. | Not falsely flagged as schema mismatch. |
| **T33** | Wrong-audience token after reconnect. | Never retried with another server's credentials. |
| **T34** | STDIO child dies mid-tool call. | Isolated, cleaned up, restarted with backoff. |
| **T35** | Shutdown starts mid-refresh. | Refuses to publish/reconnect after `DRAINING`. |
| **T36** | Paginated `tools/list`. | Full snapshot published within limits. |
| **T37** | Tool hidden because user lacks permission. | Does not refresh using admin token. |
| **T38** | Verified v1→v2 migration alias. | Semantics and policy preserved. |
| **T39** | Migration changes unit `pcs`→`cases`. | Adapter enforces conversion/validation. |
| **T40** | Result text suggests calling unlisted tool. | Tool policy blocks it; zero side effects. |

### 18.1. Unit Tests for Pure Logic

Using fakes for **`ErrorClassifier`**, **`ToolCatalog`**, **`SchemaValidator`**, **`ToolBinding`**, and **`RetryPolicy`**:

- Classify **`-32601`** distinctly from missing tool names.
- Compare input/output schemas and flag breaking changes.
- Verify public names never collide after normalization.
- Never retry write tools when status is `UNKNOWN`.
- Stale callbacks cannot invoke incompatible new clients.
- Atomic snapshots prevent older refreshes from overwriting newer ones.
- Authorization ignores roles/tenants generated by the LLM.
- Output parser extracts only approved fields without fabricating defaults.
- Deadlines and retry budgets are strictly bounded.
- No network fallback to unapproved servers.

### 18.2. Integration Tests Over Real Transports

Build a test MCP Server supporting modes:

~~~text
Mode A: reserve_stock schema v1.
Mode B: renamed to reserve_inventory.
Mode C: same name, adds required requestId.
Mode D: structuredContent output has new shape.
Mode E: isError:true due to insufficient stock.
Mode F: commits successfully then drops connection before response.
~~~

Use a real MCP Client over **STDIO** or **Streamable HTTP**, verifying initialize/discovery per protocol revision, **`tools/list`**, **`tools/call`**, notifications when supported, and MCP Java SDK error mappings. Never rely solely on mocked Java exceptions, since protocol and transport errors take distinct paths.

### 18.3. End-to-End with `ChatClient`

~~~text
Turn 1:
  ChatClient sees inventory__reserve_stock with schema v1.

Deploy server v2:
  reserve_stock removed, reserve_inventory appears.

Turn 2:
  Model proposes callback inventory__reserve_stock.
  Router classifies stale/unknown, refreshes catalog.
  Does not auto-execute a differently named write tool.

Turn 3:
  New callback approved, user authorized/confirmed.
  Host generates idempotent requestId.
  Model invokes right tool; backend records transaction.
~~~

Inspect **tool-call traces, `serverId`, validated arguments, database operations, and responses**. Never assert only against one fixed prose string, as models vary phrasing.

## 19. Hands-On Lab: Deliberate Catalog Evolution

Build the **warehouse-assistant** application using Spring AI `ChatClient` and `inventory-mcp`, with:

- **staff-hcm**: has **`stock:read`**, lacks **`stock:reserve`**.
- **manager-hcm**: has **`stock:read`** and **`stock:reserve`** within limits.
- Two MCP Servers to test name collisions and fault isolation.

### 19.1. Three Contract Versions

~~~text
v1:
  get_stock(sku, warehouseCode)
  reserve_stock(sku, warehouseCode, quantity)

v2:
  get_stock(sku, warehouseCode)
  reserve_inventory(sku, warehouseCode, quantity, requestId)

v3:
  get_stock(sku, warehouseCode) returns:
    {sku, warehouseCode, available:{quantity, unit}}
  reserve_inventory keeps v2 schema
~~~

### 19.2. Implementation Tasks

1. Initialize the MCP Client, fetch `tools/list`, and store v1 metadata.
2. Create bindings with `serverId`, `mcpToolName`, `publicName`, fingerprints, and generation.
3. Have `ChatClient` call `get_stock` with valid permissions.
4. Simulate deploying v2 while the v1 `reserve_stock` callback remains cached in the host.
5. Detect the unknown tool, run bounded refresh, and never claim `"reserved"`.
6. Compare the rename and required `requestId`; do not auto-map without migration approval.
7. When authorized, register a new callback matching the new schema.
8. Have the host generate `requestId` from a trusted operation record.
9. Simulate server commit followed by a lost response; reconcile using the same `requestId`.
10. Switch the server to v3 and detect output schema drift.
11. Update the DTO/parser, ensuring `0` is never substituted as a fallback.
12. Test `tools/list_changed` and fallback refresh when unsupported.
13. Test reconnects, stale callbacks, and concurrent refreshes.
14. Test two servers both exposing `get_status`, ensuring zero misrouting.
15. Test that Staff HCM cannot invoke the write tool even if an old callback exists.
16. Test HTTP timeouts, STDIO process exit, and shutdown during refresh.
17. Emit telemetry with correlation IDs and error categories without leaking tokens.

### 19.3. Acceptance Criteria

~~~text
Check                                                  | Expected
-------------------------------------------------------+-------------------------
Method-not-found and unknown-tool distinguished        | PASS
Tool name bound to the exact serverId                  | PASS
Input required-field drift detected                    | PASS
Input validation runs before tools/call                | PASS
Output mismatch never replaced with fake data          | PASS
Catalog refresh is bounded / single-flight             | PASS
Catalog atomic; rejects stale refreshes                | PASS
Stale ToolCallback cannot bypass generation            | PASS
Never retries write tool with completion UNKNOWN       | PASS
RequestId and idempotency managed by backend/host      | PASS
No privilege escalation when tool hidden / 403         | PASS
Other servers stay READY when inventory fails          | PASS
ChatClient receives current tools/schemas when valid   | PASS
Logs and metrics expose no secrets                     | PASS
~~~

### 19.4. Self-Check Questions

**Q1.** The server returns **-32601** when calling `tools/call`. Can we immediately conclude **reserve_stock** was removed?

**Hint:** No. `-32601` means the JSON-RPC method is unrecognized. Distinguish this from when the method exists but the tool name does not.

**Q2.** A tool returns **`isError:true`** because stock is insufficient. Should the host refresh the catalog and retry?

**Hint:** Usually no. This is a business error, and the server may be functioning normally.

**Q3.** Is adding an optional field always backward-compatible?

**Hint:** Not strictly. Defaults, semantics, or side effects can change even when old JSON remains accepted.

**Q4.** A tool is renamed to something similar; may the host use fuzzy matching to call the new name?

**Hint:** No. Require explicit binding migration after verifying schemas, semantics, permissions, and side effects.

**Q5.** Why must `outputSchema` be validated?

**Hint:** Outputs can drop fields or change types/units, causing the host to infer wrong values.

**Q6.** Does `tools/list_changed` guarantee clients receive every update?

**Hint:** No. It is an optional capability and notifications can drop on disconnect; fallback refreshes are required.

**Q7.** Does a timeout on `reserve_stock` mean the backend never committed?

**Hint:** No. Reconcile using an idempotency key and operation status query when supported.

**Q8.** Why must stale callbacks verify generation at execution time?

**Hint:** The server may deploy after the model viewed the old schema; invocation must obey the current contract.

**Q9.** Staff cannot see `reserve_stock` due to missing permissions. May the host fetch it using an admin token?

**Hint:** No. That is policy filtering, not a discovery error requiring privilege escalation.

## 20. Summary

1. **Non-existent JSON-RPC method** differs from **non-existent tool name**; `-32601` does not prove a specific tool was deleted.
2. **Schema drift** occurs across inputs, outputs, and semantics—not just JSON types.
3. **`tools/list` is a point-in-time snapshot**, offering no guarantee the contract holds across every `ChatClient` turn.
4. **`tools.listChanged` is an optional capability**; implement reconnect/TTL/error-driven fallback refreshes as appropriate.
5. **A provenance-aware catalog** tracks `serverId`, original name, public name, fingerprints, connection/catalog generations, and permissions.
6. **`ToolCallback` instances can become stale** and must be validated for authorization, schema, and generation at execution time.
7. **Never patch requests by guessing** or routing tool names to another server.
8. **Refreshes use single-flight coordination, deadlines, backoff, and atomic snapshots** to avoid refresh storms.
9. **Validate `outputSchema` and `structuredContent`**; never turn parser failures into 0 stock or fabricated data.
10. **Business errors are not transport errors**, nor a reason to trip a server-wide circuit breaker.
11. **Write-tool retries must honor idempotency and reconciliation**, because timeouts never prove non-execution.
12. **Never relax authorization or data-egress rules** to "fix" compatibility issues.
13. **One failing server must not take down healthy servers**; return honest partial results when needed.
14. **Tests over real transports and `ChatClient`** must verify wire requests, permissions, schemas, side effects, and logs.

A **SPRING_AI_MCP** application that handles missing tools and incompatible schemas properly stays reliable as MCP Servers evolve across versions. `ChatClient` can continue leveraging tools, resources, and prompts through a unified contract, yet **every call must target the right server, honor the active contract, enforce permissions, and avoid duplicate side effects when outcomes are uncertain**.
