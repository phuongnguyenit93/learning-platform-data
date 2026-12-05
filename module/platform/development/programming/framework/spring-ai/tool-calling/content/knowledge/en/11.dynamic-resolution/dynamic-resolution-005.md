# Restricting Executable Tools Per Request

A Spring AI application can register dozens of tools as beans, `ToolCallback` instances, or MCP-backed tools. However, each user request should only be allowed to execute a set of tools matching the task and authenticated permissions. If every tool is exposed by default, the model can see unrelated capabilities; if name-based resolution is scoped too broadly, a tool call outside the request's list can still resolve a callback and run.

Spring AI provides multiple layers to control that scope: per-request callback selection, `ToolCallbackResolver` configuration, enabling or disabling resolution fallback, per-turn call limits, and manual orchestration of the tool calling loop when complex policies are required. These layers solve different problems. The tool list determines which callbacks can be selected; call limits prevent runaway loops; and application authorization determines whether the user is allowed to operate on a specific resource.

This article focuses on Spring AI 2.1.0. Always cross-check the documentation for your active release line because tool registration and resolution behavior changed compared to Spring AI 1.x.

## Distinguishing Visibility from Executability

Three questions must be answered separately:

1. **Which tools does the model see?** This is the set of `ToolDefinition` objects sent with the request.
2. **Which callbacks can Spring AI resolve and execute?** This is the set of callbacks `ToolCallingManager` is allowed to locate when receiving a tool call.
3. **Which actions is the current user authorized to perform?** This is decided by the application and business services at execution time.

These three sets are often related, not identical. For example, a callback bean can exist in the application context without being attached to a request. When resolution fallback is disabled, the model cannot execute that callback merely by guessing its name. When fallback is enabled, the callback can be resolved by name even if the request did not attach it. Even when a callback is attached, the service must still verify whether the user has permission to access the data.

| Control Layer | Question Answered | Spring AI or Application Mechanism |
|---|---|---|
| Per-request list | Which tools is this request allowed to use? | `ChatClient.prompt().tools(...)`, `ToolCallingChatOptions.toolCallbacks(...)`, or an application callback filter. |
| Name resolution | When the model requests a tool name, where is the callback found? | `ToolCallbackResolver` and resolution fallback. |
| Call limits | At most how many times can one tool or the whole turn be called? | `ToolCallingManager` tool call limits. |
| Authentication and authorization | Is the user permitted to read or modify this resource? | Security context, `ToolContext`, authorization service, and checks inside business services. |
| Operational limits | At most how much time, tokens, or resources can a request consume? | Timeouts, rate limits, concurrency limits, and application-managed budgets. |

Never substitute one layer for another. For instance, capping total tool calls does not stop a user from invoking a tool they lack permission to use; similarly, omitting a tool from the prompt does not replace service-level authorization checks.

## Selecting Callbacks Per Request with ChatClient

With `ChatClient`, `.defaultTools(...)` supplies tools for every request built from that client. `.tools(...)` adds tools for the current request. In Spring AI 2.1.0, `.tools(...)` does not replace the default list.

If you need an allowlist that truly differs per user or task, the simplest approach is creating a client without a broad default list and attaching only the callbacks selected by the application for each request.

```java
@Service
class SupportChatService {

    private final ChatClient chatClient;
    private final ToolPolicy toolPolicy;

    SupportChatService(ChatModel chatModel, ToolPolicy toolPolicy) {
        this.chatClient = ChatClient.builder(chatModel).build();
        this.toolPolicy = toolPolicy;
    }

    String answer(
            AuthenticatedUser user,
            String question,
            SupportIntent intent) {

        List<ToolCallback> allowedTools = toolPolicy.allowedToolsFor(user, intent);

        if (allowedTools.isEmpty()) {
            return chatClient.prompt()
                    .user(question)
                    .call()
                    .content();
        }

        Map<String, Object> context = Map.of(
                "userId", user.id(),
                "tenantId", user.tenantId()
        );

        return chatClient.prompt()
                .user(question)
                .tools(allowedTools)
                .toolContext(context)
                .call()
                .content();
    }
}
```

