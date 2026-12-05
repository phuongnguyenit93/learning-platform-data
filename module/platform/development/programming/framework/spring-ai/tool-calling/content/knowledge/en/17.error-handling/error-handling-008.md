# Handling Multiple Tools When One Tool Fails

A single model response can contain multiple tool calls in the same turn. For example, when a user asks for an order overview, the model may request shipping status, inventory, and payment details. If one tool fails, the application must decide whether the remaining tools should continue or the entire turn must stop.

Spring AI 2.x provides `ToolExecutionExceptionProcessor` to decide how callback-thrown errors are handled: convert the error into a tool response sent back to the model, or throw the error to the caller. With the default processor, a `RuntimeException` message is returned to the model, while checked exceptions and `Error` are thrown. Consequently, a callback error processed into an error message allows the manager to proceed with the remaining tool calls in the same batch.

Another important point: the model can emit multiple tool calls in one response, but that does not mean the application executes them concurrently. `DefaultToolCallingManager` iterates through the tool call list sequentially and invokes each callback one by one. The model/provider's `parallelToolCalls` flag controls whether the model can return multiple calls in one response; it does not automatically turn application-side callback execution into concurrent execution.

In the `SPRING_AI_TOOL_CALLING` module, the application is responsible for coordinating multiple tool calls, classifying errors, preserving successful results, bounding retries, and protecting side effects. This lesson focuses on choosing between continue-on-error and fail-fast policies, returning structured errors to the model, and testing partial success.

After this lesson, you will be able to:

- Distinguish a callback error from tool configuration or resolution errors.
- Understand when `ToolExecutionExceptionProcessor` allows a batch to continue and when an error halts it.
- Choose between continue-on-error and fail-fast based on business semantics.
- Return safe, coded, actionable errors to the model.
- Retry transient failures without unintentionally repeating side effects.
- Distinguish multiple tool calls in one response from application-side parallel execution.
- Test partial success, whole-batch failures, and call-count limits.

## 1. Scenario: Multiple Tools, One Tool Fails

Suppose an assistant supports customer service agents. To answer "Where is order ORD-104 and is there enough stock to ship?", the model may request three tools:

1. `get_order_status`: look up order status.
2. `get_inventory`: check inventory quantity.
3. `get_payment_status`: check payment status.

The outcomes might be:

| Tool | Outcome | Meaning |
|---|---|---|
| `get_order_status` | Succeeded | Order is awaiting shipment |
| `get_inventory` | Timed out | Inventory could not be verified |
| `get_payment_status` | Succeeded | Payment is complete |

The application should preserve the two available results, represent the inventory failure honestly, and decide whether to continue the conversation or halt for the caller to handle. You should not discard all successful results just because one tool was unreachable.

However, not every workflow should proceed. If a failed tool call invalidates a precondition for subsequent operations — for instance, authorization failed to verify while another tool could write data — the application must stop before causing side effects.

## 2. Multi-Tool-Call Processing Loop

With `ChatClient`, `ToolCallingAdvisor` receives the model's response and hands tool calls to `ToolCallingManager`. The manager resolves callbacks, executes them, and creates a `ToolResponseMessage` containing results keyed by each tool call ID. The advisor appends tool responses to the conversation history and invokes the model again.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant M as Model
    participant A as ToolCallingAdvisor
    participant T as ToolCallingManager
    participant C1 as Callback A
    participant C2 as Callback B
    participant C3 as Callback C

    U->>A: Query needing multiple data sources
    A->>M: Prompt + tool definitions
    M-->>A: ToolCall A, B, C
    A->>T: executeToolCalls(...)
    T->>C1: call(arguments A)
    C1-->>T: Succeeded
    T->>C2: call(arguments B)
    C2--xT: ToolExecutionException
    T->>T: ToolExecutionExceptionProcessor
    T-->>T: Error ToolResponse if processor returns message
    T->>C3: call(arguments C)
    C3-->>T: Succeeded
    T-->>A: ToolResponse A, B, C
    A->>M: Updated conversation history
    M-->>A: Final answer or next request
    A-->>U: Result
