# Static Resolution from a Known Set of ToolCallbacks

In Spring AI, `ToolCallbackResolver` is responsible for finding a callback by tool name. With static resolution, the application provides a known set of `ToolCallback` instances upfront; `StaticToolCallbackResolver` uses that set to return the matching callback when `ToolCallingManager` needs to execute a tool call.

Three responsibilities must be distinguished:

- **Tool registration:** deciding which tool definitions are sent to the model.
- **Tool resolution:** finding the implementation corresponding to the tool name in the model's request.
- **Tool execution:** invoking the callback, passing arguments and context, and receiving the result.

`StaticToolCallbackResolver` only performs the second task. It does not send schemas to the model on its own and does not execute business logic itself. This article focuses on a finite set of callbacks known before the application handles requests, along with how Spring AI 2.x uses the resolver inside the tool calling loop.

## 1. What Problem Does ToolCallbackResolver Solve?

The model returns a tool call with a name, for example `lookupInventory`, and a JSON arguments string:

~~~json
{
  "sku": "SKU-100",
  "warehouse": "HANOI"
}
~~~

The application needs to locate an implementation that can handle that tool name. `ToolCallbackResolver` defines the lookup contract:

~~~java
public interface ToolCallbackResolver {

    @Nullable
    ToolCallback resolve(String toolName);
}
~~~

The `resolve` method takes a tool name and returns the corresponding `ToolCallback`. If not found, the result may be `null`.

A callback holds both the definition and the execution logic:

- `getToolDefinition()` provides the name, description, and input schema.
- `getToolMetadata()` provides metadata controlling how results are handled.
- `call(toolInput)` or `call(toolInput, toolContext)` executes the tool.

The resolver only finds the callback. `ToolCallingManager` is the component that orchestrates execution: receiving tool calls, locating callbacks, invoking them, collecting tool results, and building the next conversation history.

## 2. Static Resolution from a Known Callback Set

`StaticToolCallbackResolver` is a `ToolCallbackResolver` implementation backed by a static registry. Its constructor accepts a list of callbacks:

~~~java
public StaticToolCallbackResolver(List<ToolCallback> toolCallbacks)
~~~

For example, suppose an application has two read tools:

~~~java
ToolCallback inventoryLookup = ...;
ToolCallback customerLookup = ...;

ToolCallbackResolver resolver =
    new StaticToolCallbackResolver(
        List.of(inventoryLookup, customerLookup)
    );
~~~

When looking up a tool:

~~~java
ToolCallback callback = resolver.resolve("lookupInventory");

if (callback == null) {
    throw new IllegalArgumentException("Requested tool was not found");
}
~~~

The callback set is fixed when the resolver is created. The application knows in advance which tools can be resolved; there is no need to query a database or call a remote discovery service on every lookup.

This works well when:

- The tool list is stable across application configuration.
- Tools are built from Spring beans or factories at startup.
- You want to inspect and control the callback set before allowing resolution.
- You need a simple lookup mechanism with minimal external infrastructure dependencies.

If the tool list must change in real time, per tenant, or by user permissions, a shared static registry may not fit. In that case, consider building a per-request callback set or implementing a resolver with a dynamic lookup strategy.

## 3. Resolution and Execution Flow

In the tool calling loop, the model only returns a request. The application is responsible for finding the callback and invoking it.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant M as Model
    participant A as ToolCallingAdvisor
    participant T as ToolCallingManager
    participant R as StaticToolCallbackResolver
    participant B as ToolCallback

    U->>C: Request inventory lookup
    C->>M: Prompt and tool definitions
    M-->>A: Tool call lookupInventory + JSON
    A->>T: Request tool call execution
    T->>T: Search callbacks in request tool set
    alt Callback attached to request
        T->>B: call(JSON arguments, ToolContext)
        B-->>T: Tool result
    else Callback not in request and fallback enabled
        T->>R: resolve("lookupInventory")
        R-->>T: Matching ToolCallback or null
        alt Callback found
            T->>B: call(JSON arguments, ToolContext)
            B-->>T: Tool result
        else Callback not found
            T-->>A: Tool unresolved
        end
    else Callback not in request and fallback disabled
        T-->>A: Tool execution not permitted
    end
    T-->>A: ToolExecutionResult
    A->>M: Conversation history with tool result
    M-->>C: Final answer
    C-->>U: Result
