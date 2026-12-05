# Wrapping Errors with ToolExecutionException by Contract

A tool can fail due to invalid input data, missing user permissions, a disallowed business state, or a temporarily unavailable downstream service. When building a custom `ToolCallback`, the application must translate those failures into a form Spring AI can handle consistently. `ToolExecutionException` is the error wrapper for the tool execution boundary; `ToolExecutionExceptionProcessor` decides whether the error is returned to the model as a string or rethrown for the application to handle.

Together, these two classes establish a stable error contract between Java code, the tool-calling loop, and the model. The contract should include an error code, a safe message, and whether the error may be retried. Internal details such as stack traces, SQL statements, tokens, or connection strings stay strictly in server-side logs.

In the `SPRING_AI_TOOL_CALLING` module, the model only requests tool calls. The application still executes the callback and controls authorization, validation, transactions, and side effects. Wrapping errors does not grant business decision authority to the model; it simply lets the system communicate failure states clearly.

## 1. Lifecycle of a Tool-Calling Error

With `ChatClient` and the default orchestration mechanism, when the model requests a tool, `ToolCallingManager` locates the corresponding callback and calls `ToolCallback.call(...)`. If the callback throws `ToolExecutionException`, the manager passes the exception to `ToolExecutionExceptionProcessor`.

The processor has two options:

- Return an error string. Spring AI appends that string to the tool response paired with the corresponding tool call and sends the conversation history back to the model. The model can explain the error or choose the next step.
- Throw an exception. The error exits the tool-calling loop so an application service, controller, or application error handler decides the response to the caller.

```mermaid
sequenceDiagram
    autonumber
    participant M as Model
    participant S as Spring AI / ToolCallingManager
    participant C as Custom ToolCallback
    participant B as Business service
    participant P as ToolExecutionExceptionProcessor
    participant A as Application
    M-->>S: Assistant tool call
    S->>C: call(arguments, ToolContext)
    C->>B: Execute business logic
    B--xC: Throw business or technical error
    C-->>S: ToolExecutionException(ToolDefinition, cause)
    S->>P: process(exception)
    alt Processor returns safe error string
        P-->>S: Error result string
        S->>M: ToolResponseMessage containing error
        M-->>S: Follow-up response or another tool call
        S-->>A: Final ChatResponse
    else Processor throws exception
        P--xS: Exception
        S-->>A: Error propagated to caller
    end
```

Key point: the processor does not re-execute the tool and does not retry on its own. It only decides how to represent the error after the callback has failed.

## 2. Distinguishing the Three Components

| Component | Role | Content to Preserve |
|---|---|---|
| Business/technical exception | Describes the cause at the Java layer | Error type, root cause, and data for logging/investigation |
| `ToolExecutionException` | Wraps errors at the tool callback boundary | The tool's `ToolDefinition` and `cause` |
| `ToolExecutionExceptionProcessor` | Decides whether the error goes to the model or caller | A safe string or a rethrown exception |

`ToolExecutionException` lives in `org.springframework.ai.tool.execution`, extends `RuntimeException`, and has the constructor:

```java
new ToolExecutionException(ToolDefinition toolDefinition, Throwable cause)
```

It provides `getToolDefinition()` to identify the tool that failed. Business error codes such as `ORDER_NOT_FOUND` are not built-in fields of `ToolExecutionException`; the application should keep that code inside the cause exception or a dedicated error type. Do not treat exception class names or `getMessage()` as a public contract because they can vary across implementations.

`ToolExecutionExceptionProcessor` is a functional interface with the method:

```java
String process(ToolExecutionException exception);
```

The method can return a string to the model or throw an exception for the caller to handle. This is Spring AI's official extension point for tool-execution error policy.

## 3. Designing a Stable Error Contract

Do not send arbitrary exception messages from libraries or databases directly to the model. Normalize errors into a small, stable contract that contains no internal details.

