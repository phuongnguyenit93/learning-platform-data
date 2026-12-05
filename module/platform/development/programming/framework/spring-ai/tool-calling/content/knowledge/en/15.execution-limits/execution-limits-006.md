# Choosing Between Throwing an Error or Returning a Message to the Model on Limit Exceeded

Spring AI limits how many times a tool is called within a conversation turn to prevent uncontrolled loops and unexpected cost growth. When a limit is exceeded, the application has two options: **THROW** to stop processing the turn with an error, or **RETURN_ERROR_RESPONSE** to skip the limit-exceeding call and send an error tool result back to the model.

Choose **THROW** when the limit is a hard stop boundary, such as operations with side effects, workflows requiring operator intervention, or cases where the application does not want the model to attempt continuing on its own. Choose **RETURN_ERROR_RESPONSE** when the operation is safe, the error is recoverable, and the model can use remaining data to answer, ask for more information, or select another valid approach.

These two modes only determine how `DefaultToolCallingManager` handles the call that exceeds the limit. They do not change the limit values, do not roll back tools that already ran successfully, and do not replace business authorization checks.

`ToolCallLimitBehavior` and these two options have been available since Spring AI 2.0.1.

## 1. What do tool call limits protect?

A single tool-calling turn can span multiple model rounds. The model may call the same tool multiple times to paginate, perform follow-up searches, or verify results. However, it can also repeat a tool due to misunderstanding state, choosing an ineffective strategy, or failing to recognize it already has enough data.

Spring AI provides two types of limits:

- **Per-tool limit:** how many times a single tool may be called in a turn.
- **Total limit:** the maximum total tool calls across all tools combined in a turn.

Default limits of `DefaultToolCallingManager` in Spring AI 2.1:

| Limit | Default value | Meaning |
| --- | ---: | --- |
| Per tool | 40 | Each tool name can be called at most 40 times in a turn |
| Total across all tools | 150 | All tools combined cannot exceed 150 calls in a turn |
| Behavior when limit exceeded | `THROW` | Throws `ToolCallLimitExceededException` |

The default values are generous enough to support valid tasks such as pagination or multi-step lookups, while still blocking runaway loops. Applications should tune them based on business needs, cost, and risk level of each tool group.

~~~mermaid
flowchart TD
    A[Receive tool call from model] --> B[Count calls in current turn]
    B --> C{Within limits?}
    C -->|Yes| D[Execute ToolCallback]
    C -->|No| E{onLimitExceeded}
    E -->|THROW| F[Throw ToolCallLimitExceededException]
    E -->|RETURN_ERROR_RESPONSE| G[Skip callback and create error ToolResponse]
    D --> H[Add result to conversation history]
    G --> H
    H --> I[Application or advisor decides next step]
~~~

## 2. Configuring limits with the builder

You can configure limits directly when building `ToolCallingManager`:

~~~java
import org.springframework.ai.model.tool.ToolCallLimitBehavior;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .maxCallsPerTool(12)
    .maxCallsPerTool("search_orders", 4)
    .maxTotalToolCalls(30)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();
~~~

In this example:

- Each tool can be called at most 12 times.
- Specifically, `search_orders` can be called at most 4 times.
- Total calls across all tools in a turn cannot exceed 30.
- When any limit is exceeded, the manager applies the `THROW` policy.

If you want the model to receive an error message so it can decide the next step, change the policy:

~~~java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .maxCallsPerTool(12)
    .maxCallsPerTool("search_orders", 4)
    .maxTotalToolCalls(30)
    .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
    .build();
~~~

`onLimitExceeded(...)` is a manager-wide policy. It applies to both per-tool and total limits; you cannot configure a separate breach behavior per tool. If different workflows require different policies, use an appropriate manager/configuration per workflow or add a custom limit-orchestration layer.

## 3. Configuring with Spring Boot properties

You can set limits in `application.properties`:

