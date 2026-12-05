# Combining Local Tools and MCP Tools Without Name Collisions

## Lesson Objectives

In the **Integrating MCP Tools with Spring AI ChatClient** chapter of the **SPRING_AI_MCP** module, we address a very common scenario: a Spring Boot application has **local tools** written with `@Tool` while also connecting to one or more **MCP Servers** for remote tools. If two tools are published under the same name, the AI model and dispatch layer can select or invoke the wrong tool.

After this lesson, you will be able to:

- Distinguish **local tools**, **MCP tools**, and **`ToolCallback`** instances provided to Spring AI `ChatClient`.
- Describe how an MCP Client discovers `tools/list` and converts permitted tools into callbacks for the Host application.
- Identify **name collisions** between local and remote tools, across multiple MCP Servers, or across duplicate callback registrations.
- Design **naming conventions**, duplicate checks, approved tool allowlists, and explicit conflict-resolution policies.
- Wire callbacks into `ChatClient` **once, from a verified list**, without assuming Spring bean names or MCP Server names automatically create namespaces.
- Explain how to use **reverse-mapped aliases** when server tool names cannot be changed, without breaking JSON Schema or call routing.
- Test tool selection, schema mismatches, catalog changes, disconnects, authorization, and repeated side effects of write tools.

**Context:** Spring AI supports using **MCP Servers and MCP Clients** to access tools, resources, and prompts under the Model Context Protocol contract. `ChatClient` is the Host layer communicating with the model; the MCP Client connects to servers over STDIO, Streamable HTTP, or another compatible transport. In this lesson, we focus on **the tool catalog passed to the model and how those tools are routed**, rather than repeating separate lessons on resources, prompts, or transport management.

> **Compatibility note:** Spring AI examples use common concepts such as `@Tool`, `@ToolParam`, `ToolCallback`, `ToolCallbackProvider`, `MethodToolCallbackProvider`, and `ChatClient.Builder`. Starter names, bean names, MCP providers, `defaultToolCallbacks`/`toolCallbacks` overloads, and callback-renaming APIs can change across releases. Verify against the exact Spring AI/MCP SDK version you use. Custom collision-detection code uses illustrative interfaces in this lesson, while MCP provider integration snippets mark where to connect to your real environment.

## 1. Why Can Two Tools from Different Sources Share the Same Name?

Suppose a sales support application has:

- **Local tool:** `get_order_status`, reading order status from an internal cache for staff assistance.
- **MCP tool from server `orders-mcp`:** `get_order_status`, reading authoritative order status from the order-processing system.
- **MCP tool from server `shipping-mcp`:** `get_order_status`, reading shipment delivery status by order ID.

All three may return text results and share a similar input schema, yet **their data sources, freshness, access rights, and status meanings differ**. When all three are passed to a single `ChatClient` call still named `get_order_status`, several problems arise:

1. **The model cannot tell them apart:** which tool is cache, which is the authoritative order system, and which is shipping?
2. **Model tool-calling API:** some providers require unique tool/function names per request; duplicate names may be rejected outright.
3. **Registry/dispatcher:** if an implementation keys callbacks by name, one callback may overwrite another, fail registration, or get picked inconsistently.
4. **Authorization:** same name, broader data scope on one source, risking unintended calls to a higher-privilege tool.
5. **Error observability:** logs showing only `get_order_status` cannot tell which tool failed.

**Do not rely on implicit framework behavior** such as “the last registered tool wins.” If your framework already checks for duplicates, leverage that check; the application should still **verify uniqueness itself before sending the catalog to the model**.

### High-Level Architecture

```mermaid
flowchart LR
    L["Local @Tool<br/>Java method"] --> LP["MethodToolCallbackProvider"]
    M1["MCP Server orders"] --> C1["MCP Client / callbacks"]
    M2["MCP Server shipping"] --> C2["MCP Client / callbacks"]
    LP --> G["Tool composition:<br/>check name + origin + permissions"]
    C1 --> G
    C2 --> G
    G --> A["Unique callback list<br/>per session/user"]
    A --> CC["Spring AI ChatClient"]
    CC <--> LLM["AI Model"]
    CC --> E["Tool execution<br/>bound to the right callback"]
```

Key point: **the tool name seen by the model is an identifier within the callback set supplied to that request**. An MCP Server name or connection name is only source metadata; it **does not automatically guarantee** prefixed tool names.

## 2. Four Kinds of Names to Distinguish in Spring AI Integration

Name collisions often happen when different identifier levels are confused.

