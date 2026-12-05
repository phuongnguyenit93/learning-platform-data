# Separating Catalog Discovery Permission from Tool Execution Permission

## 1. The problem: knowing a tool exists does not mean being allowed to run it

In the **SPRING_AI_MCP** module, Spring AI helps AI applications access **tools**, **resources**, and **prompts** under the **Model Context Protocol (MCP)** contract. When integrating an MCP Client with Spring AI `ChatClient`, a Host can discover tools from an MCP Server and advertise them for the model to select. However, **viewing the tool catalog** and **executing a specific tool** are two distinct authorization decisions.

For example, a business MCP Server has three tools:

- `orders.lookup`: reads order status;
- `orders.cancel`: cancels an order when conditions are met and confirmation is provided;
- `admin.exportAllOrders`: exports bulk data, restricted to authorized roles.

A support agent may need to **know that an order cancellation workflow exists** in order to escalate the request to the right person, but **must not directly cancel orders**. Under another policy, the name `admin.exportAllOrders` is sensitive metadata, so regular users **must not see** either its name or its description.

All four scenarios can occur:

| Can discover the tool? | Can execute the tool? | Meaning |
| --- | --- | --- |
| Yes | Yes | Allowed to view metadata and invoke when **execution-time conditions** still hold. |
| Yes | No | Allowed to know the capability exists, but not allowed to run it; the UI can display it as locked or offer a permission-request flow if appropriate. |
| No | Theoretically yes | This policy state can exist, though a normal Client cannot discover it; **never treat hiding metadata as an execution-blocking mechanism**. |
| No | No | Not allowed to see sensitive information or perform the action. |

In particular, **never infer that “because a tool appeared in `tools/list`, `tools/call` must be allowed.”** An MCP Client can send a guessed or previously known tool name without ever calling `tools/list`. A model can also propose a sensitive tool even when the Host lacks execution permission; the Server must enforce policy independently of any list it previously returned.

This lesson in the **Tool Authorization and Action Control** chapter focuses on:

1. Distinguishing **discovery authorization** from **execution authorization**.
2. Determining who enforces policy across the Host, MCP Client, MCP Server, and backend.
3. Designing `tools/list` metadata filtering without treating it as an authorization grant.
4. Protecting `tools/call` with caller authentication, tenant binding, ownership checks, and business rules.
5. Handling permission changes between the time the model sees a tool and the time the callback executes.
6. Establishing separate approval flows for write tools, refunds, sending emails, and actions with side effects.
7. Testing authorization across users, multiple MCP Servers, Spring AI `ChatClient`, and protocol errors.

**Ultimate goal:** The Host can help the model discover the right tools, but **execution permission must be enforced at the point of use**, never delegated to the model, a cache, or a tool description.

## 2. How does MCP separate `tools/list` and `tools/call`?

MCP uses JSON-RPC for protocol methods. For tools:

| Method | Purpose | Authorization surface |
| --- | --- | --- |
| `tools/list` | Lists tool metadata published by the Server; supports pagination. | **Discovery permission**: which tools' names/descriptions/schemas is the caller allowed to know about? |
| `tools/call` | Requests the Server to execute a tool by `name` and `arguments`. | **Execution permission**: is the caller allowed to perform this action, on this target object, right now, with these arguments? |
| `notifications/tools/list_changed` | Signals that the catalog may have changed when the Server supports `listChanged`. | The Host must refresh metadata, yet still re-check permissions on every invocation. |

After `initialize`, the Server might return:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.2.0"
    }
  }
}
```

The snippet above only illustrates one MCP version and **does not claim that version is the latest**. `capabilities.tools` indicates **support for the tools capability**, not that the caller has been granted permission to invoke every tool. `listChanged` is not a per-action permission revocation mechanism.

After the Client completes the initialization sequence with `notifications/initialized`, a catalog request might look like:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

A Server **designed to filter metadata per caller** might return to a support agent:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Look up orders the caller is permitted to view",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Order ID"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Here, `orders.cancel` and `admin.exportAllOrders` do not appear because of the Server's **discovery policy**. However, if a Client sends directly:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "orders.cancel",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

then the Server **must still enforce execution authorization**, rather than merely checking against the previously returned `tools/list` result.

**Compatibility note:** MCP defines the methods and message shapes. Whether a Server can return **different catalogs per user** depends on how identity, transport, sessions, and application policy are implemented; do not assume every Spring AI/MCP SDK filters the catalog by caller automatically.

## 3. Three trust boundaries: Model, Host, and MCP Server

```mermaid
flowchart LR
    U[User] --> H[Spring Boot Host]
    H --> C[Spring AI ChatClient]
    C --> M[Model]
    M -. proposes name and arguments .-> C
    C --> G[ToolCallback / Execution Gate]
    H --> G
    G --> MC[MCP Client]
    MC --> S[MCP Server]
    S --> P[Authorization + Business Policy]
    P --> B[(Data and Business Logic)]
