# Designing Error Codes, Recoverability Metadata, and Safe Messages

When a tool fails, the application must decide what information is sent back to the model, what belongs only in internal logs, and whether the operation can be retried. A free-form exception string is insufficient for these decisions: its message may contain SQL, hostnames, personal data, or implementation details, and merely knowing "an error occurred" does not help the model or the user choose the next step.

In Spring AI, `ToolExecutionException` standardizes errors raised during tool execution, and `ToolExecutionExceptionProcessor` decides whether to convert the error into tool response content or throw it to the caller. The application should establish a stable error taxonomy at the business layer, classify recoverability, and then use the processor to produce concise, safe, and actionable messages.

This lesson belongs to the `SPRING_AI_TOOL_CALLING` module: the model can propose tool calls, while the application retains ownership over execution, access control, error handling, and retry decisions. Information sent to the model only supports continuing the conversation; detailed diagnostic data belongs in the application's observability and audit systems.

## 1. Two Paths After a Tool Failure

`ToolExecutionExceptionProcessor` has a very small contract:

```java
@FunctionalInterface
public interface ToolExecutionExceptionProcessor {
    String process(ToolExecutionException exception);
}
```

The processor has two options:

- Return a `String`: Spring AI uses that string as the tool call's result and adds it to the conversation for the model to read in the next turn.
- Throw an exception: the error exits the tool calling flow to be handled by the application, controller, or orchestration layer.

```mermaid
flowchart TD
    A[ToolCallback.call] --> B{Execution succeeds?}
    B -- Yes --> C[Convert result to tool response]
    B -- No --> D[ToolExecutionException]
    D --> E[ToolExecutionExceptionProcessor]
    E --> F{Choose handling path}
    F -- Return String --> G[ToolResponseMessage containing safe error]
    G --> H[Model receives error and can reply / try another approach]
    F -- Throw exception --> I[Caller / application handles it]
    I --> J[HTTP response, retry policy, alert, or workflow]
```

When using `ChatClient` with `ToolCallingAdvisor`, the returned error string becomes the tool result; the loop may call the model again to explain or adjust arguments. If the processor throws an exception, the `ChatClient` call fails and the exception goes back to the application. When using `ToolCallingManager` directly, the manager likewise uses the configured processor to handle `ToolExecutionException` during callback invocation.

Here is the boundary between the two policies:

| Option | Consequence | Typically appropriate when |
| --- | --- | --- |
| Return message to model | Conversation continues with an error tool response | The business error is explainable and the model can adjust the request or inform the user |
| Throw to application | Halts the current tool calling flow | Authentication, authorization, or infrastructure errors, errors unsafe for the model to handle, or custom workflow requirements |

Not every error should be sent to the model. An internal or security error generally needs to stop at the application, be logged securely, and return an appropriate external response.

## 2. What Information Does ToolExecutionException Carry?

`ToolExecutionException` is a `RuntimeException` holding the `ToolDefinition` of the failed tool and the underlying `cause`:

```java
public ToolExecutionException(ToolDefinition toolDefinition, Throwable cause)

public ToolDefinition getToolDefinition()
```

`ToolDefinition` identifies the tool name, description, and input schema; `getCause()` holds the original business or technical exception. Thus, the processor can classify by the underlying error type without inferring from message strings.

