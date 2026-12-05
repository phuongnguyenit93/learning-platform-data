# Aggregating Partial Responses Before Saving the Answer

A chatbot with a streaming UI usually renders the answer as soon as the model generates each piece. The user sees "To configure ChatMemory..." before the assistant finishes the whole guide. However, **pieces emitted on the stream (chunks or deltas) are not standalone complete answers**. If the application saves each chunk as a separate `AssistantMessage`, conversation history can end up with dozens of fragmented messages, losing conversation flow and distorting context on the next turn.

This lesson belongs to the **Streaming** chapter of **SPRING_AI_MEMORY_ADVISORS**. We will learn how to **aggregate response chunks in the proper order before saving the answer**, distinguish the responsibilities of `ChatClient`, Memory Advisor, `ChatMemory`, and `ChatMemoryRepository`, and define policies for **complete, error, and cancel**. We also examine coordinating `MessageWindowChatMemory` with a Vector Store, privacy, token budgets, concurrent requests, and testing streams without calling a live LLM.

## 1. How Does Streaming Differ from Receiving a Complete Answer?

With a synchronous call, code receives the entire content after `ChatModel` finishes processing:

~~~java
String answer = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .call()
        .content();
~~~

Once the call succeeds, `answer` holds the complete text returned by the API. With streaming, `ChatClient` can supply a **`Flux<String>`** consisting of multiple text segments:

~~~java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .stream()
        .content();
~~~

Suppose the stream emits:

~~~text
Chunk 1: "MessageWindow"
Chunk 2: "ChatMemory is "
Chunk 3: "a way to manage "
Chunk 4: "the most recent messages."
~~~

When joined in order, we get:

~~~text
MessageWindowChatMemory is a way to manage the most recent messages.
~~~

A **chunk** does not necessarily equal one token, word, or sentence. Segment boundaries depend on the provider stream, adapter, buffering, and operators in use. Therefore:

- **Chunk/delta** is the data transport unit on the stream.
- **AssistantMessage** is the logical conversational message; a single response may span many chunks.
- **ChatMemory** manages history by conversation ID.
- **ChatMemoryRepository** is the storage layer behind `ChatMemory`, whether in-memory or JDBC.
- **Memory Advisor** may itself be responsible for loading and saving memory within the `ChatClient` lifecycle.

Streaming reduces the time a user waits for the **first response segment**; it does not automatically ensure memory is committed on time or that data is durably persisted.

## 2. Mistake: Calling ChatMemory.add on Every Content Chunk

Suppose the model answers a question about repositories in three chunks:

~~~text
Delta 1: "You should use "
Delta 2: "JDBC ChatMemoryRepository "
Delta 3: "if you need persistence across restarts."
~~~

If each received chunk writes an `AssistantMessage`, memory becomes:

~~~text
UserMessage("Which repository should I use?")
AssistantMessage("You should use ")
AssistantMessage("JDBC ChatMemoryRepository ")
AssistantMessage("if you need persistence across restarts.")
~~~

These messages no longer reflect a normal Q&A turn. When the Advisor retrieves history for the next turn, the model may see three disconnected `AssistantMessage` entries, breaking conversational coherence or interleaving with other requests.

Typically, for a successful text response, we want:

~~~text
UserMessage("Which repository should I use?")
AssistantMessage(
  "You should use JDBC ChatMemoryRepository if you need persistence across restarts."
)
~~~

Comparison table:

| Storage Approach | Consequence |
| --- | --- |
| Save each chunk as an `AssistantMessage` | Fragmented history, broken turn structure, inflated message count |
| Concatenate chunks but save mid-stream | Risk of saving an answer missing its ending |
| Concatenate fully then save after stream completes | Suitable for complete text responses |
| Let Memory Advisor write while service also writes manually | Can create two saved copies for the same turn |
| Save a draft with separate `PARTIAL` status | Useful if product needs resume/auditing, but must not pose as a complete Message |

**The goal is not to flatten every response into a plain string.** With tool calls or multimodal content, a single turn can have multiple Messages whose structure must be preserved. This lesson focuses first on **text-only `AssistantMessage`s** to clarify aggregation rules.

## 3. Complete, Error, and Cancel Signals Have Different Meanings

A Reactor stream can emit multiple `onNext` events and then terminate in one of several ways:

| Signal/Event | Meaning | Memory Handling Direction |
| --- | --- | --- |
| `onNext(delta)` | Another piece of content arrived | Forward to UI and append to buffer; do not commit yet |
| `onComplete` | Upstream ended normally | Can treat response as complete if valid, then persist |
| `onError(error)` | Stream failed | Do not treat emitted chunks as a complete answer |
| `cancel` | Subscriber stopped observing stream | Explicit policy; do not assume completion |
| `resubscribe/retry` | May recreate a processing turn | Must prevent duplicate writes if business rules require |

