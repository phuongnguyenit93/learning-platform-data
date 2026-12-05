# Tool Registration

## Setting Default Tools and Evaluating Shared Scope

Spring AI lets you register tools at multiple scopes: on `ChatModel`, on `ChatClient.Builder`, or directly on a single request. Choosing the right scope reduces repetitive configuration and ensures the model sees only the operations appropriate for the current request.

In the `SPRING_AI_TOOL_CALLING` module, `@Tool`, `ToolCallback`, `ToolCallbackProvider`, and `ToolContext` are the components that help the application describe and execute tools. Registering a tool as a default means that tool is provided to multiple requests within the scope of the configured object. This is convenient for shared utilities, but it can unintentionally widen action permissions if a sensitive tool is placed on a shared client.

### 1. Three tool registration scopes

Spring AI has two primary entry points for orchestrating tool calling: `ChatClient` at the application layer and `ChatModel` at the provider layer. Each entry point has its own default rules.

| Scope | Registration Mechanism | Effective Scope | Best Suited For |
| --- | --- | --- | --- |
| `ChatModel` default | `ToolCallingChatOptions.toolCallbacks(...)` when creating the model | Requests using that model, unless request options override defaults | Infrastructure or direct `ChatModel` calling flows |
| `ChatClient` default | `ChatClient.Builder.defaultTools(...)` | Requests from `ChatClient` instances built with that builder | Low-risk tools that are always useful for a feature group |
| Per request | `ChatClientRequestSpec.tools(...)` or `ToolCallingChatOptions.toolCallbacks(...)` | A single specific request | Tools dependent on task, role, tenant, or requiring confirmation |

Keep in mind that registration scope determines which tool definitions are supplied to the model for a request. The model may choose to invoke a tool from that list, but the application executes the callback. Having a tool in the list does not replace authentication, authorization, or business-rule validation in the service.

```mermaid
flowchart TD
    B[ChatClient.Builder] --> D[defaultTools]
    D --> C1[ChatClient A]
    D --> C2[ChatClient B]
    C1 --> R1[Request 1]
    C1 --> R2[Request 2]
    C2 --> R3[Request 3]
    R1 --> P1[Default tools + request tools]
    R2 --> P2[Default tools + request tools]
    R3 --> P3[Default tools + request tools]
    P1 --> M[Model receives tool definitions]
    P2 --> M
    P3 --> M
```

The diagram above illustrates `ChatClient` combination semantics in the Spring AI 2.1.0 documentation. Earlier versions may have different semantics; the migration section below highlights what to verify.

### 2. Setting default tools on `ChatClient.Builder`

For applications using `ChatClient`, a common pattern is configuring shared tools when building the client. `defaultTools(Object...)` accepts multiple input types:

- A POJO with methods annotated with `@Tool`.
- A `ToolCallback` created via `MethodToolCallback` or `FunctionToolCallback`.
- A `ToolCallbackProvider`.
- Arrays or collections containing any of the above.

You can mix these types in the same `defaultTools(...)` call.

For example, a customer support assistant that always needs time lookup and user guide tools:

```java
@Configuration(proxyBeanMethods = false)
public class AssistantConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            DateTimeTools dateTimeTools,
            HelpCenterTools helpCenterTools) {

        return builder
            .defaultTools(dateTimeTools, helpCenterTools)
            .build();
    }
}
```

Then requests using `supportChatClient` can invoke those default tools without redeclaring them:

```java
String answer = supportChatClient.prompt()
    .user("What is the current time in Vietnam, and where can I change my password?")
    .call()
    .content();
```

If a specific request also needs an order lookup tool, you can pass it at invocation time:

```java
String answer = supportChatClient.prompt()
    .user("Please check order ORD-2048 for me.")
    .tools(orderQueryTools)
    .call()
    .content();
```

According to the Spring AI 2.1.0 documentation, request-level `.tools(...)` **adds** to the `.defaultTools(...)` list. The model receives the union of both lists. Therefore, `.tools(orderQueryTools)` does not mean only `orderQueryTools` is present; the default tools remain available in that request.