`ToolPolicy` is an application-built component. It determines the task and permissions from the authenticated identity, then returns the matching callbacks. Never extract tool names directly from user input and register them arbitrarily.

The example above intentionally omits `defaultTools(...)`. If the client already has default tools, `.tools(allowedTools)` appends to that list and the default tools still appear in the request. For a strict allowlist, avoid registering filtered tools as defaults; you can create separate clients per role group or manage the entire list at the request level.

If the allowlist is empty, take a chat path without tool calling. Do not rely on a default list containing sensitive tools and hope an empty request list removes them.

Also check the configuration of the underlying `ChatModel`. If the model has default `ToolCallingChatOptions.toolCallbacks(...)`, `ChatClient` request-level tools override that callback list when the request supplies a list. For the no-tool branch, use a model/client without default tool callbacks or explicitly configure an empty list using your release line's API; do not let a shared model silently carry over tools from another configuration.

### Selecting Tools by Role and Task

For example, a customer support application might divide tools as follows:

| User or Task | Tools That May Be Provided | Example Tools Not to Provide by Default |
|---|---|---|
| Customer viewing their own orders | `getMyOrderStatus`, `getShipmentTracking` | `refundOrder`, `changeAccountOwner` |
| Support agent looking up records | `searchCustomer`, `getOrderDetails`, `getShipmentTracking` | `deleteCustomer`, `issueRefund` without approval |
| Authorized refund specialist | `getOrderDetails`, `calculateRefund`, `requestRefundApproval` | Tenant admin or unrelated data-deletion tools |
| Reporting task | `aggregateOrderMetrics`, `exportApprovedReport` | Tools that update orders or customer profiles |

This is only an illustration of categorization. Actual permissions must come from the application's identity and policy systems, never inferred from user claims such as "I am an administrator."

## Selecting Callbacks Directly for ChatModel

When calling `ChatModel` directly, pass the callback list via `ToolCallingChatOptions.toolCallbacks(...)`. In Spring AI 2.x, the runtime list replaces the tool list in the model's default options. If you need an exact set for a request, construct that list before creating the `Prompt`.

```java
List<ToolCallback> allowedTools = toolPolicy.allowedToolsFor(user, intent);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(allowedTools)
        .toolContext(Map.of(
                "userId", user.id(),
                "tenantId", user.tenantId()
        ))
        .build();

Prompt prompt = new Prompt(question, options);
ChatResponse response = chatModel.call(prompt);
```

`ChatModel.call(...)` only sends tool definitions and returns a response containing tool calls if the model requests them. It does not execute callbacks or loop the conversation automatically. The application must use `ToolCallingManager` to execute tools and drive subsequent turns. When orchestrating manually, ensure every loop iteration keeps using the same allowlist and call limits.

## ToolCallbackResolver and Resolution Fallback

`ToolCallbackResolver` resolves a tool name into a callback:

```java
public interface ToolCallbackResolver {
    @Nullable
    ToolCallback resolve(String toolName);
}
```

In Spring AI 2.1.0's default configuration, `StaticToolCallbackResolver` is built from `ToolCallback` beans in the application context and tools supplied by `ToolCallbackProvider` (MCP providers follow separate registration rules to avoid eager enumeration). The resolver assists with looking up callbacks by name during execution.

Having a callback present in the resolver does not mean it is automatically sent to the model on every request. The deciding control is resolution fallback.

**Default in Spring AI 2.1.0:**

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

When fallback is disabled, only callbacks attached to the request can execute. If the model requests a name outside the request's callback set, `ToolCallingManager` will not use the global resolver to look up another tool automatically.

When enabled:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

a tool call absent from the request list can still be resolved by name via `ToolCallbackResolver` and executed. If the default resolver sees many callback beans, the effective execution scope can become broader than the allowlist the application sent to the model.

For a manually constructed `ToolCallingManager`, the corresponding option is:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .resolutionFallbackEnabled(false)
        .build();
