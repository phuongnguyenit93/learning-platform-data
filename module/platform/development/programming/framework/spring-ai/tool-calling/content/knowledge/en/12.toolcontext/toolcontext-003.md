# Reading ToolContext in a Method or Callback

`ToolContext` allows a Spring AI tool to receive additional application-provided data during execution, such as the current tenant, authenticated user ID, request ID, or time zone. These values serve internal application logic and do not need to become JSON parameters that the model must generate itself.

In a method annotated with `@Tool`, you can declare `ToolContext` as a special parameter. For function-based tools, use `BiFunction<I, ToolContext, O>`. For custom callbacks, override `call(String toolInput, ToolContext toolContext)`. All three approaches separate model-suggested data from application-controlled execution context.

`ToolContext` does not authenticate the user or grant permissions on its own. The application must construct the context from a trusted source, pass it for the appropriate request, and then check permissions and resource scope in the business service when the callback runs.

## What Does ToolContext Contain and When Is It Passed?

`ToolContext` is the object Spring AI uses to carry an additional data map to tool execution. Each entry has a key and a corresponding Java value. The callback reads the map via `getContext()`.

| Data | Appropriate source | Used in callback for what? |
| --- | --- | --- |
| `tenantId` | Tenant resolved from the login session or valid access token | Scoping queries to the current tenant. |
| `userId` | Authenticated principal | Checking resource permissions or recording the actor. |
| `requestId` / `correlationId` | Middleware or orchestration layer | Correlating logs across request, tool call, and service. |
| `locale` / `timeZone` | Application-verified user settings | Formatting dates/times or content according to context. |
| `traceId` | Tracing system | Following calls across services. |

The data flow proceeds as follows:

1. The application authenticates the request and collects the required context values.
2. The application passes the map via `.toolContext(...)` on the `ChatClient` request.
3. Spring AI sends the prompt and tool definitions to the model. The context map does not become model arguments.
4. The model returns the tool name along with JSON arguments.
5. Spring AI dispatches the callback and passes both JSON arguments and `ToolContext` to the execution step.
6. The method or callback reads the context, validates the data, and calls the business service.

```mermaid
sequenceDiagram
    actor User as User
    participant App as Application
    participant Client as ChatClient
    participant Model as ChatModel
    participant Tool as Tool method / callback
    participant Service as Business service

    User->>App: Send request
    App->>App: Authenticate, resolve tenant and user
    App->>Client: prompt + ToolContext
    Client->>Model: Prompt + tool definition/schema
    Note over Client,Model: Context is not sent as tool arguments
    Model-->>Client: Tool call with JSON arguments
    Client->>Tool: Arguments + ToolContext
    Tool->>Tool: Read context and validate input
    Tool->>Service: Call business logic with trusted tenant/user
    Service-->>Tool: Result or business error
    Tool-->>Client: Tool result
    Client->>Model: Tool result in conversation
    Model-->>Client: Final answer
    Client-->>App: Response content
```

## Passing Context from ChatClient

In Spring AI, `ChatClient` lets you attach a context map to a request using `.toolContext(Map<String, Object>)`. Build the map right at the orchestration layer after authenticating the user and determining the request scope.

```java
import java.util.Map;

String answer = chatClient.prompt()
        .user("List my pending orders.")
        .tools(orderTools)
        .toolContext(Map.of(
                "tenantId", authenticatedTenantId,
                "userId", authenticatedUserId,
                "requestId", requestId))
        .call()
        .content();
```

In the example, `authenticatedTenantId` and `authenticatedUserId` must be obtained from `Authentication`, the principal, or a server-side authentication service. Do not take these values from prompt content, arbitrary query parameters, or model-generated JSON.

The map is bound to the specific request. This works well with a shared `ChatClient` in the application: each request can pass a different context without mutating fields on the `ChatClient` bean or singleton callbacks.

`ToolContext` is supplementary execution-time data. If the model needs a business piece of information to decide how to call the tool, that information must be in the tool description or an appropriate input schema. Do not use context to hide a business parameter that the model genuinely needs to select.

## Reading ToolContext in a `@Tool` Method

When a method annotated with `@Tool` declares a parameter of type `ToolContext`, Spring AI supplies the context when invoking the method. This parameter is a framework special parameter; it is not included in the JSON Schema seen by the model and the model does not need to send a corresponding field.

