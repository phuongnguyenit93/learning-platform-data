# Advisor Extensions

## Testing Interactions Among Custom Advisors, History, and Execution Limits

A custom advisor may work properly when a model answers in a single turn, yet break the application when the model requests multiple `@Tool` calls in sequence. For example: an advisor that filters history to save tokens accidentally removes `ToolResponseMessage`; an advisor that retries the entire `ChatClient` causes a payment tool to run again; or two advisors both managing history duplicate every tool response. If you only assert on the final answer, those bugs are very easy to miss.

In the `SPRING_AI_TOOL_CALLING` module, the model generates tool-call requests containing a name and JSON arguments, while the application owns `ToolCallback`, schemas, `ToolContext`, authorization, and execution responsibilities. This article focuses on **testing interactions** among three mechanisms: (1) custom advisors in the chain, (2) conversation history sent back to the model, and (3) tool execution count limits. The goal is to establish invariants and reproducible tests so you can optimize prompts or add guardrails without accidentally bypassing limits, dropping completed results, or running side effects twice.

The APIs are presented against **Spring AI 2.1.0**. In this version, `ChatClient` auto-registers `ToolCallingAdvisor` when no custom `ToolAdvisor` is present; calling `ChatModel` directly only returns the model response without executing tools automatically. `ChatMemory`/`MessageChatMemoryAdvisor` are deprecated legacy APIs, while `SessionAdvisors` is the modern approach for storing history with tool calls.

### 1. Three Invariants to Verify Together

A test asserting only that "the advisor was called" is insufficient. Three groups of invariants interact as follows:

| Group | Invariant to preserve | Example failure |
| --- | --- | --- |
| **Advisor chain** | Exactly **one** component owns the tool loop; advisors sit in the right positions | A custom `ToolAdvisor` replaces the default but never executes callbacks |
| **Conversation history** | Each model turn sees the exact required messages, tool call IDs match tool response IDs, no extra copies | User message appended twice; assistant tool request dropped when memory reloads |
| **Execution limits** | Tool counters only count recorded invocations in the **current turn** and do not vanish when forwarding history is compacted | Model loops tools infinitely after a custom hook trims history; previous turn's limits leak into the new turn |

A request can satisfy two groups while still failing the third. For instance, output and history look valid yet the callback ran 11 times when `maxCallsPerTool("search", 10)` is the limit; conversely, the limit triggers properly yet a successful tool response completed before hitting the cap was not preserved.

### 2. Advisor Chain Diagram and Observation Positions

```mermaid
flowchart TD
    U[Authenticated request] --> O[Outer observer outside turn - order +100]
    O --> S[SessionTurnAdvisor - +200]
    S --> T[ToolCallingAdvisor - +300]
    T --> G[Custom per-round guard - +400]
    G --> M[SessionMemoryAdvisor - +1000]
    M --> L[ChatModel]
    L -->|Model tool calls| T
    T --> X[ToolCallingManager]
    X --> C[ToolCallback - business service]
    C --> X
    X -->|Tool results + full turn state| T
    T -->|Next iteration| G
    L -->|Final model reply| T
    T --> S
    S --> O
```

In Spring AI 2.1, smaller order values run **farther from the model** (outside); larger order values run **closer to the model** (inside). Default values below are relative to `Ordered.HIGHEST_PRECEDENCE`:

| Advisor | Default order | Scope |
| --- | --- | --- |
| Custom outer observer `+100` | Before `SessionTurnAdvisor` | Once for the whole request/turn |
| `SessionTurnAdvisor` `+200` | Outside tool loop | Handles turn, session, special terminations, compaction |
| `ToolCallingAdvisor` `+300` | Tool loop | Calls model, executes callbacks, loops |
| Custom per-round advisor `+400` | Inside tool loop | Each model round, both `.call()` and `.stream()` if supported |
| `SessionMemoryAdvisor` `+1000` | Inside tool loop | Loads and saves transcript for each round |

**Note:** these values are Spring AI 2.1 defaults. If the application changes `advisorOrder(...)` for the tool loop or memory, recalculate inside/outside relationships; do not rely solely on example numbers. For advisors sharing the same order, verify actual sorting behavior—better yet, assign distinct orders to avoid configuration-dependent ordering.

### 3. Never Mark an Observing Advisor as `ToolAdvisor`

`ToolAdvisor` is the **execution-loop ownership marker**. `DefaultChatClient` ensures there is exactly one tool advisor: if none exists, it adds `ToolCallingAdvisor`; if a custom marker exists, it skips the default loop; two markers trigger an error.

| Purpose | Should implement | Carries `ToolAdvisor` marker? |
| --- | --- | --- |
| Measure latency, record intent, check request scope | `CallAdvisor`, `StreamAdvisor` | No |
| Inject/select tools per iteration while keeping base loop | Subclass `ToolCallingAdvisor` with protected hooks | Yes, inherited |
| Replace full orchestration | Custom `ToolAdvisor` combined with Call/Stream advisor | Yes, takes full responsibility |
| Change limits, resolver, or error processor | Custom `ToolCallingManager` passed to builder | No need to add an advisor |

The first test must verify **how many times the callback actually ran**, not just final text. If a logging advisor accidentally implements `ToolAdvisor` without calling the manager, the model can still return an assistant tool-call request while the tool never runs. If a custom advisor executes tools itself while the default loop is also registered, there is risk of duplicate execution or startup/request rejection under the single-marker invariant.

### 4. Stable Test Dataset: Two Tools and a Sequence of Model Rounds

Never use a real LLM to decide when to call tools in unit/component tests. Provide fixed responses:

```text
Round 1: User "Check two orders"
         AssistantToolCall(id=call-A, name=lookupOrder, args={"orderId":"ORD-1"})
Round 2: ToolResponse(id=call-A, name=lookupOrder, data="SHIPPED")
         AssistantToolCall(id=call-B, name=lookupOrder, args={"orderId":"ORD-2"})
Round 3: ToolResponse(id=call-B, name=lookupOrder, data="PENDING")
         Assistant final: "Checked both orders"
```

With two calls of the same name but distinct IDs, tests can verify all of:
- The tool was called exactly twice.
- Each `ToolResponseMessage.ToolResponse.id()` matches `AssistantMessage.ToolCall.id()`.
- The next round's prompt contains a complete call/result pair for the previous round.
- No messages from another session or duplicates injected by advisors exist.

A Java fixture using `@Tool` and a counter, easy to use with JUnit 5/Mockito:

```java
final class OrderTools {

    final AtomicInteger lookups = new AtomicInteger();

    @Tool(description = "Look up an order within permitted scope")
    public String lookupOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext context) {

        String tenantId = (String) context.getContext().get("tenantId");
        if (!"tenant-test".equals(tenantId)) {
            throw new AccessDeniedException("Invalid tenant");
        }
        lookups.incrementAndGet();
        return "ORD-1".equals(orderId) ? "SHIPPED" : "PENDING";
    }
}
```

In production, `tenantId` must come from an authenticated security context and the service must verify per-resource permissions; the test snippet uses a fixed value to remove nondeterminism. Never use model-generated data to authenticate tenants.

### 5. Observing the Right Scope: Outer Observer vs. Per-Round Observer

An observer running **outside** the tool loop sees one request/turn and final result; an observer running **inside** can see multiple model rounds. Thus the same request from section 4 produces different observation counts.

| Position | Request before | Response after | Expectation on 3-round fixture |
| --- | --- | --- | --- |
| Outer, order `+100` | Before entire turn | After loop (or error) | Once |
| Per-round, order `+400` | Each model call | Each model round | Three times |
| `ToolCallingAdvisor` | One recursive lifecycle | Stops when no more calls/direct/limit | One loop, two executions |
| Session Memory, order `+1000` | Each view load | Each recorded response | Accurate transcript, no duplication |

These counts are not "the number of tools executed". One model round can request multiple tools in the same response; a loop can end on confirmation, limit, or refusal without running tools. When auditing, separate `TOOL_REQUESTED` (model proposed), `TOOL_STARTED` (callback executed), `TOOL_SUCCEEDED` (business service confirmed), and `TOOL_SKIPPED_LIMIT`.

### 6. Example Per-Round Observer That Does Not Alter History

An observing advisor should leave `ChatClientRequest`/`ChatClientResponse` untouched to avoid altering tool-call IDs or message structure. Below is a blocking-path example; implement the streaming path equivalently if the application uses `.stream()`.

```java
public final class RoundCounterAdvisor implements CallAdvisor {

    private final AtomicInteger modelRounds = new AtomicInteger();

    @Override
    public String getName() {
        return "RoundCounterAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        modelRounds.incrementAndGet();
        return chain.nextCall(request); // Does not execute tools itself.
    }

    public int observedRounds() {
        return modelRounds.get();
    }
}
```

`AtomicInteger` here is strictly for a **test fixture**; in an application handling concurrent requests, never use this singleton variable as a per-conversation counter or limit, as it would mix state across users. Keep state per request/session or emit aggregate counts to a Micrometer metric.

Example verification after using a stub `ChatModel` with two tool-call rounds and one final round:

```java
assertThat(roundObserver.observedRounds()).isEqualTo(3);
assertThat(orderTools.lookups.get()).isEqualTo(2);
verify(chatModel, times(3)).call(any(Prompt.class));
```

Do not use the advisor's counter to enforce **tool call count** limits: one round can contain 0, 1, or many tool calls; callers may also use streaming, `returnDirect`, or confirmation, making round count differ from execution count.

### 7. Who Owns History Between Iterations?

`ToolCallingAdvisor` enables `conversationHistoryEnabled(true)` by default. In this mode, the advisor retains history for the **current turn** and forwards the full history to the model on the next iteration. This fits when any memory advisor sits **outside** the loop or when persistence across turns is not needed.

When a `MemoryAdvisor` sits **inside** the loop, use `disableInternalConversationHistory()`. Then the tool advisor forwards only the system message and newest message (typically the tool result) to inner advisors; the memory advisor loads persisted history and assembles the prompt.

| Configuration | Owner of full history | Verification point |
| --- | --- | --- |
| No memory advisor | Internal history of `ToolCallingAdvisor` | Next model round sees all calls/results in the turn |
| Legacy `MessageChatMemoryAdvisor` order `+200` | Internal history within turn, memory across turns | Does not require legacy repository to store tool messages |
| Legacy memory order `+400` | Memory sits inside loop | Disable internal history; repository must support tool messages |
| `SessionAdvisors` 2.1 with defaults `+200`/`+1000` | `SessionService` manages event log and active view | Keep both advisors, avoid duplicates, persist direct/limit results |
| Custom `ToolCallingAdvisor` + custom memory | Per application configuration | Do not rely on auto-detection meant only for auto-registered advisor |

When `DefaultChatClient` **auto-registers** the tool advisor and detects a `MemoryAdvisor` inside the loop, it automatically disables internal conversation history. If your code **manually builds** `ToolCallingAdvisor` or a subclass, configure the history flag explicitly to match your memory setup.

### 8. Diagram of the Two History Paths—Never Mix Arbitrarily

