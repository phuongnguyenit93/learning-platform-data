# Choosing Controlled Error Return to the Model or Throwing to the Application

When a tool fails, the application must decide who handles the error next: the language model or the application itself. If the error can be resolved by fixing arguments or choosing another business step, the application can send a safe error message back to the model so it can continue. If the error involves authentication, authorization, infrastructure, or an unsafe state, the application should catch the exception and halt the tool calling loop to handle it under its own policy.

Spring AI provides `ToolExecutionExceptionProcessor` to enforce this decision. The processor receives a `ToolExecutionException` and chooses one of two outcomes: return an error string for Spring AI to include in the tool result sent back to the model, or throw an exception up to the caller. Choosing the right direction gives the model a chance to recover when appropriate, while keeping security and system errors within the application's control.

## Exception Handling Flow in Tool Calling

When a `@Tool` method or `ToolCallback` fails, Spring AI wraps the failure in a `ToolExecutionException`. `DefaultToolCallingManager` forwards the exception to `ToolExecutionExceptionProcessor`. If the processor returns a string, that string becomes the error content of the tool response and is appended to the conversation history. The model receives this tool result and can explain it, correct its invocation, or request another tool. If the processor throws an exception, tool calling stops and the error propagates to the `ChatClient` caller or orchestrator for the application to handle.

```mermaid
flowchart TD
    A[ToolCallback or @Tool method] --> B[Execute business logic]
    B --> C{Exception thrown?}
    C -->|No| D[Convert result to tool result]
    C -->|Yes| E[ToolExecutionException]
    E --> F[ToolExecutionExceptionProcessor]
    F --> G{Error allowed back to model?}
    G -->|Yes| H[Return safe String message]
    H --> I[ToolResponseMessage containing error]
    I --> J[Model reads error and decides next step]
    G -->|No| K[Throw exception to caller]
    K --> L[Controller / workflow / exception handler]
    L --> M[Log, HTTP mapping, controlled retry, or halt request]
    D --> N[Continue conversation loop]
    J --> N
```

The key point is that an error sent back to the model is still the result of a tool call in the conversation protocol. The model does not receive a Java exception or stack trace directly; it receives the string returned by the processor. Conversely, when the processor throws an error, the model has no chance to self-correct that error in the current turn because the application has stopped execution.

## What Is the Contract of `ToolExecutionExceptionProcessor`?

In Spring AI 2.1.0, `ToolExecutionExceptionProcessor` is a functional interface:

```java
@FunctionalInterface
public interface ToolExecutionExceptionProcessor {
    String process(ToolExecutionException exception);
}
```

The `process(...)` method has two ways to complete:

- Return a `String`: Spring AI uses this string as the error message sent back to the model as a tool result.
- Throw an exception: the error is propagated to the caller for the controller, workflow, or integration layer to handle.

The processor should not re-invoke the tool, retry the service, or make authorization decisions. It only classifies the error that occurred and selects the next handling boundary. Retries belong in the service/client layer with explicit policies; authorization belongs in the security/business layer.

## Default Behavior in Spring AI 2.1.0

Spring Boot Starter auto-configures `DefaultToolExecutionExceptionProcessor`. When throw-all mode is not enabled, the default behavior is:

| Wrapped error type | Default behavior | Consequence |
|---|---|---|
| `RuntimeException` | Sends the exception message back to the model | The model can read the error and continue the tool calling loop |
| Checked exception | Rethrown to the caller | The application receives the error and handles it at its own layer |
| `Error` | Rethrown to the caller | Severe JVM/application errors are never sent to the model |
| Spring Security OAuth2 `ClientAuthorizationException` | Auto-configured processor rethrows for the OAuth2 flow to handle | Custom processors must preserve this behavior if the app uses OAuth2 |

Note that `RuntimeException` covers a wide range of failures: validation errors, business errors, database errors, network errors, programming bugs, and configuration errors. Therefore, sending every `RuntimeException` message to the model by default can leak internal details if an exception message contains SQL, internal URLs, table names, user data, or authentication details. In applications with sensitive data, prefer a custom processor using an allowlist of errors permitted to reach the model.

