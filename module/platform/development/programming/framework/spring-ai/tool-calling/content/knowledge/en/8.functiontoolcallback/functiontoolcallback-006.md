# Distinguishing Functions Without Input from Functions That Return No Data

When using `FunctionToolCallback`, Spring AI lets you add Java functions to the tool list according to their input and output data types. Two cases that are easily confused are functions **without input** and functions **that return no data**. The first case is naturally represented by `Supplier<O>`; the second case is represented by `Consumer<I>`. They differ at opposite ends of the function.

A `Supplier<O>` takes no parameters but produces a value. A `Consumer<I>` takes input data but returns no business value. If both input and output are needed, use `Function<I, O>`; if both ends are absent, you can use `Supplier<Void>` or wrap a `Runnable` into a supplier. In every case, `FunctionToolCallback` must still produce a string response under the `ToolCallback` contract to complete the tool calling protocol.

This lesson belongs to the FunctionToolCallback section of Spring AI Tool Calling, focusing on picking the right function type, generating the input schema, and understanding how results are passed back to the model.

After this lesson, you can:

- Distinguish a function taking no parameters from a function returning no value.
- Choose `Supplier`, `Consumer`, `Function`, or `BiFunction` appropriately for a tool.
- Create a `FunctionToolCallback` for a tool fetching data without arguments.
- Create a `FunctionToolCallback` for a tool taking data to perform an action without returning a business result.
- Understand the roles of `Void`, JSON Schema, `ToolContext`, and `ToolCallResultConverter` in these cases.

## 1. Two concepts at opposite ends

Look at the function signature before choosing a functional interface:

| Function type | Input | Output | Java Interface |
| --- | --- | --- | --- |
| Get current system status | None | Status data | `Supplier<Status>` |
| Send a notification | Send request | No return value | `Consumer<NotificationRequest>` |
| Look up an order by ID | Order ID | Order info | `Function<OrderRequest, OrderInfo>` |
| Perform an operation using input and context | Input and `ToolContext` | Result | `BiFunction<I, ToolContext, O>` |

`Supplier` and `Consumer` are not interchangeable ways of writing the same thing:

- **No input** means the function does not require the model to supply arguments. The function can read the clock, configuration, or system state on its own and return data.
- **No output** means the function produces no return value in Java. The function typically performs a side effect such as sending a notification, writing an audit log, or refreshing a cache.

A function can simultaneously have neither input nor output. In that case the Java signature is usually `Runnable`; `FunctionToolCallback` does not have a direct `builder` overload for `Runnable`, so it needs to be wrapped in a supported type such as `Supplier<Void>`.

## 2. Function with no input: Supplier

`Supplier<T>` has a `get()` method that takes no parameters and returns a value of type `T`. Use it when the model needs to ask the application to fetch data that requires no model-generated arguments.

Example: the user asks for the current system status. The service can determine the timestamp, application version, and dependency statuses on its own:

```java
public record SystemStatus(
        String application,
        String version,
        String health,
        Instant checkedAt) {
}

@Service
public class SystemStatusService {

    public SystemStatus currentStatus() {
        return new SystemStatus(
                "inventory-api",
                "2.4.1",
                "UP",
                Instant.now());
    }
}
```

Create a callback from a method reference of type `Supplier<SystemStatus>`:

```java
@Configuration(proxyBeanMethods = false)
public class SystemToolConfiguration {

    @Bean
    ToolCallback systemStatusTool(SystemStatusService statusService) {
        Supplier<SystemStatus> supplier = statusService::currentStatus;

        return FunctionToolCallback.builder("get_system_status", supplier)
                .description("Get the current status of the application and check timestamp. "
                        + "Use when the user asks whether the system is up and running.")
                .build();
    }
}
```

The `FunctionToolCallback.builder(name, Supplier<O>)` overload creates a builder with input type `Void` and output type `O`. The model does not need to send an application ID, hostname, or dummy parameter to invoke the tool. The input schema corresponds to the no-input case.

Pass the callback into a request:

```java
String answer = chatClient.prompt()
        .user("Is the inventory-api system currently healthy?")
        .tools(systemStatusTool)
        .call()
        .content();
```

The model requests to call `get_system_status`; Spring AI executes the supplier; the `SystemStatus` result is converted to a string and sent back to the model. The model can use that data to answer, such as stating the application is `UP` and checked at a specific time.

### When should you use Supplier?

