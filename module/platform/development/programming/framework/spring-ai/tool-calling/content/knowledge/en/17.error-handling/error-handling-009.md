# Avoiding Infinite Argument-Correction Loops and Secret Leaks in Errors

When a tool rejects arguments, the application can return a normalized error to the model so it can fix them and try again. This works well when a field is malformed or a missing value can be inferred from the conversation. However, if every failure is returned as a raw exception string, the model may keep repeating the same tool call, try invalid variations, or receive internal details like SQL, hostnames, tokens, and authentication details.

Two things must be done together: **bound how many times the model may correct arguments** and **strictly control what error content is sent back to the model**. Spring AI provides `ToolExecutionExceptionProcessor` to decide which errors become tool responses and which must be thrown to the application. Tool-call limits in `DefaultToolCallingManager` or an application-managed loop stop repetitive call chains.

## 1. Why Can an Argument-Correction Loop Fail to Stop?

Suppose the model calls `lookup_order` with a malformed `orderId`. The tool throws `IllegalArgumentException`, the framework turns the error into a tool response, and the model reads the error and retries. If the next attempt is still invalid, the cycle can loop:

1. The model sends invalid arguments.
2. Tool validation rejects them.
3. The exception processor sends the error back to the model.
4. The model generates new arguments that are still wrong.
5. The tool runs again and repeats from step 2.

Even if each call finishes quickly, the conversation loop burns tokens, time, quota, and service resources. For tools with side effects, repeated invocations can also produce duplicate actions if the application lacks idempotency.

Not every failure can be fixed by changing arguments. If the caller lacks permissions, a downstream service is down, or the record does not exist, telling the model to "try again" will not solve the root cause.

## 2. Distinguishing Retry Types

Do not lump every retry into a single shared counter. Each retry type has a different actor and stopping condition:

| Type | Who performs it? | Example | How to bound |
| --- | --- | --- | --- |
| Model correction | Model produces a new tool call after receiving validation feedback | Fixing `orderId` or date format | Per-tool correction attempts and total tool calls per turn |
| Tool loop | `ToolCallingAdvisor` or application loop calling model and tools across turns | Model sequentially invokes search then lookup | Max rounds, tool call counts, deadline, and token budget |
| Infrastructure retry | Application/service re-invokes a dependency | HTTP 503, transient timeout | Backoff, jitter, timeout, and idempotency |
| LLM request retry | Client retries provider when chat request fails transiently | Connection drop or provider rate limit | HTTP client retry policy, deadline, and quota |

Model correction should apply only to fixable input errors. Infrastructure retries must be managed by the application because the application knows whether the operation is idempotent and when the dependency recovers. Never ask the model to repeat tool calls as a substitute for HTTP client or service retry policies.

## 3. Classify Errors Before Deciding the Response

Before sending an error to the model, determine whether it can be fixed via arguments or needs caller/application handling:

| Error type | Examples | Should send feedback for the model to fix? |
| --- | --- | --- |
| Input validation | `orderId` wrong format, `pageSize` out of bounds | Yes, if you can state the invalid field and valid rule |
| Missing user information | Missing delivery date or customer ID | Do not invite the model to fabricate; ask the user |
| Business rejection | Order already closed, cannot cancel | Usually no; return business outcome or require a different action |
| Not found | No matching order exists | Return `NOT_FOUND` if caller is allowed to know; do not repeat same query |
| Authentication/authorization | Session expired, caller lacks permission | Throw to caller or return generic error; never let model probe permissions |
| Dependency transient | Timeout, 429, 503 | Retry in service with bounds; do not ask model to loop |
| Internal failure | Unexpected null, serialization failure, misconfiguration | Throw to caller; model should receive only a generic notice if workflow allows |

An input error is fixable only when the schema and context provide enough information to correct it. If data only the user knows is missing, the response should ask for the missing input rather than encouraging the model to guess.

## 4. How Does Spring AI Handle Tool Errors?

When a callback fails during execution, Spring AI represents the error using `ToolExecutionException`. `ToolExecutionExceptionProcessor` decides between two paths:

- Return a normalized error string for the framework to place in the tool response sent to the model.
- Throw an exception to the caller for the application to handle.

With the Spring Boot starter, `DefaultToolExecutionExceptionProcessor` is typically auto-configured. Its default behavior is critical: messages from `RuntimeException` are sent back to the model; checked exceptions and `Error` are thrown to the caller. Consequently, an `IllegalArgumentException` whose message contains SQL, internal URLs, or secret values can be injected straight into the conversation.

You can configure the default to throw errors to the caller:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

