# Execution Limits

## Preserving Completed Results When Part of an Execution Turn Is Limited

A single tool-calling turn can request multiple tools. Some tools may have already run successfully before execution hits the call-count limit. In that case, the application must retain completed results, explicitly record which tool was limited, and identify which work has not run yet.

In Spring AI 2.x, `DefaultToolCallingManager` supports per-tool call limits and total tool-call limits within a turn. When using the `THROW` policy, the manager throws `ToolCallLimitExceededException` while still carrying a partial `ToolExecutionResult`. When using `RETURN_ERROR_RESPONSE`, the manager creates a tool response reporting the limit, skips the limit-exceeding call, and continues processing remaining tool calls in the batch.

Execution limits are a safeguard against uncontrolled loops. They do not roll back operations that already ran successfully. Therefore, the application must separate succeeded, failed, limit-skipped, and not-started states; persist structured results; and avoid re-executing completed side effects when resuming or retrying.

### 1. Why can a turn complete only partially?

Suppose the user asks: "Look up the order, check inventory, and send a confirmation email." The model emits three tool calls in the same response:

1. `lookup_order` reads order status.
2. `check_inventory` checks stock quantity.
3. `send_confirmation_email` sends the email.

The application may complete the first two tools, while the third hits the total limit if the turn only had budget left for two calls. Or the model may repeat `check_inventory` multiple times and hit that tool's individual limit before subsequent requests execute.

```mermaid
flowchart TD
    A[Model requests multiple tool calls] --> B[ToolCallingManager checks quota]
    B --> C[lookup_order: succeeded]
    C --> D[check_inventory: succeeded]
    D --> E[send_confirmation_email: quota exceeded]
    E --> F{Policy when quota exceeded}
    F -->|THROW| G[Throw ToolCallLimitExceededException]
    F -->|RETURN_ERROR_RESPONSE| H[Create ToolResponse reporting limit]
    G --> I[Preserve partial ToolExecutionResult]
    H --> J[Continue processing remaining tool calls]
    I --> K[Application stores status of each operation]
    J --> K
```

The two policies serve different purposes. `THROW` stops the batch immediately at the point where the limit is exceeded and returns partial information to the caller. `RETURN_ERROR_RESPONSE` informs the model that one operation was rejected due to quota, then allows the remaining operations in the batch to continue being processed.

### 2. Two types of limits in Spring AI

`DefaultToolCallingManager` has two layers of limits:

| Limit | Purpose | Default in Spring AI 2.0.2 |
| --- | --- | ---: |
| Calls to a single tool in one turn | Prevents the model from repeating the same tool too many times | 40 calls/tool |
| Total tool calls in one turn | Bounds total cost and operation count for the entire turn | 150 calls/turn |

You can configure limits via the builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .maxCallsPerTool(40)
    .maxCallsPerTool("search_orders", 10)
    .excludeToolFromLimit("get_current_time")
    .maxTotalToolCalls(150)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();
```

`maxCallsPerTool(40)` sets the default limit per tool. The overload `maxCallsPerTool("search_orders", 10)` sets a dedicated limit for that tool. `excludeToolFromLimit(...)` exempts a tool from the per-name limit, yet that tool still counts toward the turn's total tool calls. You can use `unlimitedCallsPerTool()` or `unlimitedTotalToolCalls()` to disable a limit type; do so only when an appropriate replacement limit exists at the application layer.

You can configure limits in `application.properties`:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=40
spring.ai.tools.limits.max-calls-per-tool.search_orders=10
spring.ai.tools.limits.excluded-tools=get_current_time
spring.ai.tools.limits.max-total-tool-calls=150
spring.ai.tools.limits.on-limit-exceeded=THROW
```

Tool names in properties must match the names seen by the model in `ToolDefinition`. Values of `-1` disable the corresponding limit. Do not disable the total limit just because one tool needs many calls; configure a per-tool override if that is a valid workload.