```mermaid
flowchart TD
    A[Assistant tool call] --> B[ToolCallingManager executes]
    B --> C[ToolExecutionResult.conversationHistory]
    C --> D{Memory inside loop?}
    D -->|No| E[Tool advisor keeps full turn history]
    E --> F[Next round prompt]
    D -->|Yes| G[Tool advisor forwards appropriate delta only]
    G --> H[Memory advisor loads active history + delta]
    H --> F
    F --> I[Model receives matching call/result IDs]
```

A common mistake is:

```java
// WRONG: result.conversationHistory() already includes previous messages.
List<Message> next = new ArrayList<>(prompt.getInstructions());
next.addAll(toolExecutionResult.conversationHistory());
```

The correct usage in a manual loop is taking the **entire** returned list:

```java
Prompt nextPrompt = new Prompt(
    toolExecutionResult.conversationHistory(),
    prompt.getOptions());
```

If a custom advisor passes a delta list to memory inside the loop, memory must know how to merge that delta with the session event log. Feeding full history into memory when it also loads full history can duplicate messages. Never try to "deduplicate" by text comparison alone; identical text does not mean the same tool call ID.

### 9. Reading and Modifying History in a Subclass: A Sensitive Extension Point

Spring AI 2.1 supports two hooks:

```java
protected List<Message> doGetNextInstructionsForToolCall(
    ChatClientRequest request,
    ChatClientResponse response,
    ToolExecutionResult execution);

protected List<Message> doGetNextInstructionsForToolCallStream(
    ChatClientRequest request,
    ChatClientResponse response,
    ToolExecutionResult execution);
```

This hook determines **which messages are forwarded** down the advisor chain on the next iteration. If no logic change is needed, keep the default:

```java
@Override
protected List<Message> doGetNextInstructionsForToolCall(
        ChatClientRequest request,
        ChatClientResponse response,
        ToolExecutionResult execution) {

    return super.doGetNextInstructionsForToolCall(
        request, response, execution);
}
```

**Invariants when customizing the hook:**

1. Assistant tool-call requests must remain paired with tool responses, keeping matching `id` and `name`.
2. Never change a `ToolResponseMessage` role into `AssistantMessage` or vice versa.
3. Never drop system/developer policy messages to save tokens.
4. Never pull history from another conversation even with an identical user question.
5. Never forward a tool result containing sensitive data into a session owned by another user.
6. Never duplicate messages when using `SessionMemoryAdvisor`.
7. Never artificially lower "executed tool count" by deleting messages from the forwarded prompt.

For long histories, prefer compaction along **turn** boundaries in Session Memory. Tool-call messages are protocol pairs: slicing one half off can cause provider rejections or cause memory read guards to discard the remaining half.

### 10. Session Memory 2.1: Must Keep Both Advisors

`SessionAdvisors.builder(sessionService).build()` creates two advisors with distinct responsibilities:

- `SessionTurnAdvisor` order `+200`: outside the tool loop; captures the final turn outcome, saves tool results when the loop ends without another model round (e.g., `returnDirect` or call-limit breach), and handles compaction.
- `SessionMemoryAdvisor` order `+1000`: inside the tool loop; loads the active view and records messages for each model round, including assistant tool-call requests and tool responses.

Simple configuration example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
    .build();

String answer = chatClient.prompt()
    .user("Check order status")
    .tools(orderTools)
    .toolContext(Map.of("tenantId", verifiedTenantId))
    .advisors(SessionAdvisors.session(authorizedSessionId))
    .call()
    .content();
```

If a custom advisor runs **before** `SessionTurnAdvisor` and interacts with `SessionService` directly, verify context/session ownership before calling `findOrCreate`. Session advisors can create a nonexistent session on use; they do not perform authorization on client-supplied IDs themselves. In multi-tenant environments, verify owner/tenant in the service or repository on every read/write operation.

**Testing note:** `SessionMemoryAdvisor` alone does not save tool results on a loop ending with `returnDirect` because there is no subsequent model round; `SessionTurnAdvisor` must be kept. A correct final answer does not prove persistence succeeded.

### 11. Expected History Table Across Three Configurations

Using a fixture of one user request, two tool calls, and a final answer:

```text
USER: Compare two orders
ASSISTANT: tool call id=call-A
TOOL: result id=call-A
ASSISTANT: tool call id=call-B
TOOL: result id=call-B
ASSISTANT: Checked both orders
```

| Configuration | Model round 3 prompt | Repository after turn |
| --- | --- | --- |
| No memory, internal history ON | Has user, two assistant tool calls, two results | Not persisted long-term by default |
| Legacy memory outside loop, internal ON | Full transcript built by tool advisor | Repository sees only user/final assistant |
| Session Memory inside loop, internal OFF | Transcript via active view from repository | Event log contains tool calls, responses, final answer |
| Custom hook drops response id=call-A | No longer a valid pair | Protocol error or read guard hides message |
| Both internal full history and memory re-append | Likely duplicates | Repeated calls/results or user prompt |

When running tests, capture the `Prompt` sent to `ChatModel` using `ArgumentCaptor<Prompt>`. Check ID/role pairs, counts, and valid ordering; do not check only substring `"SHIPPED"` since the model could return the right text despite corrupted history.

### 12. Tool Execution Limits Are Not Model Round Limits

`DefaultToolCallingManager` in Spring AI 2.1 has these default limits:

| Limit | Default | Meaning |
| --- | --- | --- |
| `maxCallsPerTool` | 40 | Number of times a single tool name executes in the **current turn** |
| `maxTotalToolCalls` | 150 | Total calls across all tools in the current turn |
| `maxCallsPerTool("lookupOrder", n)` | Configured | Overrides limit for one tool |
| `excludeToolFromLimit("toolName")` | None | Exempts from **per-tool** limit, still counts toward total |
| `onLimitExceeded` | `THROW` | Throws with partial result or synthesizes error response |

Tight limit example for testing:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(5)
    .maxCallsPerTool("lookupOrder", 2)
    .maxTotalToolCalls(3)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();

ToolCallingAdvisor loop = ToolCallingAdvisor.builder()
    .toolCallingManager(manager)
    .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER)
    .build();
```