~~~

Key steps:

1. The application creates or configures the `ToolCallback` instances.
2. The resolver holds the known callback set.
3. The request supplies appropriate tool definitions so the model can choose among them.
4. The model returns a tool call with a name and arguments.
5. `ToolCallingManager` looks up the callback by name. If the callback is absent from the request's tool set and fallback is enabled, the manager can consult the resolver.
6. The manager invokes the callback, passing JSON arguments and `ToolContext`.
7. The result is appended to the conversation history so the model can produce the next response.

One point to keep in mind: having a callback in the resolver does not mean the model has seen the tool definition. Exposing a tool to the model and finding the callback at execution time are two separate steps.

## 4. Creating StaticToolCallbackResolver from Specific Callbacks

Suppose the application already has two callbacks:

~~~java
public record InventoryQuery(String sku, String warehouse) {}

@Bean
ToolCallback lookupInventory(InventoryService inventoryService) {
    return FunctionToolCallback.builder(
            "lookupInventory",
            (InventoryQuery query) ->
                inventoryService.lookup(query.sku(), query.warehouse())
        )
        .description("Look up inventory by SKU and warehouse code.")
        .inputType(InventoryQuery.class)
        .build();
}

@Bean
ToolCallback lookupCustomer(CustomerService customerService) {
    return FunctionToolCallback.builder(
            "lookupCustomer",
            customerService::lookup
        )
        .description("Look up a customer by customer ID.")
        .inputType(CustomerQuery.class)
        .build();
}
~~~

You can create a resolver from the callback beans:

~~~java
@Configuration(proxyBeanMethods = false)
class ToolResolutionConfiguration {

    @Bean
    ToolCallbackResolver toolCallbackResolver(
            List<ToolCallback> toolCallbacks) {

        return new StaticToolCallbackResolver(toolCallbacks);
    }
}
~~~

Spring injects beans of type `ToolCallback` into the list. The resolver can then look up callbacks by name.

This works when you want the resolver to know the entire set of registered callback beans. However, a global resolver might also include sensitive tools. If you need a narrow allowlist, inject specific callbacks instead of collecting all of them:

~~~java
@Bean
ToolCallbackResolver readOnlyToolResolver(
        @Qualifier("lookupInventory") ToolCallback inventory,
        @Qualifier("lookupCustomer") ToolCallback customer) {

    return new StaticToolCallbackResolver(
        List.of(inventory, customer)
    );
}
~~~

The second example limits the registry to the two lookup tools. Selecting specific beans makes the scope the resolver is allowed to know explicit.

### 4.1. Using ToolCallbacks.from with POJOs

If tools are declared using `@Tool` methods, you can convert the POJO into callbacks before constructing the resolver:

~~~java
ToolCallback[] callbacks = ToolCallbacks.from(inventoryTools);

ToolCallbackResolver resolver =
    new StaticToolCallbackResolver(
        List.of(callbacks)
    );
~~~

If there are multiple POJOs:

~~~java
List<ToolCallback> callbacks = new ArrayList<>();

callbacks.addAll(List.of(ToolCallbacks.from(inventoryTools)));
callbacks.addAll(List.of(ToolCallbacks.from(customerTools)));

ToolCallbackResolver resolver =
    new StaticToolCallbackResolver(callbacks);
~~~

From here, the resolver works purely with `ToolCallback`. It does not need to know whether a callback came from `@Tool`, `MethodToolCallback`, `FunctionToolCallback`, or a custom implementation.

## 5. Default Resolver in Spring Boot

When using Spring AI 2.1.0 Spring Boot auto-configuration, the framework auto-configures `StaticToolCallbackResolver` with:

- Beans of type `ToolCallback` in the application context.
- Callbacks produced by `ToolCallbackProvider` beans.

