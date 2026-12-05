# Verifying Memory Persistence After Normal Stream Completion

## 1. Why Must You Still Check Memory Even When the UI Displays All Text?

You build a Spring AI learning assistant. The client receives partial responses via **streaming** and displays:

> "To remember conversations, use a Memory Advisor with a dedicated conversation ID."

The UI displayed the full sentence, yet on the very next turn the assistant forgets what it just replied. The fault may not lie with the model. A `Flux` stream may have been **cancelled** after a few chunks, hit an error before the terminal signal, ended on a different branch than the Memory Advisor, or the final write was never verified against the repository. Sometimes the UI stitches together complete text while the backend never received normal completion.

For that reason, "text was received" and "**the full assistant message was persisted for the next turn**" are two distinct criteria.

This lesson belongs to the **Streaming** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its content ties together `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemory`, `ChatMemoryRepository`, Session Memory, Vector Store, and consistency, privacy, and cost requirements.

### Objectives

After this lesson, you will be able to:

1. Explain the `Flux` lifecycle: subscribe → `onNext` → `onComplete` or `onError` or `cancel`.
2. Distinguish when the **user message** is written vs. when the **aggregated assistant message** is written in `MessageChatMemoryAdvisor`.
3. Verify a normally completed stream **by reading back memory**, rather than only watching the UI or completion logs.
4. Write Reactor `StepVerifier` tests using a fake `ChatModel` without calling a live provider.
5. Spot cases where `take(...)`, timeouts, SSE disconnects, retries, and multiple subscriptions lead to false conclusions.
6. Verify the equivalent flow with `SessionAdvisors` in Spring AI 2.1 and understand differences from the legacy memory store.
7. Set strict success criteria suitable for production systems with tool calling, personal data, and multiple instances.

## 2. Fundamentals: `stream()` Creates a Reactive Stream

With `ChatClient`, the streaming call looks like:

```java
import reactor.core.publisher.Flux;

Flux<String> tokens = chatClient.prompt()
    .user("Explain Spring AI Memory Advisor.")
    .stream()
    .content();
```

`stream()` selects the streaming execution path. `content()` supplies a `Flux<String>`; constructing the `Flux` object **does not guarantee the stream was subscribed to or ran to completion**. For example:

```java
// Publisher declaration only: does not prove the model was called.
Flux<String> publisher = chatClient.prompt()
    .user("ChatMemory example.")
    .stream()
    .content();

// In tests, this terminal operator subscribes and awaits full results.
java.util.List<String> chunks = publisher.collectList().block();
```

`collectList().block()` belongs only in **tests or controlled imperative boundaries**. In a real WebFlux/SSE controller, never block the event loop with `block()`; instead **return the `Flux` to the framework** or compose the pipeline reactively.

### 2.1. Three Signal Types to Distinguish

| Signal | When Does It Occur? | What It Proves | What It Does **Not** Prove |
| --- | --- | --- | --- |
| `onNext(chunk)` | Another result piece arrives | Stream is making progress | Assistant finished generating or was persisted |
| `onComplete()` | Publisher on the **observed branch** ends normally | That branch did not error and finished | Repository definitely holds all messages if there are side branches, async writes, or upstream-cancelling transforms |
| `onError(error)` | Stream terminated with error | That branch failed | Zero partial writes occurred before the error |
| `cancel` | Subscriber no longer wants data | Upstream may be stopped early | Assistant is complete or all memory rolled back |

Under Reactive Streams, `onComplete` and `onError` are **terminal signals** (mutually exclusive), while cancellation comes from the subscriber and is not equivalent to `onComplete` from the origin publisher.

```mermaid
flowchart TD
    A["Create Flux from ChatClient.stream()"] --> B["Subscriber subscribes"]
    B --> C["Memory Advisor reads history and processes request"]
    C --> D["Model emits ChatResponse chunks"]
    D --> E{"Where does the stream go?"}
    E -->|"normal completion"| F["onComplete: opportunity to aggregate & save assistant"]
    E -->|"model/provider error"| G["onError: do not treat as completed"]
    E -->|"subscriber cancel"| H["CANCEL: may only hold partial response"]
    F --> I["Read back repository / session log"]
    I --> J{"Properly scoped, complete user & assistant?"}
    J -->|"Yes"| K["Persistence verified"]
    J -->|"No"| L["Investigate wiring, filters, DB, async, concurrency"]
```

### 2.2. Reactor Operators That Easily Masquerade as Completion

