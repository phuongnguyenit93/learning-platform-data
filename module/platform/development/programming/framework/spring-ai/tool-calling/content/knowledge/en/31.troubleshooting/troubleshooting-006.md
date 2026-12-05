# Missing Tool Response, Wrong ID, or Wrong Message Ordering

In Spring AI Tool Calling, the model does not execute Java methods itself. It emits a **tool-call request** with a name, arguments, and usually an ID; the application runs `ToolCallback` and sends a **tool response** back so the model can continue. If these two halves are separated, paired with the wrong ID, reordered, or a response is lost, the model provider may reject the request, or the model may continue with corrupted history.

This failure commonly surfaces as messages like "tool call has no corresponding tool response", "invalid tool_call_id", or "messages with role tool must follow an assistant message with tool_calls". Exact wording and HTTP status codes depend on the provider; **the root cause to diagnose is message history structure**, not simply JSON syntax errors or a missing tool in the registry.

This lesson belongs to the `SPRING_AI_TOOL_CALLING` module and focuses on Spring AI **2.1.0** with `@Tool`, `ToolCallback`, `ToolCallingAdvisor`, `ToolCallingManager`, `ToolContext`, `ChatModel`, and Session Memory. Spring AI 1.x/2.0.x branches differ in where the loop is orchestrated, and ID/role rules also vary by provider API. Review the message contract of your exact model and API before applying a patch.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish tool call ID, tool name, chat session ID, request/trace ID, and idempotency key.
- Recognize a valid message sequence when the model returns **one or more** tool calls.
- Diagnose missing responses, orphan responses, duplicate results, wrong ID/name, and wrong ordering.
- Understand why callback throws, timeouts, tool-call limits, incomplete streaming, or memory filters can break conversation structure.
- Use `ChatClient`/`ToolCallingAdvisor` to avoid assembling history manually when unnecessary.
- With low-level `ChatModel`, use `ToolCallingManager.executeToolCalls(...)` and `ToolExecutionResult.conversationHistory()` rather than assembling roles/tool IDs by hand.
- Write a validator to detect invalid assistant tool call – tool response pairs **before sending to the provider**.
- Understand pause/resume with `requiresConfirmation` in Spring AI 2.1.0 and why a closed pause must never be replayed.
- Preserve integrity across multi-chunk streaming, history compaction, or concurrent requests on the same session.
- Design regression tests for multiple tools, failures, resume, and session isolation.

## Core Contract: Every Call Must Have Its Corresponding Result

In chat APIs such as OpenAI Chat Completions, the typical sequence is:

~~~text
USER      "Weather in Hanoi and Da Nang?"
ASSISTANT tool_calls=[
            {id:"call_A", name:"getWeather", arguments:{"city":"Hanoi"}},
            {id:"call_B", name:"getWeather", arguments:{"city":"Da Nang"}}
          ]
TOOL      tool_call_id="call_A"  {"temperatureC":24}
TOOL      tool_call_id="call_B"  {"temperatureC":28}
ASSISTANT "Hanoi 24°C, Da Nang 28°C."
~~~

In Spring AI, both results can reside inside **one** `ToolResponseMessage` containing a list of `ToolResponse` items; the provider adapter translates it to the proper protocol structure.

~~~mermaid
sequenceDiagram
    participant U as User
    participant M as Chat Model
    participant A as Spring AI ToolCallingAdvisor
    participant T as ToolCallingManager
    participant S as Business service

    U->>A: Question
    A->>M: User + tool definitions
    M-->>A: Assistant call_A and call_B
    A->>T: executeToolCalls
    T->>S: getWeather(Hanoi)
    S-->>T: Result A
    T->>S: getWeather(Da Nang)
    S-->>T: Result B
    T-->>A: Tool responses A, B
    A->>M: Assistant call_A/B + tool results A/B
    M-->>A: Final answer
    A-->>U: Answer
~~~

Key invariants within a batch:

1. Each tool response must reference the **exact call ID** the model emitted in the preceding assistant message.
2. When an assistant message contains multiple tool calls, every call must be handled **completely**, including policy rejections or errors.
3. Do not insert a new user/system/assistant message between a batch of tool calls and its remaining results, unless a specific protocol explicitly allows a pause/continuation state.
4. A single call must not emit two results with the same ID inside the same batch.
5. Never fabricate a tool response pointing to an ID the model never requested.
6. Never drop the assistant tool-call message while keeping only the tool responses.

**Exact ordering and packaging depend on the provider.** In Spring AI, one `ToolResponseMessage` may hold multiple results; in other APIs, each may be a separate `role=tool` message. What is universal is integrity and pairing between requests and results.

## What Is Each ID Used For?

