# Multiple Tool Calls, Streaming, and Result Handling Capabilities

> **Scope:** Spring AI **2.1.0 GA** (released 2026-11-20), tool calling integration via `@Tool`, `ToolCallback`, input schemas, `ToolContext`, and `ChatClient`. This lesson focuses on differences across models/providers when generating **multiple tool call requests**, **streaming**, and **returning results**. Always verify exact model names, API versions, and runtime configurations before relying on a specific capability.

## 1. What Will You Be Able to Do After This Lesson?

- Distinguish **multiple tool calls in a single response** from **chained tool calls across multiple conversation turns**.
- Accurately explain the respective roles of the model, `ToolCallingAdvisor`, `ToolCallingManager`, and the Java application.
- Choose `call()` or `stream()` appropriately; recognize **incomplete argument deltas** versus **completed tool calls** in Spring AI 2.1.
- Handle multiple results, `returnDirect`, tool errors, and loop limits without losing the association between each tool call and its result.
- Design tests when swapping models or switching providers: supporting tool calling does not automatically mean supporting multiple tool calls or argument streaming.

## 2. Three Distinct Capabilities Often Confused

Suppose a user asks: **“Tell me the price and stock of SKU SP-42, and advise whether we can order 5 units.”**

| Capability | How the model may respond | What the application must do | What to check |
| --- | --- | --- | --- |
| **Single tool call** | Calls only `getPrice("SP-42")` | Run the tool and send the result back to the model | Does the model support tool calling? |
| **Multiple tool calls in one response** | A single response contains `getPrice` and `getStock` with **two separate call IDs** | Execute and return matching results for **both call IDs** | Does the model/endpoint emit multiple calls in one turn? |
| **Multi-turn sequential calls** | Turn 1 calls `getPrice`, reads result; turn 2 calls `getStock`; final turn answers | Continue the loop with history containing tool requests and results | Does the orchestrator handle multiple turns, budgets, and stop conditions? |
| **Streaming generated output** | Emits text chunk by chunk; some providers also emit **tool argument deltas** | Consume `Flux` and aggregate chunk semantics properly | Does the provider actually stream **tool arguments** or only text? |

`getPrice` and `getStock` are *independent*, so a multi-call-capable model can request both in the same response. If `calculateShipping` needs a warehouse address obtained from `getStock`, the model normally must **wait for the result** before knowing the arguments for the next call: that is **multi-turn**, even if each turn has only one tool call.

You cannot infer “can call multiple tools in parallel” from “can call tools.” A model may choose to call none, call one tool, call multiple tools, or pick the wrong tool. A provider API's “parallel tool calls” option usually governs **whether the model may generate multiple calls in a single turn**; it does not mean Java tool methods automatically run multithreaded, nor does it make concurrent business transactions safe.

## 3. Who Orchestrates the Loop in Spring AI 2.1?

In Spring AI 2.1, the standard entry point is `ChatClient`. `DefaultChatClient` registers `ToolCallingAdvisor` automatically; the advisor sends the tool list, receives calls proposed by the model, delegates to `ToolCallingManager` to look up and execute each matching `ToolCallback`, appends results to history, and calls the model again until no tool calls remain. This applies to both `.call()` and `.stream()`.

```mermaid
flowchart TD
    U["User: ask price and inventory"] --> C["ChatClient"]
    C --> A["ToolCallingAdvisor"]
    A --> M["ChatModel / provider API"]
    M --> D{"Response has tool calls?"}
    D -->|No| F["Final answer"]
    D -->|Yes: 1 or more calls| T["ToolCallingManager"]
    T --> X["ToolCallback: check permissions and call service"]
    X --> R["ToolResponseMessage for each call ID"]
    R --> A
```

The model **only sends intent** to call tools along with arguments. The application owns execution code, data access rights, and external side effects. When a response contains multiple calls, each call must be matched to its result by **ID**; never concatenate results into unlabeled text or match solely by function name.