```

When the processor converts an exception into a string, the manager can attach an error response for the failed tool call and continue iterating. If the processor throws an exception outward, the current execution flow ends and callbacks after that error are not invoked.

## 3. Multiple Tool Calls Do Not Mean Parallel Execution

The model can return multiple tool calls in one assistant message. In `DefaultToolCallingManager`, this list is traversed in order and callbacks are invoked sequentially. Thus, if three callbacks take 1, 2, and 3 seconds respectively, total latency can approach the sum of all three.

| Concept | What does it control? |
|---|---|
| Model `parallelToolCalls` | Permits the model to propose multiple tool calls in a single response |
| `DefaultToolCallingManager` | Executes callbacks sequentially in list order |
| Application-built concurrent execution | Runs independent tasks on an executor or custom orchestrator |

Do not enable `parallelToolCalls(true)` expecting callbacks to run concurrently on their own. When operations depend on one another, sequential execution also keeps business ordering clear. If concurrency is required, the application must explicitly design thread bounds, timeouts, result ordering, and error isolation.

## 4. Three Error Categories to Distinguish

Not every error occurring during tool calling passes through `ToolExecutionExceptionProcessor`.

| Error layer | Examples | Handling |
|---|---|---|
| Error inside callback | Service timeout, external API failure, business rule rejection | Callback raises `ToolExecutionException`; processor converts to error response or throws |
| Resolution/configuration error | Callback not found, wrong tool name, invalid schema or arguments before callback invocation | May throw directly from manager; does not go through processor by default |
| Orchestration/model error | Model timeout, provider failure, advisor error, or response construction error | Handled at model-call/orchestrator layer; not treated as a single callback failure |

`ToolExecutionExceptionProcessor` handles execution failures wrapped in `ToolExecutionException`. When implementing `ToolCallback` yourself, throw `ToolExecutionException` when the callback fails so the framework can apply the processor. Do not expect every `IllegalStateException` from a resolver or pre-callback error to turn into a tool response automatically.

## 5. Behavior of the Default Processor

Spring AI provides `DefaultToolExecutionExceptionProcessor`. Default behavior:

- If the callback failure is a `RuntimeException`, the error message is turned into a tool result string sent back to the model.
- Checked exceptions and `Error` are thrown to the caller.
- You can set `spring.ai.tools.throw-exception-on-error=true` to require tool errors to be thrown to the caller for handling.

```properties
spring.ai.tools.throw-exception-on-error=false
```

With the default configuration, a callback throwing `RuntimeException` is wrapped in `ToolExecutionException`; the processor produces an error message and the manager adds it to the tool response list. The manager proceeds to execute subsequent callbacks in the batch. The model receives both successful results and error messages on the next turn.

If enabled:

```properties
spring.ai.tools.throw-exception-on-error=true
```

the processor throws the error to the caller instead of turning it into a message for the model. The current batch stops at that failure; subsequent tool calls do not run. Results prior to the error may not be assembled into a `ToolExecutionResult` to send back to the model. Therefore, when choosing fail-fast, the application needs a way to record side effects and completed results at the business/audit layer.

A custom processor can also throw exceptions. When it does, callback iteration stops at the thrown error. Only errors converted into strings by the processor allow the manager to continue.

## 6. Continue-on-Error: Continue and Report Errors Per Tool

Choose continue-on-error when tools are independent and one failure does not invalidate the other results. For example, a dashboard can still show order and payment status even if the inventory query failed.

An error response should include:

- A stable error code, such as `UPSTREAM_TIMEOUT`.
- Whether retrying is permitted.
- A safe message without stack traces or internal details.
- The tool call still bound to its exact ID so the model knows which request produced the result.

You can standardize error messages in `ToolExecutionExceptionProcessor`:

```java
import org.springframework.ai.tool.execution.ToolExecutionExceptionProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ToolErrorConfiguration {

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
        return exception -> """
            {
              "status": "ERROR",
              "code": "TOOL_EXECUTION_FAILED",
              "retryable": false,
              "message": "The tool could not complete the request. Use other available results if present."
            }
            """;
    }
}
```

This is a template policy returning a safe error to the model. In a production application, classify the exception by internal error type before constructing the payload: timeouts may be retryable, while validation or authorization failures should not be retried automatically. Never pass raw `exception.getMessage()` to the model if the message could contain SQL, internal URLs, tokens, or customer data.

When the processor returns an error string, it does not retry the callback itself. It merely converts the failure into a tool result. The model may decide the next step from that result, but the application must still cap loop iterations and never rely on the model to guarantee retry safety.

## 7. Fail-Fast: Stop the Entire Batch When One Tool Fails

Choose fail-fast when operations have dependencies or when continuing could leave business state inconsistent.

Examples:

- If identity verification failed, do not let a profile-update tool run.
- If order status could not be read, do not execute order cancellation.
- If a credit-limit check failed, do not proceed to create a transaction.
- If the tenant could not be resolved, do not call any service holding tenant data.

You can use `spring.ai.tools.throw-exception-on-error=true`, or a custom processor that throws exceptions for error categories requiring a halt. The caller catches the error at the orchestration layer and returns an appropriate status to the UI/API.

Fail-fast does not automatically roll back operations that already ran earlier. If tool A updated data and tool B failed, stopping tool C does not undo A's changes. To achieve atomicity, group steps inside a transactional business service or design a saga/compensation flow. Never treat a tool batch boundary as a distributed transaction boundary.

## 8. Returning Per-Tool DTO Results When Failure Is a Business Outcome

Not every business rejection requires throwing an exception. For instance, "insufficient inventory" or "order already shipped and cannot be canceled" are normal business outcomes the model can interpret cleanly.

Return a status-bearing DTO:

```java
public record OperationResult(
    String status,
    String code,
    String message,
    Object data
) {
    public static OperationResult success(Object data) {
        return new OperationResult("SUCCESS", "OK", "Operation succeeded.", data);
    }

    public static OperationResult rejected(String code, String message) {
        return new OperationResult("REJECTED", code, message, null);
    }
}
```

Example:

```java
@Tool(description = "Check whether an order can be canceled")
public OperationResult checkCancellation(String orderId) {
    Order order = orderService.findById(orderId);

    if (order == null) {
        return OperationResult.rejected("ORDER_NOT_FOUND", "Order not found.");
    }

    if (order.isShipped()) {
        return OperationResult.rejected(
            "ORDER_ALREADY_SHIPPED",
            "The order has already been handed over to the carrier."
        );
    }

    return OperationResult.success(Map.of("canCancel", true));
}
```

Here, `REJECTED` is a successful business outcome of the tool invocation: the service checked and determined that the operation is disallowed. Reserve exceptions for technical failures or states where the tool cannot fulfill its contract. This distinction keeps the model from confusing "not permitted" with "system failure."

## 9. Error Classification and Retry Policies

Retries must be driven by error category, not by the model wanting to try again. Classify errors as follows:

| Error category | Examples | Retry? | Action |
|---|---|---|---|
| Validation | Missing SKU, malformed date | No | Return input error and ask to fix data |
| Authorization | User lacks permission | No | Stop operation and record denial |
| Not found | Order does not exist | No | Return `NOT_FOUND` business result |
| Conflict | Order already shipped, record version changed | Usually no | Re-read state or require a new decision |
| Transient network | Timeout, connection reset | Bounded | Retry with backoff if operation is safe |
| Rate limit / overload | HTTP 429, 503 | Bounded | Honor `Retry-After`, backoff, and jitter |
| Unknown/internal | Unclassified failure | Do not auto-retry by default | Log and return generic error code |

A retry policy should enforce a maximum attempt count, overall deadline, exponential backoff, and jitter. Set per-call timeouts so one callback does not stall the entire batch indefinitely. Never retry authorization, validation, or business rejections merely because the model requests it.

If using Spring Retry or Resilience4j inside services, designate a single layer responsible for retries. Avoid retrying simultaneously in the service, callback adapter, and conversation loop, as actual execution counts can multiply unexpectedly.

## 10. Idempotency for Tools with Side Effects

When a tool call writes data, sends emails, creates payments, or cancels orders, retries can execute the action twice. A timeout does not prove the server never processed the request; the response may have been lost after the side effect committed.

For retryable operations, use a stable idempotency key:

```java
public record PaymentCommand(
    String orderId,
    BigDecimal amount,
    String idempotencyKey
) {}
```

The service checks the key before creating a new transaction. If the key was already processed, it returns the prior result. Generate keys at the application layer from workflow/request IDs and operation identifiers; do not let the model invent arbitrary keys.

For a batch of multiple tool calls, each action needs its own key. If one tool succeeds and another fails, re-running the batch must recognize that the successful tool already completed so it does not repeat its side effect.

## 11. Preserving Successful Results When One Tool Fails

With continue-on-error, each tool call gets its own tool response. Successful responses carry business payloads; failed responses carry normalized error messages. Once the manager finishes the batch, `ToolCallingAdvisor` appends the responses to the conversation history keyed by tool call ID.

Example payload the model may receive:

```json
{
  "toolResponses": [
    {
      "toolCallId": "call_order",
      "tool": "get_order_status",
      "status": "SUCCESS",
      "data": { "orderStatus": "PROCESSING" }
    },
    {
      "toolCallId": "call_inventory",
      "tool": "get_inventory",
      "status": "ERROR",
      "code": "UPSTREAM_TIMEOUT",
      "retryable": true
    },
    {
      "toolCallId": "call_payment",
      "tool": "get_payment_status",
      "status": "SUCCESS",
      "data": { "paymentStatus": "PAID" }
    }
  ]
}
```

This structure illustrates partial success conceptually; Spring AI builds a `ToolResponseMessage` per tool call rather than requiring a shared JSON envelope like the example. Each callback is responsible for formatting its own output.

When a processor throws an exception outward, the manager may stop before assembling a `ToolResponseMessage` for the batch. Do not assume previously accumulated successful responses will automatically be sent back to the model. If the business requires preserving per-step outcomes, write them to an action ledger or persist results in the service/orchestrator before continuing.

## 12. `ToolCallLimitExceededException` Is a Special Case

`DefaultToolCallingManager` enforces per-tool and total tool call limits within a turn. Current defaults are 40 calls per tool and 150 total calls. When a limit is exceeded with `ToolCallLimitBehavior.THROW`, the manager throws `ToolCallLimitExceededException` containing the partial `ToolExecutionResult` executed in the batch.

`ToolCallingAdvisor` handles this limit exception and returns a final response with a dedicated finish reason; previously succeeded tool responses are preserved in `METADATA_PARTIAL_TOOL_RESPONSES` metadata. This is specific to `ToolCallLimitExceededException`, not a guarantee that every callback exception preserves partial results.

If you want to skip tool calls beyond the limit, append an error `ToolResponse`, and continue the batch, configure `ToolCallLimitBehavior.RETURN_ERROR_RESPONSE`:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(20)
    .maxCallsPerTool("get_inventory", 5)
    .maxTotalToolCalls(60)
    .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
    .build();
```

