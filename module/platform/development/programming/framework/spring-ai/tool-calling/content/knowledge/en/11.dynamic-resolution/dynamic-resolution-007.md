# Handling Unknown Names, Duplicate Names, and Revoked Tools

When the model sends a tool call, the application must map the tool name in the request to an executable `ToolCallback`. This process is called tool resolution. A name might not exist, two callbacks might share the same name, or a tool that was previously published might have been disabled or revoked.

These situations must be handled as part of the execution boundary. The name sent by the model is just input data; it does not prove that the tool exists, is active, or that the caller is permitted to use it. The application must resolve names against a trusted registry, detect conflicts before execution, and check both status and permissions right when the callback runs.

In the `SPRING_AI_TOOL_CALLING` module, Spring AI provides `ToolCallbackResolver` to resolve callbacks by name. `ToolCallingManager` uses the resolver while orchestrating tool calls. In Spring AI 2.x, the fallback mechanism to run a tool present in the resolver but not attached to the request is disabled by default. This is an important safeguard that keeps each request's tool set explicitly controlled.

After this lesson, you can:

- Explain the role of `ToolCallbackResolver` and how tool names are resolved.
- Handle nonexistent or renamed tool names without guessing substitute tools.
- Detect duplicate names within a callback set and across multiple tool sources.
- Revoke tools in a registry and block stale callbacks already attached to a request.
- Configure resolution fallback following fail-closed principles.
- Test unknown names, duplicate names, stale callbacks, and execution permissions.

## 1. Where Does Name Resolution Fit in the Tool Calling Loop?

The model receives the list of tool definitions published by the application. When it needs a tool, it returns a tool call containing a name and arguments. The application looks up the callback by name, passes the arguments to the callback, executes the service, and sends the result back to the model or caller depending on metadata.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Application
    participant M as Model
    participant TCM as ToolCallingManager
    participant R as ToolCallbackResolver
    participant CB as ToolCallback
    participant S as Business Service

    U->>A: Business request
    A->>M: Prompt + tool definition set
    M-->>A: ToolCall(name, arguments)
    A->>TCM: Orchestrate tool call
    TCM->>TCM: Search callbacks attached to request
    alt Not in request and fallback enabled
        TCM->>R: resolve(name)
        R-->>TCM: Callback or null
    end
    TCM->>TCM: Validate callback and execution policy
    TCM->>CB: call(arguments, context)
    CB->>S: Perform business operation
    S-->>CB: Result or error
    CB-->>TCM: Tool result
    TCM-->>A: Orchestration result
    A->>M: Tool response (if continuing loop)
    M-->>A: Final answer
    A-->>U: Response
```

`ToolCallbackResolver` is responsible for mapping a name to a callback. It does not replace selecting tools per request, authenticating users, or checking resource permissions. Those responsibilities belong to the application and business services.

## 2. How Does `ToolCallbackResolver` Work?

In Spring AI, the interface has a simple contract:

```java
package org.springframework.ai.tool.resolution;

import org.springframework.ai.tool.ToolCallback;

public interface ToolCallbackResolver {
    // Returns null if the name cannot be resolved.
    ToolCallback resolve(String toolName);
}
```

`resolve` takes a tool name and returns the corresponding `ToolCallback`. If no callback is found, or if the application decides that name must not be resolved, the resolver returns `null`.

In Spring Boot auto-configuration, the default `StaticToolCallbackResolver` is created from beans of type `ToolCallback` in the application context and tools supplied by `ToolCallbackProvider` (MCP providers are handled separately to avoid making network calls to list tools at startup). If lookup against a database registry, remote source, or dynamic state is needed, the application can supply its own `ToolCallbackResolver` implementation.

Example of a registry storing callbacks along with active status:

```java
public record ToolRegistration(
    String name,
    String version,
    boolean active,
    ToolCallback callback
) {}

