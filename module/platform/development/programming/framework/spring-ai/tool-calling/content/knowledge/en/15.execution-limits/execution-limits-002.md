# Per-Tool Call Limits and Total Limits for a Conversation Turn

In a tool-calling loop, the model may request to call the same tool multiple times, or call several different tools across multiple exchanges. For example, the model might paginate through search results, look up individual orders, or retry an operation when data is still missing. Without limits, a faulty loop can trigger many service calls, increasing latency, cost, and system load.

Spring AI provides two independent limits in `DefaultToolCallingManager`:

- **Per-tool limit:** the maximum number of times a single tool name may be called in a conversation turn.
- **Total limit:** the total number of calls across all tools combined within the same conversation turn.

In Spring AI 2.1.0, the defaults are 40 calls per tool and 150 calls in total. Limits are counted within the current turn, not across the entire conversation history. You can customize them via Spring Boot properties or the `ToolCallingManager` builder.

## Distinguishing a tool call, a model round, and a conversation turn

These concepts are easily confused when configuring limits:

| Concept | Meaning | Example |
|---|---|---|
| Tool call | A single request to invoke a specific tool. | Calling `searchOrders` once for one page of results. |
| Model response round | One response returned by the model; the response may contain zero, one, or multiple tool calls. | One response requesting calls to `searchOrders` and `getCustomer`. |
| Conversation turn | The processing sequence starting from a `UserMessage`, potentially spanning multiple model responses and tool results, until the turn ends. | The user asks to find an order; the model calls search three times, detail lookup twice, then answers. |
| Orchestration loop | Repeated calls between the model and tools until a final answer or stop condition is reached. | Model → tool → model → tool → model. |

A single model response can contain multiple tool calls. A conversation turn can contain multiple such responses. Spring AI's per-tool and total limits count tool calls across the whole turn, not just the number of model calls.

## Spring AI's two default limits

`DefaultToolCallingManager` applies the following defaults even if you do not configure the builder:

| Limit | Default in Spring AI 2.1.0 | Scope |
|---|---:|---|
| `maxCallsPerTool` | 40 | At most 40 calls per tool name in a turn. |
| `maxTotalToolCalls` | 150 | At most 150 calls across all tools combined in a turn. |
| `onLimitExceeded` | `THROW` | Throws an exception when a limit is hit. |

For example, in a single turn:

- `searchOrders` is called 8 times.
- `getOrderDetails` is called 4 times.
- `getShipmentTracking` is called 3 times.

Here, `searchOrders` uses 8/40 of its own calls; together all three tools use 15/150 of the total calls. Hitting an individual tool's limit stops that tool even if plenty of total budget remains. Hitting the total limit stops other tools as well even if no individual tool has hit its own limit.

The per-tool limit helps detect a single tool being called repeatedly in an abnormal loop. The total limit prevents the model from splitting a loop across multiple tool names to bypass individual limits.

## Configuring with Spring Boot properties

For a Spring Boot application using Spring AI auto-configuration, you can set limits in `application.yml`:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 8
        max-calls-per-tool:
          searchOrders: 3
          getOrderDetails: 5
        excluded-tools:
          - emitProgress
        max-total-tool-calls: 12
        on-limit-exceeded: THROW
```

In this example:

- Each tool may be called at most 8 times in a turn by default.
- `searchOrders` has its own limit of 3 calls.
- `getOrderDetails` has its own limit of 5 calls.
- `emitProgress` is exempt from the per-tool limit.
- The total number of calls across all tools still cannot exceed 12.
- When a limit is exceeded, the manager uses `THROW` behavior.

You can configure the equivalent in `application.properties`:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=8
spring.ai.tools.limits.max-calls-per-tool.searchOrders=3
spring.ai.tools.limits.max-calls-per-tool.getOrderDetails=5
spring.ai.tools.limits.excluded-tools=emitProgress
spring.ai.tools.limits.max-total-tool-calls=12
spring.ai.tools.limits.on-limit-exceeded=THROW
```

Key properties:

| Property | Meaning | Default |
|---|---|---:|
| `spring.ai.tools.limits.max-calls-per-tool-default` | Default limit for each tool in a turn. | `40` |
| `spring.ai.tools.limits.max-calls-per-tool.<name>` | Overrides the limit for a specific tool name. | No override |
| `spring.ai.tools.limits.excluded-tools` | List of tool names exempt from the per-tool limit. | Empty |
| `spring.ai.tools.limits.max-total-tool-calls` | Total tool-call limit in a turn. | `150` |
| `spring.ai.tools.limits.on-limit-exceeded` | Behavior when a limit is exceeded: `THROW` or `RETURN_ERROR_RESPONSE`. | `THROW` |