```

Keep fallback disabled when the goal is restricting tools per request. Only enable it when the application has full control over the callback catalog the resolver can return and has appropriate execution policies in place.

### Notes When Upgrading from Spring AI 1.x

Do not copy old dynamic resolution examples verbatim into Spring AI 2.x. Spring AI 2.0 removed using `SpringBeanToolCallbackResolver` to resolve bare `Function`, `Supplier`, `Consumer`, or `BiFunction` beans via `toolNames(...)`; tools must be registered explicitly as `ToolCallback` instances. Since 2.0.1, fallback resolution for callback beans not attached to the request is also disabled by default. When upgrading, review where callbacks are registered and do not enable fallback merely to keep legacy examples running.

### The Resolver Is Not a Per-User Authorization Point

The `resolve(String toolName)` method accepts only the tool name. It receives no `Authentication`, `ToolContext`, tenant, or request ID. Therefore, a singleton resolver cannot tell who the current caller is from this signature alone.

If you need per-user dynamic resolution, determine permissions at the request layer before building the callback list, then attach the filtered list. If a special requirement forces resolution inside the execution loop, use a `ToolAdvisor` or orchestration layer that can access the request context and check policies before dispatching. Avoid using `ThreadLocal` to pass user/tenant info to a global resolver; that pattern easily breaks under asynchronous or concurrent execution.

You can replace `ToolCallbackResolver` with a custom bean to read a catalog from a database, classpath, or remote source. Even so, a custom resolver must still restrict callback sources and does not replace authorization inside callbacks/services. For per-request allowlists, the easiest approach to verify remains selecting callbacks before calling the model and keeping fallback off.

## Per-Turn Call Limits

An allowlist controls which tools can run. A model can still invoke the same tool repeatedly or emit many tool calls in a single turn. `DefaultToolCallingManager` enforces call limits to protect the application from excessive loops.

In Spring AI 2.1.0, the defaults are:

| Limit | Default | Meaning |
|---|---:|---|
| Max calls per tool in a turn | 40 | Prevents a single tool from being called too many times repeatedly. |
| Max total tool calls in a turn | 150 | Caps the total number of calls across all tools. |
| Behavior when limit exceeded | `THROW` | Throws `ToolCallLimitExceededException` by default. |

These can be configured via Spring Boot properties:

```properties
# Default per-tool limit in a turn
spring.ai.tools.limits.max-calls-per-tool-default=8

# Specific limit for the search tool
spring.ai.tools.limits.max-calls-per-tool.searchOrders=3

# Maximum total tool calls in a turn
spring.ai.tools.limits.max-total-tool-calls=12

# THROW or RETURN_ERROR_RESPONSE
spring.ai.tools.limits.on-limit-exceeded=RETURN_ERROR_RESPONSE
```

Tool names in per-tool properties must match the names published in `ToolDefinition`. You can configure `spring.ai.tools.limits.excluded-tools` to exempt specific tool names, but only when there is a clear justification. A value of `-1` disables the corresponding limit; avoid disabling safeguards arbitrarily in production.

### Configuring via ToolCallingManager

When building the manager programmatically, you can configure the same limits:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxCallsPerTool("searchOrders", 3)
        .maxTotalToolCalls(12)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

The builder also provides methods to exclude a tool from limits or disable limits altogether. Prefer explicit bounds rather than disabling the protection mechanism entirely.

### Counting Scope Is One Conversation Turn

Limits are counted from the last `UserMessage` in the current turn. `ToolResponseMessage` entries from earlier turns stored in history do not increment the current turn's counters. The manager recomputes counts from the conversation instructions on every execution rather than holding shared counters on the manager instance.

This means the built-in limits are not per-user daily quotas, not per-minute rate limits, and not session-wide cost caps. If your product needs per-user, per-tenant, daily, or monthly quotas, add dedicated counters and policies at the application layer.

### When a Limit Is Exceeded

With `THROW`, `DefaultToolCallingManager` throws `ToolCallLimitExceededException`. When running through `ToolCallingAdvisor`, the advisor catches the exception and returns a response indicating the limit was exceeded; previously executed results in the batch are preserved in partial-responses metadata.

With `RETURN_ERROR_RESPONSE`, the manager skips the over-limit call and creates an error tool response so the model knows the limit has been reached. The model can then continue responding with the information it already has. When calling `ToolCallingManager.executeToolCalls(...)` directly, this option likewise represents the limit breach as a tool result.

Choose `THROW` when the caller needs to halt the flow and handle the error at the application layer. Choose `RETURN_ERROR_RESPONSE` when you want the model to recognize it must stop issuing calls and compose an appropriate answer. Either way, log call counts and limit breaches.

## Combining Allowlists with ToolContext and Authorization

After selecting callbacks, pass authenticated identity and tenant via `ToolContext`. The context is never sent to the model as JSON arguments; it goes only to the callback at execution time.

```java
Map<String, Object> toolContext = Map.of(
        "userId", authenticatedUser.id(),
        "tenantId", authenticatedUser.tenantId(),
        "requestId", requestId
);

