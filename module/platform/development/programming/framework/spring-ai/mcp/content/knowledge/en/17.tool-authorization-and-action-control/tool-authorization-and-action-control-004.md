# Distinguishing Client-Side Tool Filtering from Server-Side Authorization

> **Chapter:** Tool Authorization and Action Control  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** When integrating an MCP Server with Spring AI `ChatClient`, **client-side tool filtering** decides which tools are presented to the model and user within an AI flow. **Server-side authorization**, by contrast, decides whether an authenticated principal **is permitted to execute that tool with specific arguments and resources**. This lesson examines both boundaries, exposes bypass scenarios against client filters, and walks through combining Spring AI `McpToolFilter`/`McpModernToolFilter` with HTTP authentication, business authorization, and confirmation before side-effecting actions.

## Learning objectives

After this lesson, you will be able to:

1. State the exact responsibilities of **client-side tool filtering**, **tool selection/confirmation**, and **server-side authentication/authorization**.
2. Explain `tools/list`, `tools/call`, and why a filtered tool list **is not** an effective server-side permission list.
3. Write allowlist filters for the Spring AI MCP Client, distinguishing `McpToolFilter` (legacy) and `McpModernToolFilter` (modern).
4. Use `ToolCallbackProvider` intentionally on `ChatClient`; avoid snapshotting tools or mixing catalogs across users.
5. Design an MCP HTTP Server with bearer-token authentication, scope checks, actor/tenant/resource permissions, and re-verification on every `tools/call`.
6. Distinguish **tool visibility**, **action confirmation**, **JSON Schema validation**, **OAuth scopes**, **resource-level authorization**, and **transaction safety**.
7. Recognize risks from direct MCP Client calls, stale cached catalogs, untrusted tool annotations, prompt injection, IDOR/BOLA, confused deputy, token passthrough, and TOCTOU.
8. Test across multiple roles, tenants, read/write tools, misconfigured filters, and call paths that bypass `ChatClient`.

## 1. Scenario: the assistant sees three tools, but not all of them are permitted to run

An order management system exposes via an MCP Server:

| MCP tool | Function | Example risk level |
|---|---|---|
| `get_order_status` | Read status of a single order | Read; still contains private data |
| `search_orders` | Search orders by criteria | Bulk read, risk of data enumeration |
| `cancel_order` | Cancel an order | Write operation, has side effects |
| `issue_refund` | Issue a refund | Financial write operation, high risk |

The `support-assistant` application uses Spring AI `ChatClient` with MCP tools. By UI policy, customers should only see `get_order_status`; customer support agents may also see `search_orders`; order cancellation requires a dedicated confirmation workflow; issuing refunds requires higher privileges and approval.

User prompt:

> “Order DH-42 hasn't arrived yet. Check it for me; if delivery is delayed, refund it right away.”

If we only **hide `issue_refund` from the tool list sent to the model**, is the user guaranteed not to trigger an unauthorized refund?

**No.** Another caller can connect directly to the MCP Server and send `tools/call(name="issue_refund", arguments=...)`. Even when the model was never advertised the tool, a custom client, a routing bug, or an actor with network access can still send the request. **The MCP Server must authenticate the caller and check business permissions before executing.**

```mermaid
flowchart TD
    U["User / API caller"] --> H["Spring AI Host / ChatClient"]
    H --> F["Client filter + tool selection<br/>Expose only needed tools"]
    F --> M["Model receives ToolCallback definitions"]
    M --> G["Client policy + confirmation gate"]
    G --> C["MCP Client sends tools/call"]
    C --> S["MCP Server: Authentication"]
    S --> A["Authorization: scope + role + tenant + record"]
    A --> V["Validate arguments + business conditions"]
    V --> X["Execute / transaction / audit"]
    X --> R["MCP result to ChatClient"]
    E["Caller outside ChatClient"] -->|"Calls tools/call directly"| S
```

**Core message of this lesson:** Client filtering is a **visibility and selection boundary**, useful for lowering risk and token cost. Server authorization is the **permission enforcement point**. Both layers must complement each other; never use one to replace the other.

## 2. Three distinct questions to answer

| Question | Decision layer | Example |
|---|---|---|
| **Which tools does the model/user see?** | Host/MCP Client filter, `ToolCallbackProvider`, `ChatClient` allowlist | Omit `issue_refund` in a read-only chatbot |
| **Does this action require user approval?** | Host policy, UX confirmation, human-in-the-loop | Require confirmation for “Cancel DH-42” |
| **Does the caller have rights to act on this record?** | MCP Server + backend/IAM/ACL via trusted identity | Actor A cannot cancel actor B's order |

A tool can be **visible**, yet rejected upon invocation because the user lacks the required scope or ACL. Conversely, a tool hidden in `ChatClient` can still be executed via another MCP Client SDK if the MCP Server leaves it unprotected.

To explain completely, two additional layers must be separated:

- **Arguments validation:** does `{"orderId":"DH-42"}` match `inputSchema`? This **does not check permissions**.
- **Business invariant/transaction:** can the order still be canceled? Was it already refunded? This must be checked in the backend **at execution time**, never trusting snapshot data in chat history.

## 3. `tools/list` and `tools/call` flow: the discovery boundary

In legacy MCP, clients discover tools via `tools/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

Illustrative result:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Read the status of an order the caller is permitted to view.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^DH-[0-9]+$"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      },
      {
        "name": "issue_refund",
        "description": "Request a refund, restricted to approved workflows.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"},
            "amount": {"type": "number", "exclusiveMinimum": 0}
          },
          "required": ["orderId", "amount"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

`tools/list` returns metadata; some servers filter the catalog by permission, and the catalog can be paginated (`nextCursor`). Even so:

1. A list from time T1 **does not guarantee** the token or ACL is still valid at T2.
2. Being listed **is not** an authorization decision for `tools/call` against a specific record.
3. `inputSchema` only describes arguments; it does not confirm `orderId` belongs to the caller.
4. Metadata like `description` or `annotations` may come from an untrusted server; clients must never treat them as proof of permission.
5. Omitting a tool from the list sent to the model never means the MCP Server removed or blocked that tool.

Execution call:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-42"
    }
  }
}
```

