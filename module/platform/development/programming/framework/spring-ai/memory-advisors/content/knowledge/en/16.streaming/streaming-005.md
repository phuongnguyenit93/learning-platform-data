# Distinguishing Content Sent to the User from Persisted Responses

In an application using `ChatClient.stream()`, users can watch the assistant type word by word as the model generates it. However, seeing **"Hello, I can help..."** on screen does not mean that line has been written to `ChatMemoryRepository`, and conversely, there are cases where the system finishes saving the response while the browser only received a portion of it.

This lesson belongs to the **Streaming** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its focus is identifying **the boundary between model-emitted responses, data traversing the HTTP stream, data the user actually observes, and records saved by a Memory Advisor**. We will see how `MessageChatMemoryAdvisor` collaborates with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient`; test completion, disconnect, mid-stream error, and retry scenarios; and review controls needed when using `VectorStoreChatMemoryAdvisor`, tool calling, and Session Memory 2.1.

> **Version scope:** Coverage of `MessageChatMemoryAdvisor` is based on Spring AI 2.0/2.1. Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked *deprecated* and scheduled for removal in 3.0.0; the new direction is **Session Memory**. When evaluating when a response is persisted, verify against your application's **exact dependencies and Advisor chain**; never assume every version or custom Advisor persists at the exact same moment.

## 1. Four Distinct Events in a Streaming Call

A stream can pass through the following milestones:

1. **Model emits a delta:** the provider sends part of an `AssistantMessage`, e.g., `"Hel"`.
2. **Backend emits the delta onto HTTP/SSE:** a piece of content passes through `Flux` and the framework writes it to the network.
3. **Client receives and renders:** the browser/app processes the incoming payload and appends it in the UI.
4. **Repository persists the response:** `MessageChatMemoryAdvisor` or another component saves the **aggregated `AssistantMessage`** into `ChatMemory`.

These do not necessarily happen simultaneously.

| Signal | What it proves | What it does **not** prove |
| --- | --- | --- |
| Model emits a `ChatResponse` chunk | The model generated part of the output. | The browser received it or memory saved it. |
| `Flux.doOnNext` runs on backend | The Publisher passed an item to the next subscriber. | Bytes definitely reached the client over the network. |
| Server writes an SSE frame | The HTTP layer started sending the frame. | The browser rendered it or the user read it. |
| Browser handles `delta` event | The client received the payload and could display it. | The repository holds a complete assistant record; the user read it. |
| `Flux` completes normally | The observed publisher sequence emitted `onComplete`. | External persistence/audit systems committed; UI definitely received everything. |
| `ChatMemory.get(id)` returns assistant | The storage backend returns an assistant record. | This record matches what every user device saw on screen. |

This is why a production chatbot should distinguish **generated**, **emitted**, **client-received**, and **persisted** instead of sharing a single boolean `completed` flag for all of them.

### Example of a Single Response Turn

```text
Time             Model/Flux          UI                  ChatMemory
t0               Start               Loading             May already hold U1
t1               "Hel"               Shows "Hel"         Not guaranteed to have A1
t2               "lo, "              Shows "Hello, "     Not guaranteed to have A1
t3               "friend!"           Shows full sentence Aggregating A1
t4               onComplete          Stream ends         Advisor may write A1
t5               Readback            UI unchanged        get(id) contains A1
```

The t3–t5 order illustrates a normal path, **not a strict timing guarantee**. Advisor schedulers, repository exceptions, HTTP buffering, and client disconnects can alter the outcome.

## 2. Participating Layers: ChatClient, Reactor, HTTP, and Memory

`ChatClient` offers both single-shot and streaming modes:

| API | Typical Result Type | When Appropriate |
| --- | --- | --- |
| `client.prompt().call().content()` | Complete `String`. | Tasks needing the entire answer before returning. |
| `client.prompt().call().chatResponse()` | Complete `ChatResponse`. | Need metadata, usage, and finish reason. |
| `client.prompt().stream().content()` | `Flux<String>` of text segments. | UI wants incremental content display. |
| `client.prompt().stream().chatResponse()` | `Flux<ChatResponse>`. | Need chunks with metadata/tool info per provider support. |

Reactor's `Flux` is an asynchronous sequence with three signal types: `onNext` (data), `onComplete` (successful end), and `onError` (error termination). In addition, a subscriber can **cancel** its subscription.

```mermaid
sequenceDiagram
    autonumber
    participant Browser as Browser
    participant API as WebFlux / HTTP SSE
    participant Adv as MessageChatMemoryAdvisor
    participant LLM as ChatModel
    participant Mem as ChatMemoryRepository
    Browser->>API: POST /stream (user message + conversationId)
    API->>Adv: Subscribe ChatClient.stream()
    Adv->>Mem: get(id); add(id, UserMessage)
    Adv->>LLM: Send prompt with history
    loop Each chunk
        LLM-->>Adv: ChatResponse delta
        Adv-->>API: Flux onNext
        API-->>Browser: SSE delta (if connected)
    end
    LLM-->>Adv: onComplete
    Adv->>Adv: Aggregate chunks
    Adv->>Mem: add(id, aggregated AssistantMessage)
    Mem-->>Adv: Write succeeded / failed
    Adv-->>API: Complete chain
    API-->>Browser: End HTTP (if connected)