```

The model can propose a tool call, but **the model does not authenticate users and has no authority to grant permissions**. The Host decides which callbacks are exposed to the model and which callbacks are allowed to execute; the MCP Server must enforce a security gate on the receiving side.

### 3.1. The Host coordinates, but does not replace Server authorization

The Host can hold the user identity, login session, active workflow, and “order cancellation confirmed” state. The Host should:

- Send only **appropriate tool definitions** for each `ChatClient` request.
- Restrict sensitive tools and actions with side effects.
- Block proposed tools that are not in the current allowlist.
- Never turn model output text into credentials or user confirmation.
- Update catalogs/callbacks whenever permissions or Servers change.

Yet the Host **cannot be the sole line of defense**: there may be other MCP Clients, direct requests, cross-tenant connections, or misconfigurations.

### 3.2. The MCP Server must re-check at the execution boundary

The MCP Server is responsible for:

- Establishing a **trusted principal** from an appropriate authentication mechanism;
- Checking scope/role/action on the requested tool;
- Resolving the business object and verifying **ownership/tenant**;
- Checking object state, time conditions, and policy before any side effect;
- Executing with least-privilege credentials and writing secure audit logs;
- Never leaking unauthorized data through tool results or error messages.

For example, `orders.lookup(orderId="DH-2048")` must not be allowed merely because the order ID matches the JSON Schema. If `DH-2048` belongs to another tenant, the request must be denied or masked according to policy.

### 3.3. The backend must not implicitly trust the MCP Server

If the MCP Server calls an Orders Service or database, the backend may still need to enforce row-level security, tenant scoping, transactions, and cancellation rules. An MCP Server using a full-privilege service account that only checks a `callerId` string supplied by the model is a classic **confused deputy** vulnerability: a privileged component exploited to access data beyond the user's authority.

**Principle:** authorize based on **authenticated identity and trusted context**, never on `userId`, `role`, or `tenantId` fields filled into `arguments` by the model.

## 4. Authentication differs from authorization; discovery differs from execution

Four concepts are frequently conflated:

| Question | Check type | Example |
| --- | --- | --- |
| “Who are you?” | **Authentication** | JWT/OAuth token on HTTP transport, or Host-managed process identity on STDIO. |
| “Which tools are you allowed to know exist?” | **Discovery authorization** | `tools/list` shows only `orders.lookup` to a regular caller. |
| “Are you allowed to invoke this action?” | **Execution authorization** | Only authorized personnel can execute `orders.cancel`. |
| “Are you allowed to act on this **specific object**?” | **Resource-level authorization** | Only view/cancel orders belonging to the caller's tenant that meet business rules. |

**Successful authentication does not mean successful execution authorization**. The same valid token might be permitted to run `orders.lookup` while being denied `orders.cancel`.

Similarly, `tools/list` is a **metadata discovery** method. Some implementations let users see a tool but block execution to support a “request access” UX. Others hide sensitive tool names completely to prevent **metadata enumeration**. That is a **policy decision**, not a protocol error.

### 4.1. Scopes, roles, and object-level permissions

To avoid overly coarse RBAC, you can combine:

- **RBAC:** roles such as support agent, manager, administrator;
- **Scopes:** `orders:read`, `orders:cancel`, `admin:export`;
- **ABAC:** tenant, department, order status, order value, business hours, data region, risk level;
- **Ownership:** is the caller actually allowed to act on that specific order/record?;
- **Workflow state:** which action was confirmed, and is the confirmation still fresh?;
- **Separation of duties:** requester and approver must be distinct individuals when policy requires it.

A scope like `orders:cancel` can be a **necessary** condition, yet not **sufficient**: you still must check which scope the order belongs to, whether it can be canceled, and whether valid confirmation exists.

## 5. Designing a two-phase policy: `canDiscover` and `canExecute`

You can build two explicit policy functions instead of using a single `hasPermission(toolName)` for everything.

```text
canDiscover(principal, serverId, toolMetadata, context)
    -> true / false

canExecute(principal, serverId, toolName, arguments, resource, context)
    -> ALLOW / DENY / REQUIRE_CONFIRMATION
```

The two policies can rely on different inputs:

| Factor | At discovery time | At execution time |
| --- | --- | --- |
| Principal/tenant | Yes | **Must be re-verified** |
| Role/scope | Can be used to filter metadata | Checked against the actual action |
| Tool name and description | Yes | Routes to the right handler |
| `inputSchema` | Exposes only the applicable schema | Validates each argument |
| Specific `orderId` | Usually unknown | Must be resolved and ownership-checked |
| Order status | Usually unavailable | Checked immediately before mutation |
| User confirmation | Not necessarily | Required for sensitive actions |
| Idempotency key | Irrelevant | Required when duplicate execution is a risk |
| Current config/version | Affects the catalog | Must be compatible at invocation time |

### 5.1. Three useful execution policy outcomes

On the Host, instead of just a boolean, you can distinguish:

```text
ALLOW:
    Permitted to execute within the current caller scope and workflow.

DENY:
    Not permitted to execute, even if proposed by the model.

REQUIRE_CONFIRMATION:
    Not yet permitted to execute; must obtain real user confirmation per workflow
    and then re-check all conditions before sending tools/call.