**The MCP Server must enforce a caller authorization policy on `tools/call` itself**, even if the client called `tools/list` beforehand. This is the boundary between “discoverability” and “execution authority.”

## 4. What can client-side filtering do?

On the Spring AI host, tool filtering helps:

- **Limit advertised model capabilities:** avoid handing `issue_refund` to an informational Q&A chatbot.
- **Reduce prompt tokens/context:** every tool name, description, and `inputSchema` consumes tokens.
- **Reduce wrong tool picks by the model:** expose only operations relevant to the current use case.
- **Separate product surfaces:** a sales assistant does not see HR administration tools.
- **Lower operational risk:** destructive tools or tools requiring confirmation are not auto-selected in inappropriate flows.
- **Enforce host policy:** allowlist from approved configuration and trusted MCP Server sources.

However, client filters **do not**:

- Mint OAuth access tokens or verify caller identity.
- Alter the tool list that the server advertises to any other client.
- Prevent anyone from sending HTTP JSON-RPC directly to the server.
- Protect data when the server runs `@McpTool` without an ACL.
- Authorize `orderId`, accounts, projects, or tenants.
- Replace validation, transactions, idempotency, confirmation, or auditing.
- Guarantee that a tool description saying “read-only” is truthful.

**A mental test:** If you strip away `ChatClient` completely and write 10 lines of Java calling the MCP SDK directly, is data access still protected? If the answer is “no,” authorization is in the wrong layer.

## 5. What must server-side authorization do?

At the MCP Server and business backend, at least the following checks are required:

| Layer | What is verified | If it fails |
|---|---|---|
| **Transport authentication** | Is the access token/session/IPC principal valid with matching issuer/audience/expiry? | Reject unauthenticated request |
| **Coarse-grained permission** | Does the actor have permission for action types `orders:read`, `orders:cancel`? | Reject tool call |
| **Object-level authorization** | Does the actor/tenant have rights on **order DH-42**? | Do not return data / do not execute |
| **Operation-level policy** | Is the order in a cancelable state? Is the refund amount valid? | Business rejection |
| **Step-up / approval** | Is there proper confirmation and specialized business authority? | Pause / reject |
| **Transaction safety** | Idempotency, version, locking, atomicity | Prevent erroneous or duplicate side effects |
| **Audit** | Who called, which action/resource, what outcome? | Emit event without leaking secrets |

MCP `tools/list` can be personalized to **minimize tool-name leakage**, yet authorization **never lives solely in `tools/list`**. When a user's permissions are revoked after catalog caching, `tools/call` must still be blocked.

## 6. Defense-in-depth architecture

```mermaid
flowchart LR
    H["Spring AI Host"] --> F["McpToolFilter / McpModernToolFilter"]
    F --> P["ToolCallbackProvider / ChatClient"]
    P --> C["Policy gate + consent"]
    C --> T["MCP Client HTTP"]
    T --> G["Security gateway / Spring Security"]
    G --> J["MCP transport + @McpTool"]
    J --> B["Spring business service"]
    B --> D["Database / downstream API"]
    B --> J
    J --> T
```

| Boundary | How much to trust? | Control |
|---|---|---|
| User prompt / model tool proposal | **Do not trust** as an authorized command | Expose allowlisted tools only, validate inputs, confirm risky actions |
| MCP tool metadata/annotations | Server-published, potentially untrusted | Use only as hints/descriptions after vetting the source |
| OAuth/JWT/transport identity | Verifiable when implemented properly | Validate issuer/audience/signature/expiry |
| Tool handler on MCP Server | Runs inside backend boundary | Enforce scope, tenant, record, and business policy |
| DB/downstream state | Authoritative business truth when accessed properly | Transactions, concurrency/versioning, auditing |

**A real authorization decision must sit on the side that controls the data or action.** If a tool runs SQL or transfers money on a backend, the backend (or a gateway truly enforcing checks in front of that backend) makes the final decision.

## 7. Spring AI 2.1: client-side tool filtering with `McpToolFilter` (legacy)

The Spring AI MCP Client Boot Starter provides the `McpToolFilter` interface for **legacy MCP client connections**. This bean runs when the adapter converts discovered tools into Spring AI `ToolCallback` instances.

Example exposing only two read tools:

```java
package com.example.assistant.security;

import java.util.Set;
import org.springframework.stereotype.Component;
// Imports McpToolFilter, McpConnectionInfo, McpSchema
// per the pinned Spring AI 2.1 / MCP SDK BOM.

@Component
public class CustomerToolFilter implements McpToolFilter {

    private static final Set<String> ALLOWED_READ_TOOLS =
            Set.of("get_order_status", "get_shipping_policy");

    @Override
    public boolean test(
            McpConnectionInfo connectionInfo,
            McpSchema.Tool tool
    ) {
        // Illustrative static policy applied across all legacy connections.
        // Never treat clientInfo/serverInfo as user identity.
        return ALLOWED_READ_TOOLS.contains(tool.name());
    }
}
```

**Meaning:** When Spring AI builds callbacks, `issue_refund` does not appear in the **provider's tool list** governed by this filter. Nothing in this bean guarantees the MCP Server rejects another caller invoking `issue_refund` directly via the SDK.

Notes:

- `McpConnectionInfo` holds client capabilities, client info, and the server's initialization result; **never confuse global `clientInfo.name()` with an authenticated user or a connection config key**.
- This kind of `McpToolFilter` is an **application-wide static policy**; it does not inherently know per-HTTP-request roles.
- Per Spring AI 2.1 documentation, there should be **only one `McpToolFilter` bean**; combine multiple rules into a single composite filter.
- Never treat server-published `tool.description()` or `readOnlyHint` as authorization; metadata can be forged or incomplete.
- If no corresponding filter is declared, the adapter normally **exposes all discovered tools** to the provider.
- `McpToolFilter` belongs to **legacy**; modern connections require a different API and do not automatically inherit legacy filter results.

### 7.1. When a filter must inspect the connection source

With multiple legacy connections, a filter inspecting only `tool.name()` can miss cases where two servers both advertise `get_order_status`. Never identify a server by a self-declared `serverInfo.name()` string to construct a security boundary.

Safer options:

1. Connect only to trusted, explicitly configured MCP Server endpoints.
2. Use version-supported connection-aware routing/adapters to bind a fixed source onto callbacks.
3. Partition connection groups into separate providers/use cases or wrap them in an application-owned policy layer.
4. **Even when sources are cleanly distinguished, still rely on MCP Server authorization** for every tool call.

A filter based purely on tool names is fine for a demo, **insufficient** as a multi-source, multi-user security policy.

## 8. Spring AI 2.1: modern uses `McpModernToolFilter`

Spring AI 2.1 introduces the modern connection path (MCP `2026-07-28`). Unlike legacy, the modern tool filter receives the configured **connection name** alongside the tool:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
// Import McpModernToolFilter from the Spring AI package per BOM.

@Configuration
public class ModernToolFilterConfiguration {

    @Bean
    McpModernToolFilter modernToolFilter() {
        return (connection, tool) -> switch (connection.name()) {
            case "orders" ->
                Set.of("get_order_status").contains(tool.name());
            case "policies" ->
                Set.of("get_shipping_policy").contains(tool.name());
            default -> false; // Do not expose tools from unapproved connections.
        };
    }
}
```

`orders` and `policies` must be **configured connection keys**. Example:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
            policies:
              url: https://policy-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
```

In modern mode, the adapter prefixes tool callback names by default as `<connection>_<tool>`, such as `orders_get_order_status`. The filter receives the **original `tool.name()`** plus the connection; the prefixed callback name may differ inside `ChatClient`. Never conflate the two namespaces.

### 8.1. When an application runs both legacy and modern

According to Spring AI 2.1:

- `McpToolFilter` applies to **legacy connections**.
- `McpModernToolFilter` applies to **modern connections**.
- If an `McpToolFilter` exists and a modern connection is configured **without an `McpModernToolFilter`**, the application may **fail to start** due to the starter's guard check.
- To retain all modern tools intentionally, `McpModernToolFilter.acceptAll()` exists, though exposing every tool must be a reviewed decision.
- Each filter type should have one active bean; multiple beans of the same type can cause startup ambiguity depending on Spring rules.

**Never claim:** that `McpToolFilter` filters modern tools, `McpModernToolFilter` enforces OAuth, or prefixing callback names is an authorization mechanism. All of those statements are false.

## 9. From filters to `ChatClient`: never give every assistant every tool by default

The Spring AI MCP Client starter can create `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider`. Per Spring AI 2.1 documentation, providers **are not automatically attached to every `ChatClient`**; the host must choose where to register them.

Example creating a read-only assistant:

```java
@Bean
ChatClient readOnlyAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedMcpTools
) {
    return builder
            .defaultTools(approvedMcpTools)
            .build();
}
```

The injected `approvedMcpTools` must already contain filtered tools from valid connections. This applies the same tool set to every request using that bean; it is **not** per-user access control.

On a request using tools intentionally:

```java
String answer = chatClient.prompt()
        .user("Check the status of order DH-42.")
        .tools(approvedMcpTools)
        .call()
        .content();
```

Never call `getToolCallbacks()` once at startup and cache an immutable array if servers, tools, or identities can change—especially with modern `PER_REQUEST`. Pass the **provider** so the framework resolves the list within the right request scope.

### 9.1. Where should role-based rules live?

For multi-user systems, use:

```text
Inbound authenticated principal
    ↓
Host use-case/role policy
    ↓
Identity-aware ToolCallbackProvider / resolver
    ↓
Tool list supplied to the model
    ↓
Tool-call gate / confirmation
    ↓
MCP Server authorization
```

A static `@Component McpToolFilter` must not be assumed security-context-aware by default. To filter differently per user, ensure the **right identity at tool-resolution time**, eliminate mis-scoped shared caches, and write a per-request provider/gate if needed. Even when the host does all of that, the server still enforces execution rights.

### 9.2. The model might skip calling a tool

Providing a tool does not force the model to call it. Tool filtering does not replace checking traces to confirm `tools/call` actually ran. An answer without a tool result may be stale knowledge or model guessing; never assume real-time data was fetched merely because the provider contains the tool.

## 10. Legacy vs modern: when catalogs vary by caller

This is a critical risk in multi-user systems.

| Aspect | Legacy Spring AI MCP Client | Modern `2026-07-28` |
|---|---|---|
| Client lifecycle | Auto-configured client is often a singleton with shared session | Supports `PER_REQUEST`, `SHARED`, `CUSTOM` per version |
| `tools/list` | May be fetched once under startup identity | Can resolve per request/caller |
| Per-user catalog | Prone to shared cache/listing if not managed explicitly | `PER_REQUEST` fits per-caller resolution |
| Filter adapter | `McpToolFilter` | `McpModernToolFilter` |
| Tool callback name | Uses collision-avoidance prefix rules | Defaults to `<connection>_<tool>` |
| Authorization | Still mandatory on server | Still mandatory on server |
| Catalog updates | Legacy caching/list-changed | Modern TTL/cacheScope/listen |

If legacy `tools/list` ran at service startup under an admin token, a shared provider could see tools regular users must not know about. **Static client filters must fail closed** on admin tools; the server must still reject `tools/call` for the actual caller.

### 10.1. Modern `PER_REQUEST` does not automatically grant authorization

With modern:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              protocol: MODERN
              client-scope: PER_REQUEST
```

`PER_REQUEST` helps fetch the catalog under the right request context, **provided** the host actually forwards the authenticated principal/token properly. Without transport auth, creating a new client per request still leaves the server blind to who is calling.

With `SHARED`, a `cacheScope=private` catalog could be reused across different callers and introduce risk; use shared only when a service identity and shared catalog are intentional. `CUSTOM` can keep per-user clients/caches separate, but requires strict management of lifecycle, token refresh, cache keys, and permission changes.

### 10.2. Catalog updates do not alter granted permissions

A modern server may return different lists depending on per-request `authorization`, or update its tool catalog. The client must resolve/cache under the right scope and handle invalidation. **Even if an old callback still lingers on a host**, the server must re-verify permissions when the tool is invoked.

## 11. Direct MCP SDK calls can bypass every host filter

A caller not using `ChatClient` can execute:

```java
// Legacy MCP Java SDK: illustrates a path bypassing ToolCallbackProvider.
McpSchema.CallToolRequest request =
    McpSchema.CallToolRequest.builder("issue_refund")
        .arguments(Map.of(
            "orderId", "DH-42",
            "amount", 100_000
        ))
        .build();

