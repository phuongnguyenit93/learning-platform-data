# Ensuring Tools Present in the Application Do Not Automatically Become Permitted Tools

A `@Tool` method, a `ToolCallback` bean, or an MCP tool may already exist in a Spring application. That only means the application contains the tool's execution code. It does not determine which tools are included in a user's request, which tools the model can see, which callbacks can be resolved when a tool call arrives, or whether the current user is authorized to perform the action.

In Spring AI, four concerns must be distinguished: **defining a tool**, **registering a callback**, **providing tools to a request**, and **authorizing execution**. The model only proposes a tool call with arguments. The application remains responsible for selecting tools, authenticating the caller, checking permissions on specific data, and deciding whether to execute.

This lesson belongs to the Tool Registration chapter of Spring AI Tool Calling. Its goal is to prevent a tool intended only for administrators, a single tenant, or a special workflow from accidentally becoming usable in every conversation merely because the callback exists in the Spring ApplicationContext.

After this lesson, you will be able to:

- Distinguish `@Tool`, `ToolCallback`, `ToolCallbackProvider`, and `ToolCallbackResolver`.
- Explain the difference between a callback existing in the application and a tool definition sent to the model.
- Configure tools at the request level or as defaults on `ChatClient`.
- Understand accurately how `ChatClient.tools(...)`, `defaultTools(...)`, and tool resolution fallback work in Spring AI 2.1.x.
- Select tools according to the authenticated actor, tenant, and capability.
- Place authorization checks in callbacks/services so every invocation path is protected.

## 1. Four layers to distinguish

A tool passes through the following layers:

| Layer | Question to Answer | Examples |
| --- | --- | --- |
| Definition | What does the tool do and what arguments does it take? | `@Tool`, `ToolDefinition`, JSON Schema |
| Registration | Where does the application create and manage callbacks? | `ToolCallback` Spring bean, `ToolCallbackProvider` |
| Request provision | Which tool definitions are sent to the model in this request? | `.tools(...)`, `.defaultTools(...)` |
| Authorization and execution | Is the actor allowed to perform this action on this resource? | Security context, authorization service, checks in business service |

```mermaid
flowchart TD
    A[@Tool method or business function] --> B[ToolCallback / ToolCallbackProvider]
    B --> C[Tool registry and ToolCallbackResolver]
    B --> D[Select callbacks for request]
    D --> E[ToolDefinition sent to model]
    E --> F[Model returns tool call]
    F --> G[ToolCallingManager resolves callback]
    C --> G
    G --> H[Check actor, tenant, arguments, and permissions]
    H --> I[Business service executes]
    I --> J[Tool result sent back to model]
```

Definition and registration tell the application how to execute a tool. Request provision decides which tools the model knows about. Authorization decides which actions are actually allowed to run. None of these layers replaces any other.

## 2. Having @Tool or @Component does not mean the model is granted the tool

`@Tool` marks a method as convertible into a callback. `@Component` lets Spring manage the object and inject dependencies. Neither annotation automatically causes every `ChatClient` request to send that method's definition to the model.

Example:

```java
@Component
public class UserAdministrationTools {

    private final UserAdministrationService administrationService;

    public UserAdministrationTools(UserAdministrationService administrationService) {
        this.administrationService = administrationService;
    }

    @Tool(description = "Lock a user account by account ID")
    public AccountActionResult lockAccount(
            @ToolParam(description = "Account ID to lock") String accountId) {
        return administrationService.lock(accountId);
    }
}
```

This object exists in the ApplicationContext and has an annotated method. For the tool to appear in a `ChatClient` request, the application must provide that object or its callback:

```java
String answer = chatClient.prompt()
        .user("Lock account ACC-1042")
        .tools(userAdministrationTools)
        .call()
        .content();
```

Only the request with `.tools(userAdministrationTools)` attached receives this tool definition from the snippet above. Unless `defaultTools(...)` or another tool source is configured, other requests do not receive this method merely because the bean exists.

The same applies to `MethodToolCallback` and `FunctionToolCallback`: creating the callback builds the execution capability. The application still must decide where to register the callback and which requests receive it.

## 3. Registering a callback as a Spring bean

For programmatically built tools, you can register a `ToolCallback` bean:

```java
public record AccountLookupRequest(String accountId) {
}

@Configuration(proxyBeanMethods = false)
public class AdministrationToolConfiguration {

    @Bean
    ToolCallback accountLookupTool(AccountQueryService accountQueryService) {
        return FunctionToolCallback
                .builder("lookup_account", accountQueryService::lookup)
                .description("Look up account information by account ID")
                .inputType(AccountLookupRequest.class)
                .build();
    }
}
```

