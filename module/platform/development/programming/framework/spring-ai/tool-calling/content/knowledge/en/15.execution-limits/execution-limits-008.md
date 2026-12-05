# Designing Business Stop Conditions and Cost Budgets

Limiting the number of tool calls controls only part of a tool-calling loop. A turn may stay under `maxTotalToolCalls` yet still consume too many tokens, run past its deadline, call a billed external service, or repeat without getting closer to the goal. Conversely, a task may require several valid lookups yet need to stop immediately once the target business state is satisfied.

Therefore, applications need to design two distinct policy groups:

- **Business stop conditions:** determine when the goal is complete, more input is needed, human approval is required, or continuation is not possible.
- **Resource and cost budgets:** bound model rounds, tool calls, tokens, money, time, retries, and external service costs.

The model may propose the next step, but the application must evaluate actual state and decide whether that step is allowed to run. Never let the model declare completion on its own or decide for itself that it is allowed to spend additional budget.

This lesson uses Spring AI 2.1.0 as its API baseline. Pricing examples use only application-managed formulas and rate cards; do not hard-code fixed unit prices in code because model/provider pricing can change by model, region, token type, and effective date.

## Distinguishing stop conditions from technical limits

An AI task can stop for many reasons. Give each reason an explicit name so the system can respond appropriately and track causes accurately.

| Category | Condition | Example |
|---|---|---|
| Business success | Target state verified by the service. | Found the exact order and its latest shipping status. |
| More data needed | Required input is missing or multiple matching entities exist. | Three customers share the same name; need to ask for the customer ID. |
| Approval required | Action requires human authorization before running. | Refund request exceeds the threshold. |
| Policy denied | Policy or business state forbids the action. | User lacks permission for an order belonging to another tenant. |
| No progress | Consecutive rounds yield no new info or repeat the same tool call. | Model calls the same query with the same arguments while the result never changes. |
| Budget exhausted | Token, monetary, call-count, or round ceiling reached. | Spent the 0.05 USD budget for one turn. |
| Timed out | Request or workflow deadline arrived. | Total elapsed time exceeded 15 seconds. |
| Unrecoverable error | Service or provider failed after the retry policy. | Provider returned an authentication error or business service is unavailable. |
| User cancelled | Valid cancellation signal received. | User clicked stop on a running task. |

Do not collapse everything into a single `FAILED` status. A request awaiting approval, a request out of budget, and a completed request are three different outcomes requiring different handling and user messages.

## Modeling a processing turn as a state machine

Before writing the loop, define valid states and transitions. For example:

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> CHECK_POLICY
    CHECK_POLICY --> NEEDS_INPUT: Missing data
    CHECK_POLICY --> DENIED: Insufficient permissions
    CHECK_POLICY --> CHECK_BUDGET: Valid
    CHECK_BUDGET --> BUDGET_EXCEEDED: Out of budget
    CHECK_BUDGET --> MODEL_CALL: Within budget
    MODEL_CALL --> GOAL_REACHED: Completion criteria met
    MODEL_CALL --> NEEDS_APPROVAL: Human approval required
    MODEL_CALL --> EXECUTE_TOOLS: Valid tool call
    MODEL_CALL --> NO_PROGRESS: No progress
    EXECUTE_TOOLS --> CHECK_BUDGET: New result received
    EXECUTE_TOOLS --> FAILED: Unrecoverable error
    NO_PROGRESS --> MODEL_CALL: Retries remain and new strategy available
    NO_PROGRESS --> PARTIAL: Retries exhausted
    GOAL_REACHED --> COMPLETED
    NEEDS_INPUT --> [*]
    NEEDS_APPROVAL --> [*]
    DENIED --> [*]
    BUDGET_EXCEEDED --> PARTIAL
    COMPLETED --> [*]
    PARTIAL --> [*]
    FAILED --> [*]