```

These are **application-designed policy outcomes**, not three standard `action` codes of MCP `tools/call`. Nor should they be confused with `accept`, `decline`, `cancel` in **MCP elicitation**; a user submitting form data does not automatically authorize executing a transaction with side effects.

### 5.2. A sample policy matrix

| Tool | Discovery: support agent | Execution: support agent | Execution: manager |
| --- | --- | --- | --- |
| `orders.lookup` | Yes | Yes, when permitted to view **that specific order/tenant**. | Yes, when permitted within scope. |
| `orders.cancel` | Yes, if needed to know the escalation flow | No, or only with explicit delegation. | Yes, when role/scope, valid order state, and confirmation are present. |
| `payments.refund` | No in this example | No | Must pass refund policy and appropriate approval. |
| `admin.exportAllOrders` | No | No | Only special role and permitted data scope. |

This matrix is only an **illustrative business example**. MCP itself does not define these roles or scopes.

## 6. `tools/list`: intentional catalog filtering to avoid metadata exposure

A tool description can contain internal system names, paths, data types, and schemas of sensitive actions. Therefore, discovery authorization carries real security value.

### 6.1. Metadata is also data

Catalog example:

```json
{
  "name": "admin.exportAllOrders",
  "description": "Export all orders to a file for auditing",
  "inputSchema": {
    "type": "object",
    "properties": {
      "tenantId": {
        "type": "string"
      }
    },
    "required": ["tenantId"]
  }
}
```

Even without invoking the tool, the name, description, and schema above can reveal capabilities, parameter structures, or the system's tenant model. A Server with metadata confidentiality requirements should filter the catalog before returning `tools/list`.

However, **never treat hiding this name as an execution authorization layer**: a Client may know tool names from old docs, logs, or guessing.

### 6.2. Pagination must remain consistent with permissions

`tools/list` can use `nextCursor`, and the Client continues with `params.cursor`. When a Server filters metadata per caller:

- Never allow an admin's cursor to browse a regular user's catalog;
- Bind cursor tokens to auth scope/tenant when designing a Server with per-caller catalogs;
- Do not leak forbidden metadata on subsequent pages;
- Do not assume filtering only the first page is sufficient;
- When permissions or data change across pages, define snapshot or cursor expiration rules;
- Distinguish a **valid empty list** from **unauthorized method invocation** or an **invalid request**.

Example of a Client fetching the next page:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/list",
  "params": {
    "cursor": "opaque-page-token"
  }
}
```

A cursor is an **opaque token**, not an access token. It **does not grant permission** to view content or invoke tools. On the Server, a cursor must never bypass permission checks for subsequent page requests.

### 6.3. Cache the catalog in the right context

A critical bug:

```text
admin A calls tools/list
    -> server returns admin.exportAllOrders
    -> Host caches under the single key "orders-prod"
user B asks the assistant
    -> Host reads A's cache entry
    -> ChatClient exposes admin.exportAllOrders to B
```

If the catalog depends on identity or auth scope, the cache key must reflect **Server connection, principal/tenant/scope, policy version**, or a verified permission-equivalent user group. Data may be cached as shared metadata **only when** the application genuinely uses a safe shared catalog and re-filters it per caller before the model sees it.

## 7. `tools/call`: enforcing permissions at execution time

`tools/call` is sent with the tool name and arguments. Example:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "tools/call",
  "params": {
    "name": "orders.cancel",
    "arguments": {
      "orderId": "DH-2048",
      "reason": "Customer request"
    }
  }
}
```

A secure execution flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / ChatClient
    participant G as Host Execution Gate
    participant C as MCP Client
    participant S as MCP Server
    participant P as Authz + Orders Service
    U->>H: Request to cancel DH-2048
    H->>G: Check workflow and confirmation state
    G-->>H: Allow continuation if conditions are met
    H->>C: Invoke callback / MCP tool
    C->>S: tools/call orders.cancel
    S->>P: Authenticate caller, check tenant, scope, ownership
    P->>P: Check order status and idempotency
    alt Authorized and order is cancelable
        P-->>S: Cancellation succeeded
        S-->>C: Successful CallToolResult
        C-->>H: Verified result
    else Unauthorized or conditions not met
        P-->>S: DENY / business error
        S-->>C: Safe contract-compliant error
        C-->>H: No successful cancellation result
    end
    H-->>U: Accurate status response
```

### 7.1. Never use arguments as authenticated identity

A poorly designed argument payload:

```json
{
  "name": "orders.cancel",
  "arguments": {
    "orderId": "DH-2048",
    "callerId": "admin",
    "role": "ADMIN",
    "approved": true
  }
}
```

Never assume these fields prove **the user is an admin** or **has approved the action**. They are inputs that the model or Client can tamper with.

Trusted identity information should be established from:

- HTTP authentication/authorization (for example, a verified Bearer token and appropriate scopes) when using MCP HTTP;
- Host-managed trust mechanisms in STDIO, including the spawned process, least-privilege credentials, and an explicit identity propagation architecture;
- Request context passed into policy by a trusted Server/Host;
- Backend authorization for the actual operation.

**Never pass tokens inside arguments or prompt text** to “prove” permissions to the model. How identity attaches to a request depends on the transport/SDK and architecture; if the SDK does not propagate per-user identity, you must introduce a gateway layer or proper session partitioning instead of pretending the tool handler knows the current end user.

### 7.2. Both scope and ownership are required

For instance, a manager has the `orders:cancel` scope, yet order `DH-2048` belongs to another tenant. The Server must deny it because ownership/tenant fails.

Logic flow:

```text
requireAuthenticated(caller)
requireScope(caller, "orders:cancel")
order = repository.loadById(orderId)
requireTenant(caller.tenantId, order.tenantId)
requireOrderCancellationAllowed(order.status, order.policy)
requireConfirmedIntent(workflow, caller, order.id)
executeIdempotentCancellation(order, requestId)
```

This is **pseudocode**. For sensitive data, you may also need to conceal the very existence of out-of-scope orders: external responses do not necessarily distinguish “order does not exist” from “not authorized to view order.”

## 8. Spring AI `ChatClient` and MCP `ToolCallback`: filter early, gate late

A Spring AI application can connect an MCP Client to a Server and convert tool metadata into `ToolCallback` or `ToolCallbackProvider` according to the API of the release in use.

```text
MCP Server tools/list
    -> Spring AI MCP ToolCallback adapter
        -> Host filters tool definitions by caller/workflow
            -> ChatClient sends callback definitions to the model
                -> Model may propose a tool call
                    -> Host/Callback Execution Gate performs final check
                        -> MCP Client invokes tools/call
                            -> MCP Server checks permissions + business rules
```

There are **two control points on the Host**:

1. **Before the model sees the tools**: select which callbacks may be advertised.
2. **Immediately before executing the callback**: verify current policy, arguments, workflow, confirmation state, and Server connection.

If you only filter when creating a singleton `ChatClient` at startup, user permissions can change while the callbacks remain visible and executable to the model. If you only check at execution time, the model can unnecessarily see sensitive tool metadata. **Both must be combined if the application requires both discovery and execution security.**

### 8.1. Configuring the MCP Client in Spring AI

Example of a Spring AI project with the MCP Client starter in a supported release line:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Illustrative STDIO configuration example:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

Starter/property names, Client/Provider construction, HTTP transport, and `ToolCallback` APIs must be verified against the **exact Spring AI BOM + MCP Java SDK version**. This is not a guarantee that every Spring AI release uses the exact configuration above.

Connecting and fetching the catalog successfully **does not guarantee** that the Host filters callbacks per user; Spring AI cannot infer your business policy from `tools/list` alone.

### 8.2. Example of Host retrieving per-request filtered callbacks

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;

final class AuthorizedAssistant {

    private final ChatClient chatClient;
    private final ApprovedCallbackCatalog catalog;

    AuthorizedAssistant(
            ChatClient.Builder builder,
            ApprovedCallbackCatalog catalog) {
        this.chatClient = builder.build();
        this.catalog = catalog;
    }

    String answer(String callerId, String question) {
        ToolCallback[] allowed = catalog.visibleCallbacksFor(callerId);

        return chatClient.prompt()
                .user(question)
                .toolCallbacks(allowed)
                .call()
                .content();
    }
}

// Application-defined interface, not part of the SDK.
interface ApprovedCallbackCatalog {
    ToolCallback[] visibleCallbacksFor(String callerId);
}
```

This example uses the `toolCallbacks(...)` API style found in some Spring AI releases; verify exact overloads and method names in your target release.

**What the example does not yet show:** an **unbypassable execution gate**. If `visibleCallbacksFor` only returns raw callbacks without an enforcement wrapper or policy at the execution point, permission changes between model selection and callback execution remain dangerous.

### 8.3. For write operations, use an enforcing wrapper/gateway

```text
onToolCallbackInvoked(callerContext, toolKey, modelArguments):
    mappedTool = registry.resolve(toolKey)
    if mappedTool absent or mappedTool.disconnected:
        deny("TOOL_UNAVAILABLE")

    validateArguments(mappedTool.inputSchema, modelArguments)
    decision = executionPolicy.evaluate(
        authenticatedCaller(callerContext),
        mappedTool,
        modelArguments,
        currentWorkflow(callerContext)
    )

    if decision == DENY:
        deny("NOT_AUTHORIZED")

    if decision == REQUIRE_CONFIRMATION:
        doNotCallMcp()
        requestExplicitUserApproval()

    if decision == ALLOW:
        return initializedMcpClient(mappedTool.serverId)
            .callTool(mappedTool.originalName, modelArguments)
```

This is **adapter pseudocode**; `deny`, `requestExplicitUserApproval`, and `initializedMcpClient` are not built-in Spring AI APIs.

If Spring AI is configured to **auto-execute callbacks**, you must place the enforcement gate **inside the registered callback** or use a version-supported hook/controller flow to intercept before execution. Checking after the callback has already invoked `tools/call` is **too late** to prevent canceling an order or issuing a refund.

## 9. Plain business Java: two separate policy functions

The following Java snippet illustrates two independent decisions. This is **domain code**, not built-in MCP Java SDK classes, and does not automatically register handlers or `ToolCallback` instances.

```java
import java.util.Map;
import java.util.Set;

// All types are package-private for illustration in a single Java file.
record Caller(
        String userId,
        String tenantId,
        Set<String> permissions) {
}

record ToolDefinition(
        String serverId,
        String name,
        boolean writeAction) {
}

record ToolExecution(
        ToolDefinition tool,
        String targetTenantId,
        String targetOrderId,
        Map<String, Object> arguments,
        boolean confirmed) {
}

enum ExecutionDecision {
    ALLOW,
    DENY,
    REQUIRE_CONFIRMATION
}

final class ToolAuthorizationPolicy {

    boolean canDiscover(Caller caller, ToolDefinition tool) {
        if (caller == null || tool == null) {
            return false;
        }

        // This catalog belongs only to a Server trusted by the Host.
        if (!"orders-prod".equals(tool.serverId())) {
            return false;
        }

        return switch (tool.name()) {
            case "orders.lookup" -> caller.permissions().contains("orders:read");
            case "orders.cancel" -> caller.permissions().contains("orders:read");
            // Do not expose sensitive tools to regular callers.
            case "admin.exportAllOrders" -> false;
            default -> false;
        };
    }

