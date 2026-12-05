# Observing Halted Loops, Exceeded Limits, and Denied Actions

When using Spring AI tool calling, a single `ChatClient` invocation can lead to multiple model calls and multiple tool executions. The loop can finish normally, return a result directly, **pause** because confirmation is required, **hit a limit** because tools were called too many times, or fail before an answer is produced. A tool call can also be **denied** by a user decision or an authorization policy.

These situations are easily conflated in telemetry. For example, a response with empty text is not necessarily an error: it could be a reply awaiting approval. A tool call blocked due to a limit does not mean the callback ran. Conversely, when a batch executes a few tools before exceeding a limit, **partial business side effects may already have occurred**.

In the `SPRING_AI_TOOL_CALLING` module, the model only proposes tool calls by name and arguments; `ToolCallingManager` orchestrates execution, `ToolCallback` runs Java code, and business services enforce permissions. Observability must reflect **the exact execution point and actual business state**, rather than looking only at text returned by the model.

## 1. Observability Goals

After completing this lesson, you should be able to distinguish and measure:

1. Whether the loop **completed**, **paused**, **was blocked**, **failed**, or **was cancelled**.
2. How many tool calls the model **proposed** versus how many times callbacks actually **ran**.
3. Whether an exceeded cap was **per-tool** or **total per turn**; whether the application **stopped** or **returned an error to the model to continue**.
4. Whether an action was denied by the **approver**, **authorization policy**, **validation**, or **tool call limit**.
5. Which operations in a batch may have executed before stopping and how their side effects should be reconciled.
6. Which telemetry fields are sufficient to diagnose incidents without putting prompts, arguments, results, or personal data into logs.

Observability only reports **what happened**. It does not enforce authorization, confirmation, idempotency, rollback, or recovery on its own.

## 2. Loop Model and Possible Stop Points

`ToolCallingAdvisor` is auto-registered in Spring AI 2.x's `ChatClient`, unless the application replaced it with another `ToolAdvisor` or explicitly opted out. The advisor sends tool definitions to the model, receives `ChatResponse`, hands tool calls to `ToolCallingManager`, appends tool results to history, and calls the model again.

```mermaid
flowchart TD
    U[ChatClient request] --> M[ChatModel returns response]
    M --> C{Has tool calls?}
    C -->|No| FINAL[FINAL_ANSWER]
    C -->|Yes| APPROVAL{Any call needs confirmation?}
    APPROVAL -->|Yes| PAUSE[WAITING_APPROVAL: entire batch unexecuted]
    APPROVAL -->|No| LIMIT{Within limits?}
    LIMIT -->|No, THROW| STOP[LIMIT_REACHED: stop loop]
    LIMIT -->|No, RETURN_ERROR_RESPONSE| SYNTH[Synthetic tool error: callback not called]
    LIMIT -->|Yes| EXEC[ToolCallback executes]
    EXEC --> AUTH{Business authorization and validation}
    AUTH -->|Denied| DENY[AUTHORIZATION_DENIED or VALIDATION_REJECTED]
    AUTH -->|Allowed| RESULT[Tool result, possible side effect]
    RESULT --> DIRECT{returnDirect for entire batch?}
    DIRECT -->|Yes| RD[RETURN_DIRECT]
    DIRECT -->|No| M
    SYNTH --> M
    DENY --> FAIL_OR_MESSAGE[Propagate error or sanitized result]
    FAIL_OR_MESSAGE --> M
```

This diagram shows **conceptual branches**. In actual implementations, business errors may be converted into tool responses by an exception processor or thrown to the caller; if an exception is thrown, it **does not loop back to the model along the branch above**. In a multi-tool batch, one tool may finish before another fails or hits a limit.

## 3. Defining States to Avoid Confusion

Spring AI provides specific responses, metadata, and exceptions. For consistent operations, the application should add a **dedicated state taxonomy**:

| Application State | Meaning | Did Callback Run? | Next Step |
|---|---|---|---|
| `FINAL_ANSWER` | Model returned an answer with no remaining tool calls | May have run in earlier rounds | Return result to caller |
| `RETURN_DIRECT` | Tool result returned directly without calling model again | Yes | Return result per contract |
| `WAITING_APPROVAL` | Assistant reply contains call(s) needing approval; loop paused | No call in the **pending batch** ran | Save paused reply and await decision |
| `APPROVAL_DENIED` | Approver rejected a tool call | Denied call did not run | Record decision, add denial message to history |
| `AUTHORIZATION_DENIED` | Service/policy denied resource execution | Callback may have dispatched, but side effect was blocked | Record security event; do not auto-retry |
| `LIMIT_REACHED` | Exceeded tool call limit under `THROW` behavior | Exceeding call did not run; prior calls may have run | Stop and inspect partial results |
| `LIMIT_SKIPPED` | Exceeded limit under `RETURN_ERROR_RESPONSE` | Exceeding call skipped | Model receives error and may continue |
| `TOOL_EXECUTION_FAILED` | Callback/service failed | May have started; side effect is not guaranteed absent | Follow error/retry/idempotency policy |
| `CANCELLED` | Caller cancelled subscription/request | Depends on cancellation timing | Clean up resources and reconcile effects |
| `TIMED_OUT` | Exceeded request or tool deadline | Unknown if callback already sent outbound command | Reconcile by operation ID |

