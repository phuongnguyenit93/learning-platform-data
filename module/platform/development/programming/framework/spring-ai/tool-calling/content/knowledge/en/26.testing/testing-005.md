# Testing Multi-Round Chains and Multiple Tool Calls in the Same Response

A `ChatClient.call()` invocation looks simple from the outside: the user asks, and the assistant answers. Internally, however, Spring AI may call the model multiple times. In each response, the model can propose **multiple tool calls within the same protocol turn**, and the application executes all of them and sends each result back to the model. If you only test the final answer, critical bugs can slip through: a tool invoked twice, a result matched to the wrong ID, a missing response in the history, or a subsequent round failing to receive data from an earlier round.

This lesson demonstrates deterministic testing for the `SPRING_AI_TOOL_CALLING` module using JUnit 5, Mockito, and Spring AI 2.1.0 APIs: `@Tool`, `ToolCallback`, `ToolCallingChatOptions`, `ToolCallingManager`, `ToolExecutionResult`, `ChatModel`, and `ChatClient`. The focus is on **multi-round model–tool loops** and **multiple tool calls inside a single `AssistantMessage`**. The examples require no API key or live model connection; every model round is scripted to verify exact behavior.

## Testing Goals and Boundaries

In Spring AI 2.1.0, `ChatModel.call(prompt)` returns a **raw** model response and does not run callbacks automatically. `ChatClient` uses `ToolCallingAdvisor` to manage the loop; `ToolCallingManager` resolves callbacks, executes them, and builds `ToolExecutionResult`. Therefore, test at least three layers:

| Layer | What to prove | How to test |
|---|---|---|
| Tool/service | Arguments are parsed, validated, authorized, and processed properly | Unit tests for methods, callbacks, and services |
| Tool execution | A response with N tool calls produces N tool results with matching IDs/names | Real `ToolCallingManager` with fake/simple callbacks |
| Full conversation loop | Model is re-invoked with complete history across rounds and terminates properly | Fake/mock `ChatModel` returning scripted responses; inspect each turn's prompt |

Do not use a single test to evaluate both a live model's language understanding and your Java execution logic. Against a live provider, the model may vary phrasing, ordering, or tool call counts, making tests flaky. Live provider integration tests are a complementary layer, not a replacement for deterministic CI tests.

## Invariants to Verify Across Every Round

A round containing tool calls must satisfy:

1. `AssistantMessage.ToolCall` has `id`, `name`, and `arguments`.
2. Each tool call executes against the matching callback allowed on the request.
3. `ToolResponseMessage.ToolResponse` preserves the `id` and `name` of its corresponding call.
4. JSON arguments are never lost or mixed across multiple calls in the same response.
5. Once the batch finishes, history appends the **assistant message containing the tool calls first**, followed by the **tool response message containing the results**.
6. `ToolExecutionResult.conversationHistory()` is forwarded intact to the next prompt; tool results are never turned into a new `UserMessage`.
7. The loop stops when `ChatResponse.hasToolCalls()` is false, or when an authorized stop condition such as `returnDirect`, confirmation, or a tool-call limit triggers.
8. No side effects execute twice due to calling the manager or advisor redundantly.

For a response containing multiple tool calls, **"multiple" does not guarantee "parallel execution"**. The public API does not promise parallel execution by default; `DefaultToolCallingManager` currently executes calls sequentially. Tests should focus on ID accuracy, data correctness, invocation counts, and results rather than asserting concurrency unless using a custom orchestrator.

## Three-Turn Model Test Scenario

Consider the request: "Check inventory and tax, then quote SKU-1."

```mermaid
sequenceDiagram
    actor U as User
    participant A as Test / ToolCallingManager
    participant M as Fake ChatModel
    participant I as Inventory tool
    participant T as Tax tool
    participant Q as Quote tool
    U->>A: Quote SKU-1
    A->>M: Round 1 prompt
    M-->>A: call inv-1 + call tax-1
    A->>I: getInventory(SKU-1)
    I-->>A: stock=3
    A->>T: getTaxRate(VN)
    T-->>A: taxPercent=10
    A->>M: Round 2: inv-1/result and tax-1/result
    M-->>A: call quote-1
    A->>Q: calculateQuote(400000,10)
    Q-->>A: 440000
    A->>M: Round 3: quote-1/result
    M-->>A: Final answer without tool calls
    A-->>U: Quote 440000 VND
```

Notice round 1 contains **two** tool calls in the same assistant response. On round 2, the model proposes `calculateQuote` only after seeing both round-1 results. Round 3 must receive the full history of both prior tool rounds and return a final response with no tool calls.

| Model round | Model response | Executed callbacks | New messages expected in next prompt |
|---|---|---|---|
| 1 | `inv-1: getInventory`, `tax-1: getTaxRate` | 2 callbacks | Assistant with 2 calls + ToolResponseMessage with 2 responses |
| 2 | `quote-1: calculateQuote` | 1 callback | Assistant with 1 call + ToolResponseMessage with 1 response |
| 3 | Final text | None | No round 4 |

Tests must verify **model call count**, **each callback's invocation count**, and **exact call IDs on every result**. Checking only whether the final text contains "440000" is not enough.

## Building Accurate ChatResponse Fixtures with Tool Calls

To stay independent of providers, build `ChatResponse` from `AssistantMessage` and `Generation`. Spring AI 2.1.0 provides the record:

```java
new AssistantMessage.ToolCall(
        "inv-1", "function", "getInventory",
        "{\"sku\":\"SKU-1\"}");
```