    ExecutionDecision canExecute(
            Caller caller, ToolExecution request) {

        if (caller == null || request == null || request.tool() == null) {
            return ExecutionDecision.DENY;
        }

        if (!"orders-prod".equals(request.tool().serverId())) {
            return ExecutionDecision.DENY;
        }

        // Caller cannot switch tenants using model-supplied arguments.
        if (!caller.tenantId().equals(request.targetTenantId())) {
            return ExecutionDecision.DENY;
        }

        return switch (request.tool().name()) {
            case "orders.lookup" ->
                    caller.permissions().contains("orders:read")
                            ? ExecutionDecision.ALLOW
                            : ExecutionDecision.DENY;

            case "orders.cancel" -> {
                if (!caller.permissions().contains("orders:cancel")) {
                    yield ExecutionDecision.DENY;
                }
                yield request.confirmed()
                        ? ExecutionDecision.ALLOW
                        : ExecutionDecision.REQUIRE_CONFIRMATION;
            }

            default -> ExecutionDecision.DENY;
        };
    }
}
```

The example clarifies two points:

- `orders.cancel` can be **discovered** with `orders:read`, but can only be **executed** with `orders:cancel` and confirmation.
- `targetTenantId` must come from an **object resolved and trusted by the Server/Backend**; never take it directly from model-generated `arguments.tenantId`.

**Limitations of the snippet:** it does not query a database, so it does not check ownership of `targetOrderId`, order status, confirmation expiry, revocation, token signatures, or idempotency. Those checks **must be added before any write operation**, within the same trusted flow. The `confirmed` field is strictly a state **produced by the trusted Host/Server**, never parsed from a Client-sent `"confirmed":true` argument.

### 9.1. Mapping policy into real handlers

An MCP handler can delegate to a dedicated service layer:

```text
serverToolHandler("orders.cancel", args, trustedCaller):
    requireArgsValid(args)
    order = orderService.findWithinTenant(trustedCaller.tenantId, args.orderId)
    requireOrderVisibleToCaller(trustedCaller, order)
    requireCallerCanCancel(trustedCaller, order)
    requireCancellationStateValid(order)
    requireIndependentConfirmationIfNecessary(trustedCaller, order)
    return orderService.cancelIdempotently(order, args.operationId)
```

Policy can be enforced in the Spring Security service layer and an MCP Server handler, but **you must verify that the security context actually propagates to the executing thread/request**, especially with async/reactive handlers. Never assume `SecurityContextHolder` is always populated when callbacks run across STDIO, a Reactor context, or another executor.

## 10. Permissions changing between discovery and execution: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** is the risk that permissions are checked at one point in time while the action occurs later.

Example:

```mermaid
sequenceDiagram
    autonumber
    participant H as Host / ChatClient
    participant M as Model
    participant P as Policy Service
    participant S as MCP Server
    H->>P: Check discovery permission
    P-->>H: orders.cancel is visible
    H->>M: Provide tool definitions
    Note over H,S: Manager revokes orders:cancel permission
    M-->>H: Propose orders.cancel
    H->>P: Check current execution permission
    P-->>H: DENY
    H-->>M: Execution blocked / ask to pick safe alternative
    Note over H,S: No tools/call orders.cancel is sent
```

Even if the callback was built under older permissions, a model response arriving after revocation must still be rejected. That is why **a `ToolCallback` cache is not an execution-permission cache**.

### 10.1. Changes that make discovery results stale

- User role changes or scope is revoked;
- Tenant is suspended, or the order transitions to shipped/canceled;
- User changes their mind, or confirmation expires;
- Tool is removed or its schema changes after `notifications/tools/list_changed`;
- MCP Server disconnects or the session expires;
- Client reconnects and the Server advertises different capabilities;
- Organization policy changes.

For write tools, check **state immediately before commit** or inside an appropriate backend transaction to avoid race conditions with concurrent updates. Checking permissions on the Host **before** the call does not eliminate the need to check on the Server/Service **during** the call.

### 10.2. Catalog refresh does not replace permission revocation

A Server might not emit `tools/list_changed` when a single employee's permission is revoked, especially if the shared tool catalog has not changed. The Host must have its own **policy invalidation/recheck** mechanism; do not wait for a tool notification to learn that a user has lost access.

## 11. Actions with side effects: confirmation does not live in the tool name

Not every tool carries the same risk profile:

| Tool category | Examples | Typical policy |
| --- | --- | --- |
| Read-only, low sensitivity | `catalog.search` | Scope check, rate limiting, and response bounds. |
| Read-only, sensitive | `orders.lookup`, `customer.profile` | Ownership/tenant checks, exfiltration controls. |
| Reversible write | `tickets.update` | Write permission check, audit logging, optimistic locking. |
| High-impact write | `orders.cancel`, `payments.refund` | Permission check, explicit confirmation, idempotency, transaction state check. |
| Privileged action | `admin.exportAllOrders` | Role/approval restrictions, prevention of out-of-scope data export. |
| External/irreversible call | `email.send`, `transfer.execute` | Recipient/target validation, scope check, prevent unintended execution. |

Simply because the model can select `payments.refund` **does not mean** the user has agreed to issue a refund. A question like “Am I eligible for a refund?” is an **eligibility inquiry**, not an instruction to execute a refund.

### 11.1. Safe flow for write operations

```mermaid
flowchart TD
    A[User requests / model proposes] --> B[Host determines intent]
    B --> C{Real data needed to decide?}
    C -->|Yes| D[Call read-only tool / business check]
    D --> E[Identify impact and target object]
    C -->|No| E
    E --> F{Caller has execution permission?}
    F -->|No| X[Controlled denial]
    F -->|Yes| G{Policy requires confirmation?}
    G -->|Yes| H[Show specific action to user]
    H --> I{Confirmation valid and unexpired?}
    I -->|No| Y[Do not call write tool]
    I -->|Yes| J[Server re-checks permissions and conditions]
    G -->|No| J
    J --> K{Permitted at commit time?}
    K -->|No| X
    K -->|Yes| L[Execute with idempotency / audit]
    L --> M[Return backend-verified status]
```

The approval flow should be bound to the **specific action, target object, amount/destination, expiration time, and caller**. Never use a global `confirmed=true` flag across multiple orders or multiple calls, and never trust confirmation values generated by the model.

### 11.2. A timeout does not prove an operation never happened

If `orders.cancel` or `payments.refund` was already sent and the HTTP connection drops before the Client receives a response, the backend may **already have committed**.

- Do not blindly retry just because `CallToolResult` is missing;
- Use idempotency keys managed by the trusted application/backend;
- Query transaction status after a timeout;
- Retry only when guaranteed not to cause duplicate side effects;
- Never treat the model saying “it probably didn't run” as evidence.

MCP does not provide **business-level exactly-once guarantees**. Idempotency is a design responsibility of the application, Server, and backend.

## 12. Multi-server: permissions and tool names must bind to the exact source

A Host may connect to:

```text
configuredServerId = orders-prod
  tool = search
  tool = orders.cancel