Example of a tenant-scoped order lookup tool:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "List orders in the current tenant, optionally filtered by status")
    public List<OrderSummary> findOrders(
            @ToolParam(
                    description = "Order status to filter by; omit to retrieve all statuses",
                    required = false)
            String status,
            ToolContext toolContext) {

        Map<String, Object> context = toolContext.getContext();
        String tenantId = requireContextString(context, "tenantId");
        String userId = requireContextString(context, "userId");

        return this.orderService.findVisibleOrders(tenantId, userId, status);
    }

    private static String requireContextString(
            Map<String, Object> context,
            String key) {
        Object value = context.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Missing valid context: " + key);
        }
        return text;
    }
}
```

In the example:

- `status` is a model-provided parameter. It is described with `@ToolParam` and appears in the schema.
- `toolContext` is a Spring AI-provided parameter at execution time. It does not appear in the schema.
- `tenantId` and `userId` are read from the context map and passed to the service to scope the data.
- `requireContextString(...)` refuses execution if required context data is missing.

`OrderService.findVisibleOrders(...)` must still check permissions and per-order scope. Receiving `tenantId` from context does not by itself prove the user is allowed to read all orders in the tenant.

### Distinguishing Model Parameters from Special Parameters

| Method parameter | Data source | Present in tool schema? | Example |
| --- | --- | --- | --- |
| `String status` with `@ToolParam` | JSON arguments generated by the model | Yes | `{"status":"PENDING"}` |
| `ToolContext toolContext` | Map passed by the application via the request | No | `toolContext.getContext().get("tenantId")` |

Do not declare `tenantId` as a regular parameter and expect the model to send it back. That allows the model to propose an arbitrary tenant and blurs the boundary between user data and authentication data.

## Reading ToolContext in FunctionToolCallback

If the tool is expressed as a Java function instead of a `@Tool` method, you can use `BiFunction<I, ToolContext, O>`. The first parameter is the input DTO from the model; the second parameter is the application context.

```java
import java.util.function.BiFunction;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;

public record OrderLookupRequest(String orderId) {}

BiFunction<OrderLookupRequest, ToolContext, OrderSummary> lookupOrder =
        (request, toolContext) -> {
            String tenantId = ToolContextValues.requiredString(toolContext, "tenantId");
            String userId = ToolContextValues.requiredString(toolContext, "userId");

            if (request.orderId() == null || request.orderId().isBlank()) {
                throw new IllegalArgumentException("orderId must not be blank");
            }

            return orderService.findVisibleOrder(
                    tenantId, userId, request.orderId());
        };

ToolCallback lookupOrderCallback = FunctionToolCallback
        .builder("orders_lookup", lookupOrder)
        .description("Look up an order within the current user's scope")
        .inputType(OrderLookupRequest.class)
        .build();
```

In the example, `orderService` is injected into the callback configuration; `ToolContextValues` is a type-checked context reader helper defined in a later section.

Registering the callback and context for the request:

```java
import java.util.Map;

String answer = chatClient.prompt()
        .user("Look up order ORD-2026-001.")
        .toolCallbacks(lookupOrderCallback)
        .toolContext(Map.of(
                "tenantId", authenticatedTenantId,
                "userId", authenticatedUserId))
        .call()
        .content();
```

`inputType(OrderLookupRequest.class)` specifies the data type used to generate the input schema. `ToolContext` is the second parameter of `BiFunction`, not a field of `OrderLookupRequest`. Thus the model only generates `orderId`; the application is responsible for providing tenant and user.

## Reading ToolContext in a Custom ToolCallback

When you need full control over JSON parsing or the schema, you can implement `ToolCallback`. The interface provides the `call(String toolInput, ToolContext toolContext)` overload so the callback receives both arguments and context. If a tool strictly requires context, reject contextless calls instead of assigning default values.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;

public final class OrderLookupCallback implements ToolCallback {

    private final OrderService orderService;
    private final ObjectMapper objectMapper;
    private final ToolDefinition definition;

    public OrderLookupCallback(
            OrderService orderService,
            ObjectMapper objectMapper) {
        this.orderService = orderService;
        this.objectMapper = objectMapper;
        this.definition = ToolDefinition.builder()
                .name("orders_lookup")
                .description("Look up an order by ID within the current user's scope")
                .inputSchema("""
                        {
                          "type": "object",
                          "properties": {
                            "orderId": {
                              "type": "string",
                              "description": "Order ID to look up"
                            }
                          },
                          "required": ["orderId"],
                          "additionalProperties": false
                        }
                        """)
                .build();
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return this.definition;
    }

    @Override
    public String call(String toolInput) {
        throw new IllegalStateException("orders_lookup requires the request ToolContext");
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        if (toolContext == null) {
            throw new IllegalStateException("Missing ToolContext");
        }

        try {
            OrderLookupRequest request = this.objectMapper.readValue(
                    toolInput, OrderLookupRequest.class);
            String tenantId = ToolContextValues.requiredString(toolContext, "tenantId");
            String userId = ToolContextValues.requiredString(toolContext, "userId");

            OrderSummary result = this.orderService.findVisibleOrder(
                    tenantId, userId, request.orderId());
            return this.objectMapper.writeValueAsString(result);
        }
        catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Invalid arguments for orders_lookup", ex);
        }
    }
}
```