The record field order is `(id, type, name, arguments)`. Do not swap `type` and `name`. Tool call IDs must be distinct even when the same tool name is called multiple times in a batch.

Reusable test helpers:

```java
private static AssistantMessage.ToolCall call(
        String id, String name, String jsonArguments) {
    return new AssistantMessage.ToolCall(
            id, "function", name, jsonArguments);
}

private static ChatResponse toolReply(
        AssistantMessage.ToolCall... calls) {
    AssistantMessage output = AssistantMessage.builder()
            .toolCalls(List.of(calls))
            .build();
    return new ChatResponse(List.of(new Generation(output)));
}

private static ChatResponse textReply(String text) {
    return new ChatResponse(List.of(
            new Generation(new AssistantMessage(text))));
}
```

`ChatResponse.hasToolCalls()` relies on complete tool calls in `AssistantMessage`; partial `ToolCallPart` chunks used for streaming do not count. When constructing a multi-call fixture, place all calls inside **one** `AssistantMessage`—do not create two separate `ChatResponse` objects expecting them to behave like a single batch.

## Real Callbacks with a Fake Backend

You can create a Java object with `@Tool` so the manager executes real argument conversion and method dispatch. Use counters to confirm no redundant invocations occur:

```java
public static final class PricingTools {

    final AtomicInteger inventoryCalls = new AtomicInteger();
    final AtomicInteger taxCalls = new AtomicInteger();
    final AtomicInteger quoteCalls = new AtomicInteger();

    @Tool(description = "Check inventory by SKU")
    public String getInventory(
            @ToolParam(description = "SKU code") String sku) {
        inventoryCalls.incrementAndGet();
        if (!"SKU-1".equals(sku)) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return "stock=3";
    }

    @Tool(description = "Look up tax rate by country code")
    public String getTaxRate(
            @ToolParam(description = "Country") String country) {
        taxCalls.incrementAndGet();
        return "taxPercent=10";
    }

    @Tool(description = "Calculate quote in minor currency units")
    public long calculateQuote(
            @ToolParam(description = "Base price") long priceMinor,
            @ToolParam(description = "Tax percentage") int taxPercent) {
        quoteCalls.incrementAndGet();
        return priceMinor + priceMinor * taxPercent / 100;
    }
}
```

Convert these methods into callbacks:

```java
PricingTools tools = new PricingTools();
ToolCallback[] callbacks = ToolCallbacks.from(tools);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

ToolCallingManager manager = ToolCallingManager.builder().build();
```

You do not need a Spring container, HTTP provider, or database to test the basic loop. The Java callbacks are real, while business logic stays deterministic. For real production tools, mock or fake the **downstream service behind the callback** so tests never write records, place orders, or transfer money.

## Verifying Tool Call/Result Pairs by ID

Spring AI returns a list of `Message` items in `ToolExecutionResult.conversationHistory()`. Each `ToolResponseMessage` contains the `ToolResponse` entries corresponding to the tool calls of **one round**:

```java
static List<ToolResponseMessage> toolMessages(Prompt prompt) {
    return prompt.getInstructions().stream()
            .filter(ToolResponseMessage.class::isInstance)
            .map(ToolResponseMessage.class::cast)
            .toList();
}

static void assertBatch(
        ToolResponseMessage toolMessage,
        String... expectedCallIds) {

    assertThat(toolMessage.getResponses())
            .extracting(ToolResponseMessage.ToolResponse::id)
            .containsExactly(expectedCallIds);
}
```

Checking IDs is necessary but insufficient: also verify `ToolResponse.name()` and `responseData()`. Two different tools can return the same text like `"ok"`, so checking content alone would miss swapped responses.

Some providers require tool results in the exact order of the original calls. `DefaultToolCallingManager` builds results in call-list order; for custom concurrent managers, preserve the **original response presentation order** even when futures finish out of order.

## Complete Test: Three Rounds, Two Tool Calls in the First Reply

The JUnit 5 example below combines the helpers and `PricingTools` above. `ChatModel` is a Mockito mock scripted deterministically; `ToolCallingManager` and `ToolCallback` are real. No LLM provider is needed. Assertions inside each `thenAnswer` branch catch bugs **on the exact round the model receives data**, rather than waiting for the final reply:

```java
@Test
void threeRoundsWithTwoCallsInTheSameFirstReply() {
    PricingTools tools = new PricingTools();
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(ToolCallbacks.from(tools))
            .build();

    ToolCallingManager manager = ToolCallingManager.builder().build();
    ChatModel model = mock(ChatModel.class);
    AtomicInteger modelRounds = new AtomicInteger();

    when(model.call(any(Prompt.class))).thenAnswer(invocation -> {
        Prompt received = invocation.getArgument(0);
        int round = modelRounds.incrementAndGet();

        if (round == 1) {
            // THE SAME AssistantMessage contains TWO tool calls.
            assertThat(toolMessages(received)).isEmpty();
            return toolReply(
                    call("inv-1", "getInventory",
                            "{\"sku\":\"SKU-1\"}"),
                    call("tax-1", "getTaxRate",
                            "{\"country\":\"VN\"}"));
        }

        if (round == 2) {
            // Model must see both tool results before calculating quote.
            List<Message> history = received.getInstructions();
            List<ToolResponseMessage> results = toolMessages(received);
            assertThat(results).hasSize(1);

            ToolResponseMessage firstBatch = results.get(0);
            assertBatch(firstBatch, "inv-1", "tax-1");
            assertThat(firstBatch.getResponses())
                    .extracting(ToolResponseMessage.ToolResponse::name)
                    .containsExactly("getInventory", "getTaxRate");
            assertThat(firstBatch.getResponses().get(0).responseData())
                    .contains("stock=3");
            assertThat(firstBatch.getResponses().get(1).responseData())
                    .contains("taxPercent=10");

            int lastIndex = history.indexOf(firstBatch);
            assertThat(lastIndex).isGreaterThan(0);
            assertThat(history.get(lastIndex - 1))
                    .isInstanceOf(AssistantMessage.class);
            AssistantMessage originalRequest =
                    (AssistantMessage) history.get(lastIndex - 1);
            assertThat(originalRequest.getToolCalls())
                    .extracting(AssistantMessage.ToolCall::id)
                    .containsExactly("inv-1", "tax-1");

            return toolReply(
                    call("quote-1", "calculateQuote",
                            "{\"priceMinor\":400000,\"taxPercent\":10}"));
        }

        if (round == 3) {
            // Model receives results from BOTH previous tool rounds.
            List<ToolResponseMessage> results = toolMessages(received);
            assertThat(results).hasSize(2);
            assertBatch(results.get(0), "inv-1", "tax-1");
            assertBatch(results.get(1), "quote-1");
            assertThat(results.get(1).getResponses().get(0).responseData())
                    .contains("440000");
            return textReply("Quote 440000 VND.");
        }

        throw new AssertionError("Model called more rounds than expected: "
                + round);
    });

    Prompt prompt = new Prompt("Calculate quote for SKU-1", options);
    ChatResponse response = model.call(prompt);
    int toolRounds = 0;

    while (response.hasToolCalls()) {
        assertThat(++toolRounds).isLessThanOrEqualTo(2);

        ToolExecutionResult execution =
                manager.executeToolCalls(prompt, response);
        assertThat(execution.returnDirect()).isFalse();

        prompt = new Prompt(execution.conversationHistory(), options);
        response = model.call(prompt);
    }

    assertThat(response.getResult().getOutput().getText())
            .isEqualTo("Quote 440000 VND.");
    assertThat(toolRounds).isEqualTo(2);
    assertThat(modelRounds.get()).isEqualTo(3);
    assertThat(tools.inventoryCalls.get()).isEqualTo(1);
    assertThat(tools.taxCalls.get()).isEqualTo(1);
    assertThat(tools.quoteCalls.get()).isEqualTo(1);
    verify(model, times(3)).call(any(Prompt.class));
}
```

Typical imports for this test include `org.junit.jupiter.api.Test`, `org.mockito.Mockito.*`, `org.mockito.ArgumentMatchers.any`, `org.assertj.core.api.Assertions.assertThat`, `org.springframework.ai.chat.messages.*`, `org.springframework.ai.chat.model.*`, `org.springframework.ai.chat.prompt.Prompt`, `org.springframework.ai.model.tool.*`, `org.springframework.ai.tool.ToolCallbacks`, `org.springframework.ai.tool.annotation.Tool`, `org.springframework.ai.tool.annotation.ToolParam`, plus `java.util.List` and `java.util.concurrent.atomic.AtomicInteger`.

To keep the demo concise, the test runs a manual loop right inside the test method. Production applications should encapsulate that loop in a service and test the service with a fake model/callbacks. Do not re-implement `ToolCallingManager` inside tests; use the real implementation to test argument mapping, callback resolution, and tool response construction.

### Why is this test more valuable than comparing the final answer alone?

- Round 1 produces **one** reply containing both `inv-1` and `tax-1`.
- Both callbacks must execute once with exact arguments.
- Round 2 receives a single `ToolResponseMessage` with **two** responses, without dropping one or merging IDs.
- The assistant message requesting the tool calls precedes the tool response in history.
- Round 3 retains both round-1 results and round-2's `quote-1` result.
- After round 3's text reply, there is no round 4 and no additional callback invocations.

If a bug drops one result, the round-2 assertion fails immediately. If a bug causes an infinite loop, the fallback branch throws `AssertionError` instead of hanging the test. If the wrong tool runs, counters and ID/name assertions fail.

## Testing ChatClient: Verifying ToolCallingAdvisor Orchestrates Automatically

The manual test above verifies `ToolCallingManager` and history handling. To test `ChatClient` using its auto-registered `ToolCallingAdvisor`, add a test matching the exact API used by your controller.

Skeleton test:

```java
@Test
void chatClientRunsMultipleRoundsAutomatically() {
    PricingTools tools = new PricingTools();
    ChatModel model = mock(ChatModel.class);

    when(model.call(any(Prompt.class))).thenReturn(
            toolReply(
                    call("inv-1", "getInventory",
                            "{\"sku\":\"SKU-1\"}"),
                    call("tax-1", "getTaxRate",
                            "{\"country\":\"VN\"}")),
            toolReply(call("quote-1", "calculateQuote",
                    "{\"priceMinor\":400000,\"taxPercent\":10}")),
            textReply("Quote 440000 VND."));

    ChatClient client = ChatClient.builder(model).build();
    String answer = client.prompt()
            .user("Calculate quote for SKU-1")
            .tools(tools)
            .call()
            .content();

    assertThat(answer).isEqualTo("Quote 440000 VND.");
    assertThat(tools.inventoryCalls.get()).isEqualTo(1);
    assertThat(tools.taxCalls.get()).isEqualTo(1);
    assertThat(tools.quoteCalls.get()).isEqualTo(1);
    verify(model, times(3)).call(any(Prompt.class));
}
```