```java
Flux<String> all = chatClient.prompt()
    .user("Explain a topic thoroughly.")
    .stream()
    .content();

// Take only the first 3 parts: typically CANCELS upstream after the third part.
Flux<String> onlyThree = all.take(3);

// Do not mistake onlyThree's onComplete for the model finishing.
// It completed because the take operator imposed a limit.
```

Similarly, `next()`, `takeUntil(...)`, timeouts paired with `onErrorResume(...)`, certain publisher races, and early SSE client disconnects can prevent the source stream from **reaching natural completion**.

The proper checkpoint is the **end-to-end execution chain and persisted data**, not a `doOnComplete` placed after an operator that can turn cancellation into completion.

## 3. What Does `MessageChatMemoryAdvisor` Persist During Streaming?

In Spring AI 2.1, `MessageChatMemoryAdvisor` (legacy API, deprecated) performs two operations at different times. Its current implementation uses `ChatClientMessageAggregator` to assemble chunks into an `AssistantMessage` before invoking response persistence logic.

Basic flow:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant A as MessageChatMemoryAdvisor
    participant R as ChatMemoryRepository
    participant M as ChatModel.stream
    S->>A: subscribe(prompt, conversationId)
    A->>R: get(conversationId)
    R-->>A: history
    A->>R: add(UserMessage)
    A->>M: send prompt with history
    M-->>A: chunk 1: "Hel"
    A-->>S: "Hel"
    M-->>A: chunk 2: "lo"
    A-->>S: "lo"
    M-->>A: chunk 3: "!"
    A-->>S: "!"
    M-->>A: onComplete
    A->>A: ChatClientMessageAggregator: aggregate AssistantMessage
    A->>R: add(AssistantMessage "Hello!")
    A-->>S: onComplete
    S->>R: get(conversationId) to verify
    R-->>S: UserMessage + AssistantMessage
```

**Key takeaway:** on the default path, `before(...)` reads history and writes `UserMessage` **before** response streaming finishes. `after(...)` saves the aggregated assistant message **after** downstream streaming completes normally.

### 3.1. Before Subscription

`ChatClient.prompt().stream().content()` builds a publisher; not yet subscribing does not prove `before(...)` ran. In unit tests, read memory **before subscribing** and verify it starts in its expected initial state (unless another request is writing to the same ID).

### 3.2. After the First Chunk

In default configurations, the user request may already be saved as soon as the Advisor begins processing, while the answer is still only a few characters. Never query the repository at this point and declare "the reply finished."

### 3.3. After Normal Completion

`ChatClientMessageAggregator` gathers response chunks to construct an assistant message and passes it to the Memory Advisor's write logic. If the stream ran end-to-end, `ChatMemoryRepository` is healthy, no filters/evictions interfered, and no concurrent writer raced, reading back should show **user + assistant messages**, with the assistant content matching the full final answer emitted across provider chunks.

### 3.4. After Error or Cancellation

Do not assume memory "rolled everything back":
- The user message may already have been written in `before(...)`.
- The assistant may **not** be saved as a complete reply because the aggregator never saw normal completion.
- A custom system might attempt to save partial output, so check your implementation and policy.
- If a tool already ran, external side effects outside the database are not rolled back merely because the stream was cancelled.

Therefore, only use the phrase **"complete assistant saved"** once you verify the persisted record, never merely because some message exists in the repository.

### 3.5. Why Is Saving Every Chunk Immediately Dangerous?

```java
// ANTI-PATTERN: NEVER do this per chunk when using a Memory Advisor.
return chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doOnNext(chunk -> {
        // chatMemory.add(conversationId, new AssistantMessage(chunk));
        // => each chunk becomes a separate "reply", breaking turn structure!
    });
```

Saving chunk-by-chunk can generate 10, 100, or 1,000 assistant messages for one turn, blow through the context window, persist fragmented text, and cause retries to duplicate writes. Let the Memory Advisor aggregate per contract; if building a custom pipeline, design explicit **finalized response commits** separate from **partial state**.

## 4. Setting Up `ChatClient` for Verification Tests

The example uses in-memory storage to inspect state clearly without requiring a database or Vector Store:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultSystem("""
        You are a Spring AI learning assistant.
        Answer in English. Do not fabricate private information.
        """)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(memory).build()
    )
    .build();
```

In this example, `chatModel` is an application-configured `ChatModel` bean. The conversation ID **must be passed on every turn** and authorized server-side:

```java
String verifiedConversationId = "user-42:streaming-lab-1";

Flux<String> answerStream = client.prompt()
    .user("Define MessageWindowChatMemory in one sentence.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, verifiedConversationId))
    .stream()
    .content();
```

