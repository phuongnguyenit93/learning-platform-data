# Creating Callbacks from Objects and Grouping Tools

When an application has multiple classes containing **@Tool** methods, you can convert those objects into **ToolCallback** instances and group them to supply to the model. Spring AI supports each step: **ToolCallbacks.from(...)** creates a callback array from objects with tool methods; **ToolCallbackProvider.from(...)** wraps existing callbacks into a provider; **MethodToolCallbackProvider** builds a provider directly from multiple tool objects.

Grouping helps an application organize tools by business domain, such as an inventory group, an order group, or a customer group. When sending a chat request, the application selects the group appropriate for the task and the user's permissions. The model only sees the tool definitions in the group supplied for that request.

## 1. From an @Tool object to ToolCallback

A Java class can contain multiple methods annotated with **@Tool**. Each method provides a business capability and is described by a name, description, and input schema.

For example, an inventory group with two read-only operations:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "lookup_inventory",
        description = "Look up sellable inventory quantity by SKU."
    )
    public InventoryResult lookupInventory(
            @ToolParam(description = "SKU code, e.g., SKU-100") String sku) {
        return inventoryService.lookup(sku);
    }

    @Tool(
        name = "lookup_warehouse",
        description = "Look up warehouse details by warehouse code."
    )
    public WarehouseResult lookupWarehouse(
            @ToolParam(description = "Warehouse code to look up") String warehouseCode) {
        return inventoryService.lookupWarehouse(warehouseCode);
    }
}
~~~

**InventoryTools** is the object containing the tool methods. **@Component** registers the object as a Spring bean, while **@Tool** marks methods that Spring AI can expose to the model. Spring injects **InventoryService** via the constructor so the methods call existing business logic.

The example assumes the application already has **InventoryService**, **InventoryResult**, and **WarehouseResult**. These are business types used by the tool methods as inputs or outputs; they are not components created by ToolCallbacks.

An object can contain one or more **@Tool** methods. Each method is converted into a separate callback. Therefore, the class with two tool methods above produces two **ToolCallback** instances.

## 2. Creating callbacks with ToolCallbacks.from(...)

Once you have a tool object, use **ToolCallbacks.from(...)** to build a callback array:

~~~java
import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;

ToolCallback[] inventoryCallbacks =
    ToolCallbacks.from(inventoryTools);
~~~

The **from(...)** method accepts one or more source objects. For objects with **@Tool** methods, Spring AI builds the corresponding callbacks and returns a **ToolCallback[]** array.

You can pass multiple objects in a single call:

~~~java
ToolCallback[] backOfficeCallbacks =
    ToolCallbacks.from(
        inventoryTools,
        orderTools,
        customerTools
    );
~~~

In this example, callbacks are created from the tool methods in all three objects. The resulting array can contain callbacks spanning multiple business domains. The application can pass the entire array into a chat request or further wrap them into a provider.

**ToolCallbacks.from(...)** is convenient when you want to immediately obtain callbacks to inspect, filter, or pass to **ChatClient**. It does not create a new Spring bean; it returns callbacks built from the objects passed in.

## 3. Using MethodToolCallbackProvider to group objects

If you want to represent a group of tools as a provider, you can use **MethodToolCallbackProvider**:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;

ToolCallbackProvider inventoryProvider =
    MethodToolCallbackProvider.builder()
        .toolObjects(inventoryTools, warehouseTools)
        .build();
~~~

The **toolObjects(...)** method accepts multiple objects containing **@Tool** methods. Calling **build()** creates the provider and exposes the corresponding set of callbacks. You can retrieve the callback array from the provider with **getToolCallbacks()** if you need to process individual callbacks:

~~~java
ToolCallback[] callbacks = inventoryProvider.getToolCallbacks();
~~~

**MethodToolCallbackProvider** fits well when the application wants to register a group of tool objects declaratively. It handles creating callbacks from `@Tool`-annotated methods and exposing them through the **ToolCallbackProvider** interface.

## 4. Distinguishing the three creation and grouping APIs

The three APIs are related but handle different steps:

| API | Input | Output | When to Use |
| --- | --- | --- | --- |
| **ToolCallbacks.from(...)** | One or more objects with **@Tool** methods | **ToolCallback[]** array | Need to create callbacks directly to filter, inspect, or pass to `ChatClient` |
| **MethodToolCallbackProvider.builder().toolObjects(...).build()** | One or more objects with **@Tool** methods | **ToolCallbackProvider** | Want to group tool objects into a provider |
| **ToolCallbackProvider.from(...)** | An array or list of already-created callbacks | **ToolCallbackProvider** | Want to bundle existing callbacks into a group |

