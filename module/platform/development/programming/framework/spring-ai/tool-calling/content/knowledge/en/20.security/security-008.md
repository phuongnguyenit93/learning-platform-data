# Assessing the Impact of Default Tools and Resolution Fallback

Spring AI has two mechanisms that are easily confused when controlling tools: **default tools** and **resolution fallback**. `defaultTools(...)` determines which tools are attached to every request of a `ChatClient` and sent to the model. `ToolCallbackResolver` together with resolution fallback determines whether the application can look up and execute a callback by name even when that callback was not attached to the current request.

These two mechanisms create two distinct ways execution scope can expand. A sensitive tool placed in `defaultTools` is supplied to every request from that client. A tool omitted from a request can still be invoked if resolution fallback is enabled and the resolver finds the tool name. Therefore, inspecting only the tool list sent to the model is insufficient to assess execution permissions.

In Spring AI 2.1.0, resolution fallback defaults to `false`. Since 2.0.1, tools attached to the request are the only tools permitted to execute by default. Enabling fallback restores lookup against the application-wide resolver; if the resolver holds broad callbacks, a tool unintended for a request becomes callable whenever the model emits its exact name.

After this lesson, you will be able to:

- Distinguish tools advertised via `defaultTools` from callbacks resolvable via the resolver.
- Understand how `ChatClient.defaultTools(...)` and request-level `.tools(...)` combine.
- Understand how the default `ToolCallbackResolver` collects callbacks from the Spring context.
- Assess the security impact of `spring.ai.tools.resolution.fallback.enabled`.
- Design an allowlisted resolver and select tools by verified permissions.
- Distinguish precedence in `ChatClient` from direct `ChatModel` calls.
- Test both the tool list sent to the model and the callbacks that can actually execute.

## 1. Two Mechanisms, Two Different Questions

When a request invokes `ChatClient`, there are two questions to answer:

1. **Which tools does the model know about?** This is the set of tool definitions attached to the request via `defaultTools(...)` and `.tools(...)`.
2. **Which callbacks can the application execute when receiving a tool call?** This is the callback set present in the request, plus any callback found through `ToolCallbackResolver` if resolution fallback is enabled.

| Mechanism | Component | Impact |
| --- | --- | --- |
| Default tools | `ChatClient.Builder.defaultTools(...)` | Attaches tools to every request built from that builder; tool definitions are sent to the model. |
| Request tools | `ChatClient` request `.tools(...)` | Adds tools for the current request; in `ChatClient`, it adds to default tools. |
| Tool resolver | `ToolCallbackResolver` | Looks up callbacks by tool name. The default implementation is backed by callback beans and providers in the Spring context. |
| Resolution fallback | `spring.ai.tools.resolution.fallback.enabled` | Allows `ToolCallingManager` to resolve and execute a callback absent from the request via the resolver. |

Default tools widen **the tool set supplied to every request**. Fallback widens **the callback set executable outside the request**. Disabling fallback does not remove tools attached to the request; keeping sensitive tools out of default tools is also insufficient if global fallback remains enabled.

## 2. Default Tools in ChatClient

`ChatClient.Builder.defaultTools(...)` registers shared tools for every request created from that builder. You can pass objects with `@Tool` methods, `ToolCallback`, `ToolCallbackProvider`, arrays, or collections of these.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(currentTimeTool, publicCatalogLookupTool)
        .build();
```

Every request from `chatClient` includes `currentTimeTool` and `publicCatalogLookupTool` in its tool list. This is convenient for safe, genuinely shared capabilities such as fetching the current time or looking up a public catalog.

Do not place tools that mutate data, send notifications, delete resources, approve workflows, or administer systems in the default set merely because they are used on a few screens. Default tools are shared across all requests from the same builder, even requests with no matching business need.

### Request-Level Tools Are Additive, Not Replacing Default Tools

In Spring AI 2.1.0, `.tools(...)` on a `ChatClient` request adds tools to the default set:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(currentTimeTool)
        .build();

String answer = chatClient.prompt()
        .user("Look up order ORD-42")
        .tools(orderLookupTool)
        .call()
        .content();
```

