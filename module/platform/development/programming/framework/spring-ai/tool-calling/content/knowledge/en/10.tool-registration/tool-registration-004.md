# Combining POJO, ToolCallback, and ToolCallbackProvider by API Version

Spring AI lets you register tools at three levels: passing a POJO with `@Tool` methods directly, passing a pre-built `ToolCallback`, or bundling multiple callbacks into a `ToolCallbackProvider` source. All three converge on the same contract: the model sees the name, description, and input schema; the application is responsible for executing the callback and returning the result to the conversation.

The registration API changed between Spring AI 1.x and 2.x. In 1.x, `ChatClient` separated methods for POJOs (`tools`) and callbacks/providers (`toolCallbacks`). Starting in 2.0, `tools(Object...)` and `defaultTools(Object...)` uniformly accept POJOs, callbacks, providers, arrays, and collections. Some legacy APIs still exist in 2.x, but they are deprecated.

This article uses an inventory lookup example to explain the role of each registration style, how to combine them, how to pick the API by version, and important considerations around tool scope, permissions, duplicate names, and testing.

## 1. Three tool representations

### 1.1. POJO with @Tool methods

A POJO is a plain Java object. One or more methods are annotated with `@Tool` so Spring AI can create the corresponding callbacks.

~~~java
@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "lookupInventory",
        description = "Look up the inventory quantity of a SKU at a warehouse."
    )
    public StockView lookupInventory(
            @ToolParam(description = "SKU code to look up") String sku,
            @ToolParam(description = "Warehouse code, e.g., HANOI") String warehouse) {

        return inventoryService.lookup(sku, warehouse);
    }
}
~~~

When you pass this instance to `ChatClient`, Spring AI inspects the `@Tool`-annotated methods and builds a definition and callback for each method. The application author does not need to manually reflect on `Method` or construct a `ToolDefinition`.

POJOs fit best when the application owns the business method source code, wants to group related tools in one class, and can infer the schema from the Java signature and annotations.

A single POJO can contain multiple `@Tool` methods. Each method becomes a separate tool; tool names must be unique within the tool set sent to the model.

### 1.2. ToolCallback

`ToolCallback` is the lower-level execution contract. It encapsulates the definition seen by the model and the handling logic when the application receives a tool-call request.

~~~java
public interface ToolCallback {

    ToolDefinition getToolDefinition();

    ToolMetadata getToolMetadata();

    String call(String toolInput);

    String call(String toolInput, ToolContext toolContext);
}
~~~

`ToolDefinition` holds the name, description, and JSON input schema. `ToolMetadata` holds metadata controlling how the framework handles the result, such as whether to return the result directly to the caller or send it back to the model.

Spring AI provides built-in implementations such as:

- `MethodToolCallback`: creates a callback from a Java method.
- `FunctionToolCallback`: creates a callback from a `Function`, `Supplier`, `Consumer`, or `BiFunction`.

Applications can also implement `ToolCallback` themselves when they need full control over remote service invocation, data transformation, or integration with a custom tool system.

Use callbacks directly when the callback is already constructed in a configuration layer or shared module, when custom schema/metadata is needed, when you want to inject callbacks as Spring beans, or when combining multiple tool types in the same request.

### 1.3. ToolCallbackProvider

`ToolCallbackProvider` is a source supplying one or more `ToolCallback` instances. This interface has a `getToolCallbacks()` method returning the callbacks managed by the provider.

~~~java
public interface ToolCallbackProvider {
    ToolCallback[] getToolCallbacks();
}
~~~

A provider does not replace callbacks; it acts as a collection or distribution source for callbacks.

Spring AI provides implementations such as:

- `MethodToolCallbackProvider`: creates callbacks from objects with `@Tool` methods.
- `StaticToolCallbackProvider`: holds a static set of callbacks.
- MCP providers: obtain callbacks from tools exposed by an MCP server.

Example creating a provider from a POJO:

~~~java
@Bean
ToolCallbackProvider inventoryToolProvider(InventoryTools inventoryTools) {
    return MethodToolCallbackProvider.builder()
        .toolObjects(inventoryTools)
        .build();
}
~~~

Providers are useful when a group of tools needs to be packaged and passed as a single unit, or when tool sources are determined at configuration time.

## 2. Relationship between POJO, ToolCallback, and ToolCallbackProvider

These three types represent three levels of representation and packaging for the same set of tools.

~~~mermaid
flowchart TD
    A["POJO with @Tool methods"] --> B["MethodToolCallbackProvider or ToolCallbacks.from(...)"]
    B --> C["One or more ToolCallbacks"]
    D["MethodToolCallback / FunctionToolCallback"] --> C
    E["Custom ToolCallback"] --> C
    C --> F["ToolCallbackProvider (optional for grouping)"]
    C --> G["ChatClient"]
    F --> G
    A --> G
    G --> H["ToolCallingAdvisor / ToolCallingManager"]
    H --> I["Execute callback"]
    I --> J["Tool result"]
    J --> G
~~~

| Type | Responsibility | Example |
|---|---|---|
| POJO | Declares business methods with annotations | `InventoryTools` |
| ToolCallback | Represents one tool with schema and execution logic | `MethodToolCallback` |
| ToolCallbackProvider | Supplies a set of callbacks | `MethodToolCallbackProvider` |
| ChatClient | Accepts tool sources and sends definitions to the model | `ChatClient` |
| ToolCallingManager | Finds and executes callbacks on a tool call | `ToolCallingManager` |

A POJO can be converted into callbacks by Spring AI directly on the request. If you need to keep callbacks for reuse, use `ToolCallbacks.from(...)` or `MethodToolCallbackProvider`. If callbacks already exist, register them directly without wrapping them back into a POJO.

## 3. Registering a POJO directly

The shortest approach is to pass an instance with `@Tool` methods directly to `ChatClient`:

~~~java
String answer = chatClient.prompt()
    .user("Check inventory for SKU-100 at the Hanoi warehouse.")
    .tools(inventoryTools)
    .call()
    .content();
~~~

Spring AI builds callbacks from the `@Tool`-annotated methods in `inventoryTools` and includes the tool definitions in the request.

If the tool needs server-side data such as a tenant ID, pass it via `toolContext`:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(inventoryTools)
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
~~~

`authenticatedTenantId` must come from the authenticated principal or security context. Never take this value from the user's question or ask the model to generate it.

### 3.1. Registering a POJO as a default tool

If a group of tools must always be present on every request of a `ChatClient`, register it at the builder level:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultTools(inventoryTools)
    .build();
~~~

Default tools are shared across requests created from that builder. This is appropriate for common, broadly accessible, low-risk read tools.

Do not place data-deletion tools, transaction creation tools, or role-restricted operations into shared default tools. For such tools, check permissions first and then supply them per request.

## 4. Converting a POJO to callbacks explicitly

When you want to hold onto callbacks to inject or pass across layers, use the `ToolCallbacks.from(...)` utility:

~~~java
ToolCallback[] inventoryCallbacks =
    ToolCallbacks.from(inventoryTools);
~~~

Each `@Tool` method produces one callback in the array. You can pass this array into `ChatClient`'s tool registration API.

If you want to wrap a callback array into a provider:

~~~java
ToolCallbackProvider inventoryProvider =
    ToolCallbackProvider.from(inventoryCallbacks);
~~~

Or use `MethodToolCallbackProvider` to build a provider directly from POJOs:

~~~java
ToolCallbackProvider inventoryProvider =
    MethodToolCallbackProvider.builder()
        .toolObjects(inventoryTools)
        .build();
~~~

Both approaches return a provider supplying the callbacks. `MethodToolCallbackProvider` fits when the source consists of objects with `@Tool` methods; `ToolCallbackProvider.from(...)` fits when callbacks have already been created.