- Reading the current time or current business date based on server configuration.
- Fetching application health status.
- Fetching public configuration info for the session.
- Fetching a list of pending tasks requiring no arguments from the model.

Do not use `Supplier` simply to hide a parameter. If the result depends on the user, tenant, or access rights, obtain that data from `ToolContext` or server-side security context. Never ask the model to supply identity or tenant itself.

## 3. Function with input that returns no data: Consumer

`Consumer<T>` has an `accept(T value)` method: it accepts an input value, performs work, and returns no value. This type fits operations with side effects that do not need to return a business object.

Example: the application receives a request to dispatch an internal notification:

```java
public record NotificationRequest(
        String recipient,
        String subject,
        String message) {
}

@Service
public class NotificationService {

    public void send(NotificationRequest request) {
        // Send notification through the internal system.
        // Provider integration is omitted in this example.
    }
}
```

Create a callback using `Consumer<NotificationRequest>`:

```java
@Configuration(proxyBeanMethods = false)
public class NotificationToolConfiguration {

    @Bean
    ToolCallback sendNotificationTool(NotificationService notificationService) {
        Consumer<NotificationRequest> consumer = notificationService::send;

        return FunctionToolCallback.builder("send_notification", consumer)
                .description("Send an internal notification to the specified recipient. "
                        + "Use only after the application has verified the caller is allowed to send.")
                .inputType(NotificationRequest.class)
                .build();
    }
}
```

The `FunctionToolCallback.builder(name, Consumer<I>)` overload creates a builder with input type `I` and output type `Void`. Because the function needs `NotificationRequest`, the builder must know the input type via `.inputType(NotificationRequest.class)` so Spring AI can generate the JSON Schema for arguments.

The model may request to call the tool with arguments such as:

```json
{
  "recipient": "ops-team",
  "subject": "System maintenance",
  "message": "The system will undergo maintenance at 22:00."
}
```

Spring AI converts the JSON into `NotificationRequest`, calls `consumer.accept(request)`, and waits for the operation to finish or throw an error. Java receives no return value from `Consumer`.

### Returning no data does not mean no tool response

`ToolCallback.call(...)` has a contract returning `String`, because the conversation protocol requires a tool response corresponding to the tool call. `FunctionToolCallback` uses `ToolCallResultConverter` to convert the function value into a string. With `Consumer`, the Java value has type `Void` and is usually `null`; therefore, do not rely on it to convey a meaningful business message to the model.

If the model needs to know the operation completed, there are two better approaches:

1. Use `Function<I, O>` and return a structured receipt, such as `NotificationReceipt` with status `SENT` and a transaction ID.
2. Provide a custom `ToolCallResultConverter` to turn the `null` result into an explicit completion message. Only produce a success message after the function finishes without error.

Example using `Function` when a verifiable result is needed:

```java
public record NotificationReceipt(String status, String reference) {
}

Function<NotificationRequest, NotificationReceipt> sendAndConfirm = request -> {
    String reference = notificationService.sendAndReturnReference(request);
    return new NotificationReceipt("SENT", reference);
};

ToolCallback sendNotification = FunctionToolCallback
        .builder("send_notification", sendAndConfirm)
        .description("Send an internal notification and return a confirmation code")
        .inputType(NotificationRequest.class)
        .build();
```

With this approach, the model receives a structured confirmation result instead of an empty value.

## 4. Function with neither input nor output

In Java, `Runnable` has `run()` taking no parameters and returning no data. This is the most direct representation for a task with no input and no output:

```java
Runnable refreshCache = cacheService::refresh;
```

`FunctionToolCallback` provides overloads for `Supplier`, `Consumer`, `Function`, and `BiFunction`, but has no direct overload for `Runnable`. You can wrap `Runnable` into `Supplier<Void>`:

```java
Supplier<Void> refreshCacheToolFunction = () -> {
    refreshCache.run();
    return null;
};

ToolCallback refreshCacheTool = FunctionToolCallback
        .builder("refresh_cache", refreshCacheToolFunction)
        .description("Refresh the application cache when requested by an administrator")
        .toolCallResultConverter((result, returnType) -> "Cache refreshed successfully.")
        .build();
```

The converter is only called when the function finishes and the result is being converted. If `cacheService.refresh()` throws an exception, the tool error handling flow is triggered; a success message should not be returned in that case.

In a real application, consider returning an `ActionReceipt` instead of `Void` if the model needs to know a job ID, completion timestamp, or status. A background task might only acknowledge that the request was accepted; it must not be described as finished while the work is still running.