The ID is a **memory isolation key**, not proof of ownership. In production, it must be server-issued or resolved from an authenticated user; the example uses a mock ID.

### 4.1. Conditions for Clean, Noise-Free Tests

- A **fresh, isolated `conversationId`** per test.
- The inspected repository/`ChatMemory` is **the exact same instance** wired into the Advisor.
- Window size is large enough to retain both user and assistant messages; test runs a single turn.
- No concurrent requests target the same ID.
- Avoid live streaming model providers so tests stay deterministic.
- Never use `take(...)`, fallback-converting timeouts, or manual cancel in a **happy-path test**.
- Wait for the publisher to end normally and then **read back memory**.

## 5. Happy Path: Verifying with Three Independent Pieces of Evidence

A trustworthy test should verify all three:

1. **Output:** chunks join into the expected assistant answer.
2. **Lifecycle:** publisher emits `onComplete`, with zero errors and no test-triggered cancel.
3. **Persistence:** repository holds the exact user/assistant messages for that conversation ID **after** the stream ends.

Step 3 is critical: an app can emit the right text yet fail database writes or accidentally write to a different repository instance.

### 5.1. Java Example Combining `StepVerifier` and Repository Readback

The following example uses Mockito to mock `ChatModel.stream(Prompt)`. It relies on Spring AI 2.1 `ChatResponse(List<Generation>)` and `Generation(AssistantMessage)` constructors. No real model is called.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class MemoryStreamCompletionTest {

    @Test
    void persistsWholeAssistantAfterNormalCompletion() {
        ChatModel model = mock(ChatModel.class);
        when(model.stream(any(Prompt.class)))
            .thenReturn(Flux.just(
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("Hel")))),
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("lo!"))))
            ));

        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(12)
            .build();

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        String id = "user-42:completion-test";
        assertTrue(memory.get(id).isEmpty());

        Flux<String> chunks = client.prompt()
            .user("Say hello in English.")
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content();

        // Subscribe, consume all items, verify terminal onComplete.
        StepVerifier.create(chunks.collectList())
            .assertNext(parts ->
                assertEquals("Hello!", String.join("", parts)))
            .verifyComplete();

        // Read back directly rather than trusting displayed chunks.
        List<Message> stored = memory.get(id);

        List<Message> users = stored.stream()
            .filter(m -> m.getMessageType() == MessageType.USER)
            .toList();
        List<Message> assistants = stored.stream()
            .filter(m -> m.getMessageType() == MessageType.ASSISTANT)
            .toList();

        assertEquals(1, users.size());
        assertEquals("Say hello in English.", users.get(0).getText());
        assertEquals(1, assistants.size());
        assertEquals("Hello!", assistants.get(0).getText());

        verify(model, times(1)).stream(any(Prompt.class));
    }
}
```

Running this test requires `spring-boot-starter-test` (or JUnit 5/Mockito) plus `io.projectreactor:reactor-test` in test scope. When testing a `ChatClient` with custom tool calling, stubs must mirror real multi-round model calls; here **no tools** are involved, so the goal is verifying one model stream and one memory turn.

### 5.2. Why Use `collectList()`?

`collectList()` gathers all chunks and emits one final `List<String>` when the source **completes**. `StepVerifier.verifyComplete()` asserts normal termination. Together they distinguish "a few chunks arrived" from "the model finished emitting in the tested stream."

Still, `verifyComplete` only checks the signal of the **subscribed publisher**. Calling `memory.get(id)` afterward is what verifies persistence. In implementations using asynchronous writes or eventual consistency, use bounded polling/`Awaitility` rather than asserting immediately assuming synchronous visibility.

### 5.3. Verifying Through the Next Turn Call

Even stronger evidence is asking a follow-up question with the same ID and **capturing the `Prompt`** sent to the `ChatModel`, confirming it includes `AssistantMessage("Hello!")` from the previous turn. Distinguish checking "the repository holds data" from "the next turn's Advisor **read it properly and injected it into the prompt**."

A model might guess an old answer without memory; therefore tests must inspect input messages, not merely judge natural-language output.

## 6. Marking Completion Properly in Reactive Pipelines

Example measuring terminal signals at the service boundary:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> stream = client.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, verifiedConversationId))
    .stream()
    .content()
    .doOnSubscribe(s -> metrics.streamStarted())
    .doOnComplete(() -> metrics.streamCompleted())
    .doOnError(error -> metrics.streamFailed())
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            metrics.streamCancelled();
        }
    });
```

Here `metrics` is an **application-defined service**; `streamStarted()/streamCompleted()/...` are not built-in Spring AI APIs. This snippet uses `doOnComplete` to record normal completion of the publisher **at that operator's position**, and `doFinally(CANCEL)` to detect client unsubscriptions.