Limiting tool calls does **not** limit model rounds, tokens, HTTP timeouts, or threads. A model can keep returning responses without tool calls; one model round can also request multiple tool calls. To limit tokens, latency, or concurrency, add separate budgets and guardrails.

### 13. Common Trap: Disabling Internal History Does Not Disable Limits

This is a critical invariant of Spring AI 2.1:

- `conversationHistoryEnabled(false)` changes **which messages are forwarded to downstream advisors/model**.
- `ToolCallingAdvisor` still retains the **full history of the running turn** to pass to the manager and compute limits.
- `DefaultToolCallingManager` counts invocations from `ToolResponseMessage`s in the **current turn**, from the most recent `UserMessage` onward.
- The manager does not hold a mutable counter in a singleton; call counts are derived from history, so the same manager can be shared across independent requests.

```mermaid
flowchart TD
    A[New tool result] --> B[Full turn history in loop]
    B --> C[ToolCallingManager counts calls]
    B --> D[History hook]
    D --> E[Only delta forwarded when internal history OFF]
    E --> F[SessionMemoryAdvisor loads active view]
    F --> G[Next model iteration prompt]
    C --> H{Limit exceeded?}
    H -->|Yes| I[THROW / RETURN_ERROR_RESPONSE]
    H -->|No| J[Allow next callback]
```

Consequently, a test configuring `disableInternalConversationHistory()` must verify it **still halts on the third attempt** when `maxCallsPerTool("lookupOrder", 2)`. If a test exceeds the limit late, suspect a custom manager/manual orchestration passing incomplete history rather than concluding the internal history flag clears limits.

### 14. When Do Earlier Turns Not Count Toward the New Turn?

A turn is a meaningful business boundary. Under the default contract, the manager counts tool responses **after the last `UserMessage`**, ignoring tool results from earlier turns loaded by memory.

Example:

```text
Turn 1:
  USER "Check ORD-1"
  ASSISTANT tool call id=call-A
  TOOL response id=call-A
  ASSISTANT final answer

Turn 2:
  USER "Check ORD-2"
  ASSISTANT tool call id=call-B
  TOOL response id=call-B
```

If the per-tool limit is 1, each turn can invoke `lookupOrder` once: `call-A` does not cause `call-B` to be blocked. Tests should use the **same session ID** with two separate `UserMessage`s and verify call counts before/after the turn boundary.

If a custom advisor strips the last `UserMessage` from the history used by the manager to count, the counting scope can break. Likewise, never inject a synthetic `UserMessage` between tool calls just to reset limits. Both violate the turn-counting contract and must be tested in custom orchestration.

### 15. Two Distinct Limit-Exceeded Behaviors

| Behavior | Behavior | When to use |
| --- | --- | --- |
| `ToolCallLimitBehavior.THROW` | Manager throws `ToolCallLimitExceededException` holding partial execution result; `ToolCallingAdvisor` turns the breach into a final response with one `Generation` | Want to halt the loop cleanly and surface limit error to caller |
| `RETURN_ERROR_RESPONSE` | Over-limit call does not run; manager synthesizes a tool-error response for the model; loop can continue | Want the model to see the limit and switch to answering without further tools |

Do not confuse either policy with "discarding all results". In `THROW` mode, `ToolCallLimitExceededException.getPartialToolExecutionResult()` exposes calls in the **current batch** that completed before the breach, plus the error result for the exceeding call. The advisor builds a breach `Generation` with a dedicated `FINISH_REASON` and places successful tool responses into metadata `METADATA_PARTIAL_TOOL_RESPONSES`.

In `RETURN_ERROR_RESPONSE` mode, the blocked callback **does not execute**, yet the model may still try calling other tools. If it keeps proposing exhausted tools, the application must monitor round count, latency, and tokens and terminate via another budget/timeout; switching behavior to `RETURN_ERROR_RESPONSE` does not guarantee a hard bound on model calls.

### 16. Component Test: Limit 2 Preserves Completed Results in Batch

Using the `OrderTools` fixture from section 4 and a model response containing **three** tool calls for the same tool, `ToolCallingManager` must run the first two calls, block the third, and return partial results in the exception.

```java
static AssistantMessage.ToolCall call(String id, String orderId) {
    return new AssistantMessage.ToolCall(
        id,
        "function",
        "lookupOrder",
        "{\"orderId\":\"" + orderId + "\"}");
}

static ChatResponse batch(AssistantMessage.ToolCall... calls) {
    AssistantMessage assistant = AssistantMessage.builder()
        .content("")
        .toolCalls(List.of(calls))
        .build();

    return new ChatResponse(List.of(new Generation(assistant)));
}

@Test
void hittingLimitPreservesFinishedResults() {
    OrderTools tools = new OrderTools();

    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(tools))
        .toolContext(Map.of("tenantId", "tenant-test"))
        .build();

    Prompt prompt = new Prompt(
        List.of(new UserMessage("Check three orders")),
        options);

    ChatResponse request = batch(
        call("call-A", "ORD-1"),
        call("call-B", "ORD-2"),
        call("call-C", "ORD-3"));

    ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool("lookupOrder", 2)
        .maxTotalToolCalls(5)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

    assertThatThrownBy(() -> manager.executeToolCalls(prompt, request))
        .isInstanceOfSatisfying(
            ToolCallLimitExceededException.class,
            exception -> {
                ToolExecutionResult partial =
                    exception.getPartialToolExecutionResult();

                List<String> responseIds =
                    partial.conversationHistory().stream()
                        .filter(ToolResponseMessage.class::isInstance)
                        .map(ToolResponseMessage.class::cast)
                        .flatMap(m -> m.getResponses().stream())
                        .map(ToolResponseMessage.ToolResponse::id)
                        .toList();

                assertThat(responseIds).contains("call-A", "call-B");
                // call-C may have a synthesized error response.
            });

    assertThat(tools.lookups.get()).isEqualTo(2);
}
```