public interface ToolRegistry {
    Optional<ToolRegistration> findByCanonicalName(String name);
}
```

The resolver returns only active callbacks:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.resolution.ToolCallbackResolver;
import org.springframework.stereotype.Component;

@Component
public class ActiveToolCallbackResolver implements ToolCallbackResolver {

    private final ToolRegistry toolRegistry;

    public ActiveToolCallbackResolver(ToolRegistry toolRegistry) {
        this.toolRegistry = toolRegistry;
    }

    @Override
    public ToolCallback resolve(String toolName) {
        return toolRegistry.findByCanonicalName(toolName)
            .filter(ToolRegistration::active)
            .map(ToolRegistration::callback)
            .orElse(null);
    }
}
```

This example assumes the registry looks up records by exact canonical name. Never perform fuzzy matching or pick a similar-looking name automatically. If `lookup_inventory` does not exist, never silently substitute `lookup_order` or another tool.

`ToolCallbackResolver` receives only `toolName`, not the principal or `ToolContext`. Thus, the resolver is suitable for checking whether a tool exists and is active at the registry level. Whether a specific caller is permitted to use the tool must still be verified in application policies and inside the callback/service at execution time.

## 3. Nonexistent Tool Names

An unresolvable name can appear for several reasons:

- The model hallucinates a name not present in the supplied tool set.
- The name is misspelled or differs in letter casing.
- The tool was renamed or removed from the registry.
- Old prompts or conversation history still contain tool calls referencing a previous name.
- The callback was not registered for the current request.
- The tool was revoked or disabled while a conversation was in progress.

When `resolve(name)` returns `null`, the application should treat it as an unmapped request. Do not fall back to a default callback, do not pick the first callback with a close name, and do not substitute an action with a similar effect.

Errors can be categorized in internal logs:

| Status | Meaning | Handling Approach |
|---|---|---|
| `UNKNOWN` | Name was never registered | Reject resolution and record the requested name |
| `RENAMED` | Old name has a replacement record | Support only explicit, time-bound aliases with compatibility checks |
| `NOT_ATTACHED` | Tool exists in registry but is not in request | Reject if fallback is off or request is not permitted |
| `DISABLED` | Tool exists but is temporarily paused | Do not return an executable callback |
| `REVOKED` | Permission or registration has been revoked | Reject and retain revocation trace |

Messages returned to the model or user should be safe, such as "The requested tool is currently unavailable." Do not expose internal tool lists, registry configuration, or sensitive details such as another tenant owning that tool. Internal logs can store detailed status codes for operations and investigation.

Never use fuzzy matching to auto-correct tool names. If an old name must remain supported during a transition period, declare an explicit alias in the registry mapped to an approved callback with an expiration date. Aliases must never bypass permission policies or point to a tool with different side effects.

## 4. What Do Duplicate Names Cause?

A tool name is the identifier used to map a tool call to a callback. Within a single tool set supplied to the model, every name must be unique. If two callbacks share a name yet perform different actions, the application can invoke the wrong service or cause unintended side effects.

For example, two sources both declare `search`:

```text
Local ProductTools.search       -> search products
Remote CRM server search        -> search customers
```

The model sees only the name `search`. It has no way to distinguish the two callbacks if the application includes both in the same set without renaming.

Use namespaced names reflecting business domain and action:

```text
catalog.search_products
crm.search_customers
inventory.lookup_stock
orders.lookup_delivery_status
```

Names must be stable, unique, and reflect their scope accurately. When combining tools from multiple modules or MCP servers, check for collisions after merging all sources.

## 5. Where Does Spring AI Detect Duplicate Names?

In Spring AI 2.1.0, several different layers perform checks:

- When `MethodToolCallbackProvider` builds callbacks from multiple tool objects and detects duplicate names, it throws `IllegalArgumentException`.
- `ChatClient` validates the merged callback set from `.tools(...)` and `.defaultTools(...)`; if two callbacks share a name, the request fails with `IllegalStateException`.
- If calling `ChatModel.call()`/`.stream()` directly or building a custom orchestration loop with `ToolCallingChatOptions`, list validation does not run automatically on every path. When validation is skipped, name-based lookup may silently pick the first matching callback in the list without raising an error.

Therefore, if you assemble callback lists manually or manage the loop yourself, check uniqueness before sending tool definitions to the model. On APIs that support it, invoke `ToolCallingChatOptions.validateToolCallbacks(...)` on the merged list before calling the model.