| Identifier | Created / Held By | Purpose | Can It Replace Tool Call ID? |
|---|---|---|---|
| Tool name (`getWeather`) | Registered by application | Select callback to execute | No, because one tool may be called multiple times |
| Tool call ID (`call_A`) | Model / provider | Pair one invocation with its response | No |
| Tool response ID / `tool_call_id` | Application replying to original call | Reference the call being answered | Must match call ID |
| Chat session / conversation ID | Application / memory | Manage multi-turn history | No |
| Trace / request ID | Observability / backend | Track request across layers | No |
| Operation / idempotency key | Business service | Prevent duplicate side effects | No |

Two tool calls with the **same name** are still two distinct instances. For instance, two `getWeather` calls for different cities must get separate responses bound to `call_A` and `call_B`. Never key a map by tool name:

~~~text
WRONG: map["getWeather"] = latestResult
RIGHT: map["call_A"] = HanoiResult; map["call_B"] = DaNangResult
~~~

A model-generated tool call ID is also **not** a business idempotency key. When retrying an action such as a refund, the model may emit a new call ID for the same operation. Idempotency must be protected by the business-orchestrating service using a trusted operation ID.

### OpenAI Chat Completions and Responses API Use Different Fields

For example, Chat Completions uses `tool_calls[].id` and `role:"tool"` with a matching `tool_call_id`. The Responses API can use output items with `type:"function_call"` and `call_id`, then send `type:"function_call_output"` referencing the same `call_id`; continuation via `previous_response_id` or input replay also differs.

Do not copy raw Chat Completions wire formats into the Responses API. Spring AI uses the `AssistantMessage.ToolCall` and `ToolResponseMessage.ToolResponse` abstractions; provider adapters handle mapping. If the application calls provider HTTP endpoints directly, strictly follow that specific API's contract.

## Common Error Matrix

| Symptom | Corrupted History | Common Causes |
|---|---|---|
| "Missing tool response" | Call present without result | Callback error, timeout, unresolved pause, message lost in store |
| "Unknown tool_call_id" | Result points to ID absent from preceding call | Generated new ID, mismatched batch, used stale result |
| "Duplicate tool response" | Two results with same call ID | Retry wrote history twice, two workers appended concurrently |
| "Tool message before assistant tool_calls" | Result precedes request | Wrong timestamp sort, unaggregated streaming, serializer ordering |
| "User message while tool outstanding" | New user turn inserted before batch completed | Session concurrency, abandoned pause |
| "Assistant tool call appears alone after truncation" | History trimmed away tool results | Broken memory window/summary/compaction |
| "Orphan tool result after truncation" | Kept TOOL message, dropped ASSISTANT call | Wrong message-type filter |
| "Tool not found" | Tool name has no matching callback | Catalog/resolver issue; distinct from ID error |
| "JSON arguments invalid" | Arguments failed parsing/schema | Conversion/validation; can cause missing result if unhandled |
| "Provider rejects stream continuation" | Sent raw deltas instead of assembled call | Broken streaming handling |

Distinguish **tool selection errors** (model requests an unregistered tool), **tool execution errors** (callback throws), and **message integrity errors** (mismatched or missing responses in history). One issue can trigger another, yet their fixes differ.

## Analyzing Three Typical Broken Histories

### Error 1 — Missing Result for One Call in a Batch

~~~text
ASSISTANT tool_calls=[call_A:getWeather, call_B:getWeather]
TOOL      call_A -> {"temperatureC":24}
USER      "What about tomorrow?"
~~~

`call_B` remains unanswered. When a provider requires a complete batch, sending another user message at this point is rejected. Never fix this by deleting `call_B` from an assistant message the model already emitted and saved, as that distorts history and audits.

**Proper fix:** complete call B if safe; if B fails and the protocol permits error content, return a tool response **with the matching ID** and a structured error status. If awaiting approval, follow the proper pause/resume flow or close the pause with an explicit denial decision; never fabricate that the tool ran.

### Error 2 — Response Uses a Different ID Than the Model Provided

~~~text
ASSISTANT tool_calls=[call_A:getWeather]
TOOL      tool_call_id="new-uuid-abc" -> {"temperatureC":24}
~~~

Some orchestration code calls `UUID.randomUUID()` per response. This is wrong because the response must reference `call_A`. Request/tracing IDs can be newly generated, but must live in separate metadata.

**Fix:** take the exact ID from `AssistantMessage.ToolCall.id()` and pass it into the response. Never "rewrite" the original message ID after the provider emitted it. For providers that omit IDs or emit duplicate IDs, rely on supported adapter/provider-specific handling rather than guessing.

### Error 3 — Memory Splits Paired Messages

~~~text
BEFORE:
  USER        "Look up order"
  ASSISTANT   tool_calls=[call_A:getOrder]
  TOOL        call_A -> {"status":"SHIPPED"}
  ASSISTANT   "Shipped."

