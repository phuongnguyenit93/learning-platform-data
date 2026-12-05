# Providing Tools per ChatClient Invocation

Spring AI allows the application to decide the tool set on each individual `ChatClient` invocation. Instead of attaching every tool to a shared client, the application can add objects containing `@Tool` methods with `.tools(...)` or add pre-built callbacks with `.toolCallbacks(...)` directly on the current prompt.

Per-prompt registration is useful when an application serves multiple user types, business domains, or tools with different access permissions. Before sending a prompt to the model, application code identifies the authenticated caller, selects the permitted set of callbacks, and supplies that exact set for the call. The model can only choose from the tools the application exposed; server-side services must still enforce authorization at execution time.

In the `SPRING_AI_TOOL_CALLING` module, tool calling is the mechanism by which the model asks the application to perform a business operation via a tool name and structured arguments. The application orchestrates multi-turn calls, validates data, checks permissions, handles errors, and returns results to the conversation. Providing tools per invocation is a key control point in that lifecycle.

After this lesson, you will be able to:

- Register an object with `@Tool` methods using `.tools(...)` for a single prompt.
- Register a `ToolCallback` using `.toolCallbacks(...)` for a single prompt.
- Distinguish default registration at the `ChatClient.Builder` level from per-invocation registration.
- Select callbacks based on the principal and server-defined permission policies.
- Combine tool lists, `ToolContext`, and multiple tool calls within a conversation turn.
- Test that each prompt receives only the expected set of tools.

## 1. The tool set is part of each request

A single `ChatClient` can be used for multiple tasks. For example, the same customer support application may receive questions about inventory, order status, and customer profiles. Not every call needs all tools.

Consider two requests:

- A warehouse staff member asks for the quantity of a product at a warehouse. That call needs the inventory lookup tool.
- A customer support agent asks about delivery status. That call needs the order lookup tool.

If both tools are provided in every prompt, the model has to choose among unrelated capabilities and the application widens the operation surface across every flow. If the tool set is selected before each prompt, the application can constrain the capabilities visible to the model to match the exact intent and permissions of the request.

```mermaid
flowchart TD
    A[User request] --> B[Authenticate principal]
    B --> C[Select task and check policy]
    C --> D{Permitted tool set}
    D -->|Inventory lookup| E[Inventory ToolCallback]
    D -->|Order lookup| F[Order ToolCallback]
    D -->|No tool needed| G[Register no callbacks]
    E --> H[Current ChatClient prompt]
    F --> H
    G --> H
    H --> I[Model selects tool or replies]
    I --> J[Application executes and checks permissions]
```

The decision to provide tools belongs to the application. The model cannot request a callback that was not registered for that call.

## 2. Two ways to provide tools at the prompt level

Spring AI provides two commonly used methods on the prompt spec:

| Method | Input Passed | When Appropriate |
|---|---|---|
| `.tools(...)` | Java object with methods annotated with `@Tool` | The application uses annotations to declare tools |
| `.toolCallbacks(...)` | One or more already-created `ToolCallback` instances | The application wants to reuse callbacks or control tool definitions explicitly |

Example with a `@Tool` object:

```java
String answer = chatClient.prompt()
    .user("How many units of SKU KB-104 are left in warehouse HN-01?")
    .tools(inventoryTools)
    .call()
    .content();
```

Example with a callback:

```java
String answer = chatClient.prompt()
    .user("How many units of SKU KB-104 are left in warehouse HN-01?")
    .toolCallbacks(inventoryLookupTool)
    .call()
    .content();
```

`inventoryTools` is an object containing one or more `@Tool` methods. `inventoryLookupTool` is a `ToolCallback`, such as one built with `FunctionToolCallback` or `MethodToolCallback`. Choose the approach that fits the tool representation you have; there is no need to register the same tool through both methods in a single prompt.

## 3. Preparing the tools used in the examples

Suppose the application has an inventory lookup service and a tool class declared with `@Tool`:

```java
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
        description = "Look up the inventory quantity of a product SKU at a warehouse. "
            + "Read-only lookup; does not modify stock."
    )
    public InventoryLookupResult lookupInventory(
            @ToolParam(description = "Product SKU code") String sku,
            @ToolParam(description = "Warehouse code to look up") String warehouseCode) {

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (warehouseCode == null || warehouseCode.isBlank()) {
            throw new IllegalArgumentException("warehouseCode must not be blank");
        }

        return inventoryService.lookup(sku.strip(), warehouseCode.strip());
    }
}
```