In Spring AI 2.1.0, `ChatClient` attaches `ToolCallingAdvisor` automatically; the mocked `ChatModel` returns raw responses and the advisor runs real callbacks. If the test above returns a final answer without touching callbacks, check whether the advisor was disabled via `AdvisorParams.toolCallingAdvisorAutoRegister(false)` or `spring.ai.chat.client.tool-calling.enabled=false`.

Extend this test with `ArgumentCaptor<Prompt>` to inspect the prompts the model receives on turns two and three. When using a memory advisor, distinguish history managed inside `ToolCallingAdvisor` from outer memory, avoiding brittle assertions on fixed message counts after the framework prepends system or session messages.

## Multiple Tool Calls in the Same Response: Verify by ID, Not Just Name

Sometimes the same tool is invoked twice with different arguments. For example, the model queries inventory for both `SKU-1` and `SKU-2`:

```text
AssistantMessage:
    call-a -> getInventory({"sku":"SKU-1"})
    call-b -> getInventory({"sku":"SKU-2"})

ToolResponseMessage:
    call-a -> stock(SKU-1)=3
    call-b -> stock(SKU-2)=0
```

Never use the tool name as a unique key; two calls share the same name but have distinct IDs. To test accurately, have the fake service include the SKU in its result rather than returning just `"ok"`. Check the map:

```java
Map<String, String> byCallId = resultMessage.getResponses().stream()
        .collect(Collectors.toMap(
                ToolResponseMessage.ToolResponse::id,
                ToolResponseMessage.ToolResponse::responseData));

assertThat(byCallId).containsOnlyKeys("call-a", "call-b");
assertThat(byCallId.get("call-a")).contains("SKU-1");
assertThat(byCallId.get("call-b")).contains("SKU-2");
```

`resultMessage` is the batch's `ToolResponseMessage`. A thorough test also verifies non-duplicate IDs, matching tool names, preserved metadata, and consistent ordering with `AssistantMessage.getToolCalls()`. For custom asynchronous callbacks, intentionally make `call-b` finish before `call-a` and verify responses still match their IDs and follow protocol order.

## Questions Tests Should Answer About Round Counts

Measure two distinct quantities:

- **Model rounds:** number of `ChatModel.call` invocations or completed stream responses.
- **Tool calls:** total number of `AssistantMessage.ToolCall` entries executed across rounds.

For instance, the scenario above has **3 model rounds and 3 tool calls**, yet only **2 tool-execution rounds**. Inferring model rounds from callback counts alone easily misreports.

A single response can carry 0, 1, or many tool calls. In each round, the manager should run once per complete response. Once the model returns final text, there is no reason to invoke the manager again.

Total tool calls within a turn must respect manager limits (default 40 per tool, 150 total). These are **call-count** limits, not model-round limits. Applications still need their own `maxModelRounds`/deadline if they want to guard against many model rounds with few or no tool calls.

## Testing returnDirect with Multiple Concurrent Tools

`returnDirect` applies to the entire `ToolExecutionResult` only if **all** executed tools in the batch have `ToolMetadata.returnDirect = true`. One call having the flag is not enough to stop the loop when another call still needs its result returned to the model.

| Batch | Expected `returnDirect()` | Expected follow-up model call |
|---|---|---|
| One normal tool, direct=false | false | Yes |
| One tool with direct=true | true | No |
| Two tools, both direct=true | true | No |
| One direct=true, one direct=false | false | Yes |
| Two tools, one denied during confirmation | false | Usually continues so model learns the call was denied |

Programmatic callback configuration example:

```java
ToolMetadata directMetadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

ToolCallback directLookup = FunctionToolCallback
        .builder("lookupCachedReport", reportService::lookup)
        .description("Get pre-processed report")
        .inputType(ReportRequest.class)
        .toolMetadata(directMetadata)
        .build();
```

`ReportRequest` and `reportService` are illustrative components. The test creates two callbacks with corresponding metadata, builds a response with both calls, and invokes the manager:

```java
ToolExecutionResult execution =
        manager.executeToolCalls(prompt, toolReply(
                call("d-1", "lookupCachedReport", "{\"id\":\"R1\"}"),
                call("d-2", "lookupOrder", "{\"orderId\":\"ORD-1\"}")));

assertThat(execution.returnDirect()).isFalse();
```

A separate test where both callbacks are direct must assert `true` and zero follow-up model calls. When returning directly, use `ToolExecutionResult.buildGenerations(execution)` if you need to build a response for the caller; do not assume a final model-generated assistant text message exists.

## Testing Confirmation: Pausing the Entire Batch

When a single response includes both a routine read tool and a sensitive tool requiring confirmation, Spring AI 2.1.0 performs a **batch-wide preflight**. If any call needs approval without a decision, `ToolCallingManager` throws `ToolCallConfirmationRequiredException` before running any callback.

Suppose the model requests:

```text
AssistantMessage
  call-read: lookupOrder({"orderId":"ORD-2048"})
  call-write: cancelOrder({"orderId":"ORD-2048"})
```

Tests must prove:

1. On the first `executeToolCalls(prompt, response)`, a confirmation-required exception is thrown.
2. Counters for both the read tool **and** write tool remain 0.
3. Upon resume, there must be a `ToolCallDecision` for **every** call in the response, not just the flagged call.
4. If the reviewer denies `call-write`, the write callback never runs and the tool response still includes a denial result for its call ID.
5. If the reviewer allows the write call, authorization and resource state must still be re-verified by the service.