**Version differences to remember:** Spring AI 1.x placed the tool execution loop inside individual `ChatModel` implementations; starting in **2.0**, that loop moved to `ChatClient`'s `ToolCallingAdvisor`. In **2.1**, calling `ChatModel.call(prompt)` or `ChatModel.stream(prompt)` directly **returns tool requests without executing them**. When using low-level `ChatModel`, the application must invoke `ToolCallingManager.executeToolCalls(prompt, response)` and update history itself to continue. The legacy `internalToolExecutionEnabled` property has been removed; do not use 1.x examples to assume 2.1 behavior.

## 4. Business Example: Letting the Model Propose Two Tools

In a real application, the two methods below call internal services. `PriceService` and `StockService` are hypothetical business services; `PriceView` and `StockView` are application-defined DTOs. The example shows *how to wire* tools to the application, not that the model is forced to pick both in the same turn.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.ToolContext;

class ProductTools {
    private final PriceService prices;
    private final StockService stocks;

    ProductTools(PriceService prices, StockService stocks) {
        this.prices = prices;
        this.stocks = stocks;
    }

    @Tool(description = "Look up current list price by SKU code")
    PriceView getPrice(
            @ToolParam(description = "SKU product code") String sku,
            ToolContext context) {
        String tenantId = (String) context.getContext().get("tenantId");
        return prices.findVisiblePrice(tenantId, sku);
    }

    @Tool(description = "Look up available sellable quantity by SKU code")
    StockView getStock(
            @ToolParam(description = "SKU product code") String sku,
            ToolContext context) {
        String tenantId = (String) context.getContext().get("tenantId");
        return stocks.findVisibleStock(tenantId, sku);
    }
}

// Assuming chatModel, prices, stocks, and tenantId already exist
ChatClient client = ChatClient.create(chatModel);
String answer = client.prompt()
    .user("What are the current price and stock of SP-42? Is there enough to sell 5 units?")
    .tools(new ProductTools(prices, stocks))
    .toolContext(java.util.Map.of("tenantId", tenantId))
    .call()
    .content();
```

`@Tool` and `@ToolParam` let Spring AI generate the tool definition and argument JSON schema seen by the model. `ToolContext` carries **out-of-band data** from outside the model (such as tenant derived from the authenticated principal); this information must not be copied into the prompt. Inside the service, enforce authorization against the SKU, tenant, and real data: **having a tool in the list does not mean the user is authorized to access every record**.

If the model emits two independent calls, a logical history looks like:

```text
User: Current price and stock of SP-42? Enough to sell 5 units?
Assistant tool calls:
  id=c1, name=getPrice, arguments={"sku":"SP-42"}
  id=c2, name=getStock, arguments={"sku":"SP-42"}
