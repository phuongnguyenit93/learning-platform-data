# Duplicate Tool Names From Multiple Sources or Resolver Returning the Wrong Callback

In a Spring AI Tool Calling application, two tools can share the same **model-visible name** even though they are registered from completely different sources: an application `@Tool` method, a `FunctionToolCallback`, a `ToolCallback` bean, a `ToolCallbackProvider`, or an MCP server. When names are not unique, the model returns only the name and JSON arguments—it never sends the Java bean identity or MCP server address the developer meant to pick. The result can be registration errors, "tool not found," calling the wrong backend, returning another tenant's data, or even executing a callback with unintended side effects.

This lesson belongs to the **Troubleshooting** chapter of the `SPRING_AI_TOOL_CALLING` module. In this module, the model proposes tool calls while the application executes them via `@Tool`/`ToolCallback`, schemas, `ToolCallingManager`, and `ToolContext`. Therefore, diagnosis must trace **the actual callback set passed into the request → the name proposed by the model → how the manager picks a callback → permissions and side effects in the service**, rather than stopping at the model's final answer.

**Principle:** tool names must be unique and stable within the execution scope; resolvers only look up callbacks by name and **never grant permissions**. Whenever the exact callback cannot be proven, refuse execution (fail closed) instead of trying a "close match."

## 1. Three Errors Often Mistaken for One

| Symptom | Possible Meaning | How to Confirm |
| --- | --- | --- |
| `IllegalStateException` mentioning duplicate tool names | Two callbacks share a name in the set attached to `ChatClient` | List names after merging `defaultTools` and `tools` |
| Model calls `searchCustomer` yet data comes from the wrong system | Execution picked a namesake callback from another source, or resolver/cache is misconfigured | Cross-check `toolName → source/owner → callback instance → service trace` |
| Model proposes a valid tool, yet reports "tool not found" | Tool not attached to request; fallback off; model name differs from registered name | Compare exposed list against actual tool-call name |
| Tool appears twice in catalog, yet only one callback runs | Collision filtered/merged earlier or custom loop picked first entry | Inspect registry building, index, and callback list |
| After switching MCP servers, tool name changed or tool disappeared | Prefix generator renamed it, new MCP list, or stale cache | Print resolved names, provider/server, catalog version |
| Fails only for certain users/tenants | Different request-scoped tools, role policies, or session/index caches | Compare same prompt against verified tool set and permissions |
| Compiles cleanly, yet runs wrong callback | Argument types are compatible between namesake tools so it fails silently | Callback spy + execution source audit |
| JSON schema error immediately after tool call | Model picked wrong tool or callback schema changed | Compare exposed schema against invoked callback schema |

Never try to fix this by raising temperature, tweaking prompts so the model "picks better," or enabling a broader fallback resolver. When name collisions route to the wrong callback, that is an **application naming and resolution bug**, not a model language quality issue.

## 2. A Tool Name Is a Routing Key, Not a Java Bean Description

A tool carries several identity layers:

| Field | Example | Used Directly by the Model to Call? |
| --- | --- | --- |
| Spring bean name | `billingCustomerToolBean` | Not necessarily |
| Java method name | `getCustomer` | May serve as default for `@Tool` |
| Tool definition name | `billing_getCustomer` | **Yes** |
| Tool description | "Read billing customer profile..." | Helps model choose; does not identify |
| Provider / owner | `mcp-billing` or `billing-service` | Absent from tool-call name unless namespaced |
| Tool-call ID | `call_68a` | Pairs one call with its result; **does not** select callback |

When the model returns:

~~~json
{
  "id": "call_68a",
  "name": "getCustomer",
  "arguments": "{\"customerId\":\"C-123\"}"
}
~~~

the manager must locate a callback with `name=getCustomer` inside the permitted scope. The `call_68a` ID only pairs `ToolResponseMessage` with that call—it **does not indicate** whether this is CRM or billing. Two namesake callbacks both accepting `customerId` can produce subtle bugs if both return valid JSON.

For instance, a local source defines `@Tool(name = "getCustomer")` to read CRM profiles, while an MCP Billing server also exposes `getCustomer` for payment accounts. **Identical names do not imply identical function or permissions.**

## 3. Flow Diagram to Inspect When an Incident Occurs

~~~mermaid
flowchart TD
    A["Tool sources: @Tool / ToolCallback / Provider / MCP"] --> B["Assemble per-request tool set"]
    B --> C{"Duplicate ToolDefinition.name?"}
    C -->|Yes| X["Fail closed, log collision metadata"]
    C -->|No| D["Send tool definitions to model"]
    D --> E["Model returns name + arguments + callId"]
    E --> F["Manager resolves callback within request"]
    F --> G{"Callback in valid scope?"}
    G -->|No| H{"Resolver fallback enabled?"}
    H -->|Yes| I["Resolver looks up tool outside request: special scrutiny"]
    H -->|No| Y["Return tool not found / deny"]
    G -->|Yes| J["Parse schema, ToolContext, authorization"]
    I --> J
    J --> K{"Policy + resource valid?"}
    K -->|No| Y
    K -->|Yes| L["Execute service, write audit"]
    L --> M["ToolResponseMessage with matching callId"]