| Name level | Example | Where is it used? | Does it prevent tool collisions automatically? |
| --- | --- | --- | --- |
| **Spring bean name** | `ordersToolProvider` | Dependency injection in the Spring context. | No; differently named beans can still expose tools with identical names. |
| **MCP connection name** | `orders-prod` | MCP Client configuration to select a server. | No; clients can receive identical tool names from multiple servers. |
| **MCP tool name** | `get_order_status` | `tools/list` and `tools/call` on one MCP Server. | Should be unique within that server's catalog; does not create a global Host namespace. |
| **Callback name sent to model** | `orders_get_order_status` | Tool-calling schema provided to `ChatClient`. | Must be unique within the **active** catalog of the request. |

For example, two MCP Servers both publish:

```json
{
  "name": "get_order_status",
  "description": "Look up order status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" }
    },
    "required": ["orderId"]
  }
}
```

Even though the two servers use different hosts, ports, and credentials, `name` is the exact same string. If the Host turns both into callbacks for a single request, it needs a collision-avoidance strategy.

**A useful design invariant:**

```text
For every ChatClient request:
  count(activeToolCallbacks) == count(unique(advertisedToolNames))
```

Check this invariant before building the model request, rather than discovering collisions only when a tool is invoked.

## 3. Flow from Local Tools and MCP Tools to ChatClient

### 3.1. Local Tool

In Spring AI, a Java method annotated with `@Tool` can be exposed as a callback. Example of a tool that only formats an order reference:

```java
package com.example.assistant.tools;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class LocalOrderTools {

    @Tool(
        name = "local_format_order_ref",
        description = "Normalize how an order ID is displayed; does not read status"
    )
    public String formatOrderRef(
            @ToolParam(description = "Order code, for example ORD-1001")
            String orderId) {

        if (orderId == null
                || !orderId.matches("ORD-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        return "Order " + orderId;
    }
}
```

This tool reads no sensitive data and is named **`local_format_order_ref`**. The `local_` prefix tells readers its origin and distinguishes it from reading order status on an MCP Server. However, **a prefix is only a naming convention**, not security or authentication.

Registering the local callback with `MethodToolCallbackProvider`:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;

ToolCallbackProvider localProvider =
        MethodToolCallbackProvider.builder()
                .toolObjects(localOrderTools)
                .build();
```

`localOrderTools` is the `LocalOrderTools` bean injected by Spring or constructed by the application. Calling `getToolCallbacks()` on the provider yields callbacks carrying metadata such as name, description, and input schema for the annotated tools.

### 3.2. Tool from an MCP Server

The MCP Client connects to an authorized server, completes `initialize`, and fetches the catalog via `tools/list`. The server may publish:

```json
{
  "name": "orders_get_order_status",
  "description": "Read authoritative order status by order ID",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Order ID formatted as ORD-1001"
      }
    },
    "required": ["orderId"]
  }
}
```

On the Host, Spring AI MCP Client integration can expose corresponding **`ToolCallback`** instances through a provider/adapter. When `ChatClient` invokes this callback, the adapter sends `tools/call` to the matching MCP Server.

Example wire request between MCP Client and server:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "orders_get_order_status",
    "arguments": { "orderId": "ORD-1001" }
  }
}
```

This is the **protocol between Host and MCP Server**. The AI model does not send JSON-RPC directly to the server; it proposes calls based on the tool list supplied by `ChatClient`, and the Host/tool callback forwards them.

### 3.3. Final Callback Set

The system should assemble a set such as:

```text
local_format_order_ref       -> Java LocalOrderTools.formatOrderRef
orders_get_order_status      -> MCP server orders-prod
shipping_get_delivery_state  -> MCP server shipping-prod
```

Names are chosen to be unique and meaningful. When you need to rename a tool published by an external server, use an **adapter/alias that renames consistently**, not just a string edit before sending metadata to the LLM.

## 4. Naming Policy to Prevent Collisions by Design

**The best option is avoiding collisions at the source** whenever you control both the local tool and MCP Server code.

Recommended convention:

```text
<source>_<business_domain>_<action>

local_order_format_ref
orders_order_lookup_status
shipping_delivery_lookup_state
inventory_stock_lookup_quantity
billing_invoice_read_summary
```

This is an **application convention**, not a mandatory naming rule in the MCP protocol. When integrating with a specific model provider, check character, length, and declaration constraints accepted by that provider.

Prefer:

- **Stable** names: never embed session IDs, tenant IDs, dynamic hostnames, or server build versions per call.
- Domain clarity: `orders_order_lookup_status` and `shipping_delivery_lookup_state` communicate two distinct meanings.
- Conservative characters such as lowercase ASCII letters, digits, and underscores for broad provider compatibility.
- Avoiding generic names like `search`, `read`, or `get` when multiple servers provide similar operations.
- Testing `@Tool(name=...)`, MCP tool definitions, and aliases via the exact **metadata exposed to the model**.
- Descriptions that state **data source, purpose, freshness, and permission limits**, rather than merely repeating the name.