Spring AI 2.1.x auto-detects `ToolCallback` beans in the ApplicationContext and puts them into the default `ToolCallbackResolver` for name-based resolution. That is a callback lookup mechanism on the execution side. Bean discovery does not mean its tool definition is automatically sent to every `ChatClient` request.

When you want the model to see the tool, inject and provide the callback explicitly:

```java
@Service
public class AccountAssistant {

    private final ChatClient chatClient;
    private final ToolCallback accountLookupTool;

    public AccountAssistant(
            ChatClient chatClient,
            ToolCallback accountLookupTool) {
        this.chatClient = chatClient;
        this.accountLookupTool = accountLookupTool;
    }

    public String ask(String question) {
        return chatClient.prompt()
                .user(question)
                .tools(accountLookupTool)
                .call()
                .content();
    }
}
```

In Spring AI 2.x, do not declare bare `Function`, `Supplier`, or `Consumer` beans and call `toolNames(...)` as in some Spring AI 1.x examples. The `SpringBeanToolCallbackResolver` and `toolNames(...)` mechanism has been removed. Create an explicit `ToolCallback`, such as with `FunctionToolCallback`, and register and supply the callback at the appropriate request scope.

## 4. ToolCallbackProvider is a callback source, not a permission policy

When you have multiple `@Tool` methods, `MethodToolCallbackProvider` builds a group of callbacks from objects containing tool methods:

```java
@Bean
ToolCallbackProvider orderToolProvider(OrderTools orderTools) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(orderTools)
            .build();
}
```

`ToolCallbackProvider` supplies callbacks via `getToolCallbacks()`. `ChatClient` accepts providers in both default and per-request configurations:

```java
// Provide for a single request
chatClient.prompt()
        .user("Look up my order")
        .tools(orderToolProvider)
        .call();

// Or configure as default tools for the client
ChatClient orderClient = ChatClient.builder(chatModel)
        .defaultTools(orderToolProvider)
        .build();
```

A provider handles grouping and supplying callbacks. It does not authenticate users, does not know whether the caller has permission on a specific order, and must not be treated as the sole place enforcing access policy.

If a provider contains both read tools and data-modifying tools, do not attach the entire provider by default to every request. Split providers by capability group or filter callbacks by authenticated permissions before passing them to `ChatClient`.

## 5. Scope of defaultTools and tools in ChatClient

`ChatClient.Builder.defaultTools(...)` provides shared tools for every request created from that client. `.tools(...)` on a request adds tools for the current request.

In Spring AI 2.1.x, these two sets are merged: `.tools(...)` **adds** tools to `defaultTools(...)`, rather than replacing them.

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(publicReadOnlyTools)
        .build();

String answer = client.prompt()
        .user("Look up invoice INV-204")
        .tools(invoiceLookupTool)
        .call()
        .content();
```

The request above receives both `publicReadOnlyTools` and `invoiceLookupTool`. If `defaultTools` includes an administrative tool, calling `.tools(invoiceLookupTool)` does not remove that administrative tool from the list sent to the model.

| Configuration | Tool Set Sent by ChatClient |
| --- | --- |
| Only `.tools(a, b)` | `a`, `b` for that request |
| Only `.defaultTools(a, b)` | `a`, `b` for every request from that client |
| `.defaultTools(a)` and request `.tools(b)` | `a` and `b` |

Therefore, keep `defaultTools` limited to capabilities genuinely shared and safe for every user of that client. Tools scoped by role, tenant, write action, or external side effects should be supplied per request after checking permissions.

An easy-to-control structure is creating clearly scoped `ChatClient` instances, such as a read-only client and an admin client. Do not put sensitive tools into an application-wide shared builder if not every request needs them.

## 6. ToolCallbackResolver and resolution fallback

`ToolCallbackResolver` is the component that looks up callbacks by name. In Spring AI 2.1.x's default configuration, `StaticToolCallbackResolver` is built from `ToolCallback` beans and callbacks supplied by `ToolCallbackProvider` beans (with exceptions for certain MCP providers to avoid eager network calls).

Normally, `ToolCallingManager` executes only callbacks attached to the request. Spring AI 2.1.x includes a **resolution fallback** option to allow looking up a callback by name in the resolver if a tool call requests a tool not present in the request's callback list.

```properties
# Keep default: execute only callbacks attached to the request
spring.ai.tools.resolution.fallback.enabled=false
```

The default value is `false`. If enabled:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

a tool call whose name matches a callback in the resolver can be resolved and executed even though that callback was not attached to the request. This significantly widens the set of callable tools. If the resolver holds administrative, data-deletion, or money-transfer tools, fallback could allow those tools to execute whenever the model requests their names, even when the request did not intentionally provide them.

When constructing `ToolCallingManager` manually, the same setting can be configured on the builder:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .resolutionFallbackEnabled(false)
        .build();
```