AFTER bad trimming:
  TOOL        call_A -> {"status":"SHIPPED"}
  ASSISTANT   "Shipped."
~~~

A custom memory advisor might slice the "last 5 messages" with `subList` without respecting turn boundaries. The cut can land right between an assistant tool call and its tool response, creating an orphan result.

**Fix:** trim by **turn** or complete closed call/response pairs; Spring AI 2.1.0 provides `EventFilter.lastN(n)` respecting turn boundaries and `SessionMemoryAdvisor`'s read guard. Do not treat `lastN(n)` as a strict raw message count.

## Tool Error Handling Principle: Responses Must Be Honest

When a callback fails, never casually return `{"status":"SUCCESS"}` just to pad the message count. If the framework/configuration converts exceptions into tool error results, return a concise structured payload, such as:

~~~json
{
  "status": "FAILED",
  "errorCode": "UPSTREAM_TIMEOUT",
  "retryable": true,
  "operationId": "op-7",
  "sideEffectState": "UNKNOWN"
}
~~~

`UNKNOWN` is critical for write tools: a timeout does not prove the provider **did not** commit. Reconcile via the operation/idempotency key before retrying. Never set `retryable=true` on authorization errors, validation errors, or operations that risk duplication without idempotency.

A successful `void` tool still needs a result per the provider contract, such as `"completed"` or a safe status JSON; "no return value" does not mean omitting the tool response. With Spring AI's `ToolExecutionExceptionProcessor` policy, configure explicitly whether errors become model content or throw out to the caller; if throwing stops the loop, persisted history may remain pending and require session-layer handling.

## Why Not Orchestrate the Loop Manually If `ChatClient` Already Does It?

In **Spring AI 2.x**, `ChatClient` is built to run the tool-calling loop via the default `ToolCallingAdvisor`. It receives tool calls from the model, asks `ToolCallingManager` to execute them, takes `ToolExecutionResult.conversationHistory()`, and builds the prompt for the next iteration. Using the right abstraction lowers the risk of mis-assembling `AssistantMessage` and `ToolResponseMessage`.

Example:

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;

@Component
public class WeatherTools {

    private final WeatherService weatherService;

    public WeatherTools(WeatherService weatherService) {
        this.weatherService = weatherService;
    }

    @Tool(description = "Read weather by city")
    public WeatherSummary getWeather(String city, ToolContext ctx) {
        // weatherService checks quota and calls upstream.
        return weatherService.find(city);
    }
}

// ChatClient auto-registers ToolCallingAdvisor in Spring AI 2.x.
String answer = ChatClient.builder(chatModel).build()
        .prompt()
        .user("Weather in Hanoi and Da Nang?")
        .tools(weatherTools)
        .toolContext(Map.of("requestId", requestId))
        .call()
        .content();
~~~

`weatherTools`, `chatModel`, and `requestId` are application-supplied objects/values; `WeatherService` and `WeatherSummary` are illustrative business services/DTOs. In production, scope tool catalogs to user permissions and never let the model supply backend identities or tokens.

**Never** let `ToolCallingAdvisor` auto-execute and then grab tool calls in an outer loop to execute them a second time. Running two orchestration loops causes duplicate results, wasted tokens, or duplicate side effects. Spring AI 2.x enforces "one `ToolAdvisor` in the chain," yet an external custom orchestrator can still introduce double execution.

### When Using `ChatModel` Directly

`ChatModel.call(prompt)` in Spring AI 2.x returns only the model response—it **does not execute tools automatically**. On the low-level path, the application itself must invoke the manager and feed full history back to the model.

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.support.ToolCallbacks;

var manager = ToolCallingManager.builder().build();
var callbacks = ToolCallbacks.from(weatherTools);
var options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

Prompt prompt = new Prompt(
        "Weather in Hanoi and Da Nang?", options
);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult execution =
            manager.executeToolCalls(prompt, response);

    if (execution.returnDirect()) {
        // Return result directly to caller without another model call.
        break;
    }

    prompt = new Prompt(execution.conversationHistory(), options);
    response = chatModel.call(prompt);
}
~~~

`manager.executeToolCalls(...)` builds history containing the assistant tool-call request and matching tool responses. Reuse `execution.conversationHistory()` rather than manually assembling string messages.

Production applications also need turn limits, deadlines, retries, permission checks, error classification, and handling for `returnDirect`/confirmation/limits. The snippet illustrates **proper history chaining**, not full production orchestration.

### Key Change From 1.x to 2.x

Spring AI 1.x placed an internal tool execution loop inside `ChatModel` in many integrations; Spring AI 2.x moved that responsibility to `ChatClient`'s `ToolCallingAdvisor`. If you upgrade while still assuming `ChatModel` executes callbacks itself, tool calls can remain stranded without tool responses. Never copy 1.x handling into 2.x without checking lifecycle differences.