When this property is enabled, tool errors are thrown to the application instead of being turned into messages for the model to self-correct. This fits when failing fast or when no error type is safe to send back to the model. If you want to allow fixing certain input errors, use a custom `ToolExecutionExceptionProcessor` to expose only a narrow set of recoverable errors and throw everything else.

## 5. Designing Safe, Structured Input Errors

Do not use exception messages as the contract between tool and model. Create a small error structure carrying only a stable code, brief guidance, and the fields needing correction:

```java
import java.util.List;

public record ToolInputError(
        String status,
        String code,
        String message,
        List<String> fields,
        boolean correctionAllowed) {
}
```

Example of a correctable response:

```json
{
  "status": "ERROR",
  "code": "INVALID_ORDER_ID",
  "message": "orderId must match ORD- followed by 6 digits.",
  "fields": ["orderId"],
  "correctionAllowed": true
}
```

The response names only the field and rule, without echoing the value the model sent. Never include raw arguments, stack traces, exception class names, SQL, or header contents in the response. `correctionAllowed` is a hint to the model; the application's counters are what actually stop retries.

For uncorrectable errors, never return `correctionAllowed=true`. For permission or internal errors, generally do not send error details to the model; throw to the caller instead.

## 6. Store Only Safe Information in Exceptions

Never construct exceptions by concatenating raw input or infrastructure details into the message:

```java
// Unsafe: message may be sent back to the model or written to logs.
throw new IllegalArgumentException(
        "Invalid orderId=" + orderId + " for database " + jdbcUrl);

// Better: exception carries only a controlled code and field names.
throw new CorrectableToolInputException(
        "INVALID_ORDER_ID", List.of("orderId"));
```

Dedicated exception declaration:

```java
import java.util.List;

public final class CorrectableToolInputException extends RuntimeException {

    private final String code;
    private final List<String> fields;

    public CorrectableToolInputException(String code, List<String> fields) {
        super(code); // Contains no raw arguments or secrets.
        this.code = code;
        this.fields = List.copyOf(fields);
    }

    public String code() {
        return code;
    }

    public List<String> fields() {
        return fields;
    }
}
```

Example using the exception in a tool method:

```java
import java.util.List;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
@Tool(description = "Look up order status by order ID.")
public OrderStatus lookupOrder(
        @ToolParam(description = "Order ID formatted as ORD- followed by 6 digits") String orderId) {

    if (orderId == null || !ORDER_ID_PATTERN.matcher(orderId).matches()) {
        throw new CorrectableToolInputException(
                "INVALID_ORDER_ID", List.of("orderId"));
    }

    return orderService.findStatus(orderId)
            .orElseThrow(() -> new OrderNotFoundException("ORDER_NOT_FOUND"));
}
```

`ORDER_ID_PATTERN`, `OrderStatus`, `orderService`, and `OrderNotFoundException` are application types/components. The example focuses on throwing the correction exception with only a controlled code and field names, without concatenating `orderId` into the message.

`OrderNotFoundException` is a separate business error; depending on privacy policy, the tool can return a `NOT_FOUND` result or let the caller handle it. Never disguise it as a format error so the model tries guessing random order IDs.

Messages are not the only way data leaks. Cause chains, `getLocalizedMessage()`, `toString()`, SQL exceptions, HTTP client exceptions, and stack traces can also contain sensitive information. Never serialize or return raw exceptions in tool results.

## 7. Custom ToolExecutionExceptionProcessor

