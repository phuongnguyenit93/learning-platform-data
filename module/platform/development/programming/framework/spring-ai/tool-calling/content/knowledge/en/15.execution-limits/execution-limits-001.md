# Distinguishing the Number of Model Call Rounds from Total Tool Calls

In a request that uses tool calling, the model may be called multiple times and each model response may request the execution of one or more tools. Therefore, the number of model calls and the total number of tool calls are two distinct quantities. A single model call round can produce multiple tool calls; conversely, the model can be called for additional rounds to read tool results and decide the next step.

Spring AI 2.1.0 orchestrates this loop with `ToolCallingAdvisor`. `DefaultToolCallingManager` enforces limits on the number of tool executions within a single turn: by default, up to 40 calls per tool and 150 calls across all tools combined. These limits count tool calls, not the number of requests sent to the model. If you need to limit the number of model call rounds, the application must set an additional budget at the orchestration layer.

After this lesson, you will be able to:

- Distinguish between a model call, a tool-calling round, and a tool call.
- Calculate the number of model calls and tool executions from a conversation flow.
- Understand how Spring AI 2.1.0 counts tool calls within the scope of a turn.
- Configure per-tool limits and the total tool-call limit.
- Choose how to handle limit breaches and understand already-completed executions.
- Design separate limits for model call rounds, time, tokens, and business operations.

## 1. Three concepts to distinguish

In this lesson, use three terms with specific meanings:

| Term | Definition | Example |
| --- | --- | --- |
| **Model call** | One request sent to `ChatModel` and its corresponding response received. | Sending the initial question; sending tool results for the model to continue reasoning. |
| **Tool-calling round** (a round where the model requests tools) | A model response that contains at least one tool call. | The model returns requests to call `search_orders` and `get_customer`. |
| **Tool call** | An individual callback execution request, with a tool name and arguments. | One call to `search_orders` with `status=PAID`. |

A single tool-calling round can contain multiple tool calls. In that case, the model is called only once to produce the batch of requests, but the application must execute each tool call in that batch. After receiving the results, the model may be called again to synthesize the data or request other tools.

Do not say "number of rounds" without specifying whether you are counting model calls or rounds with tool calls. In the remainder of this lesson:

- `M`: total number of model calls in a turn.
- `R`: number of tool-calling rounds, i.e., the number of model responses containing tool calls.
- `T`: total number of tool calls requested by the model in the turn.
- `T_exec`: total number of times callbacks are invoked for execution in the turn, including callbacks that end in an error.
- `nᵢ`: number of tool calls in the `i`-th tool-calling round.

If the loop completes normally with a response that has no tool calls and is not stopped early, we have:

\[
M = R + 1
\]

\[
T = \sum_{i=1}^{R} n_i
\]

In a flow with no rejections, no limit breaches, and no errors, `T_exec` is usually equal to `T`. If a confirmation is rejected or a tool call is blocked before dispatch, the two numbers can differ. These two formulas describe a normal completed flow; `returnDirect`, user confirmation, errors, or execution limits can stop the loop before a final response from the model.

## 2. Example: three model calls but five tool calls

Suppose the user asks: "Find my most recent order, check its payment status, and tell me the estimated delivery date." The model decides to call two lookup tools in the first round, then calls two more tools in the next round.

```mermaid
sequenceDiagram
    participant U as User
    participant A as ChatClient / ToolCallingAdvisor
    participant M as Model
    participant T as ToolCallingManager

    U->>A: Look up order and delivery date
    A->>M: Model call #1: prompt + tool definitions
    M-->>A: Tool-calling round #1: 3 tool calls
    A->>T: Execute 3 tool calls
    T-->>A: 3 tool responses
    A->>M: Model call #2: history + 3 results
    M-->>A: Tool-calling round #2: 2 tool calls
    A->>T: Execute 2 tool calls
    T-->>A: 2 tool responses
    A->>M: Model call #3: history + 5 results
    M-->>A: Final answer, no tool call
    A-->>U: Aggregated result
```

| Model call | Response content | Tool calls requested in response | Cumulative tool calls requested |
| --- | --- | ---: | ---: |
| #1 | Requests to look up order, customer, and payment | 3 | 3 |
| #2 | Requests to look up delivery date and shipping history | 2 | 5 |
| #3 | Final answer, no tools requested | 0 | 5 |

Result:

- `M = 3` model calls.
- `R = 2` tool-calling rounds.
- `T = 5` requested tool calls; if all five execute successfully, `T_exec = 5`.

