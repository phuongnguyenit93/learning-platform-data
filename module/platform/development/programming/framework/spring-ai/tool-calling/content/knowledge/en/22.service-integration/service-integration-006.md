# Prefixing Tool Names and Handling Collisions Between Local and Remote Tools

When integrating Spring AI with business services, an application commonly has two groups of tools: **local tools** created from `@Tool` methods, `FunctionToolCallback`, or `MethodToolCallback`, and **remote tools** discovered from MCP (Model Context Protocol) servers. Both are wrapped as `ToolCallback` instances for the model to choose from. Consequently, the tool name is part of a shared contract: one name must identify **one** specific action within a request's tool set.

If the application has `@Tool(name = "search")` for internal order lookup while the CRM MCP server also exposes `search`, the model only sees the name `search`. When two callbacks carry the same name, picking the wrong callback can query the wrong service, violate data scope, or trigger unintended side effects. Renaming only after a bug happens is not enough; you need a stable namespace convention, pre-call collision checks, and exposure limited strictly to authorized tools.

The goal of this article is to establish a naming convention and verification mechanism for Spring AI tool calling when combining local tools with remote MCP tools, including differences across Spring AI 1.x, 2.0.x, and 2.1.x.

## Why Must Tool Names Be Unique?

Each `ToolCallback` provides a `ToolDefinition` consisting of `name`, `description`, and `inputSchema`. The model receives those definitions and emits a tool call containing a name and JSON arguments. `ToolCallingManager` uses the name to locate the matching callback and ask the application to execute it.

```mermaid
sequenceDiagram
    participant App as Spring AI App
    participant Local as Local @Tool
    participant MCP as Remote MCP server
    participant Model as ChatModel
    participant Manager as ToolCallingManager

    App->>Local: Get local ToolCallbacks
    App->>MCP: List tools from MCP
    MCP-->>App: Tool definitions
    App->>App: Apply prefix + validate merged names
    App->>Model: Send name/schema list
    Model-->>Manager: Tool call by name
    Manager->>Local: If name belongs to local
    Manager->>MCP: If name belongs to remote
    Note over Manager,MCP: Only one target is selected per name
```

A tool name is not a Java class name, Spring bean name, or MCP server URL. It is the identifier the model uses to invoke a capability. At registration time, Spring AI cannot infer from `ToolCallback` names alone that CRM's `search` differs from the application's `search` if both are published under the same name.

Examples of ambiguous names:

| Source | Original name | Actual function | Risk |
| --- | --- | --- | --- |
| Local Spring bean | `search` | Find orders in the current tenant | Collides with CRM tool name. |
| CRM MCP server | `search` | Search customers | Model may invoke the wrong source. |
| Docs MCP server | `search` | Search internal articles | Multiple MCP servers also collide with each other. |
| Local Spring bean | `refund` | Draft a refund request | Can be mistaken for the real remote refund tool. |
| Payments MCP server | `refund` | Execute a refund transaction | Sensitive side effect if the wrong callback is picked. |

The solution is namespaced naming that expresses **source and capability**, such as `local_orders_search`, `mcp_crm_customer_search`, `mcp_docs_search`, and `mcp_payments_refund`.

## Actual Name Collision Behavior in Spring AI

Spring AI checks for duplicate names in several places, with differing scopes. Verify these before picking a strategy:

| Location | Scope checked | On collision |
| --- | --- | --- |
| `DefaultMcpToolNamePrefixGenerator` (legacy MCP) | Tools discovered across MCP connections | Renames duplicates on the MCP side using a counter prefix, e.g. `alt_1_search`. |
| `.tools(...)`, `.defaultTools(...)` via `ChatClient` | Merged callback list for the request, including local and MCP | Detects duplicates and throws `IllegalStateException` instead of silently choosing one. |
| `ChatModel.call()`/`.stream()` with manually built `ToolCallingChatOptions` | Lacks `ChatClient`'s automatic merged-list check | On duplicate names, the earlier callback may be chosen silently. |
| `ToolCallingChatOptions.validateToolCallbacks(...)` | Callback list supplied by the application | Throws `IllegalStateException` if duplicate names exist. |
| MCP server publishing tools | List within each individual server | Server-side uniqueness does not replace checks on the MCP client. |