**Do not** use a `streamCompleted` log as proof the database committed, or mark a status table `"SAVED"` just because this callback fired. If the business flow needs a guaranteed `SAVED` status:
- Wait for the stream to finish;
- Read back/reconcile the repository or receive confirmation from a persistence pipeline with an explicit contract;
- Record state only once that condition is proven;
- Keep `STREAM_COMPLETE` and `MEMORY_PERSISTED` distinct in metrics when they can happen at different times.

### 6.1. `doFinally` Is Not Only COMPLETED

`doFinally` receives `SignalType.ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. Setting `finished=true` across every signal causes mid-stream cancellations to look "completed."

```java
.doFinally(signal -> {
    switch (signal) {
        case ON_COMPLETE -> logger.debug("flux completed normally");
        case ON_ERROR -> logger.warn("flux failed");
        case CANCEL -> logger.info("subscriber cancelled");
        default -> logger.debug("flux terminated: {}", signal);
    }
})
```

In production, never log sensitive prompts or chunks into metrics for debugging convenience. Use authorized correlation IDs and avoid putting raw `conversationId` values as free-form metric tags, which explode cardinality and leak info.

### 6.2. Place Operators at the Right Position

```java
Flux<String> source = client.prompt()
    .user(question)
    .stream()
    .content();

// onComplete on take(2) is completion of the LIMITED BRANCH;
// the upstream source may have just been cancelled.
Flux<String> limited = source.take(2)
    .doOnComplete(() -> logger.info("limited branch completed"));
```

When verifying that the **upstream model** finished normally, avoid measuring "success" on a downstream branch that altered terminal signals. And even when upstream finishes, read back memory to confirm final response persistence.

### 6.3. One Subscription per Turn

A model's `Flux` is usually a cold publisher. Subscribing twice can trigger **two model calls and two Memory Advisor writes**:

```java
Flux<String> output = client.prompt()
    .user("Explain Reactive Streams.")
    .stream()
    .content();

// ANTI-PATTERN:
output.subscribe(this::printToConsole);
output.subscribe(this::saveChunkToAnotherPlace);
// Two subscriptions can trigger two separate executions!
```

If UI, logging, and analytics all need to observe one turn, design a single unified pipeline rather than subscribing multiple times. Be cautious with `share()`/`cache()` as they introduce distinct lifecycles, replay, and retention behavior—they are not free guarantees of exactly-once execution.

## 7. Streaming Over SSE/WebFlux: What Does a Client Disconnect Mean?

Spring WebFlux API example:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/conversations")
public class ChatStreamController {
    private final ConversationStreamService service;

    public ChatStreamController(ConversationStreamService service) {
        this.service = service;
    }

    @GetMapping(
        path = "/{conversationId}/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(
            @PathVariable String conversationId,
            @RequestParam String question,
            java.security.Principal principal) {
        // Production: require auth, reject principal == null,
        // verify caller owns conversationId in the service.
        return service.replyStream(principal, conversationId, question);
    }
}
```

`ConversationStreamService` is an application interface/service you build yourself—**not** a Spring AI API. This code focuses on returning `Flux<String>`; in production, validate `Principal` and ownership before entering any Memory Advisor. Avoid GET query parameters for sensitive questions if HTTP/gateway access logs record URLs; prefer POST endpoints for sensitive prompts.

If the user closes the tab, switches mobile networks, or hits a proxy timeout:
- The client may have received several useful chunks while the server subscriber detects **cancel**.
- Never assume the full assistant answer was finalized.
- Memory may have already persisted the **user message** earlier.
- Model/provider execution and token billing may still have occurred; stream cancellation **does not automatically refund charges or undo side effects**.
- Distinguish "the user saw some content" from "the chat turn completed and was persisted."

### 7.1. Policy on Cancellation

Some products choose **not to save partial assistant output** to avoid confusing future turns when loaded as history. Other products save partial transcripts for UI display **flagged `INCOMPLETE`**, keeping them out of active prompt memory as confirmed replies.

Either way, separate:
- **UI Transcript**: may store chunks for UI recovery.
- **Chat Memory**: should hold well-structured messages suitable for prompt assembly.
- **Turn Status**: `PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED` per application rules.
- **Tool Action Status**: determined by business systems, not solely by Reactor `SignalType`.

Never manually write individual chunks via `ChatMemoryRepository.saveAll(...)` as a "workaround" for cancellation.

## 8. Session Memory 2.1: Verifying Event Persistence Rather Than Counting Messages