A happy path when **the service manages persistence itself**:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant UI as UI
    participant S as Streaming service
    participant L as ChatModel
    participant M as ChatMemory

    User->>UI: Send question
    UI->>S: Subscribe to stream
    S->>L: Prompt with context
    L-->>S: Delta 1
    S-->>UI: Display Delta 1
    L-->>S: Delta 2
    S-->>UI: Display Delta 2
    L-->>S: Delta N
    S-->>UI: Display Delta N
    L-->>S: onComplete
    S->>S: Join Delta 1...N
    S->>M: Write complete response
    M-->>S: Commit succeeded
    S-->>UI: Report saved status
~~~

If upstream errors or cancels after emitting several parts, the sequence above **does not reach the commit-success step** under the example's default policy. Text already displayed in the UI may only be an incomplete draft.

~~~mermaid
flowchart TD
    START["Subscribe"] --> PART["Receive and emit deltas"]
    PART --> END{"Terminal signal?"}
    END -- "complete" --> VALID["Validate response"]
    VALID --> SAVE["Save AssistantMessage once"]
    SAVE --> ACK["Acknowledge saved"]
    END -- "error" --> FAIL["Mark failed, do not save partial as complete"]
    END -- "cancel" --> STOP["Mark stopped; apply draft policy"]
~~~

**Note:** seeing a paragraph on screen that appears to end with a period **does not prove** `onComplete` occurred or that the database commit succeeded.

## 4. Pick One Party Responsible for Writing Memory

In Spring AI applications there are two typical strategies:

| Strategy | Who fetches history? | Who aggregates and saves? | When appropriate |
| --- | --- | --- | --- |
| **A. Use Memory Advisor** | Advisor interacts with `ChatMemory` | Advisor per the streaming contract of the active version | Want `ChatClient` to manage memory via framework mechanisms |
| **B. Manage manually in service** | Service calls `ChatMemory.get` | Service accumulates deltas and calls `ChatMemory.add` | Need explicit commit control, UI status, or custom business rules |

**Do not combine A and B to persist the same turn** without a deduplication design. If the Advisor already writes `UserMessage` and `AssistantMessage`, calling `ChatMemory.add` in your service creates duplicates or interleaved messages.

An application also using a Vector Store must decide **which component writes `ChatMemory`** and **which persists long-term semantic facts**; the two stores do not automatically replace each other.

## 5. Option A: Using MessageChatMemoryAdvisor with ChatClient

Following the common Spring AI 1.x API style, `ChatClient` can be configured as:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamingMemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

An in-memory repository suits examples. For durability across restarts or multi-instance deployments, use an appropriate JDBC repository and verify transaction/ordering guarantees.

Each call must pass an authorized conversation ID:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

String conversationId = "tenant-a:thread-42";