These are **suggested application state codes**, not a built-in Spring AI enum. Turn state and tool-call state are two separate layers: a turn can be `WAITING_APPROVAL` while tools from earlier rounds have already succeeded.

## 4. Distinguishing Proposals, Dispatch, and Side Effects

Never rely on a single `tool.calls` counter to describe everything. Separate:

| Event | Collection Point | Proves Business Effect? |
|---|---|---|
| `tool_requested` | Assistant response has `getToolCalls()` | No |
| `tool_awaiting_approval` | Confirmation metadata indicates paused reply | No |
| `tool_dispatched` | Manager/callback begins running | Not yet |
| `tool_authorization_denied` | Service authorization rejects | No, if fail-closed works properly |
| `tool_execution_succeeded` | Callback returns result | External transaction not guaranteed reconciled yet |
| `business_operation_committed` | Operation ledger/transaction records success | Yes, per business contract |
| `tool_limit_exceeded` | Manager blocks call due to limit | Blocked call did not run |
| `tool_response_emitted` | Tool result added to history | Does not prove callback just ran: response may be deny/synthetic error |

A write tool like `sendInvoice` may produce a side effect and then hit a network timeout before returning. Therefore, `TOOL_EXECUTION_FAILED` does not automatically prove `business_operation_committed=false`. For write workflows, the **operation ledger** and the target system's transaction ID are the source of truth for reconciliation.

## 5. Micrometer Observations Provided by Spring AI

Spring AI uses Micrometer Observation to measure `ChatClient`, `ChatModel`, and tool activity:

| Observation/Metric | Scope | Example Information |
|---|---|---|
| `spring.ai.chat.client` | One `ChatClient.call()` or `.stream()` invocation | Total request duration and trace context |
| `gen_ai.client.operation` | Model call | Model, provider, token usage, finish reason |
| `spring.ai.tool` | Tool execution during interaction | Tool name, duration, tool call ID, metadata |
| `gen_ai.client.token.usage` | Token usage metric | Input/output tokens per model operation |

`spring.ai.tool` carries attributes such as `gen_ai.operation.name=execute_tool`, `spring.ai.kind=tool_call`, `spring.ai.tool.definition.name`, `spring.ai.tool.type`, and `spring.ai.tool.call.id`. Definition metadata may include description and input schema.

**Key takeaway:** a tool call **denied before callback execution**, **blocked by a limit**, or **awaiting confirmation** may not produce a corresponding tool execution span. Do not use `spring.ai.tool` span counts to conclude every model-proposed call executed, and do not treat an absent span as absolute proof that no effect occurred: sampling, exporters, process crashes, or custom instrumentation paths can all cause spans to be missing.

Add audits/metrics **at the exact decision branches** to capture `WAITING_APPROVAL`, `LIMIT_REACHED`, and `APPROVAL_DENIED`.

## 6. Safe Observability Configuration

In production, keep conversation content, tool inputs, and tool outputs **excluded** from telemetry by default:

```yaml
spring:
  ai:
    chat:
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
```

These options default to `false` in Spring AI documentation. Enabling `spring.ai.tools.observations.include-content=true` exports tool arguments and results as span attributes. Enabling prompt/completion logging can send user content, tool results, and secrets into logs.

Even with content disabled, **tool names, descriptions, input schemas, or IDs in traces** can still reveal system structure or resource identities. Never put emails, card numbers, user IDs, or JSON arguments into metric tags. In diagnostic logs, prefer random correlation IDs, hashes, or tokenized IDs where appropriate.

## 7. Tool Call Limits: Per-Tool and Per-Turn Total

Spring AI 2.1's `DefaultToolCallingManager` provides limits on how many times tools can be called in a single turn:

| Limit | Default | Meaning |
|---|---:|---|
| `maxCallsPerTool` | 40 | Maximum invocations for a single tool name in a turn |
| `maxTotalToolCalls` | 150 | Total tool calls across a turn |
| `maxCallsPerTool("tool", n)` | No override | Sets a dedicated cap for a specific tool |
| `excludeToolFromLimit("name")` | Not excluded | Removes the per-tool cap for that tool, while still counting toward total |
| `onLimitExceeded` | `THROW` | Choose to halt immediately or return a synthetic error response |

