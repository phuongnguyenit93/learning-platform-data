# Packaging as a ToolCallback Bean for Reuse

After building a `FunctionToolCallback`, an application can package that callback as a Spring bean so multiple components can reuse it. This separates constructing the tool contract from where conversations are invoked: configuration builds the callback once, Spring manages its lifecycle and dependencies, while each `ChatClient` or individual prompt decides when the tool is made available to the model.

A distinction must be drawn between **registering a bean** and **registering a tool for the model**. Declaring a `@Bean` allows the application to inject and reuse `ToolCallback`; it does not automatically make the tool visible to every conversation. The application must pass the callback into `ChatClient` via `defaultToolCallbacks(...)` or into a specific prompt via `toolCallbacks(...)`.

In the `SPRING_AI_TOOL_CALLING` module, a callback bridges structured tool calls to business services. The model picks the tool and generates arguments; the callback converts arguments to Java types; the service performs the lookup or action after applying business rules and access control.

After this lesson, you can:

- Build a `FunctionToolCallback` inside a `@Bean` method.
- Inject a business service into the function and return a structured DTO.
- Reuse the same callback across multiple assistants or `ChatClient` instances.
- Choose between default registration for all prompts and per-prompt registration.
- Design a singleton callback that is safe when multiple requests run concurrently.
- Test the bean, arguments, results, and proper scoping of tool exposure.

## 1. Why package a callback as a bean?

If you construct callbacks inline in every conversation handler method, application code can end up duplicating tool names, descriptions, schemas, and service wiring logic. When a schema or result limit needs to change, many places may have to be updated simultaneously.

Packaging a callback as a bean provides a single clear configuration point:

- Spring instantiates the callback and injects required dependencies.
- Assistants can inject the same callback instead of rebuilding it themselves.
- Name, description, input type, and execution function are defined centrally.
- Testing the callback independently from the conversation flow is easier.
- The application can decide which specific `ChatClient` or prompt is allowed to use the tool.

A reusable callback should behave consistently and store no per-request state. Data that varies by user, tenant, or conversation session must be passed in the call's context and checked on the application side.

## 2. Building the input and output contract

The running example is an inventory lookup tool by product SKU and warehouse code. The model needs to provide two business fields:

```java
public record InventoryLookupRequest(
    String sku,
    String warehouseCode
) {
    public InventoryLookupRequest {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (warehouseCode == null || warehouseCode.isBlank()) {
            throw new IllegalArgumentException("warehouseCode must not be blank");
        }

        sku = sku.strip();
        warehouseCode = warehouseCode.strip();
    }
}
```

The result should be a small DTO containing only the information needed for the model to answer:

```java
public record InventoryLookupResult(
    String sku,
    String warehouseCode,
    int availableQuantity,
    boolean available
) {}
```

`InventoryService` is the application's business service. The callback invokes the service through a contract like this:

```java
public interface InventoryService {
    InventoryLookupResult lookup(String sku, String warehouseCode);
}
```

Input and output DTOs form the tool's data contract. Do not use JPA entities directly or return entire internal service objects if the model only needs the available quantity. Concise results reduce the data sent to the model and prevent accidentally exposing unrelated fields.

## 3. Creating a `FunctionToolCallback` inside `@Bean`

Spring AI provides `FunctionToolCallback` to wrap a Java function along with its tool definition. With a `Function<I, O>`, the generic parameter `I` is the input type and `O` is the result type.

We construct the callback using `FunctionToolCallback.builder(...)`, providing the name, description, and input type:

```java
import java.util.function.Function;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InventoryToolConfiguration {

    @Bean
    ToolCallback inventoryLookupTool(InventoryService inventoryService) {
        Function<InventoryLookupRequest, InventoryLookupResult> function = request ->
            inventoryService.lookup(request.sku(), request.warehouseCode());

        return FunctionToolCallback.builder("lookup_inventory", function)
            .description("Look up inventory quantity for a product SKU at a warehouse. "
                + "Only reads inventory, does not modify quantity.")
            .inputType(InventoryLookupRequest.class)
            .build();
    }
}
```

The `@Bean` method accepts `InventoryService` as a parameter. Spring resolves the dependency and passes the service in when creating the bean. The function acts as an adapter: accepting `InventoryLookupRequest`, calling the service, and returning `InventoryLookupResult`.

Each component has a distinct role:

- `"lookup_inventory"` is the tool name the model will request.
- `.description(...)` helps the model understand what the tool does and its limitations.
- `.inputType(InventoryLookupRequest.class)` tells Spring AI the Java type used to convert JSON arguments.
- The function is the code invoked by the callback when the application executes the tool call.
- `ToolCallback` is the abstraction type accepted by `ChatClient` configuration.

Spring AI can infer the input schema from `inputType` and metadata supported by the schema generator. If a custom schema is needed, an explicit input schema can be provided via the builder API of your active version. Either way, inspect the actual schema to confirm field names, types, required flags, and descriptions match the Java contract.

## 4. How is a bean created once and reused?

Spring beans default to singleton scope per application context. In the example above, Spring creates the `inventoryLookupTool` callback once, and can then inject the same instance into multiple assistants or `ChatClient` configurations.

```mermaid
flowchart TD
    S[InventoryService bean] --> F[Function lambda]
    F --> C[FunctionToolCallback bean]
    C --> A1[InventoryAssistant]
    C --> A2[WarehouseAssistant]
    C --> A3[Dedicated lookup ChatClient]
    A1 --> P1[Prompt 1]
    A2 --> P2[Prompt 2]
    A3 --> P3[Prompt 3]
```

Sharing a callback does not mean sharing user data. Each callback invocation still receives its own set of arguments and calls the service with that turn's data. Never store `sku`, `warehouseCode`, `userId`, or `tenantId` from a previous request in mutable fields of the configuration class or callback.

Singleton scope works well when the callback only holds thread-safe dependencies and the function retains no per-request state. If the service relies on transactions, security context, or request scope, let Spring and the service manage those dependencies via the application's standard mechanisms; never manually cache request objects inside a shared callback.

## 5. Registering the callback for a dedicated `ChatClient`

If a `ChatClient` solely serves inventory workflows, you can register the callback as a default tool of that client using `defaultToolCallbacks(...)`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
ChatClient inventoryChatClient(
        ChatClient.Builder builder,
        @Qualifier("inventoryLookupTool") ToolCallback inventoryLookupTool) {

    return builder
        .defaultToolCallbacks(inventoryLookupTool)
        .build();
}
```

Every prompt sent through `inventoryChatClient` will include this callback in its default tool set, unless specific configuration or call flows alter the tool set via the corresponding API.

Example assistant using the dedicated client:

```java
@Service
public class InventoryAssistant {

    private final ChatClient chatClient;

