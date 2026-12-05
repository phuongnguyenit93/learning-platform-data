# Verifying Behavior with Checked Exceptions, Runtime Exceptions, and Errors

When a tool fails, Spring AI does not treat every throwable the same way. `DefaultToolExecutionExceptionProcessor` defaults to converting messages from causes that are instances of `RuntimeException` into tool results so the model can respond or try another step. Checked exceptions and `Error` are propagated to the caller. This rule separates business errors that can be explained in conversation from technical or severe errors that the application must handle.

In the `SPRING_AI_TOOL_CALLING` module, callbacks remain where the application executes business services. Returning an error to the model does not mean the model is permitted to alter permissions, bypass validation, or repeat a write operation. The application must choose exception types deliberately, preserve the underlying cause for investigation, and only place sanitized messages into the conversation.

## 1. The Three Throwable Categories in Java

Java divides errors and exceptions into three common categories:

| Category | Characteristics | Examples | Typical handling approach |
|---|---|---|---|
| Checked exception | Compiler requires catching or declaring `throws` | `IOException`, `SQLException` | Propagate to caller or intentionally map to a safe runtime error |
| `RuntimeException` | Not required to be declared/caught; usually represents business, input, or state errors | `IllegalArgumentException`, `IllegalStateException`, `AccessDeniedException` | Can return a safe message to the model under the default processor |
| `Error` | Severe JVM or runtime environment failure; the application usually cannot recover in place | `OutOfMemoryError`, `StackOverflowError`, `LinkageError` | Let propagate; do not turn into a business error for the model |

`ToolExecutionException` is a Spring AI `RuntimeException` used as a wrapper at the tool execution boundary. Therefore, you must distinguish the wrapper's type from the type of the inner `cause`. The default processor inspects the cause held by the wrapper to decide whether to return a string or throw an exception.

## 2. Where Exceptions Are Processed in Tool Calling

When a callback fails during execution, Spring AI can wrap the failure in `ToolExecutionException`, retaining the tool's `ToolDefinition` and the original throwable as the cause. `DefaultToolCallingManager` passes that wrapper to `ToolExecutionExceptionProcessor`.

```mermaid
flowchart TD
    A[ToolCallback.call] --> B{Callback executes}
    B -->|Succeeds| C[Result converter]
    C --> D[Tool response String]
    B -->|Throws ToolExecutionException| E[ToolExecutionExceptionProcessor]
    B -->|Throws other exception or Error directly| F[Propagates outside processor branch]
    E --> G{Which category is the cause?}
    G -->|RuntimeException| H{alwaysThrow / allowlist?}
    H -->|No| I[Return message as tool response]
    H -->|Yes| J[Throw exception to caller]
    G -->|Checked exception| J
    G -->|Error| J
    I --> K[Model receives tool result]
    J --> L[Application error handling]
```

`ToolExecutionExceptionProcessor` only processes `ToolExecutionException` thrown by a tool callback. In the default implementation, `DefaultToolCallingManager` catches this exact wrapper type around `ToolCallback.call(...)`. A custom callback throwing `IllegalStateException` or `Error` directly without wrapping may bypass the processor branch. Because `ToolCallback.call(...)` does not declare checked exceptions, checked causes must be carried inside `ToolExecutionException` if you want the processor to classify them. When implementing `ToolCallback` yourself, adhere to the contract: wrap execution failures in `ToolExecutionException` when you want Spring AI to apply tool error policies.

## 3. Default Behavior of DefaultToolExecutionExceptionProcessor

When using the Spring Boot Starter, Spring AI auto-configures `DefaultToolExecutionExceptionProcessor`. With the default `alwaysThrow=false` configuration, behavior is as follows:

| Cause inside `ToolExecutionException` | Default behavior | Does model receive error? |
|---|---|---|
| `RuntimeException` | Extracts exception message and returns it as a tool result | Yes |
| Checked exception | Throws `ToolExecutionException` to caller, preserving cause | No |
| `Error` | Throws `ToolExecutionException` to caller, preserving cause | No |
| Runtime exception in `rethrowExceptions` allowlist | Unwraps and rethrows that runtime exception | No |
| Any error category when `alwaysThrow=true` | Throws exception instead of returning a message | No |

Two key points:

- `alwaysThrow=false` does not mean every error is sent to the model. Checked exceptions and `Error` still propagate under the default rule.
- `alwaysThrow=true` extends propagation to runtime exceptions as well, including business errors that could otherwise be sent to the model.

Property controlling `alwaysThrow` behavior:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: false
```

The default value is `false`. Change it to `true` if the application wants to receive tool execution exceptions at the caller layer and decide the HTTP response, retry, or next workflow step itself.

You can configure the processor in Java:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

When declaring a custom bean, that bean replaces the default processor provided by auto-configuration. Ensure this configuration is used consistently everywhere `ToolCallingManager` is created.

## 4. Runtime Exceptions: When to Return Errors to the Model?

Runtime exceptions fit errors that the model can explain or help the user fix, for example:

- An order ID has an invalid format.
- A resource does not exist within the accessible scope.
- Business state forbids the action.
- A required parameter is missing or invalid.

Example `@Tool` method converting a business error into a runtime exception with a safe message:

```java
public final class OrderNotFoundException extends RuntimeException {

    public OrderNotFoundException(String message, Throwable cause) {
        super(message, cause);
    }
}

@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up order status by order ID.")
    public OrderStatusView getOrderStatus(String orderId) {
        try {
            return orderQueryService.findStatus(orderId);
        }
        catch (OrderNotFoundDomainException ex) {
            throw new OrderNotFoundException(
                    "Order not found within the accessible scope.", ex);
        }
    }
}
```

With this runtime exception, the default processor can return the sanitized message to the model. The model can inform the user that the order was not found or ask them to check the ID.

Do not mechanically throw `new RuntimeException(ex.getMessage())` for every error. Messages from drivers, databases, or libraries can contain SQL, hostnames, paths, internal IDs, or sensitive data. Map known errors to public messages; unexpected errors should use a generic message and be logged on the server.

## 5. Checked Exceptions: Propagate to the Caller by Default

Checked exceptions usually represent technical failures where the application must decide how to recover, such as file read errors, I/O failures, or APIs declaring checked exceptions. The default processor does not convert these errors into tool results for the model.

Example service declaring `IOException`:

```java
@Tool(description = "Read document content by document ID.")
public DocumentSummary readDocument(String documentId) throws IOException {
    return documentService.readSummary(documentId);
}
```

If a checked error is kept as the cause of `ToolExecutionException`, the default processor throws the wrapper to the caller. Depending on the callback type and reflection/proxy mechanics, the caller may see the wrapper or another higher-level wrapper exception; when investigating, inspect the cause chain rather than assuming the top-level exception is always `IOException`.

The caller can handle it at the application boundary:

```java
try {
    return chatClient.prompt()
            .user("Summarize document DOC-2048")
            .tools(documentTools)
            .call()
            .content();
}
catch (ToolExecutionException ex) {
    Throwable cause = ex.getCause();
    log.error("Tool '{}' failed", ex.getToolDefinition().name(), ex);
    throw new DocumentToolUnavailableException(
            "Unable to read the document right now.", cause);
}
```

This example assumes the exception surfaces as `ToolExecutionException`; if the callback/proxy in use introduces another wrapper, catch the appropriate exception type at the application boundary and inspect the cause chain. Never expose raw checked exception messages or stack traces in HTTP responses or tool responses.

If you want the model to receive an explainable checked error, convert it into a business runtime exception with a safe message right inside the tool method or service adapter. Only do this as a deliberate business decision. For infrastructure failures requiring caller retries, circuit breakers, or HTTP 5xx responses, keeping the checked exception propagating is the right choice.

## 6. Error: Do Not Turn JVM Errors into Tool Messages

`Error` differs from ordinary exceptions. Examples include:

- `OutOfMemoryError`: the JVM is out of memory.
- `StackOverflowError`: the call stack overflowed.
- `LinkageError`: class or dependency linkage failure.
- `ExceptionInInitializerError`: failure during class initialization.

Never catch `Error` and convert it into a `RuntimeException` to keep the conversation going. Some errors leave process state or the classloader untrustworthy. Let `Error` propagate and rely on proper monitoring/restart mechanisms.

Example of what not to do:

```java
try {
    return criticalService.execute();
}
catch (Throwable ex) {
    // Do not do this: hides Error and turns severe failures into tool messages.
    throw new RuntimeException("Tool failed", ex);
}
```

If a custom callback must wrap business exceptions, catch only expected exception types. Never catch `Throwable` or `Error` to handle as routine errors.

## 7. ToolExecutionException Is a Wrapper, Not a Business Error Type

`ToolExecutionException` extends `RuntimeException` and has a constructor taking `ToolDefinition` and `Throwable cause`:

```java
throw new ToolExecutionException(toolDefinition, cause);
```

The wrapper provides:

- `getToolDefinition()`: name and definition of the failed tool.
- `getCause()`: the underlying exception or `Error` cause.
- `getMessage()`: typically derived from the cause in the constructor.

Do not classify all errors simply via `exception instanceof RuntimeException`, because `ToolExecutionException` is always a runtime wrapper. Processors must inspect `exception.getCause()` to distinguish runtime exceptions, checked exceptions, and `Error`. When writing a custom processor, preserve the cause and avoid losing the original exception type.

Example helper creating the wrapper for a custom callback:

```java
private ToolExecutionException toolFailure(Throwable cause) {
    return new ToolExecutionException(toolDefinition, cause);
}
```

## 8. Custom ToolCallback Must Wrap Errors Per Contract

`DefaultToolCallingManager` calls `ToolCallback.call(...)` and catches `ToolExecutionException` to pass to the processor. If implementing `ToolCallback` yourself, wrap expected failures in `ToolExecutionException`.

```java
public final class InventoryTool implements ToolCallback {