### Collision Scenarios and Mitigations

| Scenario | Do not do | Do instead |
| --- | --- | --- |
| Local and remote both define `get_order_status`. | Pass both into `ChatClient` expecting the later one to overwrite. | Rename local to `local_cached_order_status` and remote to `orders_order_lookup_status` if you control the server. |
| Two MCP Servers both define `search`. | Rename beans/providers and assume the model sees different names. | Use domain-specific tool names like `catalog_search_products` and `policy_search_documents`. |
| External MCP Server will not rename its tool. | Change metadata shown to the model while sending a non-existent alias in `tools/call`. | Use an alias adapter that maps back to the original callback/remote tool, or enable only one source per request. |
| Server adds a new tool colliding with a local tool. | Let deployments alter catalogs silently. | Run collision checks after refresh; block the catalog or apply an explicit source-selection policy. |
| A local tool belongs to only one screen. | Put it into app-wide `defaultToolCallbacks`. | Attach it only to permitted requests/flows; avoid widening the tool surface. |

Never treat a prefix as an authorization mechanism. A name like `admin_delete_customer` can still just be a string advertised by an untrusted source. Permissions must be tied to **verified origins, Host policies, and Server-side validation**.

## 5. Checking for Duplicate Names Before Passing Callbacks to ChatClient

Instead of concatenating two callback arrays blindly, use a **composition layer** that inspects every advertised name. The Java sample below demonstrates a **fail-closed** policy: if a name collides or violates the app's convention, **refuse to build the catalog**.

```java
package com.example.assistant.tools;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.ai.tool.ToolCallback;

public final class ToolCatalogGuard {

    private ToolCatalogGuard() {}

    public static ToolCallback[] combine(
            Collection<ToolCallback> local,
            Collection<ToolCallback> remote) {

        Map<String, String> owners = new LinkedHashMap<>();
        List<ToolCallback> approved = new ArrayList<>();

        register("local", local, owners, approved);
        register("mcp", remote, owners, approved);

        return approved.toArray(new ToolCallback[0]);
    }

    private static void register(
            String source,
            Collection<ToolCallback> callbacks,
            Map<String, String> owners,
            List<ToolCallback> output) {

        if (callbacks == null) {
            throw new IllegalArgumentException(
                    "Missing callback collection from " + source);
        }

        for (ToolCallback callback : callbacks) {
            if (callback == null || callback.getToolDefinition() == null) {
                throw new IllegalStateException(
                        "Callback missing tool definition from " + source);
            }

            String name = callback.getToolDefinition().name();

            // Application-specific convention, not a universal MCP rule.
            if (name == null || !name.matches("[a-z][a-z0-9_]{2,63}")) {
                throw new IllegalStateException(
                        "Tool name violates naming convention: " + name);
            }

            // Conservative check for case-only differences.
            String canonicalName = name.toLowerCase(Locale.ROOT);
            String previousOwner = owners.putIfAbsent(
                    canonicalName, source);

            if (previousOwner != null) {
                throw new IllegalStateException(
                        "Duplicate tool name: " + name
                        + " between " + previousOwner
                        + " and " + source);
            }

            output.add(callback);
        }
    }
}
```

### Strengths of This Guard

1. **Reads the actual advertised name** from `callback.getToolDefinition().name()`, not class, method, or bean names.
2. **Checks within each source and across sources**: two callbacks in the remote set alone can also collide even when local has none.
3. Uses `Map.putIfAbsent` to identify which source registered the name first.
4. Applies conservative lowercase canonicalization to avoid case-only variants that confuse models or providers.
5. **Never silently overwrites** a callback or picks the “first” tool arbitrarily.
6. Returns a single `ToolCallback[]` to pass into `ChatClient`.

The snippet above uses a single `"mcp"` label for brevity. When running multiple MCP Servers, record granular origins like `mcp:orders-prod` and `mcp:shipping-prod` so error messages do not just say “between mcp and mcp.” Likewise, keep source lists and tool names in controlled operational logs rather than exposing internal details to end users.

### Overly Strict Naming Rules Can Also Break Valid Tools

The regex `[a-z][a-z0-9_]{2,63}` is an **illustrative application policy**, not an MCP specification rule. It may reject valid names published by external servers (such as names with `-` or short names). Decide on your **internal naming standard and alias strategy** rather than silently mutating names.

