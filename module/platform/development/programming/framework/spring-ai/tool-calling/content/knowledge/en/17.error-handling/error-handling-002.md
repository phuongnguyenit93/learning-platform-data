# ToolExecutionException and ToolExecutionExceptionProcessor

When a Spring AI tool encounters an error during execution, the framework represents that failure with `ToolExecutionException`. `ToolExecutionExceptionProcessor` decides the next step: convert the error into a safe string to send back to the model, or throw the exception for the application to handle.

These two components have distinct responsibilities. `ToolExecutionException` is the exception wrapping the execution failure and holding the definition of the failed tool. `ToolExecutionExceptionProcessor` is the policy for handling that exception. Separating the two lets the application choose how to handle each error type without embedding conversation orchestration logic into every tool.

The examples in this article use Spring AI 1.0.x APIs, verified against the Spring AI 1.0.9 documentation and Javadocs. These core APIs were introduced in Spring AI 1.0.0; check the Javadocs for your project's version if you are using a different version line.

## Where Do Exceptions Appear in the Tool Calling Flow?

The model only requests tool calls and generates arguments. The application is the component that executes the callback. When a method, function, or custom callback fails, the error passes through `ToolCallingManager`, where `ToolExecutionExceptionProcessor` is invoked to decide how to respond.

```mermaid
sequenceDiagram
    actor User as User
    participant Model as ChatModel
    participant Manager as ToolCallingManager
    participant Callback as ToolCallback
    participant Service as Business Service
    participant Processor as ToolExecutionExceptionProcessor

    User->>Model: Business request
    Model-->>Manager: Tool call + arguments
    Manager->>Callback: Execute tool
    Callback->>Service: Invoke service
    Service--xCallback: Throw exception
    Callback-->>Manager: ToolExecutionException
    Manager->>Processor: process(exception)
    alt Return error to model
        Processor-->>Manager: Error message as String
        Manager-->>Model: Tool response containing error
        Model-->>User: Explain or try another approach
    else Throw error to application
        Processor--xManager: Throw exception
        Manager--xModel: Stop tool execution
        Note over Manager,User: Application handles exception at caller layer
    end
```

With framework-controlled tool execution, `ChatModel` uses `ToolCallingManager` to run tools and process results. If using user-controlled execution, the application invokes `ToolCallingManager.executeToolCalls(...)` inside its own loop; the processor is still used inside `DefaultToolCallingManager`. If the application invokes a callback directly outside the manager, the processor does not run automatically — the caller must handle errors itself.

## What Is ToolExecutionException?

`ToolExecutionException` lives in the `org.springframework.ai.tool.execution` package and extends `RuntimeException`. It is used to represent a failure that occurs during tool execution.

The Spring AI 1.0.x constructor takes two arguments:

```java
public ToolExecutionException(ToolDefinition toolDefinition, Throwable cause)
```

Key details:

| Member | Meaning |
| --- | --- |
| `getToolDefinition()` | Returns the definition of the failed tool, including name, description, and input schema. |
| `getCause()` | The underlying cause thrown by the method, function, or callback. |
| `getMessage()` | Message of the wrapper exception; should not be assumed safe to send to the model by default. |

Example creating the exception in a custom callback:

```java
throw new ToolExecutionException(toolDefinition, cause);
```

For `@Tool`-annotated methods or `FunctionToolCallback`, Spring AI manages the callback and wraps execution errors using the framework's mechanism. If implementing `ToolCallback` manually, the Spring AI documentation requires throwing `ToolExecutionException` when logic inside `call()` fails so `ToolExecutionExceptionProcessor` receives the proper exception type.

`ToolExecutionException` holds the `ToolDefinition`, so logs can record the tool name without parsing the message. Do not include full tool arguments in the exception message: that data may contain personal information, tokens, or sensitive content.

## What Does ToolExecutionExceptionProcessor Decide?

`ToolExecutionExceptionProcessor` is a functional interface with a single method:

```java
package org.springframework.ai.tool.execution;

@FunctionalInterface
public interface ToolExecutionExceptionProcessor {

    String process(ToolExecutionException exception);
}
```

Upon receiving the exception, the processor has two ways to conclude:

1. Return a `String`: the manager uses that string as the tool response content and sends it back to the model. The model can explain the error, ask for more information, or choose another tool.
2. Throw an exception: the error propagates back to the caller to be handled by the application's controller, service, or exception handler.

The returned string is not an HTTP response and does not automatically become a message to the user. When the processor returns a string, the model receives it as the tool's output; the model may paraphrase it in the final answer.