Tool response (c1): {"sku":"SP-42","priceVnd":120000}
Tool response (c2): {"sku":"SP-42","available":7}
Assistant: Price is 120,000 VND/unit, 7 units available, enough for 5 units.
```

The numbers above are **illustrative only**. The model might emit only `c1` on the first turn and then emit `c2` later: `ToolCallingAdvisor` handles both patterns. If you need custom handling per turn, place a monitoring advisor **inside** the loop or use manual orchestration.

## 5. Comparing Model and Provider Differences

Spring AI standardizes `ToolCallback` and chat APIs, but final behavior still depends on **provider, endpoint, model name, version, and settings**. The table below separates **tool calling / response streaming** (per Spring AI 2.1 integration support table) from **streaming tool argument deltas** (a feature explicitly documented in Spring AI 2.1).

| Integration group | Tool calling / response streaming | Tool argument deltas in Spring AI 2.1 | Practical notes |
| --- | --- | --- | --- |
| **OpenAI Chat Completions** | Yes / Yes | **Yes** | Call ID, name, and argument fragments may arrive as deltas; check model and API choices. |
| **OpenAI Responses API** | Yes / Yes | **Yes** | Results follow message part structures; do not assume identical behavior to Chat Completions. |
| **Anthropic** | Yes / Yes | **Yes** | Multiple content blocks and tool use; argument deltas differ from OpenAI's raw format. |
| **Amazon Bedrock Converse** | Yes / Yes | **Yes** | Actual capability still depends on the backing model in Bedrock; arguments may be normalized upon completion. |
| **DeepSeek** | Yes / Yes | **Yes** | Behavior may differ across standard, reasoning, and OpenAI-compatible endpoints. |
| **Google GenAI (Gemini)** | Yes / Yes | **Not guaranteed per the delta list above** | Model may report a normal finish reason even when requesting a tool; check `hasToolCalls()`. |
| **Ollama** | Yes / Yes with supported runtime | **Not guaranteed per the delta list above** | Docs require Ollama ≥ 0.2.8 for tool calling and ≥ 0.4.6 for streaming tool calling; still depends on local model. |
| **Mistral AI** | Yes / Yes | **Not guaranteed per the delta list above** | Test per model and message type returned by the endpoint. |
| **Perplexity (OpenAI-proxy)** | **No** / Yes | Not applicable | Text streaming support does not mean tool calling can be used. |

**How to read the table:** “Yes / Yes” reflects **integration** capability, not a promise that every model in that provider can invoke multiple tools in one response. “Not guaranteed” means Spring AI 2.1 documentation **does not list that provider** among those emitting argument deltas; it does not claim the provider definitely lacks a similar feature. When switching models, run a capability test suite instead of hard-coding assumptions like “both tools always arrive in the same turn.”

Some providers offer specific options like `parallelToolCalls` (OpenAI) or `disableParallelToolUse` (Anthropic); support and defaults vary by API/model. Configure them only with compatibility evidence for the running endpoint, and test with real data. Even when a model returns multiple calls in one turn, **do not assume** Java tool callbacks execute concurrently or finish in the same order.

## 6. Streaming: Text, Argument Deltas, and Completed Calls

`ChatClient.stream().content()` returns a `Flux<String>` of **text** chunks; `stream().chatResponse()` returns a `Flux<ChatResponse>` so you can inspect metadata and message parts. In Spring AI 2.1, for providers that support argument streaming, each tool argument fragment is represented as a **partial** `ToolCallPart` (via `StreamingParts.isPartial(part)`). It carries ID, tool name, and an argument *fragment*, which may not yet be valid JSON.

Logical example as the model prepares to call `getPrice`:

```text
chunk 1: ToolCallPart(partial=true,  id=c1, name=getPrice, arguments="{\"sku\":")
chunk 2: ToolCallPart(partial=true,  id=c1, name=getPrice, arguments="\"SP-42\"}")
chunk 3: ToolCallPart(partial=false, id=c1, name=getPrice, arguments="{\"sku\":\"SP-42\"}")
```

The chunks only illustrate fragmentation; providers may split at different boundaries. Only **completed calls** are recognized by `getToolCalls()` / `hasToolCalls()` as execution requests. `ToolCallingManager` does not run on deltas, and `MessageAggregator` does not persist partial tool calls as real calls in memory. The model must emit a completed call after the fragments; never execute prematurely because a partial stream may be interrupted mid-way or lack data.

How to observe delta progress in a chat stream (placed in a service that already has `chatClient` and `ProductTools`):

```java
import org.springframework.ai.chat.messages.part.MessagePart;
import org.springframework.ai.chat.messages.part.ToolCallPart;
import org.springframework.ai.chat.messages.part.StreamingParts;
import reactor.core.publisher.Flux;

Flux<ChatResponse> chunks = chatClient.prompt()
    .user("Price and stock for SP-42?")
    .tools(productTools)
    .stream()
    .chatResponse();