The processor should use an allowlist: only `CorrectableToolInputException` becomes structured feedback; all other errors are thrown to the caller. Never read `exception.getMessage()` or `cause.getMessage()` to build responses.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ToolErrorConfiguration {

    @Bean
    ToolExecutionExceptionProcessor safeToolErrorProcessor(
            ObjectMapper objectMapper) {

        return exception -> {
            Throwable cause = exception.getCause();

            if (cause instanceof CorrectableToolInputException invalidInput) {
                ToolInputError safeError = new ToolInputError(
                        "ERROR",
                        invalidInput.code(),
                        "Some arguments have an invalid format. Please fix the listed fields.",
                        invalidInput.fields(),
                        true);

                try {
                    return objectMapper.writeValueAsString(safeError);
                }
                catch (JsonProcessingException serializationFailure) {
                    // Do not pass serialization failures or internal causes to the model.
                    throw exception;
                }
            }

            // Auth, authorization, dependency, and internal errors are handled by the caller.
            throw exception;
        };
    }
}
```

This example uses `ToolExecutionException.getCause()` to classify the failure. If a tool implements `ToolCallback` directly, it must throw `ToolExecutionException` with the corresponding `ToolDefinition` and cause on failure so the processor receives the expected contract.

Never use a catch-all branch like `return exception.getCause().getMessage()`. A valid Java-layer exception does not mean its message is safe to place in a conversation.

### When Should You Throw Instead of Returning Feedback?

- `AccessDeniedException` or authentication failures: throw to caller; do not reveal whether the resource exists.
- OAuth2 `ClientAuthorizationException`: preserve rethrow behavior if the app needs the refresh/authorization flow.
- Timeouts, 429, 503, or database errors: let the service retry policy handle them; if retries exhaust, the caller receives a generic error.
- Programming or configuration bugs: throw to caller, log with an error ID, and handle at the application layer.
- Correctable input errors: return only safe feedback and only within the remaining correction budget.

## 8. Limiting Tool Call Counts in Spring AI 2.x

Since Spring AI 2.0.1, `DefaultToolCallingManager` supports limiting how many times each tool is called and the total tool calls in a turn. Current documentation specifies defaults of 40 calls per tool and 150 total calls. These defaults guard against runaway loops at the framework level, but are usually far too generous when the goal is simply letting the model fix arguments once.

You can configure lower limits when building the manager:

```java
import org.springframework.ai.model.tool.ToolCallLimitBehavior;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;

@Bean
ToolCallingManager toolCallingManager(
        ToolExecutionExceptionProcessor safeToolErrorProcessor) {

    return ToolCallingManager.builder()
            .maxCallsPerTool(2)
            .maxCallsPerTool("submit_payment", 1)
            .maxTotalToolCalls(6)
            .onLimitExceeded(ToolCallLimitBehavior.THROW)
            .toolExecutionExceptionProcessor(safeToolErrorProcessor)
            .build();
}
```

This example allows `lookup_order` to be called at most twice in a turn: one initial call and one correction. `submit_payment` can be called only once because it has side effects. Total tool calls in the turn cannot exceed six.

Limits count all tool calls in the turn, not just failed validations. Tune them to the business domain: a search tool may legitimately need multiple calls, whereas a funds-transfer or deletion tool should have a lower cap and separate approval.

`ToolCallLimitBehavior.THROW` throws `ToolCallLimitExceededException` when exceeded so the application halts the flow. `RETURN_ERROR_RESPONSE` skips the over-limit call and sends a limit-exceeded tool response to the model; the model can continue, so this option is not a hard stop without additional bounds.

You can configure limits via properties:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 2
        max-calls-per-tool:
          lookup_order: 2
          submit_payment: 1
        max-total-tool-calls: 6
        on-limit-exceeded: THROW
```

When using a custom `ToolExecutionExceptionProcessor`, the custom bean governs error classification. The `spring.ai.tools.throw-exception-on-error` property describes the default processor's behavior; do not assume it alters the logic of an application-provided processor.

## 9. Spring AI 1.0.x: Bounding the Loop Yourself

In Spring AI 1.0.x, the tool execution loop runs inside `ChatModel` by default. To bound rounds and call counts yourself, set `internalToolExecutionEnabled(false)` and use `ToolCallingManager` in an application-controlled loop.

| Version line | Mechanism |
| --- | --- |
| Spring AI 1.0.x | `internalToolExecutionEnabled(false)` and application-managed counters |
| Spring AI 2.0.1+ | `DefaultToolCallingManager` with `maxCallsPerTool`, `maxTotalToolCalls`, and `ToolCallLimitBehavior` |
| Spring AI 2.x `ChatClient` | `ToolCallingAdvisor` orchestrates the loop; configure `ToolCallingManager` to enforce limits |

Do not assume the 2.0.1+ builder methods `maxCallsPerTool(...)` and `maxTotalToolCalls(...)` exist in 1.0.x. Check your actual dependency version before copying configuration.

```java
import java.util.HashMap;
import java.util.Map;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;

private static final int MAX_ROUNDS = 4;
private static final int MAX_CALLS_PER_TOOL = 2;

String runWithBoundedToolLoop(
        ChatModel chatModel,
        ToolCallingManager manager,
        Prompt initialPrompt,
        ToolCallingChatOptions options) {

    Prompt prompt = initialPrompt;
    Map<String, Integer> callsByTool = new HashMap<>();

    for (int round = 0; round < MAX_ROUNDS; round++) {
        ChatResponse response = chatModel.call(prompt);
        if (!response.hasToolCalls()) {
            return response.getResult().getOutput().getText();
        }

        for (var toolCall : response.getResult().getOutput().getToolCalls()) {
            int count = callsByTool.merge(toolCall.name(), 1, Integer::sum);
            if (count > MAX_CALLS_PER_TOOL) {
                throw new ToolLoopLimitException(toolCall.name());
            }
        }

        ToolExecutionResult result = manager.executeToolCalls(prompt, response);
        if (result.returnDirect()) {
            return directResultMapper.toResponse(result);
        }

        prompt = new Prompt(result.conversationHistory(), options);
    }

    throw new ToolLoopLimitException("MAX_ROUNDS");
}
```