For applications with per-request authorization, keep fallback disabled unless you have a custom resolver design and strictly control every callback the resolver can return. Do not rely on hiding tool definitions from the prompt as an authorization mechanism.

## 7. Direct ChatModel has different merge rules than ChatClient

If you call `ChatModel` directly, you pass `ToolCallingChatOptions` yourself and orchestrate the loop via `ToolCallingManager`. Tool callbacks in request options replace the callback list in the model's default options; they do not accumulate automatically like `ChatClient.tools(...)` with `ChatClient.defaultTools(...)`.

```java
ToolCallingChatOptions requestOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(allowedCallbacks)
        .toolContext(Map.of("actorId", actor.id(), "tenantId", actor.tenantId()))
        .build();

ChatResponse response = chatModel.call(new Prompt(question, requestOptions));
```

When using `ChatModel`, the caller must inspect the response for tool calls, call `ToolCallingManager.executeToolCalls(...)`, append to conversation history, and invoke the model again. The callback list in options must be constructed from verified capabilities. Do not reuse a list of administrative tools as default options for all requests.

## 8. Selecting tools by user and tenant

Suppose a system has three capabilities:

- `ORDER_READ`: view orders within the granted scope.
- `ORDER_CANCEL`: cancel orders when status permits.
- `USER_ADMIN`: administer user accounts.

Upon receiving a request, the application authenticates the user first, reads capabilities from a trusted authorization source, and selects the corresponding callbacks:

```java
public String ask(String question, AuthenticatedActor actor) {
    List<ToolCallback> allowedTools = new ArrayList<>();

    if (authorizationService.hasCapability(actor, "ORDER_READ")) {
        allowedTools.add(orderLookupTool);
    }

    if (authorizationService.hasCapability(actor, "ORDER_CANCEL")) {
        allowedTools.add(orderCancellationTool);
    }

    if (authorizationService.hasCapability(actor, "USER_ADMIN")) {
        allowedTools.add(userAdministrationTool);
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

The example assumes `chatClient` has no sensitive `defaultTools`, because `.tools(allowedTools)` adds to the default set. `actor` must come from the server's authentication layer, never from prompt content or a user-submitted JSON field.

For multi-tenant data, the tool list may be identical across tenants, yet data scoping must still be enforced inside the service. For example, two users both holding `ORDER_READ` still must not be able to view each other's orders.

## 9. Checking permissions at execution time

The tool list sent to the model merely informs the model of the actions it may request. The model can send invalid arguments, repeat tool calls, or request a resource the user is not permitted to view. Therefore, the callback/service must verify permissions before causing side effects or returning data.

```java
@Component
public class OrderTools {

    private final OrderService orderService;
    private final CurrentActor currentActor;
    private final OrderAuthorizationService orderAuthorization;

    public OrderTools(
            OrderService orderService,
            CurrentActor currentActor,
            OrderAuthorizationService orderAuthorization) {
        this.orderService = orderService;
        this.currentActor = currentActor;
        this.orderAuthorization = orderAuthorization;
    }

