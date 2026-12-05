# Testing

## Testing Tool Call IDs, Conversation History, and returnDirect

A tool calling test must do more than verify that the model produces a plausible answer. It must also prove that **the right tool executed, each result correlates to the request that produced it, history is appended in proper protocol order, and the loop stops properly when a tool configures `returnDirect`**.

In the `SPRING_AI_TOOL_CALLING` module, the model emits an `AssistantMessage.ToolCall` containing an ID, tool name, and JSON arguments. The Spring AI application resolves the `ToolCallback`, invokes the `@Tool`/service with `ToolContext`, and creates a `ToolResponseMessage`. In Spring AI **2.1.0**, `ChatClient` automatically uses `ToolCallingAdvisor` to invoke the model again; calling `ChatModel` directly **does not execute tools automatically**. This lets you test each layer cleanly using JUnit 5, AssertJ, Mockito, and stub models with deterministic response sequences.

This lesson focuses on three invariant groups: **correlation IDs**, **conversation history**, and **`returnDirect`**. Alongside the happy path, it covers multi-tool batches, direct/mixed batches, multi-turn memory, streaming partial arguments, errors/limits, and duplicate-execution prevention for side effects.

### 1. First, Distinguish the Different Types of IDs

| ID | Created/issued by | Purpose | Invariant to test |
| --- | --- | --- | --- |
| `toolCallId`, e.g., `call-A` | Model/provider when emitting a tool call | Matches tool request with tool response | `ToolResponse.id() == ToolCall.id()` |
| `toolName` | Application's `ToolDefinition` | Resolves callback | Response name matches executed tool; ID is not the name |
| `conversationId`/`sessionId` | Application/session service | Selects history scope | Never mixes across sessions or tenants |
| `requestId`/`traceId` | Gateway/app/tracing | Observes a single request | Never used in place of a tool call ID |
| `operationId`/idempotency key | Business service | Identifies a side-effecting operation | Retries never create duplicate transactions |

**A tool call ID is not a conversation ID.** Two `lookupOrder` calls in the same batch can share the **same name** while having **different IDs**. A single session can also span multiple turns and many tool calls with distinct IDs. Matching solely by tool name or list index is insufficient to guarantee results are paired properly.

In Spring AI 2.1:

```java
AssistantMessage.ToolCall call =
    new AssistantMessage.ToolCall(
        "call-A", "function", "lookupOrder", "{\"orderId\":\"ORD-2048\"}");

ToolResponseMessage.ToolResponse response =
    new ToolResponseMessage.ToolResponse(
        "call-A", "lookupOrder", "{\"status\":\"SHIPPED\"}");

assertThat(response.id()).isEqualTo(call.id());
assertThat(response.name()).isEqualTo(call.name());
```

`ToolResponseMessage.ToolResponse` is a three-field record: `id`, `name`, and `responseData`. `ToolResponseMessage.getResponses()` returns the text portion of results; when using the new 2.1 message parts, `getResults()` returns `ToolResultPart` entries, which may carry media or error flags in addition to text. Never assert only `getText()` while ignoring IDs.

### 2. Layer-by-Layer Testing Flow

```mermaid
sequenceDiagram
    participant T as JUnit / Stub Model
    participant C as ChatClient / ToolCallingAdvisor
    participant M as ChatModel mock
    participant X as ToolCallingManager
    participant B as @Tool / Business Service
    participant H as History / SessionService

    T->>C: Prompt with tool callbacks
    C->>M: Model call 1
    M-->>C: Assistant tool call id=call-A
    C->>X: executeToolCalls
    X->>B: lookupOrder(args, context)
    B-->>X: SHIPPED
    X-->>C: Tool result id=call-A
    C->>H: Record/retain assistant call + result
    alt Not returnDirect
        C->>M: Model call 2 with updated history
        M-->>C: Final answer
    else All tools returnDirect
        C-->>T: Tool result directly
    end
```

A reliable test suite should span clear layers:

| Level | Unit under test | Not needed at this level |
| --- | --- | --- |
| Unit | Helpers verifying call/result IDs and message order | Real model |
| Component | `ToolCallingManager.executeToolCalls` with fake callbacks | Live HTTP API / LLM |
| Advisor/ChatClient integration | Stub `ChatModel` emitting tool call then final text | Live provider connection |
| Session integration | `SessionAdvisors` + in-memory/JDBC session repository | Real LLM |
| Contract | Real or mock provider/MCP endpoint | Open-ended, hard-to-reproduce dialogue |
| E2E smoke | One real workflow in a test environment | Never used as sole proof for all branches |

**Principle:** test protocol invariants and execution permissions with fixed fixtures. Never rely on prompts like "please call this tool" sent to a live LLM hoping it always chooses correctly.

### 3. Invariants to Verify Before Writing Tests

A tool request may contain multiple tool calls. Execution output must satisfy:

1. Every valid request must pair with a `ToolResponse` carrying the **exact ID** and tool name.
2. Within any batch, two calls sharing a tool name must never be treated as the same call.
3. The `AssistantMessage` carrying tool calls must appear **before** the `ToolResponseMessage` returning their results.
4. Every tool result enters the next model turn inside the **same conversation/session**.
5. `ToolExecutionResult.conversationHistory()` already includes the original messages, assistant tool request, and tool response; never append it back onto the old history again.
6. When `returnDirect=false`, tool results go back to the model to produce the final answer.
7. When `returnDirect=true`, if **every tool in the same response** is direct, the loop stops after execution with **no further model call**.
8. `returnDirect` only governs where the **result** routes; it never skips execution or guarantees rollback.
9. When confirmation pauses or limits trigger, mark `SUCCEEDED` only for callbacks that actually ran.