Example programmatic configuration:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxCallsPerTool("searchProducts", 15)
        .maxTotalToolCalls(30)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolCallingManager(manager)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();
```

Do not set limits based solely on model capabilities; account for latency, token budgets, API fees, and cumulative business impact risk. Write tools may require much lower quotas enforced by application services/policies.

## 8. Configuring Limits via Spring Boot Properties

When using Spring Boot auto-configuration, limits can be set via properties:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 8
        max-calls-per-tool:
          searchProducts: 15
          cancelOrder: 2
        max-total-tool-calls: 30
        on-limit-exceeded: THROW
```

A value of `-1` can disable a specific limit. In business systems, avoid disabling limits entirely without equivalent safeguards at the application layer.

Manager limits are counted **per turn**, based on `ToolResponseMessage`s since the latest `UserMessage` in the prompt; it is not a global counter on the singleton manager. Rounds within the same turn must retain full history for the manager to count accurately. When resuming confirmation with a prompt missing prior rounds, earlier calls may no longer be counted during that resume step.

Do not treat `maxTotalToolCalls` as a per-user/day quota, per-tenant/month quota, or monetary budget. Durable quotas must be stored and enforced in dedicated services.

## 9. When a Limit Is Exceeded with `THROW`

`ToolCallLimitBehavior.THROW` is the default behavior. When a limit is exceeded:

1. `DefaultToolCallingManager` throws `ToolCallLimitExceededException`.
2. The exception carries the offending tool name (may be `null` if total limit was hit), the limit, and the partial `ToolExecutionResult` completed in the current batch.
3. On the automatic path, `ToolCallingAdvisor` catches the exception and returns **a final generation** reflecting the limit violation.
4. The finish reason is `ToolCallLimitExceededException.FINISH_REASON`.
5. Tool responses that succeeded earlier in the batch are preserved under `METADATA_PARTIAL_TOOL_RESPONSES` metadata rather than disappearing just because a subsequent call was blocked.

The fifth point is critical: **stopping the loop does not roll back previously executed tools**. If the first tool cancelled a transaction and the second tool hit the limit, the system must record that the transaction was cancelled rather than reporting that the entire batch never ran.

The application should classify final responses using finish reason and metadata, not by checking whether `.content()` is present or empty. User-facing messages should clearly communicate partial results whenever they affect business state.

## 10. When a Limit Is Exceeded with `RETURN_ERROR_RESPONSE`

With:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(5)
        .maxTotalToolCalls(20)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

the manager **does not invoke the callback that exceeded the limit**. It creates a synthetic `ToolResponse` containing a limit message so the model knows the tool was blocked and can continue the conversation.

Differences from `THROW`:

| | `THROW` | `RETURN_ERROR_RESPONSE` |
|---|---|---|
 Callback exceeding limit | Does not run | Does not run |
 Automatic orchestration | Advisor ends with a special finish reason | Model receives error tool result and may continue |
 How to observe | Final response/finish reason + partial metadata | Synthetic tool response + application-logged limit event |
 Risk | Possible side effects from earlier calls in batch | Model may keep retrying, inflating tokens/cost |
 Manual `ToolCallingManager` | Caller catches `ToolCallLimitExceededException` | Caller receives `ToolExecutionResult` containing error response |

With **manual orchestration**, there is no `ToolCallingAdvisor` to convert the exception into a final generation. Callers must catch `ToolCallLimitExceededException` when using `THROW` and handle state/partial results explicitly.

If using `RETURN_ERROR_RESPONSE`, enforce a model round cap or overall deadline so the model cannot endlessly retry calls that already exceeded limits.

## 11. Detecting Limits in `ChatResponse`

For the automatic `ChatClient` path using `THROW`, Spring AI provides `ToolCallLimitExceededException.FINISH_REASON`. The application can inspect the generation's finish reason:

```java
ChatResponse response = chatClient.prompt()
        .user(question)
        .tools(tools)
        .call()
        .chatResponse();

String finishReason = response.getResult().getMetadata().getFinishReason();

if (ToolCallLimitExceededException.FINISH_REASON.equals(finishReason)) {
    loopTelemetry.recordLimitReached("tool_limit", "stop");

    // Read partial tool responses metadata per your API/version.
    // Do not assume no callbacks in the batch ran.
}
```

`loopTelemetry` is an illustrative application component. Do not log raw `ChatResponse` objects, as they may contain tool arguments, results, and user content. With streaming, inspect the final response/finish reason after properly aggregating the stream; never interpret an incomplete fragment as the final response.

## 12. Observing Confirmation Pauses

Tool Call Confirmation is available since Spring AI 2.1. A tool annotated with `@Tool(requiresConfirmation = true)` or matched by a `ToolCallConfirmationPolicy` requires an authorized decision.

