# Managing Contract Changes So Existing Clients Keep Working

## Learning Objectives

After this lesson, you will be able to:

- Identify the **MCP protocol contract** and the **business contract of tools/resources/prompts** as two separate layers of change.
- Explain how MCP Client and MCP Server exchange `protocolVersion` and `capabilities` during initialization, and why successful negotiation does not guarantee every tool call is compatible.
- Classify **backward-compatible**, **conditional**, and **breaking** changes, even when the JSON shape remains valid.
- Design a Spring AI MCP Server upgrade strategy focused on **preserving old tools, adding new tools, gradual migration, and planned deprecation**.
- Write an MCP tools example with an adapter for old clients and build a compatibility test matrix across client/server versions.

This lesson belongs to the **Protocol Contract and Version Compatibility** chapter of **SPRING_AI_MCP**. In this module, Spring AI helps AI applications use MCP to access tools, resources, and prompts, integrate with `ChatClient`, choose transports, enforce access control, and handle errors. The focus here is on principles for keeping **already-deployed clients** working when the server changes; Spring AI class name examples may need adjustment depending on the library version in use.

## 1. Which Layers Make Up the MCP "Contract"?

An MCP Client may connect cleanly to an MCP Server and still fail when calling a tool because the tool was renamed or its output meaning changed. Therefore, do not lump every change together as "upgrading the MCP version".

| Contract Layer | Examples | What Must Stay Stable |
| --- | --- | --- |
| **MCP protocol** | Session initialization, protocol version, JSON-RPC methods, capabilities, notification behavior, and connection lifecycle. | Both sides support a valid exchange pattern; new features have explicit usage preconditions. |
| **Transport** | `stdio`, `Streamable HTTP`, legacy HTTP + SSE implementations. | Old clients still have a supported connection endpoint and transport. |
| **Capability catalog** | Tool, resource, and prompt names; metadata returned via `tools/list`, `resources/list`, and `prompts/list`. | Needed names/URIs and capabilities remain advertised to appropriate callers. |
| **Tool input** | JSON Schema of `inputSchema`: parameter names, types, required fields, data constraints. | Payloads sent by old clients are still accepted with the same semantics. |
| **Tool output** | Response content, data fields, data types, error states, and result structure. | Old clients still parse data and errors accurately without falsely assuming success. |
| **Resources and prompts** | URI, MIME type, document content, prompt names, arguments, and template messages. | Identifiers, parameters, and content expectations do not silently shift. |
| **Semantics and policy** | Whether "total" is pre-discount or post-discount; access permissions; whether an action has side effects. | Business meaning and safety guarantees of existing calls. |

Key point: **syntactic compatibility does not equal semantic compatibility**. If `get_invoice` previously returned a tax-inclusive total and after an upgrade returns a pre-tax total while keeping the `total` field name, old apps still parse the JSON and quietly display the wrong amount.

### At Least Three "Versions" Not to Confuse

1. **MCP protocol version**: the version identifier negotiated at connection time, such as date strings like `2025-06-18` in historical examples. This is not Spring AI's Maven version.
2. **Software version**: the release version of the host app, Spring AI library, MCP SDK, MCP Server, or service artifact.
3. **Business contract version**: the name and behavior of a tool/resource/prompt, e.g., `get_invoice` vs. `get_invoice_v2`.

Upgrading Spring AI does not automatically force you to rename every tool; keeping the MCP protocol version unchanged also does not guarantee tool schemas have not changed.

## 2. What Do MCP Client and Server Negotiate?

MCP exchanges messages over JSON-RPC. When establishing a connection, the client sends an `initialize` request with `protocolVersion`, `capabilities`, and client info; the server replies with the chosen protocol version and supported capabilities. Afterward, the client completes initialization according to the lifecycle of the active MCP version.