### 3. Practical scope of the builder and client

Spring Boot auto-configures a prototype-scoped `ChatClient.Builder`. Each injection point receives a fresh builder to construct its own configuration. The `ChatClient` built from that builder is usually declared as a singleton Spring bean, so requests using the same client share that client's default configuration.

Example creating two clients with different tool sets:

```java
@Configuration(proxyBeanMethods = false)
public class ChatClientsConfiguration {

    @Bean
    ChatClient readOnlyChatClient(
            ChatClient.Builder builder,
            CatalogTools catalogTools,
            HelpCenterTools helpCenterTools) {

        return builder
            .defaultTools(catalogTools, helpCenterTools)
            .build();
    }

    @Bean
    ChatClient operationsChatClient(
            ChatClient.Builder builder,
            CatalogTools catalogTools,
            HelpCenterTools helpCenterTools,
            OrderOperationsTools orderOperationsTools) {

        return builder
            .defaultTools(catalogTools, helpCenterTools, orderOperationsTools)
            .build();
    }
}
```

The two injection points receive two separate prototype builders, so defaults do not leak from one bean to the other. Once built, each `ChatClient` retains its own set of defaults and uses it for subsequent requests.

Do not mistake a prototype builder for getting a brand-new `ChatClient` on every request. If `ChatClient` is declared as a singleton bean, requests still share the client and the configured tool objects. Therefore, tool objects must be safe when multiple requests run concurrently.

### 4. Which objects are shared?

When you call `defaultTools(toolA, toolB)`, those tools are attached to the client configuration. If `toolA` and `toolB` are Spring singleton beans, multiple requests can invoke the exact same instance.

This is generally fine for stateless tools that only depend on thread-safe services. It is dangerous if a tool stores per-request data in a field or mutates shared state.

Example to avoid:

```java
@Component
public class OrderTools {

    private String currentTenantId;

    public void setCurrentTenantId(String tenantId) {
        this.currentTenantId = tenantId;
    }

    @Tool(description = "Look up an order")
    public OrderSummary lookupOrder(String orderId) {
        return orderService.findOrder(orderId, currentTenantId);
    }
}
```

If two requests from different tenants execute concurrently, one request can overwrite `currentTenantId` while the other is running. The result is querying the wrong tenant.

Pass per-request data through `ToolContext` instead:

```java
@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up an order that the current user is permitted to view")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        String userId = (String) toolContext.getContext().get("userId");

        if (tenantId == null || userId == null) {
            throw new IllegalStateException("Missing authentication context.");
        }

        return orderQueryService.findVisibleOrder(orderId, tenantId, userId);
    }
}
```

The tool object can still be shared; per-invocation data is passed via arguments or `ToolContext`. The service must verify order ownership against the authenticated identity and tenant. Never let the model declare `tenantId`, `userId`, or user permissions in the input schema.

### 5. Passing `ToolContext` per request

`defaultToolContext(...)` configures default context on the builder. `toolContext(...)` on the request provides values for a specific invocation. According to Spring AI 2.1 documentation, request values are merged with the default context; when keys collide, the request value overrides the default value.

Example:

```java
@Bean
ChatClient supportChatClient(ChatClient.Builder builder, CommonTools commonTools) {
    return builder
        .defaultTools(commonTools)
        .defaultToolContext(Map.of("application", "support-portal"))
        .build();
}
```

When handling a request:

```java
String answer = supportChatClient.prompt()
    .user(question)
    .toolContext(Map.of(
        "tenantId", authenticatedUser.tenantId(),
        "userId", authenticatedUser.id(),
        "requestId", requestId))
    .call()
    .content();
```

The tool receives the context through the `ToolContext` parameter. Context values are not sent to the model as tool schema parameters; they are runtime data supplied by the application.

Do not place `userId`, `tenantId`, roles, or access permissions into `defaultToolContext` on a shared client. If a request forgets to pass a key, the default value could still be used. For identity and authorization information, pass it explicitly on every request and re-verify it inside the service. Default context should hold only shared, non-sensitive configuration that does not vary per user.

### 6. Choosing default tools by risk level

