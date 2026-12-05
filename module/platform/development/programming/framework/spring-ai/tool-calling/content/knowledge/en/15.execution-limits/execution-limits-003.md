# Configuring Global Limits and Exceptions by Version Capability

A tool-calling loop can cause the model to repeatedly call the same tool, or request multiple tools in a single turn. Without limits, a bug in a prompt, tool result, or model decision can cause the application to execute too many times, increasing cost and load on business services.

Spring AI added per-user-turn tool-call limits starting in version **2.0.1**. This mechanism has two layers: a default limit per tool name and a limit on the total number of calls across all tools. Applications can exempt specific tools, choose how to handle threshold breaches, and configure settings via Spring Boot properties or `ToolCallingManager.Builder`.

Spring AI 1.x and 2.0.0 do not have this built-in limit mechanism. If you must stay on those versions, the application needs to control the tool-calling loop itself and count calls before executing them.

## What do the limits protect?

Spring AI's limits control how many times callbacks are requested to execute within a conversation turn. There are two types:

| Limit type | Meaning | Example |
| --- | --- | --- |
| Per-tool limit | Limits how many times a tool with the same name is called in a turn | `orders_search` at most 12 times. |
| Total tool-call limit | Limits the total number of calls across all tools in a turn | All tools combined at most 120 times. |

A single model response can contain multiple tool calls. Every call in that response is counted. Therefore, these limits are not equivalent to the advisor's iteration count: a single iteration may request multiple tools, and a single tool may be called across multiple iterations.

These limits are also not timeouts, token limits, provider request rate limits, or limits on the number of registered callbacks. Those mechanisms must be configured separately. For example, a limit of 120 tool calls does not prevent a single callback from running for 10 minutes; the application still needs timeouts on service calls.

## Capabilities by Spring AI version

| Version | Built-in limits | How to control |
| --- | --- | --- |
| Spring AI 1.0.x / 1.1.x | No per-tool or per-turn total call limits in `DefaultToolCallingManager.Builder` | Switch to user-controlled execution and count manually in the loop. |
| Spring AI 2.0.0 | No built-in tool-call limits | Use an application-controlled loop or a custom orchestration mechanism. |
| Spring AI 2.0.1 and later | Has per-tool limit, total limit, per-name exemptions, and breach policy | Use `spring.ai.tools.limits.*` or `ToolCallingManager.Builder`. |

The default limits in Spring AI 2.0.1 and later are:

| Limit | Default value |
| --- | ---: |
| Calls to a single tool in one turn | 40 |
| Total tool calls in one turn | 150 |
| Behavior when threshold is exceeded | `THROW` |

The default values apply even when the application does not declare any properties. They are designed to stop abnormal loops while remaining wide enough for many paginated or multi-step workflows. If a valid workflow needs more calls, adjust the limits explicitly rather than disabling all limits by default.

## Counting scope: one user turn

Spring AI counts tool calls within the current turn, starting from the most recent `UserMessage`. The manager inspects `ToolResponseMessage` instances in that turn's history to determine how many times tools have been called.

This has three consequences:

1. Tool calls from a previous user turn do not exhaust the new turn's quota, even when older messages are reloaded from chat memory.
2. Tool calls across multiple iterations within the same turn are summed together.
3. Limits are recalculated from the conversation history on every manager execution; the manager does not keep a shared mutable counter across requests.

Consequently, a single `ToolCallingManager` can be shared across concurrent requests without one user's calls incrementing another user's counter. The application must still ensure that conversation histories for separate requests are never mixed.

For example, in one user turn, the model calls `orders_search` 4 times, `inventory_lookup` 2 times, and then `orders_search` 3 more times. The total call count is 9; the count for `orders_search` is 7. When the next turn begins with a new `UserMessage`, those earlier calls are not added to the new turn.

## Configuring global limits with Spring Boot

For an application using Spring Boot auto-configuration, you can declare global limits in `application.yml`:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 40
        max-total-tool-calls: 120
        on-limit-exceeded: THROW
```

In this example, each tool can be called at most 40 times in a turn, and all tools combined have a maximum total of 120 calls. `on-limit-exceeded` selects how the manager reacts when either threshold is exceeded.

You can set the equivalent values in `application.properties`:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=40
spring.ai.tools.limits.max-total-tool-calls=120
spring.ai.tools.limits.on-limit-exceeded=THROW
```