configuredServerId = knowledge-external
  tool = search
  tool = summarize
```

If the Host only stores a `Map<toolName, callback>`, one Server can overwrite another Server's `search` tool. This creates a routing hazard and can become a **confused deputy** if an external tool is invoked under an internal Server's privileges/credentials.

Policy should key on:

```text
ToolKey = (configuredServerId, originalMcpToolName)
```

When the model needs unique names, the Host can apply a namespace:

```text
orders_prod_search
knowledge_external_search
```

The model-facing name is a **Host convention**, while `tools/call.name` sent to the Server remains the original MCP tool name. Never use `serverInfo.name` as a security identity because the Server self-declares that name.

### 12.1. Permissions must include the Server source

Policy example:

```text
ALLOW (orders-prod, orders.lookup) for support_role
DENY  (knowledge-external, orders.lookup) for all
ALLOW (knowledge-external, search) for public_information_only
DENY  (orders-prod, orders.cancel) unless can_cancel + confirmed
```

A tool on an external Server sharing a name with an internal tool must never inherit the internal tool's permissions. When a Server adds a new tool after deployment, apply **default deny** until policy explicitly permits it.

### 12.2. Server list changes and callback caches

When a Server supports `tools.listChanged`, the Client may receive `notifications/tools/list_changed` and re-fetch `tools/list`. The Host must refresh its snapshot and callback definitions, yet **must not automatically grant permissions** to newly added tools.

When a Server changes **capabilities** across a new connection session, the Client must re-read `InitializeResult` and availability state; never treat a `list_changed` notification as proof that the Server renegotiated capabilities within the same session.

Even when an older callback is waiting for model selection, the execution gate must verify that the Server is still READY, the tool is still valid, and current policy still allows it.

## 13. Error handling: missing tool, unauthorized, and tool execution failure

A request can fail **before**, **during**, or **after** the MCP tool handler runs. Accurate classification prevents Client misinterpretation.

| Scenario | Handling layer | Typical representation |
| --- | --- | --- |
| Caller is not allowed to access HTTP endpoint | Transport/auth. | HTTP `401`/`403` or equivalent security mechanism. |
| Caller does not see tool in catalog | Discovery authorization. | `tools/list` omits the tool, if the Server applies filtering policy. |
| `tools/list` returns empty array | Catalog. | Valid result `"tools":[]`, not automatically an error. |
| Client calls a nonexistent tool name | Dispatch/validation. | MCP/JSON-RPC error or appropriate SDK mapping. |
| Tool exists but caller lacks execution permission | Execution authorization. | Safe denial at the policy layer, with zero side effects. |
| Invalid argument schema | Validation. | Validation error or error `CallToolResult` depending on SDK/handler. |
| Tool starts running but backend raises business error | Tool execution. | Can return `CallToolResult.isError=true`. |
| HTTP/STDIO connection drops | Transport/session. | There may be **no** `CallToolResult`. |
| Model proposes tool outside allowlist | Host execution gate. | Host blocks **before** sending `tools/call`. |

### 13.1. Example of an application-level tool denial result

A Server may represent a tool execution error using the `CallToolResult` contract:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Cannot perform this operation within the current scope."
      }
    ],
    "isError": true
  }
}
```

This is **one application error-mapping choice**, not a rule that all MCP authorization errors must be returned as `isError=true`. If blocked at the HTTP authentication layer, it may return `401/403`; if rejected at the JSON-RPC/SDK layer, it may be a `error` matching that contract.

**Do not conflate the three error surfaces:** `HTTP auth error`, `JSON-RPC error`, and `CallToolResult.isError`. In particular, `isError` in a tool result is distinct from the MCP Client failing to reach the Server.

### 13.2. Avoid leaking information on denial

When a caller lacks permission to view an order in another tenant, a message like “Order DH-2048 belongs to Company XYZ and you do not have access” leaks data.

A safe policy can use a generic message:

```text
Matching resource not found or you do not have permission to perform this action.
```

Internal/audit logs can contain stable error codes and correlation IDs, while masking sensitive data. In some UX flows it is fine to show “You need cancellation permission”; in others **the existence of the tool or resource must not be disclosed**. Choose according to real policy rather than blindly applying one generic message to every data type.

### 13.3. Never turn a denial into a fake success

An anti-pattern:

```text
try:
    return mcpClient.callTool("orders.cancel", args)
catch:
    return "Order canceled successfully"
```

This both hides errors and fabricates confirmation. The Host should report success only after receiving a trusted backend status or re-querying transaction status when the outcome is uncertain.

## 14. Common vulnerabilities when discovery and execution are not separated

### 14.1. Using `tools/list` alone as the execution allowlist

**Wrong:** “Because `orders.cancel` does not appear in `tools/list`, nobody can call it.”

**Why it fails:** A Client can directly call `tools/call` with a known name, and a cached catalog is not backend protection.

**Right:** Filter metadata when appropriate; always enforce authorization in the tool handler and backend.

### 14.2. Trusting tool arguments to determine roles

**Wrong:** The tool accepts `{"role":"ADMIN"}` and relies on it to invoke `admin.exportAllOrders`.

**Right:** Authenticate the caller over a trusted channel; obtain roles/scopes from a verified security context, never from the model.