    private final ToolDefinition toolDefinition;
    private final InventoryService inventoryService;

    public InventoryTool(
            ToolDefinition toolDefinition,
            InventoryService inventoryService) {
        this.toolDefinition = toolDefinition;
        this.inventoryService = inventoryService;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return toolDefinition;
    }

    @Override
    public String call(String toolInput) {
        try {
            InventoryRequest request = parse(toolInput);
            InventoryView result = inventoryService.find(request.sku());
            return toJson(result);
        }
        catch (InvalidInventoryRequestException ex) {
            throw new ToolExecutionException(
                    toolDefinition,
                    new IllegalArgumentException(
                            "Invalid product SKU.", ex));
        }
        catch (IOException ex) {
            throw new ToolExecutionException(toolDefinition, ex);
        }
        // Do not catch Error. Do not catch Throwable.
    }
}
```

In this example:

- `IllegalArgumentException` is a runtime cause, so the default processor can return the safe message to the model.
- `IOException` is a checked cause, so the default processor propagates `ToolExecutionException` to the caller.
- `Error` is not caught by the callback and is allowed to propagate.

If a custom callback fails to wrap an error in `ToolExecutionException`, the processor is not invoked for that error. Test both the custom callback's execution path and errors occurring before `call()` starts, such as tool name resolution failures or parsing errors in another adapter.

## 9. Allowlist Rules: Which Runtime Exceptions Must Be Thrown to the Caller?

Not every runtime exception should be sent to the model. For instance, `AccessDeniedException`, optimistic locking failures, or an error requiring workflow termination may need to propagate for the application layer to handle.

`DefaultToolExecutionExceptionProcessor.Builder.rethrowExceptions(...)` accepts an allowlist of `RuntimeException` classes to unwrap and rethrow:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return DefaultToolExecutionExceptionProcessor.builder()
            .alwaysThrow(false)
            .rethrowExceptions(List.of(
                    AccessDeniedException.class,
                    OptimisticLockingFailureException.class))
            .build();
}
```