## 5. Comparing signatures and callback construction

The primary overloads of `FunctionToolCallback` clearly show the differences:

| Java functional interface | Callback type | Requires `inputType`? | When to use |
| --- | --- | --- | --- |
| `Supplier<O>` | `FunctionToolCallback<Void, O>` | No need to declare a request type; input is `Void` | No arguments, has result. |
| `Consumer<I>` | `FunctionToolCallback<I, Void>` | Yes, to generate schema for `I` | Has arguments, no return value. |
| `Function<I, O>` | `FunctionToolCallback<I, O>` | Yes, to generate schema for `I` | Has arguments and result. |
| `BiFunction<I, ToolContext, O>` | `FunctionToolCallback<I, O>` | Yes, to generate schema for `I` | Needs arguments along with server context data. |
| `Supplier<Void>` | `FunctionToolCallback<Void, Void>` | Input is `Void` | No arguments and no business result. |

Do not confuse `Void` with `void`:

- `void` is a Java method return type keyword.
- `Void` is a reference class used as a generic type parameter when there is no input or output value.
- `null` is a runtime value that can be returned from an expression of type `Void`; it is not a data object for the model to consume.

## 6. When a function takes no arguments yet still needs ToolContext

Having no input from the model does not mean the tool needs no data at all. For example, a tool might need to know the currently logged-in tenant to fetch current account status. This data must come from the server, not from model-generated arguments.

`Supplier<O>` does not receive `ToolContext`. If context is needed, use the `BiFunction<I, ToolContext, O>` overload with `I` as `Void`:

```java
ToolCallback tenantStatusTool = FunctionToolCallback
        .<Void, TenantStatus>builder("get_current_tenant_status",
                (ignored, toolContext) -> {
                    String tenantId = (String) toolContext.getContext().get("tenantId");
                    return tenantStatusService.getStatus(tenantId);
                })
        .description("Get the current tenant status from the authenticated session context")
        .inputType(Void.class)
        .build();
```

The application passes context when building the request:

```java
String answer = chatClient.prompt()
        .user("What status is the current tenant in?")
        .tools(tenantStatusTool)
        .toolContext(Map.of("tenantId", authenticatedTenantId))
        .call()
        .content();
```

`authenticatedTenantId` must come from a principal or security context established by the server. `ToolContext` is an internal channel passing data to the callback; it does not authenticate the user on its own and does not replace authorization checks in the service.

Similarly, if an operation has no return value yet needs context, you can use `BiFunction<I, ToolContext, Void>` instead of `Consumer<I>`. This lets the method receive the authenticated actor or tenant without asking the model to send those values.

## 7. Input schemas of Supplier and Consumer

The schema reflects the input portion the model must provide:

- With `Supplier<O>`, the input type is `Void`; the model does not need to fill in any business fields. The tool description should state clearly what data will be retrieved automatically.
- With `Consumer<I>`, the schema is generated from `I`. The model must send all required fields to execute the operation.
- With `Function<I, O>`, the schema is also generated from `I`; `O` describes the Java result converted after execution, not an incoming argument schema.

For example, `NotificationRequest` produces a schema similar to:

```json
{
  "type": "object",
  "properties": {
    "recipient": { "type": "string" },
    "subject": { "type": "string" },
    "message": { "type": "string" }
  },
  "required": ["recipient", "subject", "message"]
}
```

For a tool with no input, do not add dummy fields like `unused`, `empty`, or `requestId` just to have JSON. If a session ID or tenant is needed, pass it via `ToolContext`. For tools with input, only put fields in the schema that the model can and is allowed to decide.

## 8. Execution lifecycle and results sent back to the model

Supplier and Consumer differ in function signature, yet once wrapped as `FunctionToolCallback`, they participate in the exact same tool calling flow:

```mermaid
sequenceDiagram
    participant U as User
    participant M as Model
    participant A as ChatClient / ToolCallingAdvisor
    participant C as FunctionToolCallback
    participant F as Supplier or Consumer
    participant R as ToolCallResultConverter

    U->>A: Question
    A->>M: Prompt + tool definition
    M-->>A: Tool call + arguments
    A->>C: Call callback
    C->>F: get() or accept(input)
    F-->>C: Value or no value
    C->>R: Convert result to String
    R-->>C: Tool response content
    C-->>A: Tool result
    A->>M: Tool response in conversation
    M-->>A: Final answer
    A-->>U: Response
```