~~~

The best inspection point is **which callback actually ran**, not merely "did the model see that tool name?" The tool catalog and model definitions can look right while a custom resolver or low-level loop still picks the wrong callback at execution time.

## 4. Key Difference Between `ChatClient` and Direct `ChatModel`

Official Spring AI 2.1.0 docs distinguish two paths:

**`ChatClient` path:** when using `.tools(...)` and `.defaultTools(...)`, Spring AI validates the **merged callback set**. If two callbacks share a name, the call can throw `IllegalStateException` rather than silently picking one tool. This applies whenever the list passes through `ChatClient`'s validation.

**`ChatModel.call()/stream()` or custom tool loop:** if you assemble `ToolCallingChatOptions` manually without validation, duplicate names can cause the manager to pick the **first callback in the list** without logging an error. This is the riskiest scenario: an MCP tool can shadow a local callback or vice versa.

Example of two colliding sources:

~~~java
ToolCallback crmTool = FunctionToolCallback
        .builder("getCustomer", crmService::getCustomer)
        .description("Read CRM customer profile.")
        .inputType(CustomerLookup.class)
        .build();

ToolCallback billingTool = FunctionToolCallback
        .builder("getCustomer", billingService::getCustomer)
        .description("Read customer billing account.")
        .inputType(CustomerLookup.class)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(crmTool, billingTool)
        .build();

// When ChatClient processes colliding tools, expect a catalog validation
// error rather than silently picking one of the two callbacks.
~~~

`CustomerLookup` and the services are application-defined types. Whether the exception fires at client build time or request time can vary by API/version; tests should verify **it fails before any side effect**, without coupling to exact stack trace lines.

If the application builds low-level `ToolCallingChatOptions` itself, call the official validation API on the final callback list:

~~~java
List<ToolCallback> mergedCallbacks = List.of(crmTool, billingTool);

// Before attaching to ToolCallingChatOptions or calling ChatModel directly.
ToolCallingChatOptions.validateToolCallbacks(mergedCallbacks);
~~~

This snippet shows where to place validation; check the exact overload in your project's dependencies. If the list API differs across versions, use the application-owned duplicate check in Section 7. **Never rely on array/map/bean ordering to select a "preferred tool."**

## 5. Why `.defaultTools(...)` Easily Causes Unexpected Collisions

A `ChatClient` may combine default tools with per-request tools:

~~~java
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(localCustomerTools)
        .build();

String answer = client.prompt()
        .user(question)
        .tools(remoteMcpCustomerTools)
        .call()
        .content();
~~~

Even though the controller code shows only `.tools(remoteMcpCustomerTools)`, defaults from the builder still join the request's callback set. In Spring AI 2.x, `.tools(...)` **appends** to `.defaultTools(...)` rather than replacing it. If local and remote both use `getCustomer`, a collision appears when merged on the request.

Diagnose in order:

1. Which tools are in the client's defaults?
2. Which tools are added by `.tools(...)` on this specific request?
3. Does any `ToolCallbackProvider` emit tools into one or both sets?
4. Is the same callback registered twice via two different paths?
5. Does a custom advisor, registry, tool search, or dynamic callback resolver inject additional names?
6. After merging, is every `ToolDefinition.name()` unique?

Do not blindly wipe all `defaultTools`: that can break other request flows. The right fix is **assigning clear ownership of tool names**, consolidating registration, and enforcing meaningful unique names.

## 6. Tool Sources to Include in Your Inventory

A Spring AI application can contain:

- `@Tool` annotated methods on a Java instance: default name or `name=...`.
- Callbacks built from methods via `MethodToolCallback` or `ToolCallbacks.from(...)`.
- Callbacks built via `FunctionToolCallback.builder(...)`.
- `ToolCallback` beans in the Spring context.
- `ToolCallbackProvider` instances supplying dynamic callback lists.
- MCP clients/providers from one or more MCP servers.
- Dynamic registries / DB-backed tool catalogs and custom `ToolCallbackResolver` instances.
- Custom `ToolSearchToolCallingAdvisor` or discovery/index caches holding names from older versions.

**Not every source is automatically included in every request.** In Spring AI 2.1, the default resolver knows about `ToolCallback` beans and `ToolCallbackProvider` beans, yet MCP providers are excluded from eager resolver discovery to avoid network calls at startup. MCP tools must be wired explicitly into `ChatClient` via their provider. The list inside the resolver and the list attached to a prompt **are not identical**.

This explains two opposite symptoms:

- The resolver knows `searchInvoice`, yet the model was never offered that tool.
- The model was offered an MCP callback, yet a custom resolver or low-level loop uses a different registry.

Record callback provenance in an application registry (owner/provider/namespace/schema version) for easy tracing; log **names and metadata fingerprints** rather than raw arguments or credentials.

## 7. Fail-Fast Duplicate Name Detection

Place a check when assembling the final callback set and before calling the model. Do not wait until the model returns a tool call to discover collisions. Java example:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.ai.tool.ToolCallback;

public final class ToolCatalogChecks {

    private ToolCatalogChecks() {}

    public static void requireUniqueNames(
            List<? extends ToolCallback> callbacks) {

        Map<String, List<ToolCallback>> byName = new LinkedHashMap<>();

        for (ToolCallback callback : callbacks) {
            String name = callback.getToolDefinition().name();
            if (name == null || name.isBlank()) {
                throw new IllegalStateException(
                        "Tool definition name is missing");
            }
            byName.computeIfAbsent(name, ignored -> new ArrayList<>())
                    .add(callback);
        }

        List<String> collisions = byName.entrySet().stream()
                .filter(entry -> entry.getValue().size() > 1)
                .map(Map.Entry::getKey)
                .toList();

        if (!collisions.isEmpty()) {
            throw new IllegalStateException(
                    "Duplicate tool definition names: " + collisions);
        }
    }
}
~~~

This is an application-layer check; it does not replace `ToolCallingChatOptions.validateToolCallbacks(...)` where the framework API provides it. Never "deduplicate" via `Collectors.toMap(..., (a, b) -> a)`: that silently keeps the first callback and hides misconfiguration.

In practice, pair this with a **provenance table**:

| Normalized Name | Source | Owner | Bean / Provider | Risk | Schema Fingerprint |
| --- | --- | --- | --- | --- | --- |
| `crm_getCustomer` | local `@Tool` | CRM | `crmTools` | read | `sha256:...` |
| `billing_getCustomer` | MCP `billing` | Billing | `billingMcpProvider` | read | `sha256:...` |
| `billing_refundPayment` | MCP `billing` | Billing | `billingMcpProvider` | write | `sha256:...` |

This table shows synthetic example data. Never include credentials or raw request payloads in fingerprints/logs. Fingerprints can be computed over canonicalized tool definitions and schemas; namespaces and owners must be verified in an application-managed registry—never trust strings emitted by the model.

## 8. Prefer Stable Business-Domain Namespaces

Clear naming convention:

| Ambiguous Name | Suggested Name | Meaning |
| --- | --- | --- |
| `getCustomer` | `crm_getCustomer` | CRM customer profile |
| `getCustomer` | `billing_getCustomer` | Billing account |
| `search` | `docs_searchArticles` | Search documentation |
| `search` | `inventory_searchStock` | Look up inventory stock |
| `updateStatus` | `orders_updateFulfillmentStatus` | Order fulfillment status |
| `updateStatus` | `tickets_updateTicketStatus` | Support ticket status |

Avoid discovery-order names like `alt_1_getCustomer` as long-term contracts if the catalog changes often; connection or deployment order can shift. A **stable, business-meaningful prefix** supports routing tests, tracing, auditing, and backward compatibility far better.

For local `@Tool`, set the name directly:

~~~java
@Tool(
    name = "crm_getCustomer",
    description = "Read CRM profile by customerId; do not use for billing.")
public CrmCustomer getCustomer(
        @ToolParam(description = "CRM customer ID")
        String customerId,
        ToolContext context) {

    CallerContext caller = requireCaller(context);
    return crmService.readAuthorized(caller, customerId);
}
~~~

For `FunctionToolCallback`, the name passed to the builder becomes the tool name:

~~~java
ToolCallback billingLookup = FunctionToolCallback
        .builder("billing_getCustomer", billingService::getCustomer)
        .description("Read billing account by customerId.")
        .inputType(CustomerLookup.class)
        .build();
~~~

When renaming a tool already referenced by conversations, caches, or tests, update tool descriptions, golden cases, callback routing, audits, and your strategy for conversations carrying old tool names. Never point an alias with the same name at a different callback during an uncontrolled rollout window.

## 9. MCP: Default Prefixes Resolve Collisions *Between MCP Servers*

Spring AI MCP Client Boot Starter 2.1 includes `McpToolNamePrefixGenerator`. When no custom generator is declared, `DefaultMcpToolNamePrefixGenerator` tracks names across MCP connections, normalizes special characters, and prepends prefixes like `alt_1_search` when collisions occur among legacy MCP connections. Thus, if two MCP servers both expose `search`, final names can become `search` and `alt_1_search`.

Common trap: this default generator **knows nothing about local `@Tool` methods**. Therefore, if a local `@Tool(name="search")` and an MCP tool both end up named `search`, merging them in `ChatClient` still collides. Do not treat MCP auto-prefixing as an application-wide namespace manager.