Because the error string becomes input data for the model, only normalized content should be returned. Do not return stack traces, SQL, table names, internal endpoints, credentials, or raw exception messages unless their content has been vetted.

## Default Behavior of DefaultToolExecutionExceptionProcessor

When using the Spring AI Spring Boot Starter, `DefaultToolExecutionExceptionProcessor` is auto-configured. By default in Spring AI 1.0.x:

- Messages from errors whose cause is a `RuntimeException` are converted to a string and sent back to the model.
- Checked exceptions and `Error` are always thrown to the caller.
- You can set `alwaysThrow = true` to throw `ToolExecutionException` instead of sending error messages to the model.

Example of an order lookup tool:

```java
import org.springframework.ai.tool.annotation.Tool;

public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up order by ID")
    public OrderSummary findOrder(String orderId) {
        return this.orderService.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

If `OrderNotFoundException` is a `RuntimeException`, the default processor may send its message back to the model. If the exception message contains an order ID or data that should not be disclosed, change the handling with a custom processor or configure it to throw errors to the caller.

### Configuration via application.yml

The `spring.ai.tools.throw-exception-on-error` property controls the default processor's mode:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

| Value | Behavior | Default |
| --- | --- | --- |
| `false` | Runtime errors are converted into a message sent back to the model; checked exceptions and `Error` are still thrown. | Yes |
| `true` | Tool execution errors are thrown to the caller for the application to handle. | No |

Setting `true` is appropriate when the API needs to return explicit HTTP statuses, such as 403 for insufficient permissions or 404 when a resource does not exist. Setting `false` is suitable for business errors recoverable in conversation, such as looked-up data not existing where the model can ask the user to double-check the ID.

This property controls the default processor created by auto-configuration. If the application provides a custom `ToolExecutionExceptionProcessor` bean, configure the policy inside that bean rather than assuming the property will alter custom logic.

### Configuration via Constructor

You can change the mode using the constructor:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

When `true`, the processor throws the exception for the caller to handle. When `false`, the processor uses the default behavior: runtime errors may be sent back to the model, while checked exceptions and `Error` are still thrown.

## Allowlisting Exceptions to Rethrow

`DefaultToolExecutionExceptionProcessor.Builder` lets you configure a list of runtime exception classes to unwrap and rethrow rather than converting into a message for the model. This preserves conversational behavior for ordinary errors while routing specific critical exceptions back to the application.

```java
import java.util.List;

import org.springframework.ai.tool.execution.DefaultToolExecutionExceptionProcessor;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.security.access.AccessDeniedException;

@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return DefaultToolExecutionExceptionProcessor.builder()
            .alwaysThrow(false)
            .rethrowExceptions(List.of(
                    AccessDeniedException.class,
                    PaymentApprovalRequiredException.class))
            .build();
}
```

In this example:

- Ordinary runtime errors are still converted into messages for the model.
- `AccessDeniedException` and `PaymentApprovalRequiredException` are unwrapped and rethrown for the application layer to handle.
- Checked exceptions and `Error` are still thrown per the default behavior.

Types in `rethrowExceptions(...)` must be subclasses of `RuntimeException`. Only allowlist exceptions that the caller actually needs to handle separately. If `alwaysThrow(true)` is set, all errors are thrown, so an allowlist is typically unnecessary.

## Creating a Custom ToolExecutionExceptionProcessor

When errors need business-specific classification, implement a custom processor. For instance, an order-not-found error can return a stable error code to the model; an access-denied error is propagated to the caller; unknown errors should not leak their original message.

```java
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
public class ApplicationToolExceptionProcessor
        implements ToolExecutionExceptionProcessor {

    @Override
    public String process(ToolExecutionException exception) {
        Throwable cause = exception.getCause();

        if (cause instanceof OrderNotFoundException) {
            return "{\"code\":\"ORDER_NOT_FOUND\","
                    + "\"message\":\"Order not found. Please check the order ID.\"}";
        }

        if (cause instanceof InvalidOrderStateException) {
            return "{\"code\":\"INVALID_ORDER_STATE\","
                    + "\"message\":\"The order is not currently in a state that allows this operation.\"}";
        }

        if (cause instanceof AccessDeniedException) {
            // Let the application layer handle access control; do not ask the model to decide permissions.
            throw exception;
        }

        // Unknown error: propagate to caller, do not send raw exception message to the model.
        throw exception;
    }
}
```

The processor returns JSON strings for the two known business errors. The model can use `code` to explain the issue or ask the user for different details. For permission errors and unknown errors, the processor throws `ToolExecutionException` so the application layer handles them. This prevents the model from interpreting a security or internal failure as a promise to perform the action later.

If you want to log, extract the tool name via `exception.getToolDefinition().name()` and the cause class. Do not log full inputs, context, or secrets. Full exception logs should only be stored in internal logging systems with access controls.

### Registering the Processor as a Spring Bean

With Spring Boot, provide a custom bean to replace the default processor:

```java
@Configuration
class ToolErrorConfiguration {

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
        return new ApplicationToolExceptionProcessor();
    }
}
```

If the processor is a `@Component`, do not declare a second bean. There should be only one processor bean used for the default tool calling manager; multiple beans of the same type can cause ambiguous injection or unclear configuration.

### Registering via ToolCallingManager.Builder

When constructing `DefaultToolCallingManager` manually, pass the processor through the builder:

```java
import org.springframework.ai.model.tool.DefaultToolCallingManager;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;