These invariants are **application-boundary testing requirements**. Not every malformed ID is automatically rejected by the framework: if a model/provider emits duplicate IDs, add validation tests in the adapter/orchestrator you control rather than assuming `DefaultToolCallingManager` catches all such cases.

### 4. Building a Fixture Independent of Any Real LLM

We use two tools: a standard lookup and a direct-return export. They return simple strings so history and invocation counts are easy to inspect.

```java
static final class OrderTools {

    final AtomicInteger readCount = new AtomicInteger();
    final AtomicInteger directCount = new AtomicInteger();

    @Tool(description = "Look up order status")
    public String lookupOrder(
            @ToolParam(description = "Order ID") String orderId) {
        readCount.incrementAndGet();
        return "STATUS:" + orderId + ":SHIPPED";
    }

    @Tool(
        description = "Return report snapshot directly without model interpretation",
        returnDirect = true)
    public String exportSnapshot(
            @ToolParam(description = "Report ID") String reportId) {
        directCount.incrementAndGet();
        return "SNAPSHOT:" + reportId;
    }
}
```

Create model responses with **fixed** IDs and tool calls:

```java
static ChatResponse modelRequests(AssistantMessage.ToolCall... calls) {
    AssistantMessage assistant = AssistantMessage.builder()
        .content("")
        .toolCalls(List.of(calls))
        .build();

    return new ChatResponse(List.of(new Generation(assistant)));
}

static AssistantMessage.ToolCall call(
        String id, String name, String jsonArguments) {
    return new AssistantMessage.ToolCall(
        id, "function", name, jsonArguments);
}

static ChatResponse modelAnswers(String text) {
    return new ChatResponse(List.of(
        new Generation(AssistantMessage.builder().content(text).build())));
}
```

These helpers are declared `static` inside the test class, using Spring AI 2.1's `AssistantMessage.ToolCall` and `Generation` APIs. Never generate random IDs so tests remain deterministic. When testing provider wire formats, add separate sanitized fixtures derived from real responses with sensitive fields stripped.

### 5. Unit Testing a Tool Call ID with `ToolCallingManager`

The low-level path lets you test the manager without an advisor or real model:

```java
@Test
void toolResponseKeepsOriginalCallId() {
    OrderTools tools = new OrderTools();

    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(tools))
        .build();

    Prompt prompt = new Prompt(
        List.of(new UserMessage("Look up ORD-2048")), options);

    ChatResponse modelResponse = modelRequests(
        call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}"));

    ToolCallingManager manager = ToolCallingManager.builder().build();
    ToolExecutionResult result =
        manager.executeToolCalls(prompt, modelResponse);

    List<Message> history = result.conversationHistory();
    assertThat(history).hasSize(3);
    assertThat(history.get(0)).isInstanceOf(UserMessage.class);
    assertThat(history.get(1)).isInstanceOf(AssistantMessage.class);
    assertThat(history.get(2)).isInstanceOf(ToolResponseMessage.class);

    AssistantMessage request = (AssistantMessage) history.get(1);
    ToolResponseMessage reply = (ToolResponseMessage) history.get(2);

    assertThat(request.getToolCalls()).hasSize(1);
    assertThat(request.getToolCalls().get(0).id()).isEqualTo("call-A");

    assertThat(reply.getResponses()).hasSize(1);
    assertThat(reply.getResponses().get(0).id()).isEqualTo("call-A");
    assertThat(reply.getResponses().get(0).name()).isEqualTo("lookupOrder");
    assertThat(reply.getResponses().get(0).responseData())
        .contains("ORD-2048", "SHIPPED");

    assertThat(result.returnDirect()).isFalse();
    assertThat(tools.readCount.get()).isEqualTo(1);
}
```

This tests `ToolCallingManager` directly, not `ChatClient`. It verifies the ID, history structure, and single callback execution. With the default result converter, the string may be serialized as a JSON string; assert on the relevant content rather than brittle surrounding quotes.

To test `ToolContext` at the same time, pass scoped data via `ToolCallingChatOptions.builder().toolContext(Map.of(...))`, accept `ToolContext` in the `@Tool` method, and assert the service was invoked with the authenticated tenant/user.

### 6. Two Calls with the Same Name Must Retain Two Distinct IDs

A single response may invoke the same tool twice for two different orders:

```java
@Test
void sameToolCalledTwiceKeepsTwoDifferentResponseIds() {
    OrderTools tools = new OrderTools();
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(tools))
        .build();

    Prompt prompt = new Prompt(
        List.of(new UserMessage("Compare two orders")), options);

    ChatResponse batch = modelRequests(
        call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}"),
        call("call-B", "lookupOrder", "{\"orderId\":\"ORD-2049\"}"));

    ToolExecutionResult result =
        ToolCallingManager.builder().build().executeToolCalls(prompt, batch);

    ToolResponseMessage toolMessage =
        (ToolResponseMessage) result.conversationHistory().get(2);

    assertThat(toolMessage.getResponses())
        .extracting(ToolResponseMessage.ToolResponse::id)
        .containsExactlyInAnyOrder("call-A", "call-B");

    assertThat(toolMessage.getResponses())
        .extracting(ToolResponseMessage.ToolResponse::name)
        .containsOnly("lookupOrder");

    assertThat(tools.readCount.get()).isEqualTo(2);
}
```