```

Every state transition should rely on verifiable data. For example, `GOAL_REACHED` should be confirmed by results from the service or database, not solely by a model-generated reply saying "I'm done."

### Completion conditions must be measurable

A business goal should have explicit completion criteria defined before calling the model:

- Lookup: found the exact single record by identifier with required fields.
- Reporting: collected all required data groups and validated the time range.
- Booking: obtained a booking ID and confirmed status from the booking system.
- Update: service returned success and re-read the new state to verify.
- Refund: transaction passed approval, executed, and returned a payment-system transaction ID.

For multi-step tasks, express the goal as sub-conditions. Do not keep calling tools after all sub-conditions are satisfied; do not mark success when only part of them completed.

## Designing business stop conditions

### Goal completion

When the service confirms the goal is reached, stop the loop even if the model still proposes another tool. One redundant call can raise cost or accidentally mutate already-correct data.

### Missing information or ambiguity

If an identifier, date range, or choice affecting the outcome is missing, stop to ask the user. Do not let the model guess values repeatedly that the user needs to confirm.

### No progress and repeated arguments

Record a minimal trace for each invocation: tool name, hash of canonicalized arguments, result status, and business state after execution. If the same tool with the same arguments repeats without new data, increment `noProgressCount`.

You can stop when:

- The exact same tool and arguments repeat past the allowed count.
- Consecutive rounds do not change business state or the collected dataset.
- The model repeatedly requests an action that was already denied.
- A tool repeatedly returns empty results without a new query strategy.

Do not treat two calls with the same tool name as pointless repetition if the arguments differ or source data changed. No-progress detection rules must consider both goal and outcome, not merely count tool names.

### Approval needed or policy denied

For impactful actions such as payments, deletions, cancellations, or refunds, stop before executing if user or staff approval is needed. Spring AI 2.1.0 includes Tool Call Confirmation: `ToolCallingManager` can pause the whole reply when a call requires confirmation; the application receives pending calls and executes only approved ones. Approver authentication, replay protection, and decision persistence remain the application's responsibility.

If policy denies the action, return `DENIED` or the corresponding business outcome. Never try calling another tool to bypass the same security decision.

## Distinguishing types of budgets

A system should manage budgets across multiple dimensions. Do not use tool call count as a proxy for total cost.

| Budget | Unit | Common scope |
|---|---|---|
| Model call budget | Number of requests to the model | One turn or one workflow. |
| Iteration budget | Number of model/tool rounds | One conversation turn. |
| Tool call budget | Calls per tool and total tools | One turn; Spring AI has separate built-in defaults. |
| Token budget | Prompt tokens, completion tokens, or total tokens | One turn, user, tenant, or billing cycle. |
| Monetary budget | USD or internal currency units | One turn, user, tenant, day, or month. |
| Tool/service budget | Requests, duration, or fees of external APIs | One turn or one tenant. |
| Time budget | Milliseconds/seconds | Request-wide deadline and per-step timeouts. |
| Retry budget | Number of retries | Single tool or entire workflow. |
| Concurrency budget | Number of concurrent tasks | User, tenant, or whole application. |

For example, a request might use two model calls yet have very long prompts; total tokens can be high. A tool call might run only once yet invoke a billed search API. A round might use few tokens yet drag on because an external service is slow. Measure and constrain the right unit.

## Budgeting model costs

### Separating prompt tokens and completion tokens

Spring AI exposes usage metadata from provider responses. With `ChatResponse`, you can read:

```java
ChatResponse response = chatModel.call(prompt);