If `maxTotalToolCalls(4)` is configured, this request exceeds the limit because the model requests five tool calls, even though the model is called only three times. If the model call limit is `2`, the request also cannot complete because a third model call is needed to synthesize the results.

## 3. A single model response can contain multiple tool calls

Tool calling does not necessarily follow a pattern of one model call followed by one tool call. The model can return multiple requests in the same response, for example:

```json
{
  "tool_calls": [
    {
      "id": "call_01",
      "name": "get_order",
      "arguments": { "orderId": "ORD-1008" }
    },
    {
      "id": "call_02",
      "name": "get_payment_status",
      "arguments": { "orderId": "ORD-1008" }
    },
    {
      "id": "call_03",
      "name": "get_delivery_estimate",
      "arguments": { "orderId": "ORD-1008" }
    }
  ]
}
```

This is a single tool-calling round, yet three tool calls are requested. `ToolCallingManager` processes each request, pairs each result with its corresponding tool call, and builds the history for the model to continue. The limit on the total number of tool executions counts each request individually.

Some models/providers can return multiple tool calls in a single response. You should not assume each response has only one tool call or that all tool calls are always executed in the order listed by the model. If operations depend on one another, design them as a single business tool with explicit sequential processing steps, or instruct the model to wait for the result before calling the next step.

## 4. What does the ToolCallingAdvisor loop count?

In Spring AI 2.1.0, `ToolCallingAdvisor` manages the loop based on the model's response:

1. Send the prompt and tool definitions to the model.
2. Receive the response.
3. If the response has tool calls, pass the requests to `ToolCallingManager`.
4. Add the tool responses to the conversation history.
5. Call the model again with the updated history.
6. Repeat until the response no longer contains tool calls or another stop condition occurs.

The default condition to continue the loop is `chatResponse.hasToolCalls()`. `ToolExecutionEligibilityChecker` can change this predicate based on the provider's metadata/finish reason. It decides whether a response is eligible to start the next tool round; it is not a model-call counter.

The `ToolCallingAdvisor` builder has settings for `ToolCallingManager`, the eligibility checker, advisor order, and conversation history. There is no `maxModelCalls` option in the default builder of Spring AI 2.1.0. Therefore, `maxCallsPerTool` or `maxTotalToolCalls` cannot be used as a substitute for limiting the number of model call rounds.

## 5. Default tool call limits in Spring AI 2.1.0

`DefaultToolCallingManager` limits how many times tools are called in a turn to prevent the loop from running too long or the model from repeatedly requesting the same tool.

| Scope | Default limit in Spring AI 2.1.0 |
| --- | ---: |
| Per tool | 40 calls per turn |
| All tools combined | 150 calls per turn |

These two limits operate simultaneously:

- The per-tool limit prevents a single tool from being called too many times repeatedly.
- The total limit prevents a turn from calling too many different tools or combining multiple tools to exceed the budget.

For example: a turn that calls `search_orders` 41 times and calls no other tools hits the default per-tool limit of 40. A turn that calls `search_orders` 30 times, `get_customer` 30 times, and `get_payment` 30 times has 90 tool calls: it has not exceeded any individual tool's limit, yet it has consumed 90/150 of the total call limit.

The default limits apply even if you do not call the builder to configure them. These limits are scoped to the current turn, not a lifetime quota for the application.

## 6. Configuring per-tool limits and the total tool-call limit

You can configure them with `ToolCallingManager.Builder` and then attach the manager to `ToolCallingAdvisor`:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(8)                 // Default maximum of 8 calls per tool
        .maxCallsPerTool("search_orders", 5) // Maximum of 5 calls specifically for search_orders
        .maxTotalToolCalls(24)              // Maximum of 24 calls across all tools combined
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(toolCallingManager)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolCallingAdvisor)
        .build();
```

In this example, `search_orders` has its own limit of 5. Other tools use the new default limit of 8. The total number of calls across all tools in a turn does not exceed 24. When you provide your own `ToolCallingAdvisor`, `ChatClient` recognizes the `ToolAdvisor` marker and does not create a second default advisor.

If the application uses Spring Boot auto-configuration, you can configure them with properties:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=8
spring.ai.tools.limits.max-calls-per-tool.search_orders=5
spring.ai.tools.limits.max-total-tool-calls=24
spring.ai.tools.limits.on-limit-exceeded=THROW
```

The tool name in the per-tool property must match the callback name exposed to the model. When renaming a tool, update the corresponding property and tests.

## 7. Excluding a tool from the per-tool limit