When you do not control original MCP tool names, you can:
- restrict which tools are enabled via an allowlist;
- assign proper aliases through an adapter;
- allow characters accepted by your model provider while still enforcing strict collision and canonicalization checks.

### Never Resolve Collisions by Silently Overwriting Callbacks

The snippet below easily hides a conflict:

```java
Map<String, ToolCallback> callbacks = new LinkedHashMap<>();

for (ToolCallback cb : allCallbacks) {
    callbacks.put(cb.getToolDefinition().name(), cb);
}
```

If two callbacks share a name, `put` **overwrites** the earlier callback without raising an error. The winner can change depending on bean-scan order or server initialization order. For tool catalogs with differing access levels, that behavior is unsuitable for reliable operation.

## 6. Combining Local and MCP Callbacks in Spring AI

A clean, controllable approach is to **convert both sources to `ToolCallback`, validate/authorize them, and register only the final catalog on `ChatClient`**.

### Composition Example

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;

// localOrderTools is an existing Spring bean.
// remoteProvider is a VERIFIED adapter/provider of MCP tools
// obtained via the version-appropriate Spring AI MCP Client.
ToolCallbackProvider localProvider =
        MethodToolCallbackProvider.builder()
                .toolObjects(localOrderTools)
                .build();

List<ToolCallback> local =
        Arrays.asList(localProvider.getToolCallbacks());

List<ToolCallback> remote =
        Arrays.asList(remoteProvider.getToolCallbacks());

ToolCallback[] approvedCallbacks =
        ToolCatalogGuard.combine(local, remote);

ChatClient chatClient = chatClientBuilder
        .defaultToolCallbacks(approvedCallbacks)
        .build();
```

This is a **Host wiring snippet**, not a complete Java file with `main`. `localOrderTools`, `remoteProvider`, and `chatClientBuilder` must come from dependency injection or application configuration.

**Important note on MCP sources:** `remoteProvider` must represent **approved MCP connections**, not a provider that accidentally re-includes local callbacks or every MCP Server in the organization. Actual bean/provider names and how the Spring AI MCP Client exposes callbacks vary by starter/release; verify the injected bean and `getToolCallbacks()` output in your real runtime.

**Why call `defaultToolCallbacks` once?** Overloads mixing `defaultTools`, `defaultToolCallbacks`, or request-level settings vary across versions, and adding local tools once via `defaultTools` and again via a provider easily creates duplicates. Converting everything into a single `ToolCallback[]` and passing it once makes **the final tool set explicit**.

### Client-Wide Defaults vs. Per-Request Callbacks?

Two strategies fit different permission scopes:

**Client with a fixed catalog and uniform permissions:** `ChatClient.Builder.defaultToolCallbacks(approvedCallbacks)` works well when every request using that `ChatClient` is authorized for the exact same list.

**Multi-role or multi-tenant applications:** avoid registering all remote callbacks as global defaults across every conversation. Build an allowed list **per request/session** after authenticating identity and applying source/action policies, then use the per-request tool-callback API supported by your Spring AI version.

Concept:

```java
// REQUEST-LEVEL INTEGRATION PATTERN.
// Verify the exact toolCallbacks(...) signature in your Spring AI version.
ToolCallback[] allowedForCaller =
        toolPolicy.selectForCaller(caller, availableCallbacks);

String answer = chatClient.prompt()
        .user(userQuestion)
        .toolCallbacks(allowedForCaller)
        .call()
        .content();
```

`toolPolicy`, `caller`, `availableCallbacks`, and `userQuestion` belong to your Host application, not variables auto-created by Spring AI. Policy must **check source, resource, action, and permissions**, not merely callback names.

If the builder already defines default callbacks and a request adds more callbacks, verify whether your version appends or overrides. The easiest-to-audit design for multi-privilege apps is **not registering sensitive tools as defaults**, instead passing filtered lists per request and checking uniqueness across the entire active set.

## 7. How to Rename/Alias an MCP Tool Without Misrouting Calls

Sometimes you **cannot modify the MCP Server** because it is a partner service or shared server. It publishes `lookup_status`, while a local tool uses the same name.

Three options in order of preference:

1. **Enable only one of them** for a given request if the two tools are alternatives; simple and easy to test.
2. **Rename the local tool** that you control—for example, `local_lookup_cached_status`—to avoid colliding with remote.
3. **Create a reverse-mapped alias adapter** when both are genuinely needed in the same request.

### Aliasing Is Not Just Editing a String in a JSON List

Suppose the remote server publishes `lookup_status`, and the Host wants the model to see `orders_lookup_status`. Both directions must stay aligned:

```text
Model sees:
  orders_lookup_status