### 4.1. Combining multiple POJOs

A provider can accept multiple tool objects:

~~~java
@Bean
ToolCallbackProvider businessToolProvider(
        InventoryTools inventoryTools,
        CustomerTools customerTools,
        OrderTools orderTools) {

    return MethodToolCallbackProvider.builder()
        .toolObjects(inventoryTools, customerTools, orderTools)
        .build();
}
~~~

`@Tool` methods across the objects are aggregated into a single callback set. Before passing the provider into a request, ensure tool names do not collide.

This grouping works well when a business assistant needs several clearly bounded functional groups, such as product, customer, and order lookup.

## 5. Registering a ToolCallback directly

Once a callback has been created, pass it directly to `ChatClient`.

Example building a callback with `FunctionToolCallback`:

~~~java
public record InventoryQuery(
    String sku,
    String warehouse
) {}

@Bean
ToolCallback lookupInventoryCallback(InventoryService inventoryService) {
    return FunctionToolCallback.builder(
            "lookupInventory",
            (InventoryQuery query) ->
                inventoryService.lookup(query.sku(), query.warehouse())
        )
        .description("Look up inventory quantity by SKU and warehouse.")
        .inputType(InventoryQuery.class)
        .build();
}
~~~

Inject the callback wherever it is needed:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(lookupInventoryCallback)
    .call()
    .content();
~~~

A callback can also be registered as a default tool:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultTools(lookupInventoryCallback)
    .build();
~~~

This approach is useful when exposing a tool from a service method or lambda while explicitly controlling the name, description, input type, and schema.

If using a custom `ToolCallback` implementation, ensure the tool name is unique, the input schema matches what `call(...)` handles, context is forwarded properly, the result is appropriately formatted, and exceptions are handled according to your application's safety policy.

## 6. Combining POJO, ToolCallback, and ToolCallbackProvider in the same request

Starting in Spring AI 2.x, the `tools(Object...)` and `defaultTools(Object...)` APIs accept multiple tool representations. You can mix POJOs, callbacks, and providers in a single call:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(
        inventoryTools,
        lookupInventoryCallback,
        customerToolProvider
    )
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
~~~

In this example:

- `inventoryTools` is a POJO containing `@Tool` methods.
- `lookupInventoryCallback` is a pre-built callback.
- `customerToolProvider` supplies a group of callbacks.
- `toolContext` passes server-side data for execution.

This is a flexible registration style when one request needs tools from multiple sources. However, the final tool set still must be checked for duplicate names and access permissions before sending to the model.

## 7. API differences between Spring AI 1.x and 2.x

`ToolCallbackProvider` and `ToolCallback` have existed since Spring AI 1.0. The notable differences lie in how `ChatClient` accepts them and how the framework manages the tool execution loop.

### 7.1. Registration methods

| Requirement | Spring AI 1.0.x | Spring AI 2.x |
|---|---|---|
| Pass a `@Tool` POJO per request | `tools(pojo)` | `tools(pojo)` |
| Pass callbacks per request | `toolCallbacks(callbacks)` | `tools(callbacks)` |
| Pass a provider per request | `toolCallbacks(provider)` | `tools(provider)` |
| Default POJO | `defaultTools(pojo)` | `defaultTools(pojo)` |
| Default callbacks/provider | `defaultToolCallbacks(...)` | `defaultTools(...)` |
| Mix multiple kinds in one call | Use type-specific methods | `tools(Object...)` supports mixing POJOs, callbacks, providers, arrays, and collections |

In Spring AI 1.0.x, `toolCallbacks(...)` and `defaultToolCallbacks(...)` were used for `ToolCallback` or `ToolCallbackProvider`. POJOs with `@Tool` were passed via `tools(...)` and `defaultTools(...)`.