Default configuration property:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: false
```

Set to `true` so `DefaultToolExecutionExceptionProcessor` throws all tool errors to the caller:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

Or declare a bean:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

`alwaysThrow = true` fits when the application wants full responsibility for every tool error. In that mode, the model receives no tool error messages for self-recovery. This is a clear choice for systems where errors must pass through centralized exception handling, auditing, or dedicated retry workflows.

## Choosing Which Errors to Return to the Model

Only return an error to the model when the message is safe and the model can take a valid next step. A practical rule is to allow only business errors explicitly designed for the model to read:

| Scenario | Recommended handling | Why |
|---|---|---|
| Missing parameter or invalid input format | Send error code and safe correction guidance to the model | The model can ask the user or regenerate schema-compliant arguments |
| Resource not found by ID | Usually return a `NOT_FOUND` result; if using an exception, send only a normalized message | The model can report not found or ask for the ID again |
| Business state disallows the operation | Return a `REJECTED` business result or normalized domain error | The model can explain the rule and propose another valid step |
| Version conflict resolvable by re-reading | Send a clearly coded error if retry/re-read is bounded | The model can invoke a read tool for fresh state before retrying |
| User lacks permission | Throw to caller | Do not let the model try another resource or bypass permissions |
| OAuth2 token expired / authorization failed | Throw to caller | Authentication/refresh flow must be handled by the application |
| Database, network, or downstream service failing | Usually throw to caller | The model cannot fix infrastructure outages and retries can add load |
| Timeout on a write operation with unknown commit status | Throw to caller and verify state/idempotency | The model must not repeat an operation whose outcome is uncertain |
| Unexpected programming, configuration, or serialization bug | Throw to caller | Requires investigation and code fix; internal messages are not instructions for the model |

A negative business outcome is not necessarily an exception. For example, a missing customer or an already-shipped order can be a valid query/business rule result. If the caller and model need to distinguish clearly, a DTO with `status`, `code`, and `message` is often better than using exceptions for every case.

## Messages Returned to the Model Must Be Controlled

When deciding to return an error to the model, send minimal data:

- A stable error code, such as `INVALID_ORDER_ID`, `CUSTOMER_NOT_FOUND`, or `ORDER_STATE_CONFLICT`.
- A short explanation the model can use to choose the next step.
- The field name requiring correction if the error involves input.
- The next valid action if applicable, such as asking the user for an order ID or looking up fresh status.

Do not send:

- Stack traces, internal class names, or package structure details.
- SQL, table names, database statements, internal URLs, hostnames, IPs, or file paths.
- Access tokens, refresh tokens, API keys, cookies, passwords, or OAuth2 details.
- Full request bodies, personal data, or records belonging to other users.
- Verbatim messages from libraries, drivers, or third-party services unless sanitized.

Do not embed user-controlled input into messages without length limits and sanitization. An exception message could contain prompt injection strings or text that misleads the model about its task. Use application-defined error codes and messages instead of concatenating raw input into the returned string.

## Creating a Model-Specific Recoverable Exception

A clean approach is to define a dedicated exception type for errors the model is permitted to read. The exception carries only a code and a normalized message:

```java
public final class ModelRecoverableToolException extends RuntimeException {

    private final String code;
    private final String safeMessage;

    public ModelRecoverableToolException(String code, String safeMessage) {
        super(code);
        this.code = code;
        this.safeMessage = safeMessage;
    }

    public String code() {
        return code;
    }

    public String safeMessage() {
        return safeMessage;
    }
}
```

Example tool validating an order ID:

```java
@Tool(description = "Look up order by order ID")
public OrderSummary lookupOrder(String orderId) {
    if (orderId == null || !ORDER_ID_PATTERN.matcher(orderId).matches()) {
        throw new ModelRecoverableToolException(
                "INVALID_ORDER_ID",
                "Invalid order ID format. Please ask the user for a valid order ID.");
    }

    return orderService.findVisibleOrder(orderId)
            .orElseThrow(() -> new ModelRecoverableToolException(
                    "ORDER_NOT_FOUND",
                    "No order found with the provided ID."));
}
```

In this example, `ORDER_ID_PATTERN` and `orderService` belong to the application. For not-found cases, the application can also return an `OrderLookupResult(status = NOT_FOUND, ...)` DTO instead of throwing an exception. Pick a consistent contract per tool; do not mix normal results and exceptions for the same state without reason.

## Writing an Allowlist-Based Processor

A custom processor sends only `ModelRecoverableToolException` back to the model. Authorization and unclassified errors are thrown to the caller:

```java
@Configuration(proxyBeanMethods = false)
public class ToolExceptionConfiguration {

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor(
            ObjectMapper objectMapper) {

        return exception -> {
            Throwable cause = exception.getCause();

            if (cause instanceof ClientAuthorizationException authorizationException) {
                throw authorizationException;
            }

            if (cause instanceof AccessDeniedException accessDeniedException) {
                throw accessDeniedException;
            }

            if (cause instanceof ModelRecoverableToolException modelException) {
                try {
                    return objectMapper.writeValueAsString(Map.of(
                            "error", Map.of(
                                    "code", modelException.code(),
                                    "message", modelException.safeMessage())));
                }
                catch (JsonProcessingException serializationFailure) {
                    throw new IllegalStateException(
                            "Unable to create safe tool error message.",
                            serializationFailure);
                }
            }

            // Non-allowlisted errors must be handled at the application layer.
            throw exception;
        };
    }
}
```

Key imports:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.client.ClientAuthorizationException;

import java.util.Map;
```