This request provides both `currentTimeTool` and `orderLookupTool` to the model. `.tools(orderLookupTool)` does not remove `currentTimeTool` from the default set.

| ChatClient configuration | Tool definitions sent to the model |
| --- | --- |
| Only `defaultTools(a, b)` | `a`, `b` on every request from the client |
| Only request `.tools(a, b)` | `a`, `b` on that request |
| `defaultTools(a)` and request `.tools(b)` | `a` and `b` |
| `defaultTools(a, b)` and request `.tools(c)` | `a`, `b`, `c` |

Security consequence: you cannot use `.tools(allowedForThisUser)` to narrow a default set that already includes administrative tools. When request groups require different capabilities, keep the default client restricted to safe shared tools or create separate clients with explicitly controlled default sets.

## 3. A ToolCallback Bean Does Not Automatically Become a Default Tool

A `ToolCallback` bean can be injected and passed explicitly per request:

```java
@Configuration(proxyBeanMethods = false)
class OrderToolConfiguration {

    @Bean
    ToolCallback orderLookupTool(OrderQueryService orderQueryService) {
        return FunctionToolCallback
                .builder("lookup_order", orderQueryService::lookup)
                .description("Look up an order by order ID")
                .inputType(OrderLookupRequest.class)
                .build();
    }
}
```

Then:

```java
chatClient.prompt()
        .user("Look up order ORD-42")
        .tools(orderLookupTool)
        .call()
        .content();
```

Having the bean in `ApplicationContext` lets Spring manage the callback and may include it in the default resolver. It does not automatically mean the callback is sent on every `ChatClient` request. To make it a default tool, pass it via `.defaultTools(...)`; to scope it per request, pass it via `.tools(...)` after the application checks permissions.

Since Spring AI 2.0, do not reuse the old pattern of declaring plain `Function`/`Supplier`/`Consumer` beans and referencing them via `toolNames(...)` on `SpringBeanToolCallbackResolver`. That mechanism was removed; register explicit `ToolCallback` beans instead.

## 4. What Does ToolCallbackResolver Do?

`ToolCallbackResolver` is the interface for looking up callbacks by name:

```java
public interface ToolCallbackResolver {
    @Nullable
    ToolCallback resolve(String toolName);
}
```

Spring AI 2.1.0 auto-configures `StaticToolCallbackResolver` with:

- `ToolCallback` beans in the Spring ApplicationContext.
- Callbacks supplied by `ToolCallbackProvider` beans.
- MCP providers are excluded from default static registration to avoid making network calls and listing tools from MCP servers at startup.

The resolver is an internal lookup source used by `ToolCallingManager` in both advisor-controlled and user-controlled execution. It is not a list of tool definitions automatically sent to the model.

You can replace the default resolver with a custom bean when another lookup strategy is needed, such as from a database, classpath, or remote source:

```java
@Bean
ToolCallbackResolver toolCallbackResolver(List<ToolCallback> toolCallbacks) {
    return new StaticToolCallbackResolver(toolCallbacks);
}
```

This example illustrates creating a resolver from a callback list. In an authorization-aware system, the input list must be carefully controlled; passing every callback bean into the resolver and enabling fallback widens execution scope to that entire list.

## 5. What Is Resolution Fallback?

Normally, `ToolCallingManager` executes callbacks attached to the request. If the model returns a tool call whose name is absent from the request's callback list, the manager may try looking up that name via `ToolCallbackResolver` when resolution fallback is enabled.

```text
Model response: tool call "delete_customer"
                    |
                    v
      Callback delete_customer in request?
                    |
             +------+------+
             |             |
            Yes           No
             |             |
      Execute callback     Fallback enabled?
                           |
                    +------+------+
                    |             |
                   Yes           No
                    |             |
             Resolver.resolve   Reject resolution
                    |             |
             Callback found?     Do not execute
                    |
              +-----+-----+
              |           |
             Yes         No
              |           |
          Execute     Not found
```

Property controlling fallback:

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

The default in Spring AI 2.1.0 is `false`. When disabled, only callbacks attached to the request can execute. When enabled:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