**Version note:** `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are marked **deprecated starting in Spring AI 2.1.0**, slated for removal in 3.0. For new applications, use **Session Memory** via `SessionAdvisors`. `VectorStoreChatMemoryAdvisor` is not part of that deprecated group.

In Session Memory:
- `SessionRepository` holds an **append-only event log**;
- `SessionService.getActiveMessages(sessionId)` returns the messages used to build prompts per the active view;
- `SessionMemoryAdvisor` persists user/tool messages and assistant replies per model round;
- `SessionTurnAdvisor` manages the full turn, ending tool loops and triggering compaction;
- Both are created via `SessionAdvisors.builder(sessionService).build()`.

### 8.1. Session Memory Streaming Example

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import reactor.core.publisher.Flux;

ChatClient sessionClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build())
    .build();

Flux<String> stream = sessionClient.prompt()
    .user("Summarize two key points of Session Memory.")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .stream()
    .content();
```

`sessionService` is a bean configured with an appropriate repository. Test the `stream` to completion, then verify `sessionService.getMessages(verifiedSessionId)` or `getActiveMessages(...)` holds the expected messages. Use the **event log** to prove events were stored, and the active view to verify **what the model will see**; when compaction or filters apply, active message count can differ from event log count.

### 8.2. Important Note About Tools

`SessionMemoryAdvisor` sits **inside the `ToolCallingAdvisor` loop** in the default order, capturing tool calls, tool results, and assistant messages across rounds. `SessionTurnAdvisor` sits outside and handles cases where a tool loop ends without another model round. This differs from `MessageChatMemoryAdvisor`, which defaults to sitting outside the loop and typically stores only the user question and final assistant reply.

**Never verify Session Memory by asserting "there must be exactly two events"** if the test turn triggers tools, retries, or compaction; instead assert the event types, roles, and turn IDs expected for the scenario.

### 8.3. Compaction May Run After the Response

With `asyncCompaction(true)`, compaction may run after the response has already returned to the caller. Thus never assume the active view is already compacted just because the stream emitted `onComplete`. Separate:
1. Persisting the turn's events and reading them back;
2. Triggering/completing compaction (if configured);
3. Verifying the active view post-compaction while raw events remain intact.

Spring AI runs Session Advisor reads/writes and streaming aggregation on a configured `Scheduler`. Consequently, persistence timing tests must account for asynchronous tasks rather than relying on arbitrary `Thread.sleep(...)` calls to prove correctness.

### 8.4. Session Context on Chunks

`SessionMemoryAdvisor.RESPONSE_EVENT_IDS_CONTEXT_KEY` references persisted response events on the **aggregated response**. Spring AI docs explicitly warn that **streamed chunks do not carry this key**. Therefore, do not write tests asserting that every individual streamed chunk contains response event IDs; check the aggregated result and/or query the repository directly.

## 9. Failure Modes and Claims to Avoid

| Scenario | Symptom | Proper Assessment |
| --- | --- | --- |
| Stream not yet subscribed | Have `Flux` object, no signals yet | No proof Advisor ran |
| Only `onNext` observed | UI displays "Hello" | Proves neither completion nor assistant persistence |
| Normal completion | `verifyComplete` passes | Also check `ChatMemory.get`/repository |
| Cancelled after a few chunks | `doFinally(CANCEL)` | User message may exist; do not treat assistant as complete |
| `take(n)` completes downstream branch | `onComplete` logged | Check whether upstream was cancelled |
| Stream emits `onError` | Provider timeout, DB exception, tool error | Do not assume all writes or side effects rolled back |
| User message saved, assistant errored | Repository contains only USER | Requires idempotent retry/reconciliation |
| Assistant saved, client lost connection | UI may miss terminal signal | Backend/repository is source of truth for commit, not UI |
| Multi-round tool loop | Multiple model calls | Check memory advisor type; never assume only 2 events |
| Chat memory window too small | Older assistant or user evicted | Test with larger window or inspect archived log |
| Filter drops message | Event log has fewer entries than expected | Inspect `MessageFilter` and message types |
| Async compaction | Active view changes after stream returned | Wait on compaction observation/reconciliation hooks |
| Two turns same ID run concurrently | Interleaved history or lost updates | Serialize per session/conversation; test races |
| Wiring bug | Controller reads repo A, Advisor writes repo B | Check beans, `DataSource`, tenant, and config |
| JDBC connection lost | Output streamed yet write failed | Check exceptions/metrics and read back DB |

**Learning goal:** finding a message "missing from memory" does not automatically prove the aggregator failed; it could be eviction, a session filter, an ID mismatch, an uncommitted write, deletion, or a different repository instance.

