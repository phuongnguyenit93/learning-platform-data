# Tools Running Repeatedly Due to Loop Configuration or Overlapping Retries

In a Spring AI application, seeing the same tool appear multiple times in logs **is not necessarily a bug**. The model may intentionally call the tool again to fetch fresh data; a single response may contain multiple tool calls; an HTTP client may retry after a timeout. However, when `createOrder`, `sendEmail`, or `refundOrder` executes repeatedly outside expectations, the consequences can include duplicate transactions, repeated notifications, inflated token costs, and corrupted business state.

This lesson belongs to the **Troubleshooting** chapter of the `SPRING_AI_TOOL_CALLING` module. We will distinguish **model–tool loops**, **HTTP/SDK retries**, **outer workflow retries**, **recursive advisors**, and **reactive stream resubscriptions**; use traces to locate which layer spawns duplicates; design a bounded single retry owner; and prevent duplicate side effects via idempotency, authorization, and confirmation. Examples target Spring AI **2.1.0**; for 1.x or other versions, verify the actual APIs and tool loop mechanics.

## 1. Start With the Question: "Which Layer Is Repeating?"

| Symptom | Repeating Component | Clue |
| --- | --- | --- |
| Model proposes `getOrderStatus` across multiple rounds | **Model tool loop** | A new model response and new tool-call ID appear in each round |
| One tool call, yet adapter calls the API three times | **HTTP/SDK retry** | Same tool-call ID, multiple outbound attempts |
| Tool returns an error, then model calls it again | **Model self-retry after error** | `ToolResponseMessage` containing an error between two rounds |
| Entire `chatClient.prompt().call()` restarts | **Outer retry** | Whole turn restarts with a new outer attempt |
| A `Flux` is subscribed twice | **Reactive resubscription** | Publisher re-executes side effects on the second subscription |
| Queue redelivers the same event | **Message redelivery** | Same event/action ID, different delivery attempt |
| Two calls inside one assistant response | **Single batch of tool calls** | Two tool-call IDs in the same model round; not necessarily a retry |
| Retry/validation advisor re-invokes the tool loop | **Nested recursive advisor** | New validation attempt runs the entire downstream chain again |

**Do not just count `@Tool` log lines.** To tell whether it is model looping, transport retries, or workflow replay, correlate each execution with turn ID, model round, tool-call ID, execution attempt, and business action ID.

## 2. Spring AI 2.x: One Owner for the Model–Tool Loop

With `ChatClient` in Spring AI 2.1.0, `ToolCallingAdvisor` is auto-registered by default. It sends definitions to the model, receives tool calls, delegates execution of `ToolCallback` instances to `ToolCallingManager`, appends tool responses to history, and calls the model again. The loop finishes when the model emits no tool calls, or on return-direct, confirmation pause, limit breach, or policy-handled errors.

```mermaid
sequenceDiagram
    participant U as Caller
    participant C as ChatClient
    participant M as ChatModel
    participant T as ToolCallingManager
    participant S as Business service

    U->>C: Single user turn
    C->>M: Model round 1
    M-->>C: Assistant tool call A
    C->>T: executeToolCalls(A)
    T->>S: Tool A once per policy
    S-->>T: Result A
    T-->>C: ToolResponseMessage(A)
    C->>M: Model round 2 + history
    M-->>C: Final answer, no tool calls
    C-->>U: Final result
```

That is **two model rounds but only one tool execution**, which is completely normal. If tool A appears again in round 2, inspect what the model received in the tool result and whether it genuinely needed more data.

### Distinguish Spring AI 1.x and 2.x

- Spring AI **1.x** ran the tool execution loop inside the model implementation.
- Spring AI **2.x** moved the automatic loop into `ChatClient`'s `ToolCallingAdvisor`.
- Calling `ChatModel.call(prompt)` **directly** in 2.x only returns a raw response with tool calls—it **does not execute callbacks automatically**. To run tools, use `ChatClient` or write a manual loop.

Accordingly, code copied from 1.x tutorials must be reviewed carefully. Conversely, when using `ChatClient`'s automatic orchestration, **do not wrap another manual model–tool loop** around the same `ChatClient`.

## 3. Layered Retries Multiply Downstream Calls

```mermaid
flowchart TD
    A[User turn] --> B[ChatClient + ToolCallingAdvisor]
    B --> C[Model round 1]
    C --> D[ToolCallback]
    D --> E[HTTP client / Retry]
    E --> F[(External service)]
    F -- Ambiguous timeout --> E
    E -- Retry attempt 2 --> F
    E --> G[ToolResponse]
    G --> H[Model round 2]
    H -- Model calls tool again --> D
    H -- Final answer --> I[Done]
    A -. Outer retry of whole turn .-> B
```

Consider an **illustrative example (not Spring AI defaults)**:

- Whole user turn retried up to **2** times.
- Model calls a tool again up to **3** times per turn.
- HTTP client attempts up to **3** tries per request.

Total downstream attempts can reach **2 × 3 × 3 = 18**. That does not mean all 18 commit, yet if the service committed and lost the response, multiple attempts can create duplicate side effects. Retrying blindly on exceptions without knowing commit status is a serious risk.

**Rule:** each retry layer must have a distinct purpose, trigger condition, limit, and idempotency. Never let three layers all retry the same write action simply because one call timed out.

## 4. Classify Using Traces Instead of Counting Occurrences

```text
A. Model loop:
turn=t1 round=1 toolCall=c1 tool=sendEmail execution=1
turn=t1 round=2 toolCall=c2 tool=sendEmail execution=1

B. HTTP retry inside the same callback:
turn=t1 round=1 toolCall=c1 tool=sendEmail httpAttempt=1 timeout
turn=t1 round=1 toolCall=c1 tool=sendEmail httpAttempt=2 success

C. Outer retry of the entire turn:
turn=t1 outerAttempt=1 round=1 toolCall=c1 success
turn=t1 outerAttempt=2 round=1 toolCall=c2 success

D. Queue redelivery:
event=e42 delivery=1 businessAction=a9 success
event=e42 delivery=2 businessAction=a9 duplicate
```