MCP providers are excluded from default collection to avoid listing tools from MCP servers prematurely. MCP has its own handling mechanism.

In standard cases, the application does not need to declare a resolver bean manually. Simply declare callback or provider beans, and pass tools to requests as needed.

Example of a callback bean injected into a request:

~~~java
String answer = chatClient.prompt()
    .user("Check SKU-100 at the Hanoi warehouse.")
    .tools(lookupInventory)
    .call()
    .content();
~~~

In this case, the callback is attached directly to the request. `ToolCallingManager` can find the callback from the request's tool set without relying on resolver fallback.

If you declare a custom `ToolCallbackResolver` bean, you replace the default resolver strategy. When doing so, ensure the new registry includes all callbacks the application intends to resolve. If you want to include callbacks supplied by providers, explicitly add those callbacks to the new set; do not assume a custom resolver automatically inherits the contents of the default resolver.

## 6. Distinguishing Tools Attached to Requests from Tools in the Resolver

This is the most important point when working with Spring AI 2.x.

`ChatClient` lets you attach tools directly:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultTools(inventoryReadCallback)
    .build();

String answer = client.prompt()
    .user(question)
    .tools(customerReadCallback)
    .call()
    .content();
~~~

In 2.x, per-request tools are added to the client's default tools. The final set of tools sent to the model is the union of both sets.

The resolver is a separate registry. It supports looking up callbacks by name when the manager needs to resolve a tool call not present in the request's callback list and fallback is enabled.

| Case | Tool definition sent to the model? | Can execute? |
|---|---|---|
| Callback attached directly via `.tools(...)` | Yes | Yes |
| Callback registered via `.defaultTools(...)` | Yes | Yes |
| Callback only in resolver, fallback off | Not automatically | Not via fallback |
| Callback only in resolver, fallback on | Resolver does not send schemas itself | Can be resolved if the model returns the exact name |
| Callback neither in request nor in resolver | No | No |

Do not rely on the resolver as a substitute for supplying tool definitions. The model needs the name, description, and schema to select tools reliably. A tool that exists only in a registry without being advertised may not be chosen accurately by the model.

## 7. Resolution Fallback in Spring AI 2.x

Before Spring AI 2.0.1, if the model returned a tool name not in the callback list attached to the request, `DefaultToolCallingManager` could fall back to the global `ToolCallbackResolver` to find the callback.

Since 2.0.1, this behavior is disabled by default. When fallback is off, only callbacks attached to the request are allowed to execute through the tool calling loop.

It can be enabled via a property:

~~~yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: true
~~~

Or when manually building `ToolCallingManager`:

~~~java
ToolCallingManager toolCallingManager =
    ToolCallingManager.builder()
        .toolCallbackResolver(toolCallbackResolver)
        .resolutionFallbackEnabled(true)
        .build();
~~~

The default value of `resolutionFallbackEnabled` is `false`.

When fallback is enabled, if the model requests a tool not present in the request's callback set, the manager can call the resolver to look up the callback by name. This mechanism is useful when the application actively routes by tool name and strictly controls the callback sources.

However, fallback turns every resolvable callback into an execution candidate if the model requests the matching name—including data-writing or destructive tools. Therefore, only enable it when the resolver is clearly scoped and the backend still enforces authorization at execution time.

### 7.1. When Should Fallback Be Enabled?

Consider enabling fallback if:

- The application maintains a tightly controlled static callback registry.
- Another orchestration layer decides which tool names should be executed.
- Independent authentication and authorization checks exist inside each callback.
- Scenarios where the model requests a name outside the request callback list have been tested.

Keep fallback disabled if:

- The tool set must vary by user or tenant.
- Requests should only be permitted to run a very narrow allowlist.
- The global resolver contains sensitive tools.
- The application has no way to constrain which tool names the model might request.

For most applications, attaching callbacks explicitly via `.tools(...)` or `.defaultTools(...)` makes each request's tool boundary much easier to reason about.

## 8. Differences Between Spring AI 1.x and 2.x