This limit protects the loop from excessive model tool calls. It does not replace service rate limits, concurrency limits, or per-user budgets.

## 13. When Is Concurrent Execution Needed?

If multiple queries are independent and latency matters, there are two approaches:

1. **Create a composite tool.** A single callback invokes multiple independent services via a bounded executor, collects per-subtask successes and errors, and returns one aggregated DTO. This keeps parallel orchestration inside a controlled business service.
2. **Create a custom `ToolCallingManager`.** Use this when changing how all tool calls in a batch execute. The implementation must preserve tool call IDs, response ordering, `ToolContext`, observations, confirmation, limits, and exception policies.

With a composite tool, the tool method still returns a synchronous DTO. Never declare `CompletableFuture`, `Mono`, or `Flux` as the return type of a `MethodToolCallback`; async/reactive types are not an output schema the model understands. You can use an executor internally and wait for results within a timeout bound:

```java
public record SubtaskResult(
    String name,
    String status,
    String value,
    String errorCode
) {}

public record DashboardResult(List<SubtaskResult> results) {}

@Component
public class DashboardTools {

    private final Executor dashboardExecutor;
    private final AccountService accountService;
    private final InventoryService inventoryService;

    public DashboardTools(
            @Qualifier("dashboardExecutor") Executor dashboardExecutor,
            AccountService accountService,
            InventoryService inventoryService) {
        this.dashboardExecutor = dashboardExecutor;
        this.accountService = accountService;
        this.inventoryService = inventoryService;
    }

    @Tool(description = "Fetch account and inventory overview; each section has its own status")
    public DashboardResult getDashboard(String accountId, String sku) {
        CompletableFuture<SubtaskResult> account = CompletableFuture
            .supplyAsync(() -> accountService.summary(accountId), dashboardExecutor)
            .handle((value, error) -> error == null
                ? new SubtaskResult("account", "SUCCESS", value, null)
                : new SubtaskResult("account", "ERROR", null, "ACCOUNT_UNAVAILABLE"));

        CompletableFuture<SubtaskResult> inventory = CompletableFuture
            .supplyAsync(() -> inventoryService.availableQuantity(sku), dashboardExecutor)
            .handle((value, error) -> error == null
                ? new SubtaskResult("inventory", "SUCCESS", value, null)
                : new SubtaskResult("inventory", "ERROR", null, "INVENTORY_UNAVAILABLE"));

        return new DashboardResult(List.of(account.join(), inventory.join()));
    }
}
```