## 10. Verifying Persistence in JDBC Stores and Multi-Instance Setups

In-memory storage is great for logic tests; it **does not prove durability across restarts**. With `JdbcChatMemoryRepository` or `JdbcSessionRepository`:

1. Use an isolated test database with the right schema version—never real user data.
2. Run a fully subscribed stream through `onComplete`.
3. Read back using the **exact same ID** from an **independent repository instance** connected to the same database.
4. When needed, restart the app or query from a second instance to prove data isn't sitting solely in RAM.
5. Verify message types, assistant text, and ordering—not merely row counts.
6. Simulate a database failure right when persisting the final reply to verify error/reconciliation behavior.
7. Under multi-tenancy, always verify ID ownership before retrieval.

### 10.1. Never Use `maxMessages` as Proof of Permanent Retention

`MessageWindowChatMemory.maxMessages(12)` evicts older messages over multiple turns. Verifying stream completion only confirms **messages retained by the memory policy**. For full transcripts, use a separate archive or Session Memory's event log (with suitable retention).

With legacy JDBC Chat Memory, certain tool-call/tool-result messages are not persisted to the repository; do not expect legacy tests to save full tool histories into the `SPRING_AI_CHAT_MEMORY` table.

### 10.2. Lost Updates When Two Streams Share a Conversation

Two requests sharing a `conversationId` can read the same old history, generate replies concurrently, and overwrite the memory window when `saveAll` replaces the ID's message list. Individual SQL write transactions still do not enforce turn ordering between two overlapping requests.

When business rules require linear conversations, enforce **one active turn per conversation** by queuing or rejecting overlapping turns per policy. Never rely on a local Java lock in one pod thinking it protects other pods; never hold a JDBC transaction open across the entire duration of model streaming.

### 10.3. Restarts and HTTP Retries

If the client misses the terminal signal due to a network drop, **never automatically replay the entire `ChatClient.stream()`** just to find out whether the turn succeeded. Replaying can generate a different answer, consume extra tokens, and re-invoke side-effecting tools. Use `requestId`, turn status, and status-lookup endpoints to reconcile before deciding to continue or retry.

## 11. Testing Errors and Cancellations: Do Not Force Everything to "PASS"

Every happy path needs negative control tests to expose dangerous assumptions:

### 11.1. Provider Errors After First Chunk

Mock source:

```java
Flux<ChatResponse> brokenResponse =
    Flux.concat(
        Flux.just(new ChatResponse(List.of(
            new Generation(new AssistantMessage("First part"))))),
        Flux.error(new IllegalStateException("Provider interrupted"))
    );
```

In the test, `StepVerifier` must observe `onError`. Then read back memory:
- User message may already be present because Advisor ran `before`.
- Never assume full assistant text is present.
- If the app saves partial transcripts per policy, it must carry status `INCOMPLETE`.
- Never claim every data store rolled back.

### 11.2. Subscriber Explicitly Cancels

```java
Flux<String> source = client.prompt()
    .user("A long answer.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content();

// This is NOT a happy-path persistence test:
StepVerifier.create(source)
    .thenCancel()
    .verify();
```

`thenCancel()` may fire **before the model emits any chunks**, so do not use this alone to draw conclusions about whether user messages were saved. To simulate "emitted several chunks then cancelled," use a fake stream with controlled timing/pacing and call `StepVerifier.thenCancel` after `expectNextCount(n)`, then verify state per application policy.

### 11.3. Timeout Converted to Fallback

```java
Flux<String> withFallback = source
    .timeout(java.time.Duration.ofSeconds(5))
    .onErrorResume(ex -> Flux.just("Service is busy."));
```

The `withFallback` branch emits a fallback string and **completes normally**, even though the upstream model actually **timed out and was cancelled**. The fallback string is not necessarily an assistant reply written by the Memory Advisor to history. If it should appear in the transcript/UI, design explicit storage for fallback notices distinct from genuine model responses.

### 11.4. Error Tests Must Not Pollute Happy-Path Tests

Give every test its own conversation ID or clean the test repository properly. Never let a cancelled test write a user message that a subsequent happy-path test picks up, leading to a false conclusion that the Advisor duplicated data.

## 12. Extra Verification: Reading Memory on the Follow-Up Turn

After the happy path:

1. Run stream A and consume through `verifyComplete`.
2. Read `memory.get(id)` and verify full assistant text.
3. Run stream B **with the same conversation ID**.
4. Capture the `Prompt` passed to `ChatModel.stream(...)` on turn B.
5. Prove the `Prompt` includes A's reply with `MessageType.ASSISTANT`.
6. Run stream C **with a different ID** and prove it contains none of A's history.

