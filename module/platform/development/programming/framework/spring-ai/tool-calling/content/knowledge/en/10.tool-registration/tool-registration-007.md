# Detecting Duplicate Names Across Multiple Tool Sources

In Spring AI, the model calls tools by the name advertised in `ToolDefinition`. When an application combines tools from multiple sources—such as `@Tool` methods, `FunctionToolCallback`, custom callbacks, and MCP servers—all tool names appearing together in a single request must be unique. If two callbacks both advertise the name `search`, the model has no way to distinguish which callback should be executed.

The issue does not depend on whether the two callbacks live in the same Java class. Two callbacks with different implementations, different schemas, or from two different MCP servers still conflict if `getToolDefinition().name()` returns the same string. Therefore, you must validate the effective names after all sources have produced callbacks and before passing the callback set into `ChatClient` or `ChatModel`.

## Why do duplicate names cause errors?

The tool name is the routing key when Spring AI receives a tool call from the model. The model returns the name along with JSON arguments; `ToolCallingManager` uses that name to locate the matching callback. If two callbacks share the same name, routing becomes ambiguous.

For example, two business groups both declare a `search` method:

```java
class CustomerTools {
    @Tool(description = "Search customers by name or email")
    public String search(String query) {
        return "Customer results";
    }
}

class ProductTools {
    @Tool(description = "Search products by name or SKU")
    public String search(String query) {
        return "Product results";
    }
}
```

Without explicit names, both tools may end up using the default name `search`. The model cannot pick one over the other based on Java type or class name. It only sends the tool name it received in the definition.

Assign clear names right at the declaration site:

```java
class CustomerTools {
    @Tool(name = "customers_search", description = "Search customers by name or email")
    public String search(String query) {
        return "Customer results";
    }
}

class ProductTools {
    @Tool(name = "products_search", description = "Search products by name or SKU")
    public String search(String query) {
        return "Product results";
    }
}
```

The new names express both the business domain and the action. The model can pick the right tool, logs become easier to read, and developers can quickly trace which source created a callback.

## Sources that can produce duplicate names

A request's tool set can be assembled from multiple declaration styles:

| Source | How the Name Is Determined | Conflict Example |
| --- | --- | --- |
| Object with `@Tool` methods | Uses `name` in the annotation; if omitted, uses the method name | Two classes both have a `search` method. |
| `FunctionToolCallback` | Name passed to `FunctionToolCallback.builder(name, function)` | Two function beans both register `lookup`. |
| Custom `ToolCallback` | Name returned by `getToolDefinition().name()` | An internal callback and an adapter callback both use `getCustomer`. |
| `ToolCallbackProvider` | Name inside each callback returned by the provider | Two providers supply a `search` callback. |
| MCP server | Tool name advertised by the MCP server and preserved by the adapter callback | Two servers both expose a `search` tool. |

A common mistake is developing and testing each group separately so names do not collide locally. Only when the application composes the groups into a single request does the conflict appear. Always inspect the final tool list the request will use, not just individual classes in isolation.

## What to check in Spring AI 1.0.x

Spring AI requires unique tool names across the entire tool set provided to a chat request. `ToolCallingChatOptions` provides `validateToolCallbacks(...)` to validate a list of callbacks. MCP's `SyncMcpToolCallbackProvider` and `AsyncMcpToolCallbackProvider` also check for duplicate names when aggregating tools from MCP clients; the synchronous provider throws `IllegalStateException` if it detects a duplicate name across servers.

With `ChatClient` in Spring AI 1.0.x, runtime tools passed to a request replace the builder's default tool set when both are configured. Do not assume the default and runtime sets are always merged. However, a single request can still have duplicate names when the runtime set itself is assembled from multiple sources, or when the application aggregates callbacks manually before registration.

When calling `ChatModel` directly, the application typically builds `ToolCallingChatOptions` itself. Validate the callback list after merging sources and before sending the prompt. Do not rely on a specific provider or model eventually catching duplicate names; validating the callback set at the registration boundary catches errors early with clear source attribution.

## Collecting callbacks from multiple sources

The example below gathers callbacks from two `@Tool` groups, a function callback, and an MCP provider. Each source is labeled so error messages can pinpoint where a callback originated.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

record ToolSource(String sourceName, List<ToolCallback> callbacks) {}