This example only illustrates isolating errors between two independent queries. In production, use a bounded executor and queue, per-task timeouts, exception classification, proper security context propagation, and avoid putting raw exception messages into results. For write operations or order-dependent steps, do not parallelize solely to reduce latency.

## 14. Custom Managers and Requirements for Parallel Processing

If writing a custom `ToolCallingManager` to run multiple callbacks concurrently, define these rules clearly:

- **Bounded concurrency:** use a bounded executor; never spawn an unbounded thread per tool call.
- **Per-call isolation:** one callback failure must not discard other callbacks' results if the policy is collect-all.
- **Stable mapping:** preserve `toolCallId` and map each response accurately to its corresponding request.
- **Ordering:** emit responses in the original tool call order if the provider/model requires deterministic ordering.
- **Timeout/cancellation:** bound duration and define cancellation of remaining tasks on fail-fast.
- **Context propagation:** propagate `ToolContext`, security context, and tracing context properly; never share mutable request state across threads.
- **Side effects:** parallelize only when operations are independent, idempotent, or properly coordinated.
- **Framework behavior:** preserve confirmation policies, call limits, resolvers, exception processors, `returnDirect`, and Micrometer observations.

Do not copy the entire `DefaultToolCallingManager` merely for speed without measured requirements. A composite tool is usually simpler when only one group of services needs fan-out; a custom manager fits when concurrency is a global policy across all tool execution.