~~~properties
spring.ai.tools.limits.max-calls-per-tool-default=12
spring.ai.tools.limits.max-calls-per-tool.search_orders=4
spring.ai.tools.limits.max-total-tool-calls=30
spring.ai.tools.limits.on-limit-exceeded=THROW
~~~

To return a limit message to the model:

~~~properties
spring.ai.tools.limits.on-limit-exceeded=RETURN_ERROR_RESPONSE
~~~

Key properties:

| Property | Meaning | Default |
| --- | --- | ---: |
| `spring.ai.tools.limits.max-calls-per-tool-default` | Maximum calls per tool | 40 |
| `spring.ai.tools.limits.max-calls-per-tool.<name>` | Overrides the limit for a specific tool name | None |
| `spring.ai.tools.limits.excluded-tools` | List of tools exempt from per-tool limits | Empty |
| `spring.ai.tools.limits.max-total-tool-calls` | Maximum total tool calls in a turn | 150 |
| `spring.ai.tools.limits.on-limit-exceeded` | `THROW` or `RETURN_ERROR_RESPONSE` | `THROW` |

A value of `-1` can be used to disable the corresponding limit. For example, setting `max-calls-per-tool-default=-1` disables the default per-tool limit; setting `max-total-tool-calls=-1` disables the total limit. For a specific tool, set its individual limit to `-1` or add its name to `excluded-tools` to exempt it from the per-tool limit.

A tool exempt from its per-name limit still counts toward the total limit. Do not disable the total limit merely to avoid blocking one tool; doing so removes the overall safeguard for the entire turn.

## 4. THROW: stopping when the limit is exceeded

With `ToolCallLimitBehavior.THROW`, `DefaultToolCallingManager` throws **ToolCallLimitExceededException** and stops the tool-call batch at the point the violation is detected.

The exception provides details for the application to log and handle:

- `getToolName()`: the name of the tool that exceeded the limit; returns `null` if the total limit was exceeded.
- `getLimit()`: the limit value that was exceeded.
- `getPartialToolExecutionResult()`: the partial result of the current batch, including completed tool results and a summary message for the blocked call.
- `buildGeneration()`: builds a `Generation` representing the limit breach.

Example when the application calls `ToolCallingManager` directly:

~~~java
import org.springframework.ai.model.tool.ToolCallLimitExceededException;
import org.springframework.ai.model.tool.ToolExecutionResult;

try {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, chatResponse);

    // Continue with conversationHistory() if execution succeeds.
}
catch (ToolCallLimitExceededException ex) {
    String toolName = ex.getToolName();
    int limit = ex.getLimit();
    ToolExecutionResult partial = ex.getPartialToolExecutionResult();

    auditService.recordLimitBreach(toolName, limit);
    checkpointService.savePartialToolResult(partial);
    throw ex;
}
~~~

The example above assumes the application has `auditService` and `checkpointService`. Depending on policy, the calling layer can translate the exception into HTTP 429, a workflow state requiring intervention, or a business error with a dedicated code. Do not return stack traces or internal callback details to end users.

### When using ChatClient and ToolCallingAdvisor

In `ChatClient`'s automatic loop, `ToolCallingAdvisor` catches `ToolCallLimitExceededException` and returns the limit breach as the final response. This response contains a single `Generation` with the finish reason `ToolCallLimitExceededException.FINISH_REASON`.

If some tool calls in the same batch already executed successfully before the limit was hit, those results are preserved in the `ToolCallLimitExceededException.METADATA_PARTIAL_TOOL_RESPONSES` metadata. They are not turned into parallel generations that could be mistaken for alternative answers.

Thus, `THROW` at the manager layer manifests in two ways:

| Invocation style | Behavior |
| --- | --- |
| Calling `ToolCallingManager.executeToolCalls(...)` directly | Exception propagates to the application for handling |
| Using `ChatClient` with the default `ToolCallingAdvisor` | Advisor catches the exception and ends the loop with a limit-exceeded response |