In A, there are two model **intents**; B is one intent with multiple technical attempts; C is the whole workflow re-executed; D is the same message redelivered. A single aggregate metric like `tool_call_count=4` cannot distinguish them.

| Correlation Key | Scope | Purpose |
| --- | --- | --- |
| `correlationId` | Journey across HTTP, model, tool, service | Stitch distributed traces |
| `turnId` | Single user turn | Separate user turns |
| `outerAttempt` | Workflow/queue attempt | Identify whole-task retries |
| `modelRound` | Single model invocation | Detect model re-requesting tools |
| `toolCallId` | Single tool call emitted by model | Pair assistant call with tool response |
| `toolExecutionAttempt` | Single callback/HTTP run | Separate technical retries |
| `businessActionId` | Unique business action | Idempotency/audit across retries |
| `traceId/spanId` | Monitoring span | Pinpoint latency or errors |

`toolCallId` **is not a reliable business idempotency key**: invoking the model again can produce a brand-new ID even when it asks to send the same email or refund the same order. The action ID must belong to the backend and bind to actor, resource, payload, and approval per the business contract.

## 5. Decision Tree When Detecting Repeated Tool Runs

```mermaid
flowchart TD
    A[Tool execution appears multiple times] --> B{New model response for each run?}
    B -- No --> C{Same toolCallId?}
    C -- Yes --> D[Check HTTP retry, callback wrapper, reactive subscription]
    C -- No --> E[Check outer retry, queue redelivery, duplicate requests]
    B -- Yes --> F{ToolResponse present in next round history?}
    F -- No --> G[Check transcript, memory, custom advisor]
    F -- Yes --> H{ToolResponse contains error/missing data?}
    H -- Yes --> I[Check error processor and result contract]
    H -- No --> J[Check goal, stop condition, and recursive retry]
    D --> K[Single retry owner, service idempotency]
    E --> K
    G --> L[Preserve valid tool-call/result pairs]
    I --> L
    J --> L
```

When a tool **with side effects** is repeating, prioritize in order: **prevent duplicate commits → locate where attempts originate → fix loop/retry logic → re-measure**. Do not tweak model temperature or add "do not call twice" to the prompt before confirming the fault actually comes from the model.

### First-15-Minute Diagnostic Checklist

1. Determine whether the tool is **read or write**, and whether side effects may already have committed.
2. Locate `turnId`, `modelRound`, `toolCallId`, `attempt`, and `businessActionId` in logs.
3. Count **actual** model requests, callback invocations, HTTP attempts, and downstream commits separately.
4. Inspect the tool response the model received in the prior round: success, error, empty, lost ID, or missing?
5. Inspect advisor chain/order, manual loops, `@Retryable`, WebClient retries, and outer job retries.
6. If streaming, check subscriber counts, cancellation/resubscription, and actual callbacks.
7. Temporarily block write tools or enable confirmation/idempotency guards before reproducing.
8. Reproduce in tests using a fake model, fake server, and the same failure sequence.

## 6. "Two `ToolCallingAdvisor` Instances" Is Usually Not the Culprit

Spring AI 2.x defines the `ToolAdvisor` marker interface. `DefaultChatClient` enforces **one** `ToolAdvisor` in the advisor chain:

- Without customization, the default `ToolCallingAdvisor` is auto-registered.
- Adding **one** custom `ToolAdvisor` replaces the default.
- Adding **two** custom `ToolAdvisor` instances causes the chain to **fail fast**, rather than silently running both.

Therefore, double tool execution **does not automatically prove** two `ToolCallingAdvisor` instances are running inside the same `ChatClient`. Check outer retries, custom recursive advisors, parallel tool invocation paths, or duplicate subscribe/dispatch logic.

Normal `ChatClient` usage requiring **no manual loop**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

ChatClient chatClient = ChatClient.builder(chatModel).build();

String answer = chatClient.prompt()
        .user("Where is order ORD-742?")
        .tools(orderReadTools)
        .call()
        .content();
```

`orderReadTools` is a `@Tool` POJO authorized by the application. When using this pattern, do not also call `ToolCallingManager.executeToolCalls(...)` on the same assistant tool calls from `ChatClient`.

If you genuinely need a custom manager:

```java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager manager = ToolCallingManager.builder().build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(ToolCallingAdvisor.builder()
                .toolCallingManager(manager)
                .build())
        .build();
```

This **replaces the single tool advisor**, rather than adding two. A production manager must retain all required confirmation policies, error processors, tool-call limits, and observability configurations; do not accidentally strip safeguards present in the Spring Boot auto-configured bean.

## 7. Structured-Output Validation/Retry Advisors Can Wrap the Entire Tool Loop

Spring AI supports recursive advisors using `CallAdvisorChain.copy(...)` to re-invoke the downstream chain—for example, `StructuredOutputValidationAdvisor` retrying when output fails JSON Schema validation.

If a validation advisor sits **outside** `ToolCallingAdvisor`, a single validation failure can re-run the **entire tool loop**:

```mermaid
flowchart TD
    A[StructuredOutputValidationAdvisor: attempt 1] --> B[ToolCallingAdvisor]
    B --> C[Model → write tool → model]
    C --> D{Final output valid schema?}
    D -- Yes --> F[Done]
    D -- No --> E[Validation retry: attempt 2]
    E --> B