Notably, **if any tool call in an assistant reply requires confirmation, the manager pauses the entire reply before executing any call in that reply**. `ToolCallingAdvisor` catches `ToolCallConfirmationRequiredException`, stops the loop, and returns the paused `ChatResponse` with metadata containing awaiting keys.

Do not classify a paused reply as a model error just because its text is empty. On the blocking path:

```java
ChatResponse reply = chatClient.prompt()
        .user("Book flight VN204")
        .tools(bookingTools)
        .call()
        .chatResponse();

List<String> pendingKeys = ToolCallDecisions.awaitingDecision(reply);

if (!pendingKeys.isEmpty()) {
    loopTelemetry.recordApprovalPending(pendingKeys.size());
    approvalStore.savePausedReply(reply, authenticatedActorId);
    // Return 202 Accepted or WAITING_APPROVAL status to the API client.
}
```

`approvalStore` and `loopTelemetry` are application abstractions. Persist the paused reply in server-side storage tamper-proof from the client, and **do not log the full paused reply** into telemetry.

## 13. Streaming Pause: Don't Inspect Only the Aggregated Response

With `.stream().chatResponse()`, `awaitingDecision` information is attached to the **last chunk** of the paused reply. Spring AI documentation notes that the aggregated response may not preserve awaiting keys.

Conceptual example:

```java
List<ChatResponse> chunks = chatClient.prompt()
        .user(question)
        .tools(bookingTools)
        .stream()
        .chatResponse()
        .collectList()
        .block();

if (!chunks.isEmpty()) {
    ChatResponse last = chunks.get(chunks.size() - 1);
    List<String> awaiting = ToolCallDecisions.awaitingDecision(last);
    if (!awaiting.isEmpty()) {
        loopTelemetry.recordApprovalPending(awaiting.size());
    }
}
```

This illustrates detection logic; in production, keep the reactive pipeline rather than calling `collectList().block()` on an event loop. Use `doOnNext` to inspect the final chunk's metadata, `doOnError` for errors, and `doFinally` for completion/cancellation. Do not equate `.stream().content()` finishing with the tool loop completing: streamed content is often empty while awaiting approval.

## 14. Observing Approver-Denied Actions

When resuming a paused reply, the application supplies **one decision per tool call in the reply**:

```java
ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call_1"),
        ToolCallDecision.deny(
                "call_2",
                "User declined sending notification."));

ToolExecutionResult result = toolCallingManager.executeToolCalls(
        originalPrompt,
        serverStoredPausedReply,
        decisions);
```

A `deny` call **never runs its callback**. The manager creates a tool result containing the denial message so the model knows the action was not performed. Allowed calls may run; the batch can contain both executed results and denied results.

The best audit collection point is the **application approval handler**, right when it authenticates the approver and durably stores the decision:

```java
approvalEvents.record(
        approvalId,
        sanitizedToolName,
        ApprovalOutcome.DENIED,
        "USER_DECLINED");
```

Never infer `APPROVAL_DENIED` merely from the absence of a callback observation: callbacks also do not run on timeouts, limits, un-dispatched calls, or pre-execution failures.

The denial message is fed back to the model as tool input; Spring AI does not sanitize it automatically. Never embed sensitive details or untrusted text inside denial explanations.

## 15. Approval Denied Differs from Authorization Denied

These two events require distinct codes:

| | `APPROVAL_DENIED` | `AUTHORIZATION_DENIED` |
|---|---|---|
 Denying actor/policy | Approver or approval workflow | Authorization policy in callback/service |
 Timing | Before running the denied call during resume | While executing business action at runtime |
 Denied callback | Not dispatched | Callback may have started before policy threw |
 Suggested reason codes | `USER_DECLINED`, `EXPIRED` | `TENANT_MISMATCH`, `INSUFFICIENT_PERMISSION` |
 Retryability | Requires a new approval per contract | Never auto-retry to bypass permissions |
 Audit | Approval ID, deciding actor, tool key | Actor, resource scope, permission, policy version |

Example `@Tool` with an authorization check:

```java
@Tool(description = "Cancel an order authorized by the user.",
      requiresConfirmation = true)
public CancellationReceipt cancelOrder(
        String orderId,
        ToolContext context) {

    AuthenticatedActor actor = actorResolver.fromTrustedToolContext(context);
    orderAuthorization.requireCanCancel(actor, orderId);
    return orderService.cancelWithIdempotency(actor, orderId);
}
```

The illustrative services/DTOs belong to the application. `requiresConfirmation` does not replace `orderAuthorization.requireCanCancel(...)`. Permissions can be revoked between the moment a user clicks approve and when the callback executes, so authorization must be re-checked in the business service.