The focus is not the tool name, but **each request's ID**. `getResponses()` may contain multiple responses inside a single `ToolResponseMessage`; never assume one call always maps to a separate Java message.

When building a custom parallel manager or connecting to an MCP server, responses may arrive out of start order. Assert the ID set rather than relying on indices 0–1 if the protocol/adapter does not guarantee ordering. If you need to replay responses in the order requested by the model, sort explicitly by the original tool call positions without altering IDs.

### 7. Verifying Call/Result Integrity with a Standalone Helper

Not every malformed response throws an exception immediately upon reading, especially when writing custom adapters, custom managers, or replaying history from a database. A protocol verification helper should cross-check ID sets, ID uniqueness, and tool names:

```java
static void assertCoveredExactly(
        AssistantMessage requested,
        ToolResponseMessage answered) {

    List<AssistantMessage.ToolCall> calls = requested.getToolCalls();
    List<ToolResponseMessage.ToolResponse> replies =
        answered.getResponses();

    List<String> callIds = calls.stream()
        .map(AssistantMessage.ToolCall::id)
        .toList();

    List<String> responseIds = replies.stream()
        .map(ToolResponseMessage.ToolResponse::id)
        .toList();

    assertThat(new HashSet<>(callIds)).hasSize(callIds.size());
    assertThat(new HashSet<>(responseIds)).hasSize(responseIds.size());
    assertThat(responseIds)
        .containsExactlyInAnyOrderElementsOf(callIds);

    Map<String, String> nameById = calls.stream().collect(
        Collectors.toMap(
            AssistantMessage.ToolCall::id,
            AssistantMessage.ToolCall::name));

    for (ToolResponseMessage.ToolResponse reply : replies) {
        assertThat(reply.name()).isEqualTo(nameById.get(reply.id()));
    }
}
```

Use it inside a unit test:

```java
AssistantMessage request =
    (AssistantMessage) result.conversationHistory().get(1);
ToolResponseMessage response =
    (ToolResponseMessage) result.conversationHistory().get(2);

assertCoveredExactly(request, response);
```

Additional negative tests to include separately:

| Error fixture | Expected assertion at validator/adapter layer |
| --- | --- |
| Tool request has two calls with the same `id` | Rejected before execution or flagged as a protocol error |
| Tool result uses a nonexistent ID | Rejected; never attached to the session |
| Matching ID but mismatched name | Flagged as inconsistent |
| Missing result for one call | Transcript never persisted as complete history |
| Two results sharing the same ID | Rejected or flagged for duplicate-attempt investigation |
| Result carries a call ID from another session | Blocked from writing/loading across session boundaries |

Do not assume Spring AI throws an exception by default for every negative fixture: some checks belong to provider protocols or Session Memory read guards, while others must be enforced by **custom application integration**.

### 8. Testing the Ordering of `conversationHistory()`

A normal history after a tool call looks like:

```text
0 UserMessage: "Look up ORD-2048"
1 AssistantMessage: toolCalls=[{id=call-A,name=lookupOrder,args=...}]
2 ToolResponseMessage: responses=[{id=call-A,name=lookupOrder,data=...}]
```

After the model receives the result and generates a final answer, the complete transcript appends:

```text
3 AssistantMessage: "Order has shipped."
```

**Ordering invariants:**
- The original `UserMessage` is never dropped during tool execution.
- The `AssistantMessage` containing tool calls appears before `ToolResponseMessage`.
- When the model is re-invoked, the prompt contains both intermediate messages.
- The final assistant answer is a **new** message, not a tool response whose role was rewritten to assistant.
- If the model requests another tool next, the new call/result pair is appended **after** the previous pair.

When working with `ToolExecutionResult.conversationHistory()` returned by the manager, never append it back onto the original message list:

```java
// Wrong: result.conversationHistory() already includes prompt's history.
List<Message> next = new ArrayList<>(prompt.getInstructions());
next.addAll(result.conversationHistory()); // Duplicates UserMessage and earlier turns.

// Right:
Prompt nextPrompt =
    new Prompt(result.conversationHistory(), prompt.getOptions());
```

In unit tests, catch duplicate-append bugs by counting `UserMessage` entries for the current turn, `AssistantMessage` entries with the same call ID, and `ToolResponse` entries with the same ID in the next prompt.

### 9. Manual Loop: Use the Returned History, Do Not Fabricate Responses

Spring AI 2.1 still supports callers managing `ChatModel` directly:

```java
ToolCallingManager manager = ToolCallingManager.builder().build();

ToolCallback[] callbacks = ToolCallbacks.from(new OrderTools());
ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Look up ORD-2048")),
    options);

ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult executed =
        manager.executeToolCalls(prompt, response);

    if (executed.returnDirect()) {
        // Tool already executed; do not call the model again.
        return executed.conversationHistory().stream()
            .filter(ToolResponseMessage.class::isInstance)
            .map(ToolResponseMessage.class::cast)
            .flatMap(m -> m.getResponses().stream())
            .map(ToolResponseMessage.ToolResponse::responseData)
            .collect(Collectors.joining("\n"));
    }

    prompt = new Prompt(executed.conversationHistory(), options);
    response = chatModel.call(prompt);
}

return response.getResult().getOutput().getText();
```