```

The diagram shows the **typical happy path**, simplifying scheduling layers, buffers, proxies, and tool loops. Do not assume that because the server received `onComplete`, the browser definitely received every byte.

## 3. How Does MessageChatMemoryAdvisor Handle Streaming?

This is the core of the lesson. In the current `MessageChatMemoryAdvisor` source (2.1 branch), the Advisor has two separate phases:

**Before the call (`before`):**

- Reads `conversationId` from the request's Advisor context.
- Calls `chatMemory.get(conversationId)` to load history.
- Merges history with prompt messages and handles `SystemMessage`.
- Calls `chatMemory.add(conversationId, userMessage)` **before** forwarding the request downstream.

**After receiving the complete response (`after`):**

- Extracts `AssistantMessage` instances from `ChatResponse.getResults()`.
- Appends them to `ChatMemory` via `chatMemory.add(conversationId, assistantMessages)`.

Specifically in `adviseStream(...)`, the implementation passes `Flux<ChatClientResponse>` through `ChatClientMessageAggregator.aggregateChatClientResponse(...)` and invokes `after(...)` with the **aggregated response**.

```text
before():
  history = memory.get(id)
  prompt = merge(history, currentPrompt)
  memory.add(id, currentUserMessage)

adviseStream():
  Flux<ChatClientResponse>
      -> ChatClientMessageAggregator
           -> after aggregation: after(aggregatedResponse)

after():
  memory.add(id, aggregatedAssistantMessage)
```

The snippet above is **explanatory pseudocode**, not full Java code to copy and compile.

### Implications for What Gets Stored

In a simple streaming call that finishes normally, `ChatMemory` typically ends up holding **one `UserMessage` and one aggregated `AssistantMessage`**, rather than storing a separate row for every text chunk. That is the Advisor's behavior, not an automatic feature of JDBC/MongoDB/Redis.

Suppose the model emits:

```text
Chunk #1: "Spring "
Chunk #2: "AI "
Chunk #3: "manages memory."
```

After successful aggregation, the assistant text stored in memory is expected to match:

```text
"Spring AI manages memory."
```

However, **do not claim that simply concatenating displayed strings always reproduces the exact stored `AssistantMessage` object**. A stream may carry message parts, metadata, tool calls, finish reasons, and non-text chunks; `ChatClientMessageAggregator` reconstructs the response according to your Spring AI version's streaming contract, not mere `StringBuilder.append`.

### What About Mid-Stream Before Completion?

Because `before` may have already written `UserMessage` while `after` depends on response aggregation, mid-stream inspection can reveal **the question saved while the answer is not yet present**. If upstream errors or cancels, the aggregation/assistant-save callback may never run, or a custom implementation may apply a partial-save policy.

Never make absolute statements like "cancel will never save anything" or "cancelling a stream always saves whatever arrived." **Actual behavior must be verified per version, error type, Advisor order, and cancellation timing.**

## 4. Java Code: Streaming to the UI Without Double-Writing Memory

The following example assumes the application already has a `ChatModel`, an appropriate `ChatMemoryRepository`, and a shared `ChatClient` with a memory Advisor. To focus on streaming, you can start with an in-memory repository in a lab environment:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamingMemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient streamingChatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Each request must pass a **conversation ID verified to belong to the logged-in user**. IDs must never default to being shared across users.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
class StreamingChatService {

    private final ChatClient client;

    StreamingChatService(ChatClient streamingChatClient) {
        this.client = streamingChatClient;
    }

    Flux<String> reply(String authorizedConversationId, String question) {
        // Caller must verify conversation ownership and status.
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .stream()
                .content();
    }
}
```

This is **true streaming**: the subscriber receives a `Flux<String>` and can render each segment without waiting for completion. When using `MessageChatMemoryAdvisor`, **do not** also call `chatMemory.add` inside `doOnNext` or in the controller for the same chat turn. The Advisor already handles recording user and assistant messages across its lifecycle.

### If Using Server-Sent Events (SSE)

`Flux<String>` can be streamed over HTTP as SSE. Example service wrapping payloads with `ServerSentEvent` to tag event types:

```java
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

public Flux<ServerSentEvent<String>> toSse(
        String authorizedConversationId, String question) {

    return reply(authorizedConversationId, question)
            .map(delta -> ServerSentEvent.<String>builder()
                    .event("delta")
                    .data(delta)
                    .build());
}
```

Place this method in `StreamingChatService` or a similar service. When defining the WebFlux endpoint, set `produces = MediaType.TEXT_EVENT_STREAM_VALUE`, enforce server-side authentication/authorization, and return `Flux<ServerSentEvent<String>>`.

If a chat request **mutates memory**, a `POST` endpoint usually communicates semantics better than `GET`. Standard browser `EventSource` uses `GET`; if supporting `POST` streaming, the client can use `fetch` + `ReadableStream` or a suitable protocol. Do not let SSE auto-reconnect blindly spin up a new chat turn on every reconnect.

## 5. A doOnNext Event Is Not Yet a "Delivered-to-Hand" Message

This is an important networking distinction.

```java
Flux<String> stream = service.reply(authorizedId, question)
        .doOnNext(delta -> metrics.countServerEmittedChunk())
        .doOnComplete(() -> metrics.countUpstreamCompleted())
        .doOnError(error -> metrics.countUpstreamFailed())
        .doFinally(signal -> metrics.recordTermination(signal.name()));
```

`metrics` is an application-defined abstraction; the example avoids logging sensitive content. What each measurement means:

- `doOnNext` proves the operator observed a chunk passing through **inside the server process**.
- `doOnComplete` records normal upstream completion **at the operator's position**.
- `doOnError` records an upstream error if the error signal passes through.
- `doFinally` runs on terminal signals or `CANCEL`, useful for telemetry but **not a safe place to blindly commit the full assistant response**.

It **does not** prove the browser rendered the chunk. Socket layers, TCP buffers, proxies/gateways, and closed client tabs lie outside what server-side `doOnNext` can observe.

### Knowing the Browser Received It Requires a Client Signal

An application can assign a `seq` number to each SSE event and have the browser send an `ack` after processing:

```json
{
  "requestId": "req-101",
  "conversationId": "8f0a3b8c-73d5-43ec-900c-9cf3abfa2339",
  "lastReceivedSequence": 7
}
```

This `ack` is **application-designed**; Spring AI does not provide it automatically. It serves as evidence that the client **reported receiving** up to sequence 7—not proof the user read it—and requires request/owner validation, idempotency, and size limits. A malicious client can lie about acks; never treat an ack as a security boundary or sole source of truth for content.

For standard UI display, per-chunk acks are often unnecessary. When a product requires auditing **exactly what the user saw before disconnecting**, design a dedicated delivery/ack protocol outside `ChatMemory`.

## 6. Four Scenarios Where UI and Memory Can Diverge

Consider a long answer "`A1 = a + b + c + d`" streamed sequentially by the model.

| Scenario | What UI May Observe | What Memory May Contain | What to Verify |
| --- | --- | --- | --- |
| **A. Normal completion** | All of `abcd`. | `UserMessage` and aggregated assistant. | Read back assistant after stream ends and persistence finishes. |
| **B. Model errors mid-stream** | Only `ab`, then error notice. | User saved; assistant may be missing or partial depending on implementation. | Terminal `ON_ERROR`, repository readback, retry policy. |
| **C. Browser closes tab** | Possibly only `a` or `ab`. | May lack assistant if upstream cancelled; **or** may hold complete reply if server kept running. | Did cancellation actually propagate to model/Advisor? |
| **D. Model completes, network drops late** | UI may only show `abc`. | Complete assistant may already be saved. | Distinguish upstream completion from delivery completion. |
| **E. Backend fails saving assistant** | UI may see all of `abcd`. | History missing A1, errored, or uncertain state. | Did DB write succeed? Any exception after emitting chunks? |
| **F. Client retries same request** | UI may show duplicate or different new answer. | Risk of two user/assistant turns. | Request ID, idempotency, and request ordering. |

**You cannot infer persistence state from a chat screenshot alone.** You need to know whether the request terminated normally, whether the Advisor callback ran, whether the repository confirmed commit, and that no concurrent retry/write interfered.

### A — Completed Stream

In a completed stream, `MessageChatMemoryAdvisor` typically persists the aggregated assistant when the stream ends. Memory readback should contain an answer matching the model's generated text, though UI display may differ due to Markdown rendering (e.g., line breaks, code blocks).

### B — Mid-Stream Error

A model can emit two chunks and then signal `onError`. The UI already displayed the short snippet; the Advisor may have written the question to memory earlier. If the assistant reply was never committed, the next request fetching history may see a **lone `UserMessage` with no `AssistantMessage`**. The application needs a clear policy: let the user re-ask, record a system notice at the business history layer, or flag the interrupted generation.

Never synthesize a fake `AssistantMessage("Completed")` to mask an error. If storing incomplete transcripts is desired, use a **business history store** with explicit `PARTIAL/FAILED` states, distinct from complete messages injected into prompts.

### C — Disconnect and Cancellation

In WebFlux, a cancelled subscriber can propagate `cancel` upstream and halt further token emission. However, proxy buffers, detached processing, or schedulers can allow the model to keep running for a while. Thus, simply seeing a browser tab close **does not prove** whether `ChatMemory` has or lacks the assistant reply.

### D — Network Drops After Model Finishes

If the backend finishes the upstream stream and saves memory while the browser loses connectivity before receiving the tail, server and client see different versions. Upon reopening the chat, the frontend must not treat its partial UI buffer as the "canonical" assistant reply; it should sync from a history API backed by committed state.

### E — Memory Repository Write Failure

With durable repositories, a DB/network error during commit can occur after many chunks have already been sent. `ChatMemory` and the HTTP stream **do not share a single atomic distributed transaction**: you cannot "recall" chunks already rendered if persistence fails. Handle the uncertain state explicitly rather than marking the turn complete just because all text was streamed.

## 7. Read Back Memory to Verify, Do Not Infer from Chunks

To verify in a test environment, let the stream run **to completion** and then read back history. In a sequential test/debug harness, you can collect the whole `Flux` into a string:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Flux;

// Lab only: .block() WAITS for the stream to end and
// eliminates token-by-token UI streaming.
Flux<String> deltas = streamingChatService.reply(
        authorizedConversationId, "Explain ChatMemoryAdvisor.");

List<String> chunks = deltas.collectList().block();
String renderedText = chunks == null ? "" : String.join("", chunks);

// After the Flux completes, read back from repository for the conversation.
List<Message> stored = chatMemory.get(authorizedConversationId);
String storedLastAssistantText = stored.stream()
        .filter(m -> m.getMessageType()
                == org.springframework.ai.chat.messages.MessageType.ASSISTANT)
        .reduce((left, right) -> right)
        .map(Message::getText)
        .orElse(null);

System.out.println("UI-simulated length = " + renderedText.length());
System.out.println("Stored assistant length = " +
        (storedLastAssistantText == null ? 0 : storedLastAssistantText.length()));