Example contract passed from the callback to the processor and turned into a tool response by the processor:

```json
{
  "ok": false,
  "error": {
    "code": "PRODUCT_NOT_FOUND",
    "message": "Product not found within the accessible scope.",
    "retryable": false
  }
}
```

Recommended fields:

- `ok`: indicates whether the operation succeeded or failed. If the system uses a separate error envelope, this field may not be needed, but be consistent.
- `code`: a stable code for the application, logs, tests, and model to recognize the error category.
- `message`: a sanitized message sufficient for the model to explain the issue or ask the user for more information.
- `retryable`: hints whether the error may be transient. This is information for orchestration policy, not an instruction to retry automatically.
- `requestId` or `correlationId` (if needed): a non-sensitive reference ID to help correlate logs.

Do not include the following in tool results:

- Stack traces, internal class names, or file locations.
- SQL, query statements, table names, host addresses, and infrastructure details.
- Access tokens, API keys, passwords, or secrets.
- Raw requests containing personal data, payment data, or another tenant's data.
- Third-party library exception messages unless inspected and normalized.

Error codes should reflect business categories rather than depending on display text. You can change wording in Vietnamese or English without changing `code`. Conversely, changing the meaning of an error code should be treated as a contract change and tests updated accordingly.

## 4. Classifying Errors Before Wrapping

A practical policy might classify errors as follows:

| Error Category | Example Code | `retryable` | Recommended Response |
|---|---|---:|---|
| Malformed input or missing data | `INVALID_ARGUMENTS` | `false` | Name the field to fix or ask the model to clarify with the user |
| Resource not found in accessible scope | `RESOURCE_NOT_FOUND` | `false` | Generic message without disclosing another user's resource |
| Operation not permitted | `ACCESS_DENIED` | `false` | Return a safe message or propagate the exception to the caller per security policy |
| Invalid business state | `INVALID_STATE` | `false` | Explain which business condition was not met |
| Dependent service temporarily unavailable | `DEPENDENCY_UNAVAILABLE` | `true` | State that it can be retried later; apply bounded retries at the application layer |
| Timed out waiting | `DEPENDENCY_TIMEOUT` | `true` or unknown | Check operation status before retrying if there are side effects |
| Unexpected error | `INTERNAL_ERROR` | `false` by default | Return a generic message; log the full cause on the server |

Not every `RuntimeException` is a business error suitable for the model. For instance, `NullPointerException`, configuration mistakes, or programming bugs must never be turned into messages containing raw exception text. Map known errors to explicit codes; for unrecognized errors, use `INTERNAL_ERROR` and a generic message.

For access permissions, consider resource-enumeration risks. If distinguishing "does not exist" from "not authorized to view" leaks data, return the same message such as "Resource not found within the accessible scope."

## 5. Wrapping Errors Inside a Custom ToolCallback

When implementing `ToolCallback` yourself, the application is responsible for throwing `ToolExecutionException` if `call()` fails. `DefaultToolCallingManager` catches this exception type to forward it to the processor. Another exception thrown directly from a custom callback may bypass that branch and disrupt the conversation turn.

The following example illustrates a product lookup callback. `ProductLookup`, `ProductView`, `ProductService`, `ProductNotFoundException`, and `InventoryUnavailableException` are application-defined types.