return chatClient.prompt()
        .user(question)
        .tools(allowedTools)
        .toolContext(toolContext)
        .call()
        .content();
```

Inside the callback or service, check permissions on the specific resource:

```java
@Tool(description = "Look up order status belonging to the current account")
public OrderStatusView getMyOrderStatus(
        @ToolParam(description = "System-issued order ID") String orderId,
        ToolContext toolContext) {

    String userId = requireString(toolContext, "userId");
    String tenantId = requireString(toolContext, "tenantId");

    return orderQueryService.findStatusForUserAndTenant(
            orderId,
            userId,
            tenantId
    );
}
```

The helper and service in the example belong to the application. `ToolContext` only carries data for verification; it does not authenticate identity or grant permissions itself. The service must deny access if the order does not belong to the user/tenant or if the business state forbids the action.

For data-writing tools, also add confirmation for critical actions, current-state validation, idempotency keys, audit logs, and timeouts. A callback being on the allowlist only means the request is permitted to ask for that tool; it does not guarantee that every argument generated by the model is valid.

## Large Catalogs: Tool Search and Progressive Disclosure

When an application has dozens or hundreds of tools, sending every schema on every request bloats context, increases token cost, and raises the risk of the model picking the wrong tool. Spring AI provides `ToolSearchToolCallingAdvisor` to implement progressive tool disclosure: index the tool catalog, include a search tool in the request, and inject only discovered tools into subsequent turns.

You can enable this advisor via configuration:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
```

Tool search helps the model discover the right tools and reduces the number of schemas sent per turn. However, finding a tool does not mean the user is authorized to execute it. Build catalog/search indexes per permission group or ensure selection and execution still enforce policies. Never put sensitive tools into a shared catalog and treat search results as an authorization boundary.

If you need dynamic conditions between turns, approval before destructive operations, budget limits, or per-request remote tool sources, you can extend `ToolCallingAdvisor`. The advisor exposes hooks before/after each turn to alter the tool set, evaluate conditions, or stop the loop. For straightforward cases, a per-request allowlist with fallback disabled is easier to test than a custom loop.

## When You Need to Control the Tool Calling Loop Manually

`ChatClient` registers `ToolCallingAdvisor` automatically and manages the loop by default. If you want to inspect each tool call before execution, disable auto-registration for a request with:

```java
.advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
```

The caller then checks `ChatResponse.hasToolCalls()`, calls `ToolCallingManager.executeToolCalls(...)`, and decides whether to send another turn. This lets you insert approval steps or policy checks between turns, though the application must manage conversation history, the allowlist, iteration limits, and observability itself.

When controlling the loop manually, check each tool name against the allowlist right before dispatching. Do not validate only at request start while keeping a global callback list that could mutate mid-loop.

## Testing Per-Request Tool Restrictions