```

For read tools, this mostly increases latency and cost. For write tools, if an action already committed while the final answer failed formatting, a validation retry can **re-create the action**. Do not fix this by simply bumping attempt counts or telling the model to "sound confident it completed."

Spring AI orders advisors by `getOrder()`: lower values run **outside**; higher values run **inside** the loop. `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`. When troubleshooting, map out the real advisor order: retry, output validation, memory, RAG, metrics, and custom tool advisors.

Safeguards:

1. Never retry an entire turn containing side effects without idempotency.
2. Separate **prepare/validate/preview** from **execute**.
3. If only output formatting failed, re-render the **presentation** from the existing receipt rather than re-running the write tool.
4. If keeping recursive output validation, bound attempts and test that one `businessActionId` produces only one commit.

## 8. Tool Returning Errors to the Model: The Source of Semantic Retry Loops

Per Spring AI 2.1 documentation, `DefaultToolExecutionExceptionProcessor` can return a `RuntimeException` message to the model as a tool result when `spring.ai.tools.throw-exception-on-error=false` (the default). Seeing an error, the model may try calling the same tool again to "self-correct."

Example flow:

```text
Round 1: model → getOrderStatus(orderId="ORD-742")
Tool result: "ERROR: connection timed out, please retry"
Round 2: model → getOrderStatus(orderId="ORD-742")
Tool result: "ERROR: connection timed out, please retry"
Round 3: model → getOrderStatus(orderId="ORD-742")
...
```

In this example, repeating may be a **logical reaction to the error message**, yet unsustainable for budgets. Validation or business errors that retrying cannot fix should never be phrased like transient errors.

| Error Type | Should Tool Retry? | How to Report |
| --- | --- | --- |
| `VALIDATION_ERROR` | Usually no, unless model can fix arguments without guessing | State valid fields and constraints |
| `NOT_FOUND` for a specific ID | Do not probe other IDs unless authorized | Not found / unverified |
| `ACCESS_DENIED` | **No** | Stop access; do not leak resource existence |
| `RATE_LIMITED` | May retry with backoff in one budgeted layer | Indicate temporary overload and limits |
| `TIMEOUT` on read-only tool | May retry within bounds | Use stable error code |
| `TIMEOUT` on write tool | **Do not blindly retry** since commit may have occurred | Unknown status; check receipt by action ID |
| Unclassified `INTERNAL_ERROR` | Retry only if classified transient | Never expose stack traces/raw secrets to model |

To propagate tool exceptions out to the application, Spring AI offers:

```properties
spring.ai.tools.throw-exception-on-error=true
```

This **does not automatically eliminate retries**, because an outer handler may still retry the whole `ChatClient` call. Define exception classification and retry ownership at the proper layer. For custom `ToolCallback` implementations, follow your version's `ToolExecutionException` and `ToolExecutionExceptionProcessor` contracts; never leak internal errors into tool responses.

## 9. Missing or Corrupted Tool History Makes the Model "Forget It Already Ran"

After a tool executes, the next round must receive the complete sequence:

```text
UserMessage
AssistantMessage(toolCalls=[call-1])
ToolResponseMessage(responses=[result-of-call-1])
AssistantMessage(final / next tool call)
```

If a custom advisor or manual orchestration drops `ToolResponseMessage`, the model may repeat the tool because it never sees the result. Conversely, duplicate memory writes can make the model see inconsistent history and emit extra tool calls.

In Spring AI 2.1.0:

- `ToolCallingAdvisor` by default manages **the history of rounds within a single turn**.
- Memory advisors **outside** the tool loop usually see only the initial request and final response.
- Memory advisors **inside** the loop may record per-round messages; avoid having both memory and `ToolCallingAdvisor` manage history simultaneously.
- With auto-registered `ToolCallingAdvisor`, Spring AI detects an inner `MemoryAdvisor` and adjusts internal history; if constructing the advisor manually, you can call `disableInternalConversationHistory()` per the guide.
- Spring AI 2.1 recommends **Session Memory** instead of the deprecated legacy `MessageChatMemoryAdvisor`/`ChatMemory`.

**Never delete an assistant tool call while keeping only the tool response**, or attach a result to a different ID. Beyond causing loops, invalid transcripts can be rejected by model providers.

When suspecting memory bugs, log a **minimal redacted summary** with message role, tool-call ID, tool name, tool-result code, sequence order, and round index. Never log raw prompts, tokens, PII, or full tool payloads without authorization.

## 10. Streaming: Subscribing Twice Can Re-Run the Entire Chain

In Reactor, a cold `Flux`/`Mono` typically begins work per subscription. If an application builds a stream from `ChatClient.stream()` and calls `subscribe()` twice, it can trigger **two model requests and two tool execution rounds**, even though the developer created only one publisher variable.

**Anti-pattern** example—never use this with tools that have side effects:

```java
import reactor.core.publisher.Flux;

Flux<String> answer = chatClient.prompt()
        .user("Can order ORD-742 be cancelled?")
        .tools(orderTools)
        .stream()
        .content();

answer.subscribe(uiSink::send);        // Subscription A
answer.subscribe(metricsSink::accept); // Subscription B: can re-run entire stream
```

A more controllable approach: **single subscription** observing within the same pipeline:

```java
Flux<String> answer = chatClient.prompt()
        .user("Can order ORD-742 be cancelled?")
        .tools(orderTools)
        .stream()
        .content()
        .doOnNext(chunk -> metricsSink.recordSafeChunkMetadata(chunk))
        .doOnError(error -> metricsSink.recordFailure(classify(error)))
        .doFinally(signal -> metricsSink.recordTerminalSignal(signal));