If the application writes its own `ChatModel` loop, it must catch the exception itself and decide whether to stop, persist partial results, or transition the workflow state. There is no external advisor to handle it for the application.

### When should you choose THROW?

Choose `THROW` when exceeding a limit must terminate the current turn:

- Tools have side effects such as writes, payments, refunds, deletions, or sending notifications.
- Continuing could cause irreversible side effects.
- Exceeding the limit indicates an invalid workflow state or abnormal looping.
- The application must route to a manual processing queue or request operator review.
- The model must not choose an alternative action on its own after hitting a safety boundary.

`THROW` does not automatically undo tools that already ran beforehand. If a batch contains multiple tool calls, some operations may have already completed before the limit was detected. The application must record partial results, use idempotency keys, and provide compensation processes if the business domain requires them.

## 5. RETURN_ERROR_RESPONSE: informing the model that the limit was exceeded

With `ToolCallLimitBehavior.RETURN_ERROR_RESPONSE`, the manager does not invoke the limit-exceeding callback. Instead, it creates a `ToolResponse` stating that the limit has been reached and adds that result to the conversation history.

The model receives this message as a normal tool result. It can:

- Stop calling tools and answer based on the data already collected.
- Explain that the task cannot be completed fully because the quota was reached.
- Choose another tool if the total limit still allows and that tool is appropriate.
- Ask the user to narrow the request or continue in a new turn according to application policy.

Example with `ChatModel` and `ToolCallingManager`:

Suppose `options` is a `ToolCallingChatOptions` configured with callbacks and context for the current turn:

~~~java
ToolExecutionResult result =
    toolCallingManager.executeToolCalls(prompt, chatResponse);

// Error tool result reporting limit breach is already in history.
Prompt nextPrompt = new Prompt(
    result.conversationHistory(),
    options
);

// Application sends history containing the error message back to the model.
ChatResponse nextResponse = chatModel.call(nextPrompt);
~~~

This snippet assumes the manager is configured with `RETURN_ERROR_RESPONSE`. When using `ChatClient` with `ToolCallingAdvisor`, the advisor automatically feeds tool results back into the loop and calls the model again; the application does not need to stitch history manually.

### When should you choose RETURN_ERROR_RESPONSE?

Choose this mode when the limit serves as feedback for the model to adjust its strategy:

- Tools are read-only, such as search, lookup, or aggregation.
- The model can still give a useful answer from the results already gathered.
- Valid alternatives exist and remain within the remaining budget.
- Users benefit from receiving a partial answer or an explanation instead of an immediate failure.

For example: the user asks to find all orders in a date range. The model calls `search_orders` multiple times to paginate and hits the tool's individual limit. With `RETURN_ERROR_RESPONSE`, the model knows it can no longer fetch more pages through that tool; it can report that the collected data is incomplete or summarize the results retrieved so far.

Do not expect the model to always recover cleanly. The model might keep requesting the same tool, pick an inappropriate alternative tool, or draw conclusions from incomplete data. The application must still validate the answer, cap model rounds, and enforce an overall deadline.

## 6. Comparing the two policies

| Criterion | `THROW` | `RETURN_ERROR_RESPONSE` |
| --- | --- | --- |
| Limit-exceeding callback | Not executed | Not executed |
| Breach outcome | `ToolCallLimitExceededException` | Synthetic tool response reporting limit reached |
| Does the model get another chance to respond? | Not in the current loop; `ToolCallingAdvisor` returns a final response | Yes; error result is sent back to the model |
| Application calling manager directly | Must catch the exception | Receives `ToolExecutionResult` and decides whether to call the model again |
| Best suited for | Hard stop boundaries, risky operations, errors needing human handling | Read-only tools, tasks that can be narrowed or return partial results |
| Main risk | Need to handle partial results and workflow state | Model may retry or persist with an ineffective strategy |

Important commonality: both modes block the limit-exceeding callback. `RETURN_ERROR_RESPONSE` only changes how the breach is reported and orchestrated next; it never permits calling past the limit.