The tool class serves only as an adapter. `InventoryService` executes the query and applies business rules. The result DTO should contain the fields needed for the answer, such as SKU, warehouse code, available-to-sell quantity, and stock status.

If the application already created a callback bean, it can inject that callback directly:

```java
@Bean
ToolCallback inventoryLookupTool(InventoryService inventoryService) {
    Function<InventoryLookupRequest, InventoryLookupResult> function = request ->
        inventoryService.lookup(request.sku(), request.warehouseCode());

    return FunctionToolCallback.builder("lookup_inventory", function)
        .description("Look up inventory quantity by SKU and warehouse code; read-only.")
        .inputType(InventoryLookupRequest.class)
        .build();
}
```

In the following examples, you can use `InventoryTools` via `.tools(...)` or `inventoryLookupTool` via `.toolCallbacks(...)`. Both illustrate selecting tools right on the prompt.

## 4. Providing a tool for a single call

When only one operation needs the inventory tool, add it to that prompt:

```java
@Service
public class InventoryAssistant {

    private final ChatClient chatClient;
    private final InventoryTools inventoryTools;

    public InventoryAssistant(
            ChatClient chatClient,
            InventoryTools inventoryTools) {
        this.chatClient = chatClient;
        this.inventoryTools = inventoryTools;
    }

    public String answerInventoryQuestion(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(inventoryTools)
            .call()
            .content();
    }
}
```

In this example, `.tools(inventoryTools)` belongs to the prompt being built. Another call through the same `chatClient` does not automatically inherit the tool object added to the previous prompt.

For a pre-built callback, replace `.tools(inventoryTools)` with `.toolCallbacks(inventoryLookupTool)`. This works well when the callback is packaged as a Spring bean and reused across multiple assistants.

## 5. Default registration vs. per-prompt registration

Spring AI also allows setting default tools when building a `ChatClient`:

```java
ChatClient inventoryClient = chatClientBuilder
    .defaultTools(inventoryTools)
    .build();
```

Or registering a default callback:

```java
ChatClient inventoryClient = chatClientBuilder
    .defaultToolCallbacks(inventoryLookupTool)
    .build();
```

Default tools configured at the builder level are present on prompts that use that client by default. Conversely, `.tools(...)` and `.toolCallbacks(...)` are called on a prompt to provide additional tools for the current invocation.

| Configuration Level | API | Scope |
|---|---|---|
| `ChatClient.Builder` | `defaultTools(...)` | Default tools for the client |
| `ChatClient.Builder` | `defaultToolCallbacks(...)` | Default callbacks for the client |
| Current prompt | `tools(...)` | `@Tool` objects added for the invocation |
| Current prompt | `toolCallbacks(...)` | Callbacks added for the invocation |

If the goal is to restrict tools per user or per business flow, avoid setting sensitive tools as defaults on a `ChatClient` shared across all callers. You can create specialized clients for stable permission groups, or use a client with no default tools and attach callbacks per prompt.

Default registration and per-prompt registration can coexist in the same application. Verify the final tool set sent to the model for the Spring AI version you are using and avoid duplicate tool names across registration sources.

## 6. Selecting callbacks based on caller permissions

Do not let the model decide which tools a user is allowed to use. The application must authenticate the caller first, then use a server-side policy to select callbacks for the prompt.

For example, a policy service returns the list of callbacks that a principal is permitted to use:

```java
public interface ToolAccessPolicy {
    List<ToolCallback> callbacksFor(AuthenticatedPrincipal principal);
}
```

The assistant selects callbacks before calling the model:

```java
@Service
public class SupportAssistant {

    private final ChatClient chatClient;
    private final ToolAccessPolicy toolAccessPolicy;

    public SupportAssistant(
            ChatClient chatClient,
            ToolAccessPolicy toolAccessPolicy) {
        this.chatClient = chatClient;
        this.toolAccessPolicy = toolAccessPolicy;
    }

    public String answer(String question, AuthenticatedPrincipal principal) {
        List<ToolCallback> allowedCallbacks =
            toolAccessPolicy.callbacksFor(principal);

        var prompt = chatClient.prompt().user(question);

        if (!allowedCallbacks.isEmpty()) {
            prompt.toolCallbacks(allowedCallbacks.toArray(ToolCallback[]::new));
        }

        return prompt.call().content();
    }
}
```