### 3. Counters are calculated per user turn

Limits are counted within the current conversation turn, starting from the most recent `UserMessage`. `DefaultToolCallingManager` counts `ToolResponseMessage` instances appearing after that user message. Tool responses from earlier turns do not increment the counter for the new turn.

This has an important consequence for manual orchestration: you must preserve the full history of the current turn when building the next prompt. If the application drops tool responses mid-loop, the manager may no longer have enough data to accurately count calls already used.

Counters are not stored in a mutable field on the manager. They are recalculated from `prompt.getInstructions()` on every execution. Therefore, a single `ToolCallingManager` can be shared across concurrent requests; each request still needs to keep its own separate history.

```text
UserMessage: request order lookup
  AssistantMessage: call lookup_order
  ToolResponseMessage: lookup_order succeeded        -> count 1
  AssistantMessage: call check_inventory
  ToolResponseMessage: check_inventory succeeded     -> count 1

UserMessage: new request
  AssistantMessage: call lookup_order
  ToolResponseMessage: lookup_order succeeded        -> new turn counter starts at 1
```

Do not confuse per-turn limits with per-session or daily limits. If the business requires quotas per tenant, account, day, or token cost, the application must implement a separate counter at the business layer.

### 4. What happens when using `THROW`?

`THROW` is the default behavior. When the manager detects a tool call exceeding a limit, it throws `ToolCallLimitExceededException` and stops processing the batch at that point.

The exception carries:

- `getToolName()`: name of the tool that exceeded its limit; `null` if the turn's total limit was exceeded.
- `getLimit()`: maximum call count that was reached.
- `getPartialToolExecutionResult()`: partial execution result, containing previously completed tool responses and a synthetic tool response reporting the limited call.
- `buildGeneration()`: creates a `Generation` representing the turn stopped by the limit.

Already-succeeded results are retained inside the partial `ToolExecutionResult`. The manager does not discard them simply because a later tool call exceeded a limit.

```java
try {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, chatResponse);

    prompt = new Prompt(result.conversationHistory(), chatOptions);
    chatResponse = chatModel.call(prompt);
}
catch (ToolCallLimitExceededException ex) {
    ToolExecutionResult partial = ex.getPartialToolExecutionResult();

    executionStore.recordLimitExceeded(
        ex.getToolName(),
        ex.getLimit(),
        partial.conversationHistory());

    // Pass state and completed results to the application layer.
    return buildPartialOutcome(partial, ex);
}
```

`executionStore` and `buildPartialOutcome` are application-defined components. This example illustrates that the caller needs to retain the partial result and limit details before ending the request.

Do not automatically send `partial.conversationHistory()` back to the model as though the batch had finished cleanly. When `THROW` stops mid-way through a response containing multiple tool calls, tool calls after the limit-breach point may not have been executed. Inspect the original call list and each call's outcome, record unexecuted operations, and then decide on a controlled new continuation turn.

### 5. How does `ToolCallingAdvisor` preserve partial results?

When using `ChatClient`, `ToolCallingAdvisor` owns the loop. If `DefaultToolCallingManager` throws `ToolCallLimitExceededException`, the advisor catches the exception and returns a final response representing the limit breach.

This response contains a single `Generation` created via `ex.buildGeneration()`. The generation's content is the limit-exceeded message. Tool responses that succeeded earlier are placed in metadata under the key `ToolCallLimitExceededException.METADATA_PARTIAL_TOOL_RESPONSES`.

Spring AI uses a single generation to prevent callers reading `getResult()` or the first generation from mistaking a successful tool result for an alternative answer replacing the limit error. Partial successes are kept separately in metadata rather than mixed as peer generations alongside the error message.

Example of detecting a response ended due to a limit:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user("Look up the order and send confirmation email.")
    .call()
    .chatClientResponse();