Key takeaway: **the default MCP prefix generator is unaware of local `@Tool` methods**. It only resolves conflicts within the MCP tool set. Therefore, a local `search` can still collide with the first MCP `search` even when the default generator is active.

Never rely on callback ordering to break ties. Ordering can shift when providers discover additional tools, when servers update catalogs, or when registration code changes. Any duplicate-producing configuration must be caught and halted with a clear error message.

## Recommended Namespace Convention

For applications with multiple tool sources, define names using a stable pattern:

```text
local_<domain>_<action>
mcp_<serverAlias>_<domain>_<action>
```

Examples:

| Tool | Name exposed to model | Meaning |
| --- | --- | --- |
| Local order lookup | `local_orders_find` | Calls internal order service. |
| Local workflow trigger | `local_orders_start_workflow` | Creates a business request for worker processing. |
| CRM MCP customer search | `mcp_crm_customer_search` | Calls tool on CRM server. |
| CRM MCP profile fetch | `mcp_crm_customer_get` | Fetches profile from CRM. |
| Inventory MCP stock check | `mcp_inventory_stock_check` | Checks stock from external service. |
| Payments MCP refund | `mcp_payments_refund` | Sensitive action on the payment system. |

Operational rules:

1. Keep names concise, meaningful, and stable. Use ASCII letters, digits, and underscores whenever possible.
2. Separate `local` and `mcp`; for MCP, include an application-defined and managed server alias.
3. Use specific action names like `customer_search` or `orders_cancel_request`; avoid overly generic names like `execute`, `get`, and `search`.
4. Never embed user IDs, tenant IDs, access tokens, dynamic endpoints, or request IDs in tool names; handle those in the authentication/context layer.
5. Ensure normalized names stay within model/provider length limits. MCP prefix generators document a 64-character limit; never truncate arbitrarily in a way that makes two long names identical.
6. Only include a version suffix when the capability contract genuinely changes, e.g. `mcp_crm_customer_search_v2`; minor deployment bumps do not require renaming tools.
7. Maintain a registry mapping names to owning sources. When a tool is renamed, update tests, prompts, and persisted workflows referencing the old name.

**A name is an execution identifier**, so renaming a tool actively used in agent workflows is a breaking contract change. If historical transcripts or workflows contain an old name, provide controlled aliases or a migration rather than letting an old name unexpectedly point to a different callback.

## Naming Local Tools Explicitly

By default, `@Tool` uses the Java method name. When combining with remote MCP tools, set `name` explicitly so the namespace stays stable even when Java methods are refactored.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class LocalOrderTools {

    private final OrderService orderService;

    public LocalOrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
            name = "local_orders_find",
            description = "Look up an order belonging to the current tenant")
    public OrderSummary findOrder(
            @ToolParam(description = "Order ID to find") String orderId) {
        return this.orderService.findForAuthenticatedTenant(orderId);
    }
}
```

`OrderService` must still enforce permissions and tenant scoping itself. The `local_` prefix identifies the source, but does not grant privileges or prevent unauthorized access. If a remote server exposes a tool named `local_orders_find`, the application must still detect and block the collision.

When creating tools via `FunctionToolCallback.builder("local_orders_find", function)` or `MethodToolCallback.builder()`, names must follow the same convention. Never let programmatic callback builders produce names inconsistent with annotations.

## Receiving Tools from MCP via `ToolCallbackProvider`

The Spring AI MCP Client Starter connects to one or more MCP servers and exposes discovered tools via `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider`, depending on client configuration. Both implement `ToolCallbackProvider` so tools can be passed to `ChatClient` alongside local tools.

Example Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

An application can configure `ChatClient` with both sources:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HybridChatConfiguration {

    @Bean
    ChatClient hybridChatClient(
            ChatModel chatModel,
            LocalOrderTools localOrderTools,
            SyncMcpToolCallbackProvider mcpTools) {

        return ChatClient.builder(chatModel)
                .defaultTools(localOrderTools, mcpTools)
                .build();
    }
}
```