@Bean
ToolCallingManager toolCallingManager(
        ToolExecutionExceptionProcessor exceptionProcessor) {
    return DefaultToolCallingManager.builder()
            .toolExecutionExceptionProcessor(exceptionProcessor)
            .build();
}
```

`DefaultToolCallingManager.Builder.toolExecutionExceptionProcessor(...)` accepts the processor to use during execution. This is useful when the application wants to configure the manager itself or pair it with a custom `ToolCallbackResolver`. If providing a manager bean, verify that `ChatModel` or `ToolCallingAdvisor` actually uses that manager; creating a bean that is not wired into the execution flow will not change behavior.

## Custom ToolCallback Must Throw the Right Exception Type

For `@Tool` methods and `FunctionToolCallback`, Spring AI supplies the callback implementation and wraps execution failures. When implementing `ToolCallback` yourself, the callback must throw `ToolExecutionException` so the manager routes the error through the processor.

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class InventoryLookupCallback implements ToolCallback {

    private final InventoryService inventoryService;
    private final ToolDefinition toolDefinition;
    private final ToolMetadata toolMetadata;

    public InventoryLookupCallback(
            InventoryService inventoryService,
            ToolDefinition toolDefinition,
            ToolMetadata toolMetadata) {
        this.inventoryService = inventoryService;
        this.toolDefinition = toolDefinition;
        this.toolMetadata = toolMetadata;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return this.toolDefinition;
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return this.toolMetadata;
    }

    @Override
    public String call(String toolInput) {
        try {
            InventoryRequest request = parseAndValidate(toolInput);
            InventorySummary result = this.inventoryService.lookup(request);
            return serializeResult(result);
        }
        catch (ToolExecutionException ex) {
            throw ex;
        }
        catch (Exception ex) {
            throw new ToolExecutionException(this.toolDefinition, ex);
        }
    }
}
```

`parseAndValidate(...)` and `serializeResult(...)` represent application-implemented parsing/serialization helpers. In production code, you can catch specific exceptions instead of catching generic `Exception`, but failures inside `call()` must be converted into `ToolExecutionException` if you want to use the shared processor. Never catch `Error` and turn it into an ordinary business error.

Do not call `ToolExecutionExceptionProcessor.process(...)` directly inside the callback. The callback should only throw the error with the tool definition and cause; `ToolCallingManager` is where the shared policy is applied. If the callback handles it preemptively, it bypasses the centralized policy and can create inconsistent behavior across tools.

## Classifying Errors: Which Go to the Model, Which Go to the Caller?

Not every error is suitable for model self-recovery. Classify them by recoverability and sensitivity:

| Error type | Example | Typically appropriate handling |
| --- | --- | --- |
| Business-invalid input | Unsupported status, end date before start date | Return a standardized error code so the model asks the user to fix the input, provided the error contains no sensitive info. |
| Resource not found | No order exists with the entered ID | Return a clear `not_found` message for the model to explain. |
| State conflict | Order already shipped so it cannot be canceled | Return a business error code so the model explains the unmet precondition. |
| Insufficient permissions | User lacks permission to issue refunds | Throw to caller or return a minimal denial message; never let the model grant itself permissions. |
| Transient infrastructure failure | Database timeout, dependent service unavailable | Usually handled at application/resilience layer; if sent to model, provide only a filtered temporary-error message. |
| Programming bug or severe system error | `NullPointerException`, `OutOfMemoryError` | Throw to caller and handle as a system error; do not ask the model to fix it. |