The allowlist matches the exception type held directly as the cause inside `ToolExecutionException`. If a callback wraps `AccessDeniedException` inside a custom `ToolFailure`, the processor sees `ToolFailure` as the direct cause; allowlisting `AccessDeniedException.class` will not automatically search arbitrarily deep in the cause chain. In that case, design the wrapper or custom processor explicitly to enforce the policy.

`rethrowExceptions` is only for runtime exceptions. Checked exceptions and `Error` already propagate by default. Do not use the allowlist to try treating `Error` as a recoverable error.

## 10. Choosing Between alwaysThrow and Returning Errors to the Model

You can configure this per environment:

```yaml
# Example: allow sanitized runtime errors to return to the model.
spring:
  ai:
    tools:
      throw-exception-on-error: false
```

```yaml
# Example: all ToolExecutionException instances, including runtime, go to the caller.
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

| Policy | When to use |
|---|---|
| `alwaysThrow=false` with no allowlist | Runtime errors can be explained in conversation; checked/`Error` still propagate |
| `alwaysThrow=false` with allowlist | Specific runtime exceptions must halt the workflow; remaining runtime errors return to the model |
| `alwaysThrow=true` | The application wants to handle all tool execution failures at the caller, preventing the model from continuing after errors |
| Custom `ToolExecutionExceptionProcessor` | Need per-error-code mapping to safe messages or custom propagation policies |

Example custom processor for a dedicated error contract:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor(ObjectMapper objectMapper) {
    return exception -> {
        Throwable cause = exception.getCause();

        if (cause instanceof ToolBusinessException businessException) {
            try {
                return objectMapper.writeValueAsString(new ToolError(
                        false,
                        businessException.getCode(),
                        businessException.getSafeMessage(),
                        businessException.isRetryable()));
            }
            catch (JsonProcessingException serializationFailure) {
                throw new IllegalStateException(
                        "Unable to create tool error response.", serializationFailure);
            }
        }

        // Checked exceptions, Error, and unrecognized errors: propagate to caller.
        throw exception;
    };
}

public final class ToolBusinessException extends RuntimeException {

    private final String code;
    private final boolean retryable;

    public ToolBusinessException(
            String code, String safeMessage, boolean retryable, Throwable cause) {
        super(safeMessage, cause);
        this.code = code;
        this.retryable = retryable;
    }

    public String getCode() {
        return code;
    }

    public String getSafeMessage() {
        return getMessage();
    }

    public boolean isRetryable() {
        return retryable;
    }
}

public record ToolError(boolean ok, String code, String message, boolean retryable) {}
```

The custom processor converts only controlled `ToolBusinessException` instances into JSON. All other causes propagate. Never return `cause.getMessage()` directly if it could contain internal details.

## 11. Distinguishing Execution Errors from Pre-/Post-Callback Errors

`ToolExecutionExceptionProcessor` is not a catch-all handler for every `ChatClient` request failure. It is invoked on the `ToolCallback.call(...)` branch when the callback throws `ToolExecutionException`.

| Failure point | Example | Handled by tool processor? |
|---|---|---|
| Model/provider request | Model call timeout, provider auth failure | No; handled at model/client/application layer |
| Tool resolution | Callback not found, invalid tool name | No; handled at resolver/manager/application layer |
| Argument parsing | Invalid JSON or deserialization failure | Depends on callback; goes through processor only if callback wraps it in `ToolExecutionException` |
| Business method | Service throws exception | Yes if callback surfaces the failure as `ToolExecutionException` |
| Custom callback | `call()` throws `IllegalStateException` directly | Not via default catch branch; must wrap per contract |
| Result serialization | Converter/Jackson fails | Depends on callback and where exception is raised; do not assume every serialization error goes through processor |
| Application response | Controller does not map exception | No; handled at web/API boundary |