return answer; // WebFlux framework subscribes once to write the HTTP response.
```

`metricsSink` and `classify(...)` are application-defined components. `doOnNext` callbacks must be fast and non-blocking on the event loop; offload audits to a bounded queue/scheduler when needed. If a response truly needs multiple subscribers, design explicit multicast/caching with actor/tenant boundaries, cancellation, and retention; never slap `.cache()` unconditionally onto streams containing PII or side effects.

### Reactor Retry Can Resubscribe

A snippet like:

```java
Flux<String> retried = answer.retryWhen(
        reactor.util.retry.Retry.backoff(
                2, java.time.Duration.ofMillis(200)));
```

can **resubscribe to the entire publisher**, re-invoking the model and callbacks that ran before the error. It is not merely retrying one harmless HTTP GET. For workflows with write tools, never wrap `ChatClient.stream()` in `retryWhen(...)` without idempotency and clear error classification.

**Streaming tool-call arguments:** some providers send JSON arguments as multiple delta/partial chunks. A partial chunk **is not** a complete tool call; `ToolCallingManager` executes only once a complete tool call arrives. If writing a custom stream loop, never execute a callback on each delta and then again after aggregation, as that creates duplicates in your own application code.

## 11. HTTP/SDK Retries: A Timeout Does Not Prove Failure

For read-only tools, retrying a GET after a transient network error may be reasonable. For write actions, a timeout only tells the client **no response arrived**, not that the server failed to commit.

```mermaid
sequenceDiagram
    participant T as ToolCallback
    participant G as Payment Gateway
    participant D as Ledger

    T->>G: refund(actionId=A, amount=50000)
    G->>D: Record refund A
    D-->>G: COMMITTED
    Note over G,T: Response lost / timeout
    T->>G: Retry refund(actionId=A, amount=50000)
    G->>D: Check actionId A
    D-->>G: Already COMMITTED, return same receipt
    G-->>T: Receipt for A, no second refund
```

If the gateway does not support idempotency or status lookup by action ID, **do not auto-retry write operations** when the outcome is ambiguous. Stop in an `UNKNOWN` state, route to a reconciliation queue, and report that verification could not complete. Use a backend-managed refund ID, never the tool-call ID as the unique key.

### Separating Retry Ownership

| Layer | Should Retry? | Conditions |
| --- | --- | --- |
| Read-only HTTP GET | Possible | Transient timeout/503/429, bounded backoff and deadline |
| Side-effect HTTP POST | Only if idempotent | Preserve the **same** action ID, payload hash, and business authority |
| `ToolCallback` wrapper | Restricted | Do not retry if HTTP client already retries without a separate reason |
| `ToolCallingAdvisor`/model round | Let model decide next step | Do not use as an unbounded transport retry |
| Whole `ChatClient` user turn | Avoid for write tools | Only when the entire workflow is replay-safe |
| Queue consumer | Redelivery can occur | Inbox deduplication by event/business ID |
| Recursive output validation | May retry model formatting | Never re-run a committed transaction |

Follow the rule **one retry owner per failure category**. If Spring Retry `@Retryable` retries the tool method, the HTTP client has built-in retries, and an outer workflow also retries, decide which single layer owns it; constrain or disable the rest on side-effect paths.

## 12. Idempotency: Guarding Against Duplicate Commits, Not Merely "Counting Calls"

An idempotency token protects when the **same business action** is requested again across different paths. Safe design requires:

1. **Backend-owned key:** generate a `businessActionId` for the specific action, stable across outer retries, model retries, and queue redelivery; never trust an ID invented by the model.
2. **Clear scope:** at least actor/tenant, tool action, resource, and business version; optionally combined with a request payload hash.
3. **Atomic claim:** two concurrent callers must not both "see it absent" and execute together. Use an appropriate unique constraint, transaction, or conditional write.
4. **Result replay:** if the action is already `SUCCEEDED`, return the **existing receipt** without re-executing.
5. **In-flight state:** if the action is `RUNNING`, wait/poll or return clear status; never launch a second command.
6. **Unknown outcome:** if downstream may have committed before a lost response, reconcile by action ID before retrying.
7. **Payload mismatch:** the same action ID with a different amount or recipient must be rejected—never "mutate" the ID to retry.

An application abstraction:

```java
import java.util.function.Supplier;

public interface IdempotentActionStore {

    // Implementation must be atomic and durable; unit fakes do not prove atomicity.
    <T> T executeOnce(
            String tenantId,
            String businessActionId,
            String requestFingerprint,
            Supplier<T> action);
}
```

Example service combining authorization and idempotency:

```java
import java.math.BigDecimal;

public final class RefundService {

    private final RefundAuthorization authorization;
    private final IdempotentActionStore actionStore;
    private final PaymentPort payment;

    public RefundService(
            RefundAuthorization authorization,
            IdempotentActionStore actionStore,
            PaymentPort payment) {
        this.authorization = authorization;
        this.actionStore = actionStore;
        this.payment = payment;
    }

    public RefundReceipt executeApprovedRefund(
            AuthenticatedActor actor,
            ApprovedRefund approved) {
        // Verify actor, order permissions, approval, and latest state.
        authorization.check(actor, approved);

        String fingerprint = approved.orderId() + "|"
                + approved.amount().toPlainString() + "|"
                + approved.currency();

        return actionStore.executeOnce(
                actor.tenantId(),
                approved.businessActionId(),
                fingerprint,
                () -> payment.refund(
                        approved.businessActionId(),
                        approved.orderId(),
                        approved.amount(),
                        approved.currency()));
    }
}
```

`RefundAuthorization`, `ApprovedRefund`, `PaymentPort`, `RefundReceipt`, and `AuthenticatedActor` are application-defined types. `ApprovedRefund` must be persisted/verified on the backend after human confirmation, not taken straight from model-generated arguments. Calling `executeOnce(...)` in this snippet **does not guarantee exactly-once** if the process crashes between the payment call and persisting the receipt; you need gateway idempotency or transaction/outbox/reconciliation patterns.

If two requests share an ID with different fingerprints, the idempotency store must reject with a stable error. If permissions were revoked after approval was stored, the service must re-check before execution; idempotency never replaces authorization.

## 13. Limit `ToolCallingManager` to Stop Runaway Loops

Spring AI 2.1.0 bounds tool calls within **a single user turn** via `ToolCallingManager`. Defaults on `DefaultToolCallingManager` are **40 calls per tool** and **150 total calls per turn**, per the 2.1.0 documentation. You can set lower limits per business needs.

```java
import org.springframework.ai.model.tool.ToolCallLimitBehavior;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxCallsPerTool("searchOrders", 4)
        .maxCallsPerTool("executeApprovedRefund", 1)
        .maxTotalToolCalls(20)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();