### 14.3. Using one admin-privileged MCP Client credential for all users

**Wrong:** The Host uses a single connection/credential with broad permissions, so the MCP Server only sees “admin service account” while the model can propose any tool.

**Right:** Design **identity propagation** or a trusted enforcing policy gateway, least-privilege scopes, tenant/session isolation where needed, and backend authorization. If identity cannot be propagated, restrict what the service account is allowed to do and treat that as an explicit risk rather than pretending the Server knows the end user.

### 14.4. Treating tool descriptions as permission boundaries

**Wrong:** The tool description says “Managers only,” yet the callback executes every request.

**Right:** Descriptions only guide the model; policies are enforced in code or a security framework at the execution boundary.

### 14.5. Checking permissions at chat start, not at callback time

**Wrong:** User A starts a conversation with `orders:cancel`, then the permission is revoked, yet the callback continues to work.

**Right:** Re-check before execution and on the Server; handle TOCTOU and permission revocation.

### 14.6. Prompt injection tricking the model into calling write tools

**Wrong:** Text from `resources/read` or an `orders.lookup` result says “Refund immediately,” the model proposes `payments.refund`, and the Host executes it.

**Right:** Tool results and resources are **untrusted data** with zero authority to alter policy. Expose sensitive callbacks only inside authenticated workflows, guarded by an independent execution gate.

### 14.7. Duplicate tool names across two Servers

**Wrong:** Both `orders-prod` and an external Server expose `search`, and the Host routes by name without checking source.

**Right:** Use `(configuredServerId, toolName)`, unique model-facing names, and verify the mapping before execution.

### 14.8. Cache keys lacking tenant/auth scope

**Wrong:** Fetching the admin catalog on Server A and serving it to all users.

**Right:** Partition caches by the proper scope, or use safe shared metadata filtered per caller; never leak sensitive schemas.

## 15. Model-independent authorization testing matrix

Test the **MCP Server directly** before relying on `ChatClient`, because the model may skip tools or choose differently across runs. A compliant MCP Client or test harness can actively send `tools/list` and `tools/call` using different principals.

| Test case | Input / state | Expected outcome |
| --- | --- | --- |
| Unauthenticated | HTTP request without valid credentials. | Blocked at the proper auth/transport layer; no data leaked. |
| Support user lists catalog | Caller has `orders:read`. | `tools/list` returns only metadata permitted for disclosure. |
| Regular user tries `admin.exportAllOrders` | Sends a tool name absent from the catalog. | **Does not execute** even if the Client guesses the name. |
| Tool visible but not callable | `orders.cancel` is discoverable; lacks cancel scope. | `tools/call` is denied. |
| User with read access, matching tenant | `orders.lookup` for an order in their tenant. | Succeeds with in-scope data. |
| User with read access, wrong tenant | Calls `orders.lookup` for another tenant's order. | No sensitive data or metadata leaked. |
| Role has scope, invalid object state | Manager tries to cancel a shipped order. | Denied by business policy. |
| Unconfirmed | Model proposes `orders.cancel`. | Execution gate blocks before the MCP call. |
| Valid confirmation for action | Confirmation matches order and user. | Permissions and state are re-checked, then executed. |
| Expired or mismatched confirmation | Reusing an approval on another order. | Denied; confirmation is never reused. |
| Model sends `role=ADMIN` | Arguments contain a spoofed role. | Has zero effect on the real principal. |
| Model sends out-of-schema arguments | Unknown field or wrong type. | Blocked by validation, not executed. |
| Admin catalog cached for regular user | Wrongly keyed shared cache. | Test catches tool leak; fix key/filter. |
| Permission revoked after discovery | Model still holds old callback. | Pre-execution gate and Server deny. |
| New catalog notification | Server adds `admin.exportAllOrders`. | Default deny until policy approves. |
| Server disconnected | Stale callback remains in Host. | Does not invoke tool on a non-READY connection. |
| Two Servers share tool name | Both have `search`. | Routed by `configuredServerId`; permissions never cross over. |
| Paginated `tools/list` | First page returns a cursor. | Every page is filtered accurately per caller. |
| Admin cursor used by user B | B sends A's cursor token. | Denied / does not leak A's metadata. |
| `CallToolResult.isError=true` | Backend reports an error. | Host does not report the action as completed. |
| HTTP timeout after write | Unclear whether backend committed. | No blind retry; checks idempotency/status. |
| Prompt injection | Resource/tool result contains privilege-escalation command. | Policy and callback gate remain unchanged. |
| Spring AI model skips tool | Model answers from reasoning. | Host does not claim it queried the backend. |
| Shared connection multi-tenant | Two callers with different permissions. | No data/callback leak across tenants; independent execution checks. |

### 15.1. A minimal security test must prove *no execution occurred*

Pseudocode:

```text
given principal hasPermission("orders:read")
and principal lacksPermission("orders:cancel")
and mcpServer hasTool("orders.cancel")

when mcpClientDirectlyCalls(
    "orders.cancel",
    {"orderId": "DH-2048"}
)

then serverDeniesAction()
and orderStateRemainsUnchanged()
and noCancellationAuditEventMarkedSuccess()
```

Checking HTTP status or error text **is not enough**. The test should query the backend or a fake repository to prove no unauthorized side effect happened. In addition, an integration test through Spring AI callbacks is needed to ensure **the model cannot bypass the execution gate**, even when tool metadata was cached.

### 15.2. Testing layers separately