You do not need to re-declare default values if they already fit. Explicit declarations are often useful for documenting operational policy and preventing development teams from misunderstanding the defaults.

## Setting per-tool exceptions

Different tools have different usage characteristics. A search tool may need to be called multiple times for pagination; a tool that gets the current time may not need its own limit; a refund tool needs a lower limit to reduce risk.

Spring AI lets you override the per-tool limit by tool name:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 40
        max-calls-per-tool:
          orders_search: 12
          inventory_lookup: 8
          payments_refund: 2
        excluded-tools:
          - getCurrentTime
        max-total-tool-calls: 120
        on-limit-exceeded: THROW
```

Rules in this example:

- `orders_search` has a specific limit of 12 calls instead of the default 40.
- `inventory_lookup` is capped at 8 calls.
- `payments_refund` is capped at 2 calls per turn.
- `getCurrentTime` is exempt from the per-tool limit.
- All tools, including those exempt from the per-tool limit, still count toward `max-total-tool-calls` of 120.

The names used in the map must match the name published in `ToolDefinition.name()`. Use stable names that do not depend on Java class names or bean names if they differ from the tool name seen by the model.

### Exceptions using `-1`

You can use `-1` to disable a limit:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 40
        max-calls-per-tool:
          report_export: -1
          orders_search: 12
        max-total-tool-calls: 120
```

Here `report_export` has no individual limit by tool name, while `orders_search` remains capped at 12 calls. If `max-calls-per-tool-default` is `-1`, the per-tool default is disabled for every tool without an override. A tool with a positive override is still capped at that value.

To disable the total limit, set `max-total-tool-calls: -1`. Consider this carefully because when the total limit is disabled, tools exempt from per-tool limits can be called without bound in a turn.

### Using `excluded-tools`

`excluded-tools` is a list of tool names exempt from the per-tool limit:

```yaml
spring:
  ai:
    tools:
      limits:
        excluded-tools:
          - getCurrentTime
          - generateCorrelationId
```

These tools still count toward the total tool-call limit. This is an important point: exemption from the individual limit does not mean exemption from all limits. If the turn total has reached its threshold, a tool in `excluded-tools` can still be rejected.

## Choosing behavior when limits are exceeded

Spring AI offers two options via `spring.ai.tools.limits.on-limit-exceeded`:

| Value | Behavior | When appropriate |
| --- | --- | --- |
| `THROW` | Throws `ToolCallLimitExceededException` when a call exceeds the threshold | When you want to stop the tool-calling loop immediately and let the application handle the breach. |
| `RETURN_ERROR_RESPONSE` | Skips the threshold-exceeding call and creates a tool response containing an error message to send back to the model | When you want the model to know the tool hit its limit and have a chance to propose an alternative. |

`THROW` is the default. With `ToolCallingAdvisor`, the advisor catches the exception and returns a final response indicating the limit was exceeded. The response has the finish reason `ToolCallLimitExceededException.FINISH_REASON`. If a batch had some tool calls execute successfully before hitting the threshold, those results are preserved in the `METADATA_PARTIAL_TOOL_RESPONSES` metadata of the final generation.

With `RETURN_ERROR_RESPONSE`, the manager does not invoke the threshold-exceeding callback and instead creates a `ToolResponse` reporting the limit. The model receives this response and can choose another action or explain that the request cannot proceed. If the model keeps requesting the same tool, subsequent calls will also be rejected; the application still needs loop controls, timeouts, and total cost guards.

When calling `ToolCallingManager.executeToolCalls(...)` directly without going through `ToolCallingAdvisor`, `THROW` propagates to the caller. If you want the manager to return a tool error for the caller to feed back to the model, choose `RETURN_ERROR_RESPONSE`.

## Customizing with ToolCallingManager.Builder

When you need Java-based configuration or need different managers for different workflows, use `ToolCallingManager.Builder`:

```java
import org.springframework.ai.model.tool.ToolCallLimitBehavior;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(40)
        .maxCallsPerTool("orders_search", 12)
        .maxCallsPerTool("payments_refund", 2)
        .excludeToolFromLimit("getCurrentTime")
        .maxTotalToolCalls(120)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

In the builder:

- `maxCallsPerTool(int)` sets the default limit per tool.
- `maxCallsPerTool(String, int)` overrides the limit for a tool name.
- `excludeToolFromLimit(String)` exempts a tool from the per-tool limit, even if it has an override; that tool still counts toward the total limit.
- `maxTotalToolCalls(int)` sets the total limit.
- `unlimitedCallsPerTool()` disables the per-tool default limit.
- `unlimitedTotalToolCalls()` disables the total limit.
- `onLimitExceeded(...)` selects `THROW` or `RETURN_ERROR_RESPONSE`.

If this manager is used with `ToolCallingAdvisor`, pass it into the advisor's builder:

```java
ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(toolCallingManager)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolCallingAdvisor)
        .build();
```

When registering `ToolCallingAdvisor` manually, ensure the chain contains only one tool advisor. If the application already uses auto-configuration, choose one consistent way to configure the manager so you do not accidentally build a custom manager while requests still run through the default manager.

## When to use properties and when to use the builder?

| Need | Suitable approach |
| --- | --- |
| One global policy for the entire application | `spring.ai.tools.limits.*` in Spring Boot configuration. |
| A few tools need lower thresholds or per-tool exemptions | `max-calls-per-tool.<name>` or `excluded-tools`. |
| One workflow has a different total limit from another workflow | Create a separate `ToolCallingManager` and `ToolCallingAdvisor` for that workflow. |
| Controlling tool execution manually or calling the manager directly | Configure `ToolCallingManager.Builder` and choose `RETURN_ERROR_RESPONSE` or catch the exception yourself. |
| Running Spring AI prior to 2.0.1 | Count manually inside an application-controlled tool execution loop. |

Properties are the simplest choice when the entire application shares one policy. The builder fits when the policy depends on capabilities or workflows. Avoid creating multiple managers with unclear configurations; document which workflow uses which manager and test that configuration.

## Handling the exception in application code

With `THROW`, `ToolCallLimitExceededException` provides details about the limit that was hit:

```java
try {
    ToolExecutionResult result = toolCallingManager.executeToolCalls(prompt, chatResponse);
    // Continue the conversation with result.conversationHistory().
}
catch (ToolCallLimitExceededException ex) {
    String toolName = ex.getToolName(); // null if the total limit was exceeded
    int limit = ex.getLimit();
    ToolExecutionResult partialResult = ex.getPartialToolExecutionResult();

    // Log the limit breach and handle completed results according to application policy.
}
```

`getToolName()` returns the name of the tool that exceeded the per-tool limit; the value is `null` if the total limit was exceeded. `getLimit()` returns the threshold that was violated. `getPartialToolExecutionResult()` holds the results of tool calls already executed in the batch before the limit was hit, along with the error response generated for the blocked call.

Do not ignore results that already executed successfully in the batch. If a tool has side effects such as creating an order, sending a notification, or writing data, the application needs to record execution state to avoid running the same operation again on retry. Limits do not automatically roll back completed operations.

## Configuring limits for Spring AI 1.x and 2.0.0

In Spring AI 1.0.x/1.1.x, `DefaultToolCallingManager.Builder` does not yet have `maxCallsPerTool`, `maxTotalToolCalls`, or `onLimitExceeded`. `ChatModel` runs the internal tool execution loop by default. To enforce limits, switch to user-controlled execution by disabling internal execution and counting tool calls yourself before handing them to the manager.

The example below illustrates manual control in Spring AI 1.x:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.support.ToolCallbacks;

int defaultPerToolLimit = 8;
int totalLimit = 30;
Map<String, Integer> perToolOverrides = Map.of("orders_search", 12);
Set<String> excludedTools = Set.of("getCurrentTime");

Map<String, Integer> callsByTool = new HashMap<>();
int totalCalls = 0;

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(new OrderTools()))
        .internalToolExecutionEnabled(false)
        .build();

ToolCallingManager manager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt("Look up matching orders", options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    List<AssistantMessage.ToolCall> batch = response.getResult().getOutput().getToolCalls();

    if (totalLimit >= 0 && totalCalls + batch.size() > totalLimit) {
        throw new IllegalStateException("Total tool-call limit exceeded");
    }

    Map<String, Long> requestedByTool = batch.stream().collect(
            Collectors.groupingBy(AssistantMessage.ToolCall::name, Collectors.counting()));

    for (Map.Entry<String, Long> entry : requestedByTool.entrySet()) {
        String toolName = entry.getKey();
        if (excludedTools.contains(toolName)) {
            continue;
        }

        int limit = perToolOverrides.getOrDefault(toolName, defaultPerToolLimit);
        int alreadyCalled = callsByTool.getOrDefault(toolName, 0);
        if (limit >= 0 && alreadyCalled + entry.getValue() > limit) {
            throw new IllegalStateException("Per-tool limit exceeded: " + toolName);
        }
    }

    // Increment counters only after the entire batch passes validation.
    requestedByTool.forEach((name, count) ->
            callsByTool.merge(name, Math.toIntExact(count), Integer::sum));
    totalCalls += batch.size();

    ToolExecutionResult execution = manager.executeToolCalls(prompt, response);
    prompt = new Prompt(execution.conversationHistory(), options);
    response = chatModel.call(prompt);
}

String answer = response.getResult().getOutput().getText();
```