## 16. Runtime Exceptions Can Be Sent Back to the Model

Spring AI uses `ToolExecutionExceptionProcessor` to decide whether callback errors become tool results or propagate to the caller. By default:

- Properly wrapped `RuntimeException`s inside `ToolExecutionException` may have their messages returned to the model.
- Checked exceptions and `Error`s propagate.
- `spring.ai.tools.throw-exception-on-error=true` forces throwing errors to the caller.

This affects telemetry: if `AccessDeniedException` or another business error is turned into a tool result, the HTTP request can still return `200` and the model keeps conversing. **Never rely solely on HTTP status or the final answer** to detect authorization denials.

Emit a security audit event right where the policy denies access, independent of whether the exception processor returns errors to the model. For critical permission errors, consider allowlisting `rethrowExceptions` or using a custom processor so the application cleanly separates permission denials from recoverable errors.

## 17. Paused Is Not Denied

Keep these states strictly separate:

| State | Meaning | Should Record `denied`? |
|---|---|---|
 `WAITING_APPROVAL` | No decision yet | No |
 `APPROVED` | Permitted, though possibly not run yet | No |
 `APPROVAL_DENIED` | Authorized person chose deny | Yes |
 `EXPIRED` | Approval window timed out | Should not be lumped into user denial |
 `ABANDONED_PAUSE` | User sent a new turn, superseding the old pause | Not proof the user actively denied |
 `AUTHORIZATION_DENIED` | Service rejected due to insufficient permissions | Yes, with a reason distinct from approval denial |

With Session Memory in Spring AI 2.1, `SessionTurnAdvisor` may insert a neutral message like `No result was recorded for this tool call.` to close an open tool call from a prior turn and keep history valid. That does **not** guarantee the callback never ran; the callback might have caused a side effect before the process crashed prior to recording the tool response.

If a workflow must audit user rejections, record an explicit `deny` decision when the user rejects and before accepting a new turn. Once a new turn has been accepted, never resume the stale paused reply.

## 18. Observing Loops That Return Directly

A tool with `returnDirect=true` can instruct Spring AI to return its result straight to the caller instead of sending it back to the model to rewrite. `ToolCallingAdvisor` exits the loop after the manager returns the direct result, provided the batch's `returnDirect` condition is satisfied.

The suggested state is `RETURN_DIRECT`, not `LOOP_ABORTED` or `LIMIT_REACHED`. If the model emits no extra final assistant text, that is intentional per contract.

When a reply contains multiple tool calls, `returnDirect` only takes effect if every call in the batch has `returnDirect=true` metadata. With confirmation, denying one call causes the manager to send results back to the model instead of returning directly per contract.

## 19. Observing End-of-Loop via Advisors

In Spring AI, you can place an observer advisor **inside** `ToolCallingAdvisor` with an order greater than `ToolCallingAdvisor.DEFAULT_ORDER` to see each model iteration, or place an observer **outside** to see the final response of the whole turn.

```java
public final class LoopTurnObserver implements CallAdvisor {

    private final LoopTelemetry telemetry;

    public LoopTurnObserver(LoopTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    @Override
    public String getName() {
        return "loop-turn-observer";
    }

    @Override
    public int getOrder() {
        // Lower than tool loop order (+300) to observe the entire turn.
        return Ordered.HIGHEST_PRECEDENCE + 250;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        try {
            ChatClientResponse response = chain.nextCall(request);
            ChatResponse chatResponse = response.chatResponse();
            if (chatResponse != null) {
                telemetry.classifyFinalResponse(chatResponse);
            }
            return response;
        }
        catch (RuntimeException ex) {
            telemetry.recordLoopFailure(ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
```

This is an application observer; `LoopTelemetry` must inspect finish reasons and confirmation metadata itself while emitting sanitized events. Never use `response.chatResponse().getResult().getOutput().getText()` to guess why the loop stopped. A plain observer must **not** implement `ToolAdvisor` or invoke `ToolCallingManager`, avoiding running tools twice.

For streaming, implement `StreamAdvisor` using `Flux.doOnNext/doOnError/doFinally`. `doFinally` helps detect `CANCEL`, but does not guarantee callbacks rolled back; it is only a reactive subscription lifecycle signal.

## 20. Distinguishing Observers Inside vs. Outside the Loop

| Position | Example Order | What It Observes | What It Cannot Prove Alone |
|---|---:|---|---|
 Outside `ToolCallingAdvisor` loop | `HIGHEST_PRECEDENCE + 250` | Final response, turn duration, finish reason / paused reply | Number of callbacks executed |
 Inside loop | `HIGHEST_PRECEDENCE + 400` | Each model request/response, tool call intents, partial stream chunks | Whether a tool call committed business state |
 Inside `ToolCallback` | Not an advisor order | Dispatch, callback duration, exceptions | External transaction status if response is lost |
 Business service / operation ledger | Transaction and idempotency scoped | Commits, authorization denials, operation state | How many turns the model took |