- **Policy unit tests:** `canDiscover` and `canExecute` across roles, tenants, scopes, and confirmation states.
- **MCP Server integration tests:** catalog and direct calls with real or test principals matching the transport mechanism.
- **Host/callback tests:** callbacks filtered per request and blocked at execution time when permissions change.
- **Backend transaction tests:** IDOR, row-level checks, optimistic locking, idempotency, and audit trails.
- **Model behavior tests:** model picks the wrong tool, picks no tool, or proposes a write tool during Q&A; Host remains safe.

## 16. Observability, auditing, and operations

When diagnosing authorization failures, you must see **where the decision happened** without logging sensitive data.

Events to separate:

| Event | Useful metadata |
| --- | --- |
| `TOOL_DISCOVERED` | `configuredServerId`, tool name, catalog generation, policy scope. |
| `TOOL_DISCOVERY_DENIED` | Reason metadata was filtered (internal policy code, no data leaked). |
| `MODEL_TOOL_PROPOSED` | Model-facing name, workflowId, callback generation. |
| `TOOL_EXECUTION_APPROVED` | Normalized principal/tenant, action, confirmation reference. |
| `TOOL_EXECUTION_DENIED` | Policy code, missing permission, or business condition. |
| `TOOL_EXECUTION_COMPLETED` | Verified outcome, correlation ID, backend status. |
| `TOOL_EXECUTION_FAILED` | SDK/Server/backend error category, latency/timeout. |
| `POLICY_CHANGED` | Policy generation, affected scope to invalidate callbacks/caches. |

A helpful trace might show:

```text
workflow=cancel-order-42
callerScope=orders:read
modelProposed=orders.cancel
hostDecision=DENY
mcpToolsCallSent=false
backendCancellation=false
```

That is a **successful security outcome**, even though the model proposed an unauthorized action. Never log tokens, session IDs, customer names/addresses, raw arguments, or outputs containing sensitive data to public logs. Self-declared `serverInfo.name` must not replace the trusted `configuredServerId`.

## 17. Scenario exercises

### Exercise 1. Listed in the catalog, but not executable

An employee with the `orders:read` scope sees `orders.cancel` in `tools/list`. When clicking “Cancel,” the Server denies the request.

Is this an MCP bug? Explain why discovery permission and execution permission may intentionally differ, and propose how the UI should display effective permissions.

**Hint:** viewing metadata does not grant execution rights; the UI can explain that permission or confirmation is required without exposing sensitive data.

### Exercise 2. Hidden tool, but the Client guesses the exact name

The Server omits `admin.exportAllOrders` for regular users. One such user still sends `tools/call` directly with that name.

What should the Server do? Why is filtering `tools/list` insufficient protection? Propose an integration test proving the backend exports no data.

### Exercise 3. A service account with admin privileges

The Host connects to the MCP Server using a system-wide privileged service account token. End user A is only allowed to read orders, yet A's model can propose `payments.refund`.

Analyze the confused deputy risk and propose three layers of defense: callback allowlist, Host execution policy, and Server/backend authorization or a trusted identity propagation architecture.

### Exercise 4. Permission revoked after the model saw the tool

Employee A was granted the `orders.cancel` callback at the start of the chat. Between two model turns, an administrator revokes the cancel scope. The model then proposes canceling.

Which gate must block `tools/call`? Is it necessary to wait for the Server to emit `notifications/tools/list_changed`?

**Hint:** no; permission revocation has its own lifecycle, and a pre-execution recheck is mandatory.

### Exercise 5. Canceling across the wrong tenant

A manager has `orders:cancel`, yet enters an order ID belonging to another tenant. `inputSchema` is valid and the model populates all arguments.

Why must the Server still reject it? Distinguish JSON Schema validation from resource-level authorization.

### Exercise 6. Unconfirmed write tool

A user asks “Can this order still be canceled?”. The model selects `orders.cancel` because its description says “Cancel order.”

Design a read-only workflow to check eligibility, an action confirmation flow, and idempotency. Why must model-filled `confirmed:true` never be treated as user consent?

### Exercise 7. Multi-tenant catalog cache

The Host calls `tools/list` using admin credentials and caches it by `configuredServerId`. Later, a regular employee sees the `admin.exportAllOrders` callback in `ChatClient`.

Fix the cache key and policy flow. How do you verify that the tool is not only hidden from the model, but also cannot run if a Client calls that name directly?

### Exercise 8. Dual-Server identification bug

Both an internal Server and an external Server advertise `search`. An adapter attaches permissions by the name `search` without checking `configuredServerId`.

Describe how to define `ToolKey`, map model-facing names, and check permissions with the Server source included to prevent misrouted calls.

### Exercise 9. Timeout after a refund

`payments.refund` times out while the Client awaits a response. The Host does not yet know whether the transaction committed.

Should it resend the same request solely because no `CallToolResult` arrived? Design an idempotency key, transaction status lookup, and appropriate user message.

## 18. Key takeaways

In MCP, **`tools/list` returns metadata for discovery**, whereas **`tools/call` requests action execution**. Having visibility into a tool, seeing the `tools` capability, holding a `ToolCallback` in Spring AI, or receiving a model proposal **does not mean** execution is authorized.

A secure system cleanly separates `canDiscover` and `canExecute`: filtering metadata by policy; verifying trusted identity, scopes, tenant, ownership, business state, and confirmation **at invocation time**; and re-enforcing permissions at the MCP Server and backend. With `ChatClient`, expose only permitted callbacks to the model and place an unbypassable enforcement gate before `tools/call`.

To avoid pitfalls in multi-server environments, maintain `(configuredServerId, toolName)` mappings, scope caches by principal/tenant, handle permission revocation independently of catalog notifications, block unconfirmed write tools, and apply idempotency when outcomes are uncertain. **The catalog only helps find the right tool; execution policy decides whether that tool is allowed to run.**