Host alias callback:
  orders_lookup_status → source orders-prod / real callback

MCP Client sends to orders-prod:
  tools/call, params.name = lookup_status

MCP Server executes:
  handler lookup_status
```

If the Host only rewrites `name` in metadata while dispatching under the edited name directly to the server, `tools/call(name="orders_lookup_status")` can fail because **the server never published that name**.

```mermaid
sequenceDiagram
    participant L as LLM
    participant H as Host / ChatClient
    participant A as Alias callback
    participant C as MCP Client
    participant S as MCP Server orders-prod
    L->>H: Tool call orders_lookup_status
    H->>A: Callback orders_lookup_status
    A->>A: Resolve fixed binding → orders-prod:lookup_status
    A->>C: Invoke original callback/handler with arguments
    C->>S: tools/call name=lookup_status
    S-->>C: CallToolResult
    C-->>A: Original tool result
    A-->>H: Result under alias
    H-->>L: Tool response
```

An alias adapter must preserve consistently:

- **Alias name** exposed in `ToolDefinition` to the model.
- **Description** and **input schema** compatible with the original tool; never relax constraints or drop required fields.
- **Delegate callback** pointing to the exact origin and original remote tool.
- **Metadata** for results, timeouts, side-effect hints, or confirmation gates if supported by the framework.
- **Stable mapping** between alias and target throughout the request lifecycle.
- **Observability** recording alias, server/source, and original name (without logging sensitive values).

Conceptual logic:

```text
alias = "orders_lookup_status"
source = "orders-prod"
remoteName = "lookup_status"

on call(alias, arguments, trustedContext):
    assert caller may use source + remoteName
    validate arguments against remote tool schema
    forward to original MCP callback bound to (source, remoteName)
    return original result without claiming a different outcome
```

This is **pseudocode**, not a built-in Java API. If your Spring AI version offers an official prefix/alias mechanism for MCP callbacks, use it after verifying it preserves the right binding. Otherwise, implement a custom `ToolCallback` wrapper against your release's actual interface that **delegates to the original callback**—never arbitrarily rewrite JSON-RPC names on the wire.

### Avoid Unstable Prefixes

Do not generate aliases like `orders_20261128_lookup_status` per deployment or `tenant123_lookup_status` per user without a clear business reason. Constantly shifting names breaks catalog caching, tests, and behavioral monitoring, and increases errors when older clients call prior names.

Treat an alias as a **public Host contract**, not a quick collision hack.

## 8. When Can Name Collisions Occur in the Application Lifecycle?

Not only at startup. An MCP Server may update its tool catalog, a client may reconnect, or the application may add a connection.

| Lifecycle point | Risk | Mitigation |
| --- | --- | --- |
| At startup | Local + remote share a name. | Fail closed, log source/alias, build `ChatClient` only when catalog is valid. |
| After MCP Client initializes | Server exposes a tool not visible during bean config. | Check **actual callbacks after connection**, not only YAML config. |
| Adding another MCP Server | A new tool matches an active tool name. | Re-run collision guard and origin policy. |
| Server emits catalog change | Tools added, removed, or schema changed. | Refresh callbacks via version-supported notification flow and re-verify the full set. |
| Reconnect after HTTP/STDIO loss | New catalog and session state differ from before. | Treat old callbacks as potentially stale; re-initialize and re-check permissions before exposing. |
| New MCP Server version deployed | Name unchanged, description/schema changed. | Run contract diff, schema, and semantic tests; do not check duplicates alone. |
| Different tenant per request | Same-named tool routes to a different source. | Preserve per-request binding, enforce policy by principal, avoid sharing wrong-scoped callbacks. |
| Using `defaultTools` alongside `defaultToolCallbacks` | Local tool registered twice. | Consolidate into one explicit callback list and inspect the final result. |

### Dynamic Catalogs Require Consistent Snapshots

The model receives a tool catalog at the **start** of a turn and invokes tools afterward. If the backend swaps aliases or schemas in between, the Host may misroute the call.

Sound strategy:

1. Take a **tool catalog snapshot** when constructing the request.
2. Keep alias names, sources, schemas, and handler delegates immutable for the duration of that invocation.
3. When a remote server updates its catalog, create a **new snapshot** for subsequent requests rather than mutating mappings mid-call.
4. If the called tool no longer exists or permission was revoked, return a controlled error; never fall back automatically to another tool with the same name.
5. Tag observability logs with catalog version/fingerprint for debugging.

Do not assume every MCP Java SDK or Spring AI release provides snapshots and transactions for dynamic catalogs automatically. That belongs to the Host orchestration layer when integrating multiple sources.

## 9. Unique Names Are Not Enough: Route by Origin and Permissions

A subtle security flaw happens when a catalog has **unique names**, yet the Host assumes renaming/aliasing provides access control.

Example:

- `local_format_order_ref` does not access a database.
- `orders_order_lookup_status` reads authoritative customer order data.
- `billing_refund_order` can trigger a refund transaction.

All three names are unique. Yet if the Host supplies all three callbacks to every user, the flaw remains: **an unauthorized user can ask the model to invoke the refund tool**.

### Two-Layer Authorization

**Host layer:** decides which tools appear in the model request and may be dispatched from the user's session. Policy should evaluate at least server origin, original name, alias, read/write effect, role/tenant, and action context.

**Server/tool layer:** verifies real caller identity and permissions on each resource or operation at execution time. The Server must never treat the called tool name or prompt text as proof of authorization.

```mermaid
flowchart TD
    USER["Authenticated caller"] --> HOST["Host policy<br/>selects approved callbacks"]
    HOST --> CHECK{"Unique names<br/>and valid bindings?"}
    CHECK -->|No| REJECT["Block catalog/request"]
    CHECK -->|Yes| MODEL["ChatClient exposes tools to LLM"]
    MODEL --> PICK["Model proposes tool call"]
    PICK --> ACCESS{"Does Host still permit this call?"}
    ACCESS -->|No| REJECT
    ACCESS -->|Yes| CALLBACK["Origin-bound callback"]
    CALLBACK --> SERVER["MCP Server / local service"]
    SERVER --> AUTH{"Check permissions and inputs<br/>at service"}
    AUTH -->|No| DENY["Controlled denial"]
    AUTH -->|Yes| RESULT["Execute, return result"]