## Java Validator: Detect Broken History Integrity

If an application assembles conversation history itself, verify invariants before calling the provider. The example below targets profiles **requiring non-empty, unique tool call IDs within each batch** (such as Chat Completions). Some providers omit IDs or reuse IDs: use a dedicated adapter rather than applying this rule mechanically.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public final class ToolMessageIntegrityValidator {

    public void validate(List<Message> messages) {
        Map<String, String> pending = new LinkedHashMap<>();

        for (int i = 0; i < messages.size(); i++) {
            Message message = messages.get(i);

            if (message instanceof AssistantMessage assistant) {
                requireClosed(pending, i, "assistant");

                for (AssistantMessage.ToolCall call
                        : assistant.getToolCalls()) {
                    String id = call.id();

                    if (id == null || id.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing call ID at message " + i
                        );
                    }
                    if (call.name() == null || call.name().isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing tool name at message " + i
                        );
                    }
                    if (pending.putIfAbsent(id, call.name()) != null) {
                        throw new IllegalArgumentException(
                                "Duplicate call ID: " + id
                        );
                    }
                }
                continue;
            }

            if (message instanceof ToolResponseMessage result) {
                if (pending.isEmpty()) {
                    throw new IllegalArgumentException(
                            "Orphan tool response at message " + i
                    );
                }

                for (ToolResponseMessage.ToolResponse response
                        : result.getResponses()) {
                    String expected = pending.remove(response.id());

                    if (expected == null) {
                        throw new IllegalArgumentException(
                                "Unknown or duplicate result ID: "
                                        + response.id()
                        );
                    }
                    if (!expected.equals(response.name())) {
                        throw new IllegalArgumentException(
                                "Tool name mismatch for ID: "
                                        + response.id()
                        );
                    }
                }
                continue;
            }

            // USER / SYSTEM / other message cannot interrupt
            // an unresolved batch in this provider profile.
            requireClosed(pending, i, "other message");
        }

        requireClosed(pending, messages.size(), "end of history");
    }

    private static void requireClosed(
            Map<String, String> pending,
            int index,
            String next) {
        if (!pending.isEmpty()) {
            throw new IllegalArgumentException(
                    "Unanswered calls before " + next
                            + " at index " + index
                            + ": " + pending.keySet()
            );
        }
    }
}
~~~

This validator intentionally **fails closed**:

- `pending` keys by ID, not tool name.
- `putIfAbsent` catches two calls sharing an ID inside one assistant response.
- `remove` catches results outside the batch or returned twice.
- One or multiple consecutive `ToolResponseMessage` objects are allowed as long as results for every call appear before any unrelated message.
- It does not enforce network completion order; if a provider requires a strict sequence, add that rule in the provider profile.
- Never run this validator on an incomplete stream, where pending results are temporarily normal.

Spring AI 2.1.0 exposes `ToolResponseMessage.getResponses()` as a text view; for media results or error flags, `getResults()`/`ToolResultPart` carries fuller detail. This ID validator does not replace schema validation, permissions, business reconciliation, or idempotency.

### Fixture Constructing Real Spring AI 2.1 Messages

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

AssistantMessage calls = AssistantMessage.builder()
        .toolCalls(List.of(
                new AssistantMessage.ToolCall(
                        "call_A", "function",
                        "getWeather", "{\"city\":\"Hanoi\"}"
                ),
                new AssistantMessage.ToolCall(
                        "call_B", "function",
                        "getWeather", "{\"city\":\"Da Nang\"}"
                )
        ))
        .build();

ToolResponseMessage answers = ToolResponseMessage.builder()
        .responses(List.of(
                new ToolResponseMessage.ToolResponse(
                        "call_A", "getWeather",
                        "{\"temperatureC\":24}"
                ),
                new ToolResponseMessage.ToolResponse(
                        "call_B", "getWeather",
                        "{\"temperatureC\":28}"
                )
        ))
        .build();

List<Message> history = List.of(
        new UserMessage("Weather in Hanoi and Da Nang?"),
        calls,
        answers,
        new AssistantMessage("Hanoi 24°C, Da Nang 28°C.")
);

new ToolMessageIntegrityValidator().validate(history);
~~~

The `AssistantMessage.ToolCall(id, type, name, arguments)` and `ToolResponseMessage.ToolResponse(id, name, responseData)` constructors follow the Spring AI 2.1.0 Javadoc API. Provider adapters convert these Spring AI messages into concrete wire formats.

### Negative Test Cases

~~~java
@Test
void missingResponseMustFail() {
    List<Message> history = List.of(
            new UserMessage("Lookup"),
            proposedWithTwoCalls(),
            result("call_A", "getWeather", "{\"ok\":true}")
    );

    assertThatThrownBy(() -> validator.validate(history))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Unanswered calls");
}