Usage usage = response.getMetadata().getUsage();
if (usage != null) {
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}
```

`promptTokens` measures processed input; `completionTokens` measures generated output; `totalTokens` is typically their sum. Depending on provider and model, metadata may be missing or include extra details for caching, reasoning, audio, or other modalities. Check what your provider supports.

### Cost estimation formula

Cost cannot be derived from total tokens alone when input and output prices differ. A basic formula:

\[
\text{ModelCost} =
\frac{P_{in}}{10^6}R_{in} +
\frac{P_{out}}{10^6}R_{out}
\]

Where:

- \(P_{in}\): number of billable prompt tokens.
- \(P_{out}\): number of billable completion tokens.
- \(R_{in}\): price per million prompt tokens for the model/plan in use.
- \(R_{out}\): price per million completion tokens.

If the provider has separate pricing for cached input, cache writes, reasoning tokens, or audio/image tokens, expand the formula per usage category. Do not double-count a token group if the provider already includes it inside prompt/completion totals; follow the provider's exact billing rules.

Turn-wide cost should include:

\[
\text{TotalCost} = \sum \text{ModelCost}_i +
\sum \text{ExternalToolCost}_j +
\text{OtherBillableCost}
\]

`ExternalToolCost` may include search query fees, geocoding, OCR, data services, or billed business APIs. Do not record only model spend when downstream tools also incur charges.

### Estimate upfront and settle afterward

Before each model call, the application must estimate maximum cost or reserve a safe buffer:

1. Estimate tokens for the system prompt, conversation history, tool definitions, and user message.
2. Reserve budget for `maxTokens` or the model's corresponding output limit.
3. Use the exact model, deployment region, and rate card for the request.
4. Check whether enough budget remains for the model call and final synthesis step.
5. After the response, read actual usage and settle the reservation.

Estimate tokens with the provider/tokenizer if available. Otherwise, use a conservative estimate with safety headroom; character count is not exact token count. Tool definitions and tool response history also consume prompt tokens in subsequent rounds.

Always reserve part of the budget for the final answer or handoff step. If all funds are spent on search calls, the application may have no budget left to summarize results for the user.

### Do not hard-code pricing tables in code

Store rate cards by provider, model, version, region, and effective timestamp in configuration or a pricing management service. Each record should include unit, token type, currency, effective date, and price source. When calculating historical cost, use the rate card version effective when the request ran rather than retroactively applying current prices to old data.

Numbers in learning examples are illustrative only. Before deploying, retrieve pricing from your provider's official pricing page and convert currencies according to your application's accounting policy.

## Recording usage across multiple Spring AI rounds

In Spring AI 2.1.0, `ChatResponseMetadata` provides `getUsage()` and `getRateLimit()`. `Usage` contains prompt, completion, and total tokens; `RateLimit` can provide request/token limits and reset times if the model implementation maps them from the provider.

Not every provider/model returns usage or rate-limit metadata. When usage is absent, never treat cost as `0`; mark the metric as unknown, use a conservative estimate, and apply a fail-closed policy if a hard cap must be guaranteed. When `getRateLimit()` returns `EmptyRateLimit`, accessors may return `0` due to missing data; do not mistake that for an exhausted real quota.

With `ChatClient`'s automatic tool-calling loop, usage on the final response is accumulated across all model calls within the same exchange. This is the right metric for settlement after the loop ends. `getNativeUsage()` is provider-specific data; it cannot be merged across multiple responses and may be `null` after usage aggregation.

Example reading end-of-turn usage:

```java
ChatResponse response = chatClient.prompt()
        .user(question)
        .tools(tools)
        .call()
        .chatResponse();

Usage usage = response.getMetadata().getUsage();
if (usage != null) {
    budgetLedger.recordUsage(
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens()
    );
}
```

This snippet suits post-exchange measurement and settlement. It does not automatically stop the loop before cost exceeds a threshold, because by the time the final response is received, all internal model calls have already completed.

### Hard budgets must be checked at each round boundary

If you only record usage after `ChatClient.call()`, the application learns total cost only after the advisor finishes the tool-calling loop. To stop before the next model call when budget is nearly exhausted, check at each iteration boundary:

- Use a manual loop with `ChatModel`/`ToolCallingManager`, checking budget before each model call and before tool dispatch.
- Or extend `ToolCallingAdvisor` with version-appropriate hooks/checkers to observe each response's usage and prevent the next iteration under a policy with an explicit stop outcome.

`ToolCallingAdvisor` offers `doAfterCall` to observe each iteration's response and `doBeforeCall` to check before the next iteration. If using a custom advisor, handle both blocking and streaming hooks correspondingly. Never just return `false` from an eligibility checker and assume a response still containing tool calls becomes a valid final answer; the application must translate it into an explicit stop state or prompt the user to continue.

For hard monetary caps, the easiest approach to control is usually manual orchestration: after each response, update usage; before executing tools and before the next model call, check remaining budget.

## Designing BudgetGuard and the cost ledger

Do not scatter cost comparisons across multiple callbacks. Create one component responsible for reading snapshots, reserving budget, recording usage, and deciding whether to allow the next step.

A minimal data model:

```java
public record RunBudget(
        int maxModelCalls,
        int maxIterations,
        int maxToolCalls,
        int maxNoProgressIterations,
        Duration maxDuration,
        BigDecimal maxCost) {
}