This is a **manager component test**, needing no `ChatClient` or real LLM. It verifies execution counts and preserved IDs. Do not assert that `partial.conversationHistory()` has only two results: in `THROW` mode, the exception also contains a **synthesized error response** for the limited call. Distinguish `SUCCEEDED` outcomes from error results when auditing.

If the first tool had a side effect, blocking the third does not undo what already completed. In real systems, always combine idempotency and auditing.

### 17. Integrating with Custom Advisors: Counting Callbacks, Model Rounds, and History

After the manager component test, use a mock `ChatModel` emitting tool calls then a final answer. The same test should observe all three metrics:

```java
@Test
void roundObserverDoesNotDuplicateExecutions() {
    OrderTools tools = new OrderTools();
    RoundCounterAdvisor observer = new RoundCounterAdvisor();

    ChatModel model = mock(ChatModel.class);
    when(model.call(any(Prompt.class))).thenReturn(
        batch(call("call-A", "ORD-1")),
        batch(call("call-B", "ORD-2")),
        new ChatResponse(List.of(
            new Generation(AssistantMessage.builder()
                .content("Checked")
                .build()))));

    ChatClient client = ChatClient.builder(model)
        .defaultAdvisors(observer)
        .build();

    String answer = client.prompt()
        .user("Check two orders")
        .tools(tools)
        .toolContext(Map.of("tenantId", "tenant-test"))
        .call()
        .content();

    assertThat(answer).contains("Checked");
    assertThat(tools.lookups.get()).isEqualTo(2);
    assertThat(observer.observedRounds()).isEqualTo(3);
    verify(model, times(3)).call(any(Prompt.class));
}
```

This test proves the observer does not disrupt the default tool loop. To inspect history, capture requests sent to the model with `ArgumentCaptor<Prompt>`:

```java
ArgumentCaptor<Prompt> captor = ArgumentCaptor.forClass(Prompt.class);
verify(model, times(3)).call(captor.capture());

List<Message> thirdPrompt =
    captor.getAllValues().get(2).getInstructions();

List<String> responseIds = thirdPrompt.stream()
    .filter(ToolResponseMessage.class::isInstance)
    .map(ToolResponseMessage.class::cast)
    .flatMap(m -> m.getResponses().stream())
    .map(ToolResponseMessage.ToolResponse::id)
    .toList();

assertThat(responseIds)
    .containsExactlyInAnyOrder("call-A", "call-B");
```

In a thorough test, also check each `AssistantMessage.ToolCall.id()`, that tool requests precede tool responses, and that no duplicate identical `UserMessage` exists.

### 18. Testing That Custom History Hooks Do Not Break Limit Counting

Scenario to catch: a subclass uses `disableInternalConversationHistory()` or a custom hook forwarding only deltas, then loops multiple tool calls. Limits must still halt based on **full turn state**.

A deterministic test plan:

```text
GIVEN:
  maxCallsPerTool("lookupOrder", 2)
  SessionMemoryAdvisor inside loop (+1000)
  ToolCallingAdvisor customized, internalHistory=false
  Model returns call-A, then call-B, then call-C

WHEN:
  ChatClient.call() performs three potential iterations

THEN:
  lookupOrder executes only twice
  call-C is marked limit-exceeded; not executed
  Session transcript stores call-A and call-B results
  No duplicated UserMessage / ToolResponseMessage
  Limit does not reset when history forwarded to model is shortened
```

Illustrative configuration:

```java
ToolCallingManager limitedManager = ToolCallingManager.builder()
    .maxCallsPerTool("lookupOrder", 2)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();

ToolCallingAdvisor customLoop = ToolCallingAdvisor.builder()
    .toolCallingManager(limitedManager)
    .disableInternalConversationHistory()
    .build();

ChatClient client = ChatClient.builder(chatModelStub)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build())
    .defaultAdvisors(customLoop)
    .build();
```

**Configuration note:** this is an explicitly registered custom tool advisor, so auto-registration does not add the default loop. Disabling internal history is configured intentionally in code rather than relying on auto-adjustment meant for auto-registered advisors.

Do not write tests that "clear all messages before every iteration" to save tokens: that mutates the state used for turn counting, not just prompt optimization. Tests must verify prompts sent to the model remain valid while the manager uses complete turn history per framework contract.

### 19. Testing Partial Batches When Hitting Limits

A single model response can contain multiple tool calls simultaneously:

```text
Assistant tool calls:
  call-A -> lookupOrder("ORD-1")  : succeeds
  call-B -> lookupOrder("ORD-2")  : succeeds
  call-C -> lookupOrder("ORD-3")  : hits limit
```

With `THROW` and `ToolCallingAdvisor`:

- The two completed callbacks **must not re-run**.
- The advisor constructs **one** `Generation` reporting the limit breach; it does not emit a parallel "success" generation alongside an error generation that would mislead callers about the final answer.
- Previously succeeded tool responses are placed in `METADATA_PARTIAL_TOOL_RESPONSES`.
- `SessionTurnAdvisor` persists tool results on termination paths without a subsequent model round, keeping the session event log consistent.
- A committed mutating tool must still be reconciled by operation ID if the round ends in an error.