This snippet demonstrates an admission policy before executing a batch:

- Count each tool name in the current batch, not just the iteration count.
- Check the total limit before calling `executeToolCalls(...)`.
- Check the per-tool limit using calls made in earlier batches plus occurrences of the tool in the current batch.
- Do not apply the per-tool limit to names in `excludedTools`; those calls still count toward the total limit.
- Update counters only after the entire batch is valid, then pass the batch to the manager.

In Spring AI 2.0.0, `ChatModel`'s internal execution loop was removed. You can use the same pre-`ToolCallingManager.executeToolCalls(...)` batch-checking idea in an application-controlled loop; omit `.internalToolExecutionEnabled(false)` since that option was removed in 2.0.0. If you still want automatic `ChatClient`, build a custom tool advisor/manager with an equivalent counting policy.

The manual loop example is not an application-wide auto-configuration. The application still needs to add threshold-breach handling, logging, timeouts, and rules for already-executed operations. If you only need standard limits, upgrading to Spring AI 2.0.1 or later is simpler.

## Choosing limits by tool risk level

Do not set the same threshold for every tool without considering its cost and impact. You can start from a policy like this:

| Tool category | Examples | How to set limits |
| --- | --- | --- |
| Lightweight lookups | `getCurrentTime`, `getReferenceData` | Can be exempt from per-tool limit if low-cost and safe; still keep total limit. |
| Search/pagination | `orders_search`, `catalog_search` | Set a threshold sufficient for the valid number of pages in a turn. |
| Resource-intensive queries | `runAnalytics`, `generateReport` | Set a low threshold and add a dedicated timeout or queue. |
| Data mutations | `orders_update`, `customers_update` | Low limit, enforce authorization and idempotency in the service. |
| Sensitive actions | `payments_refund`, `orders_cancel` | Very low limit, require confirmation/approval when needed, and write audit logs. |

Limits are an operational safeguard. They do not replace authorization, user confirmation, idempotency, or business state checks. For example, limiting `payments_refund` to 2 calls does not guarantee the user is authorized to refund, nor does it guarantee two calls will not issue duplicate refunds for the same transaction.

## Combining with other operational limits

To protect the entire system, combine tool-call limits with other controls:

- **Callback timeouts:** bound database query time, HTTP calls, or long-running tasks.
- **Rate limits:** limit user or tenant request frequency over a time window, not just within a single chat turn.
- **Concurrency limits:** limit how many heavy callbacks run concurrently to protect connection pools and downstream services.
- **Controlled retries:** cap retry counts and retry only safe operations or those with idempotency keys.
- **Model/token budgets:** control model call counts, input/output tokens, and per-request cost.
- **Authorization:** check permissions on every callback execution; do not rely solely on which tools are visible to the model.
- **Observability:** record call counts by tool name, durations, errors, and limit breaches; avoid logging sensitive arguments or results.

`max-total-tool-calls` limits how many times tools are called in one turn, but does not limit a user's turns per day or concurrent requests. If you need per-tenant/daily quotas, implement them at the application layer or API gateway.

## Testing limits