a tool call absent from the request can be resolved by name from the resolver and executed if the resolver returns a matching callback.

When constructing `ToolCallingManager` manually, the builder offers the same setting:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .toolCallbackResolver(toolCallbackResolver)
        .resolutionFallbackEnabled(false)
        .build();
```

Do not confuse fallback with automatically sending tool definitions to the model. Fallback does not necessarily add tools to the prompt; it expands execution reach when the model's response names a tool the request omitted.

## 6. Important Change Starting in Spring AI 2.0.1

Before Spring AI 2.0.1, `DefaultToolCallingManager` could automatically resolve callbacks from the application-wide resolver when the model called a tool omitted from the request. That behavior allowed callback beans to execute merely because the resolver knew their names.

Starting in 2.0.1, resolution fallback is disabled by default. Under default settings, tools attached via `.tools(...)`, `.defaultTools(...)`, or `ToolCallingChatOptions.toolCallbacks(...)` form the exact callback set allowed to execute for that request.

| Behavior | Before 2.0.1 | From 2.0.1 and 2.1.0 |
| --- | --- | --- |
| Fallback lookup for unattached callback beans | Enabled by legacy default behavior | Disabled by default |
| Only request-attached callbacks execute | Not guaranteed | Yes, when fallback stays default `false` |
| Restoring legacy fallback | No opt-in needed | Must enable property or builder switch |

When upgrading from 2.0.0 or earlier branches, check whether the application relies on the model calling a callback bean name omitted from the request. If so, switch to supplying the callback explicitly per request or re-evaluate the resolver and execution permissions before enabling fallback.

## 7. Security Risks of Application-Wide Fallback

Suppose an application defines these beans:

- `lookup_order`: look up orders.
- `cancel_order`: cancel orders.
- `delete_customer`: delete customer profiles.
- `grant_admin_role`: grant admin roles.

A typical request attaches only `lookup_order`. With fallback disabled, other callbacks cannot be looked up from the resolver to execute. With fallback enabled and the default resolver holding those beans, a tool call named `delete_customer` or `grant_admin_role` can still be resolved even though the request never attached those tools.

This creates an unintended privilege escalation path:

1. The application has privileged callbacks in the Spring context.
2. The application-wide resolver knows those callbacks.
3. The current request intentionally withholds privileged tools.
4. Fallback lets the manager look up tool names absent from the request.
5. If the model/provider emits a matching tool call name, the callback can execute.

Tool names are not secrets, and omitting a tool definition is not a security boundary. The model may hallucinate a tool name, be steered by prompt injection in retrieved data, or follow instructions from untrusted content. If fallback is enabled, the resolver can turn an unattached name into a real action.

The impact is especially severe for:

- Tools that write, delete, send notifications, or trigger workflows.
- Tools managing accounts, roles, permissions, or configuration.
- Tools reading multi-tenant data or personal information.
- Tools calling external systems with broadly privileged service credentials.
- Remote or MCP tool providers not fully controlled by the application.

Spring AI explicitly warns that enabling fallback makes every tool reachable through the resolver executable whenever the model invokes its name, including high-risk and destructive tools.

## 8. Two Independent Settings Can Widen Permissions Together

Consider two examples:

**Case A — default tools include sensitive tools, fallback disabled:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(orderLookupTool, deleteCustomerTool)
        .build();
```

`deleteCustomerTool` is sent to the model on every request from this client and is attached to the request. Disabling fallback cannot protect this case because the tool is already in the request.

**Case B — default tools include only read tools, fallback enabled:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(orderLookupTool)
        .build();