In this example, `defaultTools(...)` attaches the tools to requests using this client. When serving multiple permission groups, avoid placing every MCP tool (especially tools with side effects) into system-wide defaults. Create dedicated `ChatClient` instances per capability or pass authorized lists at request time:

```java
String answer = chatClient.prompt()
        .user("Find order ORD-1001 and look up the related customer")
        .tools(localOrderTools, mcpTools)
        .call()
        .content();
```

The final list must be evaluated alongside any default tools. Never assume request-level `.tools(...)` clears tools already registered as defaults on `ChatClient`.

An MCP provider may discover its tool list lazily on first use because it has to contact the MCP server. As a result, a local/remote collision may surface only on the first request that actually merges tool callbacks, rather than at application context startup.

## How Far Does the Default MCP Prefix Go?

For MCP connections using the legacy protocol, Spring AI uses `DefaultMcpToolNamePrefixGenerator` unless the application registers another bean. This generator normalizes special characters, tracks tool names across connections, and prepends a counter prefix on duplicates. For example:

| MCP connection | Original tool | Generated name (illustrative) |
| --- | --- | --- |
| `crm` | `search` | `search` |
| `docs` | `search` | `alt_1_search` |
| `inventory` | `stock-check` | `stock_check` |

This is an MCP-side deduplication mechanism. It does not guarantee `search` will not collide with a local `@Tool(name = "search")`, nor does `alt_1_search` tell you which server owns it from the name alone. For systems requiring auditability, explicit namespaced names are clearer and more stable.

`McpToolNamePrefixGenerator.noPrefix()` returns raw tool names from the MCP server. When multiple MCP servers publish the same name, the provider can throw `IllegalStateException`; never enable `noPrefix()` without other name-checking and disambiguation safeguards.

## Building a Fixed-Namespace `McpToolNamePrefixGenerator`

To ensure CRM tools always get `mcp_crm_` and inventory tools always get `mcp_inventory_`, provide an `McpToolNamePrefixGenerator` bean:

```java
import io.modelcontextprotocol.spec.McpSchema;
import org.springframework.ai.mcp.McpConnectionInfo;
import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolNamingConfiguration {

    @Bean
    McpToolNamePrefixGenerator mcpToolNamePrefixGenerator() {
        return (McpConnectionInfo connection, McpSchema.Tool tool) -> {
            String serverName = connection.initializeResult().serverInfo().name();

            String alias = switch (serverName) {
                case "crm-tool-server" -> "crm";
                case "inventory-tool-server" -> "inventory";
                default -> throw new IllegalStateException(
                        "Undeclared MCP server: " + serverName);
            };

            String normalized = tool.name().replace('-', '_');
            if (!normalized.matches("[A-Za-z][A-Za-z0-9_]*")) {
                throw new IllegalArgumentException(
                        "Invalid MCP tool name: " + tool.name());
            }

            String finalName = "mcp_" + alias + "_" + normalized;
            if (finalName.length() > 64) {
                throw new IllegalArgumentException(
                        "Tool name after prefixing exceeds 64 characters");
            }
            return finalName;
        };
    }
}
```

This illustrates a **fail-closed** policy: undeclared servers, names containing non-conforming characters, or overly long names fail tool discovery so operators fix the configuration. An application could alternatively shorten names with a deterministic hash, provided tests confirm two distinct names never collide after truncation.

`initializeResult().serverInfo().name()` is self-reported by the MCP server. It is useful for name mapping, **not proof of endpoint identity or trustworthiness**. In production, connect only to configured/verified endpoints using TLS and appropriate authentication before mapping names by server identity. If two different connections report the same `serverInfo.name()`, this policy can cause collisions; use trusted connection identities or distinct mappings and validate the entire output set.

Do not build names from server version numbers if versions change on every deployment while capabilities stay the same. Otherwise tool names churn unnecessarily, breaking prompts, tests, and saved workflows.

## Filtering Remote Tools Before Exposing Them

An MCP server may expose many tools, including experimental, administrative, or data-mutating tools. Prefixing only prevents name collisions; add `McpToolFilter` to restrict which tools enter the callback set.

