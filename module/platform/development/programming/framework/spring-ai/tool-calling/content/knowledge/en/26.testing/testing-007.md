# Testing Errors, Retries, Limits, and Stop Conditions

A system using Spring AI tool calling may work fine when the model calls one tool and returns a final answer, yet fail when a tool throws an exception, the model loops repeatedly, a request times out, or an action commits a business side effect before the application saves the result. Testing these edge cases matters far more than merely checking whether the model's answer "sounds right."

In the `SPRING_AI_TOOL_CALLING` module, the model generates a tool call request; `ToolCallingAdvisor` or manual orchestration code decides execution through `ToolCallingManager`, and `ToolCallback` invokes the business service. Therefore, a solid test suite must verify three independent things: **conversation responses**, **actual callback execution counts**, and **actual business state mutations**.

This lesson uses Spring AI **2.1.0** contracts, JUnit 5, AssertJ, and Mockito to design deterministic tests. Objects such as `OrderService`, `OperationLedger`, and `ScriptedChatModel` in the examples are application-defined test doubles/abstractions, not necessarily built-in Spring AI APIs.

## 1. What Needs to Be Tested?

Do not collapse everything into a single `assertThat(answer).contains(...)` check. Separate your tests:

| Test layer | Target | Question |
|---|---|---|
| Unit: callback contract | `@Tool`, `ToolCallback`, validation, converters | Does the tool accept valid arguments, return the right DTO, and leak no data? |
| Unit: exception handling | `ToolExecutionExceptionProcessor` | Do runtime, checked, `Error`, and allowlisted exceptions take the right branch? |
| Component: manager | `ToolCallingManager` and fake callbacks | Are tools dispatched, blocked, denied, returned direct, or thrown properly? |
| Integration: ChatClient loop | Fake `ChatModel` + `ToolCallingAdvisor` | Does the model → tool → model loop stop at the right time? |
| Integration: manual orchestration | `ChatModel`, `ToolCallingManager`, and history | Are tool responses, `returnDirect`, limits, and opt-outs preserved? |
| Business integration | Repository, service, transaction/outbox | Does an action execute exactly once across retries/replays? |
| Controlled resilience/e2e | Fake gateway, timeouts, concurrency, cancellation | After an ambiguous outcome, does the app reconcile instead of double-writing? |

These layers can share a common scenario set, yet **must not depend on a real model** to emit tool call sequences in deterministic unit/integration tests. Live providers can vary wording, tool names, finish reasons, or latency across runs.

## 2. Minimum Behavior Matrix

| Scenario | Expected response | Actual callbacks | Business effect |
|---|---|---:|---|
| Model requests no tools | Returns final answer | 0 | 0 |
| Model requests one read tool | Tool result then final answer | 1 | 0 mutations |
| Runtime exception, default | Error string returned to model | 1 | Per service state |
| Checked exception in callback | Error propagates to caller | 1 attempt | No auto-retry |
| `Error` in callback | Never treated as business success | Per failure point | Never swallowed |
| `alwaysThrow=true` | Runtime exception propagates | 1 attempt | No auto-retry |
| Allowlisted runtime exception | Cause is unwrapped/rethrown | 1 attempt | No auto-retry |
| Exceeds per-tool limit, `THROW` | Stops with special finish reason on advisor | Blocked call = 0 | Partial effects may exist |
| Exceeds total limit, `THROW` | Stops and preserves partial results | Blocked call = 0 | Reconcile prior calls |
| Exceeds limit, `RETURN_ERROR_RESPONSE` | Synthetic tool response; model may continue | Blocked call = 0 | No new effect from blocked call |
| Tool requires confirmation | Paused reply + awaiting keys | 0 for pending batch | 0 for that batch |
| `deny` decision | Denial tool result | 0 for denied call | 0 for denied call |
| `returnDirect=true` | Tool result goes straight to caller | 1 | Per tool |
| Timeout after successful write | Unknown outcome, requires reconciliation | May be >1 attempt | Only 1 commit if idempotent |
| Streaming partial arguments | Displays progress only | 0 before call completes | 0 |

When reporting test metrics, track **requestedCalls**, **executedCalls**, **committedOperations**, and **modelIterations**. Never infer callback execution counts from the number of `ToolCall` items proposed by the model.

## 3. Deterministic Test Organization Diagram

```mermaid
flowchart TD
    TEST[JUnit 5 test case] --> MODEL[Scripted / fake ChatModel]
    TEST --> CLIENT[ChatClient + single ToolCallingAdvisor]
    CLIENT --> MODEL
    MODEL -->|predetermined tool reply or final reply| CLIENT
    CLIENT --> MANAGER[ToolCallingManager]
    MANAGER --> CALLBACK[Recording ToolCallback]
    CALLBACK --> SERVICE[Fake business service / ledger]
    TEST --> ASSERT1[Assert model iterations]
    TEST --> ASSERT2[Assert callback attempts]
    TEST --> ASSERT3[Assert business commits]
    TEST --> ASSERT4[Assert tool result / finish reason / history]
    SERVICE --> ASSERT3
    CALLBACK --> ASSERT2
```