For example, if you already have callbacks from multiple sources, you can wrap them using the factory on the **ToolCallbackProvider** interface:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

List<ToolCallback> operationsCallbacks =
    new ArrayList<>(Arrays.asList(inventoryCallbacks));
operationsCallbacks.add(orderCallback);
operationsCallbacks.add(customerCallback);

ToolCallbackProvider operationsProvider =
    ToolCallbackProvider.from(operationsCallbacks);
~~~

This factory accepts already-existing callbacks. It does not scan objects and does not automatically discover **@Tool** methods. If your inputs are objects containing **@Tool** methods, use **ToolCallbacks.from(...)** or **MethodToolCallbackProvider.builder().toolObjects(...)** first.

## 5. Exposing providers as Spring beans

In a Spring application, you can register each tool group as a **ToolCallbackProvider** bean. Spring injects the managed tool objects into the configuration method:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;

@Configuration(proxyBeanMethods = false)
public class ToolRegistrationConfiguration {

    @Bean
    ToolCallbackProvider inventoryToolProvider(
            InventoryTools inventoryTools,
            WarehouseTools warehouseTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(inventoryTools, warehouseTools)
            .build();
    }

    @Bean
    ToolCallbackProvider orderToolProvider(
            OrderTools orderTools,
            PaymentQueryTools paymentQueryTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(orderTools, paymentQueryTools)
            .build();
    }
}
~~~

After this configuration, the application has two provider groups: **inventoryToolProvider** and **orderToolProvider**. Each provider groups callbacks belonging to the same functional domain. The tool objects are created by Spring and have their dependencies injected according to the application configuration.

If you need to create a provider from separately constructed callbacks, you can use **ToolCallbackProvider.from(...)** inside the **@Bean** method:

~~~java
import org.springframework.ai.tool.ToolCallback;

@Bean
ToolCallbackProvider reportingTools(
        ToolCallback salesReportCallback,
        ToolCallback stockReportCallback) {
    return ToolCallbackProvider.from(
        salesReportCallback,
        stockReportCallback
    );
}
~~~

Choose the approach that matches your callback source. There is no need to wrap an existing provider into another provider if the goal is simply to pass it to **ChatClient**.

## 6. Providing tool groups to ChatClient

**ChatClient** accepts objects with **@Tool** methods, **ToolCallback**, **ToolCallbackProvider**, or arrays/collections of these components. You can pass a provider directly into a request:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OperationsAssistant {

    private final ChatClient chatClient;
    private final ToolCallbackProvider inventoryToolProvider;
    private final ToolCallbackProvider orderToolProvider;

    public OperationsAssistant(
            ChatClient.Builder chatClientBuilder,
            ToolCallbackProvider inventoryToolProvider,
            ToolCallbackProvider orderToolProvider) {
        this.chatClient = chatClientBuilder.build();
        this.inventoryToolProvider = inventoryToolProvider;
        this.orderToolProvider = orderToolProvider;
    }

    public String answerInventoryQuestion(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(inventoryToolProvider)
            .call()
            .content();
    }

    public String answerOrderQuestion(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(orderToolProvider)
            .call()
            .content();
    }
}
~~~

In each method, the application picks the provider suited to the question. Inventory lookup requests receive the inventory group; order requests receive the order group. The model can only request calls to tools supplied in that specific request.

You can also pass multiple groups into the same request when a task requires coordinating across domains:

~~~java
return chatClient.prompt()
    .user("Check inventory for SKU-100 and status of order ORD-200.")
    .tools(inventoryToolProvider, orderToolProvider)
    .call()
    .content();
~~~

When multiple groups are needed together, inspect the entire final callback set to ensure tool names do not collide and all operations match the current permissions.

## 7. Default groups vs. per-request groups

There are two common scopes for supplying tools to **ChatClient**:

| Scope | API | Characteristics |
| --- | --- | --- |
| Per request | **ChatClient.prompt().tools(...)** | Tools added for the current invocation |
| Client default | **ChatClient.builder(...).defaultTools(...)** | Tools available for requests created from that client |

Example registering a default tool group:

~~~java
ChatClient inventoryClient = ChatClient.builder(chatModel)
    .defaultTools(inventoryToolProvider)
    .build();
~~~

With Spring AI 2.1, tools added with **tools(...)** at the request level are combined with the client's default tools. The final tool set is the union of both sources. Therefore, do not assume calling **tools(...)** removes any tool already declared in **defaultTools(...)**.