`AuthenticatedPrincipal` must be constructed from the application's authentication mechanism, such as Spring Security. Do not build the principal from a name, role, or tenant that the user wrote in the prompt. `ToolAccessPolicy` must check permissions against a trusted source and return only the allowed callbacks.

If the list is empty, the prompt receives no additional callbacks from the policy. If the client has default tools, those defaults still belong to the client configuration; therefore, to control the tool set strictly per request, use a client that carries no permission-restricted default callbacks.

## 7. Do not confuse tool selection by the model with authorization

Providing only permitted callbacks is a useful boundary layer, but it does not replace authorization in the service. A callback may be invoked by multiple assistants, or a request may contain data inferred by the model. Therefore, the service must still verify permissions on every execution.

For example, `lookup_inventory` may be provided only to warehouse staff. When the callback runs, the service must still check whether the user is allowed to view the requested warehouse and whether the SKU falls within the data scope the user may access.

Key principles:

- Authenticate the principal before selecting callbacks.
- Select callbacks via a server-side policy, not based on the model claiming it has permission.
- Enforce permissions at the function, tenant, and resource levels inside the service.
- Treat all arguments generated by the model as untrusted input.
- Do not include administrative callbacks or callbacks with side effects in prompts for insufficiently privileged callers.
- For write, delete, or payment tools, require appropriate confirmation or approval and guard against duplicate execution.

Prompt injection can cause the model to attempt requesting a tool or arguments outside the original intent. If the callback is not provided, the model cannot invoke it in that turn; if the callback is provided, the service must still validate permissions and data before executing.

## 8. Combining `ToolContext` with per-prompt callbacks

Public arguments and trusted context come from different sources. For example, the model can produce `sku` and `warehouseCode`, while the application supplies `tenantId` from the authenticated principal.

When calling `ChatClient`, the application can pass context for the tool-calling turn:

```java
chatClient.prompt()
    .user("Look up SKU KB-104 at warehouse HN-01")
    .toolContext(Map.of("tenantId", principal.tenantId()))
    .toolCallbacks(inventoryLookupTool)
    .call()
    .content();
```

For a `@Tool` method that needs context, you can declare `ToolContext` as a special parameter as supported by Spring AI:

```java
@Tool(description = "Look up inventory within the current tenant")
public InventoryLookupResult lookupInventory(
        @ToolParam(description = "SKU code") String sku,
        @ToolParam(description = "Warehouse code") String warehouseCode,
        ToolContext toolContext) {

    String tenantId = (String) toolContext.getContext().get("tenantId");
    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalStateException("Missing tenant context");
    }

    return inventoryService.lookup(tenantId, sku, warehouseCode);
}
```

`ToolContext` is supplied by the application and is not a field the model needs to generate in JSON arguments. With a `FunctionToolCallback` using a simple `Function<I, O>` signature, the function does not automatically receive a `ToolContext` parameter; if you need context in a function, use the context-aware variant supported by your Spring AI version or create a suitable adapter. Do not assume `.toolContext(...)` automatically passes context into every callback type.

Pass only the necessary data. Do not place passwords, access tokens, or secrets into the context if the callback does not need them. Context also does not replace resource-level authorization checks in the service.

## 9. Tools per turn in multi-round conversations

A single `ChatClient` call can go through multiple steps: the model requests a tool, the application executes it, sends the result back to the model, and the model continues answering or requests another tool. When Spring AI manages the automatic tool-calling loop, the callbacks registered for that prompt are used during the processing of that call.

If the application builds a new prompt for the next conversation turn, select and provide the tool set again for the new prompt. Saving conversation history or enabling chat memory does not mean callbacks from the previous prompt are retained as default permissions for subsequent turns.

This matters for access control: the principal or permissions can change between turns. The application should re-authenticate against the current request and select callbacks according to the active policy, rather than assuming the user still has the same permissions as in the previous turn.

When a response requests multiple tool calls, provide only the callbacks the application permitted for that turn. Whether execution is parallel or sequential depends on the relationship between the tools and orchestration configuration. Run in parallel only when the operations are independent and safe to execute concurrently. Set round limits, timeouts, and result size bounds to prevent uncontrolled tool-calling loops.

## 10. Avoiding duplicate tool names and overly broad tool sets

The tool name is the identifier used to map a tool call to a callback. Within the final tool set of a prompt, each name must resolve unambiguously.

If `defaultToolCallbacks(...)` already provides `lookup_inventory`, do not add another callback with the same name via `.toolCallbacks(...)` in the same prompt. If there are two distinct operations, give them clear names such as `lookup_inventory` and `lookup_order_status`.