```

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

The model receives only the definition of `orderLookupTool`, yet if the resolver holds `deleteCustomerTool`, that name can still be resolved and executed when the model returns a matching tool call.

| Default tools | Fallback | Assessment |
| --- | --- | --- |
| Safe tools only | Disabled | Tightest scope to control; requests needing extra tools must attach them explicitly. |
| Contains sensitive tools | Disabled | Sensitive tools are still advertised and attached to every request on that client. |
| Safe tools only | Enabled | Unattached tools in the resolver can still execute. |
| Contains sensitive tools | Enabled | Both expansion paths exist simultaneously; widest risk surface. |

Security reviews must inspect default tools, request tools, resolver contents, and the fallback setting together.

## 9. Safe Default Configuration

For typical applications, keep fallback disabled:

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

Put only genuinely shared, low-risk tools into `defaultTools`. Role-, tenant-, or action-specific tools should be selected per request after authenticating the user:

```java
public String ask(String question, AuthenticatedActor actor) {
    List<ToolCallback> allowedTools = new ArrayList<>();
    allowedTools.add(orderLookupTool);

    if (authorizationService.hasCapability(actor, "ORDER_CANCEL")) {
        allowedTools.add(orderCancellationTool);
    }

    return chatClient.prompt()
            .user(question)
            .tools(allowedTools)
            .toolContext(Map.of(
                    "actorId", actor.id(),
                    "tenantId", actor.tenantId()))
            .call()
            .content();
}
```

This example assumes `chatClient` has no sensitive default tools. `.tools(allowedTools)` adds to defaults, so make sure the default set is already narrowed before relying on request-level lists.

The `allowedTools` list must come from a verified principal and server-checked permissions. Never take roles, actor IDs, or tenant IDs from prompts or tool arguments. Business services must still check per-resource permissions at execution time.

## 10. When Is a Custom ToolCallbackResolver Needed?

If the application genuinely requires fallback, replace the application-wide resolver with one that knows only callbacks explicitly allowed to resolve within that design scope.

Example static allowlist containing only non-sensitive read tools:

```java
@Bean
ToolCallbackResolver toolCallbackResolver(
        ToolCallback currentTimeTool,
        ToolCallback publicCatalogLookupTool) {

    return new StaticToolCallbackResolver(List.of(
            currentTimeTool,
            publicCatalogLookupTool));
}
```

Only then enable fallback if truly needed:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

In this configuration, the resolver does not know `deleteCustomerTool` or `grantAdminRoleTool`, so fallback cannot resolve those callbacks. Still, callbacks in the allowlist must authenticate and authorize on their own.

`ToolCallbackResolver.resolve(String toolName)` receives only the tool name, not the request tool list or `ToolContext`. Thus, a static application-wide resolver does not inherently know which tenant or actor owns the current request. When decisions depend on the user, prefer building per-request callback lists and keeping fallback disabled. A dynamic resolver must cleanly propagate context/authorization, work safely across blocking and reactive execution, and never rely on shared mutable state or per-request `ThreadLocal` leaks.

Never write a resolver that returns any bean just because the name matches. Resolvers must enforce explicit allowlists and never treat the model knowing a tool name as proof of user authorization.

## 11. Distinguishing ChatClient from Direct ChatModel Usage

Default tool combination rules differ between the two APIs:

| API | Default tools | Per-request tools |
| --- | --- | --- |
| `ChatClient` | `.defaultTools(a)` applies to every request from that client | `.tools(b)` adds to them, resulting in `a + b` |
| `ChatModel` | `ToolCallingChatOptions.toolCallbacks(a)` sits in default options | Request options with `toolCallbacks(b)` replace default options; model sees only `b` |

Direct `ChatModel` example:

```java
ChatModel chatModel = buildChatModelWithDefaults(
        List.of(orderLookupTool, currentTimeTool));

ToolCallingChatOptions requestOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(List.of(orderCancellationTool))
        .build();

ChatResponse response = chatModel.call(
        new Prompt("Cancel order ORD-42", requestOptions));