Example **illustrating message shape** at a chosen protocol version, without claiming it is the latest release:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "invoice-support-host",
      "version": "1.4.0"
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": { "listChanged": true }
    },
    "serverInfo": {
      "name": "invoice-mcp-server",
      "version": "2.0.0"
    }
  }
}
```

In this example, `1.4.0` and `2.0.0` are **application versions**, while `2025-06-18` is the **protocol version**. `listChanged` indicates the server can send tool-list change notifications via the corresponding mechanism; it does not mean changing an existing tool's schema is automatically backward compatible.

Negotiation principles:

- Client and server must agree on a version that **both actually support**. If the server returns a version the client does not support, the client must handle the incompatibility per SDK/protocol rules; never keep sending calls merely because the network socket is open.
- `capabilities` is a capability declaration mechanism. An optional feature should be used only when both sides support it and version preconditions hold.
- Never infer "a newer version is definitely compatible with all older versions" from the protocol identifier string. To support old clients, the server/SDK must retain the corresponding handling path and be verified with real tests.
- After initialization, calling `tools/list` or `tools/call` still depends on **each tool's concrete schema and semantics**. Protocol negotiation does not automatically negotiate versions of individual tools.

### Two-Layer Compatibility Diagram

```mermaid
flowchart TD
    A["Old MCP Client"] --> B{"Common protocol /<br/>transport?"}
    B -->|No| X["Cannot establish valid session<br/>Needs adapter, config, or supported version"]
    B -->|Yes| C["Initialize and capabilities"]
    C --> D{"Do tool / resource / prompt<br/>still honor old contract?"}
    D -->|No| Y["Connection succeeds but old feature fails<br/>Needs adapter or v1 contract"]
    D -->|Yes| E["Test permissions, data, errors,<br/>semantics, and actual side effects"]
    E --> F["Old client keeps working"]
```

## 3. Which Changes Are Usually Compatible with Existing Clients?

A change can only be deemed backward compatible **relative to a known set of clients**, because clients may hardcode tool names, validate JSON strictly, cache schemas, or depend on tool description wording in prompts.

| Change on MCP Server | Initial Assessment | Condition or Reason |
| --- | --- | --- |
| **Add tool** `get_invoice_v2`, keeping old `get_invoice`. | Usually compatible. | Old clients still see and call the old tool; host does not accidentally grant the new tool to unauthorized callers. |
| Add an **optional parameter** with a default matching legacy behavior. | Usually compatible. | Old requests omitting the parameter remain valid; default preserves old semantics. |
| Add an optional output field. | Conditional. | Old clients must tolerate unknown fields; strict deserializers may reject it. |
| Add an optional capability or MCP method. | Conditional. | Old clients can ignore it and are not forced to use the new feature. |
| Rename a published tool or resource URI. | Breaking. | Clients calling the old name/URI will fail to find it. |
| Rename or change data type of an existing parameter. | Breaking. | Old payloads fail schema validation or get misinterpreted. |
| Change a parameter from optional to **required**. | Breaking. | Old clients do not send the new field. |
| Remove or change the type of an output field used by clients. | Breaking. | Clients cannot deserialize or process the response properly. |
| Keep identical JSON yet alter **currency units, timezones, pagination rules, or status meanings**. | Semantically breaking. | Clients may silently misprocess data; this is often the most dangerous failure mode. |
| Change a read-only action into a write action, or alter idempotency/retry rules. | Breaking and high risk. | Old clients may trigger unintended side effects or duplicate actions. |
| Change a tool's `description` so the model picks tools differently. | Conditional; needs behavioral testing. | AI hosts rely on descriptions to choose tools; behavior shifts even if the schema is unchanged. |
| Remove a prompt, change required arguments, or switch a resource to an unsupported MIME type. | Usually breaking. | Old clients may still call by old name/URI or assume the legacy reading format. |

**Avoid treating "adding a field is safe" as an absolute guarantee.** New fields can inflate response sizes, leak data, or break strict parsers. Changes must be proven with tests against supported clients.

### Small Input Example

Contract v1 of the `get_invoice` tool:

```json
{
  "type": "object",
  "properties": {
    "invoiceId": {
      "type": "string",
      "description": "Invoice ID"
    }
  },
  "required": ["invoiceId"],
  "additionalProperties": false
}
```

If `locale` is added as a **required field**, an old client still calling `{"invoiceId":"INV-1001"}` will fail. If `locale` is optional and the server defaults to prior behavior, the v1 payload may remain valid; however, you must still test whether outputs (e.g., date/number formatting) stay unchanged.

A practical rule of thumb: **never reuse an old field name for a new meaning**. When business differences are substantial, pick a new contract with an explicit name.

## 4. Strategy for Keeping v1 Running When Releasing v2

Scenario: An MCP Server supports invoice assistance. Old clients call `get_invoice` and interpret monetary values as `totalVnd`. The updated server needs multi-currency support with `amountMinor` and `currency`. You cannot turn `totalVnd` into an arbitrary currency amount.

The practical solution is to **maintain the v1 contract during transition and publish a new tool for v2**.

```mermaid
flowchart LR
    C1["Host / Client v1"] -->|get_invoice| V1["Tool v1<br/>stable adapter"]
    C2["Host / Client v2"] -->|get_invoice_v2| V2["Tool v2<br/>multi-currency contract"]
    V1 --> S["InvoiceService<br/>caller-based authorization"]
    V2 --> S
    S --> DB[("Invoice System")]