```

Here `streamingChatService` and `chatMemory` are configured lab beans; `authorizedConversationId` is a dedicated test ID. Comparing **lengths** or hashes during testing reduces the risk of leaking plaintext into logs.

**Important condition:** the check above is only meaningful when **a single request** writes to the conversation during the test. With two concurrent requests, the "last assistant" in `get(id)` may belong to the other request. With `MessageWindowChatMemory`, history is also bounded by `maxMessages`; writing many turns may have already evicted older entries.

### Why Not Use collectList in Production HTTP Streaming?

`collectList().block()` (or `collectList().map(...)` before returning HTTP) **waits for every chunk**. It works for lab verification, not for implementing streaming endpoints: the browser receives zero deltas in real time.

To preserve streaming, return the `Flux` to the framework and record operational/audit events at appropriate pipeline hooks.

## 8. Dedicated States for UI/History: STARTED, PARTIAL, COMPLETED

If the product must distinguish **"content currently shown on screen"** from **"durably persisted response"**, maintain a **dedicated business record**. This is not a structure `MessageChatMemoryAdvisor` creates automatically.

Example states for a chat request:

| Status | Meaning | What UI Should Show |
| --- | --- | --- |
| `ACCEPTED` | Backend accepted request and verified authorization. | Processing. |
| `STREAMING` | At least one delta observed/emitted by server. | Show text so far, generating indicator. |
| `MODEL_COMPLETED` | Model stream ended normally. | Full text may be present; **does not mean history committed**. |
| `PERSISTED` | Assistant record confirmed committed by responsible history store. | Reliable completed state per persistence policy. |
| `FAILED` | Model, Advisor, or save error; partial text may have been sent. | Mark interrupted; do not pose as a complete answer. |
| `CANCELLED` | Subscriber/request cancelled as observed by backend. | Allow retry, distinct from model error. |

A `DELIVERY_ACKNOWLEDGED` status may also be needed if the client uses a payload acknowledgment protocol. **Never equate `PERSISTED` with `DELIVERED`** or vice versa.

### Illustrative Business Data Model

```text
chat_turns
  request_id           UUID / idempotency key
  conversation_id      UUID
  tenant_id, owner_id  per ACL
  status               ACCEPTED | STREAMING | ...
  started_at
  model_completed_at
  persisted_at
  last_emitted_seq
  last_client_ack_seq
  response_hash        optional per requirements
  error_code           must exclude prompts/secrets
```

This store is managed by the application in its own transactions alongside idempotency rules. `ChatMemoryRepository` is not responsible for maintaining this schema.

**Avoid writing the entire buffer to the database on every chunk** without a clear requirement: it adds heavy I/O, races with cancellation, inflates cost, and risks storing unvalidated content. Prefer periodic snapshots or a final commit, backed by a durable failure-handling design.

## 9. Choosing a Consistent Policy When a Stream Is Interrupted

There are three common strategies. No single strategy fits every chatbot:

| Strategy | Idea | Trade-off |
| --- | --- | --- |
| **Save only complete answers** | Default memory advisor aggregates and writes assistant upon completion. | UI may display partial text absent from memory; requires retry handling. |
| **Save partial with explicit status** | Business store writes chunks/snapshots as `PARTIAL`; excluded from prompt as complete assistant unless verified. | Higher storage/I/O; requires ordering and privacy controls. |
| **Separate official transcript from UI stream** | UI receives deltas for speed; history marks `PERSISTED` only after commit, then UI syncs. | Higher protocol complexity, but unambiguous source of truth. |

A safe design typically **avoids** writing partial replies into `ChatMemory` when the user hits stop, because the model on the next turn may interpret an unfinished sentence as an assertion the assistant already confirmed. If the product needs "continue generating from half a sentence," treat that as a dedicated workflow storing partial context with explicit state and prompt-assembly awareness.

### If Saving Partials, Preserve Turn Boundaries

Suppose history holds `U1` followed by an incomplete `A1`. Never retain `A1_partial` while dropping `U1`, or inject a `ToolResponseMessage` missing its matching tool call into the prompt. `MessageWindowChatMemory` manages boundaries when trimming on overflow, but **does not inspect** completion status of content custom code manually inserted into memory.

## 10. Using doFinally Properly: Observe, Do Not Commit Blindly

`doFinally(signal -> ...)` executes for `SignalType.ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. It is great for observing how a subscription ended:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = Flux.defer(() -> {
    long startedAt = System.nanoTime();

    return streamingChatService.reply(authorizedConversationId, question)
            .doFinally(signal -> {
                long elapsedMs =
                        (System.nanoTime() - startedAt) / 1_000_000;
                metrics.recordStreamFinished(signal.name(), elapsedMs);
            });
});
```

`Flux.defer` creates local variables **per subscription**. `metrics` is an application abstraction and need not log plaintext. In production code, control subscriber count so the model is never inadvertently called twice.

**Never call `chatMemory.add(id, new AssistantMessage(buffer.toString()))` unconditionally inside `doFinally`**. On `CANCEL`, the buffer may be truncated; on `ON_ERROR`, the model failed; on `ON_COMPLETE`, `MessageChatMemoryAdvisor` may have already saved the reply, causing **duplicate messages**.

In Reactor, a side effect inside `doFinally` is also not a reliable transaction/persistence synchronization barrier for results immediately read by a subscriber on another thread. If commit confirmation is required, design an explicit persistence step and verify its success.

### Two Subscriptions Can Trigger Two Model Calls

Publishers are typically **cold**: constructing `Flux<String> answer = chatClient.prompt()...stream().content()` does not mean the model has executed. Independent subscriptions can re-run the call and memory side effects:

```java
Flux<String> answer = streamingChatService.reply(id, question);