Example of a custom `ToolCallback`:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class CustomerLookupCallback implements ToolCallback {

    private final ToolDefinition definition;
    private final CustomerService customerService;

    public CustomerLookupCallback(
            ToolDefinition definition,
            CustomerService customerService) {
        this.definition = definition;
        this.customerService = customerService;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return definition;
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return ToolMetadata.builder().build();
    }

    @Override
    public String call(String toolInput) {
        try {
            return customerService.lookupAsJson(toolInput);
        }
        catch (CustomerNotFoundException exception) {
            throw new ToolExecutionException(definition,
                    new ToolBusinessException(
                            ToolErrorCode.RESOURCE_NOT_FOUND,
                            "No customer found matching the provided details.",
                            true, false,
                            "Double-check the customer ID or ask the user.",
                            exception));
        }
        catch (CustomerAccessDeniedException exception) {
            throw new ToolExecutionException(definition,
                    new ToolBusinessException(
                            ToolErrorCode.ACCESS_DENIED,
                            "You do not have permission to view this customer's information.",
                            false, false,
                            "Cannot proceed with the current account.",
                            exception));
        }
        catch (RuntimeException exception) {
            throw new ToolExecutionException(definition, exception);
        }
    }
}
```

This abridged example illustrates attaching `ToolDefinition` to the exception. In a real application, catch only errors the callback can handle or normalize; there is no need to catch `Throwable`, and JVM `Error` instances should not be turned into business errors. If a custom callback does not throw `ToolExecutionException`, Spring AI's processor is not guaranteed to receive that error; `DefaultToolCallingManager` handles `ToolExecutionException` at the callback invocation boundary.

For `MethodToolCallback` and `FunctionToolCallback`, Spring AI already provides the corresponding execution handling. When writing your own `ToolCallback`, adhere to the contract above so the processor operates consistently.

## 3. Designing a Stable Error Code Taxonomy

Error codes should describe the business situation, not Java class names or exception message wording. Codes need to stay stable across refactors so frontends, logs, dashboards, and the model recognize them consistently.

A reference taxonomy:

| Code | Meaning | Recoverable? | Handling guidance |
| --- | --- | --- | --- |
| `INVALID_ARGUMENT` | Missing or invalid input data | Conditional | Ask to supply or fix the named field |
| `RESOURCE_NOT_FOUND` | Resource not found | Usually no | Double-check resource ID or ask the user |
| `ACCESS_DENIED` | Principal lacks permission | Not by retrying | Stop; do not reveal resource or internal permissions |
| `STATE_CONFLICT` | Current state disallows the operation | Conditional | Re-read state, ask the user to decide |
| `RATE_LIMITED` | Rate limit or quota exceeded | Yes | Wait the allowed interval and retry if the operation is safe |
| `DEPENDENCY_UNAVAILABLE` | Dependent service temporarily unavailable | Yes | Bounded retry or switch to another workflow |
| `DEPENDENCY_TIMEOUT` | Dependent service timed out | Uncertain | Verify transaction state before retrying |
| `BUSINESS_RULE_VIOLATION` | Violated a business rule | Usually no | Explain the condition that must be met |
| `INTERNAL_ERROR` | Unexpected failure | Do not send details | Stop, record correlation ID, and handle in the application |

You do not need hundreds of codes for every exception. Start with the error categories where the application genuinely needs different actions. If two errors share the same handling, they can share a code and be distinguished further in internal logs.

### Distinguishing Recoverable vs. Retryable

These two concepts are related but not identical:

- **Recoverable:** the process can continue after obtaining more information or a state change, such as the user correcting an order date.
- **Retryable:** the same operation can be attempted again after a delay, such as a service temporarily returning 503.

`INVALID_ARGUMENT` may be recoverable but not retryable with the exact same arguments. `DEPENDENCY_TIMEOUT` may be retryable at the infrastructure level, yet unsafe to retry for a write transaction if you do not know whether the previous attempt committed. `ACCESS_DENIED` does not become retryable simply because the model calls the tool again.

Therefore, do not rely on a single `retryable` flag and let the model decide retries in every case. Define clearly who is allowed to retry, under what conditions, and whether an idempotency key is required.

## 4. Defining Business Errors with Codes and Structured Metadata

You can use a dedicated exception to carry the code, recoverability, and model-safe data:

```java
public enum ToolErrorCode {
    INVALID_ARGUMENT,
    RESOURCE_NOT_FOUND,
    ACCESS_DENIED,
    STATE_CONFLICT,
    RATE_LIMITED,
    DEPENDENCY_UNAVAILABLE,
    DEPENDENCY_TIMEOUT,
    BUSINESS_RULE_VIOLATION,
    INTERNAL_ERROR
}
```

```java
public class ToolBusinessException extends RuntimeException {

    private final ToolErrorCode code;
    private final boolean recoverable;
    private final boolean retryable;
    private final String safeMessage;
    private final String nextAction;

    public ToolBusinessException(
            ToolErrorCode code,
            String safeMessage,
            boolean recoverable,
            boolean retryable,
            String nextAction,
            Throwable cause) {
        super(code.name(), cause);
        this.code = code;
        this.safeMessage = safeMessage;
        this.recoverable = recoverable;
        this.retryable = retryable;
        this.nextAction = nextAction;
    }

    public ToolErrorCode getCode() {
        return code;
    }

    public boolean isRecoverable() {
        return recoverable;
    }