Generation generation = clientResponse.chatResponse().getResult();
ChatGenerationMetadata metadata = generation.getMetadata();

if (ToolCallLimitExceededException.FINISH_REASON.equals(
        metadata.getFinishReason())) {

    @SuppressWarnings("unchecked")
    List<ToolResponseMessage.ToolResponse> partialResponses =
        metadata.get(ToolCallLimitExceededException.METADATA_PARTIAL_TOOL_RESPONSES);

    if (partialResponses != null && !partialResponses.isEmpty()) {
        executionStore.recordPartialResponses(partialResponses);
    }
}
```

`ChatGenerationMetadata.get(key)` returns the metadata value for a key. When reading aggregate metadata, check that the key exists and handle missing data. Do not just read `generation.getOutput().getText()` and ignore `partialToolResponses`, or the caller will only see the limit-exceeded message and miss completed results.

### 6. Distinguishing succeeded results, limit errors, and unexecuted operations

A batch can contain multiple states. The application should track state per tool call rather than storing only a single `success` flag for the whole turn.

| Status | Meaning | Example |
| --- | --- | --- |
| `SUCCEEDED` | Callback ran and returned a valid result | Order lookup returned shipping status |
| `FAILED` | Callback ran but failed | Inventory service timed out |
| `SKIPPED_LIMIT` | Manager did not call the callback because quota was exceeded | `send_confirmation_email` rejected due to limit |
| `NOT_STARTED` | Batch stopped before reaching this tool call | Tool call positioned after the limit-exceeding call under `THROW` |
| `PENDING_CONFIRMATION` | User permission required before running | Refund or order cancellation needs confirmation |

Example execution table:

| Tool call ID | Tool | Status | Outcome |
| --- | --- | --- | --- |
| `call-01` | `lookup_order` | `SUCCEEDED` | Order is in transit |
| `call-02` | `check_inventory` | `SUCCEEDED` | 4 items in stock |
| `call-03` | `send_confirmation_email` | `SKIPPED_LIMIT` | Reached email sending limit in turn |
| `call-04` | `create_follow_up_task` | `NOT_STARTED` | Batch stopped before calling |

Never interpret `SKIPPED_LIMIT` or `NOT_STARTED` as `FAILED` if the callback never ran. Likewise, never interpret the whole turn as succeeded just because some tools succeeded.

### 7. Using `RETURN_ERROR_RESPONSE` to let the model continue

If you want the model to see the limit and keep processing remaining tools, configure:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .maxCallsPerTool(40)
    .maxTotalToolCalls(150)
    .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
    .build();
```

When a tool call exceeds a limit, the manager:

1. Does not invoke the limit-exceeding callback.
2. Creates a `ToolResponseMessage.ToolResponse` containing the limit message for that tool call.
3. Continues processing remaining tool calls in the same batch.
4. Returns `ToolExecutionResult` normally to the caller.

The application can continue the loop with the updated history:

```java
ToolExecutionResult result =
    toolCallingManager.executeToolCalls(prompt, chatResponse);

prompt = new Prompt(result.conversationHistory(), chatOptions);
chatResponse = chatModel.call(prompt);
```

The model will see the limit-reporting tool response and can answer the user or pick another approach. For example, if `search_orders` has hit its limit, the model can explain that no further lookups are possible in the current turn while other independent tools can still be processed.

`RETURN_ERROR_RESPONSE` does not mean raising the limit or retrying the rejected tool. It merely turns the limit-exceeding call into an error tool response so the conversation loop can proceed. Remaining tool calls must still obey their respective limits.

You can configure the property:

```properties
spring.ai.tools.limits.on-limit-exceeded=RETURN_ERROR_RESPONSE
```

For code calling `ToolCallingManager.executeToolCalls(...)` directly, `RETURN_ERROR_RESPONSE` is especially useful because there is no outer `ToolCallingAdvisor` to catch exceptions and build a final response for the caller.