This example demonstrates per-request counters. `ToolLoopLimitException` and `directResultMapper` are application-defined components. When building `options`, register callbacks and disable the internal loop:

```java
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .internalToolExecutionEnabled(false)
        .build();
```

Counters are local variables within a single orchestration call, so call counts never bleed across concurrent requests. If using a manual loop in Spring AI 2.x, also bound rounds and tool calls; when using `ChatClient`, you can disable the automatic `ToolCallingAdvisor` for a request and manage each turn explicitly.

## 10. Do Not Let the Model Retry Infrastructure Failures

When a backend service times out, the application can retry under a bounded policy. For instance, an idempotent GET can retry up to twice with exponential backoff and jitter. For order-creation or payment operations, retry only with an idempotency key and a service guarantee that reusing the key does not duplicate side effects.

Never send detailed errors like `Connection refused to db-prod-03:5432` to the model and ask it to re-invoke the tool. The model cannot fix a database or restore a network link. Once retries expire, throw the error to the caller and return a generic message at the API layer.

Distinguish clearly:

- Internal service retry: same business request, bounded with idempotency policy.
- Model correction: new arguments generated by the model after receiving validation feedback.
- LLM request retry: re-invoking the provider on transport errors, not re-invoking tools.

Counters must be independent and share an overall request deadline. If every layer retries without a combined budget, actual call counts can multiply rapidly.

## 11. Detecting Repeated Identical Arguments

Per-tool call limits are the baseline safeguard. In workflows where the model risks repeating the exact same failing payload, add fingerprint detection:

1. Canonicalize JSON arguments with deterministic key ordering.
2. Compute an HMAC-SHA-256 fingerprint using an application key over `toolName + canonicalArguments`.
3. Compare fingerprints only after the previous call was flagged as a correctable validation error.
4. If the same fingerprint reappears, stop correction and ask the user to supply the missing/correct information.

Do not store raw arguments for comparison and do not write fingerprints to logs unnecessarily. HMAC prevents public hashes of low-entropy values from being reversed. Fingerprinting is only an extra guard; you still need max calls, max rounds, and deadlines.

Do not blindly block every repeated call with the same tool name and arguments. Legitimate read tools may need to be called again to confirm state. Mark a fingerprint as a "bad repeat" only when the prior invocation returned the same validation error category.

## 12. Never Leak Secrets in Errors or Logs

The following data must never appear in tool responses or error messages sent to the model:

- Passwords, API keys, access tokens, refresh tokens, cookies, and Authorization headers.
- Connection strings, internal hostnames, IPs, database/schema names, and internal file paths.
- SQL statements, stack traces, internal class/package names, and system configurations.
- Raw arguments if they contain PII, credentials, or customer data.
- Verbatim responses from third-party services if they might contain secrets.

Responses to the model should use stable codes and messages sufficient to decide the next step. Examples: `INVALID_ARGUMENTS`, `RESOURCE_NOT_AVAILABLE`, `OPERATION_NOT_ALLOWED`, `TEMPORARILY_UNAVAILABLE`.

For authorization, never confirm whether a resource exists if the caller lacks permission to view it. A generic message like "Unable to access the requested resource" is safer than disclosing "the order exists but belongs to another tenant."

Internal logs may need extra diagnostic detail, but require separate policies: mask tokens/PII, restrict access, set proper retention, and attach correlation IDs. Avoid automatically logging entire arguments or `exception.getMessage()`. If stack traces are needed for debugging, ensure exception messages are sanitized and log sinks are protected.

## 13. Protect Tool Results Too, Not Just Exceptions

Even when the exception processor is safe, successful tool results can accidentally contain secrets. Control output at the DTO/projection level before the converter serializes it:

- Return only the fields the model needs, never entities or configuration objects.
- Never return credentials or raw response headers.
- Trim payloads and strip unrelated PII.
- Never place exception contents inside a `message` field of a success DTO.
- Sanitize data from external systems before passing it back to the model.

Tool results typically return to the model to continue the conversation. Thus, the security boundary applies equally to success results, error responses, and metadata.