`ToolCallbackResolver` and `StaticToolCallbackResolver` have existed since Spring AI 1.0. However, how the resolver is used inside the tool calling loop has changed.

| Topic | Spring AI 1.0.x | Spring AI 2.x |
|---|---|---|
| StaticToolCallbackResolver | Looks up callbacks from a static list | Still used to look up callbacks from a static list |
| Default resolver | Typically used `DelegatingToolCallbackResolver` to coordinate multiple resolvers | `StaticToolCallbackResolver` is auto-configured from callback beans and providers |
| Bare Function/Supplier/Consumer/BiFunction beans | Had `SpringBeanToolCallbackResolver` to resolve by name | This bare bean resolver mechanism was removed |
| Registering by tool name | Had name-based APIs such as `toolNames(...)` | Prefers explicit `ToolCallback` registration |
| Fallback resolver | Resolver was used in the tool-name resolution flow | Since 2.0.1, fallback for unattached tools is disabled by default |

In Spring AI 1.0.x, the default `DelegatingToolCallbackResolver` could combine:

- `SpringBeanToolCallbackResolver`: located function beans such as `Function`, `Supplier`, `Consumer`, and `BiFunction`.
- `StaticToolCallbackResolver`: located registered `ToolCallback` instances.

Starting in Spring AI 2.0, the `SpringBeanToolCallbackResolver` pattern and bare function bean registration via `toolNames(...)` were removed. Wrap Java functions in `FunctionToolCallback` and register callbacks explicitly.

Example:

~~~java
@Bean
ToolCallback lookupInventory(InventoryService inventoryService) {
    return FunctionToolCallback.builder(
            "lookupInventory",
            inventoryService::lookup
        )
        .description("Look up inventory by SKU and warehouse.")
        .inputType(InventoryQuery.class)
        .build();
}
~~~

In 2.x, this bean can be discovered by the default static resolver. For the model to use the tool in normal requests, still pass the callback via `.tools(...)` or `.defaultTools(...)`. Bean discovery and attaching a tool to a request are two separate concerns.

## 9. When Do You Need a Custom ToolCallbackResolver?

`StaticToolCallbackResolver` works well when the callback set is known upfront and does not require querying external data sources. If callback selection depends on dynamic information, you can implement a custom `ToolCallbackResolver`.

Conceptual example:

~~~java
@Component
class AllowlistToolResolver implements ToolCallbackResolver {

    private final Map<String, ToolCallback> callbacks;

    AllowlistToolResolver(List<ToolCallback> allowedCallbacks) {
        this.callbacks = allowedCallbacks.stream()
            .collect(Collectors.toUnmodifiableMap(
                callback -> callback.getToolDefinition().name(),
                Function.identity()
            ));
    }

    @Override
    public ToolCallback resolve(String toolName) {
        return callbacks.get(toolName);
    }
}
~~~

This example still uses a known callback set, but builds its own immutable map for lookup. It is not a full per-tenant resolver; enforcing per-request authorization requires passing authenticated context into the resolver design or performing checks inside the callback.

If you must query a database, remote registry, or service discovery on each call, a custom resolver can handle that. In that case, add timeouts, caching, data source error handling, and lookup limits. Do not turn the resolver into the place where business logic executes; the resolver should only locate the implementation, while the callback handles the operation.

For small or medium static lists, `StaticToolCallbackResolver` is simpler and easier to test than a custom resolver.

## 10. Security Controls for a Static Registry

A global registry can hold callbacks with varying risk levels. Because fallback turns any resolvable callback into an execution candidate, the resolver must not be treated as an authorization mechanism.

Key principles:

- Include only necessary callbacks in the registry.
- Separate read callbacks from data-writing or transaction-creating callbacks.
- Do not register sensitive tools in a shared resolver without a clear reason.
- Enforce user, tenant, and permission checks inside the callback or business service.
- Obtain identity from the security context or server-supplied `ToolContext`.
- Never trust a tenant ID, user ID, or role sent by the model inside JSON arguments.
- Configure timeouts, call limits, and safe error handling.
- Never log API keys, tokens, personal data, or full sensitive arguments.