Setting default tools causes those tool definitions to appear in every request from that client. This affects which operations the model can request. You should not put every tool in the application into a single client merely because they already exist as Spring beans.

A practical classification:

| Tool Group | Examples | Appropriate Scope |
| --- | --- | --- |
| Public, low-risk reads | Current time, FAQs, public product catalog | Safe to configure as defaults for the relevant client |
| User-specific private reads | Orders, profiles, invoices | Add only to the request or dedicated client for that feature; always authorize in service |
| State-changing actions | Updating shipping address, creating support ticket | Register per request and validate business preconditions |
| High-impact or hard-to-reverse actions | Canceling orders, issuing refunds, deleting accounts, payments | Provide only in dedicated flows, requiring confirmation and audit logging |

`returnDirect`, tool descriptions, or system prompts are not authorization mechanisms. If a tool can mutate data, the callback must verify permissions and execution preconditions every time it is called. For critical operations, require confirmation from the user or an authorized approver before executing.

### 7. Using request-level tools to bound capabilities

With a client that carries no sensitive tools in its defaults, the application can select the tool set for each request based on the feature and the user's permissions.

```java
List<Object> allowedTools = new ArrayList<>();
allowedTools.add(catalogTools);

if (authorizationService.canReadOrders(authenticatedUser)) {
    allowedTools.add(orderQueryTools);
}

if (authorizationService.canCreateSupportTicket(authenticatedUser)) {
    allowedTools.add(supportTicketTools);
}

String answer = baseChatClient.prompt()
    .user(question)
    .tools(allowedTools.toArray())
    .toolContext(Map.of(
        "tenantId", authenticatedUser.tenantId(),
        "userId", authenticatedUser.id()))
    .call()
    .content();
```

This example assumes `baseChatClient` has no private tools in `defaultTools`. In Spring AI 2.1.0, request-level `.tools(...)` adds to defaults; therefore, if the client already includes a sensitive tool in defaults, the `allowedTools` list cannot remove it.

If you need different permission groups, you can create multiple `ChatClient` instances with distinct default sets, or use a single shared client with no sensitive defaults and attach appropriate tools per request. Either way, the service must still enforce authorization because the tool list is only one layer limiting the capabilities visible to the model.

### 8. `ToolCallback` beans do not automatically become default tools

Spring AI can auto-detect beans of type `ToolCallback` in the application context and supply them to `ToolCallbackResolver` for name-based resolution. However, a callback existing in the Spring context does not mean it is automatically included in every `ChatClient` request.

Starting in Spring AI 2.0.1, the fallback mechanism that resolved and executed tool beans not attached to the request is disabled by default. Only tools attached to the request via `.tools(...)`, `.defaultTools(...)`, or `ToolCallingChatOptions.toolCallbacks(...)` can be executed for that request. The goal is to prevent the model from invoking a tool solely because that tool happens to exist somewhere in the application context.

Register a callback bean explicitly:

```java
@Configuration(proxyBeanMethods = false)
public class ToolConfiguration {

    @Bean
    ToolCallback catalogLookup(CatalogService catalogService) {
        return FunctionToolCallback.builder(
                "lookup_catalog_item",
                (CatalogRequest request) -> catalogService.find(request.sku()))
            .description("Look up product information in the public catalog")
            .inputType(CatalogRequest.class)
            .build();
    }
}
```

Then attach the callback to the appropriate scope:

```java
@Bean
ChatClient catalogChatClient(
        ChatClient.Builder builder,
        ToolCallback catalogLookup) {

    return builder
        .defaultTools(catalogLookup)
        .build();
}
```

If only one feature needs that callback, inject the bean and pass it with `.tools(catalogLookup)` in the corresponding request. Separating bean declaration from client registration lets you reuse the callback while still controlling which requests are allowed to use it.

If you explicitly re-enable the legacy fallback via `spring.ai.tools.resolution.fallback.enabled=true`, the set of resolvable callbacks becomes broader. Enable it only with clear justification and after evaluating the security impact; the safer default is to attach tools explicitly to the request or client.