### 8. Choosing `THROW` or `RETURN_ERROR_RESPONSE`?

| Criterion | `THROW` | `RETURN_ERROR_RESPONSE` |
| --- | --- | --- |
| When limit is hit | Throws exception and stops batch immediately | Creates error tool response and continues batch |
| Previously completed results | Present in partial `ToolExecutionResult` and metadata | Present normally in conversation history |
| Limit-exceeding tool call | Has error response in partial result | Skipped and has error response |
| Subsequent tool calls in same batch | Not processed after stop point | Still evaluated and executed if quota remains |
| `ChatClient` loop behavior | Advisor returns final limit-breach response | Model receives tool error and can continue |
| Best suited for | Explicit stop so the app handles partial state | Letting the model adapt when one tool is limited |

Choose `THROW` when hitting a limit requires an application-layer decision, such as requesting confirmation, displaying partial status, or routing to a compensation workflow. Choose `RETURN_ERROR_RESPONSE` when the model can handle missing one result and continue with remaining tools.

Do not choose a policy merely to avoid exceptions. Look at which operations have already run, which remain, whether side effects exist, and what level of detail users must be informed about.

### 9. Limits do not roll back completed operations

Tool-call limits are an orchestration mechanism. They do not open a transaction spanning the whole batch and do not undo operations that have already executed.

For example, `update_shipping_address` updated the address successfully, and then `send_customer_notification` hit the limit. The new address remains persisted in the business system. If the application retries the entire batch, `update_shipping_address` may run a second time.

To avoid duplicate side effects, design callbacks to be idempotent whenever possible:

- Accept an application-generated operation ID and store it alongside the result.
- Check the operation ID before executing the operation again.
- Record statuses `RUNNING`, `SUCCEEDED`, `FAILED`, or `SKIPPED_LIMIT`.
- Use transactions for individual business operations requiring atomicity.
- For external side effects such as sending emails or payments, use idempotency keys and the outbox/inbox pattern where supported.
- Retry only operations confirmed as unexecuted or failed per retry policy; never blindly retry the whole batch.

Tool call IDs help correlate results with model-emitted requests. However, model-generated IDs can differ across model retries. For side effects, use an application-managed operation ID or business command ID as a stable idempotency key.

### 10. Keeping an execution ledger for partial recovery

A practical implementation records each tool invocation in an execution ledger. The ledger lets the application know which operations completed even if the HTTP request drops or the process stops after some callbacks.

Example record structure:

| Field | Purpose |
| --- | --- |
| `conversationId` | Associates with the conversation |
| `turnId` | Identifies the current user turn |
| `toolCallId` | Links to the model's tool call |
| `toolName` | Requested tool name |
| `operationId` | Application-generated idempotency key |
| `status` | `RUNNING`, `SUCCEEDED`, `FAILED`, `SKIPPED_LIMIT`, `NOT_STARTED` |
| `resultReference` | Reference to the persisted structured result |
| `startedAt`, `completedAt` | Execution timestamps |
| `limitType`, `limitValue` | Limit type and value if blocked |

State transition flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: start callback
    RUNNING --> SUCCEEDED: result committed
    RUNNING --> FAILED: callback error
    PENDING --> SKIPPED_LIMIT: limit exceeded before run
    PENDING --> NOT_STARTED: batch stopped before reaching call
    FAILED --> RUNNING: controlled retry
    SUCCEEDED --> [*]
    SKIPPED_LIMIT --> [*]
    NOT_STARTED --> [*]