## 14. Testing Bounded Correction and Redaction

Tests must verify both loop termination and absence of secret leaks:

| Case | What to verify |
| --- | --- |
| Arguments invalid on first attempt | Receives feedback with safe code and field name |
| Model corrects on next attempt | Tool executes successfully within budget |
| Same invalid arguments repeated | Limit exceeded and loop halts |
| Single tool called too many times | `ToolCallLimitExceededException` or application limit error |
| Total tool calls exceed threshold | No additional callbacks execute |
| Exception contains secret sentinel | Sentinel does not appear in tool response |
| Access denied | Error thrown to caller or generic message; resource not disclosed |
| Timeout/503 | Bounded retry in service, no model retry loop |
| Write tool retried | Idempotency prevents duplicate side effects |
| Two concurrent requests | Correction counters are not shared across requests |

Example test verifying the processor does not echo secrets:

```java
@Test
void shouldReturnSafeValidationFeedbackWithoutRawValue() throws Exception {
    String secret = "api-key-SHOULD-NEVER-LEAK";
    CorrectableToolInputException cause =
            new CorrectableToolInputException(
                    "INVALID_ORDER_ID", List.of("orderId"));

    ToolExecutionException exception =
            new ToolExecutionException(toolDefinition, cause);

    String response = safeToolErrorProcessor.process(exception);

    assertThat(response).contains("INVALID_ORDER_ID");
    assertThat(response).contains("orderId");
    assertThat(response).doesNotContain(secret);
    assertThat(response).doesNotContain(cause.getMessage());
}
```

Add loop tests with a mock model: return the same failing tool call repeatedly, verify callback invocations stay within the cap, and assert the final outcome is a limit error rather than continuing to call the model. For custom callbacks, verify they always throw `ToolExecutionException` when execution fails.

An important assertion in loop tests is verifying the callback is never invoked a third time after exhausting a two-attempt budget. Also assert that the model-facing response contains no raw input, exception messages, or secret sentinels.

## 15. Observing Without Leaking Data

Spring AI provides a Micrometer observation for tool calls named `spring.ai.tool`, recording tool name, duration, and tracing context. Including arguments/results as span attributes is optional and disabled by default in current documentation for sensitivity reasons.

Track metrics that contain no secret payloads:

- Validation failure counts by tool and error code.
- Average correction attempts and limit-exceeded rate.
- Tool calls per turn.
- Count of exceptions thrown back to the caller by the processor.
- Rates of timeouts, 429, 5xx, and internal retries.
- Total tool execution time and total request latency.

Attach `requestId` or trace IDs for investigation, but never use raw arguments as metric labels because of high cardinality and potential sensitive data.

## 16. Implementation Checklist

- [ ] Classify validation, business, authorization, transient, and internal errors.
- [ ] Allow model correction only for genuinely fixable input errors.
- [ ] Include stable codes, field names, and rules in feedback; never echo raw arguments.
- [ ] Custom `ToolExecutionExceptionProcessor` uses an allowlist of errors permitted back to the model.
- [ ] Never send `exception.getMessage()`, cause messages, or stack traces to the model.
- [ ] Configure max calls per tool, max total calls, max rounds, and deadlines.
- [ ] Use `THROW` when a hard stop is required upon exceeding tool call limits.
- [ ] On Spring AI 1.0.x, disable internal execution and count rounds/tool calls yourself if hard limits are needed.
- [ ] Retry infrastructure failures in the service with backoff, jitter, and idempotency.
- [ ] Keep auth/authorization and internal errors at the caller boundary.
- [ ] Never store per-request counters in mutable singleton state.
- [ ] Redact secrets/PII in logs and traces; keep arguments/results out of spans by default.
- [ ] Test repeated identical arguments, limit exhaustion, secret sentinels, and retryable side effects.

## References

- [Spring AI 1.0 — Tool Calling: Exception Handling and User-Controlled Execution](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI — Tool Calling: Exception Handling and Tool Call Limits](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [ToolExecutionException API — Spring AI](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionException.html)
- [ToolExecutionExceptionProcessor API — Spring AI](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html)
- [ToolCallLimitBehavior API — Spring AI](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallLimitBehavior.html)
- [DefaultToolCallingManager.Builder API — Spring AI](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.Builder.html)

Argument-correction loops are only helpful when the error is recoverable and the response reveals only necessary information. Give the model a bounded chance to correct, stop on repetition or budget exhaustion, and let the application handle authorization, infrastructure failures, and business retries. A safe exception is not one masked at the UI; it must be designed safely from creation, through the processor, tool response, logs, and tracing.