A practical rule: only send the model errors that help it take a safe next step. Errors requiring HTTP status codes, auditing, rollback, ops alerts, or security investigation should be routed back to the application.

## Do Not Confuse Tool Errors with Model Call Errors

`ToolExecutionExceptionProcessor` handles exceptions raised during tool execution via `DefaultToolCallingManager`. It is not a catch-all handler for every error in an AI application.

| Error | Goes through ToolExecutionExceptionProcessor? | Appropriate handling point |
| --- | --- | --- |
| `@Tool` method throws runtime exception | Yes, via callback and manager | Processor or caller. |
| Function callback throws exception | Yes, via callback and manager | Processor or caller. |
| Custom `ToolCallback.call()` throws `ToolExecutionException` | Yes | Processor or caller. |
| Custom callback throws arbitrary exception without proper wrapping | Not guaranteed by custom callback contract | Fix callback to throw `ToolExecutionException`. |
| Provider/model API returns auth error or timeout | No | Model/provider exception handler, retry, or API error mapping. |
| Controller/service fails before tool is called | No | Application exception handler. |
| Application invokes callback directly, bypassing manager | Not automatically | Caller handles exception directly. |

When using framework-controlled execution, the manager is called inside `ChatModel`. When using user-controlled execution, still use `ToolCallingManager` rather than invoking callbacks individually so you benefit from the built-in resolver, observability, and exception processor.

## Securing Error Messages Sent Back to the Model

When the processor returns a string, that content becomes a tool response read by the model. Treat it as data sent to an external model provider.

- Do not send stack traces, SQL, shell commands, table names, internal URLs, or connection details.
- Do not send access tokens, API keys, session IDs, cookies, or `ToolContext` contents.
- Do not send raw exception messages if they might contain input data or personal data.
- Use stable error codes such as `ORDER_NOT_FOUND`, `INVALID_ORDER_STATE`, or `SERVICE_TEMPORARILY_UNAVAILABLE`.
- Describe only the condition that needs correction, without internal system details.
- For authorization errors, do not let the model decide whether to retry under another identity.
- Cap retry attempts and use idempotency for tools with side effects.

Example of a model-appropriate message:

```json
{
  "code": "INVALID_ORDER_STATE",
  "message": "The order is not currently in a state that allows cancellation. Do not retry canceling."
}
```

This message gives the model enough information to explain the issue to the user without exposing queries, table names, or implementation details. For errors that cannot be recovered within the conversation, throw the exception so the application layer returns an appropriate response.

## Testing ToolExecutionExceptionProcessor

Test the processor independently by constructing a `ToolExecutionException` with a specific `ToolDefinition` and cause. No real model call is needed to verify error classification policies.

The snippets below assume `processor` is an instance of `ApplicationToolExceptionProcessor` injected into the test. Shared helper for creating exceptions:

```java
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;

private static ToolExecutionException toolExecutionException(Throwable cause) {
    ToolDefinition definition = ToolDefinition.builder()
            .name("orders_lookup")
            .description("Look up order")
            .inputSchema("{\"type\":\"object\"}")
            .build();
    return new ToolExecutionException(definition, cause);
}
```

### Testing Business Error Conversion to a Safe Message

```java
@Test
void mapsOrderNotFoundToSafeModelMessage() {
    ToolDefinition definition = ToolDefinition.builder()
            .name("orders_lookup")
            .description("Look up order")
            .inputSchema("{\"type\":\"object\"}")
            .build();

    var exception = new ToolExecutionException(
            definition,
            new OrderNotFoundException("ORD-1001"));

    String message = processor.process(exception);

    assertThat(message).contains("ORDER_NOT_FOUND");
    assertThat(message).doesNotContain("SELECT");
}
```

### Testing Authorization Error Propagation to Caller

```java
@Test
void rethrowsAccessDeniedInsteadOfSendingItToModel() {
    ToolDefinition definition = ToolDefinition.builder()
            .name("payments_refund")
            .description("Issue refund")
            .inputSchema("{\"type\":\"object\"}")
            .build();

    var exception = new ToolExecutionException(
            definition,
            new AccessDeniedException("Access denied"));

    assertThatThrownBy(() -> processor.process(exception))
            .isSameAs(exception);
}
```

### Testing the Default Processor

```java
@Test
void defaultProcessorCanBeConfiguredToAlwaysThrow() {
    var processor = new DefaultToolExecutionExceptionProcessor(true);
    var exception = toolExecutionException(new IllegalStateException("failure"));

    assertThatThrownBy(() -> processor.process(exception))
            .isSameAs(exception);
}
```