The example above assumes `ToolContextValues`, `OrderLookupRequest`, and the business types are declared in the same module or imported appropriately. `call(String)` rejects contextless calls because the callback requires tenant and user; only the context-aware overload executes the business logic. If a tool does not need context, the implementation may only need `call(String)`.

## Reading Context Safely and with Type Checking

`getContext()` returns a `Map<String, Object>`. Because the values have type `Object`, do not cast directly without checking:

```java
Object rawTenantId = toolContext.getContext().get("tenantId");
if (!(rawTenantId instanceof String tenantId) || tenantId.isBlank()) {
    throw new IllegalStateException("Invalid tenantId in ToolContext");
}
```

For contexts with complex structures, define centralized reader functions or a dedicated adapter class. This avoids having each callback cast and interpret keys differently.

```java
public final class ToolContextValues {

    private ToolContextValues() {}

    public static String requiredString(ToolContext context, String key) {
        if (context == null) {
            throw new IllegalStateException("Missing ToolContext");
        }

        Object value = context.getContext().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Context '" + key + "' must be a non-blank string");
        }
        return text;
    }
}
```

If a key is optional, handle the missing-value case explicitly:

```java
Object rawTimeZone = toolContext.getContext().get("timeZone");
String timeZone = rawTimeZone instanceof String value && !value.isBlank()
        ? value
        : "UTC";
```

Only use a default when business rules explicitly specify it. For tenant, principal, or permissions, missing context should usually make the operation fail safely instead of using a default value.

## Context Is Not Tool Arguments

This is the most important boundary when designing tools:

| Characteristic | Tool arguments | ToolContext |
| --- | --- | --- |
| Who creates it? | Generated by the model per schema from the prompt and tool definition | Created by the application from the request, login session, or trusted configuration |
| Sent to the model? | Yes | Not included in tool arguments |
| Purpose | Represents business data the model needs to choose or infer | Provides internal execution context |
| Examples | `orderId`, `status`, `pageSize` | `tenantId`, `authenticatedUserId`, `requestId` |
| How to validate | Schema, data validation, and business rules | Verify origin, data type, lifecycle, and permissions |

Do not turn authentication details into part of the prompt hoping the model will preserve the value. The prompt is sent to the provider, and the model can reinterpret or regenerate arguments. Context passed outside the schema helps the application keep internal data at the proper boundary.

## Context Lifecycle and Handling Multiple Tool Calls

Context should be scoped to the request or `ChatClient` invocation that created it. Do not store user context in fields of a singleton callback, static maps, or shared variables that could be overwritten by another request.

If a model response requests multiple tool calls, callbacks within the same request may receive the same context attached by the application. Therefore:

- Do not mutate the context map inside a callback.
- Do not store per-call mutable state on a shared callback object.
- Do not assume an execution order among multiple tool calls unless business logic enforces it.
- For asynchronous processing, ensure context data is passed through the tool calling API; do not rely on `ThreadLocal` or `SecurityContextHolder` automatically existing on another thread.
- If different tools need different data, use clear key names or dedicated callback adapters; do not let callbacks read arbitrary keys outside the agreed contract.

`ToolContext` is execution input data, not long-lived session storage. If conversational state needs to be kept across multiple HTTP requests, the application must store and restore that state using an appropriate conversation/session mechanism, then re-verify permissions on the current request.

## Security When Using ToolContext

The fact that context is not sent as tool arguments does not mean every value put into the map is automatically trustworthy. Trust depends on where the application obtains the value and how it is verified.

1. **Build context server-side:** get `tenantId` and `userId` from the authenticated principal or identity service. Never copy values suggested by the model.
2. **Pass only necessary data:** prefer IDs, request IDs, and locale; avoid passing the entire `Authentication`, session object, or large entities.
3. **Enforce permissions in the service:** callbacks must invoke services that check authorities and resource-level permissions. Having `tenantId` does not mean the user is permitted to read every record in the tenant.
4. **Do not pass secrets:** do not put passwords, API keys, access tokens, or credentials into the context if the callback can use a separate security mechanism.
5. **Limit log contents:** do not log the entire map; only log non-sensitive keys or necessary correlation IDs.
6. **Isolate context across users:** never reuse a previous request's map for a subsequent request; test two concurrent requests with different tenants.
7. **Fail closed on missing context:** if a tool requires a tenant or user ID and does not receive it, stop before accessing data.

For example, `orders_lookup` requires `tenantId` and `userId`. The callback reads both values and calls `OrderService.findVisibleOrder(...)`. The service must still check permission to view that specific `orderId` and ensure it falls within the user's allowed scope. Never use `orderId` as proof that the resource belongs to the caller.