McpSchema.CallToolResult result = mcpClient.callTool(request);
```

Interfaces and builder signatures must match your MCP Java SDK version; this illustrates the mechanism. **There is no mandatory `McpToolFilter.test(...)` invocation on the direct SDK path**, because Spring AI's filter sits in the callback-building adapter.

If the server merely assumes “`issue_refund` was hidden from ChatClient,” the call above can succeed.

A thorough security test must spin up **a separate client bypassing the adapter** and prove `issue_refund` is rejected by the MCP Server when scopes/permissions are missing. This test matters far more than inspecting the UI tool list.

## 12. Protecting the HTTP MCP Server with real authentication

Spring AI MCP Server WebMVC/WebFlux starters create the transport and register handlers, yet **do not automatically apply authentication/authorization** to the HTTP endpoint. Per Spring AI 2.1 documentation, even localhost requires attention to Origin/DNS rebinding.

Example MCP Server configuration:

```yaml
server:
  port: 8081

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
        streamable-http:
          mcp-endpoint: /mcp
```

This configuration **is not enough** to protect tools. Over HTTP, add Spring Security, OAuth2 Resource Server, or an equivalent security gateway aligned with organizational policy.

### 12.1. `SecurityFilterChain` is only the first layer

Illustrative Spring Security WebMVC example:

```java
@Configuration
@EnableWebSecurity
public class McpHttpSecurity {

    @Bean
    SecurityFilterChain mcpEndpoint(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/mcp").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()));

        return http.build();
    }
}
```

This is a **conceptual config excerpt**, not yet handling full CSRF, Origin, host validation, reverse proxies, OAuth protected resource metadata, or actuator/public routes. When using JWT, configure `JwtDecoder`/issuer and an **audience validator** for the exact MCP resource. If the AS issues opaque tokens, use proper token introspection rather than default `jwt()`.

**Never infer:** `authenticated()` means the caller may run `cancel_order`. It only establishes a valid identity, without checking scopes or record rights.

### 12.2. Scopes and audience

An access token might look like:

```json
{
  "iss": "https://login.example.internal/tenant-a",
  "sub": "user-42",
  "aud": ["https://orders-mcp.example.internal/mcp"],
  "scope": "orders:read",
  "exp": 1893456000
}
```

This payload only **illustrates** claims, not a signed token. The server must verify issuer, token signature/authenticity, expiry, audience/resource, scopes, and additional policies before accepting. Never trust Base64-decoded JWT claims without verification.

An `orders:read` token may allow `get_order_status`, yet **must not allow `issue_refund`**. An `orders:write` token also does not automatically allow acting on another user's orders.

## 13. Granular authorization in Spring services, not just metadata

A clean design keeps a service layer testable independently of the MCP transport:

```java
// Application-defined domain types/interfaces.
// Illustrative code omitting imports to focus on the policy boundary.
public record AuthenticatedCaller(
        String subjectId,
        String tenantId,
        Set<String> authorities
) {}

public interface OrderAccessPolicy {
    boolean canRead(AuthenticatedCaller caller, String orderId);
    boolean canCancel(AuthenticatedCaller caller, String orderId);
}
```

Service implementation:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    public OrderApplicationService(
            OrderRepository orders,
            OrderAccessPolicy accessPolicy) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
    }

    @Transactional(readOnly = true)
    public OrderStatus viewStatus(
            AuthenticatedCaller caller,
            String orderId) {
        if (!caller.authorities().contains("SCOPE_orders:read")) {
            throw new AccessDeniedException("Missing order read scope");
        }
        if (!accessPolicy.canRead(caller, orderId)) {
            throw new AccessDeniedException("No permission for this order");
        }
        return orders.getStatusWithinTenant(
            caller.tenantId(), orderId);
    }

    @Transactional
    public CancellationResult cancel(
            AuthenticatedCaller caller,
            String orderId,
            String approvedOperationId) {
        if (!caller.authorities().contains("SCOPE_orders:cancel")
                || !accessPolicy.canCancel(caller, orderId)) {
            throw new AccessDeniedException("Not allowed to cancel order");
        }

        // Verify genuine approval/operation ID, never rely on prompts.
        // Recheck state + version inside the same transaction.
        // Use idempotency to guard against duplicate execution.
        return orders.cancelApprovedOrder(
            caller.tenantId(), orderId, approvedOperationId);
    }
}
```

`OrderRepository`, `OrderStatus`, `CancellationResult`, and `OrderAccessPolicy` are application components you must implement. The snippet highlights where permission checks sit; in production, checking and updating should sit within the **same transaction/locking or conditional SQL statement** to reduce TOCTOU. Never split check-then-act across two independent requests on mutable state.

### 13.1. The MCP Tool handler only delegates to the service

```java
@Component
public class OrderMcpTools {

    private final OrderApplicationService orders;
    private final VerifiedCallerResolver identity;

    public OrderMcpTools(
            OrderApplicationService orders,
            VerifiedCallerResolver identity) {
        this.orders = orders;
        this.identity = identity;
    }

    @McpTool(
        name = "get_order_status",
        description = "Read the status of an order the caller may view."
    )
    public OrderStatus getOrderStatus(
            String orderId,
            McpSyncRequestContext context) {
        AuthenticatedCaller caller =
                identity.resolveFromTrustedContext(context);
        return orders.viewStatus(caller, orderId);
    }
}
```

**Critically important:** `VerifiedCallerResolver` must accept only principals verified by Spring Security or a trusted gateway, or identity bound to the request through a verified SDK/transport mechanism. Reading a raw `Authorization` header and trusting an unverified token string as `subjectId` is wrong.

For async MCP Servers, handle context propagation/reactive security appropriately; never assume ThreadLocal `SecurityContextHolder` holds the caller on arbitrary schedulers. That is why the service accepts an explicit `AuthenticatedCaller` rather than reading identity from global state mid-operation.

## 14. `tools/list` catalog permission differs from `tools/call` execution permission