Default tools are shared across requests of the client built from that builder. Put only tools appropriate for every request within that client's scope here. High-privilege tools, write operations, or tools suitable only for a subset of users should be selected per request after the application checks permissions.

## 8. Organizing groups by business domain

Grouping should reflect how the application separates business domains and access rights. One possible structure is:

~~~mermaid
flowchart TD
    A[ToolCallbackProvider] --> B[Inventory Group]
    A --> C[Order Group]
    A --> D[Customer Group]
    B --> E[InventoryTools]
    B --> F[WarehouseTools]
    C --> G[OrderTools]
    C --> H[PaymentQueryTools]
    D --> I[CustomerProfileTools]
    D --> J[CustomerSupportTools]
~~~

Several helpful principles:

- Group tools that share a data domain or business purpose.
- Keep tool names unique within the set sent to the model.
- Avoid putting too many unrelated tools into a single request.
- Separate read-only groups from state-changing groups when permissions differ.
- Select groups based on the task and server-verified permissions.
- Avoid creating one global provider with every tool if different requests do not share the same permission set.

Tool groups are a way to organize and supply callbacks. The provider itself does not replace authorization. If **OrderTools** contains a method to view an order, the service still needs to verify that the user is permitted to view that specific order.

## 9. Checking duplicate names and callback sets

The tool name is the identifier the model uses when sending a call request. Within a tool set supplied to the model, every name must be unique. If two objects declare methods sharing the name **lookup_status**, the model has no way to disambiguate which callback the application intended.

You can check names after creating callbacks:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;

List<ToolCallback> callbacks =
    Arrays.asList(ToolCallbacks.from(inventoryTools, orderTools));

Map<String, Long> nameCounts = callbacks.stream()
    .map(callback -> callback.getToolDefinition().name())
    .collect(Collectors.groupingBy(Function.identity(), Collectors.counting()));

List<String> duplicateNames = nameCounts.entrySet().stream()
    .filter(entry -> entry.getValue() > 1)
    .map(Map.Entry::getKey)
    .toList();

if (!duplicateNames.isEmpty()) {
    throw new IllegalStateException(
        "Duplicate tool names: " + duplicateNames
    );
}
~~~

This check should run on the final set after merging groups. Two separate providers may have no duplicates individually yet collide when passed into the same request.

Besides names, verify descriptions and schemas:

- Does the description accurately state the behavior the callback executes?
- Do required and optional fields match what data can realistically be identified?
- Is the schema compatible with the DTO or method parameters?
- Does the callback invoke the intended service and return a scoped result?

## 10. Authorizing before selecting groups

Attaching a provider to a request determines which tools are exposed to the model for that turn. Therefore, the application should select groups after identifying the user and business intent.

For example, a support agent might be permitted to look up customer profiles and order status, while refund actions are restricted to an authorized role. The application can select the read-only tool group for regular inquiries:

~~~java
public String answer(
        String question,
        AuthenticatedUser user) {

    if (user.hasAuthority("ORDER_READ")) {
        return chatClient.prompt()
            .user(question)
            .tools(orderReadToolProvider)
            .call()
            .content();
    }

    return "You do not have permission to look up orders.";
}
~~~

This is only the tool-set selection layer. Inside **OrderService**, per-order authorization checks are still required to prevent cross-tenant or unauthorized data access. Do not take roles or tenant IDs from model-generated content. Security context must come from the application's authentication session and can be passed to the tool via **ToolContext**.

For tools with side effects, consider user confirmation, approval, or dedicated policies before the callback executes. Omitting a callback from a request is one layer that limits what the model can choose; authorization checks in the service remain the enforcement boundary.

## 11. Distinguishing ToolCallbackProvider and ToolCallbackResolver

These two components often appear together, but they have different responsibilities:

| Component | Responsibility |
| --- | --- |
| **ToolCallbackProvider** | Supplies a set of callbacks via **getToolCallbacks()** |
| **ToolCallbackResolver** | Looks up a callback by tool name when resolution is needed |

Typically, applications pass callbacks or providers directly via **ChatClient.tools(...)** or **defaultTools(...)**. When dynamic name resolution from another source is needed, Spring AI uses **ToolCallbackResolver**. The default resolver can utilize **ToolCallback** beans and providers registered in the application context.

There is no need to implement a custom resolver just to group a few static tool objects. Using **MethodToolCallbackProvider** or **ToolCallbackProvider.from(...)** is sufficient for a known set of callbacks. Create a custom resolver only when there is a genuine need, such as looking up tools from a registry, dynamic data source, or remote service.