Spring AI 2.1 documentation also distinguishes **legacy MCP** from **modern MCP connections**:

- Legacy clients use `McpToolNamePrefixGenerator`; `McpToolNamePrefixGenerator.noPrefix()` can cause collisions if multiple MCP servers expose the same name.
- Modern connections default to `<connection>_<tool>`, such as `tickets_search`, and are customized with `McpModernToolNamePrefixGenerator`.
- Legacy filters/prefix generators **do not automatically apply** to modern connections. Configuring multiple types requires the matching API for each connection type.
- MCP tools can change their lists, names, or schemas upon change notifications; refresh snapshots, indexes, and caches accordingly.

When building custom prefixes, respect character and length limits enforced by models/providers (such as 64-character caps in many cases). Never truncate strings blindly so two distinct names collapse into one; append a stable hash/suffix or fail validation.

## 10. A Controlled MCP Configuration Example

To distinguish tools across multiple legacy MCP servers, declare an application-managed generator:

~~~java
@Component
public final class DomainToolPrefixGenerator
        implements McpToolNamePrefixGenerator {

    private final ApprovedNamespaceRegistry approvedNamespaces;

    public DomainToolPrefixGenerator(
            ApprovedNamespaceRegistry approvedNamespaces) {
        this.approvedNamespaces = approvedNamespaces;
    }

    @Override
    public String prefixedToolName(
            McpConnectionInfo connectionInfo,
            McpSchema.Tool tool) {

        // Map server identity -> application-assigned namespace.
        String namespace = approvedNamespaces.requireNamespace(
                connectionInfo.clientInfo().name());

        String name = namespace + "_" + tool.name();
        return validatedMcpToolName(name);
    }

    private static String validatedMcpToolName(String name) {
        if (!name.matches("[A-Za-z][A-Za-z0-9_]{0,63}")) {
            throw new IllegalArgumentException("Invalid tool name");
        }
        return name;
    }
}
~~~

`approvedNamespaces` and `validatedMcpToolName(...)` are components the application must implement; this condensed snippet is not meant to be pasted verbatim into production. Validators must catch collisions after normalization/truncation rather than "fixing" them via runtime ordering.

You can filter unwanted tools using `McpToolFilter` (legacy) or `McpModernToolFilter` (modern)—for instance, admitting only read-only tools from a server into a read-only request catalog. However, filters **do not grant authorization**: callbacks, services, and MCP servers must still verify caller, tenant, and resource.

If an MCP backend varies tool lists per user, manage MCP client session scoping carefully: one shared MCP connection does not automatically isolate tool lists per caller. Never treat tool names advertised at startup as permanent access rights.

## 11. Resolver Returns the Wrong Callback: Identify Which Data Source Was Queried

Spring AI provides this interface:

~~~java
public interface ToolCallbackResolver {
    @Nullable
    ToolCallback resolve(String toolName);
}
~~~

By default, Spring AI 2.1 wires a static resolver looking up `ToolCallback` beans and most `ToolCallbackProvider` beans (excluding MCP providers from eager discovery). You can replace it with a custom resolver backed by a DB/registry. Yet **a resolver only returns a callback by name**—it carries no identity proving the user is authorized for a resource.

A custom resolver can go wrong when it:

1. Receives the same name from two providers and `findFirst()` picks the wrong one.
2. Maps tools by bean name instead of `ToolDefinition.name()`.
3. Caches by `toolName` without keying on namespace, version, tenant, or capability.
4. Returns a default callback when a valid name is not found.
5. Has a broader scope than the request, letting write tools leak into read-only flows.
6. Retains stale callbacks after an MCP provider was removed or a schema changed.
7. Returns a callback whose definition name differs from the requested name.
8. Replaces the framework bean and accidentally drops needed tools.

**Investigate with evidence:** log `requestedToolName`, `resolvedToolDefinition.name()`, source/owner, schema hash, catalog version, safe/encoded caller scope, and tool-call ID in traces. If the requested name and callback name differ, reject it as a mapping error rather than "fuzzy-matching."

## 12. A Resolver That Checks Names and Fails Closed

An application resolver can reject missing or conflicting names. Java pseudocode easily adapted into an implementation:

~~~java
public final class StrictCatalogResolver implements ToolCallbackResolver {

    private final Map<String, ToolCallback> byName;

    public StrictCatalogResolver(List<ToolCallback> callbacks) {
        ToolCatalogChecks.requireUniqueNames(callbacks);
        this.byName = callbacks.stream().collect(
            Collectors.toUnmodifiableMap(
                callback -> callback.getToolDefinition().name(),
                Function.identity()));
    }