This illustrative snippet returns a plain string on both branches. For direct results involving multiple tools or media/multipart payloads, normalize the workflow's return type—such as a `ToolTurnOutcome` holding `kind`, `messages`, and `displayText`—instead of just joining `responseData` as text. Regardless of return type, **never invoke the model again** after taking the direct branch.

If you use `ChatClient` and want to invoke the manager manually, disable `ToolCallingAdvisor` across **all iterations** via `AdvisorParams.toolCallingAdvisorAutoRegister(false)`. Otherwise, an automatic loop may execute ahead of your manual loop. When you only want to observe each model turn without re-implementing the loop, use an observer advisor inside the loop.

### 10. `returnDirect=false`: Tool Response Must Go Back to the Model

Tools leave `returnDirect` disabled by default. After manager execution, verify `result.returnDirect() == false`; the application must continue to the next model round when in manual mode.

```java
@Test
void ordinaryToolMustContinueToAnotherModelRound() {
    OrderTools tools = new OrderTools();

    ChatModel model = mock(ChatModel.class);
    when(model.call(any(Prompt.class))).thenReturn(
        modelRequests(
            call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}")),
        modelAnswers("Order has been shipped."));

    ChatClient client = ChatClient.builder(model).build();
    String answer = client.prompt()
        .user("Check ORD-2048")
        .tools(tools)
        .call()
        .content();

    assertThat(answer).contains("Order has been shipped");
    assertThat(tools.readCount.get()).isEqualTo(1);
    verify(model, times(2)).call(any(Prompt.class));
}
```

By stubbing two model responses, the test proves the loop ran twice: once asking the model to select a tool, and once sending the tool result back for interpretation. If callback execution succeeds but the final answer has flawed phrasing, separate model failures from service failures; never retry a side effect just to rephrase an answer.

### 11. `returnDirect=true`: Testing Loop Termination with a Single Tool

With `@Tool(returnDirect = true)`, the tool still executes fully; the only difference is that the model **does not receive** the result for further interpretation.

```java
@Test
void directToolStopsAfterOneModelRound() {
    OrderTools tools = new OrderTools();

    ChatModel model = mock(ChatModel.class);
    when(model.call(any(Prompt.class))).thenReturn(
        modelRequests(
            call("call-D", "exportSnapshot", "{\"reportId\":\"R-42\"}")));

    ChatClient client = ChatClient.builder(model).build();
    String directAnswer = client.prompt()
        .user("Export report R-42")
        .tools(tools)
        .call()
        .content();

    assertThat(directAnswer).contains("SNAPSHOT:R-42");
    assertThat(tools.directCount.get()).isEqualTo(1);
    assertThat(tools.readCount.get()).isZero();
    verify(model, times(1)).call(any(Prompt.class));
}
```

Asserting `verify(model, times(1))` is more important than comparing text alone. If the loop calls the model a second time, `returnDirect` was not respected.

For callbacks returning objects, `ToolCallResultConverter` typically uses Jackson to produce a string. Assert on semantic content or parse the JSON into a DTO rather than coupling tests to whitespace, JSON field ordering, or insignificant quoting.

### 12. Mixed Batch: One Direct Tool, One Ordinary Tool

Spring AI rule: **within the same response, `returnDirect` takes effect only if every tool call carries that flag**. A single ordinary tool causes the entire batch to go back to the model.

```java
@Test
void mixedBatchContinuesToModel() {
    OrderTools tools = new OrderTools();
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(tools))
        .build();

    Prompt prompt = new Prompt(
        List.of(new UserMessage("Read order and export snapshot")),
        options);

    ChatResponse batch = modelRequests(
        call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}"),
        call("call-D", "exportSnapshot", "{\"reportId\":\"R-42\"}"));

    ToolExecutionResult result =
        ToolCallingManager.builder().build()
            .executeToolCalls(prompt, batch);

    assertThat(result.returnDirect()).isFalse();
    assertThat(tools.readCount.get()).isEqualTo(1);
    assertThat(tools.directCount.get()).isEqualTo(1);

    ToolResponseMessage message = (ToolResponseMessage)
        result.conversationHistory().get(2);

    assertThat(message.getResponses())
        .extracting(ToolResponseMessage.ToolResponse::id)
        .containsExactlyInAnyOrder("call-A", "call-D");
}
```

This test must **not** expect `exportSnapshot` to return directly to the caller while `lookupOrder` goes to the model. In a mixed direct/non-direct batch, `result.returnDirect()` is false and the manager places both tool results in history for the next model turn.

If an application needs to route individual tool calls under different policies, design a custom orchestration layer with an explicit ID correlation contract rather than inferring parallel result streams from per-callback booleans.

### 13. All-Direct Batch: Every Tool Is Direct

To verify the "all" rule, use two tools marked direct while keeping distinct IDs for each call:

```java
static final class DirectTools {
    final AtomicInteger calls = new AtomicInteger();

    @Tool(description = "Return summary directly", returnDirect = true)
    public String quickSummary(String id) {
        calls.incrementAndGet();
        return "SUMMARY:" + id;
    }

    @Tool(description = "Return confirmation code directly", returnDirect = true)
    public String confirmationCode(String id) {
        calls.incrementAndGet();
        return "CONFIRM:" + id;
    }
}

@Test
void allDirectBatchReturnsWithoutAnotherModelCall() {
    DirectTools tools = new DirectTools();

    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(tools))
        .build();

    Prompt prompt = new Prompt(
        List.of(new UserMessage("Fetch both results")),
        options);

    ChatResponse response = modelRequests(
        call("call-D1", "quickSummary", "{\"id\":\"A\"}"),
        call("call-D2", "confirmationCode", "{\"id\":\"B\"}"));

    ToolExecutionResult result =
        ToolCallingManager.builder().build()
            .executeToolCalls(prompt, response);

    assertThat(result.returnDirect()).isTrue();
    assertThat(tools.calls.get()).isEqualTo(2);

    ToolResponseMessage toolReplies = (ToolResponseMessage)
        result.conversationHistory().get(2);

    assertThat(toolReplies.getResponses())
        .extracting(ToolResponseMessage.ToolResponse::id)
        .containsExactlyInAnyOrder("call-D1", "call-D2");
}
```

The manager unit test verifies the flag and IDs. A complementary `ChatClient` test must assert `verify(model, times(1)).call(...)` to prove the advisor makes no follow-up model call. When multiple tools are direct, the `ChatResponse` returned to the caller may contain multiple `Generation` entries (one per tool response); do not read only the first `.content()` assuming it represents the entire batch output.

### 14. Testing Metadata of Direct Results

`ToolCallingAdvisor` converts `ToolExecutionResult` into `Generation` entries for the caller. Spring AI provides:

- `ToolExecutionResult.buildGenerations(result)` to construct generations from tool results.
- Metadata keys such as `ToolExecutionResult.METADATA_TOOL_ID` and `METADATA_TOOL_NAME` to link each generation back to its tool call.
- `ToolExecutionResult.FINISH_REASON` to distinguish termination due to tool output from normal replies, depending on the release's metadata structure.

Example test without a real LLM:

```java
List<Generation> generations =
    ToolExecutionResult.buildGenerations(result);

assertThat(generations).hasSize(2);
assertThat(generations)
    .extracting(g -> g.getOutput().getText())
    .anySatisfy(text -> assertThat(text).contains("SUMMARY:A"))
    .anySatisfy(text -> assertThat(text).contains("CONFIRM:B"));
```

This snippet uses `result` from the all-direct batch test. If asserting metadata IDs, inspect `Generation.getMetadata()` and compare against `METADATA_TOOL_ID` per your version's Javadoc rather than hardcoding literal key strings that may differ. When results carry media/multipart content in API 2.1, `getText()` does not capture the full payload; inspect the corresponding `MessagePart` entries.

### 15. Capturing the Second Model Round Prompt

Model call count is necessary, but even more important is verifying that **the prompt after tool execution contains ID-matched call/result pairs**. Use `ArgumentCaptor<Prompt>`:

```java
@Test
void nextModelRoundReceivesMatchingToolResponse() {
    OrderTools tools = new OrderTools();
    ChatModel model = mock(ChatModel.class);

    when(model.call(any(Prompt.class))).thenReturn(
        modelRequests(
            call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}")),
        modelAnswers("Result has been verified."));

    ChatClient client = ChatClient.builder(model).build();
    client.prompt().user("Check ORD-2048")
        .tools(tools).call().content();

    ArgumentCaptor<Prompt> captor = ArgumentCaptor.forClass(Prompt.class);
    verify(model, times(2)).call(captor.capture());

    List<Message> messages =
        captor.getAllValues().get(1).getInstructions();

    AssistantMessage request = messages.stream()
        .filter(AssistantMessage.class::isInstance)
        .map(AssistantMessage.class::cast)
        .filter(m -> !m.getToolCalls().isEmpty())
        .findFirst().orElseThrow();

    ToolResponseMessage result = messages.stream()
        .filter(ToolResponseMessage.class::isInstance)
        .map(ToolResponseMessage.class::cast)
        .findFirst().orElseThrow();

    assertCoveredExactly(request, result);
}
```

With a memory advisor, history may be loaded/merged according to policy, so avoid overly brittle assertions on every metadata field or system message position. Still, verify the inspected request does not repeat the same tool response twice or drop the current turn's user message.

### 16. Session Memory Must Persist Tool Results on `returnDirect`

Spring AI 2.1 uses `SessionAdvisors`, comprising:
- `SessionMemoryAdvisor` **inside** the loop, recording individual model rounds.
- `SessionTurnAdvisor` **outside** the loop, persisting tool results when the loop exits early (such as `returnDirect`), and performing policy-based compaction.

Use an in-memory repository for integration tests:

```java
@Test
void sessionStoresDirectToolResultWithoutFinalModelRound() {
    SessionService sessions = DefaultSessionService.builder()
        .sessionRepository(InMemorySessionRepository.builder().build())
        .build();

    OrderTools tools = new OrderTools();
    ChatModel model = mock(ChatModel.class);

    when(model.call(any(Prompt.class))).thenReturn(
        modelRequests(
            call("call-D", "exportSnapshot", "{\"reportId\":\"R-42\"}")));

    ChatClient client = ChatClient.builder(model)
        .defaultAdvisors(SessionAdvisors.builder(sessions).build())
        .build();

    String sessionId = "s-test-direct-01";
    client.prompt().user("Export snapshot R-42")
        .tools(tools)
        .advisors(SessionAdvisors.session(sessionId))
        .call().content();

    List<Message> stored = sessions.getMessages(sessionId);

    List<AssistantMessage> requests = stored.stream()
        .filter(AssistantMessage.class::isInstance)
        .map(AssistantMessage.class::cast)
        .filter(m -> !m.getToolCalls().isEmpty())
        .toList();

    List<ToolResponseMessage> replies = stored.stream()
        .filter(ToolResponseMessage.class::isInstance)
        .map(ToolResponseMessage.class::cast)
        .toList();

    assertThat(requests).hasSize(1);
    assertThat(replies).hasSize(1);
    assertCoveredExactly(requests.get(0), replies.get(0));

    assertThat(tools.directCount.get()).isEqualTo(1);
    verify(model, times(1)).call(any(Prompt.class));
}
```

`getMessages(sessionId)` returns the **full event log**; `getActiveMessages(sessionId)` returns the active view used for prompts. Under compaction or filtering, the two lists can differ. Never conclude "the tool result was not saved" merely because an event was trimmed from the active view.

### 17. Testing Incomplete Advisor Configuration and Legacy Memory Differences

| Configuration | Saves model rounds | Saves direct tool result | Notes |
| --- | --- | --- | --- |
| `SessionMemoryAdvisor` only | Yes | **Insufficient** | Misses final direct turn closure and compaction |
| `SessionTurnAdvisor` only | No | Insufficient | Does not persist intermediate model round history |
| Both via `SessionAdvisors` | Yes | Yes | Recommended approach in Spring AI 2.1 |
| Legacy `MessageChatMemoryAdvisor` outside loop (order +200) | User/final answer | Lacks full tool transcript | Repository-dependent, deprecated |

A negative test can wire `SessionMemoryAdvisor` alone, run a direct call, and demonstrate the missing result. Then test the paired `SessionAdvisors` configuration to confirm both the tool request and result are recorded. This verifies **persistence**, which is distinct from `ChatClient.content()` returning the expected string.

Legacy `ChatMemory` in Spring AI 2.0/2.1 does not necessarily persist `ToolResponseMessage`. Legacy JDBC `ChatMemory` repositories are unsuitable when full tool history is required. In 2.1, use Session Memory / JDBC Session Repository for full transcripts and turn-boundary windowing.

### 18. Same Session Retains History, Different Sessions Never Mix

Multi-turn tests should verify:
1. Session A: model requests `call-A`, app executes the tool, model returns final answer.
2. Next turn on A: prompt contains `call-A`'s result with exact ID/name.
3. Session B: same model/client but different session ID; prompt never contains `call-A`.
4. User B attempts to resume session A: application boundary denies access before calling model or tool.

Repository verification example:

```java
String sessionA = "session-tenantA-user1";
String sessionB = "session-tenantB-user2";

// client has full SessionAdvisors attached; each request passes its own ID.
client.prompt().user("Look up A")
    .advisors(SessionAdvisors.session(sessionA))
    .tools(tools).call();

client.prompt().user("Look up B")
    .advisors(SessionAdvisors.session(sessionB))
    .tools(tools).call();

assertThat(sessions.getMessages(sessionB))
    .noneMatch(m -> m instanceof ToolResponseMessage reply
        && reply.getResponses().stream()
            .anyMatch(r -> "call-A".equals(r.id())));
```

An ID is a history lookup key, **not proof of authorization**. Tenant tests must establish identity from the security context and go through an authorized service/controller; `SessionAdvisors.session(sessionId)` does not verify ownership on its own and may create a new session if the ID does not yet exist. Never pass a raw client-supplied ID straight into the advisor in a multi-tenant application.

### 19. Streaming: Partial Arguments Are Not Yet a Tool Call

Spring AI 2.1 can receive `ToolCallPart` arguments chunk by chunk. A fragment like `{"order` is not valid JSON yet. `AssistantMessage.getToolCalls()` and `ChatResponse.hasToolCalls()` skip partial parts, so `ToolCallingManager` must not run on incomplete data.

Separate two test categories:

- **Progress/UI:** partial `ToolCallPart` items are displayed or buffered for preview while callbacks have not run; never write partials as `ToolResponseMessage`.
- **Complete tool call:** once the complete chunk arrives, the manager invokes the callback once, produces a result with the same ID, and the model continues.

Basic streaming test with a deterministic stub model:

```java
@Test
void streamingLoopRunsToolOnceAndProducesFinalAnswer() {
    OrderTools tools = new OrderTools();
    ChatModel model = mock(ChatModel.class);

    when(model.stream(any(Prompt.class))).thenReturn(
        Flux.just(modelRequests(
            call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}"))),
        Flux.just(modelAnswers("Order has shipped.")));

    ChatClient client = ChatClient.builder(model).build();

    StepVerifier.create(
            client.prompt()
                .user("Look up ORD-2048")
                .tools(tools)
                .stream()
                .content()
                .collectList())
        .assertNext(chunks -> assertThat(String.join("", chunks))
            .contains("Order has shipped"))
        .verifyComplete();

    verify(model, times(2)).stream(any(Prompt.class));
    assertThat(tools.readCount.get()).isEqualTo(1);
}
```