    public InventoryAssistant(
            @Qualifier("inventoryChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

The advantage here is that the assistant does not need to pass the callback again on every prompt. This fits when every task routed through the client may use the same tool. Because the callback becomes a default tool, consider the client's scope and caller permissions before choosing this registration approach.

## 6. Registering the callback per prompt

If a `ChatClient` handles multiple kinds of tasks, not every prompt needs the inventory tool. In that case, inject the callback bean and attach it only to prompts that need it via `.toolCallbacks(...)`:

```java
@Service
public class ProductSupportAssistant {

    private final ChatClient chatClient;
    private final ToolCallback inventoryLookupTool;

    public ProductSupportAssistant(
            ChatClient chatClient,
            @Qualifier("inventoryLookupTool") ToolCallback inventoryLookupTool) {
        this.chatClient = chatClient;
        this.inventoryLookupTool = inventoryLookupTool;
    }

    public String answerInventoryQuestion(String question) {
        return chatClient.prompt()
            .user(question)
            .toolCallbacks(inventoryLookupTool)
            .call()
            .content();
    }
}
```

In this case, the callback bean is still reused, yet only prompts with `.toolCallbacks(inventoryLookupTool)` receive that tool from this code. This is a useful way to restrict the tool set based on request intent.

| Registration method | Tool scope | Best suited when |
|---|---|---|
| `defaultToolCallbacks(...)` | Default for every prompt on the `ChatClient` | Dedicated client where all tasks need the tool |
| `toolCallbacks(...)` | Current prompt only | Shared client serving multiple flows with differing permissions/tools |

Do not register the same callback both as a default and again on the prompt without a clear reason. Avoid placing callbacks with identical names in the same tool set because the model and orchestrator need unique name resolution.

## 7. Reusing a callback across multiple assistants

A single callback can be injected into multiple assistants when those assistants need the same business behavior. For instance, `InventoryAssistant` answers general inventory questions while `WarehouseAssistant` supports warehouse staff. Both can use `inventoryLookupTool` without duplicating the function logic.

```java
@Service
public class WarehouseAssistant {

    private final ChatClient chatClient;
    private final ToolCallback inventoryLookupTool;

    public WarehouseAssistant(
            ChatClient chatClient,
            @Qualifier("inventoryLookupTool") ToolCallback inventoryLookupTool) {
        this.chatClient = chatClient;
        this.inventoryLookupTool = inventoryLookupTool;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Assist warehouse staff with inventory lookups. Do not modify data.")
            .user(question)
            .toolCallbacks(inventoryLookupTool)
            .call()
            .content();
    }
}
```

Reusing a callback keeps the name, schema, and execution behavior consistent. However, sharing a callback does not automatically mean both assistants have identical business permissions. The service must identify the authenticated caller and enforce permissions by role, tenant, or resource. If two user groups have different permissions, pass trusted per-request context or use callbacks/services with explicit policies.

## 8. When multiple `ToolCallback` beans exist

In a real application, there may be several callback beans such as `inventoryLookupTool`, `orderStatusTool`, and `customerProfileTool`. When injecting a single callback by type `ToolCallback`, Spring will not know which bean to pick if multiple candidates exist.

Use `@Qualifier` to specify the bean explicitly:

```java
public InventoryAssistant(
        ChatClient chatClient,
        @Qualifier("inventoryLookupTool") ToolCallback inventoryLookupTool) {
    this.chatClient = chatClient;
    this.inventoryLookupTool = inventoryLookupTool;
}
```

If a client genuinely needs a group of callbacks, you can inject a list of callbacks or declare each callback explicitly in configuration:

```java
@Bean
ChatClient operationsChatClient(
        ChatClient.Builder builder,
        @Qualifier("inventoryLookupTool") ToolCallback inventoryTool,
        @Qualifier("orderStatusTool") ToolCallback orderTool) {

    return builder
        .defaultToolCallbacks(inventoryTool, orderTool)
        .build();
}
```

Include only the callbacks needed by that client or prompt in its tool set. Giving a client too many tools can make it harder for the model to choose accurately and widens the action surface the application must guard.

## 9. Per-request data and `ToolContext`

A singleton callback can serve multiple concurrent requests. Therefore, never construct the function by capturing user-varying data at application startup time.

Avoid writing code like this:

```java
// Do not use: tenantId is fixed when the callback bean is created.
@Bean
ToolCallback inventoryTool(InventoryService service, CurrentUser currentUser) {
    String tenantId = currentUser.tenantId();
    Function<InventoryLookupRequest, InventoryLookupResult> function = request ->
        service.lookup(tenantId, request.sku(), request.warehouseCode());
    // build callback ...
}
```

If business logic needs a tenant or principal, that data must be bound to the invocation. Use the context-supporting `ToolContext`/callback mechanism of your active Spring AI version or an appropriate callback implementation to pass context from the application to the execution function. Never put tenant, role, user ID, or permissions in the schema for the model to self-report.

For example, on the `ChatClient` side, the application can attach trusted context to the prompt:

```java
chatClient.prompt()
    .user(question)
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .toolCallbacks(inventoryLookupTool)
    .call()
    .content();
```

That call merely passes context into the tool calling flow. A simple callback function with signature `Function<I, O>` does not automatically receive a `ToolContext` parameter; if the function needs to read context, use the context-aware callback variant supported by that Spring AI version or write a dedicated adapter. Do not assume calling `.toolContext(...)` automatically makes context appear in every function.

The service must still enforce resource-level permissions. Knowing `tenantId` does not mean the user may read every product SKU or warehouse. Do not pass access tokens, passwords, or secrets in the schema or context if the operation does not truly require them.

## 10. Keeping functions and services thread-safe when shared

Because callback beans are typically singletons, the function and its dependencies must be safe for concurrent invocations:

- Do not store request arguments in mutable fields.
- Do not retain `SecurityContext`, principal, or tenant from one request in instance variables after the function finishes.
- Do not share a mutable `Map` to record temporary data across calls.
- Use services/repositories designed for concurrent access and let Spring manage transactions.
- Bound result counts, timeouts, and returned payload sizes.
- For write operations, apply authorization checks, idempotency, and appropriate confirmations before causing side effects.

The function lambda in our example simply forwards the request to the service and holds no state. That is the right adapter pattern for reuse. If a callback must maintain long-lived state, explicitly define its lifecycle, synchronization, and data ownership before sharing the bean.

## 11. Error handling and result formatting

When a callback runs, errors can originate from input data, business services, or downstream systems. Distinguish them clearly:

| Error type | Handling |
|---|---|
| Invalid SKU or warehouse code | Reject input before querying |
| Product/warehouse not found | Return a clear business result according to the contract |
| Insufficient permissions | Halt the operation and do not leak out-of-scope data |
| Service timeout | Set timeouts; apply bounded retries only when the operation is safe to repeat |
| Internal error | Log technical details in controlled logs, return a safe error |

Do not catch every exception and return `available: true` or a seemingly successful default result. If lookup fails, the result must reflect the failure so the model does not claim inventory was confirmed.

Keep output small and stable. `InventoryLookupResult` can contain product SKU, warehouse code, sellable quantity, and an availability flag. Do not return supplier info, cost basis, internal notes, or personal data if the user does not need and is not permitted to see them.

## 12. Testing callback beans and reusability

Test at three levels.

**Function/callback test:** invoke the callback with sample JSON, verify JSON converts into `InventoryLookupRequest`, the service receives the right SKU and warehouse code, and the result serializes per contract.

```java
@Test
void inventoryCallbackDelegatesToService() {
    String result = inventoryLookupTool.call("""
        {
          "sku": "KB-104",
          "warehouseCode": "HN-01"
        }
        """);

    verify(inventoryService).lookup("KB-104", "HN-01");
    assertThat(result).contains("KB-104");
}
```

The exact string result format depends on the result converter of your Spring AI version. For JSON output, parse the JSON and assert properties rather than relying on whitespace or field order.

**Spring context test:** initialize the context, retrieve the bean named `inventoryLookupTool`, and confirm the callback is built with required dependencies. When multiple beans share the same type, verify `@Qualifier` resolves cleanly.

**ChatClient registration test:** use a mock model or fixed tool call response to verify the callback is present on the right client/prompt. Confirm the dedicated client has the default callback, while the shared client only has the callback when the prompt calls `.toolCallbacks(...)`.

Recommended test matrix:

| Case | Expected outcome |
|---|---|
| Valid arguments | Service is invoked once with exact fields |
| Missing SKU or warehouse code | Request is rejected; service is not called |
| Non-existent SKU | Not-found result returned per contract |
| Service throws an error | Callback does not return a fake success result |
| Two assistants share the same callback | Each request retains its own arguments |
| Two requests run concurrently | No cross-request data or context leakage |
| Prompt does not register the callback | Model is not provided the tool from that callback |
| Prompt registers the callback | Tool call is mapped to the right callback |

## 13. Common mistakes when packaging callbacks as beans

| Symptom | Possible cause | Resolution |
|---|---|---|
| `ToolCallback` bean not found | `@Bean` method is outside component scan or configuration was not imported | Place configuration in scanned packages or import it explicitly |
| `NoUniqueBeanDefinitionException` | Multiple callbacks share the same type | Use `@Qualifier` or inject a deliberate collection of callbacks |
| Bean exists but model cannot call it | Callback not registered with `ChatClient`/prompt | Add `defaultToolCallbacks(...)` or `.toolCallbacks(...)` |
| Tool appears in unintended prompts | Registered as default on an overly broad shared client | Use a dedicated client or register per prompt |
| Multiple requests use the wrong tenant | Function captured tenant at startup or kept mutable state | Pass context per request and enforce permissions in the service |
| Schema mismatches arguments | Wrong `inputType` or DTO changed without updating callback | Inspect generated schema and write contract tests |
| Callback returns overly large data | Using entities or unbounded results | Return a small DTO, cap record counts and fields |

## 14. Key takeaways

- Creating `FunctionToolCallback` in a `@Bean` lets Spring manage and inject the callback as a reusable dependency.
- The function accepts the input type declared by `inputType`, calls the business service, and returns a structured result.
- Having a bean created and managed does not mean the tool is automatically sent to the model.
- `defaultToolCallbacks(...)` applies default callbacks to a `ChatClient`; `.toolCallbacks(...)` attaches callbacks to a specific prompt.
- Singleton callbacks must be stateless and safe under concurrent requests. Never capture per-user data during bean initialization.
- Trusted per-request data must be passed through appropriate context; the service remains responsible for authentication and authorization.
- Test the callback, Spring bean, and `ChatClient` registration scope independently.

When you want to reuse a tool, package the function as a `ToolCallback` bean, inject the service via dependency injection, and keep the function free of request state. Then decide which client or prompt receives the callback, and test both execution and the tool scope exposed to the model.