A `ScriptedChatModel` receives an ordered list of responses to emit: tool call → tool result → final answer. The test does not care what the model "thinks"—only how the application handles **known responses**.

If you keep a small test using a real model/provider, place it in a separate smoke/e2e suite with contract-level assertions rather than requiring character-for-character text matches. For timeout tests, avoid hitting real external APIs: use a fake clock, `CountDownLatch`, a stub HTTP server, or a controlled `CompletableFuture`.

## 4. Building Fake Responses with Tool Calls

Spring AI 2.1 represents a model's tool request using `AssistantMessage.ToolCall` containing `id`, `type`, `name`, and `arguments`. `ChatResponse` wraps `Generation` items.

```java
static ChatResponse toolReply(
        String id, String name, String jsonArguments) {

    AssistantMessage assistant = AssistantMessage.builder()
            .content("")
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                    id, "function", name, jsonArguments)))
            .build();

    return new ChatResponse(List.of(new Generation(assistant)));
}

static ChatResponse finalReply(String text) {
    return new ChatResponse(List.of(
            new Generation(new AssistantMessage(text))));
}
```

Use `ObjectMapper.writeValueAsString(Map.of(...))` to produce valid argument strings rather than hand-concatenating JSON. When a fake model returns two tool calls in the same assistant message, build one `AssistantMessage` with a list of two `ToolCall` items rather than two separate responses.

Example preparing a fake model with Mockito:

```java
ChatModel fakeModel = mock(ChatModel.class);
String argsJson = objectMapper.writeValueAsString(
        Map.of("orderId", "ORD-2048"));

when(fakeModel.call(any(Prompt.class))).thenReturn(
        toolReply("call_001", "getOrderStatus", argsJson),
        finalReply("The order is out for delivery."));

ChatClient client = ChatClient.builder(fakeModel).build();
```

In real tests, a fake/stub model may also need to implement `getDefaultOptions()` or metadata depending on the interface/version. A dedicated fake adapter is often more stable than mocking deep internals of `ChatModel`. Never use raw provider text snapshots to reconstruct tool calls lacking IDs or valid JSON.

## 5. A Test Tool with Its Own Counter

A simple `@Tool` can measure how many times the **callback was invoked** without touching a database:

```java
public final class RecordingOrderTools {

    private final AtomicInteger attempts = new AtomicInteger();

    @Tool(
            name = "getOrderStatus",
            description = "Look up order status, read-only.")
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        attempts.incrementAndGet();
        return "SHIPPED";
    }

    public int attemptCount() {
        return attempts.get();
    }
}
```

Standard integration test example:

```java
RecordingOrderTools tools = new RecordingOrderTools();
ChatClient client = ChatClient.builder(fakeModel).build();

String answer = client.prompt()
        .user("Status of ORD-2048?")
        .tools(tools)
        .call()
        .content();

assertThat(tools.attemptCount()).isEqualTo(1);
assertThat(answer).contains("order");
verify(fakeModel, times(2)).call(any(Prompt.class));
```

This test is meaningful when `fakeModel` emits the predetermined `toolReply` followed by `finalReply`. Counting `ChatModel.call` ensures the advisor re-invoked the model with the tool result; counting `attemptCount` ensures the callback did not run twice.

## 6. Testing Tool Results and History, Not Just Final Text

Multi-tool cases can mismatch results when running concurrently or via a custom manual loop. Tests should verify:

- Every `ToolResponseMessage.ToolResponse.id()` matches its corresponding `AssistantMessage.ToolCall.id()`.
- `ToolResponse.name()` preserves the invoked callback's name.
- `responseData()` matches the output for **that call's exact arguments**.
- History places assistant tool calls before tool responses with complete protocol pairs.
- Retries or history replays never re-execute already completed callbacks.

```java
List<ToolResponseMessage.ToolResponse> responses =
        toolResponseMessage.getResponses();

assertThat(responses)
        .extracting(ToolResponseMessage.ToolResponse::id)
        .containsExactly("call_a1", "call_b2");
```

Here `toolResponseMessage` comes from the manager/fake workflow test. For callbacks sharing a name with different arguments, **never** correlate by tool name or future completion order; correlate by tool call ID and original index.

## 7. Testing RuntimeException with the Default Processor

Spring AI wraps callback execution failures in `ToolExecutionException` so `ToolExecutionExceptionProcessor` decides whether to return a message to the model or propagate. When `alwaysThrow=false` (the default), a `RuntimeException` cause can be converted into a tool result.

```java
@Test
void runtimeErrorIsReturnedAsMessageByDefault() {
    ToolDefinition definition = mock(ToolDefinition.class);
    ToolExecutionException error = new ToolExecutionException(
            definition,
            new IllegalArgumentException("Invalid order ID."));

    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(false);

    assertThat(processor.process(error))
            .isEqualTo("Invalid order ID.");
}
```

This unit test verifies the **exception policy**, not the manager or model. Integration tests should also include a callback that deliberately throws a runtime exception and a fake model that returns a final answer after receiving the tool error message. Verify the callback ran only once, the next model turn received the error result, and the user received no stack traces or sensitive data.