List<ToolSource> sources = List.of(
        new ToolSource("customer-tools", Arrays.asList(ToolCallbacks.from(new CustomerTools()))),
        new ToolSource("product-tools", Arrays.asList(ToolCallbacks.from(new ProductTools()))),
        new ToolSource("inventory-function", List.of(inventoryCallback)),
        new ToolSource("mcp-provider", Arrays.asList(mcpToolCallbackProvider.getToolCallbacks()))
);
```

`ToolCallbacks.from(...)` converts `@Tool` methods into `ToolCallback` instances. Function callbacks can be built with `FunctionToolCallback.builder(...)`. Providers such as MCP return a callback array via `getToolCallbacks()`.

Note: if a `ToolCallbackProvider` detects duplicate names internally, calling `getToolCallbacks()` may throw an error before the list reaches the shared validation step. For an MCP provider, this happens when two MCP servers are aggregated and both advertise the same name. The MCP section below shows how to filter or rename before aggregating.

## Writing a duplicate-name check with source details

You can validate a callback list yourself using `getToolDefinition().name()`. The following helper both detects duplicates and lists the sources that registered that name:

```java
static List<ToolCallback> flattenAndValidate(List<ToolSource> sources) {
    List<ToolCallback> callbacks = new ArrayList<>();
    Map<String, List<String>> originsByName = new LinkedHashMap<>();

    for (ToolSource source : sources) {
        for (ToolCallback callback : source.callbacks()) {
            String toolName = callback.getToolDefinition().name();

            originsByName.computeIfAbsent(toolName, key -> new ArrayList<>())
                    .add(source.sourceName() + "/" + callback.getClass().getSimpleName());
            callbacks.add(callback);
        }
    }

    List<String> duplicates = originsByName.entrySet().stream()
            .filter(entry -> entry.getValue().size() > 1)
            .map(entry -> entry.getKey() + " <- " + String.join(", ", entry.getValue()))
            .toList();

    if (!duplicates.isEmpty()) {
        throw new IllegalStateException(
                "Duplicate tool names in registration set: " + String.join("; ", duplicates));
    }

    return List.copyOf(callbacks);
}
```

Use the validated result to register tools:

```java
List<ToolCallback> callbacks = flattenAndValidate(sources);

// Spring AI's check serves as an additional guardrail for the callback list.
ToolCallingChatOptions.validateToolCallbacks(callbacks);

String answer = chatClient.prompt()
        .user("Find the customer and check related products")
        .toolCallbacks(callbacks.toArray(ToolCallback[]::new))
        .call()
        .content();
```

A custom check puts source names right in the error message, while `ToolCallingChatOptions.validateToolCallbacks(...)` provides Spring AI's additional check. Run the validation function at configuration startup or when constructing the tool set, rather than waiting for the first user request.

## Separating names by business domain

The simplest solution is explicit naming and consistent conventions. Some common patterns:

| Business Group | Naming Pattern | Example |
| --- | --- | --- |
| Customers | `customers_<action>` | `customers_search`, `customers_get` |
| Orders | `orders_<action>` | `orders_search`, `orders_cancel` |
| Inventory | `inventory_<action>` | `inventory_lookup`, `inventory_reserve` |
| Payments | `payments_<action>` | `payments_get_status`, `payments_refund` |
| Search from MCP server | `<server>_<action>` | `crm_search`, `catalog_search` |

With `@Tool`, declare `@Tool(name = "orders_get")`. With a function callback, pass the namespaced name to the builder:

```java
ToolCallback inventoryLookup = FunctionToolCallback
        .builder("inventory_lookup", inventoryService::lookup)
        .description("Look up inventory by SKU")
        .inputType(InventoryRequest.class)
        .build();
```

Names should be short, stable, and meaningful. Do not rely on Java class names as an implicit namespace, because the model only sees the published tool name; refactoring a class should not accidentally change the contract.

## Handling conflicts from multiple MCP servers

MCP servers are independent tool sources. Two servers may both expose common names such as `search`, `read_file`, or `get_status`. In Spring AI 1.0.9, `SyncMcpToolCallbackProvider` has a constructor accepting a `BiPredicate<McpSyncClient, McpSchema.Tool>` to filter tools during discovery. You can pick one source to own a colliding name:

```java
Set<String> namesOwnedByLocalTools = Set.of("search");

ToolCallbackProvider mcpProvider = new SyncMcpToolCallbackProvider(
        (client, tool) -> !namesOwnedByLocalTools.contains(tool.name()),
        mcpSyncClients);

ToolCallback[] mcpCallbacks = mcpProvider.getToolCallbacks();
```

In this example, the `search` tool is owned by local tools, so any MCP tool with the same name is excluded from the provider. MCP tools with other names are kept. If you want to keep one of several colliding MCP tools, the predicate can inspect the specific client and accept the tool only from the chosen server.

If you need to use all colliding tools across MCP servers, create a separate provider per client, retrieve each client's callbacks, and wrap each callback to rename its advertised name before merging. The wrapper only changes `ToolDefinition.name()`; execution calls still delegate to the original callback:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;

final class NamespacedToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final ToolDefinition definition;

    NamespacedToolCallback(String prefix, ToolCallback delegate) {
        this.delegate = delegate;
        ToolDefinition original = delegate.getToolDefinition();
        this.definition = ToolDefinition.builder()
                .name(prefix + "_" + original.name())
                .description(original.description())
                .inputSchema(original.inputSchema())
                .build();
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return this.definition;
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return this.delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        return this.delegate.call(toolInput);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        return this.delegate.call(toolInput, toolContext);
    }
}
```

For example, the `search` callback from the CRM server can be advertised as `crm_search`, while the callback from the catalog server becomes `catalog_search`. Do not use renaming to mask a poorly understood conflict: verify whether the two tools truly have distinct purposes, schemas, and access rights. If they actually serve the same function, pick a single authoritative source.