@Test
void wrongIdMustFail() {
    List<Message> history = List.of(
            new UserMessage("Lookup"),
            proposedWithOneCall("call_A", "getWeather"),
            result("call_X", "getWeather", "{\"ok\":true}")
    );

    assertThatThrownBy(() -> validator.validate(history))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Unknown");
}

@Test
void resultBeforeCallMustFail() {
    List<Message> history = List.of(
            new UserMessage("Lookup"),
            result("call_A", "getWeather", "{\"ok\":true}"),
            proposedWithOneCall("call_A", "getWeather")
    );

    assertThatThrownBy(() -> validator.validate(history))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Orphan");
}

@Test
void duplicateResultMustFail() {
    List<Message> history = List.of(
            new UserMessage("Lookup"),
            proposedWithOneCall("call_A", "getWeather"),
            ToolResponseMessage.builder()
                    .responses(List.of(
                            new ToolResponseMessage.ToolResponse(
                                    "call_A", "getWeather", "OK"
                            ),
                            new ToolResponseMessage.ToolResponse(
                                    "call_A", "getWeather", "OK"
                            )
                    ))
                    .build()
    );

    assertThatThrownBy(() -> validator.validate(history))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("duplicate");
}
~~~

`validator` is a `ToolMessageIntegrityValidator` instance. `proposedWithTwoCalls()` and `proposedWithOneCall(...)` are fixture helpers built using the builder above; `result(...)` can be implemented as:

~~~java
static ToolResponseMessage result(
        String id, String name, String data) {
    return ToolResponseMessage.builder()
            .responses(List.of(
                    new ToolResponseMessage.ToolResponse(id, name, data)
            ))
            .build();
}
~~~

Add tests for responses with a matching ID but **different name**, two calls with duplicate IDs, responses duplicated across two `ToolResponseMessage` objects, `null`/blank IDs, and a user message interrupting an unresolved batch.

### Never Auto-"Repair" a Batch With Unverified Data

Never copy an old callback result onto a current ID just to make the validator pass. A stale result could belong to another resource or tenant. When recovering from an incident, use only real results recorded for that exact call/operation with clear provenance; for side effects, verify source-system state before deciding whether to complete or retry.

## Streaming: An Incomplete Tool Call Is Not Ready to Execute

When streaming, responses can arrive incrementally:

~~~text
CHUNK 1: index=0, id=call_A, name=getWeather, arguments="{\"city\":"
CHUNK 2: index=0, arguments="\"Ha"
CHUNK 3: index=0, arguments="noi\"}"
END: complete assistant tool-call message
~~~

Some providers send the ID, name, or call type only in the first chunk, while subsequent chunks deliver argument fragments. If an application invokes the tool right on chunk 1, errors occur:

- Arguments are unclosed JSON.
- Other calls in the same response have not finished streaming yet.
- The application records a tool response before the assistant tool-call message is complete.
- IDs/results get mis-paired if joined by arrival order instead of index/call ID.
- Stream cancellation mid-flight leaves a partial batch.

**Rule:** in a custom loop, aggregate the full response per provider contract, confirm iteration completion, and only then invoke `ToolCallingManager.executeToolCalls(...)`. Never turn each chunk into an independent history message.

Single-iteration example per low-level `ChatModel` documentation:

~~~java
AtomicReference<ChatResponse> aggregated = new AtomicReference<>();

new MessageAggregator().aggregate(
        chatModel.stream(prompt)
                .doOnNext(chunk -> forwardToSse(chunk)),
        aggregated::set
).blockLast();

ChatResponse complete = aggregated.get();

if (complete == null) {
    throw new IllegalStateException("Stream ended without response");
}

if (complete.hasToolCalls()) {
    ToolExecutionResult result =
            toolCallingManager.executeToolCalls(prompt, complete);

    if (!result.returnDirect()) {
        prompt = new Prompt(
                result.conversationHistory(), chatOptions
        );
    }
}
~~~

This snippet illustrates **one turn**, not a full `while` loop. Import `MessageAggregator`, `ChatResponse`, and `ToolExecutionResult` from your Spring AI BOM; `forwardToSse` is an application method. Unless you have specialized needs, use `ChatClient.stream()` so `ToolCallingAdvisor` manages the lifecycle.

When a stream fails before aggregation, never return "success" for a call ID glimpsed in chunk 1. For tools already launched downstream before the connection dropped, status may be `UNKNOWN`: run business reconciliation.

## Session Memory 2.1.0: Protecting Call/Result Pairs

When history persists across multiple requests, a tool call can become orphaned after filtering, trimming, or concurrent writes. Spring AI **2.1.0** includes specific protections:

- `EventFilter.lastN(n)` preserves **whole turns**, expanding the window back to the start of a turn if a slice falls mid-turn.
- `SessionMemoryAdvisor` includes a **read guard**: an assistant tool call missing immediate corresponding tool messages, or a tool result lacking a preceding call, is omitted from the **prompt view** with a `WARN` log.
- `SessionMemoryAdvisor`/`SessionTurnAdvisor` ensure tool-call/tool-response messages persist per the session lifecycle, including when a loop ends without another model round (such as return-direct or tool-call limits).
- When a new user turn arrives while the previous turn still has open calls, `SessionTurnAdvisor` can insert `UNANSWERED_TOOL_RESULT` meaning "No result was recorded for this tool call." so history no longer holds unanswered calls.

This is a **prompt-protection mechanism**, not a guarantee that side effects never occurred. If a failure happened after a payment committed but before the result persisted to the session, the neutral marker only means the session **has no recorded result**. Reconcile the payment/ledger by operation ID.

### Why Can `lastN(3)` Return More Than Three Events?

~~~text
LOG:
  USER       U1
  ASSISTANT  A1
  USER       U2
  ASSISTANT  tool call_A
  TOOL       result_A
  ASSISTANT  answer_A

EventFilter.lastN(3) => typically expands back to U2
to avoid splitting tool-call/result from the turn's question.
~~~

Thus `lastN(n)` is a turn-expanded window, **not a strict count of n**. If your application implements custom trimming, cut only at closed-turn boundaries. Never delete individual tool messages to save tokens.

### Read Guard Also Has Limits

Do not rely on the read guard to "clean up" corrupted underlying storage and declare everything fine. It merely selects a safer view to send to the model and logs a warning. If tool responses are lost or duplicated in the repository, diagnose the application's persistence, retry, and concurrency paths.

Subtle edge cases:

- Two concurrent requests hit the same session. The second request sees the first request's in-flight call as abandoned, appends a neutral result, and then the real result arrives, creating **two responses for one call**.
- Pending confirmation is ignored and the user sends a new input. The session closes pending calls with a neutral result; later, the client submits the old approval, producing duplicate outcomes.
- Only **part** of a batch's results are sent during resume. Read guard may drop the call and incomplete tool results from the prompt.
- A custom memory filter hides `MessageType.TOOL` while leaving assistant tool calls in the view.

**Core solution:** serialize/lock requests per session; persist trusted pause state, process complete batches, and reject resumes after a pause is closed.

## Pause/Resume With `requiresConfirmation`: An Easy Place to Misalign IDs

Starting in Spring AI **2.1.0**, a `@Tool(requiresConfirmation = true)` tool can pause the loop before running a batch. `ToolCallingManager` inspects all calls in the assistant response; if any call requires approval, **none of the calls in that response execute before a decision**.

The application receives the paused `ChatResponse`, extracts the pending calls, and obtains a decision from an authorized reviewer. On resume, pass the **exact saved paused reply** to `ToolCallingManager.executeToolCalls(prompt, reply, decisions)`, never a fabricated assistant message with new IDs.

Example:

~~~java
ChatResponse paused = chatClient.prompt()
        .user("Book flight VX205")
        .call()
        .chatResponse();

List<String> awaiting =
        ToolCallDecisions.awaitingDecision(paused);

if (!awaiting.isEmpty()) {
    AssistantMessage assistant =
            paused.getResult().getOutput();

    List<String> keys =
            ToolCallDecisions.toolCallKeys(assistant);

    // Display tool names, arguments, keys to an authorized reviewer.
    // Persist the paused response in a tamper-resistant server-side store.
    // Proceed only once valid decisions are recorded.
}
~~~

If a reply has three calls, `decisions` must cover **all three calls**, even those not requiring approval. If one call is denied, the manager generates a denial message with that exact call's ID instead of running the callback, keeping the batch complete.

### Blank or Duplicate IDs: Follow Only the Supported Contract

Spring AI 2.1.0's confirmation docs specify that `ToolCallDecisions.toolCallKeys(...)` uses the call ID when valid, falling back to **position** in the paused reply such as `#0`, `#1` as the **decision key** when providers omit or duplicate call IDs.

This **does not mean** you can send a wire response to the provider with `tool_call_id="#0"`. Positional keys are strictly **internal** confirmation decision keys, while the reply and tool results still carry whatever IDs the model provided. Preserve the original reply and let the provider adapter handle wire translation.

When persisting pause state:

- Store the original reply in a server-side store users cannot tamper with.
- Record version, session, operation ID, and approval policy.
- Keep the **exact same call order** when resolving positional keys.
- Never accept tool call arguments or approval decisions from a client and execute directly without verification.
- Mark the pause "resolved" so resume runs **at most once**; write tools still need idempotency.
- If the user sends a new turn and closes the pause, forbid resuming it.

### Memory Outside the Loop Can Lose Pre-Pause History