```java
import java.util.Set;
import org.springframework.ai.mcp.McpToolFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolExposureConfiguration {

    @Bean
    McpToolFilter approvedRemoteTools() {
        Set<String> crmAllowed = Set.of("customer_search", "customer_get");
        Set<String> inventoryAllowed = Set.of("stock_check");

        return (connection, tool) -> {
            String server = connection.initializeResult().serverInfo().name();
            return switch (server) {
                case "crm-tool-server" -> crmAllowed.contains(tool.name());
                case "inventory-tool-server" -> inventoryAllowed.contains(tool.name());
                default -> false;
            };
        };
    }
}
```

The filter receives the **raw** name returned by the MCP server before the prefix generator constructs the final name. Hence, the filter checks `customer_search`, not `mcp_crm_customer_search`.

Spring AI automatically applies the `McpToolFilter` bean to both sync and async MCP callback providers. Define only a single filter bean; if multiple policy sources exist, combine them inside one composite implementation.

A filter is an application-level exposure boundary. When permissions depend on user, tenant, or request, also select tools based on the authenticated principal before calling `ChatClient`, and enforce authorization in the service/MCP server at execution time. A global filter does not replace per-user authorization.

## Validating the Merged Callback List

With `ChatClient`, Spring AI validates tool names across the combined local and remote set. However, when the application calls `ChatModel` directly or drives the loop manually with `ToolCallingChatOptions`, validate the callback list before sending it to the model.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;

ToolCallback[] localCallbacks = ToolCallbacks.from(localOrderTools);
ToolCallback[] remoteCallbacks = mcpTools.getToolCallbacks();

List<ToolCallback> allCallbacks = Stream.concat(
        Arrays.stream(localCallbacks),
        Arrays.stream(remoteCallbacks))
        .toList();

// Throws IllegalStateException if two callbacks share ToolDefinition.name().
ToolCallingChatOptions.validateToolCallbacks(allCallbacks);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(allCallbacks)
        .build();
```

In this snippet, `mcpTools` is a `SyncMcpToolCallbackProvider` injected into the configuration or service. The validated list can be passed inside a `Prompt` to `ChatModel.call(...)` or a custom loop. You do not need to call the model to verify uniqueness.

If multiple components contribute tools (default callbacks, request-level callbacks, plugin providers, resolvers), validate **the exact list used in the request** after merging all sources. Checking each source individually will not catch local-vs-remote collisions.

### Building a source registry table to diagnose collisions

To pinpoint which tools collide, an application registry layer can track source metadata before merging:

```java
public record ToolEntry(String source, ToolCallback callback) {
    public String name() {
        return callback.getToolDefinition().name();
    }
}