Note that a provider created from multiple MCP clients may itself check for duplicate names before returning callbacks. Therefore, if you use a wrapper to keep both tools, fetch callbacks from each client separately before renaming; do not call a combined provider that already fails on duplicates expecting to wrap its output afterward.

## Distinguishing provider-internal errors from request-assembly errors

Conflicts surface at two distinct moments:

1. **Inside a single provider:** the provider aggregates multiple child sources and detects a duplicate name as soon as `getToolCallbacks()` runs. For example, `SyncMcpToolCallbackProvider` detects two MCP servers both exposing `search` and throws `IllegalStateException`.
2. **Across separate providers/sources:** each source builds callbacks successfully, but the application merges those callbacks into a shared set. The `flattenAndValidate(...)` check catches the duplicate name before calling the model.

Distinguishing these two cases pinpoints where to fix the issue. If the error originates inside an MCP provider, inspect the MCP client list and discovery filter. If the error only appears after merging, inspect the `@Tool` groups, function callbacks, custom callbacks, and providers being attached together to the request.

## Avoiding misconceptions about default tools and runtime tools

In Spring AI 1.0.x, if you configure default tools on `ChatClient.Builder` and also pass runtime tools for a request, the runtime set replaces the default set for that request. This behavior does not mean every callback source in the application is automatically concatenated together.

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultToolCallbacks(commonTools.toArray(ToolCallback[]::new))
        .build();

// This request uses runtimeTools instead of commonTools per 1.0.x semantics.
String answer = client.prompt()
        .user("Look up order")
        .toolCallbacks(runtimeTools.toArray(ToolCallback[]::new))
        .call()
        .content();
```

If a request needs both default tools and runtime tools, explicitly construct one final list containing all required callbacks, validate name uniqueness, and pass that list using the registration method for your Spring AI version. Do not expect the builder to merge two lists automatically.

## Testing tool names

Test the tool set as part of application configuration tests. A simple test can assert name uniqueness after merging:

```java
@Test
void toolNamesMustBeUniqueAcrossSources() {
    List<ToolSource> sources = List.of(
            new ToolSource("orders", Arrays.asList(ToolCallbacks.from(new OrderTools()))),
            new ToolSource("inventory", Arrays.asList(ToolCallbacks.from(new InventoryTools())))
    );

    List<ToolCallback> callbacks = flattenAndValidate(sources);

    assertThat(callbacks)
            .extracting(callback -> callback.getToolDefinition().name())
            .doesNotHaveDuplicates();
}
```

In addition to the happy path, add a test confirming the error names both the colliding tool name and its sources:

```java
@Test
void duplicateToolNamesReportTheirSources() {
    List<ToolSource> sources = List.of(
            new ToolSource("customers", List.of(customerSearchCallback)),
            new ToolSource("catalog", List.of(catalogSearchCallback))
    );

    assertThatThrownBy(() -> flattenAndValidate(sources))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("search")
            .hasMessageContaining("customers")
            .hasMessageContaining("catalog");
}
```

Scenarios worth testing:

- Two `@Tool` classes with the same default method name.
- Two `FunctionToolCallback` instances created with the same name.
- Custom `ToolCallback` colliding with an annotation-derived callback.
- Two `ToolCallbackProvider` instances both returning the same name.
- Two MCP servers both exposing the same tool name.
- MCP filter excluding the right conflicting source.
- Renaming wrapper still forwarding `call(...)`, `ToolContext`, and `ToolMetadata` to the original callback.
- Final tool list has no duplicate names before sending the request.

Do not check only the callback count. Two callbacks can be different objects yet share the same name. Extract names from `getToolDefinition().name()`, since that is the actual name used by the model and orchestrator.

## Workflow for resolving duplicate-name errors

1. Extract the duplicate name from the error message or scan every callback in the tool set.
2. Label the origin of each callback: `@Tool` class, function bean, custom callback, or MCP connection.
3. Determine whether the two tools serve the same purpose or are two independent capabilities.
4. If they perform the same capability, pick one owning source and drop the other.
5. If they perform different capabilities, assign explicit namespaced names by business domain or wrap callbacks to rename them.
6. For MCP providers, resolve conflicts during discovery with a filter or split providers per client before renaming.
7. Run uniqueness checks at startup and in unit tests to prevent regressions.

Unique tool names allow the model to choose the right action and enable `ToolCallingManager` to route calls accurately. When an application draws from multiple tool sources, validating the final callback set alongside a clear namespacing convention catches conflicts early, explains their origin, and prevents executing the wrong tool.

## References

- [Spring AI 1.0.9 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.9 API — ToolCallingChatOptions](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/model/tool/ToolCallingChatOptions.html)
- [Spring AI 1.0.9 API — ToolCallbacks](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/support/ToolCallbacks.html)
- [Spring AI 1.0.9 API — SyncMcpToolCallbackProvider](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/mcp/SyncMcpToolCallbackProvider.html)
- [Spring AI 1.0.9 API — ToolCallback](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI 1.0.9 API — ToolDefinition](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/definition/ToolDefinition.html)