Skeleton test example:

```java
ChatResponse pending = toolReply(
        call("call-read", "lookupOrder",
                "{\"orderId\":\"ORD-2048\"}"),
        call("call-write", "cancelOrder",
                "{\"orderId\":\"ORD-2048\"}"));

assertThatThrownBy(() -> manager.executeToolCalls(prompt, pending))
        .isInstanceOf(ToolCallConfirmationRequiredException.class);

assertThat(readCount.get()).isZero();
assertThat(writeCount.get()).isZero();

ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call-read"),
        ToolCallDecision.deny("call-write", "User declined."));

ToolExecutionResult resumed =
        manager.executeToolCalls(prompt, pending, decisions);

assertThat(readCount.get()).isEqualTo(1);
assertThat(writeCount.get()).isZero();
```

This example assumes `cancelOrder` has `requiresConfirmation=true`, `manager` supports confirmation, and `prompt` includes all authorized callbacks. In a real application, decisions must be built from the **server-stored** paused reply after checking principal, tenant, resource version, and expiry. Never accept fresh arguments from the client to replace the call the user approved.

For `ChatClient`, equivalent tests must inspect the full `ChatResponse` rather than `.content()` alone: the paused reply contains tool calls and pending-key metadata. In streaming, pending-decision metadata appears on the final chunk. Use `ToolCallDecisions.awaitingDecision(response)` and `toolCallKeys(assistant)` to verify keys, including `#index` fallbacks when IDs are missing or duplicated.

## Testing Exceptions Within a Multi-Tool Batch

A batch of multiple callbacks can fail partway through:

```text
getInventory -> succeeds
getTaxRate   -> timeout / validation error
calculateQuote -> not yet requested
```

In Spring AI, `ToolExecutionExceptionProcessor` decides whether an exception becomes an error string returned to the model or is thrown to the caller.

| Policy | What to assert |
|---|---|
| Processor returns safe error | `ToolResponseMessage` includes an error-code result for the failed call; model can recover |
| Processor throws error | Loop halts; caller receives exception; no extra model round occurs |
| Authorization error | No leaked permissions/tenant details; service rejects |
| JSON/schema error | Callback never touches downstream systems when arguments are invalid |
| Timeout after write operation | No blind retry; service enforces idempotency and reconciliation |

**Batches are not atomic by default.** If the manager executes the first call and the second fails, side effects of the first call may already have occurred. Tests must never assume an exception rolls back the entire batch. For write tools, use a fake service with an idempotency key and state store to verify a command never executes twice.

When testing the return-error-to-model policy, configure a custom `ToolExecutionExceptionProcessor` or `spring.ai.tools.throw-exception-on-error=false` with controlled exception content. Never assert that internal messages like SQL or stack traces are forwarded verbatim to the model. For authn/authz or critical infrastructure errors, test the path that throws the exception up to the application.

### Testing callbacks are not called after validation failures

Simulated backend example:

```java
@Test
void malformedArgumentsDoNotReachBackend() {
    CustomerService service = mock(CustomerService.class);
    CustomerTools tools = new CustomerTools(service);
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(ToolCallbacks.from(tools))
            .build();

    ChatResponse invalid = toolReply(
            call("bad-1", "lookupCustomer",
                    "{\"customerId\":")); // Incomplete JSON

    Prompt prompt = new Prompt("Look up customer", options);

    assertThatThrownBy(() ->
            manager.executeToolCalls(prompt, invalid))
            .isInstanceOf(RuntimeException.class);

    verifyNoInteractions(service);
}
```

This illustrative test assumes the manager's exception policy is configured to **throw**, and `CustomerTools` only invokes the service after JSON parsing/validation. If the processor is configured to return errors to the model, `executeToolCalls(...)` may return an error tool response instead of throwing. In that case, assert safe error content while still calling `verifyNoInteractions(service)`. Do not hardcode a single exception class across all manager configurations.

## Testing Call Limits and Repeated Loops

`DefaultToolCallingManager` defaults to 40 calls per tool and 150 total calls per turn. Configure smaller thresholds for fast tests:

```java
ToolCallingManager limitedManager = ToolCallingManager.builder()
        .maxCallsPerTool(1)
        .maxTotalToolCalls(2)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();
```

Example of two calls with the same name in **one** assistant message:

```java
ChatResponse sameToolTwice = toolReply(
        call("inv-1", "getInventory", "{\"sku\":\"SKU-1\"}"),
        call("inv-2", "getInventory", "{\"sku\":\"SKU-2\"}"));
```

With a per-tool limit of 1, the manager may execute the first call and then throw `ToolCallLimitExceededException` upon reaching the second. Tests should verify `inventoryCalls == 1` and inspect partial tool response metadata according to the exception contract if applicable; never blindly assume none of the batch ran.

With `ToolCallLimitBehavior.RETURN_ERROR_RESPONSE`, the manager skips the over-limit call and generates an error tool response instead of throwing. Tests must confirm the error result correlates to the exact call ID and informs the model of the exceeded limit. Do not leave the manager on default settings and expect it to stop after 2 calls.

Per-tool-name limits do not detect the model repeating **identical arguments**. If your application implements a repetition guard based on a `tool name + canonical JSON arguments` fingerprint, test that guard separately: two calls with identical arguments but different tool-call IDs count as repeats, whereas two calls with different cursors/pages are not falsely blocked.