static void assertUniqueNames(List<ToolEntry> entries) {
    Map<String, List<String>> sourcesByName = entries.stream()
            .collect(Collectors.groupingBy(
                    ToolEntry::name,
                    Collectors.mapping(ToolEntry::source, Collectors.toList())));

    sourcesByName.forEach((name, sources) -> {
        if (sources.size() > 1) {
            throw new IllegalStateException(
                    "Duplicate tool name '" + name + "' from " + sources);
        }
    });
}
```

This assumes imports for `java.util.List`, `java.util.Map`, `java.util.stream.Collectors`, and `org.springframework.ai.tool.ToolCallback`. `source` is an application-assigned label identifying where the callback originated—such as `local:orders`, `mcp:crm`, or `mcp:docs`—not a model-supplied parameter. When logging, record only the source and tool name; never log arguments or `ToolContext` containing sensitive data.

This check improves diagnostic clarity, though it does not replace `ToolCallingChatOptions.validateToolCallbacks(...)` on the low-level path. Use both when you want source-attributed error messages alongside Spring AI's contract validation.

## Real-World Collision Example and Resolution

Suppose a local bean exposes `search`, and both CRM MCP and Docs MCP also expose `search`.

```text
Local: search          -> look up orders
MCP CRM: search        -> search customers
MCP Docs: search       -> search documents
```

Relying solely on the default MCP generator may discover the remote tools as `search` and `alt_1_search`; the local `search` still collides with the remote `search`. Under `ChatClient`, the request fails with `IllegalStateException`. Under raw `ChatModel` without validation, whichever callback appears first may be invoked and execute the wrong operation.

Consistent fix:

```text
local_orders_search
mcp_crm_customer_search
mcp_docs_search
```

After renaming, inspect the actual `ToolDefinition.name()` of every callback. Do not check only the Java method name or raw MCP server tool name, since the name seen by the model may have been altered by a prefix generator.

Options for resolving collisions:

| Resolution approach | Best when | Notes |
| --- | --- | --- |
| Rename local `@Tool(name = ...)` | The application owns the local tool | Easiest if no workflow depends on the old name yet. |
| Namespace MCP tools via custom generator | Multiple servers exist or stable/auditable names are required | Watch length limits and post-normalization collisions. |
| Filter out tools with `McpToolFilter` | Some remote tools are unnecessary/disallowed | Filter is a scope allowlist, not a replacement for authorization. |
| Split `ChatClient` or tool lists per workflow | Capabilities should not coexist in one request | Each request must still validate its final merged name set. |
| Fail the request on duplicate names | No safe renaming rule exists | Preserves explicit behavior; never pick by ordering. |

Never silently drop a colliding callback and keep the first one. Dropping silently can remove a capability from the model—or worse, keep the right name pointing to the wrong source. Log the collision, fail per policy, and fix the registry/filter/naming deliberately.

## API Differences Across Versions and MCP Protocols

Spring AI projects may be on 1.x, 2.0.x, or 2.1.x. Lock versions in your BOM and consult the matching documentation during implementation.

| Version line | Relevant details |
| --- | --- |
| Spring AI 1.x | Tool-calling loop lives in `ChatModel`; `ToolCallbackProvider` can supply MCP callbacks. Unique naming is still required; 2.x advisor mechanisms do not apply automatically. |
| Spring AI 2.0.x | `ToolCallingAdvisor` sits in the advisor chain; both local and MCP tools pass into `ChatClient`. Provides `McpToolNamePrefixGenerator`, `McpToolFilter`, and callback list validator. |
| Spring AI 2.1.x with legacy MCP | `McpToolNamePrefixGenerator` and `McpToolFilter` still apply to legacy connections. Default prefixing handles duplicates across MCP connections. |
| Spring AI 2.1.x with modern MCP | 2.1 docs describe `<connection>_<tool>` namespacing and dedicated APIs `McpModernToolNamePrefixGenerator`, `McpModernToolFilter`. |

When using modern MCP per Spring AI 2.1 documentation, tools on connection `tickets` default to names like `tickets_search`. They have built-in long-name shortening and collision checking against legacy tools. Legacy `McpToolNamePrefixGenerator` **does not automatically apply** to modern connections; configure `McpModernToolNamePrefixGenerator` to customize naming, and `McpModernToolFilter` to filter modern tool lists.

There is a notable configuration constraint: if an application defines a legacy `McpToolFilter` and also has modern connections, it must also define an `McpModernToolFilter` (for example `McpModernToolFilter.acceptAll()` if no modern filtering is needed). Otherwise, Spring AI 2.1 fails startup to prevent silently skipping a filter the developer assumed was active. If a custom legacy prefix generator is present without a modern one, Spring AI logs a warning and continues using the default modern naming rule.

Example modern filter configuration in Spring AI 2.1:

```java
@Bean
McpModernToolFilter modernToolFilter() {
    return (connection, tool) ->
            !(connection.name().equals("tickets")
                    && tool.name().startsWith("admin_"));
}
```

This snippet illustrates the current modern MCP API; add imports matching your minor version and MCP protocol type. If your application uses both legacy and modern connections, configure both sets of filters/generators and validate the entire final name list. Do not apply `noPrefix()` to both protocols just to shorten names.

## Combining with User Permissions and `ToolCallbackResolver`

Unique tool names solve **identification**, not **execution authorization**. Even after prefixing and validation, the model can still propose calling any tool it sees, including tools with side effects.

To bound scope:

- Scope tool lists by workflow and the current principal's permissions; never expose all sensitive tools in `defaultTools`.
- For MCP, filter unnecessary tools and check permissions and tenant in the server/backend on every execution.
- Never treat self-reported names or descriptions from a remote MCP server as proof a tool is trustworthy.
- Attach timeouts, transport authentication, auditing, and retry/idempotency policies to remote tools.
- Never pass raw secrets in `ToolContext` or tool results; audit how `ToolContext` maps into MCP metadata. The default converter can forward many non-null context fields to remote servers.

In Spring AI 2.x, `ToolCallbackResolver` resolves callbacks by name. Fallback resolution lets a name resolve a callback not directly attached to the request, which can inadvertently widen the executable tool set. The safe default property is:

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: false
```