Combining multiple measurement points lets you distinguish a turn with `2` model iterations, `3` tool requests, `2` dispatched callbacks, and `1` committed business mutation.

## 21. Designing Audit Event Schemas

Use structured event data. Example:

```json
{
  "eventType": "TOOL_CALL_REJECTED",
  "outcome": "APPROVAL_DENIED",
  "reasonCode": "USER_DECLINED",
  "toolName": "sendInvoice",
  "requestTraceId": "trace-9ab3",
  "approvalRef": "opaque-approval-reference",
  "loopIteration": 2,
  "executed": false,
  "occurredAt": "2026-11-27T12:00:00Z"
}
```

These values are **purely mock data**, not a required Spring AI event format. Avoid adding raw `arguments`, `responseData`, prompts, stack traces, or personal identities to events.

A practical schema typically includes:

- `eventType`, `outcome`, `reasonCode` from fixed allowlists.
- Normalized `toolName`, and `toolCallId` or sanitized reference in traces (never as metric tags).
- Server-managed `requestTraceId`, `conversationRef`, and `approvalRef`.
- `loopIteration`, `requestedToolCount`, `executedToolCount`, `limitType`, `configuredLimit`.
- `operationRef` and `businessEffectStatus` when tools perform writes.
- `durationMs` and `occurredAt`.

When a call is denied due to permissions, `reasonCode=INSUFFICIENT_PERMISSION` is far better than dumping permission details, user names, or resource data into logs.

## 22. Low-Cardinality Metrics and High-Cardinality Traces

Micrometer metrics are not suited for arbitrary values:

| Field | Use as Metric Tag? | Explanation |
|---|---|---|
 `eventType` | Yes | Finite value set |
 `outcome` | Yes | `SUCCESS`, `DENIED`, `LIMIT`, `FAILED`... |
 `toolName` | Conditionally | Finite catalog; cap names from dynamic MCP/tools |
 `limitType` | Yes | `PER_TOOL`, `TOTAL` |
 `reasonCode` | Yes, via allowlist | Never allow free-form messages |
 `requestId` | No | Cardinality grows with every request |
 `toolCallId` | No | Very high cardinality |
 `actorId`, `tenantId` | No, unless designed for bounded aggregation | Can leak identity and cause cardinality explosions |
 `arguments`, `responseData` | No | Sensitive content, unbounded size |

Example application counter:

```java
public final class LoopTelemetry {

    private final MeterRegistry registry;

    public LoopTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordOutcome(String outcome, String reasonCode) {
        registry.counter(
                "app.ai.tool.loop.outcomes",
                "outcome", requireKnownOutcome(outcome),
                "reason", requireKnownReason(reasonCode))
            .increment();
    }
}
```

`requireKnownOutcome` and `requireKnownReason` are application-implemented helpers accepting only values from fixed enums. Never derive tags directly from model-generated text, JDBC errors, or user messages.

## 23. Avoiding Double-Counting the Same Event

The same situation can pass through multiple instrumentation points:

- Manager detects limit exceeded.
- Advisor produces a final generation with `ToolCallLimitExceededException.FINISH_REASON`.
- Outer advisor classifies the final response.
- Controller sees the final response and increments a counter.

If all four increment `limit_reached_total`, dashboards will report four limit breaches for a single incident. Assign clear roles:

1. **Manager/policy boundary** emits `TOOL_CALL_LIMIT_REJECTED` per blocked tool call.
2. **Outer turn observer** emits `LOOP_STOPPED_BY_LIMIT` once per turn.
3. **Business service** records `OPERATION_COMMITTED` by operation ID; do not re-increment on callback retries.

In systems with retries, to ensure exactly-once or deduplicated at-least-once auditing, add a stable `eventId` and a unique constraint in the audit store. Distinguish **attempt** counts from **business commit** counts so orchestration bugs are not hidden.

## 24. Which Alerts Are Actually Useful?

A good dashboard does more than count errors. It should answer "why was there no result?" and "did any side effect already happen?".

| Metric / Alert | Suggested Condition | Operational Action |
|---|---|---|
 `tool_limit_reached_rate` | Sudden spike by tool/workflow | Check prompt, tool results, loop logic, budget |
 `approval_pending_age` | Pause exists past approval SLA | Remind approver or expire pause per policy |
 `approval_denied_rate` | Many actions rejected by users | Inspect UI preview, impact description, tool selection quality |
 `authorization_denied_rate` | Spike by tool or tenant (safe aggregation) | Investigate policy drift, abuse, unauthorized access |
 `tool_error_response_rate` | Runtime errors seen by model rising | Check service contracts, validation, and provider |
 `unknown_outcome_count` | Write operations with uncertain commit status | Reconcile provider and idempotency ledger |
 `loop_cancel_rate` | Many streaming requests cancelled | Check UX/network/deadlines and still-running tool states |
 `partial_batch_effects` | Limit hit after some tools succeeded | Check business consistency and audit receipts |