```java
import java.util.Map;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.metadata.ToolMetadata;
import org.springframework.security.access.AccessDeniedException;

public final class ProductLookupTool implements ToolCallback {

    private static final Logger log = LoggerFactory.getLogger(ProductLookupTool.class);

    private final ObjectMapper objectMapper;
    private final ProductService productService;

    private final ToolDefinition definition = ToolDefinition.builder()
            .name("lookupProduct")
            .description("Look up product information by code within the current tenant scope.")
            .inputSchema("""
                    {
                      "type": "object",
                      "properties": {
                        "sku": { "type": "string" }
                      },
                      "required": ["sku"],
                      "additionalProperties": false
                    }
                    """)
            .build();

    private final ToolMetadata metadata = ToolMetadata.builder().build();

    public ProductLookupTool(ObjectMapper objectMapper, ProductService productService) {
        this.objectMapper = objectMapper;
        this.productService = productService;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return definition;
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return metadata;
    }

    @Override
    public String call(String toolInput) {
        return call(toolInput, new ToolContext(Map.of()));
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        ProductLookup request;
        try {
            request = objectMapper.readValue(toolInput, ProductLookup.class);
        }
        catch (JsonProcessingException ex) {
            throw toolFailure("INVALID_ARGUMENTS",
                    "Invalid lookup data. Please check the product code.",
                    false, ex);
        }

        try {
            Object tenantValue = toolContext.getContext().get("tenantId");
            if (!(tenantValue instanceof String tenantId) || tenantId.isBlank()) {
                throw new AccessDeniedException("Missing trusted tenant context");
            }

            ProductView product = productService.findVisibleProduct(request.sku(), tenantId);
            return objectMapper.writeValueAsString(product);
        }
        catch (AccessDeniedException ex) {
            throw toolFailure("ACCESS_DENIED",
                    "Unable to look up the product in the current scope.", false, ex);
        }
        catch (ProductNotFoundException ex) {
            throw toolFailure("PRODUCT_NOT_FOUND",
                    "Product not found within the accessible scope.", false, ex);
        }
        catch (InventoryUnavailableException ex) {
            throw toolFailure("DEPENDENCY_UNAVAILABLE",
                    "Inventory service is temporarily unavailable.", true, ex);
        }
        catch (JsonProcessingException ex) {
            log.error("Cannot serialize result for tool '{}'", definition.name(), ex);
            throw toolFailure("INTERNAL_ERROR",
                    "Unable to format the lookup result.", false, ex);
        }
        catch (RuntimeException ex) {
            log.error("Unexpected failure while executing tool '{}'", definition.name(), ex);
            throw toolFailure("INTERNAL_ERROR",
                    "Unable to process the lookup request at this time.", false, ex);
        }
    }

    private ToolExecutionException toolFailure(
            String code, String safeMessage, boolean retryable, Throwable cause) {
        return new ToolExecutionException(
                definition,
                new ToolFailure(code, safeMessage, retryable, cause));
    }
}
```

A dedicated exception type keeps the error contract safe:

```java
public final class ToolFailure extends RuntimeException {

    private final String code;
    private final boolean retryable;

    public ToolFailure(
            String code, String safeMessage, boolean retryable, Throwable cause) {
        super(safeMessage, cause);
        this.code = code;
        this.retryable = retryable;
    }

    public String getCode() {
        return code;
    }

    public boolean isRetryable() {
        return retryable;
    }
}
```

In the example, `ToolExecutionException` holds `ToolDefinition` and `ToolFailure` as its cause. The processor can inspect the cause to read the error code and safe message. The original cause is still preserved for server-side logging or investigation.

Several implementation guidelines:

- Catch known expected errors and map them explicitly first. The final `RuntimeException` branch is only for masking unexpected failure details, not for pretending an error was handled.
- Never catch `Error` to turn serious JVM failures into conversation responses.
- Do not log raw `toolInput` if it may contain sensitive data.
- If an inner layer already threw `ToolExecutionException`, preserve that exception rather than wrapping it twice.
- `ToolContext` carries trusted application data; never take `tenantId` or `userId` from model-generated JSON arguments.

## 6. Writing ToolExecutionExceptionProcessor to Return Safe Errors to the Model