```

### Policy Keyed by Origin Identity

Define permissions using structured descriptors such as:

```text
sourceId = orders-prod
remoteToolName = get_order_status
publicAlias = orders_order_lookup_status
operation = read
requiredPermission = order:read
```

**Never trust `publicAlias` alone**, because aliases can change or another server might publish the same string. Authorization and auditing must rely on **verified origins** and Host-managed tool bindings.

HTTP MCP Servers should enforce authentication and TLS appropriate to the deployment; for STDIO, evaluate process privileges and credentials. **The Model Context Protocol does not automatically make a tool call authorized.**

## 10. Common Errors and Root-Cause Diagnosis

| Symptom | Common cause | Diagnosis and fix |
| --- | --- | --- |
| “Duplicate tool/function name” error when calling the model. | Two callbacks share the same `ToolDefinition.name()`. | Print name + origin catalog before the model call and run the collision guard. |
| A tool runs, but output comes from the wrong source. | Callback overwritten in a map or alias points to wrong delegate. | Check `alias → source/remote tool` binding and remove overwriting `Map.put` calls. |
| Renamed a Spring bean, yet collision persists. | Bean name is not the advertised tool name. | Inspect `getToolDefinition().name()` and `tools/list`. |
| Model calls an alias, but MCP Server reports “unknown tool.” | Host forwarded the alias as the remote tool name. | Delegate to the original callback or reverse-map the name properly. |
| Two tools have distinct names, yet the model keeps picking the wrong one. | Names/descriptions are too similar or lack context. | Name by business meaning; clarify source and when to use in descriptions. |
| Local tool does not appear. | Missing `MethodToolCallbackProvider` or dropped by builder config. | Inspect final callbacks, not just annotations. |
| Remote tool does not appear. | MCP Client not initialized, server exposes no tools, or provider not injected. | Check `initialize`, `tools/list`, provider callbacks, connection/auth. |
| Remote tool works directly, but `ChatClient` ignores it. | Host excluded callback or model chose to answer directly. | Test MCP Client separately from model; inspect tool-calling setup. |
| Old tool called after reconnect. | Stale callback/catalog. | Refresh catalog and re-check aliases/permissions before use. |
| Unauthorized tool executes despite valid name. | Host over-exposed callbacks or service lacks authorization. | Filter per request and enforce permissions at execution time. |
| Write tool runs twice. | Retry after timeout or model looping. | Enforce idempotency, confirmation, tool-loop limits, and state checks. |
| JSON Schema mismatches arguments. | Alias wrapper mutated metadata inconsistently or remote updated version. | Compare `tools/list` schema with exposed callback and test execution. |
| Model reports tool error even though HTTP returned 200/202. | HTTP transport accepted request, business/JSON-RPC failed. | Inspect `CallToolResult`, `isError`, and correlation IDs. |

**Effective troubleshooting order:** first inspect `MCP tools/list` and actual callbacks; next inspect the final list passed to `ChatClient`; then verify the model-proposed tool dispatches to **the right origin**; finally check schemas, permissions, data, and business behavior.

Never fix misrouting by writing “pick the first tool” in the prompt. Callback ordering is not a safe routing contract.

## 11. Testing Strategy for Local + Remote Tools

You need at least three test levels: **local Java logic**, **actual MCP paths**, and **composition/`ChatClient`**. Unit testing `@Tool` alone does not prove MCP callbacks are fetched and invoked properly. Calling the MCP Server directly alone does not prove the `ChatClient` catalog is collision-free.

### 11.1. Unit Tests for Local Tools

Examples for `LocalOrderTools.formatOrderRef`:

- `ORD-1001` → `Order ORD-1001`.
- Empty string → validation error.
- Code not starting with `ORD-` → rejected.
- Extremely long string → prevented from causing excessive processing.

### 11.2. Contract Tests for MCP Tools

For server `orders-prod`:

1. Connect and complete `initialize`.
2. Call `tools/list`; verify `name`, `description`, and `inputSchema`.
3. Call `tools/call` with valid and invalid arguments.
4. Test identity/permissions, timeouts, and business errors.
5. Simulate the server adding or changing a tool to verify how the client catalog refreshes.

### 11.3. `ChatClient` Composition Tests

| Case | Input tool set | Expected result |
| --- | --- | --- |
| Distinct names | `local_format_order_ref` + `orders_order_lookup_status` | Accepted; both callbacks present in final set. |
| Local–remote collision | Two callbacks both named `get_order_status` | Catalog **rejected** before model request. |
| Collision across two remote servers | Two `search` tools from orders and shipping | **Rejected**, or only one source allowed by explicit policy. |
| Collision within local provider | Two methods declaring same `@Tool(name=...)` | Detected, never silently overwritten. |
| Case difference | `Get_Order_Status` and `get_order_status` | Rejected under canonicalization policy to avoid ambiguity. |
| Non-conforming name | `read-all` when guard allows only `[a-z0-9_]` | Rejected or handled via properly bound alias, never silently mutated. |
| Bean renamed | `ordersProvider` → `erpProvider` while tool keeps same name | Must not be considered collision-free. |
| Valid alias | `orders_lookup_status` → remote `lookup_status` | Model calls alias; callback delegates to original MCP name. |
| Broken alias | Model calls alias, but `tools/call` sends alias unknown to server | Test must fail, catching broken mapping. |
| Provider loaded twice | Same callback registered via both `defaultTools` and provider | Duplicate detected in final catalog. |
| Unauthorized tenant | Uniquely named sensitive tool | Callback withheld, or server denies per permissions. |
| Tool removed after reconnect | Old catalog still holds callback | No blind dispatch; refresh or return clear error. |
| Model proposes non-existent name | Tool absent from request snapshot | Never map to a “similar” tool; return safe error. |
| Write tool | Timeout followed by retry | Verify idempotency/confirmation policy; prevent arbitrary duplicate execution. |

### Integration Pseudotest

```text
Given: local provider exposes local_format_order_ref
And:   MCP Client connects to orders-prod, receives orders_order_lookup_status
And:   Host approves both tools for a request