This avoids misdiagnosing why `spring.ai.tools.throw-exception-on-error` is configured yet an error bypasses the processor. First determine where the exception originates and whether it is wrapped properly.

## 12. Protecting Error Messages Returned to the Model

With runtime causes, the default processor sends the exception message to the model. This is convenient for explainable business errors, but can leak data if messages originate from technical exceptions.

Do not put the following information into exception messages:

- SQL, queries, table names, or database structure.
- Internal URLs, hostnames, IP addresses, or infrastructure details.
- Tokens, API keys, passwords, or credentials.
- Stack traces, filesystem paths, or internal class names.
- Personal data or another tenant's data.

Create runtime exceptions with safe messages:

```java
throw new ToolBusinessException(
        "DEPENDENCY_UNAVAILABLE",
        "Inventory service is temporarily unavailable.",
        true,
        originalException);
```

Keep `originalException` as the cause for server-side logging and tracing. The tool response contains only the curated message. For unexpected errors, use a generic code like `INTERNAL_ERROR` and let the caller/observability record the original cause.

## 13. Retries and Error Handling Must Depend on Operation Type

Sending a runtime error back to the model does not automatically retry the tool. The model may choose to call it again, which is a separate conversational decision and can repeat side effects.

| Error type | Should retry? | Notes |
|---|---|---|
| Invalid input | No | Ask the model to clarify or fix parameters |
| Insufficient permissions | No | Do not let the model try another identity or tenant |
| Invalid business state | Usually no | Must wait for state change or user reconfirmation |
| Timeout on read | Possible | Bounded retries, backoff, and overall deadline |
| Timeout on write | Only if idempotent | Before retrying, verify whether the operation already completed |
| Checked exception from infrastructure | Caller decides | Use retry/circuit breaker at service layer if appropriate |
| `Error` | Do not retry in same request | Let error propagate and monitor process health |

For write operations, use server-generated idempotency keys, proper transactions, and audit events. Never convert checked exceptions into runtime exceptions just to trigger unrestricted model retries.

## 14. Testing the Three Exception Categories

Unit-testing the processor in isolation verifies classification rules without calling a real model.

Example testing that a runtime exception is converted into a message:

```java
@Test
void returnsRuntimeCauseMessageByDefault() {
    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(false);
    ToolExecutionException exception = new ToolExecutionException(
            toolDefinition,
            new IllegalArgumentException("Invalid order ID."));

    String message = processor.process(exception);

    assertThat(message).isEqualTo("Invalid order ID.");
}
```

Example testing that a checked exception propagates:

```java
@Test
void propagatesCheckedCause() {
    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(false);
    ToolExecutionException exception = new ToolExecutionException(
            toolDefinition,
            new IOException("storage unavailable"));

    assertThatThrownBy(() -> processor.process(exception))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(IOException.class);
}
```

Example testing that an `Error` is not turned into a tool message:

```java
@Test
void propagatesErrorCause() {
    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(false);
    ToolExecutionException exception = new ToolExecutionException(
            toolDefinition,
            new AssertionError("fatal JVM condition"));

    assertThatThrownBy(() -> processor.process(exception))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(AssertionError.class);
}
```

Example testing `alwaysThrow=true` with a runtime exception:

```java
@Test
void alwaysThrowPropagatesRuntimeCause() {
    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(true);
    ToolExecutionException exception = new ToolExecutionException(
            toolDefinition,
            new IllegalStateException("business state conflict"));

    assertThatThrownBy(() -> processor.process(exception))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(IllegalStateException.class);
}
```

Beyond unit tests, add integration tests with `ToolCallingManager` to verify:

1. Callback throws `ToolExecutionException` with a runtime cause: tool response contains the error message.
2. Callback throws wrapper with a checked cause: manager propagates the error to the caller.
3. Callback throws wrapper with an `Error` cause: manager does not fabricate a successful-looking tool response.
4. Custom callback throws a raw exception: confirm the error does not automatically go through the processor and adjust the callback to match the contract.
5. Allowlisted runtime exception: cause is unwrapped and propagated.
6. `throw-exception-on-error=true` property: runtime exceptions also propagate.
7. Messages sent to the model contain no stack traces, SQL, tokens, or sensitive data.

Do not intentionally trigger `OutOfMemoryError` or exhaust JVM memory in routine test suites. You can verify policy with an `AssertionError` or a lightweight simulated `Error`, leaving process behavior evaluation to dedicated stress/chaos tests.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `alwaysThrow=false` sends all exceptions to the model | Checked exceptions and `Error` still propagate | Understand the processor's cause-type rules |
| Classifying by `ToolExecutionException` type | The wrapper is always a `RuntimeException`, causing confusion | Inspect `getCause()` |
| Custom callback throws raw exceptions | Manager does not invoke the tool exception processor | Wrap execution failures in `ToolExecutionException` |
| Catching `Throwable` and converting to `RuntimeException` | Masks severe JVM errors | Catch only expected exceptions; let `Error` propagate |
| Turning every `IOException` into runtime for the model | Leaks infrastructure details or lets model handle unrecoverable errors | Map checked errors only when there is a safe business message and clear intent |
| Assuming allowlist handles checked exceptions | Allowlist accepts only `RuntimeException` types | Keep checked exceptions on the propagation path |
| Allowlist misses direct cause | Runtime exception is not unwrapped as expected | Inspect wrappers and cause chains |
| Returning verbatim `cause.getMessage()` | May leak SQL, hosts, or secrets | Use safe messages and log the cause server-side |
| Retrying every error suggested by the model | Can duplicate write operations | Enforce idempotency and retry policies in the service |

## 16. Exception Design Checklist for Tools

- Identified which errors are business errors explainable to the user.
- Runtime exceptions returned to the model carry safe messages with no internal details.
- Checked exceptions stay on the caller path when retries, circuit breakers, or appropriate HTTP responses are needed.
- `Error` is never caught and converted into a business error.
- Custom `ToolCallback` wraps execution failures in `ToolExecutionException`.
- Processor is explicitly configured via `alwaysThrow`, allowlist, or custom policy.
- Allowlist matches the direct cause the processor actually receives.
- Caller inspects the cause chain and logs full details on the server.
- Unit tests cover runtime, checked, `Error`, allowlist, and `alwaysThrow`.
- Integration tests verify `ToolCallingManager` handles only `ToolExecutionException` per contract.
- Write tools enforce idempotency and bounded retries.
- Tool responses do not expose stack traces, SQL, credentials, or out-of-scope data.

## 17. References

- [Spring AI 2.1 — Tool Calling, Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html): default behavior for `RuntimeException`, checked exceptions, and `Error`; `spring.ai.tools.throw-exception-on-error` property.
- [DefaultToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.html): `alwaysThrow` constructor and `process(...)` method.
- [DefaultToolExecutionExceptionProcessor.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.Builder.html): `alwaysThrow(...)` and `rethrowExceptions(...)` allowlist.
- [ToolExecutionException API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionException.html): runtime wrapper containing `ToolDefinition` and `Throwable cause`.
- [ToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html): contract for returning an error message or throwing to the caller.

Classify errors by their actual cause, not by the `ToolExecutionException` wrapper. Suitable runtime exceptions can become messages for the model; checked exceptions and `Error` propagate by default for the application to handle. When custom callbacks honor the wrapper contract, the processor is configured explicitly, and messages are sanitized, tool calling can recover from business errors while keeping infrastructure and JVM errors in the responsible layers.