// Anti-pattern: two independent subscribers can invoke the LLM twice.
answer.subscribe(delta -> renderToLogOnlyInLab(delta));
answer.subscribe(delta -> recordMetricInLab(delta));
```

To observe a single invocation, attach telemetry onto the **same pipeline** and subscribe once, or share the stream deliberately per Reactor design with proper backpressure/lifecycle rules. `publish().refCount(...)` and `share()` alter behavior when clients leave or new subscribers join; never treat them as an "exactly-once guarantee" for persistence.

## 11. Retries and Idempotency: Avoiding Duplicate History

When the network drops after two chunks, clients often click "Retry". If repeated requests lack idempotency, the system may:

1. Write `U1` on the first attempt.
2. Model emits `A1_partial` and fails; assistant may remain unsaved.
3. Client resends `U1`; Advisor writes another `U1`.
4. Model emits `A1_retry` and saves it.
5. History becomes `[U1, U1, A1_retry]` or similar anomalies, unlike two normal turns.

**Do not assume `ChatMemory` deduplicates by request ID.** Chat Memory's `add(conversationId, message)` API has no business-level idempotency key for HTTP requests.

Recommended handling:

- Server issues or validates a well-formed `requestId` bound to the **correct owner and conversation**.
- Store request state in a registry with a **unique constraint** over tenant/conversation/requestId.
- If a retry with the same ID is already in flight, **do not start a second model call**. Return current state or replay events if a dedicated event log exists.
- If the first attempt failed, decide whether to allow **a new attempt** with its own attempt ID/generation, linking it to the failed attempt and preventing duplicate user/assistant writes.
- Never rely on identical question text to detect duplicates: the same question text can legitimately represent two separate turns.

### SSE Reconnect and Last-Event-ID

`EventSource` can automatically reconnect to an SSE endpoint. If every endpoint open starts a fresh `ChatClient.stream()`, reconnects can **re-invoke the model and duplicate memory**. To support accurate resume, maintain a sequenced event log per `requestId` and handle `Last-Event-ID`; otherwise disable/control auto-reconnect or indicate that a new turn is needed.

Data sent over the wire to the client might be chunks 1–5, whereas memory may have already committed the full assistant reply. A replay endpoint should read from the **request's event history** or verified persisted record—**never** call the model again just to "fill in missing characters."

## 12. Streaming and ToolCallingAdvisor: Another Layer to Distinguish

Spring AI 2.0+ includes `ToolCallingAdvisor` orchestrating loops like:

```text
UserMessage
  -> Model stream #1: assistant requests tool
  -> ToolResponseMessage: returned data
  -> Model stream #2: assistant final answer
```

With default ordering, `MessageChatMemoryAdvisor` sits **outside the tool loop** and normally saves the user message plus final assistant message rather than intermediate tool messages. When using `.stream().content()`, the UI typically receives only **text deltas**; tool/reasoning chunks may have no text and never appear in `Flux<String>`.

Custom configurations may enable **streaming tool call responses** so the UI receives tool events. In that case, be cautious about how the aggregator merges chunks across rounds: cases have been reported where an `AssistantMessage` saved both **previous-round tool calls** and **final answer text** without a matching `ToolResponseMessage`. On replay in the next turn, the provider can reject with HTTP `400` due to the orphaned tool-call/response pair.

This issue was reported in [Spring AI issue #6340 (2026-06-08)](https://github.com/spring-projects/spring-ai/issues/6340). **Do not assume every Spring AI release still has this bug**, nor assume every tool-streaming configuration hits it. If your app uses `ToolCallingAdvisor.streamToolCallResponses(true)`, test your actual dependency version on a tool-calling turn, inspect saved memory, and execute a **follow-up turn**.

### Verification Checks to Include

| Check | Goal |
| --- | --- |
| Non-streaming `.call()` + tool calling | Are user/final assistant pairs saved properly? |
| `.stream().content()` + tool calling | Is any text lost/garbled or any orphaned tool call saved? |
| `.stream().chatResponse()` + tool events | Are event payloads compatible with UI rendering and memory aggregation? |
| Read back from `ChatMemory.get(id)` | Is there any assistant message holding `toolCalls` without a tool response? |
| Follow-up turn on same `conversationId` | Does the model/provider accept the persisted history? |

For agents that must persist every individual tool step, **Session Memory** 2.1 and an event log fit better than the legacy message window. When building a streaming tool UI, never use `content()` as the sole source for auditing full tool execution.

## 13. VectorStoreChatMemoryAdvisor and Streamed Replies

`VectorStoreChatMemoryAdvisor` uses a `VectorStore` to store/retrieve **text content** of messages and inject similar memories into prompts. Unlike `ChatMemoryRepository`, it does not offer the same `chatMemory.get(id)` readback to confirm persistence.

If your application combines streaming and semantic memory, keep these distinctions clear:

- `topK` controls how many documents are **requested for retrieval** into a prompt, not how many chunks are saved.
- Text streamed to the UI **does not prove** an embedding for `AssistantMessage` was generated and stored as a `Document`.
- Vector Store write pipelines can hit embedding errors, timeouts, or eventual-consistency indexing delays after the UI already showed the answer.
- Deleting semantic memory requires backend document/embedding deletion workflows, not merely calling `ChatMemory.clear(id)`.
- Querying immediately after a stream may not yet find the newly written document in some backends; check index status and consistency lag.

For privacy, `conversationId`/tenant filters must be enforced; saving a full assistant reply into a vector DB can store sensitive content even if the UI truncated or stopped displaying early.

**Do not register two Advisors that redundantly write history** without a clear plan for which store is the source of truth. When using Session Memory and Vector Store side by side, define retention and deletion policies for each store.

## 14. Session Memory 2.1: Event Storage and Stream Emission

Spring AI **2.1.0** adds `SessionService`, `SessionRepository`, `SessionMemoryAdvisor`, and `SessionTurnAdvisor`, bundled via `SessionAdvisors`. A session is an **append-only event log**; prompts receive an *active view* produced via windowing/compaction without deleting older events.

Example configuration:

```java
// ChatModel and SessionService are configured via beans/starters.
ChatClient sessionClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