Some tools may need to be called many times in a turn, such as a tool that reads the next page of a large dataset. The builder provides `excludeToolFromLimit(...)` to remove the per-tool limit for that tool name:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxTotalToolCalls(40)
        .excludeToolFromLimit("read_next_page")
        .build();
```

`read_next_page` is not subject to the per-tool limit, but every call to it still counts toward `maxTotalToolCalls(40)`. Therefore, excluding a tool from its individual limit does not mean the tool can run infinitely within a turn.

You can disable the per-tool or total limits using `unlimitedCallsPerTool()` and `unlimitedTotalToolCalls()`, or by setting `-1` in the corresponding properties. Only do so when you already have quotas, timeouts, and other resource limits at the application layer. Removing limits does not make the loop safer.

## 8. The counting scope is one turn, not the entire conversation history

`DefaultToolCallingManager` calculates limits from the `ToolResponseMessage` instances since the most recent `UserMessage`. Both tool results and error responses added to the history are counted; if an exception is thrown directly to the caller, the turn may stop before the corresponding tool response exists. Tool responses from earlier turns in the conversation history do not increment the counter of the new turn.

For example:

| History entry | Counted toward current turn limit? |
| --- | --- |
| Tool response after the current user message | Yes |
| Tool response from a previous turn, before the latest user message | No |
| Tool response added during the current loop | Yes |
| A final model response with no tool calls | Does not increment the tool call counter |

The manager recalculates the counts from the turn's prompt history instead of storing a shared mutable counter inside the instance. Therefore, a single `ToolCallingManager` can be shared across concurrent requests without mixing counters between users. When customizing the history mechanism, you must preserve the full tool responses of the current turn so counting accurately reflects the number of executions.

## 9. What happens when a tool call limit is exceeded?

By default, `onLimitExceeded` is `ToolCallLimitBehavior.THROW`. When the threshold is exceeded, `DefaultToolCallingManager` throws `ToolCallLimitExceededException`. The exception carries the tool name (`null` if the total limit was exceeded), the threshold that was hit, and the partial results already executed successfully in the current batch.

When using `ToolCallingAdvisor`, the advisor catches this exception and returns the limit-exceeded status as the final response. Tool calls that executed successfully before the threshold was exceeded are preserved in the partial tool responses metadata. Therefore, exceeding the limit does not mean every operation in the batch was rolled back.

You can choose `RETURN_ERROR_RESPONSE`:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxTotalToolCalls(24)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

In this mode, the call that exceeds the limit is skipped and the manager creates an error tool response so the model is aware. The model can explain that the limit was reached or try another approach. However, if the model keeps requesting the same tool, the number of model calls can still increase. This is why tool call limits need to be combined with a model round budget.

If you call `ToolCallingManager.executeToolCalls(...)` directly in a custom loop, you must handle the exception or configure `RETURN_ERROR_RESPONSE` if you want to return the error to the model. There is no surrounding `ToolCallingAdvisor` to handle it for you.

## 10. Limiting the number of model calls is a separate budget

In Spring AI 2.1.0, `ToolCallingAdvisor` continues looping while the response contains tool calls. `ToolCallingManager` has per-tool and total-tool-call limits, but the default `ToolCallingAdvisor` builder does not provide `maxModelCalls` or `maxIterations` to directly limit the number of model calls.

If the business logic requires limiting the number of model calls, such as at most 6 model calls per request, the application needs to enforce the budget at the orchestration layer:

- Use a custom `ToolCallingAdvisor` with per-request/turn counting state and stop before calling the model beyond the budget.
- Or disable auto-registration and orchestrate the loop yourself using `ChatModel` together with `ToolCallingManager`, incrementing a counter on each model call.

Do not place a shared `AtomicInteger` inside a singleton `ToolExecutionEligibilityChecker` to count rounds. Multiple concurrent requests would share the counter and mix up budgets across users. The default `ToolExecutionEligibilityChecker` only checks `hasToolCalls()`; if counting is needed, the state must be tied to the specific request or session.

The following example illustrates how to count model calls when orchestrating manually with `ChatModel`:

```java
public String askWithModelCallBudget(String question, int maxModelCalls) {
    ToolCallingManager manager = ToolCallingManager.builder()
            .maxCallsPerTool(8)
            .maxTotalToolCalls(24)
            .onLimitExceeded(ToolCallLimitBehavior.THROW)
            .build();

    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(allowedToolCallbacks)
            .build();

    Prompt prompt = new Prompt(question, options);

    for (int modelCall = 1; modelCall <= maxModelCalls; modelCall++) {
        ChatResponse response = chatModel.call(prompt);

        if (!response.hasToolCalls()) {
            return response.getResult().getOutput().getText();
        }

        if (modelCall == maxModelCalls) {
            throw new ModelCallBudgetExceededException(maxModelCalls);
        }

        ToolExecutionResult execution = manager.executeToolCalls(prompt, response);

        if (execution.returnDirect()) {
            // The application returns the tool result directly in its own format.
            return renderDirectToolResult(execution);
        }

        prompt = new Prompt(execution.conversationHistory(), options);
    }

    throw new IllegalStateException("Loop ended unexpectedly");
}
```

`ModelCallBudgetExceededException` and `renderDirectToolResult(...)` are application-defined components. The loop calls `chatModel.call(...)` at most `maxModelCalls` times. If the final response within the budget still requests tools, the code stops before executing that batch because there is no remaining budget to call the model to process the results. If `returnDirect` is used, the application can return the tool result without needing another model call.

This example is a low-level orchestration approach to make the counter explicit. With automatic `ChatClient`, if you want to keep `ToolCallingAdvisor` while still applying a model-call budget, you need a custom advisor with per-request state or a wrapping orchestration layer; you cannot replace a model-call limit with `maxTotalToolCalls`.

## 11. Other limits that tool call limits do not replace

Tool call limits only control how many times a `ToolCallback` is executed. They do not directly limit all other costs and resources.

| Budget | Counting unit | Example control mechanism |
| --- | --- | --- |
| Model call | Number of requests sent to the model | Per-turn model-call budget in the orchestrator |
| Tool call | Number of callback invocations | `maxCallsPerTool`, `maxTotalToolCalls` |
| Provider retry | Number of HTTP/API retries on transient errors | Retry policy, backoff, max attempts |
| Token | Prompt and completion tokens | Model/provider usage budget or checking usage after each response |
| Time | Duration of the whole turn and each tool | Deadline, timeout, cancellation |
| Business resources | Number of records, emails, transactions, pages | Validation and quotas in the service |
| Side effects | Number of data writes or external system calls | Idempotency key, transaction, rate limit |

A single tool call can perform many internal operations. For example, a single call to `export_report` might read hundreds of thousands of records, call multiple services, and generate a large file. Spring AI counts only one callback invocation. The service itself must limit report size, query duration, record count, and storage cost.

Provider retries also differ from model rounds. If a model call times out and the HTTP client retries twice, those are multiple network requests for the same logical model call. Track both logical calls and transport attempts if you need to calculate costs or diagnose latency.

## 12. returnDirect, confirmations, and errors can end the loop early

In a normally completed loop, if there are `R` responses containing tool calls, there are usually `R + 1` model calls, because one more final response without tool calls is needed. However, there are cases of early termination:

- **`returnDirect`:** if the tool result is already the final result, `ToolCallingAdvisor` stops the loop and returns directly to the caller, without needing another model call. If a response contains multiple tool calls, this mode is applied only when all tools in the batch have `returnDirect` enabled.
- **Confirmation:** if a tool requires user confirmation, the advisor pauses the loop and returns a request awaiting a decision. After the user allows or denies it, the application continues with a new request.
- **Tool call limit:** `THROW` can cause the advisor to return a limit-exceeded response instead of calling the model again.
- **Tool execution error:** the exception processor can throw the error to the caller or convert the error message for the model; this choice affects whether the loop continues.
- **Model/provider error:** a model invocation error can terminate the request or trigger a retry policy at the provider layer.

Therefore, when collecting statistics, separately record the actual number of model calls, tool-calling rounds, requested tool calls, successfully executed tool calls, rejected/limit-exceeded occurrences, and retries.

## 13. Observing and measuring both counts accurately

To know where the system is spending its budget, record separate metrics for the model loop and tool execution:

| Suggested metric | When incremented? | Answers the question |
| --- | --- | --- |
| `model.calls.per_turn` | Each time the application sends a request to the model | How many times did a turn call the model? |
| `tool.calling.rounds.per_turn` | Each model response with tool calls | In how many rounds did the model request tools? |
| `tool.calls.requested.per_turn` | Each tool call in a model response | How many tool calls did the model request? |
| `tool.calls.executed.per_turn` | Each callback invocation | How many tool calls did the application execute? |
| `tool.calls.per_name` | Each callback invocation by tool name | Which tool is called repeatedly the most? |
| `tool.execution.duration` | Each callback execution | Which tool is slow? |
| `tool.execution.errors` | Each callback error | Which tool fails frequently? |
| `model.retry.attempts` | Each provider retry | Is latency from retries increasing? |
| `tokens.per_turn` | Summing usage across model responses | How many tokens does a turn consume? |

Spring AI 2.1.0 accumulates token usage across the internal model calls of `ToolCallingAdvisor`. Therefore, the usage on the final response reflects the total usage across all calls in the tool loop, not just the last model turn. Token usage is a different budget from the number of tool calls.

When creating metric labels, use low-cardinality values such as tool name and result type. Do not put arguments, user ID, tenant ID, or prompt contents into metric labels. If you need to trace a turn, use a trace/correlation ID in logs or traces with a data protection policy.

## 14. Example of choosing budgets for a task

Suppose an assistant helps staff look up and reconcile orders. A typical turn might need:

- At most 5 model calls to ask, look up, and summarize.
- At most 4 calls to `search_orders`.
- At most 3 calls to `get_payment_status`.
- At most 12 tool calls in total.
- A total turn timeout of 25 seconds.

These limits protect different layers. If the model repeats `search_orders`, the per-tool cap prevents it from calling endlessly. If the model spreads requests across many different tools, the total cap blocks the overall number of executions. If the model keeps requesting more tools across many consecutive responses, the model-call budget stops the loop. The timeout bounds waiting time even when call counts remain within budget.

Do not set limits so low that valid flows cannot complete. Collect real metrics, determine the p95/p99 percentiles of model calls and tool calls per turn, then set thresholds with headroom and alert when approaching the thresholds.

## 15. Testing model call count and tool call count independently

Use a mock chat model to produce controllable sequences of responses. You do not need to call a real model to verify counting behavior.

| Scenario | Model calls | Tool-calling rounds | Tool calls | Expected result |
| --- | ---: | ---: | ---: | --- |
| Model answers immediately | 1 | 0 | 0 | No callback executed. |
| One response requests one tool, then answers | 2 | 1 | 1 | One callback invocation and two model calls. |
| One response requests three tools, then answers | 2 | 1 | 3 | One tool-calling round but three requested tool calls. |
| Two responses request two and three tools respectively, then answer | 3 | 2 | 5 | Three model calls, five requested tool calls. |
| Per-tool limit reached | Depends on response | Depends on response | Blocked by tool name | Manager reports limit exceeded. |
| Total limit reached across multiple tools | Depends on response | Depends on response | Blocked by total | Manager reports total limit exceeded. |
| Model-call budget exceeded | Stops at configured budget | Tool calls may remain | Depends on flow | Orchestrator stops before exceeding model-call threshold. |
| Provider retry | Logical model call unchanged | Not necessarily changed | Unchanged | Retries are measured separately at the transport layer. |

Key assertions:

1. Spy on `ChatModel` to count the number of `call(...)` invocations.
2. Spy on each `ToolCallback` to count executions by name.
3. Verify that a response containing multiple tool calls increments the model-call counter only once, while incrementing the tool-call counter by the number of callbacks.
4. Verify that per-tool and total limits are enforced within the same turn.
5. Verify that a new turn resets the counters, and tool responses from old turns are not added.
6. Verify that `returnDirect`, confirmation, and errors stop the loop properly.
7. Verify that concurrent requests do not share a model-round counter.

## Key takeaways

- A model call is a request/response with the model; a tool call is a callback execution request.
- A single model response can contain multiple tool calls. Therefore, the number of tool calls can be greater than the number of tool-calling rounds.
- For a normally completed flow, `M = R + 1`; `T` is the sum of calls across all tool-calling rounds, while `T_exec` is the number of callbacks actually invoked.
- Spring AI 2.1.0 defaults to a limit of 40 calls per tool and 150 total calls across all tools in a turn.
- `maxCallsPerTool` and `maxTotalToolCalls` limit callback invocations, not the number of model calls.
- `ToolCallingAdvisor` continues while the response has tool calls; `ToolExecutionEligibilityChecker` is a predicate, not a model-round counter.
- To limit model calls, you need a custom advisor or manual loop orchestration with a per-request counter.
- Tool-call limits do not replace timeouts, token budgets, provider retry policies, business quotas, and idempotency.

## References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/2.1/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Call Limits](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI Upgrade Notes — Tool Call Limits and Accumulated Usage](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

The default values and configuration examples in this lesson are based on Spring AI 2.1.0. When using another version, verify the API and properties for that exact version; per-request model-call limits still need to be designed at the application's orchestration layer.