Recommended test cases:

1. Ordinary runtime exceptions are converted to messages when `alwaysThrow = false`.
2. Checked exceptions and `Error` are thrown per default behavior.
3. Allowlisted exceptions are unwrapped and rethrown.
4. `alwaysThrow = true` throws `ToolExecutionException`.
5. Custom processor returns only safe error codes, never raw exception messages.
6. Custom `ToolCallback` wraps errors in `ToolExecutionException` with the correct `ToolDefinition`.
7. Provider/model errors are not mistaken for tool errors.
8. When the processor throws an exception, the controller/global exception handler maps the correct HTTP status.

## Integration Testing with Tool Calling

After unit tests, use stub callbacks or mock services to test the flow through `ToolCallingManager`/`ChatClient`:

- Tool succeeds: processor is not invoked.
- Tool throws a runtime error and processor returns a string: tool response contains the normalized string and the model can continue.
- Tool throws an authorization error and processor throws an exception: request stops and caller receives the error.
- One tool in a batch fails: verify batch behavior and results of other tools for your implementation/version; do not assume already-executed side effects are rolled back.
- Custom callback throws a properly wrapped exception: processor receives the tool name and cause.
- Logs contain only safe metadata, never arguments or secrets.

When using user-controlled execution, call `ToolCallingManager.executeToolCalls(prompt, chatResponse)` in tests to confirm the processor is applied. When calling `ChatModel` or callbacks directly without going through the manager, tests must handle exceptions at the caller because the processor is not invoked automatically.

## Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Runtime exception is visible to the model | Default processor sends runtime exception messages to the model by default | Set `spring.ai.tools.throw-exception-on-error=true` or write a filtering processor. |
| Checked exception is not sent to the model | Default processor always throws checked exceptions and `Error` | Handle at caller or intentionally convert business errors into appropriate runtime exceptions. |
| Custom callback bypasses processor | Callback throws an arbitrary exception instead of `ToolExecutionException` | Wrap the error with `new ToolExecutionException(toolDefinition, cause)`. |
| Model sees SQL or internal details | Processor returns unfiltered `exception.getMessage()` | Return standardized error codes and public messages. |
| Permission error interpreted by model as retryable | Processor returns authorization errors like normal business errors | Throw to caller or use an explicit denial message; service must still enforce permissions. |
| Property does not change behavior | Application already provides a custom processor bean or manager uses a different processor | Inspect the actual bean and `ToolCallingManager` in use. |
| Custom processor does not run | Application invokes callback directly or uses a separate manager | Route execution through the configured `DefaultToolCallingManager` or handle at caller. |
| Exception is wrapped multiple times | Both callback and service wrap exceptions without preserving a clear cause | Maintain a meaningful cause chain and avoid re-wrapping `ToolExecutionException`. |

## Error Policy Design Workflow

1. Identify the error types each tool can produce: validation, not found, conflict, access denied, and infrastructure failure.
2. Decide which errors the model can use to recover and which must return to the caller.
3. Keep the default processor if the default runtime exception policy fits; otherwise, create a custom processor.
4. Use the allowlist to unwrap/rethrow critical runtime exceptions when keeping the default policy for others.
5. For custom `ToolCallback`, always throw `ToolExecutionException` with `ToolDefinition` and cause.
6. Return only normalized error messages to the model; never return raw exception messages or stack traces.
7. Verify the processor bean and manager are properly wired into the tool execution flow.
8. Test both framework-controlled and user-controlled execution paths if the application supports both.
9. Combine exception processing with timeouts, bounded retries, idempotency, authorization, and auditing.

`ToolExecutionException` provides context about the failed tool; `ToolExecutionExceptionProcessor` decides whether that error is returned to the model or propagated to the application. With accurate classification and normalized messages, the model can recover from suitable business errors while the application retains control over security errors, system errors, and operations with side effects.

## References

- [Spring AI 1.0.9 Reference — Tool Calling / Exception Handling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.x API — ToolExecutionException](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/execution/ToolExecutionException.html)
- [Spring AI 1.0.x API — ToolExecutionExceptionProcessor](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html)
- [Spring AI 1.0.x API — DefaultToolExecutionExceptionProcessor](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.html)
- [Spring AI 1.0.x API — DefaultToolExecutionExceptionProcessor.Builder](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.Builder.html)
- [Spring AI 1.0.x API — DefaultToolCallingManager.Builder](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.Builder.html)