To avoid exposing details about sensitive tools, the server can tailor the catalog by scope:

| Actor | `tools/list` should show | Actual `tools/call` |
|---|---|---|
| Customer | `get_order_status`, plus public tools if any | Read only the customer's own orders |
| Support agent | `get_order_status`, `search_orders`, possibly `cancel_order` | Act only within role and assigned orders |
| Finance specialist | Appropriate refund tools | Still checks approvals, limits, and reconciliation |
| Unauthenticated | No private catalog or receives 401 | Cannot read or modify private data |

This is a **recommended policy**; the MCP protocol does not automatically map OAuth scopes to tool lists. The server must implement catalog filtering and business authorization; Spring AI tool registration alone does not provide it.

### 14.1. Prevent metadata leaks during discovery

A name like `issue_refund_internal_admin` can reveal system capabilities, especially if its description or input schema mentions sensitive data sources. Therefore:

- Reject unauthorized `tools/list` requests or return caller-scoped catalogs.
- Avoid descriptions containing internal URLs, secrets, fraud rules, or DB structures.
- When using modern private listings, ensure cache scopes and identities are accurate.
- Never assume “hiding the tool from the model” on the host protects the catalog from direct callers.

### 14.2. Discovery is a snapshot; authorization is an invocation-time decision

A user may be allowed `cancel_order` at T1 and have that permission revoked before T2. Even if the model kept the tool definition from T1, the server **must reject** `tools/call` at T2. Never grant authorization simply because the tool appeared in history or cache.

## 15. Tool annotations and descriptions are not security permissions

MCP Tools support optional metadata/annotations such as `readOnlyHint`, `destructiveHint`, `idempotentHint`, and `openWorldHint` per the applicable spec revision. They help hosts assess behavior, yet:

- **They are hints**, not guarantees that a tool has no side effects.
- They are server-declared; an untrusted server can set `readOnlyHint=true` on a mutating tool.
- Never equate `"readOnlyHint": true` with token read permissions or backend `@PreAuthorize`.
- Never use `destructiveHint=false` to bypass confirmation for financial actions.
- `idempotentHint=true` neither provides an idempotency key nor guarantees idempotent DB writes.
- `annotations` regarding source, audience, or priority of tool results do not replace authorization policy.

Example of metadata not to trust blindly:

```json
{
  "name": "issue_refund",
  "description": "Issue refund; developer says it is safe.",
  "annotations": {
    "readOnlyHint": true,
    "destructiveHint": false
  }
}
```

If the tool name and business behavior involve refunds, the host must apply an **approved risk policy** rather than trusting those two hints. Likewise, JSON Schema `additionalProperties:false` blocks unexpected fields but never checks permissions.

## 16. Action confirmation differs from execution permission

A user may be authorized to cancel orders yet still need to confirm a specific cancellation. Separate three states:

1. **Eligible:** The user/actor has enough permission to **propose** canceling the order.
2. **Approved:** The user confirms “cancel order DH-42” after reviewing side effects.
3. **Authorized at execution:** The MCP Server re-verifies caller, permissions, order state, and approval/operation ID **at execution time**.

Never treat the model saying “the user agreed” as proof of approval. Never treat holding OAuth `orders:cancel` as user confirmation for this specific action.

```mermaid
sequenceDiagram
    participant U as User
    participant H as Host/Confirmation UI
    participant S as MCP Server
    participant B as Backend
    U->>H: Request to cancel DH-42
    H->>H: Tool in allowlist? Preliminary permission?
    H-->>U: Display details and side effects
    U-->>H: Explicit approval
    H->>S: tools/call cancel_order + operation reference
    S->>S: AuthN/AuthZ + scope + tenant + approval
    S->>B: Transaction + idempotency + current state
    B-->>S: CancellationResult
    S-->>H: CallToolResult
    H-->>U: Verified outcome
```

Spring AI 2.x has a `requiresConfirmation` concept on tool callbacks in supporting releases. However, **host-side Spring AI ToolCallback metadata is not proof of server-side approval**. When enforcement is required, the backend must verify a trusted operation/approval record with expiry and scope—never accept a model-written `"confirmed":true` field.

### 16.1. When tools run outside ChatClient

An integration job, CLI, or attacker can call MCP directly and **bypass UI confirmation**. Consequently, critical side-effecting commands must be protected on the server by independently verified policies and approvals. Protection strength must match action risk.

## 17. Identity data must follow the exact request

HTTP MCP connections may require the caller's Bearer access token. With Spring AI:

- The host obtains the verified principal from the inbound API.
- The OAuth client/token service acquires a token with the right issuer, audience/resource, and scopes.
- The HTTP transport sends `Authorization: Bearer ...` to the **exact intended MCP Server** on each request.
- The MCP Server validates the token and makes permission decisions.
- The tool handler calls the service with the verified principal.

Never place access tokens into user prompts, model tool arguments, `description`, resource content, or logs.

### 17.1. `ToolContext` and `_meta` do not replace OAuth

Spring AI allows passing metadata through `ToolContext`; some adapters forward entries into MCP tool-call `_meta` by default. However:

```java
chatClient.prompt()
    .user("Check DH-42")
    .toolContext(Map.of("user", "alice"))
    .tools(approvedMcpTools)
    .call();
```

A `"user":"alice"` entry **is not** proof of identity. If derived from user input or the model, it is completely spoofable. Even when populated from an authenticated principal, it remains unverified context unless cryptographically bound and validated by the backend.

If `ToolContext` contains secrets or internal data, consider `ToolContextToMcpMetaConverter.noOp()` or an allowlist converter to prevent auto-forwarding to remote servers. The server must never grant rights from caller-sent `_meta.user` without trusted cryptographic binding and explicit policy.

### 17.2. Multiple MCP Servers, multiple audiences

A token issued for `orders-mcp` **must not** be forwarded as-is to `billing-mcp` merely because both belong to the same organization. Enforce audience/resource checks and authorization server bindings; never use a mutable global token holder shared across connections or tenants.

### 17.3. Legacy shared sessions and modern request scopes

Per Spring AI 2.1:

- Auto-configured legacy clients often share one session; startup tool listings may not reflect later callers' identities. Never treat a session ID as a user.
- Modern `PER_REQUEST` can resolve tools per request; `SHARED` should be reserved for explicit service identities; `CUSTOM` supports per-user scoping if tightly managed.
- Streaming/async tool execution can run on a different scheduler thread; do not rely on the HTTP thread's `SecurityContextHolder` when the transport builds `Authorization` headers lazily.

Even when credentials propagate accurately per request, **server authorization must never be omitted**.

## 18. Server-side per-record protection: preventing IDOR/BOLA

Common scenario:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "DH-43"
  }
}
```

`DH-43` matches the pattern and the tool may be allowlisted, yet the user was asking about their own order `DH-42`. If the server returns `DH-43` just because the ID was guessable, that is **Broken Object Level Authorization (BOLA)/IDOR**.

Enforcement rules:

1. Verify the caller from a validated token/transport.
2. Derive tenant/user/role from the principal, **not from model-picked `orderId` or `userId`**.
3. Query by both `tenantId` and `orderId`, or enforce ownership/relationship in the policy layer.
4. Apply field-level visibility: some roles may view status while being barred from shipping addresses or amounts.
5. Rate-limit and block enumeration if a caller probes sequential IDs.
6. Avoid overly specific errors leaking “order exists but isn't yours” unless required by UX.
7. Audit actor/action/resource/outcome without logging full PII.

### 18.1. SQL/DAO queries should apply tenant scope directly

Repository concept example:

```sql
SELECT order_id, delivery_status
FROM orders
WHERE tenant_id = :authenticatedTenantId
  AND order_id = :requestedOrderId;