An integration test should inspect **response metadata and session repository** alongside callback counts rather than checking only `response.getResult().getOutput().getText()`. When preserving traceability, store IDs and per-call status; never log raw arguments or sensitive tool results.

### 20. `RETURN_ERROR_RESPONSE` Scenario: Model May Continue

With this behavior, a limit breach is represented as a tool-error response so the model can choose how to reply or switch to another workflow.

Tests should stub:

```text
Round 1: tool call-A -> success
Round 2: tool call-B -> limit error response
Round 3: model final "Limit reached, please try again later"
```

Key assertions:
- The over-limit attempt **does not invoke the callback again**.
- `ToolResponse.id()` on the error response still matches `ToolCall.id()`.
- The next model round receives limit information instead of a fake result.
- A final assistant response is produced by the model in the fixture.
- Audit status distinguishes `SKIPPED_LIMIT` from `SUCCEEDED`.

**Risk:** the model may keep requesting the limited tool, creating extra model rounds without executing tools. If the application needs hard deadlines, add time limits, token/round budgets, or circuit breakers at the orchestration layer; per-tool call limits alone do not stop all forms of model recursion.

### 21. Testing `returnDirect` and Confirmation with Custom Advisors

`returnDirect` is metadata on a tool callback, not a signal that memory saved successfully. When all calls in a response have `returnDirect=true`, the manager returns `ToolExecutionResult.returnDirect()==true` and the tool loop makes no further model call. For a mixed direct/non-direct batch, the manager still sends **all** tool results back to the model.

Test matrix:

| Scenario | Callback executes? | Next model round? | Required history |
| --- | --- | --- | --- |
| One normal tool | Yes | Yes | Tool request/result then assistant final |
| One direct tool | Yes | No | Tool request/result; `SessionTurnAdvisor` handles exit |
| Two direct tools | Both | No | Both results with matching IDs |
| One direct + one normal | Both | Yes | Both results in next round prompt |
| Tool requires confirmation | No, until approved | Paused | Persists pending state, must not report success |
| Approver denies | No side effect | Can continue with denied result | Distinguishes denied result from execution result |

A custom advisor must not strip the `returnDirect` flag when transforming responses, must not synthesize a fake `AssistantMessage` to "preserve history", and must not run callbacks before confirmation. Tests must assert model call counts and service execution counts, not only final text.

### 22. Streaming: Test Both `call()` and `stream()` Paths

A custom `CallAdvisor` may work well on the blocking path yet never run when requests use `.stream()`. If the same policy must apply to both, implement the corresponding `StreamAdvisor` or override both hook groups on `ToolCallingAdvisor`.

| Blocking | Streaming | What to verify |
| --- | --- | --- |
| `doBeforeCall` | `doBeforeStream` | Tool allowlist and scope before each model round |
| `doAfterCall` | `doAfterStream` | Complete / aggregated response per iteration |
| `doGetNextInstructionsForToolCall` | `doGetNextInstructionsForToolCallStream` | Call/result pairs forwarded properly |
| `doFinalizeLoop` | `doFinalizeLoopStream` | Result aggregation / resource cleanup on errors and cancel |

Streaming providers can emit `ToolCallPart` partial arguments. A partial part is **not** a complete tool call; `hasToolCalls()` ignores it and the manager must never execute callbacks from incomplete JSON fragments. Therefore tests must verify:
1. UI can observe progress chunks while callback execution count stays 0.
2. When the complete tool call arrives, the callback runs **once**.
3. The tool response with matching ID is fed into the next model round.
4. If limits are hit, no extra executions or false final answers occur.
5. Stream cancellation is never treated as proof that remote side effects rolled back.

For Session Memory, test both `getMessages(sessionId)` (full event log) and `getActiveMessages(sessionId)` (active view). `SessionTurnAdvisor` handles special termination paths; do not infer persistence solely from chunks observed at the client.

### 23. Retry Advisors Can Run Side Effects Twice

An easy pitfall when combining a retry advisor with the tool loop is placing retry **outside** `ToolCallingAdvisor`, then retrying the entire `ChatClient` call when the final answer or provider fails. If a mutating tool already committed before the failure, retrying the whole turn can make the model emit a new tool call ID and perform the **same business action** again.

```mermaid
flowchart TD
    A[RetryAdvisor outside tool loop] --> B[Turn attempt 1]
    B --> C[Payment tool commits]
    C --> D[Final model round times out]
    D --> E[Retry entire turn]
    E --> F[Model generates new tool call ID]
    F --> G{Business idempotency exists?}
    G -->|No| H[Risk of duplicate payment record]
    G -->|Yes| I[Service returns existing operation result]
```

Distinguish three retry scopes:
- **Retry model call**: does not necessarily re-execute tools, if placed inside the loop and not repeating requests with side effects.
- **Retry tool callback**: can re-execute HTTP/DB side effects; safe only when the business action is idempotent or uses an idempotency key.
- **Retry entire ChatClient turn**: can initiate a fresh chain of model, tools, memory, and auditing; must satisfy business retry requirements.

**Tool-call ID is not a durable idempotency key.** The model can generate a brand-new ID on retry. Mint an operation ID on the server, persist it in business storage, enforce transactions/unique constraints, and reconcile state on upstream timeouts.

Failure-injection tests should simulate "tool committed, final model round failed", then assert:
- Only one durable business operation exists, never two records.
- The advisor may return an error/UNKNOWN without losing the audit trail of the completed operation.
- Retries occur only per explicit policy, never relying on tool call IDs matching.