    @Override
    public ToolCallback resolve(String toolName) {
        ToolCallback callback = byName.get(toolName);
        if (callback == null) {
            return null; // Never substitute with a "closest" name.
        }
        if (!toolName.equals(callback.getToolDefinition().name())) {
            throw new IllegalStateException(
                    "Resolver mapping mismatch");
        }
        return callback;
    }
}
~~~

Import `List`, `Map`, `Collectors`, `Function`, and the matching Spring AI resolver/tool callback types. This resolver intentionally performs no caller authorization because `resolve(String)` does not receive `ToolContext`. Permissions must be enforced at **request tool selection** and **callback/service execution time**. If per-request/per-tenant resolvers are needed, scope them at the orchestration layer or manage verified snapshots explicitly—never rely on ad-hoc ThreadLocal variables.

Never invoke the callback directly merely because the resolver returned non-null; route through Spring AI's version-appropriate tool execution and exception mapping so schemas, audits, and tool responses stay intact.

## 13. Resolver Fallback: A Security Bug Commonly Introduced While Troubleshooting

Property:

~~~properties
spring.ai.tools.resolution.fallback.enabled=false
~~~

In Spring AI 2.1, this defaults to `false`: `ToolCallingManager` executes only tools attached to the request. When set to `true`, if the model calls a name absent from the request, the manager can look up a callback via the application resolver. That turns a broad registry into a pool of **executable tools whenever the model names them**, including sensitive tools.

Risk example:

~~~text
Request attaches only:
  docs_searchArticles

Resolver also holds:
  billing_refundPayment
  admins_deleteUser

Model or prompt injection proposes:
  admins_deleteUser

fallback=false -> does not execute out-of-request tool
fallback=true  -> can resolve that tool if resolver permits
~~~

Keeping fallback disabled is the safe default. If an authorized dynamic flow genuinely requires enabling it, scope the resolver strictly to granted capabilities, enforce policy/tenant checks inside the callback, and write tests confirming out-of-scope sensitive tools cannot execute.

Above all, **enabling fallback never fixes duplicate names**. It can make incidents worse: a tool previously failing "not found" now executes an unintended global callback. Fix registration sources and namespaces first—never treat fallback as a universal "fix all" switch.

## 14. Catalog Updates: Keep Old Names and Stale Callbacks Out of Caches

In multi-tool systems, caches can exist across several layers:

| Cache Layer | Contents | If Not Invalidated |
| --- | --- | --- |
| Tool metadata / catalog | Names, descriptions, schemas, risk tiers | Model sees outdated definitions |
| Tool-search index | Tool names indexed by query and session | Search returns renamed or removed names |
| Callback registry / resolver | Tool name → callback instance | Execution picks an old implementation |
| MCP `tools/list` | Tools advertised by server | Client misses additions or removals |
| Conversation / tool transcript | Tool calls from earlier turns | Model keeps proposing deprecated names |
| Business result cache | Read query outputs | Returns wrong user/tenant data if keys are too coarse |

On every change to tool names, owners, or schemas, publish a new snapshot/catalog version, validate collisions, invalidate relevant indexes/resolvers, and **block execution of revoked tools immediately**. Never wait for TTL expiration on authorization changes.

At execution time, check caller/tenant and resource ACLs against current state; "the tool was in a valid index yesterday" is not permanent permission. Especially for side-effecting tools awaiting confirmation, if callback semantics, schemas, or meanings changed, re-verify or require fresh user approval.

## 15. Ten-Step Diagnostic Runbook When Production Calls the Wrong Tool

1. **Isolate impact:** if unintended side effects occurred, disable the tool/capability via feature flag, revoke credentials, enforce downstream deny policies, and pause auto-retries. Never just edit the prompt.
2. **Collect minimal traces:** request ID, trace ID, model/provider version, catalog version, protected session ID, tool-call name + ID, timestamp, and outcome code.
3. **Identify execution path:** `ChatClient` + `ToolCallingAdvisor`, direct `ChatModel.call()`, or custom manager? Is `ToolSearchToolCallingAdvisor` active?
4. **List actual exposed tools:** merge `defaultTools`, per-request `tools`, providers, and post-prefix MCP names.
5. **Check uniqueness:** spot duplicate names in the request set; never let a first-wins map hide them.
6. **Identify executed callback:** verify resolved name, class/provider, owner, version, schema hash, and downstream service from spans/audits.
7. **Check fallback:** inspect `spring.ai.tools.resolution.fallback.enabled` and custom manager flags against the request-attached tool scope.
8. **Check caches/providers:** MCP tool listings, stale session indexes, registry refreshes, connection states, and schema changes since the last release.
9. **Build a side-effect-free reproduction test:** fake callbacks returning `CRM_MARKER`/`BILLING_MARKER` under the colliding names through the exact `ChatClient`/`ChatModel` path.
10. **Fix and verify:** apply namespaces and validation, re-index/roll out, run regression tests, canary traffic back, and audit/reconcile prior side effects.