A value of `-1` in a limit property disables the corresponding limit. Avoid disabling the total limit just because one tool needs many calls; instead, configure a dedicated override for that tool while keeping the total limit enabled.

## Overriding limits with ToolCallingManager.Builder

If the application constructs `ToolCallingManager` manually, you can configure limits directly via the builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxCallsPerTool("searchOrders", 3)
        .maxCallsPerTool("getOrderDetails", 5)
        .excludeToolFromLimit("emitProgress")
        .maxTotalToolCalls(12)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();
```

Key methods:

| Builder method | Effect |
|---|---|
| `maxCallsPerTool(int)` | Sets the default limit per tool. |
| `maxCallsPerTool(String, int)` | Sets a custom limit for a specific tool name, overriding the default. |
| `excludeToolFromLimit(String)` | Exempts the specified tool name from the per-tool limit. The tool still counts toward the total limit. |
| `maxTotalToolCalls(int)` | Sets the total limit across all tools in a turn. |
| `onLimitExceeded(ToolCallLimitBehavior)` | Chooses `THROW` or `RETURN_ERROR_RESPONSE`. |
| `unlimitedCallsPerTool()` | Disables the default per-tool limit. |
| `unlimitedTotalToolCalls()` | Disables the total limit. |

`maxCallsPerTool("searchOrders", 3)` affects only the tool named `searchOrders`. The name must match `ToolDefinition.name()` as seen by the model; when renaming a tool, review the limit configuration.

When using the builder manually, explicitly configure all desired limits. Do not assume a manager created in code automatically inherits every Spring Boot property like the auto-configured bean. If you want to use Boot configuration, prefer the auto-configured manager or bind properties into your application's builder configuration.

## Exempting a per-tool limit does not mean unlimited

`excludeToolFromLimit("emitProgress")` only exempts `emitProgress` from its individual call count limit. Every call to this tool is still added to `maxTotalToolCalls`.

For example, suppose the total limit is 12 and `emitProgress` is excluded from the per-tool limit. If the model calls `emitProgress` 10 times and then calls `searchOrders` 3 times, the total is 13. The call that exceeds the total limit is still blocked.

Only exempt a tool from its per-tool limit if it is safe and low-cost, such as an internal progress-reporting callback that does not invoke expensive services. Do not exempt tools that write data, call billed APIs, or run queries capable of returning large volumes of data just to avoid limit errors.

The two builder methods `unlimitedCallsPerTool()` and `unlimitedTotalToolCalls()` disable their respective protection layers. Only use them when the application has strong quotas, timeouts, rate limits, and other stop conditions; do not use them to work around an abnormal loop without investigating the root cause.

## Counting method: limits are calculated within the current turn

Spring AI does not count the entire conversation history forever. The manager locates the latest `UserMessage` in the prompt and counts only `ToolResponseMessage` instances from that point onward.

Example history:

```text
UserMessage: Please find my order.
AssistantMessage: request to call searchOrders
ToolResponseMessage: page 1 results
AssistantMessage: request to call searchOrders
ToolResponseMessage: page 2 results
AssistantMessage: final answer
UserMessage: Now check the delivery status.
AssistantMessage: request to call getShipmentTracking
ToolResponseMessage: shipping status
```

In the second turn, the counter starts from the latest `UserMessage`. The two `searchOrders` results from the previous turn do not increase the counter of the new turn.

This also matters when using `ChatMemory`: older history reloaded before the current turn does not count toward the limit, as long as it precedes the latest `UserMessage`. If an advisor trims internal history within the tool loop, the manager still uses the full history of the current turn for counting.

### The manager does not hold a shared mutable counter

`DefaultToolCallingManager` recalculates counts from `prompt.getInstructions()` on every execution. It does not store a global counter on the manager instance. Therefore, a single manager can be shared across concurrent requests without one user's counts bleeding into another user's counts.

This does not mean all callbacks are automatically thread-safe. Callbacks, services, clients, or mutable contexts created by the application must still be designed safely for concurrent calls.

## When a limit is reached: THROW and RETURN_ERROR_RESPONSE

Spring AI supports two responses:

| Behavior | Outcome | When appropriate |
|---|---|---|
| `THROW` | `DefaultToolCallingManager` throws `ToolCallLimitExceededException`. | When you want to stop the turn and let the calling layer handle the error. |
| `RETURN_ERROR_RESPONSE` | The manager skips the limit-exceeding tool call and creates an error `ToolResponse` to send back to the model. | When you want the model to know the limit was hit and continue answering with the data already gathered. |

### THROW

`ToolCallLimitExceededException` carries the limited tool name (`null` if the total limit was exceeded), the limit threshold, and the partial `ToolExecutionResult` already completed in the current batch.

When running through `ToolCallingAdvisor`, the advisor catches the exception and returns the limit breach as the final response. The response contains a `Generation` with a dedicated finish reason for `ToolCallLimitExceededException`; tool calls that ran successfully before hitting the limit are preserved in the partial responses metadata.

When calling `ToolCallingManager.executeToolCalls(...)` directly, the exception can propagate to the caller. The application must catch it and translate it into an appropriate API error or workflow state.

Note: tool calls that already completed before the limit was reached are not automatically rolled back. If a batch contains multiple write operations, some may have already occurred before the rest are blocked. Do not treat tool-call limits as a transaction wrapping the entire batch.

### RETURN_ERROR_RESPONSE

When `RETURN_ERROR_RESPONSE` is selected, the manager does not execute the limit-exceeding call. It creates an error tool response so the model knows no additional calls can be made under the current policy. The model can continue the conversation and produce an answer based on the results already obtained.

This is often the right choice when the application calls `ToolCallingManager.executeToolCalls(...)` directly and wants to retain orchestration control. Make sure the error message sent to the model does not expose internal details or sensitive limit configurations.

## Sample configuration for an order-support application

Suppose the application has these tools:

| Tool | Characteristics | Suggested limit in example |
|---|---|---:|
| `searchOrders` | Paginated query, may need several calls. | 4 calls |
| `getOrderDetails` | Reads details of a specific order. | 5 calls |
| `getShipmentTracking` | Looks up shipping status. | 3 calls |
| `emitProgress` | Emits internal progress, does not call heavy business services. | Exempt from per-tool limit |

Configuration:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 5
        max-calls-per-tool:
          searchOrders: 4
          getOrderDetails: 5
          getShipmentTracking: 3
        excluded-tools:
          - emitProgress
        max-total-tool-calls: 10
        on-limit-exceeded: RETURN_ERROR_RESPONSE
```