public enum StopReason {
    GOAL_REACHED,
    NEEDS_INPUT,
    AWAITING_APPROVAL,
    POLICY_DENIED,
    MODEL_CALL_LIMIT,
    ITERATION_LIMIT,
    TOOL_CALL_LIMIT,
    TOKEN_BUDGET_EXCEEDED,
    COST_BUDGET_EXCEEDED,
    DEADLINE_EXCEEDED,
    NO_PROGRESS,
    CANCELLED,
    PROVIDER_ERROR
}
```

These are application-defined types, not Spring AI APIs. `BudgetGuard` can expose operations:

| Operation | When called | Purpose |
|---|---|---|
| `reserveModelCall(...)` | Before calling the model | Reserves budget based on prompt estimate and output cap. |
| `recordModelUsage(...)` | After each model response | Settles actual tokens and model cost. |
| `reserveToolExecution(...)` | Before running a tool | Checks call counts, expected cost, deadline, and permissions. |
| `recordToolCost(...)` | After a tool finishes | Records external API charges or resource units. |
| `checkBusinessStop(...)` | After receiving a new result | Determines if goal is reached, input is needed, or action is denied. |
| `remainingBudget(...)` | Before each step | Returns remaining tokens, funds, and time. |

### Pseudocode for a budgeted orchestration loop

```java
while (true) {
    StopDecision decision = budgetGuard.checkBeforeModelCall(runState);
    if (decision.shouldStop()) {
        return finishWithStatus(decision.reason(), runState);
    }

    ChatResponse response = chatModel.call(runState.nextPrompt());
    budgetGuard.recordModelUsage(response.getMetadata().getUsage(), runState);

    if (budgetGuard.isCostBudgetExceeded(runState)) {
        return finishWithStatus(StopReason.COST_BUDGET_EXCEEDED, runState);
    }

    if (!response.hasToolCalls()) {
        return verifyBusinessGoalAndFinish(response, runState);
    }

    ToolBatchDecision batch = budgetGuard.checkToolBatch(
            response.getResult().getOutput().getToolCalls(), runState);
    if (batch.requiresApproval()) {
        return finishWithStatus(StopReason.AWAITING_APPROVAL, runState);
    }
    if (batch.shouldStop()) {
        return finishWithStatus(batch.reason(), runState);
    }

    ToolExecutionResult result = toolCallingManager.executeToolCalls(
            runState.nextPrompt(), response);
    budgetGuard.recordToolCosts(result, runState);

    if (result.returnDirect()) {
        return renderDirectResult(result);
    }

    runState = runState.withConversationHistory(result.conversationHistory());
    if (budgetGuard.businessGoalReached(runState)) {
        return finishWithStatus(StopReason.GOAL_REACHED, runState);
    }
}
```

This pseudocode illustrates check ordering, not an as-is compilable class. `RunState`, `StopDecision`, `ToolBatchDecision`, and `BudgetGuard` are application abstractions. In real code, handle responses with no generation, provider errors, cancellation, timeouts, and partial tool results.

Before calling `executeToolCalls(...)`, validate the entire batch if cost, permissions, or approval depend on individual tool calls. The manager can execute multiple calls in one batch; if one call completes and the next hits a limit, the completed part does not roll back automatically. For write operations requiring atomicity, design workflows and idempotency in the service rather than relying on batch tool execution.

## Atomic budget reservations under concurrent requests

If multiple requests from the same user or tenant run concurrently, checking `spent < limit` before calling the model can cause overspending: two requests read the same balance simultaneously and both assume enough budget remains.

Use a ledger with atomic operations:

1. Compute the estimated reservation for the next step.
2. In a single transaction or atomic operation, check `spent + reserved + requested <= limit`.
3. If sufficient, create a reservation with a unique ID tied to the run/request.
4. After the response, settle against actual usage; release unused reservation.
5. If the request times out or is cancelled, resolve expired reservations via a recovery mechanism.

The ledger can live in a database or Redis depending on consistency needs. For financial budgets or tenant quotas, avoid relying solely on an in-memory `AtomicLong` in a single instance because multiple application replicas will maintain separate counters.

Record fields such as `runId`, `tenantRef`, `model`, `priceVersion`, `reservedAmount`, `actualAmount`, `currency`, `status`, and timestamps. Do not store prompts or sensitive arguments in the ledger.

## Deadlines, cancellation, and timeouts

The time budget should be an absolute request-wide deadline, not merely per-call timeouts. Before each step, compute `remaining = deadline - now` and propagate remaining time down to the model client, HTTP client, and service where supported by APIs.

Example workflow with a 20-second deadline:

- First model call takes 4 seconds.
- Lookup tool takes 7 seconds.
- 9 seconds remain for the next model call, additional tools, and the final answer.

Do not start a new step if remaining time is insufficient for a minimum timeout and the final synthesis step. HTTP client timeouts do not stop a tool-calling loop if the advisor keeps retrying; the deadline must be checked between iterations.

When the user cancels, propagate cancellation to running tasks and start no new iterations. If an underlying tool does not support cancellation, rely on timeouts, idempotency, and status checks to prevent tasks from continuing to write data after the caller has left.

## When budget runs out: controlled termination

Exhausting a budget does not always mean returning a technical error. Choose how to end based on the state of data already gathered:

| State at stop time | How to respond |
|---|---|
| Goal reached and verified | Return `COMPLETED` along with verified results. |
| Some useful data collected, though incomplete | Return `PARTIAL`, stating what finished and what is missing. |
| User needs to provide additional data | Return `NEEDS_INPUT` with a specific question. |
| Waiting for approval | Return `AWAITING_APPROVAL` and persist pending state securely. |
| Insufficient permissions | Return `DENIED` with a message that does not leak others' resources. |
| Out of tokens or cost | Return `BUDGET_EXCEEDED`; do not call the model again to explain if budget is already exhausted. |
| Deadline expired | Return `TIMED_OUT` or an appropriate partial status; record which tools completed. |
| No progress | Return `NEEDS_INPUT` or `PARTIAL`, avoiding repeating the same request. |

If you need to summarize results after hitting the model budget, use a deterministic template in the application or pre-reserve budget for one short synthesis call. Never make another model call after declaring that a hard cap was hit.

## Separating budgets by tier

A product often needs multiple budget tiers enforced simultaneously:

| Tier | Example policy | Purpose |
|---|---|---|
| Single conversation turn | Max 12,000 tokens, 0.05 USD, 8 iterations | Prevents a single request from running too long or costing too much. |
| Single user | 0.50 USD per day | Prevents one account from consuming excessive resources. |
| Single tenant | 100 USD per month | Allocates cost across organizational customers. |
| Entire application | Daily/monthly warning thresholds and hard caps | Protects operating budget and provider limits. |
| Single tool | Max 3 calls to a billed search API per turn | Controls expensive external services. |

The numbers above are only examples. Budgets must be grounded in real costs, SLAs, service tiers, and product requirements. When multiple tiers apply together, a request must have sufficient budget across all tiers before proceeding.

## Testing stop conditions and budgets

Test with mock models and a mock ledger so you can generate deterministic usage, costs, and tool-call sequences. Do not rely on a real model to accurately reproduce an expensive loop.

| Scenario | What to verify |
|---|---|
| Goal reached | Stops immediately and invokes no further tools/model calls. |
| Missing required data | Transitions to `NEEDS_INPUT` instead of guessing indefinitely. |
| Tool repeats same arguments | No-progress detector stops at threshold. |
| Model call hits token cap | No subsequent model call is initiated. |
| Final `ChatClient` usage across multiple iterations | Tokens are summed accurately rather than taking only the final call. |
| Usage metadata missing | Applies conservative estimation policy and marks usage unavailable; never treats missing data as zero cost. |
| Prompt cache has separate usage | Computes per provider cache pricing rules without double-counting tokens. |
| Billed external tool | External tool fee is recorded alongside model budget. |
| Two concurrent requests for same tenant | Atomic reservation prevents total spend from exceeding cap due to race conditions. |
| Provider timeout and retries | Retries stay within deadline and retry budget. |
| Approval required | No tool call in the batch runs before a valid decision is made. |
| Part of batch ran before hitting limit | Partial result is recorded; rollback is not assumed. |
| User cancels | Starts no new iteration and handles running tasks per cancellation policy. |
| Budget runs out mid-loop | Returns partial status or budget exceeded per policy; makes no extra model call to explain. |

Track additional metrics: average and p95 cost per turn, input/output tokens, model calls, tool calls by name, iterations, per-step durations, no-progress rate, budget-hit rate, and task completion rate. Do not use raw user IDs or tenant IDs as high-cardinality metric labels.

## Practice exercise

Design an assistant for handling refund requests:

1. Define the business goal: identify the exact order, verify refund eligibility, and obtain approval before creating the transaction.
2. Set example budgets: at most 6 model calls, 8 tool calls, 5 iterations, 15 seconds, and 0.05 USD per turn.
3. Define stop conditions `COMPLETED`, `NEEDS_INPUT`, `AWAITING_APPROVAL`, `DENIED`, `NO_PROGRESS`, `BUDGET_EXCEEDED`, and `TIMED_OUT`.
4. Read usage after each model response and compute cost using a versioned rate card.
5. Reserve budget before each model call and billed tool; settle once actual usage is available.
6. Reserve part of the budget for the final answer.
7. Simulate the model repeating the same tool/arguments and verify the no-progress stop.
8. Run two concurrent requests for the same tenant to test atomic reservation.
9. Simulate timeouts, cancellation, partial batches, and rejected approvals.
10. Verify zero model calls occur after a hard stop.

You are finished when you can explain why a turn stopped, how much budget was spent, what completed, what remains missing, and how the system settles cost without exceeding limits under race conditions.

## Pre-deployment checklist

- [ ] Business goals have measurable completion criteria verified by services.
- [ ] Distinct statuses exist for completed, partial, needs input, awaiting approval, denied, budget exceeded, timeout, and failure.
- [ ] Stop conditions exist for no progress or repeated identical tool arguments.
- [ ] Limits cover model calls, iterations, per-tool calls, and total tool calls.
- [ ] Token budgets separate prompt tokens and completion tokens.
- [ ] Monetary budgets exist per turn and per user/tenant where needed.
- [ ] Rate cards are versioned by provider/model/region/effective date; current prices are not hard-coded.
- [ ] Usage is recorded after each response or summed accurately across multi-step `ChatClient` exchanges.
- [ ] Hard budgets are checked at boundaries before model calls/tool dispatch, not only settled after the automatic loop finishes.
- [ ] Budget is reserved for max output and the final answer.
- [ ] External service fees, retries, and caching are billed accurately per provider rules.
- [ ] Budget reservations are safe under concurrent requests and multiple replicas.
- [ ] Overall deadline, per-step timeouts, cancellation, and retry budgets are enforced.
- [ ] Write operations enforce authorization, confirmation, idempotency, and auditing.
- [ ] On stopping, the system returns the status and verified partial results; never claims completion on partial results.
- [ ] Tests cover no-progress, budget exhaustion, missing usage, race conditions, timeouts, and partial execution.

## References

- [Spring AI 2.1.0 – Chat Response Metadata and Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1.0 – Tool Calling and Tool Call Limits](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – ToolCallingAdvisor and Orchestration Hooks](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 – Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