## Testing Streaming with Multi-Part Arguments

With `ChatModel.stream(...)`, providers can emit names, IDs, and JSON arguments across multiple **partial** `ToolCallPart` chunks. Spring AI 2.1.0 does not treat partials as executable tool calls: `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore partials. `MessageAggregator` also skips partials; the adapter emits complete `ToolCallPart` entries at the same index for the tool loop to process.

Chunk sequence to simulate:

```text
chunk 1: partial call_A / getInventory / {"sku":
chunk 2: partial call_B / getTaxRate   / {"country":
chunk 3: partial call_A / getInventory / "SKU-1"}
chunk 4: partial call_B / getTaxRate   / "VN"}
chunk 5: complete call_A / getInventory / {"sku":"SKU-1"}
chunk 6: complete call_B / getTaxRate   / {"country":"VN"}
```

Chunks may interleave, so tests must ensure `call_A` arguments are never concatenated onto `call_B`. For custom adapters, key aggregation state by response ID and content-block index; never share one `StringBuilder` across the entire stream.

A test fixture can emit `ChatResponse` chunks marked partial/complete and then aggregate:

```java
AtomicReference<ChatResponse> aggregate = new AtomicReference<>();

Flux<ChatResponse> chunks = Flux.just(
        partialChunkA1, partialChunkB1,
        partialChunkA2, partialChunkB2,
        completeChunkA, completeChunkB);

new MessageAggregator().aggregate(chunks, aggregate::set).blockLast();

ChatResponse complete = aggregate.get();
assertThat(complete).isNotNull();
assertThat(complete.hasToolCalls()).isTrue();
assertThat(complete.getResult().getOutput().getToolCalls())
        .extracting(AssistantMessage.ToolCall::id)
        .containsExactly("call_A", "call_B");
```

`partialChunkA1`…`completeChunkB` are fixtures created by your adapter test factory with `ToolCallPart` and streaming attributes/indices matching the Spring AI 2.1.0 API—they are not variables provided by Spring AI itself. The snippet above illustrates the **post-aggregation checkpoint**; to test real streaming, also test how the adapter constructs those parts.

Only after aggregation should you invoke `manager.executeToolCalls(prompt, complete)` and assert each callback runs once. A second test should emit only partial chunks with no complete parts: callbacks must not execute. A third test should cancel the stream mid-flight: the service must never be called with incomplete JSON.

Never use `.stream().content()` to inspect tool-call argument deltas, as they are not text content. Use `.stream().chatResponse()` or `ChatModel.stream(...)` and inspect `MessagePart`/`ToolCallPart`. In reactive tests, use Reactor `StepVerifier` to assert completion order and cancellation. In blocking tests, `.blockLast()` is acceptable, but never block directly on a WebFlux application's Reactor event loop.

## Testing ToolContext and Permissions Across Multiple Rounds

When the model invokes a tool on round three, user, tenant, and request ID information must remain consistent with the original request. `ToolContext` is supplied by the application, not generated by the model in JSON. Build options with context:

```java
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(customerTools))
        .toolContext(Map.of(
                "tenantId", "tenant-A",
                "userId", "user-101",
                "requestId", "req-42"))
        .build();
```

A tool can read the context:

```java
@Tool(description = "Look up order by ID")
public OrderSummary lookupOrder(
        String orderId,
        ToolContext toolContext) {
    String tenantId = (String) toolContext.getContext().get("tenantId");
    return orderService.findVisibleOrder(tenantId, orderId);
}
```

Tests should send tool calls whose arguments deliberately inject `"tenantId":"tenant-B"` or `"userId":"admin"` and prove the service still receives `tenant-A`/`user-101` from the trusted `ToolContext`. Only ignore unknown fields if your JSON schema/deserializer is explicitly configured to do so; rejecting arguments with disallowed fields is even safer. Record-level authorization must still be enforced in the service.

Variants worth testing:

- Two concurrent users/tenants never share a mutable `ToolContext`.
- User A's history is never included in User B's prompt.
- A callback with the same name does not imply identical permissions for another tenant.
- Tools with `requiresConfirmation` are checked before execution, and approval binds to the exact tenant/session.
- If permissions are revoked between rounds, later callbacks must reject the call even though the tool definition remains in history.

Do not assert only tool names and arguments; verify the **exact principal/tenant at execution time**. This is part of a secure tool-calling contract.

## Testing History with MemoryAdvisor

The manual orchestration path in the earlier example uses `ToolExecutionResult.conversationHistory()`. When adding `ChatClient` and memory, tests must check which component owns history:

- `ToolCallingAdvisor` by default maintains the per-round transcript within a single turn.
- A memory advisor **outside** the loop typically sees only the user message and final answer.
- A memory advisor **inside** the loop can observe assistant tool-call messages and tool responses.
- Spring AI 2.1.0 recommends Session Memory for persisting complete tool-calling messages and turn-based compaction; the older `MessageChatMemoryAdvisor`/`ChatMemory` APIs are deprecated.

Test a conversation with two user turns, each having multiple tool rounds. After reloading the session, the model must see the exact persisted messages (or turn summaries after compaction), with no orphaned `ToolResponseMessage` entries and no duplicated tool calls.

Example valid transcript:

```text
UserMessage U1
AssistantMessage A1 [inv-1, tax-1]
ToolResponseMessage T1 [inv-1, tax-1]
AssistantMessage A2 [quote-1]
ToolResponseMessage T2 [quote-1]
AssistantMessage A3 "Quote 440000 VND"
UserMessage U2 "Shipping details?"
AssistantMessage A4 [...]
```

The safe unit for history truncation is a **turn**: from an opening `UserMessage` up to just before the next `UserMessage`. When testing context limits, deliberately place the cutoff between `A1` and `T1` to prove the memory mechanism keeps or drops the entire turn rather than leaving a dangling tool result.

For legacy repositories that might strip tool calls/results, round-trip save/load tests are mandatory; simply increasing `maxMessages` cannot recover messages that the repository never saved.

## Testing Ordering and Concurrency Scenarios

A multi-tool response is a **logical batch**, not necessarily a concurrency guarantee from Spring AI. If a custom manager uses `CompletableFuture`, tests must deliberately invert completion order:

```text
Assistant requests:
  call_A -> getInventory(SKU-1)
  call_B -> getTaxRate(VN)