In this configuration, `emitProgress` still consumes one slot out of the total of 10 calls. If the model calls `searchOrders` 4 times, `getOrderDetails` 5 times, and `getShipmentTracking` 1 time, the total is already 10. A subsequent tool call is blocked even though `getShipmentTracking` has not reached its individual limit.

These limits are illustrative examples. Choose numbers appropriate to your data size, maximum page count, SLA, cost, and downstream service characteristics.

## Tool-call limits do not replace other budgets

The two limits of `DefaultToolCallingManager` only count the number of tool calls in a turn. They do not fully bound all resources consumed by a request.

| Limit type | Question | Where to enforce |
|---|---|---|
| Per-tool call limit | How many times can one tool be called in a turn? | `maxCallsPerTool`. |
| Total tool call limit | How many total calls across all tools in a turn? | `maxTotalToolCalls`. |
| Model iteration limit | How many response/iteration rounds is the model allowed? | Application's orchestration loop or advisor policy. |
| Timeout | How long can a single tool call or the entire request run? | HTTP client, service timeout, and request deadline. |
| Rate limit | How many requests can a user/tenant send in a time window? | API gateway, token bucket, or quota service. |
| Concurrency limit | How many tool calls can run concurrently? | Executor, semaphore, bulkhead, or pool limit. |
| Token/cost budget | How many tokens or how much cost can a conversation turn consume? | Tracking usage across model rounds and enforcing a budget at the application layer. |
| Data/page limit | How many records or bytes is a tool allowed to return? | Schema, validation, and business service. |

For example, a turn might call `searchOrders` only once, yet the query returns a million records. A per-tool limit cannot prevent an oversized payload. You need to limit page size and result size in the service.

Similarly, a tool calling an external API can hang for 60 seconds. Limiting the number of calls does not replace a timeout. A user can also send thousands of separate turns; per-turn limits do not replace rate limits or daily quotas.

## Coordinating limits with retries and write operations

Some tools have legitimate reasons to be called multiple times, such as pagination, searching across multiple filters, or looking up multiple resources. Design limits around business behavior:

- Set specific limits for tools expected to have higher call counts.
- Set a total limit to prevent the model from spreading calls across many tools.
- Limit `pageSize`, pagination depth, and the number of items in arguments.
- Use application-issued cursors or continuation tokens instead of letting the model supply unbounded offsets.
- Use idempotency keys for write operations so retries do not create duplicate transactions.
- Retry only transient errors and keep the retry budget within the overall timeout.
- Do not blindly raise limits when errors occur; first determine whether the model is looping due to missing data, ambiguous tool descriptions, or unhelpful service responses.

For write operations, even a small number of calls can have major consequences. Authorization, user confirmation, business state checks, and audit logging must still be enforced in the service.

## Testing execution limits

Test both the automatic path through `ToolCallingAdvisor` and the direct `ToolCallingManager` path if your application uses both.

| Scenario | What to verify |
|---|---|
| Tool called below limit | Callback runs and result is added to conversation history. |
| Tool hits per-tool limit | Next call to that tool is handled according to `onLimitExceeded`. |
| Multiple tools called together | Total call count is summed across all tool names. |
| Tool has a specific override | Override takes precedence over the default limit. |
| Tool is in `excluded-tools` | Exempt from per-tool limit but still counted toward total limit. |
| Total calls exceed limit | No call beyond the limit is executed. |
| `THROW` via advisor | Final response represents the limit breach and preserves partial responses metadata. |
| `THROW` via manager directly | Caller receives `ToolCallLimitExceededException` and handles it appropriately. |
| `RETURN_ERROR_RESPONSE` | Error tool response is generated and the model can continue with the limit info. |
| History contains tool responses from old turns | Does not increment the current turn's counter. |
| Memory advisor reloads history | Only tool responses after the latest `UserMessage` are counted. |
| Two concurrent requests | Independent turn counters do not affect one another. |
| Batch has successful calls before hitting limit | Partial result is retained; do not assume executed operations were rolled back. |
| Exceeding timeout or user quota | Corresponding timeout/quota layer operates independently of tool-call limits. |

You can use mock callbacks with counters to verify execution counts. Use a mock model to produce deterministic tool-call sequences, avoiding dependence on whether a real model repeats the exact same number of calls on every run.

## Hands-on exercise

Build a tool-calling loop for an order system:

1. Register `searchOrders`, `getOrderDetails`, and `getShipmentTracking`.
2. Configure a default limit of 5, a specific limit of 3 for `searchOrders`, and a total limit of 8.
3. Call `searchOrders` multiple times in a single turn to test the per-tool limit.
4. Interleave calls across the three tools to test the total limit.
5. Exempt `emitProgress` from the per-tool limit, then prove it still counts toward the total.
6. Re-run with `THROW`, inspecting `ToolCallLimitExceededException` and the partial result.
7. Run with `RETURN_ERROR_RESPONSE`, confirming the model receives the limit message and can finish answering.
8. Start a new `UserMessage` turn and prove the counters reset per turn.
9. Add timeouts, page-size limits, and per-tenant rate limits to observe the differences between protection layers.

You are done when you can explain why a tool call was blocked, which limit was hit, which operations completed beforehand, and how the application handles the remaining result.

## Pre-deployment checklist

- [ ] A default per-tool limit is configured.
- [ ] A total tool-call limit per turn is configured.
- [ ] Tools needing multiple calls have explicit overrides based on business needs.
- [ ] Tools exempt from per-tool limits still count toward the total limit.
- [ ] Both limits are not disabled unless alternative protections are in place.
- [ ] `onLimitExceeded` is explicitly chosen between `THROW` and `RETURN_ERROR_RESPONSE`.
- [ ] Callers properly handle `ToolCallLimitExceededException` and partial results.
- [ ] Team understands the counter only counts `ToolResponseMessage` instances from the latest `UserMessage` of the current turn.
- [ ] Tool-call limits are not confused with model iterations, timeouts, rate limits, concurrency, or token/cost budgets.
- [ ] Services limit page size, payload size, and result counts.
- [ ] Write tools enforce authorization, confirmation, and idempotency where needed.
- [ ] Tests cover per-tool limits, total limits, excluded tools, both limit-exceeded behaviors, and concurrent requests.

Per-tool limits prevent a single callback from being called too many times repeatedly; total limits prevent the model from spreading calls across multiple tools. Combine these two limits with loop budgets, timeouts, quotas, and business validation so every conversation turn stays within a budget the application can control.

## References

- [Spring AI 2.1.0 – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – DefaultToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.html)
- [Spring AI 2.1.0 – ToolCallingProperties.Limits API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/autoconfigure/ToolCallingProperties.Limits.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