    public boolean isRetryable() {
        return retryable;
    }

    public String getSafeMessage() {
        return safeMessage;
    }

    public String getNextAction() {
        return nextAction;
    }
}
```

These types belong to the application, not a mandatory Spring AI API. `safeMessage` should be built from application-controlled templates; never copy `cause.getMessage()` directly into this field.

The DTO returned to the model can include:

```java
public record ToolErrorResponse(
        String code,
        String message,
        boolean recoverable,
        boolean retryable,
        String nextAction) {
}
```

Example response:

```json
{
  "code": "RESOURCE_NOT_FOUND",
  "message": "No order found with ID ORD-204.",
  "recoverable": true,
  "retryable": false,
  "nextAction": "Double-check the order ID or ask the user."
}
```

Do not include `principalId`, internal tenant IDs, SQL, stack traces, service URLs, table names, access tokens, or unnecessary personal data in this DTO.

## 5. Customizing ToolExecutionExceptionProcessor to Produce Safe Messages

The default `DefaultToolExecutionExceptionProcessor` works for basic usage, but its default behavior may send raw `RuntimeException` messages back to the model. If the exception message contains internal details, the model will see them too. In business applications, prefer a processor with a taxonomy and controlled messages.

Example:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.ClientAuthorizationException;

@Configuration(proxyBeanMethods = false)
class ToolErrorConfiguration {

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor(
            ObjectMapper objectMapper) {
        return exception -> {
            Throwable cause = exception.getCause();

            // Keep OAuth2 errors at the application layer so the authentication flow can handle them.
            if (cause instanceof ClientAuthorizationException authorizationException) {
                throw authorizationException;
            }

            ToolErrorResponse response = toSafeResponse(cause);
            try {
                return objectMapper.writeValueAsString(response);
            }
            catch (JsonProcessingException serializationFailure) {
                return "{\"code\":\"INTERNAL_ERROR\","
                        + "\"message\":\"Unable to complete the tool request.\","
                        + "\"recoverable\":false,\"retryable\":false}";
            }
        };
    }

    private ToolErrorResponse toSafeResponse(Throwable cause) {
        if (cause instanceof ToolBusinessException businessException) {
            return new ToolErrorResponse(
                    businessException.getCode().name(),
                    businessException.getSafeMessage(),
                    businessException.isRecoverable(),
                    businessException.isRetryable(),
                    businessException.getNextAction());
        }

        return new ToolErrorResponse(
                "INTERNAL_ERROR",
                "Unable to complete the tool request. Please try again later or contact support.",
                false,
                false,
                "The application will record the error for investigation.");
    }
}
```

`ClientAuthorizationException` is rethrown so the application's OAuth2 flow can react, rather than turning an authentication error into a tool response for the model. If a custom processor replaces the auto-configured processor, preserve special exceptions that outer application layers need to handle. In systems using Spring Security, also consider `AccessDeniedException` and other security exceptions according to your policy.

The code above is a policy example for the module. If a JSON response is unnecessary, the processor can return a short message string. If serialization fails, the fallback must be a constant message, never the serialization exception's message.

## 6. Configuring the Default Processor: Return Error or Throw?

Spring Boot auto-configuration provides `DefaultToolExecutionExceptionProcessor`. By default:

- `RuntimeException` is sent back to the model using the exception's message.
- Checked exceptions and `Error` are always rethrown.
- `spring.ai.tools.throw-exception-on-error=true` instructs it to throw errors to the caller instead of converting them into tool responses.

Configure via application properties:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

Or declare a bean:

```java
import org.springframework.ai.tool.execution.DefaultToolExecutionExceptionProcessor;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;

@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

The constructor takes `alwaysThrow`. When `false`, the processor returns messages for runtime exceptions not included in its rethrow allowlist. You can use the builder to add exceptions to rethrow:

```java
import java.util.List;

import org.springframework.ai.tool.execution.DefaultToolExecutionExceptionProcessor;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.security.oauth2.client.ClientAuthorizationException;