There is no need to place every tool in the entire system into a single prompt. A small, well-described tool set makes it easier for the model to choose accurately, lowers the risk of misinvocation, and narrows the execution surface the application must protect.

## 11. Handling when no suitable tool exists

Not every question requires a tool call. If the policy-selected callback list is empty, the application can call the model without adding tools; the model will answer from the prompt content and existing knowledge. For questions requiring up-to-date data, the application should instruct the model to state its limitation clearly if no authorized data source is available.

If callbacks are present but the model does not select any tool, that may be the right behavior when the question needs no lookup. Do not force the model to call a tool for every question by writing overly broad tool descriptions or inappropriate prompt instructions.

If the user requests an operation for which the policy grants no callback, the application can reply that the action is unavailable or that the user needs appropriate permissions. Do not ask the model to invent a callback or guess another tool name.

## 12. Testing per-invocation tool provision

Test three parts separately.

**Policy tests:** for a principal with warehouse permissions, the policy returns the inventory callback; a principal with only order-support permissions does not receive the inventory callback; an unprivileged principal receives an empty list or only the appropriate public tools.

**Prompt tests:** use a mock model or `ChatModel` test double to inspect that the outgoing request contains the expected callback names and schemas. Verify that a subsequent prompt through the same `ChatClient` does not receive callbacks added on an earlier prompt.

**Execution tests:** simulate valid and invalid tool calls, verify the callback invokes the service with the expected arguments, `ToolContext` is supplied by the application, and the service rejects unauthorized access.

Basic test matrix:

| Case | Expected Tool Set | Expected Outcome |
|---|---|---|
| Warehouse staff asks about stock | `lookup_inventory` | Can look up permitted SKU/warehouse |
| Support staff asks about delivery | `lookup_order_status` | Does not see inventory tool if not needed |
| Caller without lookup permission | No sensitive callbacks | Cannot perform the operation |
| Two consecutive prompts needing different tool groups | Each prompt gets its own set | No tool leakage from the previous prompt |
| Callback provided but SKU belongs to out-of-scope warehouse | Inventory callback present | Service denies access to the resource |
| Model does not request a tool | Callback is still advertised | Service is not executed unrequested |
| Prompt has callbacks with duplicate names | Invalid configuration | Conflict detected before running |

## 13. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Tool does not appear to the model | Forgot to call `.tools(...)` or `.toolCallbacks(...)` on the prompt and no defaults exist | Register the callback for the intended invocation |
| Tool appears in every prompt | Configured via `defaultTools` or `defaultToolCallbacks` on a shared client | Switch to per-prompt registration or a specialized client |
| Next prompt still uses the wrong tool set | Reusing a cached callback list per caller or overly broad defaults | Recompute the callback set per principal on each request |
| Spring reports multiple beans of the same type | Injecting `ToolCallback` without distinguishing beans | Use `@Qualifier` or inject a list deliberately |
| Duplicate tool names | Two different callbacks share the same name in a prompt's tool set | Assign unique names and inspect the final tool set |
| User invokes an out-of-scope tool | Relying solely on descriptions or prompts for authorization | Select callbacks via server policy and check permissions in the service |
| Tenant leaks across requests | Storing context in a field or capturing it when creating a singleton | Pass context per request; do not hold user state in callbacks |
| Tool calling runs too many rounds for too long | No round limit, timeout, or result size limit | Set explicit orchestration budgets and timeouts |

## 14. Takeaways

- `.tools(...)` provides objects containing `@Tool` methods for the current prompt.
- `.toolCallbacks(...)` provides pre-built callbacks for the current prompt.
- `defaultTools(...)` and `defaultToolCallbacks(...)` set default tools at the `ChatClient.Builder` level; use them when tools fit every prompt of that client.
- To restrict tools by caller or business flow, authenticate and select callbacks on the server side before each call.
- `ToolContext` carries trusted application-created data; it is separate from model-generated arguments and does not replace authorization.
- Per-prompt tools do not automatically become default permissions for the next prompt; re-select the tool set on every request.
- Services must validate data and permissions every time a callback runs, even when the callback is provided only to authenticated user groups.

When building a multi-domain assistant, keep a shared `ChatClient` free of sensitive tools by default. On each request, authenticate the principal, select callbacks via policy, attach them with `.tools(...)` or `.toolCallbacks(...)`, pass trusted context if needed, and test both the final tool set and service behavior.