Do not confuse "a runtime exception is returned to the model" with "Spring AI automatically retries the callback." The model **may decide to emit a new tool call**, but the processor only turns errors into strings per policy; it provides no automatic retry for side effects.

## 8. Checked Exceptions and Errors Have Separate Test Branches

Under the default processor, checked exceptions like `IOException` and `Error` propagate instead of becoming tool results. Because `ToolExecutionException` itself is a runtime wrapper, tests must inspect the **cause**:

```java
@ParameterizedTest
@MethodSource("nonRecoverableCauses")
void checkedExceptionAndErrorArePropagated(Throwable cause) {
    ToolDefinition definition = mock(ToolDefinition.class);
    ToolExecutionException wrapped =
            new ToolExecutionException(definition, cause);
    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(false);

    assertThatThrownBy(() -> processor.process(wrapped))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(cause.getClass());
}

static Stream<Arguments> nonRecoverableCauses() {
    return Stream.of(
            Arguments.of(new IOException("storage unavailable")),
            Arguments.of(new AssertionError("simulated fatal failure")));
}
```

Use a simulated `AssertionError` to test the `Error` branch; never try to trigger a real `OutOfMemoryError` in routine tests. If a custom `ToolCallback` throws a raw exception instead of wrapping it in `ToolExecutionException`, the manager may bypass the processor; tests should catch the exact exception at the caller boundary and fix the callback to honor the contract.

## 9. Testing alwaysThrow and Allowlists

Write two separate tests:

```java
@Test
void alwaysThrowPropagatesRuntimeCause() {
    ToolExecutionExceptionProcessor processor =
            new DefaultToolExecutionExceptionProcessor(true);

    ToolExecutionException wrapped = new ToolExecutionException(
            mock(ToolDefinition.class),
            new IllegalStateException("workflow conflict"));

    assertThatThrownBy(() -> processor.process(wrapped))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(IllegalStateException.class);
}
```

```java
final class StopWorkflowException extends RuntimeException {
    StopWorkflowException(String message) {
        super(message);
    }
}

@Test
void allowlistedRuntimeCauseIsRethrown() {
    ToolExecutionExceptionProcessor processor =
            DefaultToolExecutionExceptionProcessor.builder()
                    .alwaysThrow(false)
                    .rethrowExceptions(List.of(StopWorkflowException.class))
                    .build();

    ToolExecutionException wrapped = new ToolExecutionException(
            mock(ToolDefinition.class),
            new StopWorkflowException("Stop this workflow"));

    assertThatThrownBy(() -> processor.process(wrapped))
            .isInstanceOf(StopWorkflowException.class);
}
```

The `rethrowExceptions` allowlist accepts only `RuntimeException` classes. If a callback wraps a security exception inside another runtime wrapper, tests should verify the **direct cause** the processor actually inspects; do not assume the allowlist walks the entire cause chain automatically.

## 10. Pre- and Post-Callback Errors Do Not All Go Through the Processor

A complete test suite distinguishes error sources:

| Failure point | Example | Where to assert |
|---|---|---|
 Model/provider | HTTP 429, timeout, provider 5xx | Caller/`ChatModel` retry policy; callback is never dispatched if no tool call returned |
 Tool resolution | Unregistered callback name | Manager/resolver error; block global out-of-scope lookup |
 Argument conversion | Malformed JSON/schema | Callback wrapper or manager depending on failure point; zero side effects |
 Business authorization | Actor does not own `orderId` | Service rejects and logs security event |
 Tool callback | `IOException`, runtime domain error | `ToolExecutionException` + processor |
 Result conversion | Jackson fails to serialize DTO | Serialization error; never report false success |
 Caller/API response | HTTP client disconnects after side effect | Operation ledger/reconciliation |

Do not set `spring.ai.tools.throw-exception-on-error` expecting every network, schema, and provider error to flow through `ToolExecutionExceptionProcessor`. Assert at the **exact layer owning each error**.

## 11. Retries Exist at Multiple Layers

The word "retry" has at least five distinct meanings:

| Retry layer | What repeats | Risk to write tools |
|---|---|---|
 Provider/client model retry | Resends a model request on 429/network error | Model may emit a fresh tool call; callback may not have run yet |
 Model-generated retry | Model receives a tool error and proposes the tool again | Can duplicate business commands, even with a new tool call ID |
 Application loop retry | Code calls `executeToolCalls` twice with the same response | Re-runs callbacks unless deduplicated |
 Business service retry | HTTP/DB call to target system is retried | Can duplicate side effects when outcome is unknown |
 API/queue retry | User or queue redelivers the entire request | Can generate a new model response and new tool calls |

For read-only tools, bounded retries after timeouts pose little mutation risk, though cost, rate limits, and permissions still apply. For write tools, enforce a **server-generated** operation ID, an idempotency key at the commit point, and an `UNKNOWN_OUTCOME` state for reconciliation whenever commit status is unclear.