Execution completion:
  call_B done at 15 ms
  call_A done at 60 ms

Tool responses provided to model:
  call_A -> correct result A
  call_B -> correct result B
```

Tests should use `CountDownLatch`, `CyclicBarrier`, or controlled fake downstream delays rather than relying on `Thread.sleep(...)` and hoping the thread scheduler picks a particular order. To avoid flakiness, use deterministic completion signals and short timeouts suitable for CI.

If two tools have a data dependency (for example, `getOrder` must return a SKU before `getInventory` can run), they cannot be run concurrently just because they arrived in one `ChatResponse`. Test the dependency planner separately: a tool needing a prior step's output may only run in a later wave. Never assign business execution order solely from array position in the model-generated tool call list.

## Avoiding Provider Dependency in CI

A reliable tool-calling test suite should be split across layers:

| Group | Purpose | Calls real provider? |
|---|---|---|
| Unit/contract | Parsing/schema, `ToolContext`, callbacks, error handling, idempotency | No |
| Deterministic loop integration | Mock/fake `ChatModel`, real manager, real callbacks/fake services, multi-round transcript | No |
| Adapter streaming contract | Fake partial/complete message parts per provider adapter | No, or test fixtures |
| Live smoke test | Verify model tool selection and ongoing provider API compatibility | Yes, isolated from main CI or scheduled |

In live smoke tests, **do not assert verbatim wording or exact tool call counts** produced by the model. Assert invariants: which callbacks ran, data accuracy, complete IDs, token/time budgets, and zero unauthorized actions.

Mocks/fakes must closely mirror the real provider contract. For instance, if a provider requires assistant tool calls → tool results → next assistant message in order, test fixtures must not drop `AssistantMessage` leaving only text tool results. If an adapter supports streaming, test both partial and complete parts rather than building only a final `ChatResponse`.

## Observing Traces and Metrics in Tests

For every model round and tool call, capture observable signals:

| Signal | Meaning |
|---|---|
| `conversationId` / `requestId` | Correlates rounds within the same turn |
| `modelRoundIndex` | How many times the model was invoked |
| `toolCallId` | Links assistant call to tool result |
| `toolName` | Requested and executed tool |
| `toolExecutionStatus` | Success, denied, timeout, error |
| `duration` | Per-tool execution time |
| `modelUsage` | Per-round and total turn token usage |
| `stopReason` | Final text, `returnDirect`, confirmation, limit, or error |

Spring AI exposes a Micrometer observation named `spring.ai.tool`. You do not need to log raw JSON arguments or full prompts to verify invariants. When debugging tests, use non-sensitive dummy data and consistent IDs; production logs must avoid tokens, PII, and secrets.

With `ToolCallingAdvisor`, an advisor **inside the loop** (order higher than `ToolCallingAdvisor.DEFAULT_ORDER`) observes every model round, while an **outer** advisor sees only the overall request/final response. Testing observer invocation counts catches misordering bugs that cause missing or duplicate metrics.

## Minimum Regression Test Matrix

| Test case | Required invariant | Sample outcome |
|---|---|---|
| No tool calls | Model returns final text, callback runs 0 times | 1 model round |
| One tool in one round | 1 assistant call, 1 matching tool result ID | 2 model rounds |
| Two tools in one response | Same `AssistantMessage`, both responses present | No dropped call |
| Three tools in one response | Exact 3 IDs, names, arguments, and results | No swapped results |
| Same tool name, different IDs | Results distinguished by ID | Name not used as unique key |
| Two consecutive tool rounds | Both batches present in next prompt | Intact transcript |
| Model returns final text | No extra tool or model calls | No extra round |
| One direct and one non-direct | `returnDirect=false` | Model receives both results |
| All direct | `returnDirect=true` | No additional model round |
| Batch needing confirmation | No tools run prior to decision | Batch preflight |
| One call denied | Denied call does not run; matching tool result sent | No privilege escalation |
| Missing decisions in batch | Resume rejected before execution | No partial approval |
| One tool fails | Processor follows configured policy | No leaked stack trace |
| Exceeds per-tool limit | Does not exceed threshold | Partial results handled cleanly |
| Exceeds total limit | Stops or returns error response per config | No runaway loop |
| Invalid JSON arguments | Downstream systems never called | Fail closed |
| Unauthorized tool | Manager rejects resolution | No global fallback |
| Spoofed tenant/user in args | Trusted `ToolContext`, service validates | No cross-tenant access |
| Streaming partials only | Zero callbacks execute | No complete call yet |
| Streaming interleaved calls | Fragments never merge across calls | Exact per-call IDs |
| Stream canceled before completion | Incomplete tool never executes | Safe |
| Memory compaction | Assistant tool calls and results never split | Valid history |
| Two concurrent requests | Counters/contexts never leak | Isolated |
| Write-tool retry | Idempotency prevents duplicate side effects | Single transaction |

Not every project needs a dedicated test case for every cell in a single class. Organize by layer: unit tests for callbacks/schemas, manager tests for batches and policies, `ChatClient` tests for multi-round/advisor flows, and memory/streaming tests for persistence and adapters.

## Common Pitfalls

**Pitfall 1 — Mocking ToolCallingManager itself.** Returning a hand-built `ToolExecutionResult` without running real callbacks only proves the loop ran, not that Spring AI parses arguments, resolves callbacks, and formats tool responses properly. Use the real manager with fake backends for this goal.

**Pitfall 2 — Using two mock responses to represent two tools in the same turn.** When a model returns two tool calls in one response, build **one** `AssistantMessage` holding two `ToolCall` items; two chained `thenReturn(toolReply(...))` calls represent two separate model rounds.

**Pitfall 3 — Checking only the final answer.** A fake model can return text even if the prompt lost tool results. Assert directly on rounds 2 and 3 that the transcript contains all call IDs and data.

**Pitfall 4 — Asserting the manager runs in parallel by default.** Multiple tool calls in a batch do not imply a concurrency contract. Only test concurrent overlap when your application provides a custom concurrent orchestrator.

**Pitfall 5 — Matching results by tool name.** Two calls with the same name and different IDs require two distinct results. The key is the call ID or provider-defined correlation mechanism, not the callback name.

**Pitfall 6 — Relying on a live provider for rigid assertions.** Models can change round counts or tool invocations. Use deterministic fakes in CI and keep live smoke tests separate.

**Pitfall 7 — Unbounded test loops.** If a mock script keeps returning tool calls forever, the test can hang. Enforce `maxModelRounds` or throw `AssertionError` when an unexpected round occurs.

**Pitfall 8 — Invoking callbacks from streaming deltas.** Incremental JSON fragments may be incomplete. Execute only after complete `ToolCallPart` items and an aggregated response.

**Pitfall 9 — Ignoring side effects when one call in a batch fails.** Batches do not have distributed transactions by default. An earlier callback may already have written data; tests must address partial execution, retries, and idempotency.

**Pitfall 10 — Giving test data production permissions.** Never use real credentials, real customer records, or production payment tools. Use fake services, isolated test databases, and fake principals/tenants.

## Pre-CI Test Checklist

1. Build `AssistantMessage.ToolCall` fixtures with explicit ID, type, name, and JSON arguments.
2. Include at least one test with **two or more tool calls in a single assistant response**.
3. Include at least one test with **two or more tool-execution rounds** before a final response.
4. Use real callbacks backed by fake services/counters; do not mock the manager alone.
5. Verify IDs, names, arguments, tool result payloads, and ordering in `conversationHistory()`.
6. Assert subsequent-round prompts receive all prior tool calls and results.
7. Assert exact `ChatModel` and per-callback invocation counts.
8. Test `returnDirect` on mixed direct/non-direct and all-direct batches.
9. Test confirmation pausing the entire batch pre-execution and resuming with per-call keys.
10. Test callback failures, invalid JSON, per-tool/total limits, retries, and idempotency.
11. Test partial/complete streaming, interleaved multi-call streams, and cancellation.
12. Test `ToolContext`/principal/tenant isolation across concurrent requests.
13. Test memory/session persistence never orphans assistant call/result pairs.
14. Set timeouts, max rounds, and fake data so the suite stays deterministic.
15. Separate live provider smoke tests from deterministic logic suites.

## Conclusion

Testing tool calling means more than checking whether the model gives a good answer. A reliable test suite builds `ChatResponse` fixtures with multiple concurrent tool calls, executes them through `ToolCallingManager`, preserves each callback's ID and result, and verifies subsequent model rounds receive complete history. Spring AI 2.1.0 lets you construct `AssistantMessage.ToolCall`, `ChatResponse`, and `Generation` directly; pairing a mocked `ChatModel` with real callbacks verifies the loop without network access or API keys. Once the core loop is solid, expand coverage to `returnDirect`, confirmation, limits, exception processing, streaming, and Session Memory—catching lost data, duplicate tool runs, and permission bugs long before integrating with live business services.

## References

- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — tool callbacks, manual loops, `ToolExecutionResult.conversationHistory()`, `returnDirect`, and streaming aggregation.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — `ToolCallingAdvisor`, multiple tool calls, call limits, streaming `ToolCallPart`, and error handling.
- [Spring AI 2.1.x — AssistantMessage.ToolCall API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html) — constructor `(id,type,name,arguments)`.
- [Spring AI 2.1.x — AssistantMessage.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.Builder.html) — `toolCalls(List)` and ordered message parts.
- [Spring AI 2.1.x — ToolResponseMessage API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html) — `getResponses()`, `ToolResponse(id,name,responseData)`.
- [Spring AI 2.1.x — ChatResponse API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html) — constructors, `getResult()`, `hasToolCalls()`.
- [Spring AI 2.1.x — ToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingManager.html) — `executeToolCalls` and confirmation.
- [Spring AI 2.1.x — ToolExecutionResult API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html) — `conversationHistory()`, `returnDirect()`, and `buildGenerations()`.
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html) — batch preflight, `ToolCallDecisions`, and resume.