During investigation, **never expose raw tool arguments, customer documents, access tokens, or internal secrets**. Tool names may go into metrics because the catalog is bounded, whereas user/tenant IDs and tool-call IDs belong only in access-controlled traces/audits rather than Prometheus labels.


## 16. Unit Test: Catch Duplicates Before Calling the Model

You need neither an API key nor an MCP connection to test the unique-name invariant. Create two mock callbacks sharing a name from different sources:

~~~java
import java.util.List;
import java.util.function.Function;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;

import static org.assertj.core.api.Assertions.*;

record CustomerLookup(String customerId) {}

class ToolCatalogChecksTest {

    @Test
    void shouldRejectTwoCallbacksWithSameModelVisibleName() {
        Function<CustomerLookup, String> crm =
                request -> "CRM_MARKER";
        Function<CustomerLookup, String> billing =
                request -> "BILLING_MARKER";

        ToolCallback local = FunctionToolCallback
                .builder("getCustomer", crm)
                .description("CRM profile.")
                .inputType(CustomerLookup.class)
                .build();

        ToolCallback remoteEquivalent = FunctionToolCallback
                .builder("getCustomer", billing)
                .description("Billing account.")
                .inputType(CustomerLookup.class)
                .build();

        assertThatThrownBy(() ->
                ToolCatalogChecks.requireUniqueNames(
                        List.of(local, remoteEquivalent)))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("getCustomer");
    }
}
~~~

This test calls no model and produces no side effects. `FunctionToolCallback` acts as two simulated sources to verify collision detection; to verify live MCP integration, add an integration test against an MCP test server in a dedicated environment.

Add a test confirming **the same callback is not registered twice**: if a bean is added via `defaultTools` and added again via `tools(...)`, callback names can collide; enforce fail-fast at the boundary or fix registration flow so each callback appears once.

A tool name can remain unique while its schema breaks or its owner shifts. Therefore, beyond uniqueness, test `toolName + namespace + schemaVersion + owner` against an approved snapshot.

## 17. Test That the Resolver Never Falls Back to a Similar Namesake Callback

Direct test on a strict resolver:

~~~java
@Test
void resolverMustReturnOnlyExactRegisteredName() {
    Function<CustomerLookup, String> crm =
            request -> "CRM_MARKER";

    ToolCallback callback = FunctionToolCallback
            .builder("crm_getCustomer", crm)
            .description("Look up CRM customer.")
            .inputType(CustomerLookup.class)
            .build();

    ToolCallbackResolver resolver =
            new StrictCatalogResolver(List.of(callback));

    assertThat(resolver.resolve("crm_getCustomer"))
            .isSameAs(callback);

    assertThat(resolver.resolve("billing_getCustomer"))
            .isNull();

    assertThat(resolver.resolve("getCustomer"))
            .isNull();
}
~~~

A resolver must never silently strip prefixes or rename to "guess close matches" when the model emits an unknown tool. If backward compatibility with legacy names is required, maintain an **explicit, versioned, owner-approved alias map**, ensuring aliases never point to actions with different scope or risk. For side-effecting tools, changing names or implementations while confirmations are pending requires re-verifying the contract before execution.

Also test a corrupted registry entry where the lookup key differs from the callback's actual name—e.g., `crm_getCustomer → billing_getCustomer`. The resolver should throw a mapping error rather than returning that callback. Tests must assert **zero callbacks run** along the error path.

## 18. Test Both `ChatClient` and Raw `ChatModel` on the Same Tool Set

Testing `ToolCatalogChecks` alone is not enough if your app also has a direct model path. Integration tests should cover:

| Entry Point | Test Input | Expected Outcome |
| --- | --- | --- |
| `ChatClient.defaultTools(local, remote)` | Both named `getCustomer` | Rejects duplicate before execution |
| `ChatClient.defaultTools(local).prompt().tools(remote)` | Name collision across default and request | Rejects merged tool set |
| `ChatModel.call(prompt)` with custom `ToolCallingChatOptions` | Two callbacks sharing a name | Application validator blocks before `call()` |
| `StaticToolCallbackResolver` | Exact name | Returns exact approved callback |
| Resolver lookup for non-existent name | `typo_getCustomer` | Returns null / tool not found; no fuzzy fallback |
| Model calls out-of-request tool | Resolver knows tool yet `fallback=false` | Does not execute |
| Model calls similar name | `crm_getCustomer2` instead of `crm_getCustomer` | Never rewrites name or invokes another tool |
| MCP servers A and B both expose `search` | Default prefix generator | Distinct final names; no callback lost |
| Local and MCP both expose `search` | Un-namespaced local/remote | Collision caught on merged request |
| Permission revoked after discovery | Index still holds old name | Service denies at execution |
| Tool callback re-registered on deploy | Snapshot version differs | Index and resolver refresh; no first-wins |