The Spring AI tool loop does not guarantee exactly-once business actions. Retry tests must measure **attempt count** and **business effect count** separately.

## 12. Testing Retries Without Thread.sleep

To keep tests fast and deterministic, control failure counts using counters or fake gateways:

```java
final class FlakyOrderLookup {
    private final AtomicInteger attempts = new AtomicInteger();

    String fetch(String orderId) {
        if (attempts.incrementAndGet() < 3) {
            throw new TransientDependencyException("temporary failure");
        }
        return "SHIPPED";
    }

    int attempts() {
        return attempts.get();
    }
}
```

Invoke it through the **application's controlled retry policy**, rather than expecting `ToolCallingManager` to retry automatically:

```java
FlakyOrderLookup gateway = new FlakyOrderLookup();
String status = boundedRetry.execute(() -> gateway.fetch("ORD-2048"));

assertThat(status).isEqualTo("SHIPPED");
assertThat(gateway.attempts()).isEqualTo(3);
```

`boundedRetry` is an application adapter around a resilience library or retry loop with a max budget, backoff, and deadline. Also test permanent failure: the policy must stop after N attempts rather than looping infinitely or masking failures as success.

With Reactor, use `StepVerifier` and virtual time when testing backoff delays. There is no need for `Thread.sleep(1000)` on every test run.

## 13. Retrying After an Ambiguous Timeout: The Most Critical Write-Tool Test

Dangerous scenario:

1. Model invokes `sendInvoice(invoiceId)`.
2. Callback sends request to provider; provider **actually sends the invoice**.
3. Provider response is lost, so caller sees a timeout.
4. Caller retries or model emits a new tool call.
5. Without idempotency, the invoice is sent twice.

```mermaid
sequenceDiagram
    participant A as Application
    participant L as Operation ledger
    participant G as Gateway / provider
    A->>L: Claim operationId=op-500
    L-->>A: RUNNING
    A->>G: Send invoice, Idempotency-Key=op-500
    G->>G: Executes once
    G--xA: Response lost
    A->>L: UNKNOWN_OUTCOME
    Note over A,L: Retry reuses operationId=op-500
    A->>G: Query status or resend idempotently
    G-->>A: Same existing receipt
    A->>L: SUCCEEDED, save receipt
```

Tests must build a fake gateway that completes the side effect and then throws a timeout. Assert that:

- The caller never reports "not sent" merely because the response was lost.
- Retries preserve the same `operationId` and payload hash.
- The gateway/ledger records only **one** business effect even if the callback is retried.
- If the provider does not support idempotency, transition to reconciliation instead of claiming exactly-once.
- A fresh user intent receives a new operation ID and is never conflated with an old retry.

## 14. Testing Concurrent Retries with a Barrier/Latch

Another scenario is two HTTP requests approving the same action concurrently or a message queue redelivering the same job. Do not test by launching two threads and hoping a race occurs. Use a `CountDownLatch` or barrier to synchronize timing deterministically:

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch release = new CountDownLatch(1);

Callable<InvoiceResult> job = () -> {
    ready.countDown();
    release.await();
    return invoiceService.sendOnce("op-500", "INV-2048");
};

Future<InvoiceResult> first = pool.submit(job);
Future<InvoiceResult> second = pool.submit(job);

assertThat(ready.await(2, TimeUnit.SECONDS)).isTrue();
release.countDown();

// Collect results per contract: one SUCCEEDED, one REPLAYED or identical receipt.
// Assert both threads never hit the external gateway together.
```

In real tests, shut down the executor in `finally`/`shutdownNow` and set timeouts on `Future.get`. In databases/transactions, unique constraints or compare-and-set protect the claim; an in-JVM `synchronized` block is insufficient across multiple instances.

Assert business store state after both requests, such as `committedOperations == 1`, `uniqueReceipts == 1`, and `providerCharges == 1`.

## 15. Configuring Tool Call Limits for Tests

Spring AI 2.1 sets default limits on `DefaultToolCallingManager`: at most **40 calls per tool name** and **150 total calls per turn**. In tests, configure small thresholds so you hit the limit with just a few fake responses instead of emitting hundreds of requests.

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(1)
        .maxTotalToolCalls(2)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolCallingManager(manager)
        .build();
```

When using Spring Boot auto-configuration, verify property binding with a dedicated configuration test:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 1
        max-calls-per-tool:
          findOrder: 2
        max-total-tool-calls: 3
        on-limit-exceeded: THROW