For MCP, `DefaultMcpToolNamePrefixGenerator` can add prefixes to avoid collisions across multiple MCP connections. This mechanism is unaware of local `@Tool` methods in your application. If a local tool and an MCP tool share a name, rename one side or filter the MCP tools before merging. When orchestrating outside `ChatClient`, do not rely on MCP prefixing to replace whole-list validation.

## 6. Checking for Duplicate Names Before Registration

You can write a simple validation check for a callback list before supplying it:

```java
public static void assertUniqueToolNames(List<ToolCallback> callbacks) {
    Map<String, Long> counts = callbacks.stream()
        .collect(Collectors.groupingBy(
            callback -> callback.getToolDefinition().name(),
            Collectors.counting()
        ));

    List<String> duplicates = counts.entrySet().stream()
        .filter(entry -> entry.getValue() > 1)
        .map(Map.Entry::getKey)
        .sorted()
        .toList();

    if (!duplicates.isEmpty()) {
        throw new IllegalArgumentException(
            "Duplicate tool names: " + String.join(", ", duplicates)
        );
    }
}
```

This check should run after merging default callbacks, prompt-level callbacks, and provider callbacks. Checking each group individually can miss collisions across groups.

If a duplicate occurs because the same callback was accidentally added twice, fix the registration site. If two genuinely distinct tools collide, namespace them. Never resolve conflicts by silently keeping the first or last callback.

## 7. Revoked or Suspended Tools

Tool revocation is a registry state change after a tool has already been registered. For example:

- An administrator disables a broken integration.
- A provider revokes credentials or an MCP connection.
- A dangerous tool is disabled following a security alert.
- A user or tenant loses permission to use a feature.
- An older tool version is retired due to a business bug.

You can model the registration lifecycle using explicit states:

```text
REGISTERED -> ACTIVE -> DISABLED -> REVOKED
                    \-> SUSPENDED
ACTIVE -> RETIRED
```

Meanings:

- `ACTIVE`: allowed to be included in tool sets and executable after permission checks.
- `DISABLED` or `SUSPENDED`: temporarily paused; neither advertised nor resolved to an executable callback.
- `REVOKED`: permission or registration has been revoked; all execution paths must reject it.
- `RETIRED`: an old version is no longer used; old names or versions must be blocked according to transition policy.

The resolver can check for `ACTIVE` status during lookup. However, that alone is not enough to immediately revoke a callback already attached to a prompt before the status changed.

## 8. Why Re-Verify Immediately Before Execution?

Consider this sequence:

1. The application checks that `inventory.lookup` is active.
2. The application sends the tool schema to the model.
3. An administrator revokes the tool.
4. The model returns a tool call constructed from the old schema.
5. The stale callback is still in the request's callback list.

If the application checks status only when building the list or invoking the resolver, the callback already attached to the request can still run. Along that path, the resolver may not be called again.

Therefore, place an execution guard immediately before the business action. You can wrap the callback in a `ToolCallback` that checks status and permissions before delegating:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;

final class GuardedToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final ToolExecutionPolicy executionPolicy;

    GuardedToolCallback(
            ToolCallback delegate,
            ToolExecutionPolicy executionPolicy) {
        this.delegate = delegate;
        this.executionPolicy = executionPolicy;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        executionPolicy.requireActive(
            delegate.getToolDefinition().name()
        );
        return delegate.call(toolInput);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        executionPolicy.requireActiveAndAuthorized(
            delegate.getToolDefinition().name(), toolContext
        );
        return delegate.call(toolInput, toolContext);
    }
}
```

`ToolExecutionPolicy` is an application-defined component. It checks current status, principal, tenant, and resource permissions. Register this wrapper in place of the raw callback across executable paths. If the business service itself serves as the primary security boundary, placing status and permission checks in the service also protects call paths that bypass Spring AI.

For the `call(String)` overload that receives no `ToolContext`, the policy must obtain the principal from the server-side security context or an equivalent trusted source. Never infer identity or permissions from JSON arguments.

For operations with side effects, checks should happen as close as possible to writing data or calling external systems. If revocation must take effect even mid-request, the service needs to verify status inside the transaction or at an appropriate commit point. An operation that already completed before revocation took effect cannot be undone automatically; a compensating workflow is needed if business rules require it.

## 9. Resolution Fallback and the Fail-Closed Principle

Spring AI supports resolving callbacks by name via `ToolCallbackResolver`. However, in Spring AI 2.x, allowing execution of callbacks known to the resolver yet not attached to the request requires enabling resolution fallback.

**Default value: `false`.**

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

When fallback is disabled, only tools attached to the request via `.tools(...)`, `.defaultTools(...)`, or matching options can execute in that request. The resolver can still be used by `ToolCallingManager`, but entries in the registry do not automatically become executable privileges for every request.

If enabled:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

a tool call requesting a name not attached to the request can be resolved from the resolver and executed. In that case, every tool the resolver can return becomes callable if the model emits the right name, including high-risk or destructive tools.

Enable fallback only when the application fully controls the registry and every callback independently enforces authorization at execution time. Do not use fallback as a shortcut to skip selecting tool sets per request. For systems with per-user or per-tenant permissions, keeping fallback disabled usually makes the security model far easier to verify.

If building `ToolCallingManager` manually, the same setting is configured via its builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .toolCallbackResolver(toolCallbackResolver)
    .resolutionFallbackEnabled(false)
    .build();
```