Set thresholds against real baselines rather than treating every `APPROVAL_DENIED` as a security incident. Users rejecting an action may simply show the confirmation system is working properly.

## 25. Testing Each Scenario

An integration test suite with a fake model and fake callbacks should assert **response**, **telemetry**, and **business effects**:

| Scenario | Response / Metadata | Telemetry to Record | Callback / Side Effect |
|---|---|---|---|
 No tool call | Final answer | `FINAL_ANSWER` | Did not run |
 One read tool then final | Final answer | `tool_requested`, `tool_executed` | One callback |
 Tool with `returnDirect` | Direct tool result | `RETURN_DIRECT` | One callback, no extra model call |
 Tool requiring confirmation | Paused reply, awaiting keys | `WAITING_APPROVAL` | No call in paused batch ran |
 User denies | Denial tool response | `APPROVAL_DENIED` | Denied callback did not run |
 Service denies permission | Error/exception per processor | `AUTHORIZATION_DENIED` | No mutation |
 Exceeds per-tool limit / THROW | Special finish reason | `LIMIT_REACHED` + `PER_TOOL` | Blocked call did not run |
 Exceeds total limit / THROW | Special finish reason | `LIMIT_REACHED` + `TOTAL` | Blocked call did not run |
 Exceeds limit / RETURN_ERROR_RESPONSE | Synthetic tool result | `LIMIT_SKIPPED`, model may continue | Blocked call did not run |
 Two calls, first succeeds, second hits limit | Final response + partial metadata | Limit + partial effect event | Only first call ran |
 Manual manager with THROW | Exception to caller | `LIMIT_REACHED` at caller | Partial effects possible |
 Streaming cancel | Reactive CANCEL | `CANCELLED` | Check operation state independently |
 Write callback then timeout | No reliable success response | `UNKNOWN_OUTCOME` | Reconcile via operation ID |
 Replay paused reply twice | Framework does not auto-dedupe | `DUPLICATE_RESUME` from approval store | Operation ledger blocks second effect |

Every test should assert **how many times callbacks were invoked**, not merely the assistant's final text. When testing limits on a manager that counts from history, build prompts with appropriate `ToolResponseMessage`s instead of repeating calls without updating history.

## 26. Example Confirmation and Denial Tests

The pseudocode below separates pause detection from callback execution:

```java
@Test
void pausedToolCallIsNotExecutedBeforeApproval() {
    ChatResponse reply = fakeChatClientCallThatRequestsBooking();

    assertThat(ToolCallDecisions.awaitingDecision(reply)).isNotEmpty();
    verify(bookingService, never()).book(any());
    verify(loopTelemetry).recordApprovalPending(anyInt());
}

@Test
void deniedDecisionNeverInvokesTheDeniedTool() {
    ToolCallDecisions decisions = ToolCallDecisions.of(
            ToolCallDecision.deny("call_booking", "User declined."));

    toolCallingManager.executeToolCalls(
            originalPrompt, storedPausedReply, decisions);

    verify(bookingService, never()).book(any());
    verify(approvalEvents).recordDenied(eq("call_booking"), anyString());
}
```

Helpers `fakeChatClientCallThatRequestsBooking()`, `approvalEvents`, `storedPausedReply`, and `originalPrompt` are illustrative application test fixtures; the snippet is not a complete test class. If a reply contains multiple tool calls, `ToolCallDecisions` must provide a decision for **every** call, even calls not marked as requiring confirmation.

## 27. Testing Limits and Partial Batches

Example test strategy using a callback spy:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(1)
        .maxTotalToolCalls(2)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