```

`excludeToolFromLimit(name)` only exempts the **per-tool limit**, not the total limit. `-1` can disable a limit via properties; never configure unlimited calls in a test loop without a deadline, as it can hang the test.

## 16. Manager Counts per Turn, Not per Instance

Limits are recalculated from the `Prompt` history: Spring AI counts `ToolResponseMessage` entries since the most recent `UserMessage`, rather than keeping a global counter on a singleton manager.

Key cases:

| History | Expectation |
|---|---|
 New turn, no tool responses yet | Counter starts fresh |
 Current turn already called `findOrder` once | Next call hits per-tool limit |
 Current turn has calls across multiple tools | Total counter sums all of them |
 History has tool calls from an older turn before a new `UserMessage` | Does not count toward the new turn |
 Resumed prompt truncates tool history of the active turn | Risks undercounting |
 Tool exempted from per-tool limit | Still counts toward total calls |

Therefore, do not write a test calling the manager twice with the **same stale prompt lacking updated history** expecting the second call to hit the limit. To test across multiple rounds, construct the next `Prompt` from the prior round's `ToolExecutionResult.conversationHistory()` per contract.

If your application uses memory / Session Memory, tests must verify a turn retains all assistant tool calls and tool responses. A repository that drops `ToolResponseMessage` can distort counters, prompt validity, and model behavior.

## 17. Testing THROW Directly on ToolCallingManager

With `onLimitExceeded(THROW)`, the manager throws `ToolCallLimitExceededException`. The exception exposes `getToolName()`, `getLimit()`, and `getPartialToolExecutionResult()` so the application knows which tool was blocked and what the batch already accomplished.

Example testing a batch with **two calls to the same tool** when the per-tool limit is 1:

```java
RecordingOrderTools tools = new RecordingOrderTools();
ToolCallback[] callbacks = ToolCallbacks.from(tools);

ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

Prompt prompt = new Prompt("Check both orders", options);
ChatResponse twoCalls = batchReply(
        call("call_a1", "getOrderStatus", orderArgs("ORD-2048")),
        call("call_b2", "getOrderStatus", orderArgs("ORD-2049")));

ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(1)
        .maxTotalToolCalls(4)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

assertThatThrownBy(() -> manager.executeToolCalls(prompt, twoCalls))
        .isInstanceOfSatisfying(
                ToolCallLimitExceededException.class,
                ex -> {
                    assertThat(ex.getToolName()).isEqualTo("getOrderStatus");
                    assertThat(ex.getLimit()).isEqualTo(1);
                    assertThat(ex.getPartialToolExecutionResult()).isNotNull();
                });

assertThat(tools.attemptCount()).isEqualTo(1);
```

`batchReply`, `call`, and `orderArgs` are test fixture builders, not Spring AI methods. `orderArgs` should use Jackson to produce JSON matching the input schema. Tests should also inspect the succeeded responses and blocked-call error response inside `getPartialToolExecutionResult()`, rather than catching the exception and ignoring partial state.

## 18. Testing THROW on ChatClient Differs from Manual Loops

With the automatic `ToolCallingAdvisor`, limit exceptions are caught by the advisor and turned into a **final generation**. The finish reason is `ToolCallLimitExceededException.FINISH_REASON`, and previously succeeded tools are stored under metadata `METADATA_PARTIAL_TOOL_RESPONSES`.

```java
ChatClient client = ChatClient.builder(fakeModel)
        .defaultAdvisors(ToolCallingAdvisor.builder()
                .toolCallingManager(manager)
                .build())
        .build();

ChatResponse response = client.prompt()
        .user("Try running the tool multiple times")
        .tools(tools)
        .call()
        .chatResponse();

assertThat(response.getResult().getMetadata().getFinishReason())
        .isEqualTo(ToolCallLimitExceededException.FINISH_REASON);
```

This test uses a fake model returning a predetermined over-limit batch. With direct `ChatModel` or a user-controlled loop, the **caller** invokes `ToolCallingManager.executeToolCalls(...)` and catches the exception itself; no advisor converts it into a final generation.

Never assert that `.content()` contains a specific error sentence whose wording may change across versions. Prefer finish reason, tool call IDs, limit value, and partial tool results.

## 19. Testing RETURN_ERROR_RESPONSE

`ToolCallLimitBehavior.RETURN_ERROR_RESPONSE` **never executes the over-limit callback**. Instead, the manager synthesizes a `ToolResponseMessage.ToolResponse` informing the model that the call was rejected due to limits.

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(1)
        .maxTotalToolCalls(5)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();

ToolExecutionResult result = manager.executeToolCalls(
        prompt, twoCalls);

assertThat(tools.attemptCount()).isEqualTo(1);
assertThat(result.conversationHistory())
        .anyMatch(ToolResponseMessage.class::isInstance);
```

Continue by parsing `ToolResponseMessage.getResponses()` in the fixture and verifying there are exactly two tool responses: one real callback output and one synthetic error tied to the over-limit call ID. Do not just count messages, because both tool responses can reside inside **the same `ToolResponseMessage`**.

With an automatic advisor, `RETURN_ERROR_RESPONSE` allows the model to be called again. Tests must include a final reply in the script and a clear deadline/budget; a model that keeps invoking the blocked tool can otherwise continue generating tokens and costs.

## 20. Testing Partial Batches Without Assuming Rollback

In a reply with three tool calls, the first two callbacks may execute before the third hits a limit. The manager throws an exception carrying a partial `ToolExecutionResult`, yet **does not roll back effects already created**.

| Call in batch | Outcome | What to assert |
|---|---|---|
 `call_1` – `getOrder` | Succeeded | Tool response matches ID |
 `call_2` – `reserveInventory` | Created reservation | Operation ledger records one reservation |
 `call_3` – `reserveInventory` | Exceeded per-tool limit | Third callback never runs |