If you want the model to have a chance to explain the error or ask the user for additional data, the processor can convert `ToolFailure` into contract-compliant JSON.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ToolErrorConfiguration {

    private static final Logger log = LoggerFactory.getLogger(ToolErrorConfiguration.class);

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor(ObjectMapper objectMapper) {
        return exception -> {
            Throwable cause = exception.getCause();

            if (cause instanceof ToolFailure failure) {
                return toJson(objectMapper, new ToolError(
                        false,
                        failure.getCode(),
                        failure.getMessage(),
                        failure.isRetryable()));
            }

            log.error("Unexpected failure while executing tool '{}'",
                    exception.getToolDefinition().name(), exception);

            return toJson(objectMapper, new ToolError(
                    false,
                    "INTERNAL_ERROR",
                    "Unable to perform the operation at this time.",
                    false));
        };
    }

    private String toJson(ObjectMapper objectMapper, ToolError error) {
        try {
            return objectMapper.writeValueAsString(error);
        }
        catch (JsonProcessingException ex) {
            log.error("Cannot serialize tool error contract", ex);
            return "{\"ok\":false,\"error\":{\"code\":\"INTERNAL_ERROR\","
                    + "\"message\":\"Unable to perform the operation at this time.\","
                    + "\"retryable\":false}}";
        }
    }

    public record ToolError(
            boolean ok,
            String code,
            String message,
            boolean retryable) {
    }
}
```

The processor only sends curated messages back to the model. For unrecognized errors, it logs the full exception on the server while returning only `INTERNAL_ERROR` with a generic message. Never automatically expose `exception.getMessage()` or `cause.getMessage()` as a public response.

When using the Spring Boot starter, Spring AI auto-configures `DefaultToolExecutionExceptionProcessor`. Declaring a custom `ToolExecutionExceptionProcessor` bean replaces the default policy. Check the auto-configuration conditions of your version if your application has multiple configurations or multiple `ApplicationContext` instances.

## 7. Choosing Between Returning Errors to the Model and Throwing to the Caller

`DefaultToolExecutionExceptionProcessor` supports both handling modes. It can be configured via property:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: false
```

| Value | Behavior |
|---|---|
| `false` (default) | Runtime failures are converted into an error string sent back to the model; checked exceptions and `Error` are still thrown |
| `true` | Tool execution exceptions are thrown up to the caller for the application to handle |