This test emits a **complete tool call in one chunk**; it does not test partial provider deltas. To test real partials, construct `ToolCallPart` instances marked with `StreamingParts.isPartial(part)` per the 2.1 API, assert `hasToolCalls() == false` on those chunks, and allow execution only after the complete call. Never assume every provider emits the exact same chunk shape.

In user-controlled streaming loops, use `ChatClientMessageAggregator.aggregateChatClientResponse(...)` to aggregate **one model iteration**, and only then invoke `executeToolCalls`. Never invoke the manager inside `doOnNext` on every delta.

### 20. Mid-Batch Call Limits Must Preserve Results Executed Before the Limit

Call limits and `returnDirect` are independent mechanisms. When the manager enforces a call limit, the first tool in a batch may have already finished before the second tool is blocked.

Example setting total limit to 1:

```java
@Test
void limitExceptionKeepsAlreadyExecutedToolResponse() {
    OrderTools tools = new OrderTools();
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(tools))
        .build();

    Prompt prompt = new Prompt(
        List.of(new UserMessage("Check both orders")), options);

    ChatResponse batch = modelRequests(
        call("call-A", "lookupOrder", "{\"orderId\":\"ORD-2048\"}"),
        call("call-B", "lookupOrder", "{\"orderId\":\"ORD-2049\"}"));

    ToolCallingManager manager = ToolCallingManager.builder()
        .maxTotalToolCalls(1)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

    assertThatThrownBy(() -> manager.executeToolCalls(prompt, batch))
        .isInstanceOfSatisfying(
            ToolCallLimitExceededException.class, ex -> {
                List<Message> partial =
                    ex.getPartialToolExecutionResult()
                        .conversationHistory();

                List<String> responseIds = partial.stream()
                    .filter(ToolResponseMessage.class::isInstance)
                    .map(ToolResponseMessage.class::cast)
                    .flatMap(m -> m.getResponses().stream())
                    .map(ToolResponseMessage.ToolResponse::id)
                    .toList();

                assertThat(responseIds).contains("call-A");
            });

    assertThat(tools.readCount.get()).isEqualTo(1);
}
```

`ToolCallLimitExceededException` carries the partial results and a synthesized error for the over-limit call. `ToolCallingAdvisor` converts a limit breach into a single `Generation` with finish reason `ToolCallLimitExceededException.FINISH_REASON`; previously succeeded results are attached under metadata `METADATA_PARTIAL_TOOL_RESPONSES`. Never read a single text line and conclude the entire batch failed or rolled back.

With `ToolCallLimitBehavior.RETURN_ERROR_RESPONSE`, the manager can emit a tool error response for the skipped call and continue the loop. Tests should distinguish `SUCCEEDED`, `SKIPPED_LIMIT`, and `NOT_STARTED`; never use `returnDirect` as the sole signal of business state.

### 21. Confirmation: Emit No Results Before Approval

When a tool requires human confirmation, `ToolCallingManager` can raise `ToolCallConfirmationRequiredException`; `ToolCallingAdvisor` halts the loop **before running any tool call in that reply**.

The test suite should assert:

1. The model emitted valid tool call IDs.
2. Response metadata contains `ToolCallDecisions.AWAITING_DECISION_METADATA_KEY` and the list of pending call IDs/keys.
3. No callbacks have executed; `verifyNoInteractions(service)` or counter equals 0.
4. When the caller approves, the application resumes the **exact call/result ID pair** rather than fabricating a new call and invoking the service unchecked.
5. When the caller denies, an appropriate denial result is recorded with zero side effects.
6. Another session/tenant cannot approve a pending call from this session.

If a user abandons a paused prompt and sends a new request, Session Turn Advisor may close open calls with `"No result was recorded for this tool call."` That is a **log fact**, not proof the remote tool never ran. Never re-run a side effect merely upon seeing that message.

### 22. Testing Idempotency Differs from Testing Tool Call IDs

A tool-call ID exists primarily for **message correlation**. When the model retries or issues a new request for the same action, the provider may generate a fresh ID. Relying on tool-call IDs alone as idempotency keys is therefore insufficient.

Example transaction-creating business tool:

```java
@Tool(description = "Create an invoice with a server-supplied idempotency key")
public Receipt createInvoice(
        @ToolParam(description = "Customer ID") String customerId,
        ToolContext toolContext) {

    String tenant = requireTrustedContext(toolContext, "tenantId");
    String operationId = requireTrustedContext(
        toolContext, "operationId");

    return invoiceService.createOnce(tenant, customerId, operationId);
}
```

`operationId` must be server-issued and durably persisted; never trust keys invented by the model. A critical test:

```java
@Test
void repeatedSemanticOperationWithNewCallIdIsNotDuplicated() {
    String operationId = "op-test-42";

    Receipt first = invoiceService.createOnce(
        "tenant-a", "customer-7", operationId);
    Receipt second = invoiceService.createOnce(
        "tenant-a", "customer-7", operationId);

    assertThat(second.invoiceId()).isEqualTo(first.invoiceId());
    verify(invoiceRepository, times(1)).insertInvoice(any());
}
```

This is a **business-service** test template. For real side effects, test transactions, unique constraints, or an operation ledger. If a timeout happens after commit but before the tool response arrives, the execution state may be `UNKNOWN`; look it up via `operationId` rather than assuming retrying another tool call is safe.