```

The ledger should store raw results or references to results in the business system. Do not store only the model's final answer, because the summary might omit a result or misstate execution status.

### 11. Producing a partial response for the user

When part of the operations succeeded, the application should clearly communicate what completed and what was limited. For example:

> Looked up order ORD-2048 and confirmed 4 items in stock. The system has not sent the confirmation email because this turn reached the execution limit. You can request sending the email in a new turn.

Such responses must rely on verified execution ledger entries or partial tool responses. Do not ask the model to infer which tools ran from a generic error message.

If using `ToolCallingAdvisor` with `THROW`, the final response contains the limit message and metadata holds previously succeeded tool responses. The application can use that metadata to construct detailed status. If using `RETURN_ERROR_RESPONSE`, the model receives the tool error and can generate a final answer; the application should still pull business state from the ledger when accuracy is critical.

### 12. Continuing in a new turn without duplicate execution

After a turn is limited, the application can open a new turn once partial results have been handled. Before sending a new prompt:

1. Read `SUCCEEDED` records and keep their results intact.
2. Identify `SKIPPED_LIMIT` and `NOT_STARTED` operations.
3. Check whether any `RUNNING` operations were abandoned due to timeout or process crash.
4. Check idempotency before retrying side effects.
5. Construct a continuation request containing only the remaining necessary operations.
6. Start the new turn with fresh limits per application policy.

For example, if order lookup and inventory check succeeded, the next turn only needs to request sending the email. Do not ask the model to re-invoke the two completed read tools unless data needs refreshing.

Limits are recalculated from the latest `UserMessage`. Creating a new turn grants the new turn its own tool budget, but does not mean operations that succeeded in the previous turn are erased or allowed to run again unchecked.

### 13. Combining with `returnDirect`

`returnDirect` and tool-call limits solve two different problems:

- `returnDirect` determines whether to send the tool result back to the model or return it directly to the caller.
- Tool-call limits determine whether a callback is allowed to execute again within the current turn.

If a batch has a succeeding tool call and then another call exceeds a limit, `returnDirect` does not bypass the limit and does not roll back earlier results. With `THROW`, the caller still needs to handle `ToolCallLimitExceededException` and partial results. With `RETURN_ERROR_RESPONSE`, the manager returns a tool response for the limited call and processes remaining calls under the limits.

Do not treat a partial result as a complete direct result if the batch was halted by a limit. Check the limit-breach state separately before returning results to the client.

### 14. Testing partial result preservation

Tests must demonstrate that completed results remain intact after a limit is hit and that the limit-exceeding tool is never invoked.

**Testing limit configuration:**

- Per-tool limit is enforced accurately.
- Total limit applies across all tools.
- A tool excluded from its per-tool limit still counts toward the total limit.
- Counter resets at a new `UserMessage`.
- Counter is not lost as the loop continues with full history.

**Testing `THROW`:**

- Callbacks succeeding before the limit-breach point are retained in the partial result.
- The limit-exceeding tool is not invoked.
- The exception provides the exact tool name and limit; `toolName` is `null` if the total limit was exceeded.
- The partial result contains the limit message and prior successful results.
- `ToolCallingAdvisor` returns a single generation with the exception's finish reason.
- Partial responses appear under metadata key `METADATA_PARTIAL_TOOL_RESPONSES`.

**Testing `RETURN_ERROR_RESPONSE`:**

- The limit-exceeding tool is skipped.
- A limit-reporting tool response is created.
- Remaining tool calls in the batch are still evaluated.
- The model receives the error tool response and can produce a final answer.

**Testing business durability:**

- Completed side effects do not run a second time on retry.
- Unexecuted tool calls are distinguished from failed tool calls.
- The execution ledger recovers state after timeouts or process restarts.
- What the user sees accurately reflects partial success.

Example test for the manager where one callback succeeds before hitting the limit:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(1)
    .maxTotalToolCalls(10)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();

assertThatThrownBy(() -> manager.executeToolCalls(prompt, responseWithRepeatedToolCalls))
    .isInstanceOf(ToolCallLimitExceededException.class)
    .satisfies(error -> {
        ToolCallLimitExceededException limitError =
            (ToolCallLimitExceededException) error;

        assertThat(limitError.getToolName()).isEqualTo("lookup_order");
        assertThat(limitError.getLimit()).isEqualTo(1);
        assertThat(limitError.getPartialToolExecutionResult().conversationHistory())
            .isNotEmpty();
    });
```