## 7. Distinguishing tool-call limits from tool execution errors

Do not confuse the limit-exceeded policy with the exception-handling policy for exceptions thrown by callbacks. These are two separate mechanisms:

| Situation | Configuration mechanism |
| --- | --- |
| Tool is called more times than allowed | `spring.ai.tools.limits.on-limit-exceeded` |
| Tool is allowed to run, but the service throws an error | `ToolExecutionExceptionProcessor` and `spring.ai.tools.throw-exception-on-error` |

`spring.ai.tools.throw-exception-on-error` governs tool execution errors. By default, `DefaultToolExecutionExceptionProcessor` sends the message of a `RuntimeException` back to the model; checked exceptions and `Error` are always rethrown. Setting the property to `true` throws tool errors to the caller; `false` sends errors back to the model via the default processor.

~~~properties
# Policy when call count limit is hit
spring.ai.tools.limits.on-limit-exceeded=RETURN_ERROR_RESPONSE

# Policy for exceptions thrown inside a callback
spring.ai.tools.throw-exception-on-error=false
~~~

These two properties do not replace each other. For example, a `search_orders` call that still has remaining quota but encounters a database timeout is a tool execution error. If `search_orders` had already hit its limit before the callback was invoked, that is a tool-call limit breach.

## 8. How are limits counted per turn?

Limits are counted within the **current turn**, starting from the latest `UserMessage`. The manager counts `ToolResponseMessage` instances from that point onward, without treating the entire history of previous turns as calls of the new turn.

This has several consequences:

- Older history loaded by `ChatMemory` before the new turn does not increment the current turn's counter.
- The manager recalculates the call count from prompt history on each execution; the counter does not live in a shared mutable field.
- A single `ToolCallingManager` can be shared across concurrent requests without mixing internal counters.
- When resuming a workflow, the prompt must retain tool responses from prior rounds in the same turn. If the application sends only part of the history, the manager cannot count responses omitted from the prompt.

If you need limits per day, per user, per tenant, per API key, or across the total cost of multiple turns, add a rate limiter or quota service at the application layer. `DefaultToolCallingManager`'s limits are not long-term quotas.

## 9. Tool-call limits do not replace model round limits

`maxCallsPerTool` and `maxTotalToolCalls` limit the number of tool responses in a turn. They do not impose a general budget across all model calls.

With `RETURN_ERROR_RESPONSE`, the model is allowed to see the limit message and continue. If it keeps requesting a tool that has hit its quota, the manager keeps rejecting that callback; however, the workflow still needs limits on model rounds, time, and tokens to protect resources.

You should combine:

- Per-tool and total tool-call limits in the manager.
- Maximum model call rounds in the orchestrator or workflow.
- A turn-wide deadline and per-service timeouts.
- A token/cost budget if required.
- Bounded retry policies and idempotency for write operations.

Do not raise limits or disable limits simply to make errors disappear. If a valid workload needs more calls, measure the actual counts, increase the specific limit intentionally, and keep the total limit enabled.

## 10. Choosing a policy by business operation type

| Tool type | Usually suitable policy | Reason |
| --- | --- | --- |
| Read-only search and lookup | `RETURN_ERROR_RESPONSE` | The model can summarize existing data or report incompleteness |
| Data pagination | `RETURN_ERROR_RESPONSE` | The model can stop paginating and explain the scope read so far |
| Business status checks | Case-by-case | Can return partial info if safe; stop if breach indicates abnormal workflow |
| Sending emails or notifications | `THROW` | Avoids duplicate sends and routes errors to explicit handling |
| Payments, refunds, placing orders | `THROW` | Must halt the workflow and inspect transaction state |
| Deleting or changing access permissions | `THROW` | Never let the model decide next steps on its own after hitting a limit |

This is an initial guideline. Final behavior must be based on the tool's consequences, reversibility, idempotency, and your system's business policies.

## 11. Testing limit-exceeded behavior

Test both policies using small limits so you do not need to invoke tools dozens of times:

| Test case | Configuration | What to verify |
| --- | --- | --- |
| Below per-tool limit | `maxCallsPerTool(2)` | Two valid calls execute the callback |
| At per-tool limit | `maxCallsPerTool(1)` | Next call does not execute the callback |
| At total limit | `maxTotalToolCalls(2)` | Third tool is blocked even with a different name |
| Direct `THROW` | Manager + `THROW` | Throws `ToolCallLimitExceededException` with the right tool/limit |
| `THROW` in ChatClient | Default advisor | Returns final response with limit-exceeded finish reason |
| Partial results | Batch has valid calls before breach call | Completed results are preserved |
| `RETURN_ERROR_RESPONSE` | Manager + `RETURN_ERROR_RESPONSE` | Breach callback is not invoked; history has error tool response |
| Model receives message | ChatModel/ChatClient continues loop | Model receives error result and can conclude |
| Per-tool exempted tool | `excludeToolFromLimit(...)` | Tool is not limited by name but still counts toward total |
| New conversation turn | Starts with a new `UserMessage` | Previous turn's counter does not affect new turn |
| Resuming from checkpoint | History missing earlier tool responses | Verify app restores full history or external quota |
| Concurrent requests | Shared manager | Counters are not mixed across requests |

With `THROW`, inspect `getPartialToolExecutionResult()` to ensure results of already-executed tools are not discarded. With `RETURN_ERROR_RESPONSE`, verify that the `ToolResponseMessage` is added to history and the limit-exceeding callback is never invoked.

## 12. Implementation checklist

Before choosing a policy, answer:

- Are per-tool and total limits appropriate for valid workloads?
- Is the tool read-only or does it have side effects?
- If the tool is blocked, can the model still answer usefully from existing data?
- If the model continues, is there a risk of repeated requests or extra token consumption?
- Are there limits on model rounds and an overall deadline?
- When using `THROW`, does the application persist or handle partial results?
- When using `RETURN_ERROR_RESPONSE`, is the model instructed not to draw conclusions beyond the available data?
- Do write tools enforce idempotency and authorization in the service?
- Are per-user/tenant/daily quotas controlled at the appropriate layer?
- Do logs and metrics distinguish limit breaches from tool execution errors?

## Practice exercise

An order-support assistant has three tools:

- `search_orders`: searches orders by filters.
- `get_order_detail`: retrieves details of a single order.
- `issue_refund`: executes a refund.

Configure:

1. `search_orders` at most 3 times per turn.
2. `get_order_detail` at most 5 times per turn.
3. Total tool calls at most 8 times per turn.
4. When the search limit is exceeded, return a message to the model so it can report incomplete data.
5. When the refund workflow exceeds its limit, terminate with an error and require operator review.

Because `onLimitExceeded` is a shared policy on a single `ToolCallingManager`, design how to separate workflows or orchestration layers so the two business categories behave differently. Write tests confirming that the `issue_refund` callback is never executed past the limit and that completed lookup results are preserved.

After finishing, explain why `RETURN_ERROR_RESPONSE` does not mean increasing the limit, and why tool-call limits do not replace per-user or daily quotas.

## Key takeaways

`THROW` is the hard-stop option: `DefaultToolCallingManager` throws `ToolCallLimitExceededException`, carrying the exceeded threshold and partial execution results. In `ChatClient`, `ToolCallingAdvisor` turns the exception into a final response; when calling the manager directly, the application must catch the exception. `RETURN_ERROR_RESPONSE` skips the limit-exceeding callback and adds an error tool result so the model has a chance to decide the next step. Choose the policy according to risk level and recoverability, while always enforcing model-round limits, deadlines, business quotas, and authorization at their respective layers.

## References

- [Spring AI — Tool Calling: Tool Call Limits](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [ToolCallLimitBehavior API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallLimitBehavior.html)
- [ToolCallLimitExceededException API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallLimitExceededException.html)
- [DefaultToolCallingManager API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.html)