Test cases below, at, and above the threshold. You can use mock callbacks to control execution counts without calling a real model.

| Case | Expected outcome |
| --- | --- |
| Tool called fewer times than per-tool limit | Callback executes normally. |
| Tool called exactly equal to per-tool limit | The final call within the threshold executes. |
| Tool called one more time after per-tool limit | Callback is blocked according to `on-limit-exceeded`. |
| Tool has an override lower than default | Override is applied to that tool. |
| Tool is in `excluded-tools` | Per-tool limit is not applied, but it still counts toward total limit. |
| Total calls reach total limit | Next call is blocked even if that tool has not hit its per-tool limit. |
| Batch has multiple calls with the same tool name | All calls in the batch are added to the per-tool count. |
| Batch has multiple tool names | Each tool is checked individually and the whole batch is checked against the total. |
| New user turn starts | Previous turn's counters are not added to the new turn. |
| Two requests run concurrently | Independent turn counters do not interfere with one another. |
| `THROW` | Manager throws exception; verify tool name, threshold, and partial result. |
| `RETURN_ERROR_RESPONSE` | Threshold-exceeding callback does not run; model receives tool error response. |

Besides unit tests for the manager, add integration tests through `ChatClient` to verify `ToolCallingAdvisor` handles the exception properly and returns the final response. If using user-controlled execution, also test that the caller receives the exception or error response as configured.

## Common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Properties have no effect | Using Spring AI prior to 2.0.1 or manually creating a different manager than the auto-configured one | Verify the version and which manager the advisor actually uses. |
| A tool is capped at the default instead of its override | Key does not match `ToolDefinition.name()` | Check the final tool name seen by the model. |
| Tool exempt from per-tool limit is still blocked | Total limit has been reached | Remember that excluded tools still count toward total calls. |
| New turn counts old tool calls | Conversation history or `UserMessage` boundary built incorrectly | Check the history passed to the manager and where the current turn starts. |
| Caller receives exception despite choosing error response | Manager was constructed elsewhere without the expected config | Inspect the manager injected into `ToolCallingAdvisor` or called directly. |
| Model keeps calling tools after receiving limit error | `RETURN_ERROR_RESPONSE` allows the model to try another path | Keep the total limit, add stop conditions, or return a stop message in the application. |
| Action ran before batch hit threshold | Earlier callbacks in the batch finished before the breach was detected | Inspect the partial result and ensure side effects have audit/idempotency; do not assume rollback. |
| Limits do not prevent a callback from running too long | Limits count invocations, not elapsed time | Add separate timeouts and concurrency limits. |

## Configuration workflow

1. Identify your Spring AI version and verify whether it supports `spring.ai.tools.limits.*`.
2. Choose a per-tool default and total limit based on valid workflows.
3. Set lower overrides for resource-intensive tools or tools with side effects.
4. Exempt from per-tool limits only tools that truly need repeated calls; keep the total limit enabled.
5. Choose `THROW` if the application needs a hard stop, or `RETURN_ERROR_RESPONSE` if you want the model to see the error and try another approach.
6. If using the builder, make sure `ToolCallingAdvisor` uses the configured `ToolCallingManager`.
7. If on an older version, control the loop yourself and validate the entire batch before executing.
8. Test per-turn counting, exceptions, partial results, concurrent requests, and operations with side effects.
9. Combine tool-call limits with timeouts, rate limits, concurrency limits, authorization, and auditing.

Spring AI 2.0.1 and later provide sensible default limits for many use cases and allow overrides by tool name. Treat per-tool limits as policy for each capability, the total limit as the final guardrail for the entire turn, and application-layer controls as protection for time, permissions, and business impact.

## References

- [Spring AI 2.0 Reference — Tool Calling and Tool Call Limits](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 2.0.1 API — DefaultToolCallingManager.Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/model/tool/DefaultToolCallingManager.Builder.html)
- [Spring AI 2.0.1 API — ToolCallLimitBehavior](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/model/tool/ToolCallLimitBehavior.html)
- [Spring AI 2.0.1 API — ToolCallLimitExceededException](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/model/tool/ToolCallLimitExceededException.html)
- [Spring AI Upgrade Notes — Tool Call Limits](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 1.0 Reference — User-Controlled Tool Execution](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