Illustrative Mockito verification after two turns have executed:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Prompt> promptCaptor =
    ArgumentCaptor.forClass(Prompt.class);

// Assumes client invoked model.stream(Prompt) for two turns.
verify(model, times(2)).stream(promptCaptor.capture());

Prompt secondPrompt = promptCaptor.getAllValues().get(1);

boolean hasEarlierAssistant = secondPrompt.getInstructions()
    .stream()
    .anyMatch(m -> m.getMessageType() == MessageType.ASSISTANT
        && "Hello!".equals(m.getText()));

assertTrue(hasEarlierAssistant);
```

This snippet belongs inside a test orchestrating exactly two tool-free turns; do not copy it standalone without setting up `model` and running turn B. When a provider maintains state server-side via its own ID, prompt verification differs; here we use `MessageChatMemoryAdvisor`, where **the application injects history into the prompt**.

## 13. Notes on `VectorStoreChatMemoryAdvisor`

`VectorStoreChatMemoryAdvisor` stores user/assistant text messages in a Vector Store and retrieves them semantically. It **does not** share a repository with `MessageWindowChatMemory`, so tests must inspect via `VectorStore` APIs or matching metadata/document IDs. Streaming paths must likewise await aggregated results and adhere to explicit write contracts.

Never treat a `similaritySearch` hit as proof that the latest assistant text persisted:
- Retrieval only returns **semantically similar documents**, which may exclude the newly written record.
- `topK`, thresholds, or filters may hide the document.
- The Vector Store may exhibit indexing lag.
- Distinguish **write succeeded** from **retrieval returned the item**.

To prove "the assistant reply was persisted," use deterministic document IDs or controlled lookups directly rather than judging from LLM answers. Always enforce tenant/user authorization before any retrieval.

## 14. Privacy, Cost, and Truncated Responses

### 14.1. Reactive Completion Does Not Guarantee a "Semantically Complete" Answer

A stream can emit `onComplete` cleanly yet the model stopped early due to `maxOutputTokens`, ended with finish reason `TRUNCATED`, or hit a safety filter. Therefore:
- **Transport completed:** no more events from the publisher;
- **Assistant message persisted:** data was written into memory;
- **Answer semantically complete:** answer is complete and valid for the task.

These are **three distinct criteria**. `.stream().chatResponse()` lets you inspect metadata/finish reasons when supported by the provider; do not assume every chunk carries final metadata.

### 14.2. Tokens and Timeouts

One streaming call can emit hundreds of chunks for a single model request, or span multiple model rounds during tool calling. Never equate chunk count with token count or model call count.

Track time-to-first-chunk, time-to-complete, errors/cancellations, model/tool call counts, final token usage, and memory write latency. Align timeouts with business rules; an overly tight timeout can cancel turns right before the assistant finishes persisting.

### 14.3. Never Log Secrets in Streaming Logs

Never dump all chunks, full prompts, raw `conversationId`s, or private info into shared logs. Metrics should record states, latencies, error categories, and authorized correlation IDs. Memory repositories and Vector Stores must enforce tenant isolation; Advisor context alone grants no access control.

### 14.4. "Response Only, No Memory" Can Be Intended Policy

If the application intentionally disables memory for a turn, uses a `MessageFilter` in Session Memory that drops empty assistant messages, or honors a user's zero-retention mode, then completing a stream without saving the assistant reply is **expected behavior**. Tests must align with the configured persistence contract rather than forcing one universal expectation onto every product.

## 15. Recommended Test Matrix

| Scenario | Test Setup | Expected Verification |
| --- | --- | --- |
| Cold Flux | Build `Flux` only, do not subscribe | Turn is not yet considered completed |
| Normal completion | Fake model emits 2 chunks then `onComplete` | Text joins accurately; repository holds full user + assistant |
| Follow-up turn same ID | Mock model captures prompt | Prompt injects prior assistant reply |
| Follow-up turn different ID | Call with new ID | Zero memory leakage |
| Provider errors | Chunk then `onError` | Turn not marked complete |
| Subscriber cancels | `thenCancel` after receiving chunk | Do not claim final assistant persisted |
| `take(2)` | Cap downstream | Completion on `take` branch does not prove upstream completed |
| Timeout + fallback | Use `timeout/onErrorResume` | Distinguish UI fallback from persisted model reply |
| Stream with no text | Empty fake output / tool result | Verify filters and valid message types |
| Model finish reason truncated | Metadata `TRUNCATED` | Text may persist, yet do not grade as "answered fully" |
| Mismatched memory store | Miswired repo bean | Test reads the exact store used by the Advisor |
| JDBC persistence | Read from independent connection/instance | Verify across commit and restart |
| Session Memory with tools | Tool rounds + final response | Inspect event log/roles, not fixed count of 2 |
| Session async compaction | Enable `asyncCompaction(true)` | Reconcile events and active view separately |
| VectorStore semantic memory | Test retrieval and document ID | Distinguish insert from similarity hit |
| Two requests same conversation | Controlled parallel run | No lost updates or interleaved sessions |
| Cross-tenant access | Principal B tries A's ID | Blocked before reaching Advisor |
| Retry same request ID | Resend identical request | No unintended duplicate side effects or memory writes |

## 16. Practice Exercises

### Exercise A — Proving Persistence on `onComplete`

Use `MessageWindowChatMemory` with `maxMessages(10)` and `MessageChatMemoryAdvisor`. Have a fake `ChatModel` emit three chunks `"I "`, `"love "`, and `"Java."`, then complete normally. Use `StepVerifier` to assert the joined string `"I love Java."`; read back `chatMemory.get(id)` and verify exactly one `UserMessage` and one `AssistantMessage` with **complete content**.

### Exercise B — Error After One Chunk

Have the model emit `"I "` then `onError`. Compare memory state against Exercise A. Explain why the user message may still exist and why `"I "` must not be treated as the final response.

### Exercise C — Cancel After 2 Chunks

Use a model with delays between chunks; have `StepVerifier` receive two chunks and then cancel. Record `SignalType.CANCEL`; verify memory and UI transcript separately per policy. Never replace cancellation with `take(2).doOnComplete(...)` and label it "model completed."

### Exercise D — New Session Memory

Use `DefaultSessionService` with `InMemorySessionRepository`, attach `SessionAdvisors`, and run a normal streaming turn. After verifying completion, call `sessionService.getMessages(id)` and `getActiveMessages(id)`; explain when the two lists differ under compaction/filtering. In a tool-free test, verify the user/assistant messages permitted by persistence policy.

### Exercise E — JDBC and SSE Disconnects

Switch the repository to JDBC in a test environment. Have an SSE client receive partial output and close the connection. Reconcile turn status and memory over a fresh DB connection. Design a `requestId` mechanism so the client queries status instead of calling the model twice and duplicating charges/side effects.

### Self-Check Questions

**1. Does merely creating a `Flux<String>` prove memory was saved?** No. It requires subscription and post-run verification.

**2. Does `onNext` mean the assistant message is complete?** No, it is only one chunk of the response.

**3. Why still read the repository after `verifyComplete`?** Because the test must prove **persistence**, not merely the publisher's terminal signal.

**4. Does `MessageChatMemoryAdvisor` save the user message before or after the model finishes?** In `before(...)`, before response streaming completes.

**5. When does the Advisor save the assistant reply on the streaming happy path?** Once chunks are aggregated into a response after normal completion, then `after(...)` writes to memory.

**6. Can `take(3)` make the downstream branch emit `onComplete` even when the model hasn't finished?** Yes; `take` cancels upstream after receiving 3 items.

**7. Is `doFinally(CANCEL)` equivalent to `doOnComplete`?** No. Cancellation is not normal upstream completion.

**8. Does Session Memory compaction delete the original event log?** No; compaction adjusts the active view via boundary events without deleting original events.

**9. Does a completed stream guarantee content wasn't `TRUNCATED`?** No; inspect finish reason/metadata and business criteria.

**10. Should you subscribe multiple times to the same model Flux to both log and stream SSE?** Not by default; that can trigger multiple model calls and duplicate memory writes.

## 17. References

- [Spring AI Reference — Advisors API: StreamAdvisor and ChatClientMessageAggregator](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI Reference — ChatClient: streaming responses and result types](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference — Chat Memory / MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI Reference — Session ChatClient Integration: Streaming and threads](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI Reference — Tool Calling and memory in tool loops](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Javadoc — ChatClientMessageAggregator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html)
- [Spring AI Javadoc — ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Reactor Reference — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor — doFinally and SignalType](https://projectreactor.io/docs/core/release/reference/coreFeatures/side-effect.html)

> **Remember:** In streaming, **the user message may be persisted before the model replies**, whereas **the assistant message must be aggregated from chunks and saved when the stream finishes normally**. To claim "memory saved properly," verify **the terminal signal, complete assistant content, and repository/session state after the stream ends**. `onNext`, `take(n)`, rendered SSE text, or an isolated `doOnComplete` log alone are never enough to prove all of that.