Starting in Spring AI 2.0, `tools(Object...)` and `defaultTools(Object...)` unify registration. Multiple tool kinds can be passed in a single call. `toolCallbacks(...)` and `defaultToolCallbacks(...)` are retained in some 2.x releases for compatibility, but they are deprecated; prefer the unified API.

### 7.2. Differences in merging default tools and request tools

This change directly affects permission design:

- In Spring AI 1.0.x, if a request provides its own tools, the request-level tool set can replace the default tool set.
- In Spring AI 2.1.0, request-level `.tools(...)` is added to `.defaultTools(...)`. The final tool set is the union of both sets.

Example:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultTools(inventoryReadTools)
    .build();

String answer = chatClient.prompt()
    .user(question)
    .tools(orderWriteCallback)
    .call()
    .content();
~~~

In Spring AI 2.1.0, the request above has both the default `inventoryReadTools` and the request-level `orderWriteCallback`.

This matters when controlling tools by role. If a sensitive tool must not appear in certain requests, do not register it in the default tools of a shared client. Build clients with tailored default sets or manage the tool set by context before sending requests.

### 7.3. Changes from Spring AI 1.x to 2.x

| Legacy API or Behavior | Usage in 2.x |
|---|---|
| `toolCallbacks(...)` on `ChatClient` request | Use `tools(...)` |
| `defaultToolCallbacks(...)` on builder | Use `defaultTools(...)` |
| `tools(Consumer<ToolSpec>)` | Removed; pass POJOs, callbacks, or providers directly |
| `toolNames(...)` and `SpringBeanToolCallbackResolver` | Removed |
| Bare `Function` bean looked up by name | Declare a `ToolCallback` bean, e.g., `FunctionToolCallback` |
| Internal execution loop inside each `ChatModel` | Use `ChatClient` with `ToolCallingAdvisor` or orchestrate manually with `ToolCallingManager` |

In 1.x, you could declare a `Function` bean and have the resolver look it up by tool name. As of 2.0, that mechanism has been removed. Create an explicit `FunctionToolCallback` and register the callback instead.

Migration example:

~~~java
// Legacy 1.x pattern: plain function bean resolved via toolNames(...)
@Bean
Function<InventoryQuery, StockView> lookupInventory(
        InventoryService inventoryService) {
    return inventoryService::lookup;
}
~~~

~~~java
// 2.x pattern: explicit ToolCallback registration
@Bean
ToolCallback lookupInventory(
        InventoryService inventoryService) {

    return FunctionToolCallback.builder(
            "lookupInventory",
            inventoryService::lookup
        )
        .description("Look up inventory by SKU and warehouse.")
        .inputType(InventoryQuery.class)
        .build();
}
~~~

In 2.x, inject the callback and pass it to the request:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(lookupInventory)
    .call()
    .content();
~~~

### 7.4. ChatClient vs. direct ChatModel

In Spring AI 1.x, each `ChatModel` implementation could manage its own internal tool-calling loop. Starting in 2.0, this execution loop was moved out of `ChatModel`.

In 2.x:

- Use `ChatClient` so the framework automatically registers `ToolCallingAdvisor` and executes the tool-calling loop.
- If you call `ChatModel.call(prompt)` directly, the response may contain tool call requests, but callbacks will not run automatically.
- When orchestrating manually, the application must inspect tool calls in the response, use `ToolCallingManager` to execute them, and send the updated conversation history back to the model.

Do not copy 1.x tool orchestration examples directly into 2.x without checking the version. Passing callbacks in `ChatModel` options alone does not mean callbacks will be executed automatically in 2.x.

## 8. ToolCallbackProvider in Spring applications

You can declare a provider as a bean for reuse:

~~~java
@Configuration(proxyBeanMethods = false)
class InventoryToolConfiguration {

    @Bean
    ToolCallbackProvider inventoryToolProvider(
            InventoryTools inventoryTools,
            CustomerTools customerTools) {

        return MethodToolCallbackProvider.builder()
            .toolObjects(inventoryTools, customerTools)
            .build();
    }
}
~~~