    @Tool(description = "Look up an order that the current user is permitted to view")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        AuthenticatedActor actor = currentActor.requireAuthenticated();
        orderAuthorization.requireCanRead(actor, orderId);
        return orderService.findVisibleOrder(orderId, actor.tenantId());
    }
}
```

In this example, the actor is obtained from a server-side authentication component. `ToolContext` can carry `requestId`, `tenantId`, or internal request data across tool calls; however, context does not prove authorization by itself. If you use context to pass the actor, accept only server-created values and still re-verify in the service.

For data-modifying tools, authorization checks must cover both the action and the specific resource:

- Does the actor hold the order-cancellation capability?
- Does the order belong to the actor's tenant?
- Does the current order state allow cancellation?
- Is this command a duplicate caused by a retry?
- Does the action require user confirmation before execution?

If using `@Tool(requiresConfirmation = true)` for sensitive operations, Spring AI can pause the tool-calling loop so the user can approve or deny it. Confirmation only adds an approval step; the service must still authenticate and authorize at execution time.

## 10. Auditing invocation paths that could widen tool scope

When reviewing a Spring AI application, check the following sources:

| Source | Audit Question |
| --- | --- |
| `@Tool` object | Which requests pass this object into `.tools(...)`? |
| `ToolCallback` bean | Is the bean in the resolver, and is it supplied to `ChatClient`? |
| `ToolCallbackProvider` bean | Does the provider contain privileged callbacks? Is it passed per request or as a default? |
| `ChatClient.defaultTools(...)` | Which tools are shared across all requests of the client? |
| `ChatClient.tools(...)` | Is anyone mistakenly assuming request-level tools replace default tools? |
| `ToolCallbackResolver` | Does the resolver hold callbacks outside the request's set? |
| Resolution fallback | Is `spring.ai.tools.resolution.fallback.enabled` enabled? |
| `ChatModel` default options | Do request options replace the default tool list? |
| MCP provider | Are external server tools being added to requests? Are sources and tool names filtered? |
| Business service | Do all call paths verify actor, tenant, and resource-level permissions? |

For MCP, an auto-configured provider does not mean it is automatically attached to `ChatClient`; the application must inject and wire the provider explicitly. When combining local tools and MCP tools, check for duplicate names and include only tools from trusted sources in requests.

## 11. Testing registration and execution policies

Test three outcomes separately: which tool definitions are sent, whether callbacks are resolved, and whether the service permits execution.

| Scenario | Expected Outcome |
| --- | --- |
| Request not granted admin tools | Admin tool definitions do not appear in the request sent to the model. |
| Callback bean exists, but request does not attach it | With default fallback disabled, the tool does not execute from the request's callback list. |
| Resolution fallback enabled | Explicitly verify which callbacks the resolver can return; prevent unintended sensitive tools from slipping in. |
| Regular user request calls an admin tool name | Service rejects for insufficient permissions, even if the tool call is resolved. |
| User A requests User B's data | Service denies or returns a result without leaking out-of-scope data. |
| Tenant A submits a resource ID belonging to Tenant B | Tenant isolation enforced at the repository/service layer. |
| Client has sensitive default tools | Test confirms `.tools(...)` does not remove them; client configuration must be narrowed. |
| Model sends spoofed actor/tenant arguments | Service ignores identity in arguments and uses the trusted security context. |
| Tool call is retried | Side effects are not duplicated if business rules require idempotency. |

You can inspect the `ToolDefinition` list before sending a request by checking the callbacks/providers selected by the application. For integration tests, use a mock chat model to verify the tool list and simulate tool calls. There is no need to call a real model to test service authorization.

A minimum test suite should verify:

1. An actor with read permission succeeds when calling the lookup tool.
2. An actor without permission cannot invoke the service successfully, even when calling the callback directly.
3. An actor authorized for Tenant A cannot read resources belonging to Tenant B.
4. A data-writing tool does not run before the required confirmation step.
5. Both disabled and enabled resolver fallback behaviors match the deployment configuration.
6. The default client does not inadvertently grant sensitive tools to ordinary requests.

## 12. Safe registration workflow

When adding a new tool, follow this sequence:

1. Define the tool's action, input data, and output.
2. Create the appropriate `@Tool`, `MethodToolCallback`, or `FunctionToolCallback`.
3. Register the callback or provider in the needed scope.
4. Identify which actor/tenant groups are permitted to invoke the tool.
5. Select callbacks based on authenticated permissions before building the request.
6. Audit `defaultTools`, callback providers, resolvers, and resolution fallback.
7. Place authorization checks inside the callback/service to block unexpected invocation paths too.
8. Add auditing, idempotency, timeouts, and confirmation for impactful operations.
9. Test both the tool list sent to the model and server-side execution decisions.

## Key takeaways

- `@Tool` marks a method; `@Component` manages the object. Neither automatically makes a tool appear in every `ChatClient` request.
- `ToolCallback` beans are discovered by Spring AI 2.1.x via `ToolCallbackResolver`, but name-based resolution does not mean the tool definition is automatically sent to the model.
- `ChatClient.defaultTools(...)` applies to all requests from the client; request-level `.tools(...)` adds to the default set.
- `spring.ai.tools.resolution.fallback.enabled` defaults to `false`. Enabling fallback can allow callbacks in the resolver to be called even when the request did not attach them.
- A tool definition only describes the tool to the model. The model does not grant permissions to users and does not execute services itself.
- Authorization must rely on the authenticated identity and specific resource, checked in the business callback/service.
- Sensitive tools require appropriate confirmation, auditing, impact limits, and retry controls.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Reference — Tool Resolution](https://docs.spring.io/spring-ai/reference/api/tools.html#_tool_resolution)
- [Spring AI Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI Reference — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI Upgrade Notes — Upgrading Tool Calling from 1.x to 2.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

The examples and fallback rules in this lesson are based on Spring AI 2.1.x. If your application uses another branch, re-check tool registration APIs, resolvers, and options precedence against the documentation for that exact version.