```

Here, request options replace `ChatModel`'s default tool options. If both are desired, the application must construct a combined list containing both default and request callbacks.

However, if resolution fallback is enabled, callbacks absent from the request can still be resolved via the resolver. Therefore, request options overriding defaults does not block fallback. Both mechanisms must be audited separately.

## 12. MCP and External Tool Sources

MCP tools are represented as `ToolCallback`s and can combine with local tools in `ChatClient`. MCP client auto-configuration creates `ToolCallbackProvider`s, yet MCP providers are excluded from the default static resolver to avoid eager network calls to list tools. The application must inject and pass MCP providers via `.tools(...)` or `.defaultTools(...)`.

When combining local tools and MCP tools:

- Connect only to trusted MCP servers and verify server provenance.
- Use `McpToolFilter` to restrict tools from external servers.
- Avoid duplicate tool names between local and remote tools; `ChatClient` validates the merged list and fails on collisions.
- When orchestrating `ChatModel` directly, call `ToolCallingChatOptions.validateToolCallbacks(...)` on the merged list yourself; otherwise, duplicate names can cause the first callback to be chosen without a clear error.
- Never enable broad fallback just to let MCP tools resolve automatically; wire providers and callbacks per request.

## 13. Authorization Must Be Checked in Callbacks/Services

Per-request tool selection reduces the actions a model can request, but does not replace permission checks. The model can still send wrong arguments, guess resource IDs, or be steered by untrusted content.

```java
@Component
public class OrderTools {

    private final OrderService orderService;
    private final CurrentActor currentActor;
    private final OrderAuthorizationService authorizationService;

    public OrderTools(
            OrderService orderService,
            CurrentActor currentActor,
            OrderAuthorizationService authorizationService) {
        this.orderService = orderService;
        this.currentActor = currentActor;
        this.authorizationService = authorizationService;
    }