A turn might read data via tool A in round 1, then pause on tool B. If the memory advisor sits **outside** the tool loop, earlier rounds may live only in the advisor's internal history and be missing from the resume request. The model can lose the data from A it just relied on to pick B.

If your app needs multi-round pause/resume, place the memory advisor **inside** the tool loop or use Spring AI 2.1.0 Session Memory to persist intermediate tool calls/results. Also verify the repository preserves message parts and IDs. Never "fix" missing history by copying tool result A without its matching assistant call A.

## Avoid Replays and Duplicate Side Effects While Repairing History

Fixing a protocol gap must never trigger a second side effect. Consider:

~~~text
T0: ASSISTANT call_A = createRefund(op-7)
T1: callback sends request to payment provider
T2: payment provider COMMITTED refund RF-9001
T3: callback loses network, fails to persist tool response
T4: system detects missing response
~~~

At T4, calling `createRefund` again with a new operation ID is **wrong**. The refund may already have succeeded. Safe recovery:

1. Query the transaction using the original operation ID / idempotency key.
2. If confirmed committed, build an **honest result** referencing the authoritative state and recorded call ID.
3. If uncertain, return `UNKNOWN`/`RECONCILIATION_REQUIRED`—never claim definite failure or success.
4. If confirmed uncommitted and retry is allowed, reuse the same operation ID / idempotency key.
5. Update the session atomically so old and new results never coexist.

Tool call IDs pair protocol messages; they are **not** idempotency keys. Authorization and approval must still be verified by the service at decision time.

## Production Troubleshooting Runbook

When a provider reports missing or mismatched tool responses, do not randomly delete messages. Follow this procedure:

1. **Scope:** did the failure originate in the Spring AI adapter, HTTP provider, MCP server, or session repository? Record HTTP status, error code, and provider/BOM versions.
2. **Identify the turn:** session ID, request ID, model iteration, trace ID. Never use a user-facing display ID as a security principal.
3. **Collect safe message structure:** role, tool-call/result counts, call IDs, tool names, positions, and argument/result checksums. Never log raw PII.
4. **Locate the open batch:** which assistant message has calls lacking complete immediate tool responses?
5. **Inspect IDs:** duplicate/blank IDs, result IDs outside the batch, name mismatches, stale results.
6. **Inspect ordering:** did a user/system/assistant message intrude before the batch closed? Did a tool response precede its assistant call?
7. **Check failure causes:** callback exception, timeout, limits, `returnDirect`, confirmation pause, or stream cancellation?
8. **Inspect memory:** did trimming, compaction, or filtering drop half a pair, or did two writers overwrite each other?
9. **Verify side effects:** for write tools, reconcile transactions before fabricating results or retrying.
10. **Recover safely:** use official manager/session APIs; never invent IDs or fake success results. Re-run the validator and regression tests afterward.

### Log Enough to Trace Without Exposing Data

An observability event can include:

~~~json
{
  "traceId": "tr-1024",
  "sessionIdHash": "hashed-session",
  "round": 3,
  "messageIndex": 7,
  "toolName": "createRefund",
  "callId": "call_A",
  "phase": "TOOL_RESULT_APPENDED",
  "resultBytes": 124,
  "status": "RECORDED",
  "operationIdHash": "hashed-operation"
}
~~~

Do not log raw JSON arguments, tool results, access tokens, account numbers, or sensitive content by default. For telemetry, hash/sanitize IDs per policy, keep cardinality low, and enforce retention.

If enabling `logging.level.org.springframework.ai=DEBUG` during an investigation, review log scope, duration, and redaction before using it in production. Spring AI observability omits arguments and results by default to reduce leakage risk.

## Layered Regression Tests

| Test | Pass Condition |
|---|---|
| One call, one result | ID and tool name match |
| Multiple calls, same name | Each call gets its own ID/result |
| Missing second result | Validator rejects before calling provider |
| Result points to unknown ID | Validator rejects |
| Two responses with same ID | Validator rejects |
| Tool result precedes assistant call | Validator rejects |
| User turn interrupts open batch | Rejected or handled via proper pause flow |
| Callback throws | Clear error policy; no fake success |
| Timeout after commit | Reconciled; no duplicate refund |
| Streamed tool arguments in chunks | Executes only after full aggregation |
| Stream cancelled | Partial call never promoted to completed |
| Memory window cuts mid-turn | Active view stays valid or guard drops cleanly |
| Concurrent requests on same session | Application lock/serialization prevents interleaving |
| Confirmation allow/deny | Complete decisions across all call IDs |
| Second pause resume | Blocked or idempotent |
| Wrong tenant | Zero side effects and zero data leakage |
| `ReturnDirect` | Does not force another model round after valid termination |
| Call limit | Partial results and metadata preserved |

### Fake Model Integration Test

With a Spring AI `ChatModel` test double, script the sequence:

1. Round 1 returns an assistant message containing two `ToolCall` items.
2. Tool A succeeds and tool B returns a policy-compliant error.
3. Round 2 receives history containing both responses with matching IDs.
4. The model produces a verified answer.
5. Assert each callback ran once (barring policy-configured retries).
6. Assert no lost IDs, no duplicate messages, and intact `ToolContext`.

Add a streaming case splitting arguments across multiple chunks. Run this through `ChatClient` to verify `ToolCallingAdvisor`, not merely calling business methods directly. For low-level `ChatModel`, test `manager.executeToolCalls(...)` and inspect `result.conversationHistory()`.

### Session Integration Test

Use a session repository test:

- Seed one turn with tool call + result and call `EventFilter.lastN(1)`; verify the view does not split the pair.
- Seed an orphan tool result and verify the read guard warns and drops it from the prompt.
- Seed a paused call; send a new user input to verify the neutral unanswered result matches semantics.
- Verify that resuming after a new user turn is blocked by the application workflow.
- Send two concurrent requests to the same session and verify locking/serialization.
- Test service idempotency invariants when a result persists late.

**Never** run real write tools against production accounts to test missing responses; use a sandbox/test database with state assertions.

## Pitfalls to Avoid

- **Treating tool name as tool call ID:** a single tool can be called multiple times in one response.
- **Generating a fresh UUID as response ID:** the ID must reference the model's matching call.
- **Returning results only for succeeded calls:** failed or denied calls also need policy-compliant responses or proper loop termination.
- **Dropping the response because a tool returns `void`:** invalid for providers requiring results.
- **Executing streaming deltas immediately:** arguments and batches are still incomplete.
- **Dropping assistant calls while keeping tool results during compaction:** creates orphan results.
- **Disabling `ToolCallingAdvisor` history without replacement memory:** model loses prior round outputs.
- **Running two concurrent requests on the same session:** causes interleaved writes or duplicate results.
- **Using positional decision key `#0` as wire `tool_call_id`:** it is strictly an internal confirmation key.
- **Assuming a tool never ran because `SessionTurnAdvisor` wrote a neutral marker:** the ledger may already have committed.
- **Using call ID as an idempotency key:** retries generate new call IDs for the same business operation.
- **Assuming only the prompt needs fixing:** ID/ordering errors stem from message contracts and application orchestration.
- **Confusing Chat Completions with the Responses API:** their wire formats and continuation mechanics differ.

## Pre-Release Checklist

- [ ] Know the exact provider/API and its role/ID/ordering rules.
- [ ] Every assistant tool call pairs with the exact matching result ID.
- [ ] Multi-call batches are handled completely.
- [ ] No orphan responses, duplicate responses, or messages intruding into open batches.
- [ ] On `ChatClient`, a single `ToolCallingAdvisor` owns the orchestration loop.
- [ ] On direct `ChatModel`, use `ToolCallingManager` and `conversationHistory()`.
- [ ] Streaming executes only after full aggregated responses arrive.
- [ ] Memory filtering/compaction preserves turn boundaries and call/result pairs.
- [ ] Requests sharing a session are serialized without concurrent writes.
- [ ] Pause/resume uses the stored reply, complete decisions, and trusted approvers.
- [ ] Pauses closed by new user turns cannot be resumed.
- [ ] Never fabricate success results on errors/timeouts; reconcile side effects.
- [ ] Write tools enforce dedicated operation IDs / idempotency keys.
- [ ] Traces log only safe metadata with correlation IDs.
- [ ] Unit/integration tests cover missing, wrong, duplicate, ordering, and recovery paths.
- [ ] Tool permissions are never broadened while recovering broken message histories.

## Key Takeaways

Successful Tool Calling is more than invoking the right Java method. The model emits an **assistant tool call**, the application executes it, and it must attach **tool responses with matching IDs, complete batches, and valid ordering** before the model continues. Missing responses, wrong IDs, and ordering errors live primarily at the orchestration, streaming, and session history boundaries.

In Spring AI 2.x, prefer `ChatClient` with `ToolCallingAdvisor`; if using lower-level `ChatModel`, reuse `ToolExecutionResult.conversationHistory()`. Session Memory 2.1.0 protects the active view and records neutral results for abandoned pending calls, yet does not verify side effects itself: for write tools, always reconcile against the business source of truth and enforce idempotency.

## References

- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling / Manual Loop](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1.0 — Session ChatClient Integration / Tool-call Integrity](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Session Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html)
- [Spring AI 2.1.0 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1.x Javadoc — AssistantMessage.ToolCall](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html)
- [Spring AI 2.1.x Javadoc — ToolResponseMessage.ToolResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.ToolResponse.html)
- [OpenAI API — Function Calling (Chat Completions vs Responses)](https://developers.openai.com/api/docs/guides/function-calling)