If a test asserts only `ToolCallLimitExceededException` without checking the ledger, it misses mutated inventory state. Recovery tests must know which operations **committed**, which **never started**, and whether any entered `UNKNOWN_OUTCOME`.

Similarly, if the second callback throws an exception after calling an external service, never claim the entire batch "did nothing." Use receipts, transaction state, and idempotency keys to reconcile rather than reading model messages.

## 21. Testing Normal Stop Conditions

Not every loop termination is an error. Test:

| Condition | Execution path | Key assertion |
|---|---|---|
 First response has no tool calls | Model returns final answer | One model call, zero callbacks |
 Tool call then final answer | Automatic tool loop | Two model calls, callback runs once |
 Tool has `returnDirect=true` | Manager returns tool result directly | Callback runs, **no** extra model call |
 Batch where all tools have `returnDirect=true` | Stops after batch | No further model iteration |
 Mixed direct and non-direct batch | Model still receives tool results | Does not stop directly just for one tool |
 Manager encounters confirmation | Pauses before executing batch | Zero callbacks run for pending reply |
 `THROW` limit | Forced termination | Limit finish reason and partial results |
 Provider timeout | Fails at model layer | Error/timeout reaches boundary; no callbacks if no tool response |

To test `returnDirect`:

```java
public final class DirectTools {

    private final AtomicInteger count = new AtomicInteger();

    @Tool(description = "Return reference code directly.",
          returnDirect = true)
    public String getReference(String orderId) {
        count.incrementAndGet();
        return "REF-2048";
    }
}
```

The fake model emits a single `getReference` tool call. After `.call()`, assert `count==1`, model call count `==1`, and direct result content per contract. If the code still asks the model for a `finalReply`, the test catches the broken stop condition.

## 22. Confirmation: Pausing for a Decision Is Not an Error

Since Spring AI 2.1, `@Tool(requiresConfirmation=true)` requires an authorized approver before the tool executes. If **one** call in an assistant reply requires confirmation, **the entire reply pauses before any call in that reply executes**.

```java
public final class ApprovalTools {
    private final AtomicInteger bookingCount = new AtomicInteger();

    @Tool(description = "Book flight and create transaction.",
          requiresConfirmation = true)
    public String bookFlight(String flightNumber) {
        bookingCount.incrementAndGet();
        return "BOOKED";
    }

    int bookings() {
        return bookingCount.get();
    }
}
```

```java
ChatResponse paused = client.prompt()
        .user("Book flight VN204")
        .tools(approvalTools)
        .call()
        .chatResponse();

assertThat(ToolCallDecisions.awaitingDecision(paused)).isNotEmpty();
assertThat(approvalTools.bookings()).isZero();
```

Do not compare `.content()` to an empty string to detect confirmation: paused replies normally have no text. In streaming, awaiting keys reside on the **final chunk**; an aggregated response may not preserve those keys. Streaming tests must inspect the final chunk and allow callbacks to run only once valid decisions arrive.

## 23. Testing Deny, Allow, Invalid Decisions, and Replays

When the application resumes:

```java
ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.deny(
                "call_booking",
                "User declined booking the ticket."));

ToolExecutionResult denied = manager.executeToolCalls(
        originalPrompt, serverStoredPausedReply, decisions);

assertThat(approvalTools.bookings()).isZero();
```

`originalPrompt` and `serverStoredPausedReply` come from **server-side fixtures the client cannot modify**. Denying generates a denial tool result without invoking the callback. Allowing runs the callback; the application must still authenticate the approver and check permissions in the service.

Additional tests to include:

- When an assistant reply contains multiple calls, decisions must cover **all** calls.
- Keys absent from the paused reply are rejected.
- When a reply has missing or duplicate tool call IDs, inspect positional keys `#0`, `#1` via `ToolCallDecisions.toolCallKeys(assistantMessage)` while keeping the original reply when resuming.
- Denying a call never increments `bookings`.
- When two requests resume the same approval concurrently, only **one** claims the approval if the app persists state.
- Calling `manager.executeToolCalls(prompt, reply, decisions)` again with the same allow decision **can execute the tool a second time**; the framework does not deduplicate automatically.

This is the boundary between **testing Spring AI** and **testing application idempotency**. Manager tests prove duplicate callback attempts can happen; service tests must prove the same `operationId` never creates duplicate business effects.

## 24. Automatic ChatClient Path and Manual ChatModel Path Must Be Tested Separately

In Spring AI 2.x:

- `ChatClient` normally attaches `ToolCallingAdvisor` to orchestrate the model/tool loop automatically.
- `ChatModel.call(prompt)` returns a **raw `ChatResponse`** without executing callbacks automatically.
- When using `ChatClient` for a manual loop, disable auto-registration on **every request** in that loop.

```java
ChatResponse raw = chatClient.prompt()
        .user(question)
        .tools(tools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatResponse();

assertThat(raw.hasToolCalls()).isTrue();
assertThat(recordingTools.attemptCount()).isZero();
```