Flux<String> chunks = sessionClient.prompt()
        .user("Explain streaming and memory.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .stream()
        .content();
```

`SessionAdvisors.builder(...).build()` creates the Advisor pair for the session lifecycle. During streaming, session reads/writes and reply aggregation are dispatched onto a Scheduler so blocking operations do not run on model streaming threads.

**Key distinction:** the event log records **events observed and persisted by the Session Advisors**, not "every SSE frame received by the browser." A cancelled stream does not mean the event log can reconstruct precisely what the UI rendered; telemetry or delivery acks are still required if the product needs that.

### Post-Stream Data Comparison

| Criterion | ChatMemory + MessageChatMemoryAdvisor | Session Memory 2.1 |
| --- | --- | --- |
| Durable data | List of messages in repository, possibly trimmed by window. | Append-only session event log; active view selected separately. |
| Assistant record | Advisor aggregates chunks into assistant upon completion per implementation. | Advisor saves reply as events after processing/aggregation; depends on model rounds and message filters. |
| Tool loop | By default writes only user and final assistant. | `SessionMemoryAdvisor` sits inside tool loop and stores structured tool calls/results. |
| Context trimming | `MessageWindowChatMemory` drops older messages from window. | Window/compaction changes the view without deleting the log. |
| Mid-stream error/cancel | Must check which messages committed. | Must check which events appended, turn state, and tool integrity. |
| How many chunks UI received | No delivery confirmation API. | Event log is likewise not an HTTP delivery log. |

### Reading Back a Session Properly

After a turn completes with no concurrent writes, use:

```java
var active = sessionService.getActiveMessages(authorizedSessionId);
var all = sessionService.getMessages(authorizedSessionId);
```

`active` is the history slice fed into prompts; `all` contains messages in the persisted event log. Both differ from the count of `delta` strings emitted through `Flux<String>`. A session may contain events filtered out of the active view or non-text tool events; never assert "event count equals chunk count."

Some messages may be excluded from persistence by `MessageFilter` (e.g., empty assistant messages), whereas tool calls/results are preserved as pairs by Session Advisors to prevent broken half-pairs. On errors or cancellations, verify the **actual event log and replay validity**, not just current UI text.

## 15. Prevent Concurrent Requests from Skewing Responses

Even when streams finish normally, two requests sharing a `conversationId` can cause:

- **Interleaved display:** UI merges chunks from A and B into one bubble.
- **Lost updates:** `ChatMemory.add` may execute read–modify–saveAll; concurrent writes to the same ID can overwrite each other.
- **Wrong-request readback:** `get(id)` returns the latest assistant from the other request rather than the one under test.
- **Accidental cancel:** closing tab A cancels publisher B if state is not isolated per request.
- **Mid-stream reset:** `clear(id)` wipes memory, and then an in-flight response writes stale data back.

A minimal architecture tracks **`conversationId`**, **`requestId`/`turnId`**, **`attemptId`**, and per-request internal chunk sequence. Each identifier serves a distinct scope:

| Key | Scope |
| --- | --- |
| `conversationId` | Entire conversation, used by `ChatMemoryRepository`. |
| `requestId` | Single business request, used for idempotency and auditing. |
| `attemptId` | Single model call attempt; retries create new attempts. |
| `sequence` | Chunk/event position within one attempt/stream. |

Do not stuff these keys into the user prompt expecting the LLM to enforce consistency. They are **server-side control metadata**, enforced in code.

For Session Memory 2.1, official documentation notes that **only one `ChatClient` call should run per session at a time**; parallel turns can interleave tool events. Per-session/per-conversation serialization remains essential.

## 16. Testing Streaming Without Calling a Real Model

You can use Reactor to simulate chunks and terminal signals; such tests clarify `Flux` semantics but **do not prove how an Advisor persists memory**. For integration coverage, run a fake `ChatModel`/test-double `ChatMemoryRepository` or a test provider.

### 16.1. Completed Stream

```java
import reactor.core.publisher.Flux;
import java.time.Duration;
import java.util.List;

Flux<String> fakeModel = Flux.just("Hel", "lo", "!")
        .delayElements(Duration.ofMillis(10));

List<String> chunks = fakeModel.collectList().block();
// Expected: ["Hel", "lo", "!"]
// Strings appeared in Flux; no memory repository involved here.
```

### 16.2. Mid-Stream Error

```java
Flux<String> broken = Flux.concat(
        Flux.just("Hel", "lo"),
        Flux.error(new IllegalStateException("Provider error"))
);

broken
        .doOnNext(part -> System.out.println("Chunk length=" + part.length()))
        .doOnError(error -> System.out.println("FAILED"))
        .onErrorResume(error -> Flux.empty())
        .blockLast();

// Simulated UI saw 2 chunks, but original Flux ended with onError.
// onErrorResume converts the error into completion for the OUTER subscriber;
// it does not magically succeed the inner Memory Advisor's answer.
```

Pay close attention to where `onErrorResume` is placed. Putting recovery **before** the Advisor aggregator or emitting fallback text that an Advisor treats as a normal response can persist fallback text as a completed assistant message. That is why error policies depend on chain position, not just operator names.

### 16.3. Cancelled Stream

```java
import reactor.core.publisher.SignalType;

Flux<String> longStream = Flux.just("A", "B", "C", "D")
        .delayElements(Duration.ofMillis(50))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                System.out.println("Subscriber cancelled.");
            }
        });