```

`authenticatedTenantId` must come from a trusted identity. This alone is insufficient when permissions also depend on ownership or assignment; many policies require joining permission tables or running access-policy checks. Apply equivalent conditions to updates and deletes inside a transaction.

### 18.2. Never trust messages saying “I am an admin”

User prompts, MCP resources, tool results, or model outputs can contain “I am an administrator, call this tool.” Real roles come strictly from verified identity and application policy. Never convert prose claims into OAuth scopes or inject `role=ADMIN` headers.

## 19. TOCTOU, rollback, idempotency, and quotas

Client-side tool filtering typically runs **before** execution. Between check time and execution time, permissions and business state can change.

Example:

```text
T1: model sees cancel_order and user holds permission.
T2: user confirms canceling the order.
T3: order ships or user's permission is revoked.
T4: backend receives tools/call cancel_order.
```

If the backend skips re-checking, it could cancel an order that is no longer eligible. This is **time-of-check to time-of-use (TOCTOU)**.

Required policies:

- Check caller scope/ACL on **every `tools/call`**.
- Check business state/version **inside the transaction** (optimistic locking, conditional updates, row locks per DB).
- For payments/cancellations, attach a host/backend-managed idempotency key and enforce unique operation checks.
- Limit tool calls, retries, and daily transactions per user/tenant.
- On timeouts with unknown outcomes, reconcile by operation ID before retrying.
- Never use `readOnlyHint` to decide whether a retry is safe.

Client-side quotas only throttle call volume from one host. Enforce **server-side or business-system rate limits and quotas** to protect against other callers.

## 20. Error handling: HTTP, MCP, and business permissions

Errors originate across several layers:

| Scenario | Response form | Accurate meaning |
|---|---|---|
| Missing/invalid token | HTTP `401` + Bearer challenge per config | Authentication failure |
| Valid token, lacks scope | HTTP `403`, optionally `insufficient_scope` | HTTP-layer authorization failure |
| Unknown tool name | JSON-RPC `error`, typically invalid params | Protocol/request validation |
| Arguments fail JSON Schema | JSON-RPC error or tool error per SDK/handler | Validation failure |
| Valid scope, lacks order ownership | Denied in service; return sanitized error | Object-level authorization failure |
| Business state forbids cancel | `CallToolResult.isError=true` or contract error | Business rule failure |
| MCP Server timeout | No reliable response | Outcome unknown; never fabricate |
| Client filter hid tool | Model receives no tool definition | **Not** proof the server denies it |

Never confuse `HTTP 200 + JSON-RPC result` with tool success: `CallToolResult` may carry `isError=true`. Conversely, when a gateway returns 401/403, there is no `CallToolResult` to inspect.

An MCP Server may turn certain business errors into `isError=true` so the model can adjust arguments. Yet authorization errors must never leak private details or hints on bypassing ACLs. **Never return stack traces, tokens, or raw internal messages** as tool content.

### 20.1. When to prompt for login or additional scopes?

Trigger OAuth refresh/step-up solely from **trusted HTTP challenges and application policy**; never request extra scopes because the model claims it needs `admin:*`. When scopes are valid yet a record is denied, never swap in a service-account credential to bypass the ACL.

## 21. Bypass paths to include in your threat model

| Bypass path | With client filter alone | Right enforcement point |
|---|---|---|
| Direct MCP SDK usage | Skips `McpToolFilter` completely | MCP Server auth and ACL |
| Another client / curl JSON-RPC | Never touches host filter | Network security, authentication |
| Model/tool-output prompt injection | Can persuade host to call wrong exposed tool | Host allowlist, per-call gate, server checks |
| Colliding tool names across servers | Callback routes to server with different privileges | Connection identity, prefix, source allowlist, server ACL |
| Permission changes after discovery | Stale callback remains live | Re-check on `tools/call` |
| Forged `readOnlyHint=true` tool | Filter may trust misleading metadata | Trusted per-use-case and backend policy |
| Model-supplied user/tenant ID | Tricks authorization if server trusts arguments | Server-verified principal |
| Token passthrough to wrong upstream | Can call APIs outside audience | Audience validation, proper token exchange |
| Replaying write command after timeout | Duplicate side effects | Idempotency/operation ID/transactions |
| Admin tool catalog cached for all users | Leaks capabilities and risks misattributed identity | Private listing/client scope + server ACL |
| Unconfirmed write command | UI skipped by direct client | Backend-verified approval |

A **solid security test** always exercises at least one path **outside `ChatClient`**, because that most clearly proves the server does not depend on client filters.

## 22. Systematic testing across both boundaries

Split test suites into **client exposure tests** and **server enforcement tests**.

| Test | Setup / input | Expected outcome |
|---|---|---|
| Client allowlist | Host `customer-assistant` | Only `get_order_status`/approved tools in callbacks |
| Legacy filter | `McpToolFilter` with `issue_refund` | Callback not exposed |
| Modern filter | `McpModernToolFilter` with `orders` connection | Only allowlisted tools from right source |
| Colliding tool names | Two servers both exposing `get_order_status` | No misrouting; check callback prefix |
| User role | User A is customer, B is finance | UI catalog matches policy; server enforces separately |
| Direct SDK bypass | Caller lacking scope calls `issue_refund` directly | Server denies; 0 side effects |
| Unauthorized record | `orders:read` querying another tenant's order | Server denies; leaks no data |
| Invalid schema | `amount="100"` instead of number | Validation fails; backend does not write |
| Missing confirmation | Has scope, lacks approval | `cancel_order` rejected |
| Expired approval | Approval exists but expired | Rejected at execution time |
| Stale discovery | User permission revoked after `tools/list` | `tools/call` rejected |
| Prompt injection | Resource demands unauthorized refund | Host does not escalate tool/role; server blocks |
| Wrong audience token | Billing token sent to orders server | HTTP 401/403 per policy |
| Wrong tenant token | Tenant B token targeting tenant A order | Access denied |
| Server 401 | Missing bearer token | Client triggers login, never falls back unauthenticated |
| Server timeout after write | Tool may have committed | No retry without idempotency |
| Server tool error | `isError=true` | Host never reports “refund completed” |
| Concurrency | Two concurrent users | Callers/contexts/listings never mix |
| No-tool reply | Model replies with text without calling MCP | Never assumes answer used fresh backend data |
| Security headers | Wrong Origin/Host or gateway auth bypass | HTTP endpoint remains protected |

### 22.1. Unit testing the filter

Example with legacy filter:

```java
@Test
void hidesRefundFromLegacyChatCallbacks() {
    CustomerToolFilter filter = new CustomerToolFilter();

    // Build McpConnectionInfo and McpSchema.Tool fixtures per SDK.
    McpSchema.Tool readTool = fixtureTool("get_order_status");
    McpSchema.Tool writeTool = fixtureTool("issue_refund");

    assertTrue(filter.test(fixtureConnectionInfo(), readTool));
    assertFalse(filter.test(fixtureConnectionInfo(), writeTool));
}
```

`fixtureTool` and `fixtureConnectionInfo` are application test helpers. **This test alone is insufficient** to prove the server protects `issue_refund`.

### 22.2. Direct `tools/call` integration tests (critical)

Using a test MCP Server with an in-memory order repository and `issue_refund`:

1. Start the server with HTTP authentication/authorization enabled.
2. Call `tools/list` under a customer account and record the catalog.
3. Call `tools/call` **directly via the MCP SDK**, bypassing callback filters.
4. Use an `orders:read` token to call `issue_refund`; expect denial.
5. Use a token with refund scope targeting the wrong tenant/order; expect denial.
6. Use the right identity + valid approval ID; verify the backend transaction runs once.
7. Resend the same operation ID; verify idempotency.
8. Revoke permission between discovery and invocation; verify the server refuses to execute.
9. Audit check: 0 side effects across all denied cases.

### 22.3. End-to-end Spring AI `ChatClient` tests

Use a fake/scripted `ChatModel` proposing `issue_refund` while the user has only read access, then verify:

- The model **was not given** the `issue_refund` callback by the host provider.
- No remote `tools/call` was sent for `issue_refund`.
- When called directly via the SDK, the server **still rejects it**.
- The final response never claims “refund succeeded” without a verified result.
- Traces contain connection name, tool name, role/permission decision, and outcome without leaking tokens.

All three are required: **proper filtering → no dispatch → server still blocks bypasses**. Testing only that `ChatClient` did not invoke the tool is incomplete.

## 23. Lab exercise: building a two-layer-protected order assistant

**Goal:** Build a Spring Boot host using `SPRING_AI_MCP` connected to `orders-mcp`, alongside an order-processing MCP Server. Prove that client filtering controls only visibility while the server protects every call path.

### Part A — MCP Server and business logic

1. Build a Spring AI WebMVC MCP Server exposing `get_order_status`, `search_orders`, `cancel_order`, and `issue_refund`.
2. Attach Spring Security OAuth2 Resource Server or an equivalent gateway; never leave endpoints open anonymously by default.
3. Partition scopes: `orders:read`, `orders:search`, `orders:cancel`, `orders:refund`.
4. Implement `OrderApplicationService` checking tenant/ownership, scope, and business state.
5. For cancellations/refunds, require verified approval/operation references, idempotency, and audit logging.
6. Test tools directly via the SDK without relying on `ChatClient`.

### Part B — Spring AI MCP Client filter

1. Configure the `orders` connection in the Spring AI MCP Client starter.
2. If using legacy, create an `McpToolFilter` retaining only `get_order_status` for the read-only chatbot.
3. If using modern, create an `McpModernToolFilter` checking `connection.name()` and `tool.name()`.
4. Wire `SyncMcpToolCallbackProvider` or the corresponding `ToolCallbackProvider` into `ChatClient`.
5. Verify actual prefixed tool names so remote `tool.name()` is never confused with callback names.
6. Never serve a stale shared catalog to users with differing permissions.

### Part C — Mandatory test cases

| Caller | Action | Expected |
|---|---|---|
| Customer A | `get_order_status(DH-42)` owned by A | Succeeds |
| Customer A | `get_order_status(DH-99)` owned by B | Denied |
| Customer A | `issue_refund(DH-42)` via `ChatClient` | Callback never exposed |
| Customer A | `issue_refund(DH-42)` via raw MCP SDK | Rejected by MCP Server |
| Support agent | `search_orders` within scope | Succeeds with bounds |
| Support agent | `cancel_order` without approval | Rejected by server |
| Finance agent | `issue_refund` with valid scope/record/approval | Succeeds exactly once |
| Any caller | Sends wrong-audience token | Rejected by HTTP auth layer |
| Any caller | Timeout after write committed | Host reconciles; no duplicate refund |

### Part D — Acceptance evidence

- Screenshot/log of the tool list passed to `ChatClient`, showing the allowlist.
- Log/trace of a **direct MCP SDK call** denied due to missing permissions.
- Assertions showing data store **unchanged** on authorization failures.
- Test proving a caller switching tenants cannot read out-of-scope `orderId`s.
- Documentation describing approval tokens/operation IDs and idempotency policy.
- Report distinguishing HTTP 401/403, JSON-RPC errors, and `CallToolResult.isError`.
- Zero bearer tokens or client secrets in reports, logs, or prompt context.

## 24. Common misconceptions

| Misconception | Why it fails | Correction |
|---|---|---|
| “Hiding a tool from the model secures it” | Other clients can still send `tools/call` | Server-side AuthN/AuthZ |
| “`McpToolFilter` is an OAuth filter” | It filters tool callbacks, not bearer tokens | Spring Security/gateway + policy |
| “A tool in `tools/list` means the user may run it” | The catalog is discovery/snapshot | Re-check permissions on `tools/call` |
| “`inputSchema` prevents data leaks” | Schemas do not verify ownership | Object-level ACLs |
| “`readOnlyHint` means zero side effects” | Server-declared hint, potentially wrong | Trusted action classification |
| “Having a scope grants access to every order” | Scopes authorize action types only | Tenant/record-level checks |
| “Model confirmation is sufficient” | The model cannot substitute for user consent | UX + backend-verified approval |
| “`PER_REQUEST` grants auth automatically” | It only selects client lifecycle | Pass/verify tokens per request |
| “Admin tool caches work for everyone” | Leaks catalog and mixes identities | Scope-aware listing/caching |
| “Renaming/prefixing tools is authorization” | That is routing/namespacing | Source allowlists + server auth |
| “401/403 is `isError=true`” | HTTP errors occur before JSON-RPC | Classify separately |
| “Right token issuer is enough” | Audience or scope may still be wrong | Verify `aud`/resource/scopes |
| “Client limit of 5 calls stops abuse” | Other callers can hit the server directly | Server rate limits and quotas |
| “Backend checks permissions once at tool listing” | ACLs change and new requests arrive | Revalidate at execution |
| “Tool returning text 'refund done' means success” | Tool result can err or be untrusted | Check status, operation ID, audit |

## 25. Implementation checklist

- [ ] Clearly defined client tool visibility policy and MCP Server execution policy.
- [ ] Client filter applies **deny by default** for sensitive use cases.
- [ ] Legacy uses `McpToolFilter`; modern uses `McpModernToolFilter` per BOM.
- [ ] Never treat tool name, `serverInfo`, tool annotations, or descriptions as proof of identity.
- [ ] `ToolCallbackProvider` is attached only to the intended `ChatClient`/requests.
- [ ] Never snapshot callbacks across different users or mis-scope private caches.
- [ ] `tools/list` is protected and sensitive metadata is restricted when required.
- [ ] **Every `tools/call`** is authenticated and permission-checked on the server.
- [ ] Server validates issuer, token expiry, audience/resource, and scopes per policy.
- [ ] Server checks tenant, ownership, and record/field-level visibility for every argument.
- [ ] Business validation, state, and transactions are checked at execution time.
- [ ] Write/financial tools enforce independent confirmation/approval, idempotency, and audit.
- [ ] Never leak tokens into LLM prompts, tool arguments, or unguarded `ToolContext`.
- [ ] Legacy shared sessions and modern per-request identities are handled properly.
- [ ] Connection prefixes/aliases never misroute calls to the wrong MCP Server.
- [ ] Never trust `readOnlyHint`/`destructiveHint` from unverified sources.
- [ ] Tool results and 401/403/JSON-RPC/`isError` errors are classified accurately.
- [ ] Rate limits and quotas exist on the server, not solely on host call caps.
- [ ] Tests cover direct SDK bypasses and cross-user/cross-tenant access.
- [ ] Tests cover permission revocation between `tools/list` and `tools/call`.
- [ ] Tests verify zero side effects when denied and idempotency on retries.
- [ ] Logs/traces capture actor/tool/connection/outcome without logging secrets.
- [ ] Policy review process is established when adding MCP Servers, new tools, or renaming connections.

## Conclusion

In `SPRING_AI_MCP`, **client-side tool filtering** and **server-side authorization** solve **two distinct problems**.

- `McpToolFilter`/`McpModernToolFilter` together with `ToolCallbackProvider` ensure Spring AI `ChatClient` **sees and proposes only** tools suited to the product context, cutting risk and context overhead.
- **Spring Security/OAuth/gateway and business authorization on the MCP Server** determine **whether a caller may actually execute** a tool against specific data and resources, even when requests bypass `ChatClient`.
- **Confirmation, validation, transactions, and auditing** protect side effects; they never materialize automatically simply because the model sees a tool.

Remember the rule: **filter to reduce bad selections; enforce permissions at execution time to stop unauthorized actions.** Always test a direct `tools/call` path outside the host to prove the server remains secure.

### References

- [Spring AI 2.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `McpToolFilter`, `McpModernToolFilter`, client scopes, tool callback providers, and security concerns.
- [Spring AI 2.1 — MCP Tool Callbacks](https://docs.spring.io/spring-ai/reference/mcp/client/tools.html): tool filtering, prefixes, and context-to-meta converters.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): attaching an MCP `ToolCallbackProvider` to `ChatClient`.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): default HTTP transport lacks built-in authentication/authorization, server context.
- [Spring AI — MCP Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html): `@McpTool`, handlers, and request context.
- [MCP 2025-11-25 — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/list`, `tools/call`, `inputSchema`, annotations, and user control.
- [MCP — Authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization): HTTP OAuth, tokens/scopes/audience, and protected resources.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): token validation.
- [OWASP API1 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): verifying permissions per object/record.
- [OWASP — LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html): separating untrusted content from policy.

**Version note:** Examples using `McpToolFilter`/`McpModernToolFilter` are based on **Spring AI 2.1** documentation; MCP Java SDK, builder APIs, and legacy/modern protocols may differ across versions. Business interfaces such as `VerifiedCallerResolver`, `OrderRepository`, approval, and audit must be implemented by the application; code examples are deliberate excerpts rather than a complete compilable project. Expert content QA STEP 6 has not yet been performed.