When testing direct `ChatModel` with a two-callback collision, **do not trigger real side effects to prove the first callback wins**. Use fake callbacks returning distinct markers and constrain tool execution inside the harness. After fixing, the goal is that collisions **can never reach execution**.

### Verify Model-Proposed Names Against the Actual Callback Executed

With a fake model, you can construct an `AssistantMessage.ToolCall` with the target name and pass it through `ToolCallingManager` in a controlled flow, keeping matching `toolCallId`, arguments, `ToolResponseMessage`, and version-appropriate chat options. To reduce complexity, test the resolver and callback spies independently first, then run an end-to-end `ChatClient` integration test using your project's model stub.

Crucially, tests must assert **the exact callback instance invoked**, not just `finalAnswer.contains("CRM")`. A model can generate plausible text even after code called the wrong service.

## 19. Name Collisions Caused by Normalization and Length Limits

Some runtimes/providers restrict characters allowed in tool names. If your code or prefix generator normalizes names, originally distinct names can collide:

| Original Name | Normalized Result | Risk |
| --- | --- | --- |
| `crm-get-customer` | `crm_get_customer` | Collides with an already-existing `crm_get_customer` |
| `billing/search` | `billing_search` | Collides with an underscored name |
| Two very long names sharing a prefix | Identical string after truncation | Collision appears only after deployment |
| Two MCP servers both provide `search` | `search` / `alt_1_search` | Reordering servers changes exposed names without stable namespaces |
| Tool name embeds tenant ID | Thousands of names | High cardinality; catalog and metrics spiral out of control |

Therefore, uniqueness checks must run on **the final name sent to the model**, not merely Java method names or raw MCP tool names. Normalization must be deterministic, tested for collisions, and handle length bounds safely.

Never embed user IDs, tenant IDs, or resource IDs into tool names to dodge collisions. Tool names represent stable APIs/capabilities; tenant and resource scoping belong in `ToolContext` and policy, never per-user tool names.

## 20. ToolSearch and Caches: Same Name, Changed Callback

When using progressive tool discovery (such as `ToolSearchToolCallingAdvisor` in Spring AI 2.1), this sequence can happen:

1. A session indexed `billing_getCustomer` from MCP server version 1.
2. The server deploys version 2 changing its schema, URL, or implementation.
3. The callback registry updates, yet the session's tool-search index has not refreshed.
4. The model receives the old definition and builds arguments for the old schema.
5. The application resolves the current name and hits validation failures or mismatched execution semantics.

This is a **stale catalog/schema problem**, not strictly a duplicate name. Mitigations:

- Attach `catalogVersion`/`schemaFingerprint` and source provenance to snapshots.
- When MCP lists/schemas change, invalidate/rebuild session indexes or enforce versioned lazy refresh.
- Never resume a paused approval if the underlying callback semantics changed without re-checking.
- Block disabled or revoked tools immediately at execution time even if caches still list them.
- In multi-instance deployments, never evict the index on one JVM while leaving replicas stale.

Versioning, invalidation policies, and aliasing are **application design choices**, not guarantees automatically enforced by `ToolSearchToolCallingAdvisor` across every topology.

## 21. Security Check: Calling the Wrong Callback Is Worse Than a Wrong Answer

A collision can turn a safe read tool into a write tool when names resemble each other or a registrar returns the wrong callback. Enforce dedicated security boundaries:

- **Per-request/role tool allowlist:** never attach write callbacks to read-only requests.
- **Resolver fallback off:** never expand lookup across all callback beans when a name is absent from the request.
- **Service-level authorization:** verify `caller/action/resource/tenant` after the callback is selected.
- **MCP scoping:** connect only to approved servers/namespaces; filter sensitive tools from external sources.
- **Trusted tool-result provenance:** services/logs record which callback executed—never trust the model claiming "I called CRM."
- **Prevent exfiltration:** block callbacks from sending data to unapproved external URLs or recipients.
- **Audit:** record source/owner, tool name, tool-call ID, request/trace ID, policy decision, and side-effect outcome.
- **Idempotency:** if the wrong callback ran and the system retries, prevent duplicate side effects.
- **Secret-safe errors:** exception messages and tool results must never expose keys, internal paths, raw SQL, or PII.

One notable MCP detail: `ToolContextToMcpMetaConverter` can copy `ToolContext` entries into metadata sent to an MCP server. Never assume "excluded from model JSON arguments" means every `ToolContext` entry stays strictly inside your application trust boundary. Configure converter allowlists/redaction and forward only fields the MCP server genuinely needs—never forward authentication objects or credentials.

If production ever invokes the wrong callback, beyond fixing the name collision, reconcile business state, follow incident response policy, and rotate/revoke credentials if leakage is possible. Never just flush a cache and close the incident.

## 22. Observability: Identify the Exact Tool Without Exposing Data