```

Or with Spring Boot:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=8
spring.ai.tools.limits.max-calls-per-tool.searchOrders=4
spring.ai.tools.limits.max-calls-per-tool.executeApprovedRefund=1
spring.ai.tools.limits.max-total-tool-calls=20
spring.ai.tools.limits.on-limit-exceeded=THROW
```

These limits are **call-count limits**, not model-round limits, HTTP retry limits, deadlines, or commit caps. HTTP retries inside a single callback can still produce multiple downstream attempts while the manager counts only **one** tool invocation.

### `THROW` or `RETURN_ERROR_RESPONSE`?

| Setting | Behavior | When to Consider |
| --- | --- | --- |
| `THROW` | Manager throws `ToolCallLimitExceededException`; advisor returns final limit message; manual caller handles directly | Need a **hard stop** on auto-loops when exceeding budget |
| `RETURN_ERROR_RESPONSE` | Skips over-limit calls, returns error tool result to the model | Want the model to explain the failure; also bound model rounds and deadlines |

With `RETURN_ERROR_RESPONSE`, the model can keep proposing the same tool because it receives the failure as a tool result; do not treat it as an automatic terminator for every loop type. When mitigating runaway loops in production, prefer `THROW`/fail-safe and a clear final error rather than letting the model retry indefinitely.

Even when one action is blocked by a call limit, earlier calls in the same batch may already have succeeded before the error; Spring AI preserves metadata for completed tool responses. Never assume an entire batch rolls back if one call hits a limit. For multi-call batches, enforce separate transaction policies for related mutations.

## 14. Multi-Layer Budgets: Stop Conditions Beyond Tool Call Counts

A resilient stopping strategy layers multiple bounds:

| Budget | Example Policy | Enforced By |
| --- | --- | --- |
| Tool calls/turn | At most 20; write tools at most 1 | `ToolCallingManager` |
| Model rounds/turn | E.g., maximum 6 | Custom advisor/orchestrator |
| Total duration | E.g., 12-second deadline | Request orchestration/timeout |
| Downstream HTTP attempts | E.g., reads up to 2–3; writes 1 without idempotency | HTTP client/service adapter |
| Output/result size | Cap record count, KB, or tokens | Tool result converter/service |
| Token budget | Workflow token/cost cap | App telemetry/budget guard |
| Queue deliveries | Max attempts + DLQ | Messaging infrastructure |
| Confirmation | No execution before approval | Tool-call confirmation + backend service |

These numbers are **illustrative only**. Budgets for financial write tools differ from read-only search tools. When hitting a limit, return an observable `STOPPED_LIMIT` or `REVIEW_REQUIRED` state; never silently invoke the model again with the same failed payload.

**A deadline does not roll back commits.** If a request times out after a payment gateway accepted an action, cancelling the model stream or HTTP request does not undo the remote side effect. Use action receipts and reconciliation to establish ground truth.

## 15. Termination Conditions: Return-Direct, Confirmation, and Eligibility Checker

Not every turn needs the model to receive the tool result and generate another reply. Spring AI 2.1.0 provides explicit stop and pause conditions:

### Return-Direct

When `ToolMetadata.returnDirect=true`, the tool result can be returned straight to the caller without another model round. With a method tool:

```java
import org.springframework.ai.tool.annotation.Tool;

class OrderReceiptTools {

    @Tool(
        description = "Return the receipt for a verified transaction",
        returnDirect = true)
    String getVerifiedReceipt(String actionId) {
        return receiptService.renderAuthorizedReceipt(actionId);
    }
}
```

`receiptService` must check permissions and format output safely. Use return-direct only when **the tool output is already the final answer**; avoid it for tools requiring synthesis or cross-referencing multiple results. When the model returns **multiple tool calls in one response**, return-direct applies only when **every tool in the batch is marked `returnDirect`**. It does not prevent the model from calling the same action across later turns or HTTP client retries.

### Confirmation

Spring AI 2.1.0 supports `@Tool(requiresConfirmation = true)` and `ToolCallConfirmationPolicy` on `ToolCallingManager`. If **any call** in a batch requires approval, the framework **pauses the entire batch before executing**, returning a paused reply so the application can gather a decision. Thus it is a pre-execution gate before side effects, not evidence that the workflow finished.

The application must:

- Persist the paused reply and prompt in versioned server-side state bound to actor/tenant.
- On resume, supply per-call decisions and prevent replay of the same approval.
- Use the corresponding manager to execute and feed results back to the model.
- Protect each action with service-level idempotency, since resume API retries or crashes can still happen.

Do not confuse `returnDirect`, `requiresConfirmation`, and `tool-call limit`: one returns the tool output directly, one pauses for approval, and one caps execution counts.

### `ToolExecutionEligibilityChecker`

`ToolCallingAdvisor` includes `ToolExecutionEligibilityChecker`, which by default checks whether the response has tool calls. This hook decides **whether to continue the tool loop**, not a retry policy for HTTP timeouts.