    @Tool(description = "Cancel an order that the current user is permitted to cancel")
    public CancellationResult cancelOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        AuthenticatedActor actor = currentActor.requireAuthenticated();
        authorizationService.requireCanCancel(actor, orderId);
        return orderService.cancel(orderId, actor.tenantId());
    }
}
```

In this example, the actor comes from the server-side security layer; `ToolContext` can additionally pass server-built request/tenant context. The service must verify permissions on that specific order rather than relying on the tool appearing in the prompt.

For high-impact tools, combine:

- Actor/tenant/resource permission checks in the service.
- Confirmation before hard-to-reverse actions.
- Idempotency keys to prevent duplicate execution on retries.
- Audit logs capturing actor, tool, resource, and outcome.
- Rate limits, timeouts, and tool call caps.
- Result filtering so out-of-scope data is never returned.

## 14. Testing the Impact of Default Tools and Fallback

Tests must cover both tool definitions sent to the model and callbacks executable at runtime. Checking only that the prompt has the right tool list is insufficient if fallback is enabled.

| Scenario | Configuration | Expected outcome |
| --- | --- | --- |
| Request attaches callback explicitly | Fallback `false` | Request callback executes. |
| Callback bean exists but is not attached to request | Fallback `false` | Not resolved by fallback for execution. |
| Callback bean exists but is not attached to request | Fallback `true`, resolver holds callback | Callback can be resolved and executed by name. |
| Callback absent from resolver | Fallback `true` | Callback not found; does not execute. |
| Sensitive tool sits in `defaultTools` | Fallback `false` | Tool still appears on every request from that client. |
| Request `.tools(allowed)` with sensitive default set | Fallback `false` | List is the union; sensitive tool still appears. |
| `ChatModel` request options specify custom callbacks | Fallback `false` | Request tool list replaces default tool options. |
| `ChatModel` request options replace defaults | Fallback `true` | Resolver can still find callbacks omitted from the request. |
| Actor lacks permission to call tool | Any | Service denies; zero side effects. |
| Model returns unfamiliar tool name | Fallback `false` | Unattached callback never executes. |
| Duplicate tool name between local and MCP | `ChatClient` | Request fails on duplicate name; wrong callback does not run. |

Example resolver allowlist test:

```java
@Test
void resolverOnlyExposesExplicitlyAllowedTools() {
    ToolCallbackResolver resolver = new StaticToolCallbackResolver(
            List.of(currentTimeTool, publicCatalogLookupTool));

    assertThat(resolver.resolve("current_time")).isSameAs(currentTimeTool);
    assertThat(resolver.resolve("public_catalog_lookup"))
            .isSameAs(publicCatalogLookupTool);
    assertThat(resolver.resolve("delete_customer")).isNull();
}
```

Example manager test with fallback disabled:

```java
@Test
void doesNotResolveUnattachedToolWhenFallbackIsDisabled() {
    ToolCallingManager manager = ToolCallingManager.builder()
            .toolCallbackResolver(allApplicationToolsResolver)
            .resolutionFallbackEnabled(false)
            .build();

    Prompt prompt = promptWithOnly(orderLookupTool);
    ChatResponse response = responseRequesting("delete_customer");

    assertThatThrownBy(() -> manager.executeToolCalls(prompt, response))
            .isInstanceOf(IllegalStateException.class);

    verifyNoInteractions(deleteCustomerService);
}
```

This test illustrates the execution boundary; helpers constructing prompts, responses, and callbacks are omitted. Check the exact exception thrown by your Spring AI version. The critical assertion is that sensitive services are never invoked when a tool is absent from the request and fallback is disabled.

## 15. Observing and Auditing Without Exposing Data

Spring AI emits Micrometer observations for tool calls under `spring.ai.tool`, capturing tool name, metadata, execution duration, and tracing context when a tracer is present. Arguments and results can be exported as span attributes but are disabled by default for sensitivity reasons.

When monitoring fallback and default tools:

- Record tool name, request ID, verified actor, and authorization decision.
- Distinguish callbacks coming from the request list versus resolved via fallback if application instrumentation supports it.
- Track fallback hit counts and resolved tool names.
- Never log tokens, secrets, full arguments, or personal data without clear necessity and policy.
- Alert if fallback is enabled in production or if the resolver holds high-risk tools.
- Review the tool inventory and callback bean/provider permissions whenever adding new integrations.

## 16. Evaluation Checklist Before Enabling Fallback

Enable fallback only after answering these questions:

1. Why cannot the tool be supplied explicitly via `.tools(...)` or `.defaultTools(...)`?
2. Which exact callbacks does the current resolver contain?
3. Are there write, delete, admin, or sensitive-read callbacks in the resolver?
4. Do any providers generate callbacks dynamically or fetch them from external systems?
5. Does the resolver enforce an allowlist and tool name controls?
6. Does every callback independently authenticate and authorize actor/tenant/resource?
7. Are there tests proving unattached tools cannot run when fallback is disabled and only allowlisted tools run when enabled?
8. Are audits, rate limits, idempotency, and confirmation in place for sensitive actions?
9. Can a separate client or manager with a narrower resolver be used instead?
10. Are fallback resolution events monitored and alerted?

If looking up callbacks outside the request is unnecessary, keep fallback disabled and pass tools explicitly per request. If fallback is needed for a safe set of tools, replace the application-wide resolver with an intentional allowlist and keep permission checks inside services.

## Key Takeaways

- `defaultTools(...)` supplies tools to every request from a `ChatClient` builder; request `.tools(...)` adds to them rather than replacing them.
- `ToolCallback` beans enter the default resolver yet do not automatically become tool definitions on every request.
- `ToolCallbackResolver` looks up callbacks by name; the default resolver draws from `ToolCallback` beans and `ToolCallbackProvider` beans (MCP providers are excluded from default static registration).
- Resolution fallback defaults to `false` in Spring AI 2.1.0; since 2.0.1, only request-attached callbacks execute by default.
- Enabling fallback allows the manager to resolve and execute callbacks in the resolver even when absent from the request.
- Default tools and fallback are two distinct scope-expansion paths; evaluate both.
- `ChatClient` merges default and request tools; `ChatModel` request options replace default tool options.
- Never use hiding tools from prompts as authorization. Services must verify actor, tenant, and resource at execution time.
- If fallback is enabled, enforce resolver allowlists, auditing, confirmation, and tests with unattached tool names.

## References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — Defining Tools](https://docs.spring.io/spring-ai/reference/2.1/api/tools/defining.html)
- [Spring AI 2.1.0 Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools/chatmodel-tool-calling.html)
- [Spring AI Upgrade Notes — Tool Resolution Fallback Disabled by Default](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 2.1.0 Reference — MCP Tools](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)

Behaviors and examples in this lesson are based on Spring AI 2.1.0. When upgrading or using another version, recheck default tool precedence, resolver auto-configuration, and fallback properties in that version's documentation; do not extrapolate from Spring AI 1.x or 2.0.0 prior to 2.0.1.