## Handling Errors When Context Is Missing or Invalid

Distinguish model input errors from application context errors:

| Scenario | Error source | Handling |
| --- | --- | --- |
| JSON missing `orderId` | Tool arguments | Reject arguments before calling the service. |
| `tenantId` absent from context | Request configuration or authentication | Halt execution and record a configuration/security error. |
| `userId` has wrong type | Inconsistent context construction | Reject; standardize types at the orchestration layer. |
| User lacks permission to view order | Authorization | Service denies access. |
| Order belongs to another tenant | Resource scope | Service denies access even though context has a valid tenant. |
| Context not propagated across async task | Context propagation | Pass context explicitly across execution flows instead of relying on thread-locals. |
| Service result contains sensitive data | Output design | Filter the result DTO before returning it to the model. |

Do not return stack traces, query statements, connection details, or sensitive context contents in tool results. You may return standardized business error messages so the model can explain them to the user.

## Testing Reading ToolContext

Separately test that the application passes context, the callback reads the right keys, and the service executes within the right scope.

### Unit test for a `@Tool` method

Create a `ToolContext` with a specific map and invoke the method directly:

```java
var context = new ToolContext(Map.of(
        "tenantId", "tenant-a",
        "userId", "user-01"));

List<OrderSummary> result = orderTools.findOrders("PENDING", context);

verify(orderService).findVisibleOrders("tenant-a", "user-01", "PENDING");
```

Also test missing `tenantId`, missing `userId`, wrong-type values, and service access denials. This unit test does not need to call a real model.

### Unit test for BiFunction

```java
var context = new ToolContext(Map.of("tenantId", "tenant-b", "userId", "user-02"));
var request = new OrderLookupRequest("ORD-2026-001");

OrderSummary result = lookupOrder.apply(request, context);

verify(orderService).findVisibleOrder(
        "tenant-b", "user-02", "ORD-2026-001");
```

Also test null `ToolContext` or missing required keys. If the function is invoked through `FunctionToolCallback`, verify additionally that the callback forwards the context to the `BiFunction` and maps JSON input to the right DTO.

### Integration test via ChatClient

Mock the model or use controlled tool call responses to verify:

- The request has the right set of callbacks attached.
- `toolContext(...)` receives values from the authenticated principal.
- The tool method or callback receives the same context values at execution time.
- Context values do not appear in JSON arguments sent by the model.
- Two requests with different tenants do not mix up each other's context.
- A callback missing context does not access the service.

Do not check only the model's final answer. Verify that the service was called with the right tenant/user to catch cases where the answer sounds right but queried the wrong scope.

## Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ToolContext` in method is always empty | Request omitted `.toolContext(...)` or created a map missing keys | Check request creation and map construction before calling `ChatClient`. |
| Model is asked to provide `tenantId` | Tenant was declared as a normal parameter in the tool schema | Move tenant to `ToolContext` and keep the schema limited to required business data. |
| Callback receives context but wrong tenant | Context was taken from an untrusted source or shared across requests | Create a separate map from the authenticated principal for each request. |
| `ClassCastException` when reading context | Direct cast without checking the value | Use a reader helper that checks `instanceof` and throws a clear error. |
| Callback on another thread cannot see SecurityContext | Relied on thread-local instead of passing context explicitly | Pass `ToolContext` or deliberately configure SecurityContext propagation. |
| Callback mutates context map and errors | Context map is provided for reading, not mutable state | Create a separate object/map for callback computation data. |
| Sensitive data appears in logs | Logged the entire context or arguments | Log only safe metadata and correlation IDs. |

## Implementation Workflow

1. Determine which data is chosen by the model and which must be provided by the application.
2. Declare business fields in the schema; do not include principal or tenant in the schema.
3. Build `ToolContext` from the authenticated request via `.toolContext(Map<String, Object>)`.
4. Read context in `@Tool` methods, `BiFunction<I, ToolContext, O>`, or `ToolCallback.call(...)` depending on how the tool is constructed.
5. Check types and presence of required context keys.
6. Pass trusted tenant/user to the service and verify permissions on the specific resource.
7. Do not store context as mutable state in shared callbacks; ensure context is request-scoped.
8. Test valid context, missing/invalid keys, two concurrent requests, and unauthorized access.

When reading `ToolContext` properly, the method or callback receives the context needed to execute business logic within the application-defined scope. The model only generates arguments according to the schema; the application retains authority over identity, tenant, access rights, and which actions are actually permitted.

## References

- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.x API — ToolContext](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/model/ToolContext.html)
- [Spring AI 1.0.x API — ToolCallback](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI 1.0.x API — FunctionToolCallback](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/function/FunctionToolCallback.html)