Flux<String> stream = chatClient.prompt()
        .user("Explain ChatMemory with a Java example.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .stream()
        .content();
~~~

When using a Memory Advisor, **do not manually save again after each chunk or when the stream completes**, unless the application has intentionally redesigned write ownership. Verify behavior on **your project's Spring AI version**, as streaming support, Message types, and memory update timing can vary across Advisors and releases.

### Behaviors to Verify Rather Than Assume

1. Whether the Memory Advisor supports the streaming path being called.
2. Whether `UserMessage` is written at the start or after the call completes.
3. Whether `AssistantMessage` is written whole or if partial saves can occur.
4. Which Messages remain in `ChatMemory` on cancel, timeout, or `onError`.
5. Whether duplicate writes happen if the client retries or the app replays the same request.
6. With tool calls, which Messages are retained and whether their roles are accurate.

To answer these questions, use a **stub `ChatModel` + inspectable `ChatMemory`**, rather than judging solely from model output text.

### Observing Response Size Without Saving Again

A service can observe chunks to collect metrics:

~~~java
import reactor.core.publisher.Flux;

public Flux<String> streamWithAdvisor(
        String authorizedConversationId, String question) {

    return Flux.defer(() -> {
        StringBuilder observed = new StringBuilder();

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .stream()
                .content()
                .doOnNext(observed::append)
                .doOnComplete(() ->
                        recordCompletedLength(observed.length()))
                .doOnError(error ->
                        recordErrorType(error.getClass().getSimpleName()))
                .doOnCancel(() -> recordCancelled());
    });
}
~~~

`recordCompletedLength`, `recordErrorType`, and `recordCancelled` are **custom metric hooks**, not Spring AI APIs. Never log raw content. Using `Flux.defer` creates an isolated observation buffer per subscription, though it **does not turn a twice-subscribed Flux into a single execution**.

## 6. Option B: Aggregating the Stream and Saving the Complete Answer Manually

When you need explicit control over commit timing, the service must handle reading history, assembling the Prompt, emitting deltas, accumulating content, and writing Messages. **The `ChatClient` in this example does not attach an Advisor that also writes the same Messages to `ChatMemory`**.

A straightforward design:

1. Call `ChatMemory.get(conversationId)` after verifying authorization.
2. Send history Messages and the new `UserMessage` to `ChatModel` via `ChatClient`.
3. Forward deltas immediately to the client while appending them in order.
4. When the text stream completes successfully, validate that content is neither empty nor oversized.
5. Call `ChatMemory.add` once with the `UserMessage` and complete `AssistantMessage`.
6. On error/cancel, do not commit the `AssistantMessage` as a successful response.

### Java Example: Save After Completion While Emitting Deltas Immediately

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class ManualStreamingMemoryService {

    private static final int MAX_ANSWER_CHARS = 100_000;

    private final ChatClient chatClientWithoutMemoryAdvisor;
    private final ChatMemory memory;

    public ManualStreamingMemoryService(
            ChatClient chatClientWithoutMemoryAdvisor,
            ChatMemory memory) {
        this.chatClientWithoutMemoryAdvisor =
                chatClientWithoutMemoryAdvisor;
        this.memory = memory;
    }

    public Flux<String> streamAnswer(
            String authorizedConversationId, String question) {

        return Mono.fromCallable(
                    () -> memory.get(authorizedConversationId))
                .subscribeOn(Schedulers.boundedElastic())
                .flatMapMany(history -> Flux.defer(() -> {
                    StringBuilder completed = new StringBuilder();

                    Flux<String> body = chatClientWithoutMemoryAdvisor
                            .prompt()
                            .messages(history)
                            .user(question)
                            .stream()
                            .content()
                            .doOnNext(delta -> {
                                if (completed.length() + delta.length()
                                        > MAX_ANSWER_CHARS) {
                                    throw new IllegalStateException(
                                            "Response exceeded limit");
                                }
                                completed.append(delta);
                            });

                    Mono<Void> persist = Mono.fromRunnable(() -> {
                                if (completed.length() == 0) {
                                    throw new IllegalStateException(
                                            "Empty response");
                                }
                                memory.add(authorizedConversationId,
                                        List.of(
                                                new UserMessage(question),
                                                new AssistantMessage(
                                                        completed.toString())
                                        ));
                            })
                            .subscribeOn(Schedulers.boundedElastic())
                            .then();

                    // Start persist only after body completes.
                    // Do not emit an extra "fake chunk" for the write step.
                    return body.concatWith(
                            persist.thenMany(Flux.<String>empty()));
                }));
    }
}
~~~

**Key points in this code:**

- **`Mono.fromCallable` and `boundedElastic`** offload synchronous/JDBC `ChatMemory` reads away from the event-loop thread if needed.
- **`messages(history)`** preserves fetched Messages, while **`user(question)`** appends the new question.
- **`Flux.defer`** creates a dedicated `StringBuilder` per subscription. Never share a single buffer field on a singleton service.
- **`doOnNext`** passes each delta to the UI while appending to the buffer in signal order.
- **`concatWith`** runs `persist` **only when `body` completes normally**. Earlier errors or cancellations skip the persistence step in this pipeline.
- **`boundedElastic`** for `persist` avoids blocking the event loop when the repository is synchronous JDBC.
- **`memory.add`** runs once after completion within **one successful subscription**; it does not by itself provide system-wide exactly-once guarantees.

This is a **pattern for text streaming**. Method signatures may require adjustment to match the Spring AI version pinned in your project. If the response includes tool calls or media, concatenating text chunks alone is insufficient to preserve the full Message structure.

### What If Persistence Fails After the UI Already Received All Text?

The user may have received every delta, yet the `persist` Mono fails with a JDBC error. The `Flux` terminates with **`onError`**, not `onComplete`. The UI must distinguish **"fully displayed"** from **"successfully saved"**, never assuming `saved=true` just because the model stopped emitting text.

If `ChatMemory.add` in the repository does not wrap the entire Message list in a transaction, partial save states remain possible. For high-durability requirements, use explicit transactions or a dedicated turn-state store.

## 7. Why collectList Before Emitting Eliminates True Streaming

A naive way to join deltas is:

~~~java
Mono<String> completedText = deltas
        .collectList()
        .map(parts -> String.join("", parts));
~~~

This works when you only need the **complete text**, but if your code waits for `completedText` before sending anything to the UI, incremental real-time delivery disappears.

With true streaming, two actions progress alongside the signal stream:

~~~text
Model emits delta -> UI renders immediately
                  -> request buffer appends

Model onComplete -> validate buffer
                 -> commit memory
                 -> confirm completion
~~~

The buffer still consumes application memory. Set **character/token limits**, bound model output length, avoid logging raw content, and decide what happens if a stream crosses the threshold after several deltas have already been sent.

**Character count is not token count.** An answer saved as a single `AssistantMessage` can still be very long and consume many tokens when re-injected into Prompts on subsequent turns.

## 8. Commit After Completion Is Not Yet Exactly-Once

In production systems, **one user submission** does not guarantee **only one subscription** or **only one `ChatMemory.add`**. Retries, reconnects, timeouts, or network drops after a database commit can all occur.

Example:

~~~text
T0: Client sends requestId = R-123.
T1: Backend streams all chunks.
T2: ChatMemoryRepository commits successfully.
T3: Network drops before client receives acknowledgment.
T4: Client resends R-123.
T5: Backend calls ChatModel again and saves a second time without deduplication.
~~~

A pipeline using `concatWith` guarantees **ordering between `body` and `persist` within one successful subscription**. It does not solve T4–T5 on its own.

To prevent business-level duplicate writes, use:

- **Stable `requestId`/`turnId`** generated by client or server and validated against conversation scope.
- A request-state store enforcing **`UNIQUE(conversationId, requestId)`**.
- Replaying the already-completed response when the same `requestId` is resent, instead of calling the model again.
- Transactions/outbox when coordinating multiple writes; application-managed state records for **GENERATING, COMPLETED, FAILED, CANCELLED**.
- Version/epoch checks if the user deleted or reset the conversation.

`ChatMemory.add(List<Message>)` **does not inherently guarantee exactly-once** across all repositories. Systems must clearly distinguish **user turns** from **model invocations** and **database writes**.

### Dangerous Boundary Between onComplete and Persist

Even after the model emits `onComplete`, the connection can cancel right before or during `persist`. Subscriber cancellation **does not necessarily roll back** an `INSERT` already dispatched to the database; conversely, it may prevent `persist` from starting at all.

Do not rely solely on a Reactor callback to make strict claims like "completed definitely means saved" or "cancelled definitely means nothing was written." Strict guarantees require durable state, idempotency, and proper transaction/ack handling.

## 9. Representing Save State in a Streaming UI

A UI showing only a "typing..." indicator hides critical cases:

| Product State | What did the user see? | Sensible Handling |
| --- | --- | --- |
| **GENERATING** | Some deltas | Show generating state; do not mark saved |
| **COMPLETED_AND_SAVED** | Full content received; commit succeeded | Safe to continue conversation on saved history |
| **COMPLETED_NOT_SAVED** | Content emitted, but commit failed | Warn that it was not saved; provide safe retry path |
| **CANCELLED** | Possibly only partial text | Show stopped; do not convert partial into a complete Message |
| **GENERATION_FAILED** | Zero or a few deltas | Report error; manage retry and turn state |
| **EMPTY_RESPONSE** | Stream completed with no text | Define rule: store empty, skip, or error |

These state names are **application conventions**, not mandatory Spring AI enums.

### SSE: Deltas and Completion Acknowledgment Are Separate Events

A Server-Sent Events protocol can emit:

~~~text
event: delta
data: Hello

event: delta
data:  world.

event: completed
data: {"saved":true}
~~~

**`completed(saved=true)`** is emitted only after the system confirms persistence per its contract. If `persist` fails after all deltas were sent, the UI must receive an appropriate error signal—never falsely claim the save succeeded.

When using an SSE endpoint that creates turns, account for **client auto-reconnect**. A reconnecting client must not casually trigger a fresh `ChatModel` call and `ChatMemory` write. One approach uses `requestId` to **replay events from the existing turn** or reattach to an active stream under access control.

For HTTP GET endpoints that mutate state by creating a turn, be especially careful with caches and reconnects. Consider POST to initiate a turn and a separate event channel to receive the stream, still enforcing authorization and idempotency.

## 10. Cancel Differs from Error and Complete: Do Not Blindly Save in doFinally

Common reasons a subscriber cancels a subscription:

1. User clicks **Stop generating**.
2. Browser closes or network connection drops.
3. Gateway, proxy, or frontend times out.
4. Code applies an operator like `take(1)` that cancels upstream.
5. Application cancels a request to prioritize another task.

A partially emitted response can be handled under several policies:

| Policy | Advantage | Trade-off |
| --- | --- | --- |
| Do not save `AssistantMessage` | Memory only contains complete turns | UI temporarily showed text absent from history |
| Save **`PARTIAL` draft** in a separate state store | Supports resume and explains why it stopped | Requires dedicated schema and lifecycle |
| Save stopped info with an explicit marker | Preserves trace for the user | Must never masquerade as a complete response in later Prompts |

Reactor's **`doFinally(signalType)`** receives terminal signals such as `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. Putting `memory.add` inside `doFinally` without checking signal type can persist partial answers **on cancel or error**.

If persistence needs to propagate failures to the client, put the persist step **inside the Publisher chain** (such as via `concatWith` or explicit state management) rather than a fire-and-forget side effect.

**Note:** `doOnComplete` does not run on `onError`, yet a callback alone still does not solve transactions, idempotency, or cancellation races once a commit begins.

## 11. Do Not Self-Subscribe to the Same Streaming Source to Save Data

This is a frequent anti-pattern:

~~~java
Flux<String> deltas = chatClient.prompt()
        .user(question)
        .stream()
        .content();

// Wrong if you intend one model call per turn:
deltas.subscribe(delta -> savePartial(delta));

// HTTP stream subscriber subscribes a second time:
return deltas;
~~~

Many `ChatClient` publishers are **cold**: a second subscription can issue a second model invocation. The result is higher cost, potentially different text, and duplicate writes.

**Rule:** one chat turn has one server-managed pipeline; aggregation, state tracking, and commits live within that single lifecycle. Avoid calling `subscribe()` in services when the HTTP framework already handles subscription.

If multiple consumers truly must observe the same stream, design a **scoped multicast or replay mechanism** with authorization, lifecycle bounds, and retry policies. Adding `share()`/`cache()` does not magically turn a request into a durable multi-instance transaction.

### Buffers Must Also Be Isolated Per Turn

A singleton service must never hold a shared `StringBuilder` field appended to by concurrent requests. For instance, turns A and B would interleave into:

~~~text
A: "Hi "
B: "Hello "
A: "there"
=> Shared buffer: "Hi Hello there" (valid for neither A nor B)
~~~

In the sample code, `Flux.defer` allocates a buffer per subscription. You also still need to control whether one `requestId` can be subscribed to twice; isolated buffers do not prevent issuing **two independent model calls**.

## 12. Chunk Ordering, Backpressure, and Long Responses

A text stream must be concatenated in **exact `onNext` order**:

~~~text
1. "Do not "
2. "save "
3. "every chunk."
~~~

Offloading appends onto `parallel()` or unordered asynchronous `flatMap` operators can scramble text and cause `StringBuilder` race conditions. In standard pipelines, let a single sequential signal stream update the buffer and only parallelize work that does not touch shared state.

### Distinguish Backpressure from Memory Footprint

Reactor provides backpressure so subscribers can regulate signal demand, yet **not every streaming model respects end-to-end backpressure all the way to the provider**. If the UI is slow, deltas or payloads may buffer at the network/adapter layer.

Applications should monitor:

- Maximum answer size and `ChatModel` output token limits.
- Memory bounds for the full-response aggregation buffer.
- Timeouts, send rates, and connection lifetimes.
- Whether generation and persistence stop or continue after disconnect.
- Count of active concurrent streaming requests.

If a response exceeds its limit after some deltas have already reached the UI, fail the stream explicitly—**never save the accumulated partial text as a complete `AssistantMessage`**.

## 13. When Tool Calls or Multimodal Content Are Present

Not every streaming outcome can be faithfully reconstructed by concatenating `Flux<String>`.

For example, an order inquiry turn might contain:

~~~text
UserMessage: "Has order 42 shipped?"
AssistantMessage/tool-call: calls OrderService.getStatus(42)
ToolResponseMessage: status returned by order service
AssistantMessage: "Your order is in transit."
~~~

Using only `stream().content()` can lose tool call metadata, tool results, finish reasons, usage, or non-text content that the application needs to retain. Therefore:

- When you only need **UI display text**, joining text deltas may suffice.
- When you need to **reconstruct full Messages for `ChatModel`**, inspect the `ChatResponse` streaming contract and framework-supported Message types.
- With tool calls, preserve the link between tool requests and `ToolResponseMessage` rather than flattening everything into arbitrary text lines.
- Never promote tool results or retrieved documents into high-privilege `SystemMessage` entries just to simplify storage.

A comprehensive memory persistence design should use the API/lifecycle matching your **actual Spring AI and `ChatModel` versions**, instead of assuming every response is a stream of deltas reducible to a single text Message.

## 14. Vector Store Should Receive Meaningful Facts, Not Individual Deltas

Short-term memory and semantic memory serve two different purposes:

| Component | Typical Unit | Role |
| --- | --- | --- |
| **ChatMemory** | Conversation Messages | Maintains Q&A flow with roles/ordering |
| **MessageWindowChatMemory** | Window of Messages | Bounds recent context |
| **ChatMemoryRepository** | Storage backing `ChatMemory` | In-memory or JDBC depending on implementation |
| **Vector Store** | Documents/segments/facts with embeddings and metadata | Similarity lookup when needed |
| **Advisors on ChatClient** | Pre/post-call processing | Supply history or retrieval; may participate in memory writes |

Do not push individual deltas like "Do", "not", "save" into a Vector Store. Tiny fragments lack standalone meaning, bloat the index, multiply embedding calls, and add noise to similarity search results.

If the product includes long-term semantic memory, **select authorized and confirmed facts** after the turn completes. For instance, a user-confirmed statement "Use Kotlin for examples from now on" is far more valuable than indexing every text fragment the assistant emitted.

~~~mermaid
flowchart TD
    U["UserMessage + conversation ID"] --> H["ChatMemory: recent Messages"]
    U --> V["Retrieve authorized facts from Vector Store"]
    H --> P["Prompt with proper context"]
    V --> P
    P --> L["ChatModel streaming"]
    L --> D["Deltas streamed to UI"]
    D --> B["Aggregate in order"]
    B --> FIN{"Completed successfully?"}
    FIN -- "Yes" --> M["Save AssistantMessage via single owner"]
    FIN -- "No" --> PARTIAL["Error/cancel state, do not save as complete"]
    M --> F["Per policy: extract confirmed facts"]
    F --> VS[("Vector Store")]
~~~

This diagram is an **illustrative application architecture**, not a claim that every Spring AI Advisor executes this exact sequence. When using both `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` in the same system, define clearly where **Message copies are written** and where **retrieval happens** to manage deletion, cost, and consistency.

### Avoid Creating False Memories from Model Hallucinations

If, lacking facts, the assistant guesses "Perhaps you chose PostgreSQL," do not persist that guess as a **user-confirmed fact**. Long-term memory requires source metadata, user/thread/tenant scope, timestamps, versioning, and edit/delete policies. Stream completion does not mean the content is factually valid for business records.

## 15. Conversation ID and Consistency of Concurrent Streams

Every stream needs a conversation ID that is **thread-stable** and authorized at the application layer. An ID is not a password; merely knowing an ID string does not grant read or write access to that conversation.

A common race condition:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Stream A
    participant B as Stream B
    participant M as ChatMemory
    participant L as ChatModel

    A->>M: get(thread-X)
    M-->>A: History at T
    B->>M: get(thread-X)
    M-->>B: History at T
    A->>L: Send Prompt A
    B->>L: Send Prompt B
    L-->>B: B finishes first
    B->>M: Write turn B
    L-->>A: A finishes later
    A->>M: Write turn A
    Note over M: Commit order may differ from send order
~~~

Two streams using **the exact same ID** can still read the same initial history and write back in completion order. If the application requires linear conversation turns, use per-thread queues, locks/versioning, or cross-instance coordination.

### Clear While a Stream Is Still Running

Suppose stream A already read history, the user calls `ChatMemory.clear(thread-X)`, and then A finishes and writes its response. `ChatMemory` may **re-appear with new data after deletion** even though the user expected it forgotten.

If the product promises immediate deletion:

- Increment the conversation's epoch/version on `clear`.
- Capture the epoch when the stream starts.
- Before commit, verify the epoch is still valid and guard check–write with appropriate transactions/synchronization.
- Cancel or reject stale-epoch requests per policy.
- Handle copies in transcripts and the Vector Store separately.

Also consider revoking user permissions **mid-stream**. Checking authorization only at request start may be insufficient if the product requires halting output or writes once permissions change.

## 16. Unit Testing: Proving Commit Runs Only After Completion

Testing directly against a live LLM produces nondeterministic results. Test Reactor logic first with `Flux.just`, `Flux.error`, and `StepVerifier`, then write integration tests with `ChatClient` and a repository.

We can extract aggregation logic into an illustrative helper:

~~~java
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class StreamingCommitSupport {

    private StreamingCommitSupport() {}

    public static Flux<String> aggregateThenCommit(
            Flux<String> deltas,
            Consumer<String> commit) {

        return Flux.defer(() -> {
            StringBuilder buffer = new StringBuilder();

            return deltas
                    .doOnNext(buffer::append)
                    .concatWith(
                            Mono.fromRunnable(
                                    () -> commit.accept(buffer.toString()))
                                .thenMany(Flux.<String>empty())
                    );
        });
    }
}
~~~

This helper only verifies **event ordering**; it lacks buffer limits, empty-response checks, authorization, JDBC scheduling, and idempotency. Production safeguards belong in the service layer.

### Happy-Path Test

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StreamSuccessTest {

    @Test
    void savesJoinedTextAfterCompletion() {
        AtomicReference<String> saved = new AtomicReference<>();

        Flux<String> output =
                StreamingCommitSupport.aggregateThenCommit(
                        Flux.just("Hello ", "my ", "friend."),
                        saved::set
                );

        StepVerifier.create(output)
                .expectNext("Hello ", "my ", "friend.")
                .verifyComplete();

        assertEquals("Hello my friend.", saved.get());
    }
}
~~~

This test only proves **one successful subscription** aggregates in order. It does not prove exactly-once across HTTP retries or multiple instances.

### Mid-Stream Error Test

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNull;

class StreamErrorTest {

    @Test
    void doesNotCommitWhenUpstreamFails() {
        AtomicReference<String> saved = new AtomicReference<>();

        Flux<String> source = Flux.concat(
                Flux.just("Partial..."),
                Flux.error(new IllegalStateException("model error"))
        );

        Flux<String> output =
                StreamingCommitSupport.aggregateThenCommit(
                        source, saved::set
                );

        StepVerifier.create(output)
                .expectNext("Partial...")
                .expectError(IllegalStateException.class)
                .verify();

        assertNull(saved.get());
    }
}
~~~

Even though the UI received partial content, no commit runs after the source emits `onError`.

### Cancel After First Chunk Test

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNull;

class StreamCancellationTest {

    @Test
    void doesNotCommitCancelledPartialText() {
        AtomicReference<String> saved = new AtomicReference<>();

        Flux<String> output =
                StreamingCommitSupport.aggregateThenCommit(
                        Flux.just("Part one. ", "Part two."),
                        saved::set
                );

        StepVerifier.create(output.take(1))
                .expectNext("Part one. ")
                .verifyComplete();

        assertNull(saved.get());
    }
}
~~~

`take(1)` cancels upstream after the first delta. Even though the **subscriber-bounded Flux** emits `onComplete`, the underlying source was not fully consumed and the post-body commit step never executes. This distinction is critical when interpreting test results.

### Additional Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Stream with multiple deltas | Single `AssistantMessage` with text in order |
| Stream emits no text | Policy for skipping/failing empty responses |
| Cancel before completion | Partial not saved as complete |
| Error after a few deltas | Draft not committed |
| Save throws error | Client never receives `saved=true` confirmation |
| Memory Advisor and service both write | Detect/eliminate duplicate writes |
| Subscriber subscribes twice | Does not accidentally create two turns if idempotency is required |
| Retry after commit | Uses `requestId` to prevent a second saved copy |
| Restart with JDBC | Reads back complete Messages with proper roles and ordering |
| Two tenants/threads | No cross-mixing via authorization and IDs |
| Two streams on same thread | Commit order follows business rules |
| Clear or permission revocation mid-stream | Neither writes nor leaks disallowed data |
| Multi-Message tool call | Preserves structure and tool correlations |
| Vector Store | Does not embed individual chunks or unconfirmed facts |

## 17. Integration Testing ChatClient and ChatMemory

Reactor unit tests do not prove real `ChatClient` and Advisors collaborate properly. An integration test should:

1. Configure an inspectable `ChatMemoryRepository` and a `ChatClient` with **exactly one persistence strategy**.
2. Use a stub `ChatModel` emitting deterministic deltas, such as `"Hello "`, `"my "`, `"friend."`.
3. Send a request with an authorized conversation ID and subscribe to the full stream.
4. Assert the deltas received by the UI and record their order.
5. After pipeline completion/save confirmation, call `ChatMemory.get(conversationId)`.
6. Assert there is **one complete `AssistantMessage`**, not three `AssistantMessage`s for the three deltas.
7. Repeat for error, cancel, retry, and two distinct conversation IDs.
8. If using JDBC, reinitialize `ChatMemory` against the same database and verify history across restarts.

For **`MessageChatMemoryAdvisor`**, also check when `UserMessage` is written on error paths. Some implementations eagerly save `UserMessage` before generation, while others commit the pair only upon completion; do not infer project policy from a single test helper.

For tool calls or structured outputs, stubs must emit realistic `ChatResponse` streams rather than just `Flux<String>`.

## 18. Observability and Cost Control in Streaming

Streaming improves **time to first chunk**, but does not by itself reduce total generated tokens, retrieval count, or memory storage costs.

| Metric | Question It Answers |
| --- | --- |
| `time_to_first_chunk` | How quickly does the user see the first character? |
| `stream_duration` | How long does content generation take? |
| `completion_rate` | How many streams finish normally? |
| `cancellation_rate` | How many streams are cancelled? |
| `generation_error_rate` | How many streams fail due to model/transport errors? |
| `memory_commit_success` | How many completed responses persisted successfully? |
| `memory_commit_latency` | How long does the persist step take? |
| `duplicate_turn_rate` | Do retries/reconnects create duplicate turns? |
| `prompt_tokens`, `output_tokens` | Context and response token costs |
| `active_streams` | How many streams are currently holding resources? |

Never log verbatim deltas, Prompts, or raw history just to compute metrics. Content may include personal data, internal records, or tool outputs. Measure durations, permitted lengths, chunk counts, error codes, and commit states with sanitized identifiers.

When using a synchronous JDBC repository, committing directly on the event loop can stall many other streams. Offload blocking work onto an appropriate scheduler, but **never use fire-and-forget** when `saved` confirmation must only be sent after commit.

A single complete Message can still be huge. `maxMessages(20)` limits **Message count**, not token count. Budget Prompts across history, `UserMessage`, Vector Store retrieval, tool schemas, and expected output.

## 19. Troubleshooting Common Issues

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| Multiple `AssistantMessage`s per turn | Saving inside `doOnNext` | Inspect `memory.add` invocations |
| Same answer written twice | Advisor and service both saving | Establish single commit ownership |
| UI showed full text, next turn forgets | Save failed or cancelled before persist | Check completion status and repository |
| Clicking stop still saved as complete | Writing in `doFinally` without checking signal | Distinguish completion/cancel/error |
| Stored text missing ending | Committed early or out-of-order buffer | Compare deltas against `ChatMemory.get` |
| DB text scrambled | Appending across parallel tasks | Inspect `parallel`/`flatMap` and shared buffers |
| Reconnect generates a new answer | Re-subscribing cold Flux | `requestId` and replay/idempotency |
| End of stream unusually slow | Blocking/slow JDBC commit | Measure commit latency and scheduler |
| Tool calls missing in history | Joining only `stream().content()` | Inspect `ChatResponse` and structured Messages |
| New Message appears from old turn after clear | Stale stream committed late | Versioning/epoch and coordination |
| Another tenant's memory leaks | Wrong ID or missing ACL | Check authorization before read/write |
| Very long answer causes OOM | Unbounded buffer | Enforce output and buffer limits |
| Vector Store full of meaningless fragments | Indexing every delta | Select semantic facts post-completion |

## 20. Comprehensive Lab

Build a Spring AI chatbot with `ChatClient` streaming, `ChatMemory`/`ChatMemoryRepository`, optional `MessageChatMemoryAdvisor`, and a small Vector Store for long-term facts.

**Phase A — Receiving and Aggregating Deltas**

1. Call `stream().content()` with a simple question and observe returned chunks.
2. Create a per-request buffer and join chunks in order.
3. Compare the aggregated string against the displayed UI text.
4. Add a length limit, simulate exceeding the threshold, and explain the resulting UI state.

**Phase B — Choosing One Memory Persistence Owner**

1. Enable `MessageChatMemoryAdvisor` and pass the conversation ID per turn.
2. Inspect `ChatMemory.get` after stream completion to observe the Advisor behavior in your project version.
3. Create a `ChatClient` **without a memory-writing Advisor**, and aggregate/commit manually in a service.
4. Demonstrate that both must not write for the same turn without deduplication.
5. Verify that each successful turn yields a single complete text `AssistantMessage`.

**Phase C — Errors, Cancellations, and Retries**

1. Use `Flux.just` with three fixed deltas; verify exact concatenation.
2. Use `Flux.error` after the first delta; verify no partial commit occurs.
3. Use `take(1)` to simulate cancel; verify no complete `AssistantMessage` is saved.
4. Make `persist` throw an exception; verify UI never shows `saved=true`.
5. Simulate retry with the same `requestId` and design data-layer deduplication.

**Phase D — Security, Consistency, and Cost**

1. Create two conversation IDs owned by two users; verify histories never mix.
2. Switch the repository to JDBC, restart, and read back complete Messages.
3. Simulate two concurrent streams on the same thread and `clear` mid-stream.
4. If using a Vector Store, store only authorized, valuable facts—never index individual deltas.
5. Measure `time_to_first_chunk`, tokens, commit latency, cancel rate, and error rate.

### Self-Assessment Questions

1. Why is a chunk not an `AssistantMessage`?
2. How do `onComplete`, `onError`, and `cancel` lead to three distinct persistence policies?
3. What happens if you call `ChatMemory.add` inside `doOnNext`?
4. Why shouldn't you save manually when a Memory Advisor already manages memory?
5. Why does calling `collectList` before sending text eliminate streaming benefits?
6. What ordering does `concatWith` enforce, and what does it fail to guarantee regarding exactly-once?
7. If the UI received all content but the JDBC commit fails, what state must be displayed?
8. Why can `take(1)` cancel the source even when the outer observed Flux triggers `verifyComplete`?
9. Why can subscribing twice trigger two model invocations?
10. When do you need a separate `PARTIAL` draft distinct from a complete `AssistantMessage`?
11. Why doesn't sharing the same conversation ID guarantee sequential execution of two requests?
12. Why shouldn't a Vector Store generate embeddings from individual deltas?
13. How do you prevent an in-flight stream from writing a Message back after `ChatMemory.clear`?
14. What must unit tests and integration tests verify to confirm memory correctness?

## Summary

**Streaming splits answer delivery into many deltas; memory must still reflect a single logical conversation turn.** Concatenate content in order, treat it as complete only after a successful completion signal, and define clear policies for error and cancel. If using a Memory Advisor, avoid manual duplicate saves; if managing persistence manually, do not attach another Advisor writing the same turn. A pipeline that saves only after completion **does not automatically ensure exactly-once** across retries, reconnects, or multiple instances. Combining authorized conversation IDs, Message/token window bounds, concurrency control, and selective semantic writes to the Vector Store lets your application stream smoothly while keeping history accurate, secure, and consistent.