return chunks.doOnNext(response -> {
    response.getResults().forEach(generation -> {
        for (MessagePart part : generation.getOutput().getParts()) {
            if (part instanceof ToolCallPart delta
                    && StreamingParts.isPartial(part)) {
                var call = delta.toolCall();
                // Emit only redacted progress events.
                progressSink.emit(call.id(), call.name());
                // call.arguments() here is ONLY A FRAGMENT, not complete JSON.
            }
        }
    });
});
```

`ChatResponse` and `progressSink` here are variables/objects provided by the service; `progressSink.emit(...)` is an **illustrative interface** for UI progress events, not a Spring AI API. In production, read progress from the server-returned stream, apply backpressure, and handle subscription cancellation; avoid calling `subscribe()` multiple times on one request as it can trigger **re-execution** on a cold `Flux`.

When `ToolCallingAdvisor` auto-orchestrates, **completed** tool calls are handled inside the loop and normally do not surface as raw tool call events to the outermost client; **partial deltas** may still pass through for progress display. If you need to observe individual tool results, retries, and turns for SSE output, place a monitoring `StreamAdvisor` inside the loop (order higher than `ToolCallingAdvisor.DEFAULT_ORDER`) or manually orchestrate with `ChatClientMessageAggregator`. Never treat “received delta” as “tool executed successfully.”

## 7. Matching Results Properly, Returning Directly, and Handling Errors

### 7.1. Each Tool Result Must Track Its Call ID

`ToolCallback` receives JSON arguments and returns result content; for `@Tool` methods, the return value is serialized to a string for the model by `ToolCallResultConverter` (using Jackson by default). `ToolCallingManager.executeToolCalls(...)` returns a `ToolExecutionResult` containing updated history: the assistant message requesting tool calls and the matching `ToolResponseMessage` entries. Never merge all results into an unlabeled text blob to send back to the model: doing so loses IDs, obscures per-tool errors, and can cause the model to swap prices/inventory.

Example business result convention:

```json
{
  "sku": "SP-42",
  "status": "OK",
  "priceVnd": 120000,
  "asOf": "2026-11-27T09:00:00+07:00"
}
```

Return meaningful data, bound payload size, strip secrets, and include units and timestamps; for high-risk requests, the service must verify permissions **before reading/writing**. The model *interprets* results; it is not an authorization authority.

### 7.2. `returnDirect` Alters the Result Flow

By default, tool results go **back to the model** so the model can write the final answer. When a tool declares `@Tool(returnDirect = true)`, the result can be returned **directly to the caller** and the loop stops without another generation turn.

```java
@Tool(description = "Return approved report data", returnDirect = true)
public String approvedReport(
        @ToolParam(description = "Report ID") String reportId) {
    return reportService.getAuthorizedReport(reportId);
}
```

**Common pitfall with multiple tool calls:** if the model requests **multiple** tools in the **same response**, `returnDirect` only takes effect when **all invoked tools** have `returnDirect = true`. If even one normal tool is included, all results are sent back to the model to continue. Therefore, do not rely on `returnDirect` on a single tool to guarantee immediate termination in multi-tool requests.

### 7.3. Errors and Limits

One tool can fail independently of others: invalid schema/arguments, unauthorized tool name, missing resource access, timeout, upstream failure, or missing data. `ToolExecutionExceptionProcessor` decides whether to turn the exception into a message for the model or throw it to the caller. By default in Spring AI 2.1, `RuntimeException` messages can be forwarded to the model; checked exceptions and `Error` are thrown. Setting `spring.ai.tools.throw-exception-on-error=true` propagates tool errors to the caller.

In production, avoid returning raw stack traces, tokens, SQL, or internal details in tool results. Standardize business errors such as `NOT_FOUND` / `FORBIDDEN` / `TEMPORARY_UNAVAILABLE`, log with `requestId` and `toolCallId`, configure timeouts, and retry only safe (idempotent) operations. With multiple tool calls, responses must distinguish success and failure for **each** call. Side-effecting tools such as placing orders, issuing refunds, or sending emails require verified identity, authorization, idempotency, and confirmation steps.

Spring AI 2.1 sets default limits of `40` calls per tool and `150` total calls **per user turn** (configured via `spring.ai.tools.limits.*`); limits protect against runaway loops, though you should still enforce time budgets, LLM turn caps, and cancellation at the application layer. When a limit is exceeded, whether an error is returned to the model or the loop stops depends on `on-limit-exceeded`. Within a multi-call batch, some tools may already have executed before the limit check triggers: design carefully to avoid re-running side-effecting actions.

## 8. When You Need Manual Orchestration with `ChatModel`

Calling `ChatModel` directly is useful when workflows require approvals, per-turn control, or custom orchestrator integration. You must **check `hasToolCalls()`, execute the full batch via `ToolCallingManager`, pass `conversationHistory()` into the next turn**, and handle `returnDirect()`. A logic skeleton (omitting cancellation, error mapping, and direct result rendering) looks like:

```java
ToolCallback[] callbacks = ToolCallbacks.from(productTools);
ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .build();
ToolCallingManager manager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt("Price and stock for SP-42?", options);