```java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

var advisor = ToolCallingAdvisor.builder()
        .toolExecutionEligibilityChecker(response ->
                response != null && response.hasToolCalls())
        .build();
```

This writes out the default behavior for illustration. If a model/provider returns special metadata or a custom orchestrator alters the condition, test that callbacks **are neither skipped** nor run on invalid responses. Disabling eligibility to "stop loops" can deprive users of required data and mask the root cause.

## 16. Observe at the Right Position Relative to `ToolCallingAdvisor`

An inner advisor observes **each model round**, whereas an outer advisor generally sees only the initial request and final response. In Spring AI, advisors run in order: `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`; an advisor with a higher order value like `+400` sits **inside** the tool loop.

Minimal blocking-path observer example:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

final class RoundCountAdvisor implements CallAdvisor {

    private final SafeLoopMetrics metrics;

    RoundCountAdvisor(SafeLoopMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "RoundCountAdvisor";
    }

    @Override
    public int getOrder() {
        return ToolCallingAdvisor.DEFAULT_ORDER + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        metrics.onModelRoundStarted(request.context());
        ChatClientResponse result = chain.nextCall(request);
        metrics.onModelRoundCompleted(request.context(), result);
        return result;
    }
}
```

`SafeLoopMetrics` is an application-written abstraction receiving only sanitized metadata. This observer **counts model rounds**, not HTTP attempts or downstream commits. To measure callbacks, use Micrometer tool observations or a decorator around `ToolCallback`; Spring AI emits `spring.ai.tool` for tool execution. For streaming, implement `StreamAdvisor` per the API rather than counting each chunk as a model round.

**Data protection:** avoid logging raw arguments or results containing personal data, transaction IDs, payment cards, or access tokens. Log hashed request fingerprints, tool names, error codes, durations, and IDs to analyze retries. If forensic logs are needed, apply masking and access-controlled retention.

### Separate Intent, Execution, and Commit

| Event | Milestone | Do Not Infer |
| --- | --- | --- |
| `TOOL_PROPOSED` | Model returned tool call | Tool already executed |
| `TOOL_DISPATCHED` | Manager started callback | Service already committed |
| `HTTP_ATTEMPTED` | Client sent request | Gateway received or missed it |
| `TOOL_RESPONSE_CREATED` | Callback returned string/exception | Transaction succeeded |
| `BUSINESS_COMMITTED` | Data has verified receipt/commit | UI already received response |
| `RESPONSE_DELIVERED` | Caller received response | No outer retry happened |

"The model proposed twice" is completely different from "two receipts were committed"; incident reports should track both counts.

## 17. Investigate Outer Layers: API Retries, Schedulers, and Queue Redelivery

Even when the Spring AI tool loop works cleanly, a controller, API gateway, job scheduler, or message broker can re-invoke the entire `ChatClient` request.

Examples:

- Frontend double-click or re-submitting a POST before receiving a response; without a backend request ID, this creates **two separate turns**.
- API gateway retries a request after 502/504; the first request may still be running and already executed the tool.
- Spring Retry `@Retryable` placed on the service calling `ChatClient`; every retry re-runs the full tool loop.
- Scheduled job firing simultaneously across two replicas when locking is weak.
- Kafka/RabbitMQ message redelivery because the consumer failed to ack after the callback already committed.
- A workflow engine retries a task on lease/heartbeat expiration while the old worker is still running.

For HTTP requests with side effects, prefer a backend-verified **client request key** or **`businessActionId`**. For queues, implement inbox deduplication by event ID paired with command idempotency. Never "fix" this by disabling redelivery or acking before commit, which risks losing transactions; design at-least-once handling with idempotency and verification.

### In-Flight Work Can Still Commit After a Timeout

A common race:

```text
T0 API gateway sends request A
T1 Worker-1 calls tool executeRefund(A)
T2 Client times out and gateway retries request A
T3 Worker-2 calls tool executeRefund(A) again
T4 Worker-1 commits
T5 Worker-2 commits if idempotency is missing
```

Shortening timeouts does not fix this root cause; it can actually trigger redeliveries more often. If the downstream service does not yet support idempotency, halt the side-effect execution path or route ambiguous outcomes to manual review.

## 18. Multiple Tool Calls Inside a Single Model Response

Never confuse "a batch with two calls" with "retrying twice":

```json
{
  "toolCalls": [
    {"id":"call-a","name":"getOrderStatus",
     "arguments":{"orderId":"ORD-742"}},
    {"id":"call-b","name":"getOrderStatus",
     "arguments":{"orderId":"ORD-743"}}
  ]
}
```

These two calls are two read actions targeting **different resources**, even with the same tool name. However, if both were `refundOrder(ORD-742, 50000)`, the issue is not loop rounds: the model proposed two identical side effects **in the same batch**.

The application must:

1. Validate every call and its arguments, not just the first call.
2. Not assume batches run sequentially or in parallel; behavior can depend on implementation/provider, and dependent writes need explicit orchestration.
3. For write tools, enforce confirmation policies, idempotency, and deduplication by `businessActionId` before committing.
4. If a multi-step transaction is needed, wrap it in a controlled command/service workflow instead of letting the model batch dependent writes.
5. Preserve exact `toolCallId` ↔ `ToolResponseMessage` pairs for every call, including rejected ones.

Return-direct on a batch ends the loop only if every tool in the batch opts into it. With confirmation, one call requiring approval can pause the **entire batch** before any call runs.

## 19. Test Matrix for Reproducing Duplicate Execution Bugs

Tests should separate **model simulation**, **callback execution**, and **downstream attempts** to isolate the three causes. Use a fake `ChatModel` returning deterministic responses instead of a real LLM; use a fake HTTP server or mock `PaymentPort` to control timeouts before/after commit.

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Single tool call, succeeds | Model round 1 calls tool, round 2 returns final | Callback runs 1 time |
| Model proposes same tool next round | Two model responses with tool calls | 2 intents; callback runs per policy/limits |
| HTTP GET first-attempt timeout | One toolCall ID, HTTP attempt 1 fails, 2 succeeds | 1 callback invocation, 2 HTTP attempts |
| HTTP POST timeout **after commit** | Gateway commits before dropping response | Retry with same action ID yields **one** business commit |
| Outer validation advisor retry | First final output fails schema | Formatting retries; zero extra write commits |
| Missing `ToolResponse` in history | Fake loop deliberately drops result | Test catches missing pair before production |
| Inner memory writes twice | Two history owners both append | History contains no duplicate tool messages |
| Two subscribers on cold `Flux` | Two subscriptions on same stream | Test catches two runs; after fix, only one |
| Streaming tool-call deltas | Arguments split across multiple chunks | Zero callbacks run on partial chunks |
| Two read calls in one batch | Two IDs and two order IDs | Two paired results; not treated as retry |
| Two identical write calls | Two IDs targeting same business action | Idempotency blocks duplicate commit |
| Limit exceeded | Model keeps calling same tool | Stops per policy; no infinite loop |
| Confirmation replayed | Approval HTTP POST sent twice | Only one command commit/receipt |
| Queue redelivery | Same event ID reprocessed | Inbox/action store avoids duplicate commit |
| Cross-tenant retry | Same resource ID, different actor | Authorization blocks; cache stays isolated |
| Return-direct | Tool result is already final output | No extra model round when whole batch is return-direct |

Tests should assert **three separate counts**: model call count, `ToolCallback.call(...)` count, and downstream **commit** count. Verifying only that the callback method ran once does not prove the payment service didn't make two HTTP attempts. Counting only commits does not prove the loop isn't inflating cost and latency.

### Example Unit Test for a Retry Policy

Safety rules can be tested without calling any model:

```java
enum OperationKind { READ, WRITE }
enum FailureCode { TIMEOUT, VALIDATION_ERROR, ACCESS_DENIED }