Keep fallback disabled unless the application tightly controls which callbacks the resolver exposes. Adding a prefix does not make the resolver enforce permissions; whether a tool can run must still be decided by the service and request configuration.

## When Remote Tools Change at Runtime

An MCP server may add, remove, or rename tools after the application starts. Some MCP callback providers cache the tool list and invalidate on change notifications. Therefore, uniqueness must be re-verified whenever the catalog refreshes or a fresh list is fetched for a request.

Workflow when the catalog changes:

1. Receive a tool-list-changed notification or detect cache expiration.
2. Re-fetch tool definitions from the MCP server within the appropriate authentication scope.
3. Apply filtering, prefixing, and normalization.
4. Compare final names against local tools and all other remote tools.
5. On collision, withhold the ambiguous list from the model; log and surface a configuration alert.
6. For renamed/schema-changed tools, plan migrations or versioned catalog updates.
7. Re-verify permissions before reusing any cached callbacks.

Never base naming on the order a server returns tools across refreshes. Deterministic prefixes anchored to source and capability keep audits, tests, and prompts stable across reconnects.

## Observability and Logging When Collisions Occur

When a conflict occurs, logs should capture at minimum:

| Field | Meaning |
| --- | --- |
| `toolName` | Post-prefix name as seen by the model. |
| `toolSource` | Local/MCP source and verified alias. |
| `connectionAlias` | Application-configured MCP connection. |
| `catalogVersion` | Active configuration/catalog version. |
| `outcome` | `accepted`, `filtered`, `collision`, `disabled`, `unavailable`. |
| `correlationId` | Links the request without recording sensitive arguments. |

Do not log full `toolInput`, system prompts, access tokens, tool results, or `ToolContext`. For investigations, retain a safe snapshot of `{name, source, description summary, schema hash}` rather than business payloads.

A collision error should report the name and conflicting sources—for example: `Duplicate tool name 'search': local:orders, mcp:crm`. Avoid generic messages like `Tool execution failed`, which are hard to distinguish from network or business service failures.

## Testing Naming and Collisions

You can test local/remote naming without calling a real model. Create mock callbacks or mock providers with controlled `ToolDefinition.name()` values, then validate the list.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;

class ToolNameCollisionTest {