for (int round = 0; round < 8; round++) {
    ChatResponse response = chatModel.call(prompt);
    if (!response.hasToolCalls()) {
        return response.getResult().getOutput().getText();
    }
    ToolExecutionResult executed = manager.executeToolCalls(prompt, response);
    if (executed.returnDirect()) {
        // Return tool content directly according to application policy.
        return extractDirectToolResult(executed);
    }
    prompt = new Prompt(executed.conversationHistory(), options);
}
throw new IllegalStateException("Exceeded 8-round model call budget");
```

`extractDirectToolResult(...)` is an application-implemented helper. In production, handle `null` responses, exceptions, and input validation. Sample code does not replace real retry/audit policies. When **manually orchestrating streams**, aggregate chunks for **each turn** (e.g., via `MessageAggregator` for `ChatModel` or `ChatClientMessageAggregator` for `ChatClient`) **before** checking `hasToolCalls()`; never inspect individual deltas as a completed response.

**Default choice:** use `ChatClient` + `ToolCallingAdvisor` for most applications because it manages the loop and advisor composition. Drop down to manual orchestration only for specific business requirements that advisor configuration/hooks cannot satisfy.

## 9. How to Test a New Model's Capabilities

Test **actual runtime capabilities**, not just compilation or provider support matrices:

| Scenario | PASS criteria |
| --- | --- |
| Request needing only `getPrice` | Calls the right tool, valid schema, returns accurate result. |
| Needing independent `getPrice` and `getStock` | Whether batched or multi-turn, both results match their IDs and the answer does not swap values. |
| Second tool depends on first tool's output | Second tool receives the **real value** from the previous turn, not a fabricated value. |
| Streamed arguments split mid-JSON | UI shows progress only; no tool execution occurs on partial chunks. |
| Provider streams text only or skips argument deltas | Application still completes the request; UI does not hang waiting for delta events that never arrive. |
| Two tools, only one `returnDirect` | Results return to the model; loop does not stop prematurely. |
| Tool error / limit exceeded / unauthorized | Error is classified and logged; no secret leaks, no duplicate execution of side-effecting actions. |
| Switching from model A to model B | Meets business goals across `call()` and `stream()`; does not rely on raw finish reason strings. |

In particular, **finish reason** names differ across providers; Spring AI 2.1 provides `FinishReasonCategory` such as `COMPLETED`, `TOOL_CALL`, `TRUNCATED`, and `FILTERED`. Some providers (e.g., Gemini and Ollama) may return a normal finish reason alongside a tool call; therefore, when checking for tool call requests, use **`response.hasToolCalls()` on the aggregated response** rather than comparing the string `"tool_calls"`. On individual streaming chunks, the finish reason may not yet describe the final state of the entire turn.

### Practice Exercise

Build a price/inventory query API using two tools (`getPrice`, `getStock`) and one `ChatClient`. Run the same question suite against two models from different providers, recording: number of model rounds, tool calls per round, latency, presence of argument deltas, result handling, and behavior when hitting limits. Then simulate a failing tool and confirm the API still reflects **each tool's true status** without fabricating missing data.

## 10. Reference Documentation (Spring AI 2.1.0)

1. [Spring AI 2.1.0 GA — Release Announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): changes in message parts, streaming tool arguments, and finish reasons.
2. [Tool Calling — Spring AI Reference](https://docs.spring.io/spring-ai/reference/api/tools.html): advisor loop, `@Tool`, `ToolContext`, `returnDirect`, result conversion, errors, and limits.
3. [ToolCallingAdvisor — Spring AI Reference](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): streaming observation, application-controlled orchestration, and hooks.
4. [ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): manual execution principles and conversation history.
5. [Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): integration capability matrix.
6. [Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html) and [Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `.call()`/`.stream()`, changes from 1.x/2.0, stream parts, and finish reason normalization.

**Takeaway:** one turn can contain **multiple tool calls**, one task can require **multiple turns**, and one stream can contain **multiple deltas before any completed tool call**. Spring AI standardizes the orchestration framework; the application remains responsible for authorization, preserving call IDs, controlling side effects, and testing model/provider differences.