The example assumes `ToolExecutionException.getCause()` is directly the domain exception thrown by the callback. If the application has multiple wrapper layers, write a helper to search the cause chain against allowed classes; never automatically return the root cause's message without verifying that the exception type is safe. With OAuth2, preserve rethrowing `ClientAuthorizationException` so Spring Security's authorization mechanism can react.

This is an allowlist policy: only one error category is permitted to reach the model. Every other error — even an unexpected `IllegalArgumentException` or `IllegalStateException` — stops at the application layer. This policy avoids relying on whether an arbitrary runtime exception happens to have a safe message.

## When to Use the Default Processor with a Rethrow Allowlist?

If the application accepts sending most `RuntimeException` messages back to the model but wants certain runtime types always thrown to the caller, you can configure `DefaultToolExecutionExceptionProcessor` using its builder:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return DefaultToolExecutionExceptionProcessor.builder()
            .alwaysThrow(false)
            .rethrowExceptions(List.of(
                    AccessDeniedException.class,
                    ClientAuthorizationException.class))
            .build();
}
```

`rethrowExceptions(...)` accepts an allowlist of `RuntimeException` classes to unwrap from `ToolExecutionException` and rethrow. This is useful when keeping default behavior and adding a few exceptions. It is not equivalent to an allowlist of errors sent to the model: other `RuntimeException` types can still send their messages to the model. If the requirement is to allow only specific error types to reach the model, use a custom processor as shown earlier.

## Custom ToolCallback Implementations Must Throw the Right Exception

When implementing `ToolCallback` yourself, throw `ToolExecutionException` from `call(...)` when execution logic fails. This is the error type `ToolExecutionExceptionProcessor` expects:

```java
public final class RemoteInventoryTool implements ToolCallback {

    private final ToolDefinition definition;
    private final RemoteInventoryClient client;

    @Override
    public ToolDefinition getToolDefinition() {
        return definition;
    }