```

### Spring AI MCP Server Code Pattern

Example using Spring AI's `@Tool` and `MethodToolCallbackProvider`. Types `InvoiceService`, `InvoiceRecord`, and auth policies are assumed business components. The code focuses on maintaining two contracts, rather than replacing authentication config, MCP starters, or production error handling.

```java
// v1 output contract already used by old clients.
public record InvoiceV1(
        String invoiceId,
        String status,
        long totalVnd
) {}

// v2 output contract with explicit currency information.
public record InvoiceV2(
        String invoiceId,
        String status,
        long amountMinor,
        String currency
) {}

@Service
public class InvoiceMcpTools {
    private final InvoiceService invoices;

    public InvoiceMcpTools(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @Tool(
        name = "get_invoice",
        description = "Get invoice using legacy contract; amount in VND"
    )
    public InvoiceV1 getInvoice(
            @ToolParam(description = "Invoice ID") String invoiceId) {

        // findVisibleToCaller must enforce authentication and ownership
        // inside the business layer; do not trust model-supplied userId.
        InvoiceRecord invoice = invoices.findVisibleToCaller(invoiceId);

        if (!"VND".equals(invoice.currency())) {
            // Do not silently convert another currency into totalVnd.
            throw new UnsupportedOperationException(
                    "This invoice requires get_invoice_v2");
        }

        return new InvoiceV1(
                invoice.id(),
                invoice.status(),
                invoice.amountMinor()
        );
    }

    @Tool(
        name = "get_invoice_v2",
        description = "Get invoice with amount and currency code"
    )
    public InvoiceV2 getInvoiceV2(
            @ToolParam(description = "Invoice ID") String invoiceId) {

        InvoiceRecord invoice = invoices.findVisibleToCaller(invoiceId);

        return new InvoiceV2(
                invoice.id(),
                invoice.status(),
                invoice.amountMinor(),
                invoice.currency()
        );
    }
}

@Configuration
public class McpToolConfiguration {
    @Bean
    ToolCallbackProvider invoiceToolCallbacks(InvoiceMcpTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Here `amountMinor` is an integer in the **minor unit of each currency**; for VND, the value corresponds to dong. For VND invoices, the v1 adapter preserves the old calculation. If an invoice has another currency, the adapter **reports unsupported** instead of returning a number with the wrong unit. This protects v1 semantics for supported cases; it also highlights a boundary: letting old clients access **all multi-currency invoices** requires an explicit business decision (e.g., show unsupported, upgrade to v2, or build a verified conversion), which cannot be solved by renaming JSON keys.

In production applications, enforce permissions in `InvoiceService`, normalize public errors, and limit returned data. Permissions for v1/v2 tools may differ; maintaining compatibility must never widen an old client's privileges.

### Which Tool Should the Host Use?

A host application using `ChatClient` receives tool callbacks provided by the MCP Client. During migration, select tools based on host version configuration or user-group policy:

- **Host v1** continues using `get_invoice` and reading `InvoiceV1`.
- **Host v2** is configured to use `get_invoice_v2` and read `InvoiceV2`.
- **MCP Server** maintains both paths while v1 remains supported; do not rely on the model guessing which version to pick.
- **Allowlists/authorization** remain enforced on both the host and MCP Server. Discovering a new tool via `tools/list` does not automatically grant permission to invoke it.

Note: the tool name is the public identifier in the MCP contract; Java method names and Spring AI wiring can change independently as long as the server advertises the same contract. Conversely, changing the `@Tool` `name` changes the advertised identifier and can break clients.

## 5. Resources and Prompts Also Need a Versioning Strategy

Although the example focused on tools, an MCP Server may also expose resources and prompts. Old clients may call them directly or let the host load their content into `ChatClient`'s context.

### Resources

Suppose a resource has URI `policy://refund/current`, initially containing Markdown text. The following changes can break old clients: changing the URI, changing the MIME type to an unsupported format, removing machine-parsed sections, switching default units/languages, or restricting access to a new identity the old client lacks.

How to upgrade:

1. Preserve the old URI for legacy-contract content while old clients remain active.
2. Publish a new URI, e.g., `policy://refund/v2`, when format or semantics change substantially.
3. For time-varying content, make clear that a "current" document is mutable; do not let clients treat it as an immutable data structure.
4. Test `resources/list` and `resources/read` with old clients, checking MIME type, encoding, access permissions, large payloads, and content bounds.

### Prompts

Suppose prompt `summarize_invoice` takes argument `invoiceId`. Renaming the argument to `id` or adding a required `format` field will break existing callers. You may add an optional argument with a default preserving legacy behavior, or create `summarize_invoice_v2` if the flow or output needs major changes.

A prompt is more than a name and arguments. If you edit its text to instruct the model to invoke a write tool on its own, **security semantics change** even though the `prompts/get` structure did not change. The host must continue governing tools and instruction precedence over externally supplied prompt content.

## 6. Handling Differences Across Protocol Versions and Transports

The v1/v2 tool strategy only helps **after the MCP connection can initialize validly**. When upgrading a server from an old transport/protocol version to a new one, plan the connection layer separately.

| Case | Symptom | Resolution |
| --- | --- | --- |
| New server does not support a protocol version accepted by old client. | `initialize` cannot complete on a shared version. | Keep a server/SDK supporting the old version, offer a compatible endpoint/instance, or upgrade clients on schedule. |
| Migrating from legacy HTTP + SSE to Streamable HTTP. | Old client cannot use the new transport endpoint. | Provide a compatibility path during transition if the stack permits; upgrade client config; test actual transports on both ends. |
| Moving from local `stdio` to HTTP MCP Server. | Old client still tries launching a process or lacks URL/token. | Update connection settings, auth, TLS, and timeouts; consider supporting both as needed. |
| Server adds a new capability that the client does not support. | Client ignores or cannot use the new feature. | Gate features by negotiated capabilities; keep old feature paths intact. |
| Server mutates the tool catalog at runtime. | Host uses cached tool list, missing new tools or calling removed ones. | Where supported, handle `notifications/tools/list_changed` and refresh lists; keep advertising old tools during the compatibility window. |
| Upgrading Spring AI / MCP SDK without changing intended protocol. | Serializers, generated schemas, defaults, error mapping, or auto-configuration change. | Run contract tests with real client/server pairs; never conclude compatibility just from a passing build. |

Transports, protocols, libraries, and tool contracts can change **independently**. Do not expect automatic translation across every protocol version or transport. Transition support must exist explicitly in your deployed software and configuration.

## 7. Safe Change Release Process

A new release should explicitly define **which old clients require support**, **which contract is currently in use**, and **how long it will be maintained**.

### Step 1: Capture the Running Contract

Record the expected protocol/transport version, `tools/list` output, input/output schemas, resource URIs/MIME types, prompt names and arguments, sample results, error reporting format, and business semantics. Also document which hosts, permissions, and features depend on each tool.

Never rely solely on `description` as the contract source: it helps the model but cannot replace schemas, sample payloads, and business rules.

### Step 2: Classify and Choose the Upgrade Path

- **Additive change with no impact on legacy behavior:** may keep the same name and extend carefully, but must be tested with real clients.
- **Schema/semantic change:** introduce a new tool/resource/prompt name or an explicit v1 adapter.
- **Protocol/transport change:** maintain the old connection path or schedule client migration; never mask incompatibility by tweaking metadata.
- **Mandatory security change:** enforce the latest policy while announcing and designing appropriate errors/upgrade paths; never leave a vulnerability open for compatibility.

### Step 3: Release Using Expand-and-Contract

```mermaid
flowchart LR
    A["1. Keep v1 stable"] --> B["2. Add v2"]
    B --> C["3. Move new hosts to v2"]
    C --> D["4. Monitor clients still calling v1"]
    D --> E{"Ready to retire v1?"}
    E -->|Not yet| D
    E -->|Yes| F["5. Announce, lock scope,<br/>then remove v1 on schedule"]
```

During coexistence, the server exposes both v1 and v2 with consistent authorization on the underlying action. Never mutate v1 behavior to experiment with v2. If the server might roll back, ensure new hosts do not suddenly rely exclusively on a v2 tool absent from the older server; use feature flags or check tool availability by name/schema before enabling the new flow.

### Step 4: Observe and Publish the Support Lifecycle

Track minimum metrics: call counts by **tool name and version**, success/error rates, parse/schema errors, transport/protocol incompatibilities, clients still calling v1, latency, and retry counts. Never write raw tokens, credentials, or sensitive data to logs.

Publish a v1 deprecation policy covering affected versions, replacement paths, impact bounds, notice milestones, planned end-of-support date, and rollback plan. Remove v1 only after confirming in-scope clients have migrated or accepted end-of-support.

## 8. Compatibility Test Matrix

Suppose a release has **client C1** (knows only tool v1), **client C2** (knows v2 and can fall back), **server S1** (has only v1), and **server S2** (retains both v1/v2). This matrix applies once both sides already share a common protocol version and transport.

| Pair | Expected Behavior | What to Verify |
| --- | --- | --- |
| **C1 + S1** | Runs as before. | Baseline comparing inputs, outputs, and errors. |
| **C1 + S2** | Still uses `get_invoice` as before. | Server preserves name, schema, VND unit, errors, and permissions for v1 data. |
| **C2 + S2** | Uses `get_invoice_v2`. | Correctly reads `currency` and `amountMinor`, enforces proper permissions. |
| **C2 + S1** | Falls back to v1 **if the client is designed to support fallback**; otherwise clearly reports missing feature. | Does not assume v2 exists; avoids infinite retry loops. |

Expand the matrix by individual transport and protocol. For instance, an old client supporting only HTTP + SSE cannot pass `initialize` against a Streamable HTTP-only server merely by selecting tool v1.

### Mandatory Test Cases to Include

| Test Case | Trigger | Expected Result |
| --- | --- | --- |
| v1 catalog | C1 calls `tools/list` on S2. | Tool `get_invoice` still exists with the old schema. |
| Legacy payload | C1 calls `tools/call` with only `invoiceId`. | Server accepts the valid input and returns output preserving legacy semantics. |
| Output types | S2 returns data to C1 with a strict parser. | No unexpected fields or formats cause the old parser to break outside the committed contract. |
| Currency unit | C1 reads a VND invoice. | `totalVnd` is the exact dong amount as in v1; not converted to another unit. |
| New currency | C1 requests an invoice unrepresentable in v1. | Controlled error or clear upgrade path; never returns misleading numbers. |
| Identity/tenant | C1 requests another tenant's invoice. | S2 rejects; authorization holds identically even through the v1 adapter. |
| Write tool protection | Server adds `refund_invoice_v2`. | C1 cannot call outside its permissions; new tool does not unintentionally widen privileges. |
| Dynamic catalog change | Server publishes a new tool and emits notification where supported. | Client handles per capabilities; does not depend on notifications if unsupported. |
| Disconnection | Timeout between `tools/call` and response. | Status reported accurately; side-effecting operations are not blindly retried. |
| Disjoint protocols | Client/server support non-overlapping protocol versions. | Clear rejection or configured compatibility path; never treat connection as successful. |
| Old resource/prompt | Client requests v1 URI/prompt name. | Content matches old format and args throughout the committed support window. |

### Conceptual Contract Test Example

```text
Given: client C1 only knows tool "get_invoice"
And:   server S2 advertises "get_invoice" and "get_invoice_v2"

When:  C1 calls tools/list
Then:  "get_invoice" is found
And:   inputSchema requires "invoiceId", with no new required fields

When:  C1 calls get_invoice(invoiceId = "INV-1001")
Then:  result retains fields invoiceId, status, totalVnd
And:   totalVnd has the same meaning and type as in v1

When:  client C1 requests another user's invoice ID
Then:  rejected based on authenticated principal
And:   no invoice data, token, or stack trace is leaked
```

This is a test scenario, not the syntax of a specific test framework. To be certain, run at least one real integration test between an older MCP Client/Host and the new MCP Server over the deployed transport, in addition to unit tests of Java methods.

## 9. Errors and Compatibility: Preventing "False Success"

MCP can report failures at multiple layers:

1. **Connection/transport**: timeouts, lost sessions, unreachable endpoints.
2. **Protocol**: unsupported version, invalid JSON-RPC request, method not found.
3. **Tool execution**: invalid parameters, permission denied, missing entity, business system error; some execution errors may appear inside the tool result via `isError` per the supported contract.
4. **Host response parsing**: old parser fails to understand new types/formats, missing fields, or oversized payloads.

An old client must not conflate these states. For **read-only** tools, bounded retries can be designed when appropriate. For **write** tools like `issue_refund`, a timeout **does not prove the operation did not run**; an idempotency key and status check are required before retrying.

When moving from v1 to v2, never turn a "permission denied" error into an empty result or turn a business failure into a "completed" message. Those are semantic shifts that clients or models can mishandle.

## 10. Hands-On Scenario

A customer care application uses `ChatClient` and an MCP Client calling two tools on a Spring AI MCP Server:

- `find_order` returns `{"orderId":"O-103","status":"SHIPPED","totalVnd":250000}`.
- `cancel_order` cancels an order, restricted to authorized staff and logged on every cancellation.

The team wants to add multi-currency support, detailed delivery status, and duplicate-cancellation protection. They plan to rename `totalVnd` to `totalAmount`, change `status` from a string to an object, require a `currency` parameter, and auto-retry `cancel_order` after timeouts.

**Design task:** identify which changes break old clients; propose a `find_order_v2` contract or v1 adapter; describe authorization and idempotency for `cancel_order`; write at least four C1/S2 test cases; state when `find_order` can be retired.

Review hints:

- Keep `find_order` and its old schema/unit for data representable in v1; use `find_order_v2` for the new structure and explicit currency code.
- Never require v1 clients to send `currency` if the v1 contract previously omitted that field.
- Never alter the meaning of `status` in the v1 tool; place the detailed object structure in v2.
- Continue authenticating and authorizing directly on the server/service for both v1 and v2; cancellation retries must be guarded with idempotency.
- Retire v1 only after announcing, measuring usage, testing migration, and confirming support-scope sign-off.

## Key Takeaways

For **existing clients to keep working** in a Spring AI MCP system, you must preserve **both MCP connectivity and the contract clients already rely on**. Protocol version and `capabilities` handle technical negotiation; tool names, JSON Schemas, outputs, resource URIs, prompt arguments, and business rules determine practical compatibility. A controlled upgrade path is **preserve the v1 contract, add the v2 contract, test real client/server pairs, migrate with observability, and retire v1 on an announced schedule**.