### 24. Concurrent Sessions: Optimistic Versioning Does Not Replace Turn Serialization

Two HTTP requests sharing the same session ID can execute concurrently:

```text
Request A: reads session version 12, model calls tool A
Request B: reads session version 12, model calls tool B
Request B: writes tool response B
Request A: tool response A arrives late
```

Spring AI Session Memory uses an append-only event log and provides `getEventVersion(sessionId)` and `appendEvents(sessionId, events, expectedVersion)` for optimistic concurrency on state-checked operations. Nevertheless, Session Memory documentation itself requires **one ChatClient call per session at a time**: a later turn can close open tool calls from an earlier turn, making a late result become a second response dropped by the read guard.

A session-aware custom advisor should:
1. Verify owner/tenant before fetching history or acquiring a permit.
2. Serialize turns for the same session rather than locking only individual callbacks.
3. Across multiple replicas, use distributed coordination or valid session claims/versions; in-JVM locks are insufficient.
4. Release locks on success, error, timeout, and stream cancellation.
5. Never store a mutable `currentSessionId` field in a singleton advisor.

Tests for two concurrent requests must check both message order and callback execution counts, not just that `appendEvents` succeeded. Optimistic concurrency governs **writing the log**; it does not guarantee whether an external service committed or not.

### 25. Managing Limit State Properly Per Request and Tenant

`DefaultToolCallingManager` derives call counts from turn history rather than holding a shared mutable counter across requests. If a custom advisor adds extra logic, never store per-user state in a singleton field:

```java
// WRONG: this counter is shared across every conversation.
private int remainingToolCalls = 3;

@Override
protected ChatClientRequest doBeforeCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    remainingToolCalls--;
    return request;
}
```

The right approach:
- Keep **request/turn** budgets in request/chain context or partitioned services.
- Rely on `ToolCallingManager` for executed tool call counts.
- For per-tenant/daily/cluster-wide limits, use a quota service/rate limiter backed by durable or distributed storage.
- Read `ToolContext` from authenticated security context, never from model-generated tool arguments.

The `maxTotalToolCalls(150)` limit is **within a single turn**, not a daily per-user cap or concurrency limit. One tenant can open multiple conversations simultaneously, each with its own turn budget. If external services have shared quotas, add rate limiters/bulkheads and bounded HTTP connection pools.

### 26. Test Matrix: Advisor × History × Limits

| Custom advisor | History mode | Limit policy | Mandatory assertion |
| --- | --- | --- | --- |
| None | Internal ON, no memory | `THROW` | Next model round sees full tool transcript; stops at exact quota |
| Observer `+400` | Internal ON | `THROW` | Observer counts rounds; callbacks are not double-called |
| Outer observer `+100` | Session Memory | `THROW` | Observer runs once/turn; session still records full transcript |
| Custom `ToolCallingAdvisor` | Session Memory, internal OFF | `THROW` | Memory loads full call/results; limits still count current-turn history |
| Custom history hook | Internal ON | `THROW` | No lost assistant call/tool result IDs; count does not reset |
| Custom history hook | Session Memory | `RETURN_ERROR_RESPONSE` | Error result matches ID; over-limit callback does not run |
| Custom `ToolAdvisor` delegate | Session Memory | `THROW` | Single tool loop; callbacks not duplicated |
| Legacy memory outside loop | Internal ON | `THROW` | Repository stores user/final answer; tool loop remains intact |
| Full Session Memory | All-direct batch | Any | `SessionTurnAdvisor` saves tool results even without final model round |
| Full Session Memory | Mid-batch limit | `THROW` | Partial successful responses preserved in metadata/logs |
| Streaming observer | Session Memory | `THROW` | Partial chunks never executed; cancel/error produces no false success |
| Outer retry advisor | Session Memory | `THROW` | Committed side effects not duplicated; idempotency holds |

Run the matrix above using **deterministic stubs** for framework tests and integration tests with a real repository for consistency. There is no need to run every combination E2E against a commercial model; cost is high and reproducibility is poor. Especially test both `call()` and `stream()` for advisors claiming support for both.

### 27. Criteria for Verifying History After a Turn

Do not compare only the final answer. Inspect the message list:

```java
static void assertNoDuplicateToolResults(List<Message> messages) {
    List<String> toolResponseIds = messages.stream()
        .filter(ToolResponseMessage.class::isInstance)
        .map(ToolResponseMessage.class::cast)
        .flatMap(m -> m.getResponses().stream())
        .map(ToolResponseMessage.ToolResponse::id)
        .toList();

    assertThat(new HashSet<>(toolResponseIds))
        .hasSize(toolResponseIds.size());
}

static void assertToolPairsMatch(List<Message> messages) {
    Set<String> requestedIds = messages.stream()
        .filter(AssistantMessage.class::isInstance)
        .map(AssistantMessage.class::cast)
        .flatMap(m -> m.getToolCalls().stream())
        .map(AssistantMessage.ToolCall::id)
        .collect(Collectors.toSet());

    Set<String> answeredIds = messages.stream()
        .filter(ToolResponseMessage.class::isInstance)
        .map(ToolResponseMessage.class::cast)
        .flatMap(m -> m.getResponses().stream())
        .map(ToolResponseMessage.ToolResponse::id)
        .collect(Collectors.toSet());

    assertThat(answeredIds).containsExactlyInAnyOrderElementsOf(requestedIds);
}
```