// Fake model returns a batch with multiple tool calls exceeding the budget.
// A valid callback may run before a subsequent call exceeds the limit.
// Verify:
// - ChatClient finish reason when using ToolCallingAdvisor.
// - partial ToolExecutionResult inside limit exception/metadata.
// - count of executed callbacks and committed business operations.
// - calls exceeding the limit were never dispatched.
```

To test `RETURN_ERROR_RESPONSE`, configure the same limits with the alternate behavior and verify the blocked tool produces an error response instead of throwing an exception; the model may still generate another turn. Separate call limits from round/deadline caps to catch runaway loops.

## 28. Operational Scenario: Cancellation Hit Limit After Checking Status

Suppose a user asks to inspect and cancel order `ORD-2048`:

1. Model requests `getOrderStatus`: read callback returns status, `spring.ai.tool` observation records one execution.
2. Model requests `previewCancellation`: read-only callback returns cancellation fee.
3. Model proposes `cancelOrder`: tool requires confirmation; loop pauses, **not cancelled yet**.
4. Approver allows, application claims `operationId`; callback re-checks permissions and status.
5. If `cancelOrder` executes successfully, operation ledger records the receipt and audits `BUSINESS_OPERATION_COMMITTED`.
6. If another tool in the batch exceeds the limit immediately afterward, the final response may carry the limit finish reason alongside partial tool responses.

**Never report "cancellation failed" merely because the turn ended with a limit.** Check the operation ledger to see whether `cancelOrder` executed. Conversely, a denied `cancelOrder` request must be recorded separately as `APPROVAL_DENIED` with no mutation receipt.

This scenario shows why at least three data sources are needed: **model/advisor telemetry**, **manager/approval events**, and the **business operation ledger**.

## 29. Common Observability Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
 Counting `AssistantMessage.ToolCall` as executed tools | Inflates impact counts | Separate requested/dispatched/committed |
 Checking `.content()` to tell if paused | Misses awaiting-approval state | Check `ToolCallDecisions.awaitingDecision(response)` |
 Treating `HTTP 200` as proof all tools succeeded | Runtime tool errors may go back to model | Record domain outcomes in callbacks/services |
 Treating `RETURN_ERROR_RESPONSE` as an exception | Misses skipped calls while model keeps running | Log limit decisions or inspect synthetic results |
 Treating `THROW` as batch rollback | Misses partial side effects | Read partial metadata, reconcile operation ledger |
 Merging `WAITING_APPROVAL` and `APPROVAL_DENIED` | Audits falsely claim user denied before deciding | Use separate states; log deny only on decision |
 Treating absence of tool span as no side effect | Sampling/exporters can drop data | Combine ledger with durable auditing |
 Using exception messages as metric tags | Data leaks, high cardinality | Use allowlisted `reasonCode`s |
 Logging raw tool arguments/results | Leaks internal data, PII, secrets | Keep content off by default; log metadata only |
 Retrying write operations after timeout without reconciling | Duplicate mutations | Idempotency and reconciliation |
 Using unsynchronized callback counters in singleton advisor | Cross-request miscounts | Thread-safe counters scoped per turn |
 Testing only a single tool call | Misses partial batch behavior | Test batches + limits + denials + cancellations |

## 30. Implementation Checklist

- Every turn has a clear outcome: final, direct, paused, limited, failed, cancelled, or timed out.
- Separate model-requested, manager-dispatched, callback-finished, and business-committed events.
- Never infer business side effects solely from output text or tool observations.
- Set `maxCallsPerTool`, `maxTotalToolCalls`, and `onLimitExceeded` appropriately for the workload.
- Distinguish `THROW` (finish reason + partial metadata) from `RETURN_ERROR_RESPONSE` (synthetic tool result).
- With manual managers, catch `ToolCallLimitExceededException` and persist state properly.
- On confirmation pause, save the original reply server-side and return `WAITING_APPROVAL`.
- Record `APPROVAL_DENIED` in the approval handler rather than guessing from an unexecuted callback.
- Record authorization denials in the service/policy with a safe reason code.
- If mutations occurred prior to stopping, preserve `operationId` and receipts for reconciliation.
- Never log raw prompts, completions, tool inputs/outputs, or secrets in telemetry.
- Keep metric tags bounded in cardinality; never use trace/correlation IDs as metric tags.
- Observer advisors must not re-invoke the manager or trigger double execution.
- Streaming captures complete/error/cancel without misinterpreting partial deltas.
- Unit/integration tests cover pause, deny, limits, partial results, and crash windows.

## 31. References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool-calling loop, `ToolCallingManager`, `THROW`/`RETURN_ERROR_RESPONSE` limits, partial results metadata, and exception handling.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): paused replies, `ToolCallDecisions.awaitingDecision`, allow/deny, resume, streaming last chunk, and replay warnings.
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): advisor loop, custom observers inside the loop, `returnDirect`, and pause handling.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `spring.ai.chat.client`, `gen_ai.client.operation`, `spring.ai.tool`, span attributes, token metrics, and disabling sensitive data exports.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor`, open tool calls, unanswered tool results, and session concurrency.

**Conclusion:** observing a tool-calling loop is more than counting callback invocations. You must know **why the loop stopped**, **which call was blocked**, **who denied an action**, **which results were recorded**, and **whether business effects occurred before stopping**. Spring AI provides finish reasons, confirmation metadata, exceptions, limits, and Micrometer observations; the application must add event schemas, durable audits, and an operation ledger for an accurate picture while protecting sensitive data.