### 9. Using `ToolCallbackProvider` when tools are supplied in groups

`defaultTools(...)` and `.tools(...)` accept `ToolCallbackProvider` alongside individual callbacks. A provider is useful when a group of tools is produced or supplied by another component, such as an MCP client.

```java
@Bean
ChatClient researchChatClient(
        ChatClient.Builder builder,
        SyncMcpToolCallbackProvider researchMcpTools,
        LocalResearchTools localResearchTools) {

    return builder
        .defaultTools(researchMcpTools, localResearchTools)
        .build();
}
```

A provider can be retained and resolve callbacks at request time. With an MCP client, automatically connecting and discovering tools can require network round-trips; Spring AI does not include all MCP providers in `ChatClient` by default for this reason. Applications should inject the provider and attach it explicitly to the client or request that needs it.

When combining local tools with tools from multiple MCP servers, ensure tool names do not collide. Name-based resolution requires a unique matching callback; duplicate names can result in picking the wrong callback. Use prefixes or namespaced naming conventions per source.

In Spring AI 2.1's `ChatClient` path, the framework validates the merged list and throws an error if two callbacks share the same name. If you manually assemble `ToolCallingChatOptions` and call `ChatModel` directly, `ChatClient`'s validation does not run; the resolver may pick the first callback with the duplicate name without error. Therefore, keep tool names unique, especially when combining local callbacks with remote providers.

### 10. Differences between `ChatClient` and calling `ChatModel` directly

Do not assume `ChatClient`'s combination rules apply to `ChatModel`.

With `ChatClient` in Spring AI 2.1.0:

- `defaultTools(...)` sets the client's default tool set.
- Request-level `.tools(...)` adds tools to the defaults.
- Request-level `.toolContext(...)` merges context and overrides duplicate keys.

With `ChatModel` directly:

- Default tools are set in `ToolCallingChatOptions` when creating the model.
- When a `Prompt` provides its own `ChatOptions`, the request options replace the default options as a block; tool callbacks, model name, temperature, and tool context all come from the request options.
- If you need default tools plus additional tools, the application must explicitly combine the callback lists.

Example combining options for `ChatModel`:

```java
OpenAiChatOptions defaults = (OpenAiChatOptions) chatModel.getOptions();

List<ToolCallback> callbacks = new ArrayList<>();
if (defaults.getToolCallbacks() != null) {
    callbacks.addAll(defaults.getToolCallbacks());
}
callbacks.add(orderLookupCallback);

OpenAiChatOptions requestOptions = defaults.mutate()
    .toolCallbacks(callbacks)
    .build();

ChatResponse response = chatModel.call(
    new Prompt("Look up order ORD-2048", requestOptions));
```

This example uses a provider with `OpenAiChatOptions`; other providers use their corresponding options types. Calling `ChatModel` directly only sends tool definitions and returns tool calls in the response. The caller must execute tools and orchestrate subsequent turns manually. `ChatClient` automatically uses `ToolCallingAdvisor` to run the loop.

### 11. Migration and version differences

Do not upgrade Spring AI while keeping old assumptions about APIs and tool precedence.

| Version / Layer | Documented Combination Behavior | Note |
| --- | --- | --- |
| Spring AI 1.0.9 `ChatClient` | Runtime tools replace default tools | `.tools(...)` must not be assumed to be additive |
| Spring AI 2.0.0-RC2 docs | Runtime tools replace default tools | Verify the documentation for your exact release |
| Spring AI 2.1.0 `ChatClient` | Request `.tools(...)` adds to `.defaultTools(...)` | Final list is the union of both scopes |
| Spring AI 2.1.0 `ChatModel` | Request options replace model default options | To keep defaults, combine callbacks explicitly |

Spring AI 2.x also standardized API names:

- Use `ChatClient.Builder.defaultTools(Object...)` instead of `defaultToolCallbacks(...)`.
- Use `ChatClientRequestSpec.tools(Object...)` instead of `toolCallbacks(...)` on `ChatClient` requests.
- `defaultToolCallbacks(...)` and `ChatClientRequestSpec.toolCallbacks(...)` have been deprecated since 2.0.0 and marked for removal in 3.0.0.
- Context is passed separately via `defaultToolContext(...)` and `toolContext(...)`, rather than wrapped in the older `ToolSpec` consumer.