In Spring AI 2.x, inject the provider into the client:

~~~java
@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient inventoryAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider inventoryToolProvider) {

        return builder
            .defaultTools(inventoryToolProvider)
            .build();
    }
}
~~~

If the application has multiple providers, use bean names or `@Qualifier` to inject the right source:

~~~java
@Bean
ChatClient orderAssistant(
        ChatClient.Builder builder,
        @Qualifier("orderToolProvider") ToolCallbackProvider orderTools) {

    return builder
        .defaultTools(orderTools)
        .build();
}
~~~

Do not create one giant provider holding every tool across all modules if individual assistants only need a small subset. Grouping providers by capability helps control tool scope, simplifies testing, and avoids sending excessive schemas to the model.

### 8.1. Providers and ToolCallbackResolver

`ToolCallbackResolver` is the mechanism for resolving callbacks by tool name. Spring AI can construct a resolver from `ToolCallback` beans and `ToolCallbackProvider` beans in the application context.

Distinguish two behaviors:

- Registering callbacks/providers as beans helps the application manage and reuse them.
- Passing callbacks/providers into `.tools(...)` or `.defaultTools(...)` explicitly defines the tool set attached to requests.

From Spring AI 2.0.1 onward, fallback resolution across the entire resolver when a tool is not attached to the request is disabled by default. Therefore, do not assume that merely declaring a `ToolCallback` bean makes it callable by every request.

You can enable fallback via `spring.ai.tools.resolution.fallback.enabled=true`, but doing so risks allowing any resolvable tool to be invoked if the model requests the matching name. Enable it only when the resolver is strictly scoped by permissions and context. For typical applications, explicit per-request or per-client registration is much easier to control.

## 9. Design rules when combining multiple tool sources

### 9.1. Avoid duplicate tool names

The tool name is the identifier the model uses to request an operation. Two callbacks with the same name in one tool set create ambiguity.

Example to avoid:

~~~java
ToolCallback inventoryBySku = ...;  // name = lookupInventory
ToolCallback inventoryByCode = ...; // name = lookupInventory
~~~

Assign distinct names by action or scope:

- `lookupInventoryBySku`
- `lookupInventoryByWarehouse`
- `searchInventory`

When combining POJOs, callbacks, and providers, check names across the merged set rather than only within each source individually. `ChatClient` 2.1.0 checks for duplicate names in the registered tool set and throws an error on conflict.

### 9.2. Restrict tools per request

Provide only the tools needed for the current task. For example:

- A lookup assistant receives only read-only tools.
- An order management assistant receives only order view and update tools matching the user's permissions.
- Payment or data-deletion tools are provided only after authorization and confirmation checks.

Tool definitions sent to the model are not a security boundary. The backend must still enforce authorization on every execution, even when the callback was chosen from a trusted provider.

### 9.3. Do not store request state in singleton tools

Spring-managed POJOs are typically singletons. Never store tenant ID, user ID, or request-specific data in fields that could be shared across concurrent requests.

Pass request data via `ToolContext`:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(inventoryTools)
    .toolContext(Map.of(
        "tenantId", authenticatedTenantId,
        "userId", authenticatedUserId
    ))
    .call()
    .content();
~~~

The `@Tool` method accepts `ToolContext` to retrieve that data. The context must be built by the application from the authenticated identity; never read it from JSON arguments generated by the model.

### 9.4. Choosing the right registration approach

| Scenario | Suitable Approach |
|---|---|
| A few business methods in a module | POJO with `@Tool` |
| Callback with custom schema or metadata | `ToolCallback` |
| A group of POJOs to bundle as a shared source | `MethodToolCallbackProvider` |
| Already have a list of callbacks | `ToolCallbackProvider.from(...)` or callback array |
| Tool source from an MCP server | MCP `ToolCallbackProvider`, explicitly registered |
| Tools vary per user/request | Build callback/provider set after permission checks and pass per request |