Or configure the processor in Java:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return new DefaultToolExecutionExceptionProcessor(true);
}
```

With the current builder API, you can configure an allowlist of exceptions whose causes should be unwrapped and rethrown:

```java
@Bean
ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
    return DefaultToolExecutionExceptionProcessor.builder()
            .alwaysThrow(false)
            .rethrowExceptions(List.of(ToolFailure.class))
            .build();
}
```

The allowlist must match the exception type actually placed as the direct cause inside `ToolExecutionException`. The example above rethrows every `ToolFailure`, so only use it if all contract failures should propagate to the caller. If you only want to rethrow authorization errors, keep that exception type as the direct cause or write a custom processor that branches on error code; do not add a broader allowlist than intended by policy.

Choose the handling direction based on product requirements:

- **Return errors to the model:** suitable for fixable input errors, resources not found in the permitted scope, or transient failures with safe messages. The model can explain or ask follow-up questions.
- **Throw errors to the caller:** suitable when an API must return a specific HTTP status, when you do not want the model to see authorization failures, or when the application must stop processing immediately.
- **Custom policy:** suitable when different error categories require different paths—for example, business errors returned to the model while authorization and internal errors propagate to the caller.

`ToolExecutionExceptionProcessor` is not `@ControllerAdvice` and does not produce HTTP responses itself. If the processor throws an error, the web layer still needs to map the exception to a status code and response body per the application's API contract.

## 8. Not Every Error Passes Through ToolExecutionExceptionProcessor

In the `DefaultToolCallingManager` flow, the processor is invoked when `ToolCallback.call(...)` throws `ToolExecutionException`. Therefore:

- A custom `ToolCallback` must proactively wrap execution failures in `ToolExecutionException`.
- If a custom callback throws `IllegalStateException`, `NullPointerException`, or another exception directly, the manager will not treat it as a `ToolExecutionException` to route through the processor.
- Errors occurring before the callback runs, such as model invocation failures, provider configuration errors, or missing callbacks, follow different error paths.
- Validation/deserialization errors depend on the callback type and version. Test the exact callback you are using rather than assuming every parse error goes through the processor.

With `@Tool`, `MethodToolCallback`, and `FunctionToolCallback`, Spring AI manages invoking the method/function and wrapping errors according to the built-in callback's mechanism. With a hand-written `ToolCallback` implementation, this responsibility belongs to your code. This is a critical difference when moving from built-in callbacks to custom callbacks.

## 9. Retryable Does Not Mean Infinite Model Retries

The `retryable` field only describes whether an error may be transient. `ToolExecutionExceptionProcessor` does not perform retries. If an error string is sent back to the model, the model may decide to call the tool again; that behavior does not replace a bounded application retry policy.

For transient errors:

- Configure timeouts for downstream service calls.
- Retry at the service or client layer with bounded attempts, backoff, and jitter.
- Retry only when the operation is known to be safe to repeat.
- Use an idempotency key or server-generated transaction ID for write operations.
- If a timeout leaves the transaction outcome ambiguous, query the current status before re-issuing the command.

For example, a refund tool might have already sent a command to the payment gateway before timing out while waiting for the response. Returning `retryable=true` and letting the model immediately retry could trigger duplicate refund requests. You must check status by transaction ID and enforce idempotency in the business service.

## 10. Securing Error Messages and Logs

Messages returned to the model become part of the conversation history. The model may quote, paraphrase, or repeat that content to the user. Consequently, error strings must be treated as part of an externally observable API.

Recommended practices:

- Use stable error codes and short, non-sensitive messages.
- Log stack traces and causes on the server with an appropriate correlation ID.
- Mask user info, tenant details, credentials, and raw arguments in logs.
- Do not let `ToolFailure` hold the full request if the request contains sensitive data.
- Limit message length and the number of fields returned to the model.
- Distinguish errors recoverable by asking the user from errors requiring operator intervention.
- Never let the model decide to bypass an authorization error or continue under a different identity.

A message such as `ACCESS_DENIED` should never include roles, ACLs, internal tenant names, or details explaining why a resource belongs to someone else. If the user needs guidance, return a generic prompt such as "You do not have permission to perform this operation."

## 11. Testing the Error Contract

Tests should cover the callback, the processor, and the orchestration loop:

| Scope | Test Case | Expectation |
|---|---|---|
| Custom callback | Malformed JSON input | Throws `ToolExecutionException` with the right `ToolDefinition` and `INVALID_ARGUMENTS` cause |
| Custom callback | Product not found | Cause preserves `PRODUCT_NOT_FOUND` code without leaking out-of-scope data |
| Custom callback | Missing tenant context | Service is not called; wraps an access-denied error |
| Custom callback | Dependency timeout | Transient error code and `retryable=true` |
| Custom callback | Unexpected failure | Full cause logged on server; public cause is a generic error |
| Processor | Cause is `ToolFailure` | Returns JSON matching the error schema |
| Processor | Unrecognized cause | Does not expose original message or stack trace; returns `INTERNAL_ERROR` |
| Processor | `alwaysThrow=true` | Throws exception instead of producing a string for the model |
| Processor | Cause in allowlist | Unwraps cause and throws the configured exception type |
| Integration | Callback throws `ToolExecutionException` | ToolCallingManager converts the error result into a tool response when processor returns a string |
| Integration | Processor throws exception | Conversation turn stops and the error propagates to the caller |

Example test verifying the callback preserves the tool definition and cause:

```java
@Test
void wrapsExpectedFailureWithToolDefinition() {
    ToolExecutionException exception = assertThrows(
            ToolExecutionException.class,
            () -> productLookupTool.call("{\"sku\":\"UNKNOWN\"}"));

    assertThat(exception.getToolDefinition().name()).isEqualTo("lookupProduct");
    assertThat(exception.getCause()).isInstanceOf(ToolFailure.class);

    ToolFailure failure = (ToolFailure) exception.getCause();
    assertThat(failure.getCode()).isEqualTo("PRODUCT_NOT_FOUND");
    assertThat(failure.isRetryable()).isFalse();
}
```

Example test verifying the processor does not leak internal exceptions:

```java
@Test
void hidesUnexpectedCauseFromModel() {
    ToolExecutionException exception = new ToolExecutionException(
            productLookupTool.getToolDefinition(),
            new IllegalStateException("jdbc://internal-host/password=secret"));

    String result = processor.process(exception);

    assertThat(result).contains("INTERNAL_ERROR");
    assertThat(result).doesNotContain("internal-host", "password=secret");
}
```

Beyond unit tests, add an integration test using `ToolCallingManager` or `ChatClient` with a mock model. Verify that the assistant tool call stays in history, the tool response has the matching tool call ID, the model receives the error string when the processor returns one, and the caller receives the exception when the processor throws.

## 12. Common Design Mistakes

| Design | Consequence | Adjustment |
|---|---|---|
| Custom callback throws `RuntimeException` directly | Bypasses the manager's `ToolExecutionException` branch | Wrap execution failures with `ToolExecutionException` |
| Using `ToolExecutionException` to store all business fields | Confuses the framework wrapper with the application error contract | Keep code/message/retryable in a dedicated cause such as `ToolFailure` |
| Sending `cause.getMessage()` verbatim to the model | Can leak SQL, hosts, tokens, or personal data | Use a processor to map to safe messages |
| Returning `INTERNAL_ERROR` for every error | Model does not know when to ask again or stop | Classify expected errors with stable codes |
| Returning every error to the model | May expose authorization or internal errors to the model | Decide which errors go to the model and which propagate to the caller |
| Treating `retryable=true` as a retry command | Can cause loops or duplicate transactions | Enforce bounded retries, timeouts, and idempotency in the service |
| Processor returns an error string without testing history | Tool response may have wrong format or wrong tool call ID | Run integration tests against the tool-calling loop |
| Catching `Throwable` or `Error` and turning it into a business error | Masks severe JVM failures | Catch only expected exceptions; let `Error` propagate |

## 13. Pre-Production Checklist for Your Callback

- Does the custom `ToolCallback` implement both `call(String)` and `call(String, ToolContext)` per contract?
- Is every expected execution failure mapped to a stable error code and safe message?
- Does the callback throw `ToolExecutionException` with the right `ToolDefinition` while preserving the original cause?
- Does the processor have an explicit policy: return a string to the model or throw to the caller?
- Are unrecognized errors masked with a generic message and logged on the server?
- Does the exception allowlist match the actual cause, especially when using a custom error wrapper?
- Does `retryable` avoid triggering infinite retries, and do write operations enforce idempotency?
- Are raw arguments and secrets excluded from logs?
- Are there unit tests for the callback and processor plus integration tests for tool responses?
- Have pre-callback errors been verified to be handled at the appropriate layer?

## 14. References

- [Spring AI — Tool Calling, Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html): callback lifecycle, `ToolExecutionExceptionProcessor`, default behavior, and the `spring.ai.tools.throw-exception-on-error` property.
- [ToolExecutionException API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolExecutionException.html): constructor taking `ToolDefinition` and `Throwable`, plus `getToolDefinition()`.
- [ToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html): `process(ToolExecutionException)` signature.
- [DefaultToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.html): `alwaysThrow` configuration and allowlisted exception handling.

`ToolExecutionException` establishes a uniform error boundary for callbacks; the processor decides whether the error goes back to the model or up to the application. When error codes, safe messages, and retry policies are cleanly designed, the model can respond helpfully to business failures while the system retains full control over security, consistency, and operation side effects.