`ToolCallback` has a `call(String toolInput)` method returning `String`. Thus, even when the Java function is a `Consumer` returning `Void`, Spring AI still needs to convert the execution result into tool response content. `ToolCallResultConverter` performs this conversion; the default converter uses Jackson to serialize the result. If explicit content is needed, return a DTO or configure a custom converter.

By default, the tool result is sent back to the model so the model can explain it or continue processing. If `ToolMetadata.returnDirect(true)` is set, the result can be returned directly to the caller instead of going back to the model. `returnDirect` is only appropriate when the final result already has the format the application needs; it does not turn a `Consumer` into a data-returning function.

## 9. Safe design choices for Consumers with side effects

Consumers commonly perform actions with impact: sending emails, pushing notifications, writing data, deleting files, or triggering workflows. The model may propose a tool call, but the application must decide whether that action is permitted to run.

For tools that write data or send notifications:

- Authenticate the user and enforce authorization in the business service.
- Do not take actor, tenant, sender address, or approval rights from the prompt if those values must be established by the server.
- Validate input data, enforce length limits, and strip disallowed fields.
- Use an idempotency key or duplicate-prevention mechanism on retries.
- Write audit logs for executed actions.
- Require user confirmation before sensitive or hard-to-reverse actions.

In particular, do not treat `Consumer.accept(...)` completing normally as proof that the recipient read the notification or that an external system completed all steps. Only return statuses the service can verify, such as `ACCEPTED`, `QUEUED`, or `SENT` according to the exact semantics of the integrated API.

## 10. Testing both cases

Testing callbacks directly separates function behavior from the model's decision to invoke a tool.

With `Supplier`, verify no input is required and the expected result is returned:

```java
@Test
void supplierToolReturnsCurrentStatus() {
    Supplier<SystemStatus> supplier = () ->
            new SystemStatus(
                    "inventory-api",
                    "2.4.1",
                    "UP",
                    Instant.parse("2026-11-27T10:00:00Z"));

    ToolCallback callback = FunctionToolCallback
            .builder("get_system_status", supplier)
            .description("Get system status")
            .build();

    String result = callback.call("{}");

    assertThat(result).contains("inventory-api");
    assertThat(result).contains("UP");
}
```

With `Consumer`, verify input is forwarded properly and the side effect runs only once:

```java
@Test
void consumerToolExecutesWithRequest() {
    AtomicReference<NotificationRequest> received = new AtomicReference<>();
    Consumer<NotificationRequest> consumer = received::set;

    ToolCallback callback = FunctionToolCallback
            .builder("send_notification", consumer)
            .description("Send internal notification")
            .inputType(NotificationRequest.class)
            .build();

    callback.call("""
            {
              "recipient": "ops-team",
              "subject": "Maintenance",
              "message": "Maintenance at 22:00"
            }
            """);

    assertThat(received.get()).isNotNull();
    assertThat(received.get().recipient()).isEqualTo("ops-team");
}
```

Additional tests should cover missing input, wrong types, service exceptions, permission denial, duplicate retries, and result content after the converter runs. For `Supplier`, verify that the tool does not require dummy arguments. For `Consumer`, verify the callback only reports success after the side effect finishes per the service contract.

## 11. Quick selection rules

| Requirement | Choose |
| --- | --- |
| No parameters needed from model, needs to return current data | `Supplier<O>` |
| Model needs to send data, only performs a side effect | `Consumer<I>` |
| Needs input and needs to return data for the model to use next | `Function<I, O>` |
| Needs input plus server context and returns data | `BiFunction<I, ToolContext, O>` |
| No input, no output | `Supplier<Void>` wrapping the task, or consider returning a receipt |
| No input, but needs server context | `BiFunction<Void, ToolContext, O>` |

The key takeaway: "no input" describes data entering the function; "no data returned" describes the value leaving the function. Choose the functional interface along both of these dimensions, then decide what tool response content the model needs to receive after the callback runs.

## References

- [Spring AI Reference — Tool Calling and FunctionToolCallback](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI API — FunctionToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/function/FunctionToolCallback.html)
- [Spring AI API — FunctionToolCallback.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/function/FunctionToolCallback.Builder.html)
- [Java API — Supplier](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/function/Supplier.html)
- [Java API — Consumer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/function/Consumer.html)

Examples follow the Spring AI 2.1.x API. When using another version, verify the `FunctionToolCallback.builder(...)` overloads and check how `ToolCallResultConverter` handles `Void` results in that version.