## 10. Testing tool registration

Tests should verify both callback creation and the final tool set used by requests.

| Case | What to Verify |
|---|---|
| POJO with one `@Tool` method | Produces one callback with expected name and description |
| POJO with multiple methods | Each method produces a callback |
| POJO with no `@Tool` | Provider reports a clear configuration error |
| ToolCallback bean | Bean is injected properly and has a valid `ToolDefinition` |
| ToolCallbackProvider | `getToolCallbacks()` returns the expected set of callbacks |
| Multiple tool sources | Callbacks merge according to the version's API semantics |
| Duplicate names | Registration is rejected or caught before calling the model |
| Role-based tools | Unprivileged users do not receive sensitive tools |
| ToolContext | Server-side context reaches the callback |
| Version-specific API | Uses the right 1.x or 2.x methods with no deprecated/removed APIs |

Example testing a provider:

~~~java
@Test
void providerContainsInventoryTool() {
    ToolCallbackProvider provider =
        MethodToolCallbackProvider.builder()
            .toolObjects(new InventoryTools(inventoryService))
            .build();

    ToolCallback[] callbacks = provider.getToolCallbacks();

    assertThat(callbacks)
        .extracting(callback -> callback.getToolDefinition().name())
        .contains("lookupInventory");
}
~~~

Example testing callbacks created from a POJO:

~~~java
@Test
void pojoCreatesExpectedCallbacks() {
    ToolCallback[] callbacks = ToolCallbacks.from(inventoryTools);

    assertThat(callbacks)
        .extracting(callback -> callback.getToolDefinition().name())
        .contains("lookupInventory");
}
~~~

Beyond unit tests, use a mock model to verify requests contain the exact expected tool set. There is no need to call a real AI provider in every test run. Smoke tests against a real provider should be separated to verify tool-calling compatibility.

## 11. Upgrade and deployment checklist

- [ ] Confirm the Spring AI version managed by your BOM.
- [ ] Use `tools(...)` for POJOs in both 1.x and 2.x.
- [ ] On 1.x, use `toolCallbacks(...)` for callbacks/providers.
- [ ] On 2.x, prefer `tools(Object...)` for POJOs, callbacks, and providers.
- [ ] On the builder, use `defaultToolCallbacks(...)` in 1.x and `defaultTools(...)` in 2.x.
- [ ] Migrate bare `Function` beans and `toolNames(...)` to explicit `ToolCallback` beans when upgrading to 2.x.
- [ ] Do not confuse bean discovery with attaching tools to a request.
- [ ] Check the merge semantics of default tools and request tools for your version.
- [ ] Ensure tool names are unique across the merged set.
- [ ] Do not register sensitive tools as defaults for all requests.
- [ ] Pass tenant/user context from a trusted server-side source.
- [ ] Test access control and the actual tool set before deploying.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): POJOs, `ToolCallback`, `ToolCallbackProvider`, request-level registration, and default tools.
- [Spring AI 2.1.0 — Tool Specification Reference](https://docs.spring.io/spring-ai/reference/api/tools.html#tool-specification-reference): callback contract, tool definition, metadata, and tool resolution.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): removed APIs, resolver changes, and migration from 1.x.
- [Spring AI 1.0.9 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html): `tools`, `toolCallbacks`, `defaultTools`, and `defaultToolCallbacks` APIs in 1.0.x.
- [ToolCallbackProvider API — 1.0.x](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/ToolCallbackProvider.html): provider contract and `from(...)` factory.
- [MethodToolCallbackProvider API — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallbackProvider.html): provider creating callbacks from `@Tool` methods.

Choose your registration style according to the Spring AI version your project uses. Whether tools are declared as POJOs, callbacks, or providers, the application still needs to manage the permitted tool set, enforce authorization in the backend, and validate schemas before sending requests to the model.