**Scope of applicability:** these two helpers apply to a **complete transcript of a finished turn**. When awaiting confirmation, mid-stream, mid-limit/error, or when Session Memory's active view intentionally omits orphan calls, messages do not yet form a complete transcript. In those cases, tests must distinguish `PENDING/UNKNOWN` instead of immediately requiring every call to have a success result.

Add assertions on role, name, sequence, and count if a custom adapter could produce two requests with the same ID. Match by ID, never using raw JSON argument strings as an identifier key.

### 28. Observation and Auditing Must Not Leak Content

An advisor used for turn counting and failure diagnostics is often enabled on every request. Never write `ChatClientRequest.prompt()`, `ToolContext`, raw tool arguments, tool response bodies, or full session history to default logs.

What to record:
- `toolName` / event type and outcome.
- `traceId` / request reference.
- Masked or HMAC-hashed conversation/tenant references per policy.
- Model round count, executed tool count, skipped/limit count.
- Duration, normalized error type, limit configuration version.

Distinguish `TOOL_REQUESTED` from `TOOL_EXECUTED`: an observer inside the loop may see the model request a tool whose callback was blocked by limits/authorization/confirmation. Real execution auditing belongs in the callback/business service. Never enable `spring.ai.tools.observations.include-content=true` broadly just to debug tests because arguments/results may contain secrets/PII.

### 29. Common Configuration Errors and Symptoms

| Error | Test symptom | Fix |
| --- | --- | --- |
| Observer implements `ToolAdvisor` without running tools | Model returns tool-call request but callback never runs | Remove marker; use standard `CallAdvisor`/`StreamAdvisor` |
| Two `ToolAdvisor`s | Chain creation error / duplicate loop attempt | Register only one tool loop owner |
| Memory inside loop while custom tool advisor keeps full history | Duplicated messages in prompt, repeated identical tool results | Disable internal history on custom advisor or use proper merge strategy |
| History hook drops assistant tool call | Provider reports tool response without matching request | Keep request/result pairs intact |
| History hook appends full result back onto old prompt | User messages and tool responses duplicated | Replace old list with `conversationHistory()`, do not append |
| Limit counter stored in singleton field | Tenant A consumes tenant B's quota | Manager counts per turn; cross-turn quotas live in separate storage |
| Counting previous turn's results toward current limit | New turn gets blocked prematurely | Preserve the last `UserMessage` boundary |
| Retrying outside tool loop after side effects | Business actions recorded twice | Idempotency keys, clarify retry boundaries |
| Asserting only final text | Misses corrupted history and double-executed callbacks | Assert call IDs, counts, prompts, session events |
| Testing only blocking path | Streaming bypasses guard or loses tool results | Test both `.call()` and `.stream()` |
| Only `SessionMemoryAdvisor` registered | `returnDirect`/limit results not persisted | Use the `SessionAdvisors` pair |
| Two turns running concurrently on the same session | Earlier turn's tool result becomes orphaned | Serialize per-session turns |

### 30. Pre-Acceptance Checklist for Custom Advisors

1. Clearly determine whether the advisor observes, transforms model requests, manages history, or owns the loop.
2. Ensure only **one** `ToolAdvisor` exists in the chain; observers do not use the marker.
3. Verify actual advisor ordering relative to ToolCalling/SessionTurn/SessionMemory.
4. Document who owns history: internal loop or memory advisor; never enable both blindly.
5. Keep `AssistantMessage.ToolCall.id()` and `ToolResponseMessage.ToolResponse.id()` matched.
6. Never append `ToolExecutionResult.conversationHistory()` onto the original prompt a second time.
7. Retain current-turn messages intact so the manager counts limits accurately; never reset with fabricated `UserMessage`s.
8. Test per-tool and total limits, for both `THROW` and `RETURN_ERROR_RESPONSE`.
9. Test partial batches: completed results preserved, over-limit calls do not execute.
10. Test `returnDirect`, confirmation, cancellation, and exit paths without a final model round.
11. With Session Memory 2.1, keep both `SessionTurnAdvisor` and `SessionMemoryAdvisor`.
12. Ensure session IDs verify owner/tenant; serialize concurrent turns on the same session.
13. Never use singleton mutable state for per-request budgets or sessions.
14. When side effects exist, test idempotency and retry boundaries.
15. Keep logs/observations redacted and distinguish model intent from actual execution.
16. Run deterministic tests with stub models, plus contract/integration tests against real dependencies.
17. When upgrading minor versions, re-verify advisor hook signatures, metadata, and defaults in release notes.

### Conclusion

A custom advisor's correctness cannot be verified in isolation from history and execution limits. In Spring AI 2.1, `ToolCallingAdvisor` owns the loop, Memory Advisors can manage transcripts depending on chain position, and `ToolCallingManager` counts recorded tools in the **current turn** to enforce limits. Changing any one of the three layers requires testing the other two: **accurate model rounds, matching call/result IDs, enforced budgets, and zero duplicate side effects**.

For small adjustments, prefer an observer or subclass hooks over rewriting the entire loop. When durable multi-turn history is required, use the full `SessionAdvisors` setup, enforce per-session authorization, and test special exit paths and partial-success error cases.

### References

- [Spring AI 2.1.0 — ToolCallingAdvisor (builder, history, hooks)](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Calling, tool call limits, and memory placement](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Session Memory / ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html)
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/confirmation.html)
- [Spring AI 2.1.0 — ChatClient (auto-register, custom ToolAdvisor)](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.x Javadoc — ToolCallLimitExceededException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallLimitExceededException.html)
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

Examples `OrderTools`, `RoundCounterAdvisor`, and the mock model illustrate a test fixture only; running them in practice requires imports, JUnit/Mockito/AssertJ dependencies, and your project's security service. This article does not replace Content QA or build verification, which are performed in separate check steps.