## 10. Spring AI 1.x vs. 2.x

Do not confuse `ToolCallbackResolver` with the legacy mechanism based on functional interface bean names.

| Version | Related Mechanism | Notes |
|---|---|---|
| Spring AI 1.x | `SpringBeanToolCallbackResolver` and `toolNames(...)` could resolve `Function`, `Supplier`, `Consumer`, or `BiFunction` beans by name | This was the 1.x dynamic registration-by-name approach |
| Spring AI 2.0+ | `SpringBeanToolCallbackResolver` and `toolNames()` were removed | Register explicit `ToolCallback` instances or objects with `@Tool` |
| Spring AI 2.x | `ToolCallbackResolver` still exists for name-based resolution | Resolution fallback is off by default; enable explicitly only if truly needed |

The current configuration pattern for function tools is creating a `ToolCallback` bean using `FunctionToolCallback.builder(...)`, then registering it on prompts via `.tools(callback)` or as defaults via `.defaultTools(callback)`. Do not write new 2.x code relying on `toolNames("beanName")` or assuming a bare `Function` bean automatically becomes a named callback.

## 11. Dynamic Registries, Caching, and Revocation

When tool lists come from a database or management system, registries often need caching to reduce lookup overhead. Caching improves speed but creates a stale-data window when a tool is disabled or revoked.

A practical design should include:

- A unique canonical name and a stable internal ID for each tool.
- A version or generation to distinguish updated definitions.
- Status values `ACTIVE`, `DISABLED`, `REVOKED`, or `RETIRED`.
- Change timestamp and actor for auditing.
- A cache with an explicit TTL and invalidation mechanism on status changes.
- An execution guard checking the latest status before business side effects.

When receiving a revocation event, evict the entry from the cache or mark a tombstone. Do not delete all trace of the name immediately if older conversations might replay tool calls with that name. A tombstone lets the application recognize it as a revoked tool rather than treating it as an unknown new name.

Do not immediately reuse an old name for a different action. If `orders.cancel` was revoked, never reassign that same name to a callback with a different meaning. Use a new name or version to prevent old tool calls from being interpreted as a new action.

If the registry or policy store becomes unreachable, the safe choice is denying execution of sensitive tools. Never trust an expired or unverified stale cache indefinitely to keep running a callback that may have been revoked.

## 12. Logging and Safe Error Responses

When resolution fails or a callback is denied, logs should capture sufficient operational detail without storing secrets:

- The requested tool name and the canonical name after validation.
- The resolution outcome: `UNKNOWN`, `DUPLICATE`, `NOT_ATTACHED`, `DISABLED`, `REVOKED`, or `DENIED`.
- Request/correlation ID and authenticated principal (using IDs compliant with logging policy).
- Registry and callback version/generation.
- Timestamp, duration, and invocation source (local, MCP, or provider).
- Execution outcome or categorized error code.