### 23. Testing History Against Tenant Leakage and Concurrent Turns

A `ChatClient` shared across requests must never store history in singleton fields. With Session Memory:

- Sessions A and B must have distinct IDs and never contain each other's `ToolResponse.id()` values.
- Tenant B knowing Session A's ID must still be rejected at the API boundary (IDOR/BOLA).
- Two turns on the **same session** must never run concurrently without a queue, lock, or version check.
- With `SessionService.appendEvents(sessionId, events, expectedVersion)`, version-conflict tests must ensure committed messages are never lost.
- For MCP/REST tools, callbacks must use the current request's `ToolContext`, never carrying over tenant/user state from an earlier request.

Race condition worth testing:

```text
Session A: iteration 1 emits tool call id=call-X
Request B on same session: starts before call-X receives a result
Session A: tool result call-X arrives late
```

If an application allows two turns to interleave, Session Turn Advisor may mark `call-X` as unresolved when Request B starts; A's actual result could then become a duplicate answer for the same call. This is why you should **serialize per-session turns** rather than relying solely on end-of-turn ID checks.

### 24. CI Test Matrix

| Category | Input | Essential assertion |
| --- | --- | --- |
| Single normal tool | `call-A`, `returnDirect=false` | One callback, matching ID, two model rounds |
| Single direct tool | `call-D`, `returnDirect=true` | One callback, one model round, caller gets tool result |
| Same tool twice | `call-A`/`call-B` both `lookupOrder` | Two distinct response IDs, callback runs twice |
| Mixed batch | One direct, one normal | `result.returnDirect() == false`, continues to model |
| All-direct batch | Two direct tools | `result.returnDirect() == true`, no follow-up model call |
| Manual history | Manager result present | No duplicated user/assistant/tool messages |
| Second model prompt | Turn after execution | Complete assistant call/result pair with matching ID |
| Session Memory | Direct tool, no final model call | `SessionTurnAdvisor` still saves tool result |
| Incomplete memory config | `SessionMemoryAdvisor` alone | Catches missing direct result |
| Multi-turn | Session A turn 1 → turn 2 | Prior history loaded cleanly |
| Cross-tenant | User B accesses Session A | Rejected before model/tool |
| Streaming | Partial deltas then complete | Partials do not execute; runs once |
| Confirmation | Tool requiring approval | Does not run before decision; consistent IDs |
| Tool limit | Batch with call exceeding quota | Preserves succeeded responses and limit error |
| Timeout/side effect | Remote commit then timeout | `UNKNOWN`, retry governed by idempotency |
| Concurrent turns | Two turns on same session | Serialized or fails/retries on version conflict |
| Adapter protocol | Missing/duplicate ID or wrong name | Validation blocks persisting corrupt history |

Failing tests should assert **callback invocation counts**, **model invocation counts**, **call IDs**, **message roles/order**, **session ID**, and **business state**, rather than asserting only text answers.

### 25. Checklist Before Accepting a Tool Calling Test Suite

1. Mock/stub models with deterministic replies instead of relying on live LLM tool selection.
2. Build helpers creating `AssistantMessage.ToolCall` with fixed IDs and explicit tool names.
3. Verify `call.id()`/`response.id()` pairs and `name()`, including multiple calls sharing the same tool name.
4. Verify `conversationHistory()` holds the original prompt, assistant tool request, and tool response in order.
5. Never append returned history back onto old history; avoid duplicates.
6. Distinguish `returnDirect=false` from `true` via model call counts, not text alone.
7. Test both all-direct batches and mixed direct/non-direct batches.
8. For direct results, verify multiple generations/metadata or corresponding batch outputs.
9. With Session Memory, assert both the full event log and active view as appropriate.
10. Verify `SessionTurnAdvisor` saves direct tool results even without a final model round.
11. Ensure partial streaming arguments never trigger execution.
12. Preserve completed results when confirmation, limits, or timeouts stop the loop.
13. Verify tenant/session scoping, `ToolContext`, permissions, and idempotency for side-effecting tools.
14. Test concurrent contention on a single session to prevent interleaving and orphaned results.
15. Stratify unit/component/integration/E2E tests; never rely on E2E alone to prove contracts.

### Conclusion

Strong tool calling tests verify **the right tool, the right ID, the right history, and the right exit path**. In Spring AI 2.1, `ToolCallingManager` makes IDs and `ToolExecutionResult` straightforward to test at the component level; `ChatClient`/`ToolCallingAdvisor` proves the model loop continues or halts per `returnDirect`; and `SessionAdvisors` validates multi-turn history even when direct tools return straight to the caller. As you add MCP, streaming, multi-tenancy, and side effects, extend tests to cover timeouts, access control, idempotency, and request/result pair integrity.

### References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — ChatModel Tool Calling, manual loop](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1 API — AssistantMessage.ToolCall](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html)
- [Spring AI 2.1 API — ToolResponseMessage.ToolResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.ToolResponse.html)
- [Spring AI 2.1 API — ToolExecutionResult](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html)
- [Spring AI 2.1 API — ToolCallLimitExceededException](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallLimitExceededException.html)

These snippets use JUnit 5/AssertJ/Mockito along with application-defined fixtures. Depending on your exact Spring AI dependencies, verify imports, mock model/provider setup, and tool-result metadata. This lesson provides testing criteria and examples and does not replace running tests in your project build.