longStream.take(2).collectList().block();
// Expected: subscriber receives A, B and upstream receives CANCEL
// once take(2) has consumed 2 elements.
```

In Reactor test suites, use `StepVerifier` and `VirtualTimeScheduler` to assert completion/cancellation deterministically without `Thread.sleep`. You do not need to run this tooling while reading the lesson; when building your project, add `reactor-test` in test scope.

## 17. Main Lab: Reconciling UI Output with Persistence

**Goal:** build a streaming chatbot and record **two strictly separate outputs**: deltas observed at the subscriber and messages actually read back from the store.

### Setup

- A `ChatClient` configured with `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and `ChatMemoryRepository` (in-memory works for the lab).
- A fake `ChatModel` or test model provider; avoid sensitive data or production keys.
- A dedicated test `conversationId`, plus `requestId` to distinguish attempts.
- A test state store (local variable or test table) holding no real personal data.

### Experiment A — Normal Completion

1. Call `.stream().content()`, collect chunks into a **lab-only** buffer, and let the publisher complete.
2. Read `chatMemory.get(id)` after completion; locate the new assistant message.
3. Verify USER/ASSISTANT roles, text content, message count, and ordering.
4. Compare `String.join("", chunks)` against `AssistantMessage.getText()`. If they differ, inspect whether the provider emitted non-text/tool/reasoning content.
5. Use a fresh conversation to avoid interference from prior window state.

### Experiment B — Provider Errors After Two Chunks

1. Have the fake model emit two chunks then `Flux.error(...)`.
2. Record status `FAILED`; UI may still display the two chunks.
3. Read the repository and record whether `UserMessage` and `AssistantMessage` exist.
4. Ask again on the same ID and verify whether the prompt includes partial content.
5. **Never assume failure means zero data was saved.**

### Experiment C — Mid-Stream Cancellation

1. Cancel the subscription after two chunks using `take(2)` or another cancel trigger.
2. Record `SignalType.CANCEL` upstream if the signal propagates there.
3. Read history and compare with the UI buffer.
4. Repeat over real HTTP: close the browser, disable proxy buffering if low latency is required, and observe actual cancellation behavior.
5. Draw conclusions from testing your actual version, not solely from `Flux.just` experiments.

### Experiment D — Memory Persistence Failure

1. Use a test-double repository configured to throw in `saveAll` when persisting the assistant message.
2. Confirm the UI could see all text while persistence failed.
3. Verify the server returns an appropriate error/telemetry and never reports `PERSISTED`.
4. Design a retry policy using `requestId` to avoid duplicating the same user message.

### Experiment E — Tool Calling

1. Create an authorized mock tool and a prompt requiring tool invocation.
2. Compare `.call()` vs. `.stream().content()`, especially when streaming tool events is enabled.
3. Inspect the saved assistant message: ensure no orphaned `toolCalls` exist without tool responses.
4. Send a second turn with the same ID and verify the provider accepts the history.
5. If full tool events must be persisted, test `SessionAdvisors` 2.1 and inspect the event log.

### Reporting Matrix

| Case | UI Chunks Observed | Upstream Termination | USER Saved? | ASSISTANT Saved? | Business Status |
| --- | --- | --- | --- | --- | --- |
| A: complete | All | `ON_COMPLETE` | Inspect | Inspect | `PERSISTED` if commit confirmed |
| B: error | Partial | `ON_ERROR` | Inspect | Inspect | `FAILED` |
| C: cancel | Partial | `CANCEL` if propagated | Inspect | Inspect | `CANCELLED` |
| D: DB fail | Possibly all | Model may complete, save fails | Inspect | Failed/uncertain | `FAILED` or `UNKNOWN` |
| E: tool | Text and/or tool events | Loop-dependent | Inspect | Inspect structure | Per result and commit |

The lab succeeds when you can explain **why a "UI saw text" cell does not imply "ASSISTANT saved"**, and vice versa; conclusions must cite evidence from both the subscription and the repository, not UI output alone.