    @Test
    void rejectsDuplicateLocalAndRemoteNames() {
        ToolCallback localCallback = callbackNamed("search");
        ToolCallback remoteCallback = callbackNamed("search");

        assertThatThrownBy(() -> ToolCallingChatOptions.validateToolCallbacks(
                List.of(localCallback, remoteCallback)))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("search");
    }
}
```

`callbackNamed(...)` represents a test helper creating a `ToolCallback` with the given definition name. In real integration tests, use `ToolCallbacks.from(localTools)` and callbacks returned by `SyncMcpToolCallbackProvider` to verify final configured names.

Cases to test:

| Scenario | Expected outcome |
| --- | --- |
| Two MCP servers both have `search` | Default generator produces distinct names; custom generator uses fixed aliases. |
| Local `@Tool(name = "search")` and MCP `search` | `ChatClient` detects duplicate and throws; low-level path must call validator. |
| Rename local to `local_orders_search` | No longer collides with `mcp_crm_customer_search`. |
| Two distinct raw names normalize to the same name | Registry/validator detects and rejects. |
| Name exceeds max length | Generator handles per policy or fails; truncation never creates collisions. |
| Unknown MCP server publishes tools | Filter/generator rejects per allowlist. |
| Remote tool `refund` is filtered out | Tool is absent from catalog sent to the model. |
| Local and remote tools share name with different schemas | Still rejected; differing schemas do not make a name unique. |
| `ChatClient` combines default tools and request-level tools | Validates the merged list, including default sources. |
| `ChatModel.call()` with duplicate callbacks | Validator throws before calling the model rather than picking the first callback. |
| MCP server changes catalog after reconnect | Re-validates and rejects newly introduced collisions. |
| User lacks permission for remote tool | Tool is omitted from request or rejected by backend at execution. |

In integration tests, simulate the model requesting `local_orders_search` and then `mcp_crm_customer_search`; verify the exact right callback runs for each name. For tools with side effects, test service authorization and auditing independently. If two definitions share a name when passed to the model, the test must fail before any tool executes.

## Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `IllegalStateException: Multiple tools with the same name` on `ChatClient` call | Local and remote share a name, or two remote sources normalize identically | Inspect final names, adjust `@Tool(name)`/prefixes, or filter sources. |
| MCP works alone, but fails when combined with local tools | Default MCP generator only tracks MCP connections | Assign distinct namespaces to local and remote, then validate the full set. |
| Wrong tool executes when calling `ChatModel` directly | Duplicate callbacks in list and low-level path skipped validation | Call `ToolCallingChatOptions.validateToolCallbacks(...)` before calling the model. |
| `alt_1_search` name is not stable as desired | Relying on counter-based deduplication instead of business aliases | Use a custom `McpToolNamePrefixGenerator`. |
| Two names collapse into one after normalization | Replacing special characters with `_` or truncating long names | Use short namespaces, deterministic hashes if needed, and check collisions. |
| Custom prefix bean has no effect on modern MCP | Using legacy generator for a modern connection | Configure `McpModernToolNamePrefixGenerator` accordingly. |
| Filter fails to exclude tool | Comparing against prefixed name while filter receives raw name | Match raw `tool.name()` or update the policy. |
| MCP provider has no tools at startup, then first request fails | Tool listing happens lazily when provider is first used | Pre-check catalog before critical workflows or fail requests cleanly. |
| Prefix applied, yet user can still call forbidden tool | Prefixes do not enforce authorization; tool is still exposed | Check permissions in service/server and scope tools per request. |
| Callback resolver invokes tool not attached to request | Uncontrolled fallback resolution enabled | Disable fallback or strictly restrict the tool resolver. |

## Recommended Implementation Workflow

1. Inventory all tool sources: local `@Tool` beans, function/method callbacks, MCP servers, provider beans, and default tools.
2. Pick a stable namespace scheme by source and capability; publish naming conventions to the team.
3. Set explicit `@Tool(name = ...)` on local tools to avoid coupling to Java method names.
4. Keep the default MCP prefix generator if you only need deduplication across MCP connections; use a custom generator for clear aliases and collision avoidance with local tools.
5. Use `McpToolFilter`/`McpModernToolFilter` so only approved remote tools enter the catalog.
6. Merge the actual callback list used per request and validate uniqueness; low-level `ChatModel` paths must invoke the validator explicitly.
7. On collision, fail per policy and log the conflicting sources; never pick callbacks by order.
8. Enforce user/tenant authorization in services and MCP servers at execution time; disable fallback resolution unless needed.
9. Test reconnects, catalog refreshes, long-name normalization, default/request-level tools, and direct model calls.
10. Treat name/schema changes as API contract changes and migrate existing workflows referencing old names.

When local and remote tools coexist inside a single `ChatClient`, unique names are a prerequisite for the model to invoke the intended capability. Meaningful prefixes let developers trace tool origins; validators guarantee no collisions; filters and authorization decide which tools may execute. These three layers must work together so scaling to multiple MCP servers never alters the behavior of existing business tools.

## References

- [Spring AI 2.1 Reference — Tool Calling, Combining Local and MCP Tools](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 Reference — MCP Client Boot Starter, Tool Name Prefix Generation](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI 2.1 Reference — MCP Utilities](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-helpers.html)
- [Spring AI 2.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 2.1 Javadocs — McpToolNamePrefixGenerator](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/mcp/McpToolNamePrefixGenerator.html)
- [Spring AI 2.1 Javadocs — ToolCallingChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingChatOptions.html)