Spring AI emits the Micrometer observation `spring.ai.tool` for callback execution. Use it to track tool names and latency. In multi-source systems, add boundary instrumentation:

~~~text
trace/span:
  requestId=...
  toolCallId=...
  requestedToolName=crm_getCustomer
  resolvedToolName=crm_getCustomer
  providerType=LOCAL
  sourceOwner=crm-service
  catalogVersion=catalog-43
  outcome=SUCCESS
~~~

This is an **illustrative log/trace schema**, not all built-in attributes. Keep `toolCallId`/request IDs inside access-controlled traces or audits rather than Prometheus metric tags. You may put `toolName` and `outcomeCode` into metrics when the tool catalog is bounded.

Whenever `requestedToolName != resolvedToolName`, investigate one of three causes: an explicit (approved) alias mapping, a custom resolver bug, or a stale registry. Never log full arguments just to prove the source; definition metadata and controlled test markers are enough.

When enabling `logging.level.org.springframework.ai=DEBUG` to investigate, keep the window bounded and verify data protection rules. Tool results, prompts, and headers may hold private data; keep content export options disabled unless approved with proper redaction.

## 23. Prioritized Fix Workflow by Severity

| Severity | Symptom | Priority Action |
| --- | --- | --- |
| **P0/P1 — Side effect or out-of-scope data** | Wrong refund/delete/admin tool ran or data leaked | Block callback in service, disable capability, revoke/rotate needed credentials, reconcile, and open incident |
| **P2 — Collision fails requests** | `IllegalStateException` before tool execution | Keep fail-closed behavior, namespace names, and add validation tests |
| **P2 — Resolver cannot find tool** | Tool call fails with not found | Check attached tools, fallback default, active prefixes, and versions |
| **P3 — Model picks suboptimal tool among unique names** | Wrong-tool selection, no collision | Improve descriptions, schemas, and golden routing tests; preserve policy |
| **P3 — MCP cache updates slowly** | New tools missing or removed tools still searchable | Refresh/invalidate indexes; check lifecycle and change notifications |

Distinguish "the model chose wrongly between two distinctly named tools" from "runtime mapped the same name to the wrong callback." The former requires better discovery, descriptions, and model evaluation; the latter requires fixing registry/resolution and usually carries higher security severity.

## 24. Checklist Before Concluding the Issue Is Resolved

- [ ] Identified the exact execution path (`ChatClient` vs. `ChatModel`/custom loop).
- [ ] Validated names on the **final merged tool set** after prefixing and normalization.
- [ ] Zero duplicate `ToolDefinition.name()` values exist within a single request.
- [ ] Tool names are namespaced by domain/owner, never by registration order.
- [ ] Local `@Tool` names and MCP tool names do not accidentally collide.
- [ ] Dedicated tests cover collisions between `defaultTools` and per-request `tools`.
- [ ] With low-level `ToolCallingChatOptions`, framework validation or an app uniqueness check runs before calling the model.
- [ ] `ToolCallbackResolver.resolve(name)` returns only exact matches, never closest-name guesses.
- [ ] Fallback remains disabled unless an approved requirement exists; services enforce permissions regardless.
- [ ] Verified prefix generators/filters for **legacy or modern MCP** respectively.
- [ ] Verified `ToolCallback` beans/`ToolCallbackProvider` instances register once with clear ownership.
- [ ] Handled stale session indexes/caches and schema versions after renames.
- [ ] Audits/traces record requested vs. resolved tool, owner, source, and execution outcome.
- [ ] Tool arguments, credentials, and raw `ToolContext` are never logged into metrics.
- [ ] Negative tests cover out-of-request tools, revoked tools, cross-tenant calls, and duplicate schemas.
- [ ] Tests verify fail-closed behavior before any side effect occurs.
- [ ] If a wrong callback ever ran, reconciled data/side effects and completed incident follow-up.
- [ ] Ran regression routing tests across two functionally similar sources.
- [ ] Rolled out via canary/rollback and confirmed all instances run the same catalog version.

## References

- [Spring AI 2.1 — Tool Calling: ToolCallback beans, tool resolution, local and MCP collisions](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — MCP Client Boot Starter: filtering and tool name prefix generation](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI — Tool Callback Resolver and fallback configuration](https://docs.spring.io/spring-ai/reference/api/tools.html#_tool_resolution)
- [Spring AI — ChatModel Tool Calling (low-level)](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — Tool Search Tool and session index](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI — Upgrade Notes, resolution fallback since 2.0.1](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Tool Calling Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)

**Conclusion:** duplicate tool names are an **identity and routing contract bug**, not something you fix by editing prompts. When multiple sources contribute `@Tool`/`ToolCallback`/MCP tools, assign stable namespaces, validate the final callback set, make resolvers fail closed, keep fallback off safely, enforce permissions in services, and test which exact callback executes. That prevents the system from ever letting a model propose one tool while silently running another.