## 15. `returnDirect` When a Batch Has Multiple Tools

Normally, tool results go back to the model for synthesis. `returnDirect = true` allows returning tool results directly to the caller. With multiple tool calls in a single response, Spring AI applies `returnDirect` only when every tool in the batch enables this metadata. If any tool disables it, the batch results are sent back to the model.

When using continue-on-error, verify final output under your actual policy. Do not rely on `returnDirect` to hide a tool failure or assume that enabling the flag on one callback terminates the whole batch.

## 16. Per-Tool Error Logging and Observability

Spring AI emits a Micrometer observation for tool calls named `spring.ai.tool`. Track at minimum:

- Tool name and tool call ID.
- Execution duration and success/error status.
- Classified error code and retryability.
- Request/workflow correlation ID.
- Counts of succeeded, failed, and skipped callbacks in a batch.
- Retry counts and wait durations.

Do not log full arguments/results by default if they contain personal data, tokens, or internal details. Enable tool-content inclusion only after evaluating data sensitivity, trace access controls, and retention periods.

## 17. Testing Multiple Tools When One Fails

Tests must verify both exception policy and execution ordering.

| Case | Expected outcome |
|---|---|
| Tool A succeeds, B throws `RuntimeException`, C succeeds; default processor | A and C both run; B produces an error tool response |
| Tool A succeeds, B throws checked exception | Default processor throws error; batch stops before C |
| Tool A succeeds, B fails; `throw-exception-on-error=true` | Caller receives exception; C does not run |
| Custom processor returns error string | Error response is created and manager continues in order |
| Custom processor throws exception | Batch stops at the failed tool |
| Tool name does not exist | Manager reports resolution error; not treated as a retryable callback failure |
| Tool A writes data, B fails | Verify action ledger and idempotency; do not assume A is rolled back |
| Retry timeout | Retries are bounded and side effects do not duplicate |
| Multiple independent calls via composite tool | One subtask failure does not erase successful subtask results |
| Tool call limit exceeded | Behavior matches `THROW` or `RETURN_ERROR_RESPONSE` |
| Multiple callbacks with mixed `returnDirect` | Result is direct only when all callbacks in the batch request it |