When upgrading from 1.x or 2.0.x, verify the exact dependency version and write tests proving the final tool set sent to the model. Do not infer precedence solely from method names.

### 12. Large scale and tool definition overhead

`ToolCallingAdvisor` sends registered tool definitions to the model on every request by default. With a small set, this is simple and predictable. When a client has dozens or hundreds of tools, schemas consume extra tokens, enlarge the context size, and can make it harder for the model to choose the right tool.

Spring AI 2.1 documentation suggests considering `ToolSearchToolCallingAdvisor` when you have roughly 30 or more tools or when an MCP session aggregates hundreds of tools. This mechanism uses progressive disclosure: the model starts with a search tool and then requests the tools relevant to the current task rather than receiving every definition upfront.

It can be enabled via configuration:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
spring.ai.chat.client.tool-search-advisor.tool-index-type=regex
```

The `regex` index requires no extra dependencies. The `lucene` or `vector` options require the corresponding dependency or `VectorStore`. Even when using tool search, the application must still enforce execution permissions; discovering a tool name does not grant permission to the user.

### 13. Testing registration scope and shareability

Tests should verify the tool list the model receives, not just check whether the final answer looks right.

**Testing default configuration:**

- Verify `defaultTools(...)` registers the expected callbacks and tool objects.
- Build two `ChatClient` instances from two builder injection points with different defaults; verify their configurations do not leak into each other.
- Verify a client request receives the expected default tools.
- On Spring AI 2.1.0, verify request-level `.tools(...)` appends to defaults.

**Testing request isolation:**

- Run two concurrent requests with different `tenantId` and `userId` values.
- Verify the tool receives the matching `ToolContext` for each request.
- Verify no request data is stored in fields of a singleton tool.
- Verify a callback bean not attached to the request cannot be executed thanks to the fallback disabled by default since 2.0.1.

**Testing authorization:**

- Unprivileged users must not have sensitive tools included in the request list.
- Even when a tool is provided, the service must deny access to data outside the user's tenant or scope.
- Data-mutating tools must verify confirmation, current state, and idempotency before executing.

Example verifying the service always receives the tenant from context:

```java
@Test
void toolUsesTenantFromRequestContext() {
    ToolContext context = new ToolContext(Map.of(
        "tenantId", "tenant-a",
        "userId", "user-17"));

    orderTools.lookupOrder("ORD-2048", context);

    verify(orderQueryService).findVisibleOrder(
        "ORD-2048", "tenant-a", "user-17");
}
```

This test checks that the tool forwards the context properly to the service. Another integration test should mock `ChatModel` to verify that tool definitions are sent according to defaults and request tools. You should also add concurrency tests to catch singleton tool objects accidentally retaining state across requests.

### 14. Scope selection checklist

Before placing a tool into `defaultTools(...)`, ask yourself:

1. Is this tool appropriate for every request made through this client?
2. Does this tool only read public data, or can it read user-specific private data?
3. Does this tool mutate data, incur cost, or cause hard-to-reverse side effects?
4. Does the service verify identity, tenant, and permissions on every execution?
5. Is the tool object stateless and safe when multiple requests run concurrently?
6. Is any request-specific data stored in `defaultToolContext` or singleton fields?
7. If a request adds tools, are the semantics of the current Spring AI version append or replace?
8. Should you split into multiple clients with distinct tool sets, or enable tool search as the tool count grows?

Practical rule: make only tools truly shared across a client's scope into defaults. Identity and access control data must be passed per request; sensitive operations must be intentionally attached to the appropriate requests and re-verified in the service. That way, the application can reuse configuration and callbacks while preserving permission boundaries between users and features.

### References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 1.0.9 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)

The `defaultTools(...)` and `.tools(...)` examples in this lesson are based on Spring AI 2.1.0. If your project uses 1.x or 2.0.x, check the documentation and tests for your exact version before relying on how default and request-level tools combine.