Starting in Spring AI 2.0, declaring bare **Function** beans and resolving them by name via **toolNames(...)** was removed. For functions or method references, create an explicit **FunctionToolCallback** and register the corresponding callback or provider.

## 12. Testing callback creation and grouping

Test both callback creation and providing groups to `ChatClient`:

| Case | What to Verify |
| --- | --- |
| One object with one `@Tool` method | Produces one callback with the expected name |
| One object with multiple `@Tool` methods | All valid methods are converted into callbacks |
| Multiple objects passed to `from(...)` | Callbacks from all objects are present |
| Provider built from `toolObjects(...)` | Provider returns the expected set of callbacks |
| Provider built from existing callbacks | No callbacks are lost when wrapping |
| Merging two groups | No duplicate tool names |
| Unauthorized request | Sensitive tool group is not provided |
| Authorized request | Only the permitted group appears in the tool set |

Example unit test verifying callbacks:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.ai.support.ToolCallbacks;
import org.springframework.ai.tool.ToolCallback;

class InventoryToolRegistrationTest {

    @Test
    void createsCallbacksFromToolObject() {
        InventoryService inventoryService = Mockito.mock(InventoryService.class);
        InventoryTools inventoryTools = new InventoryTools(inventoryService);

        ToolCallback[] callbacks = ToolCallbacks.from(inventoryTools);

        Set<String> names = Arrays.stream(callbacks)
            .map(callback -> callback.getToolDefinition().name())
            .collect(Collectors.toSet());

        assertEquals(2, callbacks.length);
        assertTrue(names.contains("lookup_inventory"));
        assertTrue(names.contains("lookup_warehouse"));
    }
}
~~~

In a Spring context test, you can verify the provider is registered and holds the expected callbacks. In `ChatClient` integration tests, inspect the tool definitions sent in the request and verify the corresponding callback actually executes when requested by the model. Do not rely solely on checking the final text response, since the model can phrase the same fact in multiple ways.

## 13. Common errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Empty callback array | Object has no valid **@Tool** methods | Check the annotation and the object passed in |
| Unable to inject tool object | Class is not managed by Spring or missing bean dependency | Register **@Component** or **@Bean** |
| Provider missing expected callbacks | Only a subset of objects was passed to **toolObjects(...)** | Check the input object list |
| Model calls the wrong tool | Duplicate or overly generic names or descriptions | Use unique names and clear purpose descriptions |
| Duplicate name error when merging groups | Two separate groups share the same tool name | Validate names across the final callback set |
| Tool missing from request | Provider was not passed to **tools(...)** or **defaultTools(...)** | Trace the path from provider to `ChatClient` |
| Sensitive tool appears unexpectedly | Too many default tools registered | Select providers per request based on user permissions |

## Practice exercise

Create two callback groups for a sales application:

**Customer group**

- **CustomerProfileTools**: look up customer profiles.
- **CustomerSupportTools**: look up support tickets.

**Order group**

- **OrderQueryTools**: look up order status.
- **DeliveryQueryTools**: look up delivery status.

Requirements:

1. Register each tool object as a Spring bean and inject services via constructor.
2. Use **MethodToolCallbackProvider.builder().toolObjects(...)** to build two providers.
3. Inject the providers into an assistant service.
4. Select the customer or order group based on request intent and permissions.
5. Verify there are no duplicate tool names when both groups are supplied simultaneously.
6. Write tests confirming each provider returns the expected callbacks.
7. Ensure the services still enforce authorization per customer and per order.

Once complete, answer for yourself: how does **ToolCallbacks.from(...)** differ from **ToolCallbackProvider.from(...)**? When should you use **MethodToolCallbackProvider**? Why should you avoid exposing all tools to every chat request?

## Takeaways

**ToolCallbacks.from(...)** converts one or more objects with **@Tool** methods into a callback array. **MethodToolCallbackProvider.builder().toolObjects(...)** bundles tool objects into a provider. **ToolCallbackProvider.from(...)** wraps already-created callbacks into a provider. The application then passes the provider to **ChatClient.tools(...)** or **defaultTools(...)** according to the appropriate scope. Organize groups by business domain, keep names unique, and select groups based on authenticated permissions; services remain responsible for checking permissions at execution time.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [ToolCallbacks API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/support/ToolCallbacks.html)
- [MethodToolCallbackProvider.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallbackProvider.Builder.html)
- [ToolCallbackProvider API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallbackProvider.html)