Example test verifying continue-on-error:

```java
@Test
void continuesWithNextToolWhenRuntimeFailureBecomesToolResponse() {
    ToolExecutionExceptionProcessor processor = exception ->
        "{\"status\":\"ERROR\",\"code\":\"UPSTREAM_FAILED\"}";

    ToolCallingManager manager = managerWith(processor, callbacks);
    ChatResponse response = responseWithToolCalls(
        call("call_a", "get_order_status"),
        call("call_b", "get_inventory"),
        call("call_c", "get_payment_status")
    );

    ToolExecutionResult result = manager.executeToolCalls(prompt, response);

    verify(orderCallback).call(anyString(), any());
    verify(inventoryCallback).call(anyString(), any());
    verify(paymentCallback).call(anyString(), any());
    assertThat(result.conversationHistory()).hasAtLeastOneElementOfType(ToolResponseMessage.class);
}
```

The helpers `managerWith`, `responseWithToolCalls`, and `call` are test fixtures, not Spring AI APIs. In integration tests, inspect each `ToolResponse` by tool call ID and content rather than only asserting that a `ToolResponseMessage` exists.

## 18. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| One `RuntimeException` prevents subsequent tools from running | Custom processor throws instead of returning an error message | Choose continue-on-error or fail-fast intentionally |
| `parallelToolCalls` enabled yet callbacks run sequentially | Flag controls the model returning multiple tool calls, not an application executor | Use a composite tool or custom manager if concurrency is needed |
| Successful results lost when batch fails fast | Manager exits before constructing a complete tool response message | Record action results in a ledger; do not rely on partial results unless explicitly supported by the exception |
| Model retries write operations on its own | Error response omits retryability or lacks idempotency | Return clear error codes, cap retries, and use idempotency keys |
| Timeout assumed to mean operation did not run | Server may have committed while response was lost | Look up by idempotency key before re-running |
| Logs leak data | Logging raw arguments or exception messages | Redact and log only necessary error codes/correlation IDs |
| Wrong tool name treated as service error | Confusing resolver failure with callback failure | Classify errors by layer before retrying |

## 19. Key Takeaways

- Multiple tool calls in one response do not mean `DefaultToolCallingManager` executes them concurrently; the manager iterates sequentially.
- `ToolExecutionExceptionProcessor` decides whether a callback error becomes a tool response or an exception to the caller.
- The default processor sends `RuntimeException` messages back to the model; checked exceptions and `Error` are thrown.
- When the processor returns an error string, the manager can continue the remaining tool calls; when the processor throws, the batch stops at that error.
- `spring.ai.tools.throw-exception-on-error=true` selects throwing errors to the caller.
- Business outcomes like `NOT_FOUND` or `REJECTED` should usually be result DTOs; infrastructure errors should have dedicated codes and retryability.
- Retries require bounded backoff, timeouts, and idempotency for side effects.
- `ToolCallLimitExceededException` carries its own partial results; do not generalize that behavior to all exceptions.
- For concurrency, use a composite tool or a custom manager with bounds and error isolation.

When one tool fails in a batch, clearly define what can continue and what must stop. Use the processor to decide how errors are returned, preserve per-tool-call results, classify retries, and protect side effects with idempotency. If concurrent execution is needed, design concurrency on the application side rather than confusing it with the model emitting multiple tool calls in a single response.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI API — ToolExecutionExceptionProcessor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html)
- [Spring AI — DefaultToolCallingManager source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/model/tool/DefaultToolCallingManager.java)
- [Spring AI issue — Sequential execution of multiple tool calls](https://github.com/spring-projects/spring-ai/issues/5195)