Test both the list of tools sent to the model and which callbacks can actually execute. A correct final answer does not prove the allowlist works properly.

| Scenario | What to Verify |
|---|---|
| User A only has order-view permission | Request receives only order lookup callbacks; no refund callback. |
| User B has refund permission | Refund callback is added only after policy confirms authorization. |
| Request adds `.tools(...)` to a client with defaults | Verify runtime tools are appended; defaults remain present. |
| Client has no defaults and request passes allowlist | Model sees only the callbacks selected for the request. |
| Tool bean exists but is not attached to request, fallback off | Tool call to that name is not executed via global resolver. |
| Tool bean exists but is not attached to request, fallback on | Verify callback can be resolved by name; confirm this is permitted behavior. |
| One tool is called past its limit | Manager applies `THROW` or `RETURN_ERROR_RESPONSE` as configured. |
| Total tool calls exceed limit | Loop stops or returns a tool error per policy. |
| Two concurrent requests from two tenants | Each callback receives only its own request's context. |
| Tool search returns a sensitive tool | Policy still blocks execution if the user lacks permission. |
| Model sends a tool name not in allowlist | Callback does not execute; rejection event is safely recorded. |

Extract tool selection logic into a `ToolPolicy` or service with unit tests. Test across different roles, tenants, resource states, and tasks. Integration tests should verify the final callback list, fallback behavior, call limits, and accurate context propagation.

## Hands-On Exercise

Build a customer support endpoint with two roles:

1. Create `customerTools` containing `getMyOrderStatus` and `getShipmentTracking`.
2. Create `supportAgentTools` containing `searchCustomer`, `getOrderDetails`, and `requestRefundApproval`.
3. Implement `ToolPolicy.allowedToolsFor(user, intent)` to return a callback list based on authenticated permissions.
4. Build a `ChatClient` with no default tools and attach the allowlist via `.tools(...)` on each request.
5. Pass `userId`, `tenantId`, and `requestId` through `ToolContext`; enforce authorization inside the service.
6. Keep `spring.ai.tools.resolution.fallback.enabled=false`, then test enabling it in a test environment to observe the difference.
7. Configure a maximum of 3 calls for `searchCustomer` and 8 total calls per turn.
8. Test a prompt that causes the model to repeat tool calls; verify the limit halts the loop properly.
9. Run two concurrent requests from two tenants and verify there is no callback/context leakage.

You are done when you can demonstrate that the tool set is chosen per user and task, callbacks outside the allowlist never execute, services reject unauthorized access, and loops stop when limits are exceeded.

## Pre-Deployment Checklist

- [ ] Identified the minimum set of tools needed for each request type.
- [ ] Sensitive tools are not registered as defaults on shared clients unless required.
- [ ] Allowlists are derived from authenticated identity and policy, never from user-supplied tool names.
- [ ] `ChatClient` has no out-of-scope default tools when a strict allowlist is needed.
- [ ] Understood that `.tools(...)` appends to `.defaultTools(...)` in Spring AI 2.1.0.
- [ ] `spring.ai.tools.resolution.fallback.enabled` is kept `false` unless an explicit policy requires it.
- [ ] If using a custom resolver, tightly scoped the callback catalog it can return.
- [ ] Every callback/service checks resource permissions by user and tenant.
- [ ] `ToolContext` is constructed per request with no shared mutable state.
- [ ] Per-tool and total-turn call limits are configured.
- [ ] Application-layer quotas per user/tenant exist if the product requires longer-term limits.
- [ ] Timeouts, rate limits, concurrency limits, and input/output size caps are in place.
- [ ] Tool search serves only discovery; policy still enforces execution permissions.
- [ ] Tests cover allowlist, fallback, context, authorization, and tool call limits.

Restricting tools per request is a layered policy: select the right callbacks for the request, prevent the resolver from widening the list unexpectedly, bound call counts, and enforce authorization where business logic executes. When these four layers are verified independently, an application can grow its tool catalog while preserving tight per-request execution boundaries.

## References

- [Spring AI 2.1.0 – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