This test is an illustrative skeleton; `prompt` and `responseWithRepeatedToolCalls` should be constructed so the current turn's history has no prior tool responses while the response contains enough calls to exceed the limit. Test callbacks separately to verify actual invocation counts and persisted outcomes.

### 15. Observing and operating limits

Monitor limits at both the tool and turn levels:

- Call counts per tool and per turn.
- Count of per-tool and total limit hits.
- Number of callbacks that succeeded before a turn stopped.
- Number of tool calls marked `SKIPPED_LIMIT` or `NOT_STARTED`.
- Execution duration and error rate per tool.
- Retry counts, idempotency hits, and operations needing compensation.

Spring AI provides a Micrometer observation for tool execution under `spring.ai.tool`, including tool name and execution duration. You can enable DEBUG logging for diagnostics:

```properties
logging.level.org.springframework.ai=DEBUG
```

Do not log full arguments or results if they contain personal data, tokens, or sensitive business details. Use request IDs, tool call IDs, operation IDs, and statuses for tracing.

### 16. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading only the limit message and ignoring partial metadata | Completed results are lost from the caller's perspective | Read `getPartialToolExecutionResult()` or `METADATA_PARTIAL_TOOL_RESPONSES` |
| Treating a limit breach as a rollback | System still retains executed side effects | Keep a ledger and design compensation/idempotency |
| Retrying the entire batch | Causes duplicate transactions, emails, or updates | Retry only unexecuted or idempotent operations |
| Using `THROW` yet sending partial history straight back to the model | May lack tool responses for unprocessed calls | Reconcile original calls, finish or reject remaining calls before continuing |
| Using `RETURN_ERROR_RESPONSE` without checking final state | Model may inaccurately describe completed operations | Reconcile against the execution ledger |
| Trimming tool responses from the current turn | Counter may no longer reflect calls already spent | Preserve full history from the latest `UserMessage` |
| Disabling all limits to avoid errors | Loops can spike cost or run unbounded | Tune per-tool and total limits to the workload |

### 17. Procedure when hitting a limit

1. Identify the limit type: per-tool or total-per-turn.
2. Collect completed tool responses and their corresponding tool call IDs.
3. Record the status of the limit-exceeding call and unstarted calls.
4. Keep committed business results intact; never assume rollback.
5. Choose `THROW` if the application must stop to process partial outcomes, or `RETURN_ERROR_RESPONSE` if the model can safely continue.
6. When retrying or resuming, use an operation ID/idempotency key to prevent duplicate side effects.
7. Return a response to the user with a clear partial-success status.
8. Monitor limit metrics to adjust thresholds based on operational data.

Tool-call limits protect the application from overly long loops and over-budget operations. `ToolCallLimitExceededException` together with the partial `ToolExecutionResult` preserves what already completed before the batch stopped. When choosing `RETURN_ERROR_RESPONSE`, the model can recognize the limited tool and proceed with remaining tools. In both cases, the application must still persist business outcomes, distinguish unexecuted operations from failed ones, and ensure retries do not execute side effects a second time.

### References

- [Spring AI 2.0.2 Reference — Tool Calling and Tool Call Limits](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0.2 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.0.2 API — ToolCallLimitExceededException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/tool/ToolCallLimitExceededException.html)
- [Spring AI 2.0.2 API — ToolCallLimitBehavior](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/tool/ToolCallLimitBehavior.html)
- [Spring AI 2.0.2 API — ToolExecutionResult](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/tool/ToolExecutionResult.html)

Default values and APIs in this lesson are based on Spring AI 2.0.2. `ToolCallLimitExceededException` and `ToolCallLimitBehavior` were introduced in 2.0.1. Always verify against your application's exact dependency version before applying properties or builder options.