Never write access tokens, passwords, secrets, full personal data, or sensitive arguments to default logs. Spring AI provides logging and Micrometer observations for tool calling; before enabling argument/result observation, review sensitive data exposure and retention policies.

Responses returned to the model should be concise and omit internal details. For example:

```json
{
  "status": "unavailable",
  "message": "The requested tool is currently unavailable. Please continue without performing this operation."
}
```

This is an illustrative application-defined format, not a mandatory Spring AI response schema. If using the default exception processor, messages from a `RuntimeException` may be forwarded back to the model. Use sanitized, categorized messages, or configure the processor to propagate errors to the caller when appropriate. Never return stack traces, SQL statements, or resolver internals to the model.

## 13. Testing Unknown, Duplicate, and Revoked Cases

These cases should be tested separately because they occur at different points in the tool lifecycle.

| Test Case | Setup | Expected Result |
|---|---|---|
| Unregistered name | Resolver receives `unknown_tool` | Returns `null`; no callback executes |
| Wrong letter casing | Registry only has `lookup_inventory` | Does not auto-rename; rejects resolution |
| Name in registry but not attached to request | Resolution fallback disabled | Callback does not execute |
| Name in resolver with fallback enabled | Resolver returns an active callback | Executes only if execution policy permits |
| Two callbacks with same name | Merge list before calling model | Validation fails before sending request |
| Two `@Tool` objects produce duplicate names | Use `MethodToolCallbackProvider` | Provider creation fails with an error |
| Local name collides with MCP name | Merge local and remote callbacks | Namespace or filter duplicate source |
| Callback revoked before prompt creation | Registry marks `REVOKED` | Not published and not resolved |
| Callback revoked after schema was sent | Request still holds stale callback | Execution guard rejects before calling service |
| Cache has not received revocation event | Cache holds old generation | Execution guard reads fresh status and rejects |
| Registry unavailable | Cannot verify status | Fail-closed for sensitive tools |

One critical test is revoking a tool between two moments: after the model has received the schema, yet before the callback is invoked. Testing only the resolver prior to prompt creation will miss that a stale callback can still execute.

For tools with side effects, add race-condition tests: a request begins executing concurrently with a revocation command. Define the operation's linearization point—the moment the service accepts authorization and commits the action—so it is clear which operations are permitted to complete.

## 14. Pre-Production Checklist for Dynamic Resolvers

- Tool names are normalized, unique, and do not change meaning across versions.
- Unknown names return an unresolved state; no fuzzy matching.
- Duplicate names are detected on the final list after merging all sources.
- Resolution fallback stays disabled unless explicitly required and the registry is fully controlled.
- The resolver is not used for principal-based authorization since its signature receives only the name.
- The callback or service checks revocation status immediately before execution.
- Permissions are verified by principal, tenant, and target resource.
- Caches have TTL/invalidation; sensitive execution paths do not trust stale caches indefinitely.
- Old names after revocation retain tombstones or time-bound alias policies.
- Logs record decision codes and correlation IDs without leaking secrets or sensitive data.
- Tests cover unknown, duplicate, revoked-after-prompt, stale cache, and registry outage cases.

## 15. Takeaways

- `ToolCallbackResolver.resolve(name)` maps a name to a callback; it returns `null` when unresolvable.
- A nonexistent name must never be silently replaced with a similar tool.
- Tool names must be unique across the entire merged callback set. Use namespaces to prevent collisions across modules and MCP sources.
- Spring AI 2.x executes only tools attached to the request by default; resolution fallback must be explicitly enabled to resolve callbacks outside the request.
- The resolver receives no principal, so it cannot replace per-user or per-tenant policies.
- Registry revocation alone is insufficient if an old callback is already attached to a prompt. An execution guard is needed in the callback or service.
- Caches and conversation history can retain old names; use versions, tombstones, and execution-time status checks.

When building dynamic resolution, assign one canonical name per tool, check for collisions on the merged set, return only active callbacks, and keep fallback disabled unless needed. Before every business action, the callback/service must verify current status and permissions so stale tool calls or model-generated names cannot bypass application policy.

## References

- [Spring AI 2.1.0 — Tool Calling and Tool Resolution](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI API — ToolCallbackResolver](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/resolution/ToolCallbackResolver.html)