Only then does the application call `manager.executeToolCalls(prompt, raw)`, extract `conversationHistory()`, and call the next model turn with the opt-out still active.

Double-execution prevention test: when the application intentionally owns a manual loop, **never** register a custom tool advisor that also calls the manager. Spring AI 2.1 enforces a `ToolAdvisor` marker and single-tool-advisor chain invariant, yet cannot stop application code from calling the manager a second time on the same raw response. Assert callback attempt counts to catch that bug.

## 25. Streaming: Partial Arguments Must Not Be Dispatched

Some providers stream tool arguments across multiple `ToolCallPart` deltas. Individual argument fragments are usually not valid JSON yet and **are not complete tool calls**. Spring AI marks partials with `StreamingParts.isPartial(part)`; `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore them, so the manager does not execute them.

Streaming tests should simulate:

1. Chunk 1 contains partial ID/name.
2. Chunk 2 contains part of the arguments.
3. Chunk 3 contains the remaining arguments.
4. Final chunk contains the complete assistant tool call.
5. Callback runs only after the complete tool call arrives.

Before the final chunk, assert `attemptCount == 0`. After the final chunk, assert one execution with exact arguments and tool call ID.

With `.stream().content()`, tool argument deltas carry no text, so do not expect progress text there. Tests observing tool call parts must use `.stream().chatResponse()`.

## 26. Streaming Cancellation and Timeouts

A subscriber may cancel a stream once a tool has started running. Reactor's `CANCEL` signal does not roll back external side effects.

Use `StepVerifier`, `TestPublisher`, `VirtualTimeScheduler`, or a fake `Flux` depending on the scenario:

```java
StepVerifier.create(streamUnderTest)
        .thenCancel()
        .verify();
```

After cancellation, verify:

- The stream terminates on the cancel signal without emitting a fabricated final answer.
- No further callbacks dispatch **after cancel** when the contract allows halting.
- Any callback that already sent a request downstream is reconciled via its operation ID.
- Request-scoped resources are cleaned up or managed by service lifecycle hooks.
- Incomplete tool results or assistant messages are not persisted to conversation history as a completed turn.

For timeouts, test both branches: **before** the callback dispatches (no mutation), and **after** a side effect commits while the response is lost (unknown outcome). Never collapse both into "just retry once."

## 27. Fake Clocks, Deadlines, and Hanging-Test Prevention

A loop-limit test suite must not depend on CI machine speed:

- Use a fake clock / virtual time to verify backoffs and timeouts.
- Cap maximum model calls in scripted fakes; if the script runs out and the app still calls, throw a clear test error.
- Set timeouts on `Future.get`, `CountDownLatch.await`, and `StepVerifier.verify`.
- Never use random sleeps to assert concurrent callback ordering.
- For write tools, never call real email gateways, payment gateways, or production systems.
- Reset counters, session IDs, operation IDs, and fake stores between tests.

Example budgeted fake:

```java
final class ModelScript {
    private final Deque<ChatResponse> responses;

    ModelScript(List<ChatResponse> responses) {
        this.responses = new ArrayDeque<>(responses);
    }