final class RetryPolicy {

    boolean mayRetry(
            OperationKind kind,
            FailureCode error,
            boolean stableIdempotencyKey,
            int attempt,
            int maxAttempts) {

        if (attempt >= maxAttempts
                || error == FailureCode.ACCESS_DENIED
                || error == FailureCode.VALIDATION_ERROR) {
            return false;
        }
        return error == FailureCode.TIMEOUT
                && (kind == OperationKind.READ || stableIdempotencyKey);
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class RetryPolicyTest {

    private final RetryPolicy policy = new RetryPolicy();

    @Test
    void retriesTransientReadOnlyTimeoutWithinBudget() {
        assertThat(policy.mayRetry(
                OperationKind.READ, FailureCode.TIMEOUT,
                false, 1, 3)).isTrue();
    }

    @Test
    void neverRetriesWriteTimeoutWithoutStableKey() {
        assertThat(policy.mayRetry(
                OperationKind.WRITE, FailureCode.TIMEOUT,
                false, 1, 3)).isFalse();
    }

    @Test
    void deniesRetryAfterBudgetOrAccessDenied() {
        assertThat(policy.mayRetry(
                OperationKind.READ, FailureCode.TIMEOUT,
                true, 3, 3)).isFalse();

        assertThat(policy.mayRetry(
                OperationKind.READ, FailureCode.ACCESS_DENIED,
                true, 1, 3)).isFalse();
    }
}
```

This is only an **attempt-decision rule**; it does not replace an idempotency store, payment reconciliation, or authorization. `stableIdempotencyKey=true` should be set only when the gateway/backend actually enforces commit protection—never accept a boolean declared by the model.

### Component Test With a Fake Model

A higher-level test should script a fake model sequence:

```text
Model response #1:
  AssistantMessage(toolCalls=[getOrderStatus("ORD-742"), id="c-1"])

Tool callback:
  returns {"status":"SHIPPED"}, toolResponseId="c-1"

Model response #2:
  AssistantMessage(finalAnswer="Order is in transit")

Assertions:
  modelRoundCount == 2
  callbackInvocationCount == 1
  toolResponseId == "c-1"
  no side-effect callback was invoked
```

Create another variant where the model retries after a tool error, and a variant with an outer advisor retrying invalid output. The goal is proving **precisely which layer increases the call count**. For write actions, use a mock service or fake gateway recording committed receipts; never test with live transactions.

## 20. Production Observability: Which Metrics Pinpoint the Root Cause?

Useful signals:

| Metric / Signal | Meaning |
| --- | --- |
| `model_rounds_per_turn` | Model looping due to tool requests or validation |
| `tool_intents_per_round` | How many calls a single model response emits |
| `tool_callback_invocations` | Number of times manager executes callbacks |
| `downstream_http_attempts` | Actual outbound requests |
| `downstream_commits` | Verified committed transactions |
| `idempotency_duplicate_suppressed` | Replays blocked |
| `outer_retry_attempts` | Frequency of whole-workflow retries |
| `reactive_subscriptions_per_turn` | Detects double subscriptions |
| `tool_call_limit_exceeded` | Loops hitting budget |
| `tool_result_errors_by_code` | Whether model receives errors prompting re-calls |
| `confirmation_paused/resumed` | Paused actions and resume counts |
| `unknown_outcome_count` | Side effects that may have committed without verification |

To avoid misleading metrics, count attempts **within a consistent scope** rather than adding model intents and tool invocations into a single "tool calls" sum. Spring AI provides the Micrometer observation `spring.ai.tool` for tool execution; add custom observations for downstream transport and business commits. Never put raw arguments, prompts, tool results, access tokens, or payment details into metric labels.

### When to Enable DEBUG?

Spring AI supports:

```properties
logging.level.org.springframework.ai=DEBUG
```

Enable selectively in an appropriate environment and time window; check whether logs capture sensitive data, especially tool arguments and business outputs. In production, prefer structured events with masking and correlation IDs over dumping full messages.

## 21. Incident Playbook When a Write Tool Ran Repeatedly

If `refundOrder` ran multiple times, execute these concrete steps:

1. **Scope impact:** identify `businessActionId`, order ID, tenant, time window, and receipts; do not rely solely on model log counts.
2. **Stop further commits:** disable or restrict the sensitive execution path via feature flag/policy gate; allow safe read-only/status lookups to continue.
3. **Reconcile state:** query the system of record to see which calls actually committed; distinguish `REQUESTED`, `COMMITTED`, `FAILED`, and `UNKNOWN`.
4. **Preserve evidence:** correlation IDs, attempt chains, exception codes, tool-call IDs, retry layers, and config versions. Mask PII/secrets.
5. **Classify root cause:** model loop, advisor retry, HTTP retry, queue redelivery, resubscription, or duplicate API request.
6. **Fix the right layer:** remove redundant nested retries, repair transcripts, enforce budgets, separate formatter retries from transactions, and enforce durable idempotency.
7. **Regression test:** reproduce post-commit timeouts, concurrent duplicates, user retries, approval replays, and streaming double subscriptions.
8. **Roll out safely:** monitor duplicate-suppressed counts, commits-per-action, latency, call limits, and new errors. For user-impacting transactions, follow company business reconciliation procedures.

Never automatically issue compensating refund/reversal commands before establishing reliable ground truth; blind retries can compound damage.

## 22. Common Wrong Fixes

| Unsafe Fix | Why It Misses the Root Cause | Better Approach |
| --- | --- | --- |
| Add prompt "don't call tools twice" | Does not stop HTTP retries/queue redelivery | Trace retry owners, idempotency, and logs |
| Only lower temperature | Model can still retry if tool result is missing | Fix history/tool results and stop policies |
| Set max tool calls to 1 for all tools | Breaks multi-step read workflows | Set per-tool/risk limits and turn budgets |
| Disable all retries system-wide | Increases transient errors for read tools | Keep safe retries in one proper layer |
| Set `returnDirect=true` on all tools | Skips model synthesis, does not stop duplicate HTTP | Apply only when tool output is the complete final answer |
| Catch all exceptions and return "success" | Model/app assumes action committed | Return standard error codes; never fake state |
| Retry POST with a fresh action ID | Turns a retry into a brand-new transaction | Keep the same idempotency key and payload hash |
| Turn off memory to "stop loops" | Drops valid conversation context | Fix history ownership and keep tool pairs |
| Use `toolCallId` as unique business key | Model emits new IDs across outer retries | Backend-controlled durable business ID |
| Put `Flux.cache()` on all responses | Leaks data and complicates session lifecycle | Single subscription or scoped multicast |
| Log only tool names | Cannot distinguish intent, attempt, and commit | Log correlation, round, call ID, action ID |
| Retry when payment commit status is unknown | Causes duplicate transactions | Reconciliation and `UNKNOWN` state |

## 23. Implementation Checklist to Prevent Duplicate Runs

- [ ] Distinguish **model round**, **tool-call batch**, **callback invocation**, **HTTP attempt**, and **business commit**.
- [ ] In Spring AI 2.x, verify one `ToolAdvisor` or one application-owned manual loop; do not stack multiple mechanisms.
- [ ] Map advisor ordering and recursive boundaries across retry, validation, RAG, memory, and tool advisors.
- [ ] Never retry an entire side-effecting user turn without idempotency.
- [ ] Attach `correlationId`, `turnId`, `modelRound`, `toolCallId`, `attempt`, and `businessActionId`.
- [ ] Classify transient, validation, authorization, and unknown-outcome errors separately.
- [ ] Never return unbounded "please retry" messages to the model after a write tool timeout.
- [ ] Preserve full assistant tool calls and tool responses with matching IDs.
- [ ] With Spring AI memory inside the loop, ensure a single owner manages the transcript.
- [ ] Never create a second subscription on a cold `ChatClient` streaming publisher.
- [ ] Never execute tools from partial streaming argument deltas.
- [ ] Enforce max calls per tool, total tool calls, model-round limits, and request deadlines.
- [ ] Use `THROW`/fail-safe for hard stops; evaluate `RETURN_ERROR_RESPONSE` carefully.
- [ ] Protect write tools with authorization, human confirmation, and business idempotency.
- [ ] On side-effect timeouts, reconcile receipts instead of retrying blindly.
- [ ] Test HTTP timeouts before/after commit, output-validation retries, queue redelivery, and concurrent duplicates.
- [ ] Track model intents, callback invocations, downstream attempts, and commits as distinct metrics.
- [ ] Never log raw arguments/results, credentials, or PII into uncontrolled traces.

**Conclusion:** to diagnose repeating tools in Spring AI, first pinpoint **who is repeating and at which boundary**. `ToolCallingAdvisor` calling the model across multiple rounds is normal; HTTP retries, outer workflow retries, recursive validation, and reactive resubscriptions are the primary culprits behind unintended multiplication. The durable solution is **one retry owner per failure layer**, complete tool history, budgeted stop conditions, clear trace events, and idempotency enforced at the business source—never trusting that the model "won't call it again."

## References

- [Spring AI 2.1 — Tool Calling: call loops and ToolCallingManager limits](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor: order, history, hooks, return-direct, and confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Recursive Advisors: retry and structured output validation](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1 — ChatModel Tool Calling: manual loops](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — Spring AI Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Project Reactor — Retry and retryWhen](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Spring Retry — Reference](https://docs.spring.io/spring-retry/reference/)