When:  Host builds tool catalog
Then:  advertised names are unique
And:   each callback keeps binding to the right origin

When:  user requests "Format code ORD-1001"
Then:  Host can supply local_format_order_ref
And:   need not expose order-status read callbacks if irrelevant

When:  authorized user asks "Status of ORD-1001?"
Then:  model can propose orders_order_lookup_status
And:   callback routes to MCP Server orders-prod
And:   server checks order read permissions

When:  server shipping-prod also publishes orders_order_lookup_status
Then:  catalog composition reports collision before model request

When:  remote tool is renamed/removed after reconnect
Then:  Host does not silently reuse stale mappings
```

**Note on testing LLMs:** a model may not choose a tool on every run. Therefore, deterministic tests for collisions and routing should **invoke callbacks/adapters in a controlled harness**, while prompt-to-tool tests evaluate tool-selection quality with a model. Never use model tool-call rate alone as proof that the registry is correct.

## 12. Observability, Auditing, and Multi-Source Operations

With multiple origins, logs need enough detail for root-cause analysis without exposing secrets.

A tool execution record might include:

```json
{
  "requestTraceId": "trace-5c2",
  "toolAlias": "orders_order_lookup_status",
  "sourceId": "orders-prod",
  "sourceToolName": "get_order_status",
  "catalogVersion": "catalog-14",
  "outcome": "success",
  "durationMs": 82
}
```

This payload is **illustrative**, not JSON mandated by MCP. Never log raw `arguments` containing sensitive data, tokens, session keys, or full tool results. Use correlation IDs, business categories, error classes, and redacted fields instead.

Include operational checks for:

- **Collision count:** collisions caught at startup or refresh.
- **Catalog freshness:** timestamp when MCP catalogs were last verified.
- **Unavailable source:** which origin failed to connect, initialize, or timed out.
- **Alias mapping failure:** times the model called an alias with no bound callback.
- **Tool call rate and latency** broken down by alias/origin, never lumped together across different servers sharing an original name.
- **Permission denials:** rejections enforced by Host/Server policy.
- **Duplicate side effects:** retries/tool loops risking repeated writes.

If a critical MCP Server is unreachable, decide explicitly whether to **fail closed or degrade gracefully**. Never silently fall back to a same-named local tool if the local tool reads stale cache or carries different semantics: users would receive untrustworthy answers without warning.

## 13. Backward Compatibility When Renaming Tools

Renaming a tool is not only about avoiding collisions. Older clients, test fixtures, or prompt workflows referencing the old tool name can break.

| Change | Risk | Safe migration path |
| --- | --- | --- |
| Rename local `get_order_status` to `local_cached_order_status`. | Old prompts/tests may invoke the prior name. | Update catalog and tests; consider a compatibility adapter during transition. |
| Rename tool on the MCP Server. | Older MCP Clients call a non-existent name. | Keep a server-side alias if supported, or publish the new tool with a deprecation schedule. |
| Prefix all remote tools on the Host. | Other Hosts still use raw MCP names; display behavior diverges. | Document mappings explicitly and keep client/server bindings stable. |
| Remove a colliding tool from the request catalog. | Tasks relying on that source may lose functionality. | Apply task-specific policies and communicate missing capability clearly. |
| Keep name but alter input schema. | Model/Host sends legacy argument shapes. | Diff contracts and test `tools/call` against legacy payloads. |
| Keep name but switch data source. | Same JSON shape, different semantics or freshness. | Rename or update description; re-evaluate permissions and data. |

A tool with **an identical name and JSON Schema** can still carry different business semantics. Therefore, govern **origin identity, permissions, and semantics**, rather than treating duplicate-name checks as full compatibility.

## 14. Hands-On Exercise

Build a Spring AI `ChatClient` Host integrating three sources:

- Local tool `search_documents`: searches cached guide documents inside the application.
- MCP Server `knowledge-prod` publishing `search_documents`: searches official policy documents.
- MCP Server `catalog-prod` publishing `lookup_product`: looks up product details.

**Tasks:**

1. Identify the colliding name and explain three failure modes when passing all three callbacks into one `ChatClient` request.
2. Propose origin/semantic-clear names: e.g., `local_search_cached_documents`, `knowledge_search_policy_documents`, and `catalog_lookup_product`. State which permissions each source must check.
3. Implement the local Java tool with `@Tool` and convert it into callbacks via `MethodToolCallbackProvider`.
4. Fetch approved callbacks from MCP Clients, invoke `ToolCatalogGuard.combine(...)`, and prove the final set has unique names.
5. Assuming `search_documents` cannot be renamed on the MCP Server, design an alias wrapper so the model sees `knowledge_search_policy_documents` while the MCP Client still sends `tools/call(name="search_documents")` to `knowledge-prod`.
6. Write one test catching duplicate names before the model request and one test verifying the alias routes to the right origin.
7. Suppose a staff member lacks permission to read internal policy documents: explain how to filter callbacks on the Host and how the MCP Server continues enforcing permissions at execution.
8. Simulate the MCP Server adding a colliding tool after reconnect; propose how to refresh the catalog and handle in-flight requests.
9. Explain why a failure in the policy-search tool must never cause the Host to silently fall back to local cache while answering as though data were authoritative.

**Passing criteria:** local tools and MCP tools enter `ChatClient` in a **collision-free** catalog, every alias preserves accurate binding to its origin and remote name, authorization never relies on tool names alone, and tests prove routing from model/Host to the proper handler.

## Takeaway

**Spring AI `ChatClient` can combine local `@Tool` methods with MCP tools from one or more MCP Servers, provided callback names are unique across the tools supplied to each request.** Spring bean names and MCP connection names **do not create namespaces automatically**. Read names from **`ToolCallback.getToolDefinition().name()`**, enforce origin/domain naming conventions, check for duplicates and fail closed before handing callbacks to `ChatClient`. When aliases are required, maintain **reverse mappings to the exact original callback/remote tool** and preserve schemas. Finally, **unique names do not replace authorization**: the Host decides which tools a session receives, while tools/servers enforce permissions and validation at execution time.