    synchronized ChatResponse next() {
        if (responses.isEmpty()) {
            throw new AssertionError("Unexpected extra ChatModel call");
        }
        return responses.removeFirst();
    }
}
```

When the fake runs out of responses, the test fails immediately instead of hanging. Wire it into Mockito with `when(fakeModel.call(any(Prompt.class))).thenAnswer(invocation -> script.next())`.

## 28. Observability and Security in Tests

Do not test behavior while ignoring data leaks through logs or telemetry. Tool error messages, stack traces, and partial results can contain sensitive information.

Tests should verify:

| Data | Policy to check |
|---|---|
 Prompt and model completion | Never logged verbatim in production unless explicitly authorized |
 Tool arguments and results | Never log full PII, tokens, or secrets |
 Throwable / stack trace | Kept in protected server logs; never placed in tool responses |
 Metric labels | Fixed outcome/reason enums only; avoid tool call IDs or user IDs |
 Approval deny message | Sanitized before becoming a tool result for the model |
 Operation ID | Recorded in ledger/audit, never invented by the model |

For example, an integration test can pass a fake `orderId` containing a dummy token and verify the mock log/trace sink never records that token. Never use real secrets in tests. In Spring AI, `spring.ai.tools.observations.include-content` is off by default; tests can confirm production configuration keeps it `false`.

## 29. Representative CI Test Checklist

| Group | Test | What to observe |
|---|---|---|
 Happy path | One read tool then final | 2 model iterations, 1 callback |
 No-tool | Final on first turn | 1 model iteration, 0 callbacks |
 Validation | Schema-invalid JSON | Zero side effects, clear error |
 Runtime error | Default processor | Error string sent to model, no silent retry |
 Checked error | `IOException` cause | Propagates |
 Fatal error | `AssertionError` cause | Never converted to business success |
 Error policy | `alwaysThrow=true` | Runtime propagates |
 Allowlist | Selected runtime type | Cause unwrapped/rethrown |
 Model retry | Model emits same tool again | Idempotency protects mutation |
 Gateway retry | Timeout after commit | 1 business effect |
 Parallel retry | Two requests sharing operation ID | 1 atomic claim or 1 commit |
 Per-tool limit | One tool exceeds threshold | Over-limit call does not run |
 Total limit | Multiple tools exceed total | Over-limit call does not run |
 `THROW` limit | `ChatClient` path | Special finish reason, partial results |
 `THROW` limit | Manual manager path | Exception holds partial `ToolExecutionResult` |
 `RETURN_ERROR_RESPONSE` limit | Synthetic tool response | Blocked call is never dispatched |
 Return direct | `returnDirect=true` | No further model calls |
 Mixed direct batch | Direct + non-direct | Model continues per contract |
 Confirmation | Paused reply | Zero callbacks run in batch |
 Approval denied | Deny decision | Denied callback 0 calls |
 Duplicate resume | Same paused reply/decisions | Operation ledger blocks duplicate effect |
 Manual mode | Opt-out advisor on every request | Zero double execution |
 Streaming partial | Multiple fragments | Never dispatched from partial |
 Streaming cancel | Subscriber cancels | Cleanup + side-effect reconciliation |
 Security | Unauthorized | Zero mutations, zero data leaks |

Avoid a single giant E2E test covering every case. Split short tests by boundary so CI failures pinpoint whether the fault lies in the fake model, manager policy, callback, gateway, or database.

## 30. Common Testing Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
 Using a real model for every unit test | Flaky, slow, expensive | Fake/script models for contract tests |
 Asserting only final text answers | Misses duplicate callback runs | Count callback attempts and business commits |
 Re-calling manager in a loop with stale prompt | Fails to reproduce per-turn limits | Build history with `ToolExecutionResult.conversationHistory()` |
 Treating HTTP 200 as tool success | Error results may be interpreted by the model | Assert outcomes at service/processor level |
 Assuming `ToolExecutionException` always wraps runtime causes | Checked/`Error` cases misread | Assert `getCause()` |
 Using `Thread.sleep` to force races | Flaky tests | Latches, barriers, virtual time |
 Testing retries without unique operation IDs | Misses double side effects | Ledger/idempotency tests |
 Catching only the limit exception | Ignores partial batch results | Assert partial results and ledger state |
 Confusing paused replies with final answers | Callbacks may not have run | Check `ToolCallDecisions.awaitingDecision` |
 Calling callbacks on streaming partials | Executes incomplete arguments | Wait for complete tool calls |
 Testing batches of the same tool without call IDs | Results can be mismatched | Assert ID/name/`responseData` |
 Registering both auto advisor and manual manager | Callbacks execute twice | Pick a single loop owner |

## 31. Pre-Merge Checklist

- Pin the Spring AI version used in tests and note 1.x/2.x differences.
- Unit tests cover runtime exceptions, checked exceptions, `Error`, `alwaysThrow`, and `rethrowExceptions`.
- Tests include callback spies/counters and a business operation ledger rather than asserting final text alone.
- Manager tests cover per-tool limits, total limits, `THROW`, and `RETURN_ERROR_RESPONSE`.
- Tests prove blocked calls do not dispatch and partial batches may have committed earlier calls.
- Tests verify limits count from current-turn history and reset upon a new `UserMessage`.
- Tests cover normal stops, `returnDirect`, confirmation pauses, denials, errors, and streaming cancellation.
- When orchestrating manually, tests verify auto-advisor opt-out on every `ChatClient` turn.
- Retry tests preserve operation IDs across timeouts/replays and verify a single business effect.
- Concurrency tests use barriers/latches, timeouts, and transactions/unique constraints.
- Unit tests avoid production data, live provider credentials, and long sleeps.
- Telemetry/log tests verify arguments, tool results, tokens, PII, and stack traces never leak.
- CI separates unit/component/integration/e2e suites and reports failure boundaries clearly.

## 32. References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool calling loop, `ToolCallingManager`, exception processor, per-tool/per-turn limits, and both overflow behaviors.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): `requiresConfirmation`, batch-wide pause, `ToolCallDecisions`, deny/allow, and replay warning.
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): auto loop, hooks, opt-out, and automatic vs. manual differences.
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): manual execution loop and `ToolExecutionResult.conversationHistory()`.
- [ToolCallLimitExceededException API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallLimitExceededException.html): `getLimit()`, `getToolName()`, partial result, and `FINISH_REASON`.
- [DefaultToolExecutionExceptionProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolExecutionExceptionProcessor.html): error handling and `alwaysThrow`.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): tool observations and avoiding sensitive content emission.

**Conclusion:** testing errors, retries, limits, and stop conditions must measure **what the model requested**, **what the manager allowed**, **how many times callbacks executed**, **how many times business operations committed**, and **why the loop terminated**. Combining deterministic fake models with exception processor tests, limit/history tests, and idempotency tests catches orchestration bugs before they turn into duplicate emails, mistaken order cancellations, or unreconcilable transactions.