@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return DefaultToolExecutionExceptionProcessor.builder()
            .alwaysThrow(false)
            .rethrowExceptions(List.of(ClientAuthorizationException.class))
            .build();
}
```

`rethrowExceptions(...)` takes a list of `RuntimeException` classes to unwrap from `ToolExecutionException` and rethrow as their original type. Only allowlist exceptions that outer orchestration layers actually know how to handle.

If you define a custom processor bean, it replaces the corresponding auto-configured behavior. Do not declare multiple beans of the same type without specifying which bean is used.

## 7. Do Not Use Exception Messages as an API Contract

Exception messages are written for developers and can change across libraries, versions, or drivers. Never make the model depend on strings such as:

```text
org.postgresql.util.PSQLException: ERROR: duplicate key value violates unique constraint ...
Connection refused to db-internal-03:5432
Access denied for user 'svc_tool'@'10.0.0.12'
```

Instead, use stable codes and messages:

```json
{
  "code": "STATE_CONFLICT",
  "message": "The order has already been processed and cannot be canceled.",
  "recoverable": false,
  "retryable": false,
  "nextAction": "Check the current order status."
}
```

A good message answers three questions:

1. What happened at the business level?
2. What can the model or user do next?
3. Can it be retried, and if so, what needs to wait or change?

The message does not need internal technical explanations of the root cause. Internal logs can record the exception class, stack trace, cause chain, and correlation ID with appropriate access controls.

## 8. Distinguishing Model-Facing Errors from Application-Facing Errors

A single failure may need two different messages:

| Channel | Reader | Appropriate content |
| --- | --- | --- |
| Tool response | Model | Stable code, business message, recoverability, and next action |
| UI/API response | User or client | Clear language, support reference ID, guidance aligned with their permissions |
| Application log | Developer/on-call | Original exception, stack trace, dependency, duration, and correlation ID |
| Security audit | Authorized team | Actor, tenant, action, outcome, timestamp, and required policy decision |
| Metrics/trace | Operations | Tool name, error category, outcome, latency; avoid sensitive payloads and high-cardinality labels |

Do not forward the raw tool response to an HTTP client if it contains model-specific guidance. Likewise, never send stack traces to the model just hoping it will "help debug." The model is not an internal monitoring system.

Example log with a correlation ID:

```java
try {
    return orderService.cancel(orderId, actor);
}
catch (OrderAlreadyShippedException exception) {
    log.info("Tool cancelOrder rejected by business state. correlationId={}",
            correlationId);
    throw new ToolExecutionException(toolDefinition, exception);
}
catch (RuntimeException exception) {
    log.error("Tool cancelOrder failed. correlationId={}", correlationId, exception);
    throw new ToolExecutionException(toolDefinition, exception);
}
```

Do not log raw arguments if they contain personal information, account details, or secrets. If resource tracing is required, prefer masked IDs or non-sensitive internal identifiers.

## 9. Defining Recoverability and Retry Policies

Error codes can carry guidance, but retries must be controlled by the application or workflow. The model can suggest retrying; the application decides whether to execute it.

| Error type | What can the model do? | What should the application do? |
| --- | --- | --- |
| `INVALID_ARGUMENT` | Ask the user or generate valid arguments | Re-validate; do not retry with the same bad data |
| `RESOURCE_NOT_FOUND` | Check the ID or ask the user to confirm | Prevent probing resources outside authorized scope |
| `ACCESS_DENIED` | Report that the action cannot be performed | Do not retry; log audit event and preserve permission boundaries |
| `STATE_CONFLICT` | Read current state or propose another action | Verify state and require confirmation if needed |
| `RATE_LIMITED` | Report the need to wait | Honor `Retry-After`/quota; use backoff and jitter |
| `DEPENDENCY_UNAVAILABLE` | May suggest trying again later | Bounded retry, timeout, and circuit breaker |
| `DEPENDENCY_TIMEOUT` | Must not assume the operation did not run | Look up status by idempotency key before retrying |
| `INTERNAL_ERROR` | Report that the request could not be completed | Do not loop indefinitely; log and alert |

For read operations, retrying can be safer. For write operations, require an idempotency key or a mechanism to determine the outcome before resending. A timeout does not mean the transaction failed to commit: the target server may have completed it while the response was lost.

If returning `retryable: true`, include `retryAfterSeconds` or a specific retry time when the system has reliable data. Do not let the model invent wait times or call the tool repeatedly on its own.

## 10. Distinguishing Tool Errors from Errors Outside This Handler

`ToolExecutionExceptionProcessor` is not a handler for every error in an AI system. It handles `ToolExecutionException` raised when a callback fails during execution.

| Error | Goes through ToolExecutionExceptionProcessor? | Appropriate handling point |
| --- | --- | --- |
| Method/function tool throws during execution and is wrapped | Yes | Processor |
| Custom `ToolCallback` throws `ToolExecutionException` | Yes | Processor |
| Custom callback throws a raw runtime exception | Not guaranteed; default manager catches `ToolExecutionException` | Fix callback to follow contract or handle at caller |
| Tool callback not found | No | Tool resolution / application configuration |
| JSON arguments fail deserialization before method call | Not necessarily | Validation and request/model response handling |
| Provider/model API failure | No | `ChatModel`/provider exception handling |
| Tool call limit exceeded | No | `ToolCallLimitExceededException` and tool limit policy |
| Controller authorization failure before tool call begins | No | Spring Security / application layer |

Do not catch all exceptions in a single processor. Each layer has its own context and responsibility. Merging provider errors, authorization errors, schema errors, and business errors into a single "tool failed" string makes the application hard to operate and makes it harder for the model to pick the right action.

## 11. Testing the Taxonomy and Processor

Tests must verify stable codes, safe messages, recoverability, and the throw/return decision. In particular, ensure internal exceptions never leak into tool responses.

| Case | What to verify |
| --- | --- |
| Known business error | Mapped to the right error code and safe message |
| Unknown error | Returns `INTERNAL_ERROR`, does not return cause message |
| Cause contains SQL/host/token | Absent from string returned by processor |
| `ClientAuthorizationException` | Rethrown if the app relies on OAuth2 flow handling |
| `alwaysThrow=true` | Tool error propagates to caller |
| `alwaysThrow=false` | Non-allowlisted runtime exceptions are converted into messages |
| Checked exception / `Error` | Matches default processor behavior and JVM policy |
| Custom callback | Always wraps execution failures in `ToolExecutionException` with matching `ToolDefinition` |
| Model recovery | Tool response is appended to history and model can answer or re-prompt |
| Retry | Executed only per policy, idempotency, and attempt cap |
| Logging | Logs include correlation ID without out-of-policy sensitive payloads |

Example unit test for a custom processor:

```java
@Test
void hidesUnexpectedCauseDetailsFromModel() {
    ToolDefinition definition = ToolDefinition.builder()
            .name("lookupOrder")
            .description("Look up order")
            .inputSchema("{\"type\":\"object\"}")
            .build();

    RuntimeException internalCause =
            new RuntimeException("Connection refused to db-private:5432; password=secret");
    ToolExecutionException exception =
            new ToolExecutionException(definition, internalCause);

    String message = processor.process(exception);

    assertThat(message).contains("INTERNAL_ERROR");
    assertThat(message).doesNotContain("db-private");
    assertThat(message).doesNotContain("password=secret");
}
```

This example assumes `processor` is a bean or fixture created with a test `ObjectMapper`. Add tests for each business code, the rethrow allowlist, and `alwaysThrow` mode.

In integration tests, have the model invoke a tool with a recoverable error such as `INVALID_ARGUMENT`; verify that `ToolResponseMessage` contains the safe JSON error, the model is called again, and it can ask the user for the missing value. For `ACCESS_DENIED` or `INTERNAL_ERROR`, verify the application prevents the model from continuing the prohibited operation.

## 12. Production Error Handling Workflow

1. Tool/service detects a failure and throws a strongly typed business exception.
2. Callback wraps execution errors in `ToolExecutionException` with `ToolDefinition`.
3. `ToolExecutionExceptionProcessor` classifies the cause and decides whether to return a safe message or throw to the caller.
4. If returning a message, Spring AI creates a tool response so the model can continue; if throwing, the application handler processes it.
5. Application emits logs/audits/metrics with correlation ID and filtered data.
6. Retries are performed only by the layer with full knowledge of idempotency, timeouts, and business state.

`ToolExecutionException` standardizes errors at the execution boundary; `ToolExecutionExceptionProcessor` decides whether an error can return to the conversation or must stop at the application. With stable error codes, clear recoverability metadata, and sanitized messages before sending to the model, the system both helps the model handle valid situations and preserves diagnostic data and control on the application side.

## References

- [Spring AI 2.1 — Tool Calling: Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0 — Tool Calling: Exception Handling](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [ToolExecutionException API](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/tool/execution/ToolExecutionException.html)
- [ToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html)
- [DefaultToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.html)
- [DefaultToolExecutionExceptionProcessor.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.Builder.html)