    @Override
    public String call(String toolInput) {
        try {
            InventoryResult result = client.lookup(toolInput);
            return objectMapper.writeValueAsString(result);
        }
        catch (RemoteInventoryValidationException ex) {
            throw new ToolExecutionException(definition,
                    new ModelRecoverableToolException(
                            "INVALID_INVENTORY_QUERY",
                            "Invalid inventory query criteria. Please check the warehouse ID."));
        }
        catch (Exception ex) {
            // Do not pass remote service messages directly back to the model.
            throw new ToolExecutionException(definition,
                    new IllegalStateException("Inventory lookup service could not complete the request.", ex));
        }
    }
}
```

This is an illustrative skeleton; a complete implementation must declare fields, constructors, and dependencies such as `objectMapper` per your application. In Spring AI 2.1.0, `getToolMetadata()` and `call(String, ToolContext)` have default implementations; a minimal callback must provide `getToolDefinition()` and `call(String)`. For method-based tools (`@Tool`), Spring AI automatically wraps method exceptions in `ToolExecutionException`; for hand-written callbacks, the application must proactively wrap execution errors.

Do not catch `Throwable` and continue as if every error were recoverable. `Error` can represent a severe JVM condition. Let critical errors propagate to the caller and be handled by the runtime.

## Impact of the Choice on ChatClient and Application APIs

When the processor returns an error to the model, the `ToolCallingAdvisor` loop continues with a tool response containing the error. The model can invoke another tool or reply to the user. The final output may be an explanation, a clarifying question, or a follow-up action. The application must still cap loop iterations and tool call counts; do not let the model retry indefinitely.

When the processor throws an exception, the tool calling loop stops at the failing execution. The exception exits `ChatClient.call()`/the orchestration flow and is handled by the caller. A controller can map it to an appropriate HTTP status, or a workflow can mark the task failed or retry according to policy. The model is not invoked again to handle that exception.

| Decision | Tool loop outcome | What the application must do |
|---|---|---|
| Return error to model | Tool response contains error string; model can continue | Cap retries/loops, provide only safe messages, track recovery attempts |
| Throw exception to caller | Tool loop stops and `ChatClient` call fails | Map errors, log with correlation ID, retry or report failure per business rules |

Example controller handling exceptions thrown to the caller:

```java
@RestControllerAdvice
public class ToolApiExceptionHandler {

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ApiError> handleAccessDenied(AccessDeniedException ex) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN)
                .body(new ApiError("FORBIDDEN", "You do not have permission to perform this action."));
    }

    @ExceptionHandler(ToolExecutionException.class)
    ResponseEntity<ApiError> handleToolFailure(ToolExecutionException ex) {
        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(new ApiError("TOOL_EXECUTION_FAILED", "The request processing service is currently unavailable."));
    }
}
```

`ApiError` is an application DTO. In real applications, distinguish infrastructure errors from business errors to choose appropriate HTTP statuses; do not map every `ToolExecutionException` to `502` when the underlying cause carries a different meaning. Never return `ex.getMessage()` or a stack trace in the HTTP response.

## Do Not Let the Model Retry Write Operations Indefinitely

When an error is sent back to the model, the model may decide to call the same tool again. This makes sense for invalid parameters, but is dangerous when the operation has side effects and the previous outcome is unclear.

For example, a payment creation tool times out after the bank has already accepted the instruction. If the application returns a "timeout" message to the model and the model calls `createPayment` again, the system may create a duplicate transaction. For write operations:

1. Generate an idempotency key at the application or business service layer.
2. Persist the status and result of the first execution alongside the key.
3. Upon receiving a retry with the same key, return the stored result instead of executing the side effect again.
4. If it is uncertain whether the transaction committed, return `UNKNOWN`/`PENDING` per contract and check status before issuing a new command.
5. Only send the error back to the model if there is a safe, bounded next step.

Do not use request IDs or tool call IDs as idempotency keys if they lack uniqueness semantics for the business operation. Tool call IDs can change when the model regenerates a call; an idempotency key must remain stable across retries of the same command.

## Handling Authorization and OAuth2 Errors

Authorization errors should not be sent to the model as fixable parameter errors. If the model receives an "unauthorized" message, it might try a different tool, swap resource IDs, or request a different data scope. Permission decisions must remain at the application layer:

- `AccessDeniedException`: throw to caller and map to an appropriate denial response.
- `ClientAuthorizationException`: preserve rethrow behavior so the OAuth2 client/authorization flow handles it.
- User authentication errors: handle in security filters/controllers before entering the tool loop.
- Tenant or resource-level permissions: verify in the business service; do not trust model-supplied tenant/user IDs.

If a custom processor replaces the auto-configured processor, you must actively preserve rethrowing `ClientAuthorizationException` when using OAuth2. Otherwise, authorization failures can be turned into tool results, dropping the signal needed by the OAuth2 flow.

## Safe Observability and Error Logging

Spring AI emits a Micrometer observation for tool calls named `spring.ai.tool`. The observation records the tool name, definition metadata, execution duration, and tracing context when a tracer is present. Argument and result contents can be enabled as span attributes, but are disabled by default due to sensitivity.

Use structured logging containing:

- `requestId` or trace ID to correlate the request and tool call.
- Tool name, stable error code, and exception class.
- Processor decision: `SENT_TO_MODEL` or `THROWN_TO_CALLER`.
- Execution duration, retry count, and side-effect status if any.
- Final workflow outcome or HTTP status.

Do not log raw arguments, tokens, cookies, SQL, full stack traces, or personal data unless justified and covered by retention policies. For troubleshooting, a correlation ID paired with an error code is usually sufficient to locate internal logs safely.

## Testing the Error Handling Policy

Test the processor independently and integration-test through the tool calling loop. The goal is to prove that only allowlisted errors become tool results, while security and system errors propagate to the caller.

| Test case | Expected outcome |
|---|---|
| `ModelRecoverableToolException` | Processor returns JSON with safe error code/message |
| `AccessDeniedException` | Processor throws error to caller |
| `ClientAuthorizationException` | Processor throws error to caller for OAuth2 flow handling |
| `DataAccessException` or database error | Internal message not sent to model; thrown to caller |
| Unclassified runtime exception | Thrown to caller per allowlist policy |
| Checked exception | Thrown to caller |
| `Error` | Not converted to tool result |
| Message containing sensitive input | Absent from tool error sent back to model |
| Error payload serialization failure | Halts and throws error to caller |
| Model receives recoverable error | Retries only within budget; no infinite loop |
| Write tool times out | Checks idempotency/status before retrying |
| Custom `ToolCallback` fails | Throws `ToolExecutionException` per contract |

Example unit test for the processor:

```java
@Test
void sendsOnlyAllowlistedRecoverableErrorsToModel() {
    ToolExecutionException exception = new ToolExecutionException(
            toolDefinition,
            new ModelRecoverableToolException(
                    "INVALID_ORDER_ID", "Invalid order ID format."));

    String message = processor.process(exception);

    assertThat(message).contains("INVALID_ORDER_ID");
    assertThat(message).contains("Invalid order ID format.");
}