## 18. Common Issues and Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| User sees half a sentence; reload shows nothing | Stream cancelled/errored before assistant was aggregated and saved. | Display partial state, allow idempotent retry; verify repository. |
| User saw half a sentence; reopen shows full answer | Model/Advisor finished saving while browser connection dropped late. | Sync UI from persisted state after reconnect. |
| Assistant appears twice in memory | Manually called `chatMemory.add` in `doFinally/doOnComplete` alongside Advisor. | Choose **one** write owner; remove duplicate write. |
| Question saved without an assistant reply | Advisor wrote user early, stream failed/cancelled. | Track request status; do not assume every U immediately has a complete A. |
| `doOnNext` counts many chunks yet browser sees none | Server operator saw chunks, socket/proxy/client hasn't received them. | Track client acks/telemetry; inspect HTTP buffers. |
| One request calls model twice | Two `subscribe` calls or SSE reconnect restarted the request. | One subscription per attempt; `requestId` and event log replay. |
| `onErrorResume` saves fallback text as successful reply | Recovery placed before aggregation/persistence point. | Review operator placement and failure-flagging rules. |
| Tool-calling streaming yields invalid history (400) | Assistant holds tool calls without tool responses; possible multi-round aggregator issue. | Check order/tool streaming, version, issue #6340; consider Session Memory. |
| Memory has assistant yet RAG Vector Store cannot find it | Async vector write/embedding/indexing or backend dropped data. | Verify commits and index status separately. |
| Stream works well yet logs leak plaintext | Raw logger enabled on chunks, prompts, or memory. | Log metrics/states stripped of sensitive data. |
| Turns from two tabs interleave | Concurrent requests share ID, UI lacks `requestId` separation. | Serialize per conversation; distinguish seq/attempt in UI. |
| `clear(id)` ran yet old answer reappears | In-flight stream wrote late after reset. | Fence old IDs/generations; coordinate in-flight writes. |
| `SessionService.getMessages` has more events than chunks | Event log stores typed messages/tool events, not SSE deltas. | Compare matching units: events vs. messages vs. stream chunks. |

## 19. Privacy, Cost, and Consistency

**Privacy:** `conversationId` must be verified server-side against the current user/tenant **before subscribing** to the stream, because Advisors may read history and save the user message as soon as subscription starts. Never include transcripts, model keys, auth tokens, or sensitive tool results in chunk logs. If UI resume is supported, the event log must likewise enforce ACLs, retention, and deletion rules.

**Cost:** cancelling a browser stream does not guarantee the provider immediately stops generating tokens or stops billing for work already done. Streaming reduces *time to first token*; it does **not** automatically reduce billable tokens. Enforce output limits, context budgets, timeouts, rate limits, tool-loop iteration caps, and embedding budgets when using `VectorStoreChatMemoryAdvisor`.

**Consistency:** there is no single atomic transaction spanning the model provider, WebFlux HTTP connection, browser renderer, and database. Define **sources of truth** clearly: memory content builds prompts, business transcripts serve UI display, and event logs/acks audit delivery (when needed). Each subsystem has its own commit and failure modes.

**Incomplete data:** never feed partial content back into prompts with the authority of a completed assistant reply without explicit controls. For responses containing code, a missing closing brace or safety condition not yet streamed can mislead readers if presented as final; UI should label it "generating" or "interrupted."

**Controlled testing:** calling `ChatMemory.get(id)` while a stream is running or under concurrent requests can observe intermediate data. Always track state per request/attempt and mark `PERSISTED` only once the responsible store confirms commit success.

## 20. Self-Check Questions

1. Why does `Flux.doOnNext` not prove the browser received a chunk?
2. Does `MessageChatMemoryAdvisor` write `UserMessage` before or after the model generates the assistant reply?
3. Why doesn't the Advisor save an assistant message for **every** chunk by default?
4. `onError` after two chunks: why might history contain USER without ASSISTANT?
5. Does closing the browser tab guarantee `ChatMemory` will not save an assistant message? Why?
6. If the model finished yet the network dropped before the final chunk, what UI/memory states can occur?
7. Why shouldn't you use `doFinally` to unconditionally `chatMemory.add` an assistant message?
8. What can two `subscribe` calls on a cold `Flux` cause?
9. How do `requestId`, `attemptId`, and `conversationId` solve different problems?
10. To resume SSE after a disconnect **without re-calling the model**, what must be stored?
11. When using `ToolCallingAdvisor.streamToolCallResponses(true)`, what should you inspect in assistant memory to avoid tool-call history errors?
12. Does `VectorStoreChatMemoryAdvisor` guarantee the assistant document is immediately searchable as soon as the UI renders text?
13. Starting in Spring AI 2.1, what distinct roles do `SessionMemoryAdvisor` and `SessionTurnAdvisor` play?
14. Why is the Session Memory event log not a log of "bytes received by the browser"?
15. If a user requests deleting a conversation while a stream is in flight, how must in-flight writes and data stores be handled?

## References and Version Notes

- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.stream().content()`, `.stream().chatResponse()`, and `.call()`.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, and required `conversationId`.
- [Spring AI — MessageChatMemoryAdvisor.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before` adds user, `after` adds assistant, and `adviseStream` uses `ChatClientMessageAggregator`; check your exact dependency Git tag if investigating regressions.
- [Spring AI 2.1 — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `StreamAdvisor`, `ChatClientMessageAggregator`, and observing completed responses.
- [Spring AI — MessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/model/MessageAggregator.html): aggregating streaming `ChatResponse` chunks into an assistant message.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor ordering relative to `ToolCallingAdvisor` and saving tool rounds.
- [Spring AI GitHub Issue #6340](https://github.com/spring-projects/spring-ai/issues/6340): reported issue with merging tool calls when streaming tool events; verify fix/behavior in your actual version.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): event lifecycle, streaming scheduler, `MessageFilter`, and tool integrity.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, and compaction.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Flux`, cancel, terminal signals, and observation/reactive operators.