If the tool list depends on user permissions, the safest pattern is usually to construct a per-request callback allowlist and pass it explicitly to `ChatClient`. A global static resolver should contain only callbacks that are genuinely permitted to resolve application-wide.

## 11. Testing StaticToolCallbackResolver

You can test the resolver independently without calling an LLM. Basic cases include:

| Case | Expected Result |
|---|---|
| Tool name present in registry | Returns the exact callback |
| Tool name absent from registry | Returns `null` |
| Name differs from definition | Do not assume a callback will be found |
| Empty registry | No callback found |
| Two callbacks with duplicate names | Application validates the list and rejects configuration before creating the resolver |
| Callback selected | `ToolCallingManager` invokes the right callback |
| Fallback off | Tool not attached to request is not resolved via fallback |
| Fallback on | Tool not attached to request can be found from the resolver |
| Insufficient permissions in callback | Backend denies access before reading or modifying data |

Unit test example:

~~~java
@Test
void resolvesKnownToolByName() {
    ToolCallback inventoryCallback = mock(ToolCallback.class);

    when(inventoryCallback.getToolDefinition())
        .thenReturn(ToolDefinition.builder()
            .name("lookupInventory")
            .description("Look up inventory")
            .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "sku": { "type": "string" }
                  },
                  "required": ["sku"]
                }
                """)
            .build());

    ToolCallbackResolver resolver =
        new StaticToolCallbackResolver(List.of(inventoryCallback));

    assertThat(resolver.resolve("lookupInventory"))
        .isSameAs(inventoryCallback);
}
~~~

Testing an unknown name:

~~~java
@Test
void returnsNullForUnknownTool() {
    ToolCallbackResolver resolver =
        new StaticToolCallbackResolver(List.of());

    assertThat(resolver.resolve("unknownTool")).isNull();
}
~~~

Fallback can be tested at the `ToolCallingManager` level or in an integration test with Spring Boot configuration. Verify both states:

- `spring.ai.tools.resolution.fallback.enabled=false`: only callbacks attached to the request can execute.
- `spring.ai.tools.resolution.fallback.enabled=true`: missing callbacks can be resolved from the resolver.

There is no need to call a real model for resolver unit tests. Use mock callbacks and tool calls with deterministic names and arguments to verify the exact resolution branches.

## 12. Decision Flow for Choosing a Resolution Approach

You can decide using the following questions:

1. Is the tool list known and stable? Use `StaticToolCallbackResolver`.
2. Should the model only call tools attached to the request? Pass callbacks via `.tools(...)` or `.defaultTools(...)` and keep fallback disabled.
3. Does the manager need to resolve tool names not attached to the request? Configure the resolver and enable fallback in a controlled manner.
4. Does the tool list vary by user or tenant? Build a per-request allowlist or use a context-aware resolver with permission checks.
5. Do tools come from remote sources or MCP? Use the appropriate provider/resolver with timeouts and filtering before adding them to the allowed set.

`StaticToolCallbackResolver` is the right fit when the application knows the supported set of callbacks ahead of time. It keeps tool name lookup simple, testable, and controllable. Even so, the application must still clearly separate exposing tools to the model, resolving callbacks, and enforcing per-request callback execution permissions.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ToolCallbackResolver, StaticToolCallbackResolver, default registry, resolution fallback, and execution loop.
- [Spring AI 2.1.x — StaticToolCallbackResolver API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/resolution/StaticToolCallbackResolver.html): constructor accepting a list of ToolCallbacks and the resolve method.
- [Spring AI 2.1.x — ToolCallbackResolver API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/resolution/ToolCallbackResolver.html): name-based callback resolution contract.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): resolution fallback change from 2.0.1 and how to re-enable it.
- [Spring AI 1.0.x — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html): DelegatingToolCallbackResolver, StaticToolCallbackResolver, and SpringBeanToolCallbackResolver in 1.x.

API names and fallback behavior depend on the version. Always check the documentation matching your project's exact BOM version before configuring a resolver or upgrading from Spring AI 1.x.