@Test
void rethrowsAccessDeniedInsteadOfSendingItToModel() {
    AccessDeniedException denied = new AccessDeniedException("internal policy detail");
    ToolExecutionException exception = new ToolExecutionException(toolDefinition, denied);

    assertThatThrownBy(() -> processor.process(exception))
            .isSameAs(denied);
}

@Test
void rethrowsUnexpectedRuntimeException() {
    ToolExecutionException exception = new ToolExecutionException(
            toolDefinition,
            new IllegalStateException("database host db-internal-01 failed"));

    assertThatThrownBy(() -> processor.process(exception))
            .isSameAs(exception);
}
```

These examples assume `processor`, `toolDefinition`, and `ObjectMapper` are initialized in the test fixture. Beyond unit tests, integration tests must verify that `ToolCallingManager` turns allowlisted errors into a `ToolResponseMessage` and `ToolCallingAdvisor` continues the loop; for thrown errors, verify that `ChatClient.call()` fails and the controller/workflow receives the exception.

## Decision Workflow

When designing a tool, decide upfront how to handle each error category:

1. Determine whether the error is a normal business outcome. If so, return a DTO/status instead of an exception.
2. If it is a fixable input error, create a model-dedicated domain exception with a safe code and message.
3. If the model can take a valid next step, allowlist that exception in the processor.
4. If the error involves permissions, OAuth2, infrastructure, ambiguous-state timeouts, or programming bugs, throw to the caller.
5. If replacing the default processor, preserve rethrowing `ClientAuthorizationException` when using OAuth2.
6. Enforce limits on tool calls, retries, and deadlines; never let the model loop indefinitely.
7. For write operations, use idempotency and verify state before retrying.
8. Test both the error content sent to the model and the exceptions thrown to the caller.

## Conclusion

`ToolExecutionExceptionProcessor` is the boundary that decides which path a tool error takes. Return a normalized error string when the model can correct inputs or choose a valid business step; throw an exception to the caller when the error requires handling by security, infrastructure, or application workflows. Spring AI 2.1.0 defaults to sending `RuntimeException` messages back to the model and throwing checked exceptions/`Error` to the caller; setting `spring.ai.tools.throw-exception-on-error=true` switches to throwing all errors. For sensitive systems, an allowlist processor ensures only explicitly designed errors are read by the model, while authorization, OAuth2, and unclassified failures stay under application control.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — exception handling, `ToolExecutionExceptionProcessor`, default behavior, `spring.ai.tools.throw-exception-on-error` configuration, and OAuth2 notes.
- [Spring AI 2.1.x — ToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html) — `process(ToolExecutionException)` contract.
- [Spring AI 2.1.x — DefaultToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.html) — `alwaysThrow` mode and rethrow allowlist constructor.
- [Spring AI 2.1.x — DefaultToolExecutionExceptionProcessor.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.Builder.html) — `alwaysThrow(...)` and `rethrowExceptions(...)`.
