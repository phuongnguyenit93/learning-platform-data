# Streaming Responses Display Yet Are Not Fully Saved in Spring AI

## 1. Incident Symptom: UI Shows the Reply, Subsequent Turn “Forgets”

An application using `ChatClient`, `MessageChatMemoryAdvisor`, and `ChatMemoryRepository` streams answers in real time over Server-Sent Events (SSE):

```text
User:
  "Explain how to use MessageWindowChatMemory."

UI receives sequentially:
  "Message"
  "Window"
  "ChatMemory"
  " helps limit"
  " conversation history..."

UI displays: "MessageWindowChatMemory helps limit conversation history..."

User asks next:
  "What did you just explain?"

Chatbot:
  "I do not have information about the previous answer."
```

Inspecting `chatMemory.get(conversationId)` may show **only the `UserMessage` and no `AssistantMessage`**, or a response shorter than what appeared in the UI. This differs from “the model produced no answer”: **some chunks reached the browser, yet the memory write path failed to complete or store the expected data**.

This lesson is **“Streaming Responses Display Yet Are Not Fully Saved”** in the **Troubleshooting** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module teaches context management in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient`-attached Advisors; practicing message storage/retrieval, window limits, combining Vector Store for semantic memory, and protecting privacy, cost, and consistency.

**Diagnostic goal:** determine which milestone the response reached—**model emitted chunk, server forwarded chunk, client received chunk, publisher completed, Advisor aggregated response, repository wrote, next read saw the data**—before changing code or blindly raising timeouts.

### After This Lesson, You Will Be Able To

1. Explain why `onNext` or SSE displaying tokens **does not mean** `onComplete` and memory commit succeeded.
2. Distinguish `cancel`, `onError`, early stream termination, Advisor short-circuiting, aggregation errors, and repository errors.
3. Trace the streaming path of `MessageChatMemoryAdvisor` and `ChatClientMessageAggregator` for your active Spring AI version.
4. Observe Reactor signals `doOnNext`, `doOnComplete`, `doOnError`, and `doFinally` safely.
5. Diagnose wrong conversation IDs, multiple replicas, in-memory repositories, TTLs, and window eviction.
6. Avoid saving each chunk as an individual `AssistantMessage`, and avoid calling `subscribe()` manually for background saving uncontrollably.
7. Design a “delta / commit acknowledged” protocol when business rules require persistence confirmation before ending a turn.
8. Write Reactor `StepVerifier` tests for completion, error, and upstream cancellation, plus integration tests with a `ChatMemory` spy.
9. Distinguish short-term memory, full transcripts, Vector Store, and Session Memory.
10. Build a runbook to handle, reconcile, and prevent regressions without exposing user data.

## 2. Do Not Equate Five “Answered” Milestones

| Milestone | Evidence | **Does NOT prove** |
| --- | --- | --- |
| **Model emits chunk** | `Flux<ChatResponse>` emits an `onNext` | Model finished its answer |
| **Server forwards chunk** | Controller/WebFlux emits an SSE frame | Browser received or saved the answer |
| **Browser renders text** | UI renders a delta | Flux hit `onComplete` or persistence committed |
| **Memory Advisor handles completion** | Aggregation/post-processing callback ran | Repository wrote cleanly across all backends |
| **Repository readback matches** | `chatMemory.get(id)` shows expected `AssistantMessage` | Full transcript, Vector Store, or backups are in sync |

Text appearing on screen only proves **a data fragment passed through the rendering path**. Final assistant message state still depends on **terminal signals** and the **persistence path**.

For instance, the browser may render 100% of model-generated text and disconnect right before the server commits. Conversely, the repository may persist the full response while the browser drops the connection after receiving only 60% of chunks.

## 3. Streaming Flow and the Memory Write Path

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant H as WebFlux/SSE
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory + Repository
    participant L as ChatModel
    U->>H: POST/GET request, conversationId
    H->>A: ChatClient.prompt().stream()
    A->>M: get(id), add UserMessage
    M-->>A: history/ack
    A->>L: stream prompt
    L-->>A: onNext chunk 1
    A-->>H: chunk 1
    H-->>U: SSE delta 1
    L-->>A: onNext chunk 2
    A-->>H: chunk 2
    H-->>U: SSE delta 2
    alt Source completes and save callback succeeds
        L-->>A: onComplete
        A->>M: add(id, aggregated AssistantMessage)
        M-->>A: write completed
        A-->>H: stream termination
        H-->>U: Complete per protocol contract
    else Error or cancel before aggregation milestone
        L--xA: onError / upstream cancel
        Note over A,M: Never assume AssistantMessage was saved
        H--xU: error / connection closed
    end
```

This diagram shows the **conceptual flow of the legacy Memory Advisor when streaming**. Exact callback ordering, aggregation behavior, and exception/cancel write policies must be verified against the **JAR of your running version**. Never treat the diagram as a guarantee that every response is saved the instant the browser sees the last chunk.

### Three Separate Paths to Observe

1. **Emission path:** `ChatModel.stream` → `StreamAdvisorChain` → `ChatClient.stream().content()` → controller → SSE → UI.
2. **Write path:** Memory Advisor callback/aggregation → `ChatMemory.add(...)` → `ChatMemoryRepository.saveAll(...)`.
3. **Next-turn read path:** authorized conversation ID → `ChatMemory.get(...)` → new prompt.

A bug can live in one path **while the other two work normally**.

## 4. How Does Spring AI Persist Streaming Responses?

Per current legacy `MessageChatMemoryAdvisor` source code, the streaming path uses `StreamAdvisor`:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    Scheduler scheduler = this.getScheduler();

    return Mono.just(request)
            .publishOn(scheduler)
            .map(current -> this.before(current, chain))
            .flatMapMany(chain::nextStream)
            .transform(flux ->
                    new ChatClientMessageAggregator()
                            .aggregateChatClientResponse(
                                    flux,
                                    aggregated -> this.after(aggregated, chain)
                            ));
}
```

This is a **condensed illustration of key steps** in the current branch source, omitting imports, comments, and version guards. Meaning:

- `before` reads memory, prepares the prompt, and may write `UserMessage` **before** the model answers.
- `nextStream` forwards to the rest of the streaming chain.
- `ChatClientMessageAggregator` aggregates response chunks so the `after` callback receives a fuller assistant response than a single delta.
- `after` calls `chatMemory.add(...)` with assistant messages from the aggregated response.
- If execution never reaches the required callback branch, or the callback/write throws, the UI **may still have displayed earlier chunks**.

Inspect the **source of the exact Spring AI version pinned in your BOM**, not just GitHub `main`. Handling of `onError`, `cancel`, tool calls, and event aggregation can change between releases.

### Contrast With `.call()`

`ChatClient.prompt().call()` typically receives one complete `ChatResponse`. `.stream()` emits many events before a final result exists. Never take a passing `.call()` test as proof that streaming persistence works.

## 5. Four Reactor Signals: onNext, onComplete, onError, and cancel

```text
Successful stream:
  onSubscribe -> onNext(A) -> onNext(B) -> onComplete

Errored stream:
  onSubscribe -> onNext(A) -> onError(ex)

Cancelled stream:
  onSubscribe -> onNext(A) -> cancel

Unsubscribed stream:
  Request/repository/model have not executed in a cold pipeline
```

| Signal | Meaning | Treat as complete assistant? |
| --- | --- | --- |
| `onNext` | One new item from publisher | **No** |
| `onComplete` | Publisher finished normally | Eligible to commit after response validation |
| `onError` | Publisher ended with error | Not by default; partials may live in a separate store |
| `cancel` | Subscriber refused further items | No; model/transport may still have done partial work |
| Not subscribed | `Flux` is a blueprint, no execution occurred | No |

Important: **`cancel` is a downstream-to-upstream control signal**, not an assistant response event. It does not guarantee LLM provider work stopped; the provider may finish generating while the server stops consuming chunks.

## 6. Understanding doOnComplete vs. doFinally

In Reactor:

- `doOnNext` runs per item.
- `doOnComplete` runs when the **publisher at that operator's position** completes normally.
- `doOnError` runs when an error passes through that operator's position.
- `doOnCancel` runs when the subscription at that position receives cancel.
- `doFinally(signalType)` runs on complete, error, **or** cancel, distinguished by `SignalType`.

**Never write `doFinally(ignored -> saveAssistant())`** as a way to save the final reply, because it also fires on cancel or error. It belongs to measuring **termination reason**, releasing resources, and policy-compliant cleanup.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = contentFlux
        .doOnNext(chunk -> metrics.countChunk())
        .doOnComplete(() -> metrics.countComplete())
        .doOnError(error -> metrics.countError(
                error.getClass().getSimpleName()))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.countCancel();
            }
        });
```

`metrics` is an **application-defined** observability abstraction. This snippet shows hook placement only, not a built-in meter API.

### Hooks Placed After take(1) Can Mislead You

```java
Flux<String> upstream = modelFlux
        .doFinally(signal -> logUpstreamTermination(signal));

Flux<String> downstream = upstream
        .take(1)
        .doOnComplete(() -> logDownstreamComplete());
```

Downstream of `take(1)` sees **`onComplete`** while upstream receives **`CANCEL`**. If the Memory Advisor sits upstream of `take(1)`, it can be cancelled before aggregating.

Therefore, always note **which segment of the pipeline a hook observes**.

## 7. Symptoms → Hypotheses to Verify

| Real-world symptom | First cause to check | Evidence to look for |
| --- | --- | --- |
| UI shows a few words then stops; memory holds only user | Stream error/cancel/timeout | `doOnError`, `doFinally(CANCEL)`, gateway trace |
| UI shows all words yet assistant missing in DB | Very late cancel, callback skipped, or write error | Terminal signal, spy `add(A)`, repo error |
| UI shows full text; `get` has assistant missing the tail | Response aggregation, tool chunks, truncation/serialization | Compare deltas vs. assistant `getText`/metadata |
| `get` has U/A intact; next turn forgets | Wrong conversation ID, different bean/repo, window eviction | Masked ID log, bean/instance, window |
| Fails only on streaming; `.call()` works | Different `StreamAdvisor` path or aggregation | Compare call/stream on same fixture |
| Happens only on tab close / Stop click | Subscriber cancellation | `SignalType.CANCEL` upstream |
| Happens only in production after deploy | Another pod uses in-memory repo, distributed race | Pod ID, storage backing, fake sticky-session |
| Happens only with tool calls | Multi-round stream, tool-result filtering, unsupported repo | Message roles/tool IDs, Advisor order |
| Saved initially yet gone minutes later | TTL/eviction/clear/cleanup | Retention config, timestamps, delete traces |
| Every retry adds another UserMessage | Retries lacking turn ID/idempotency | Request IDs, `add(U)` counts |
| SSE fails with 200 OK and partial text | Headers flushed before backend error | `onError` after `onNext`, HTTP trace |
| Turn A overwritten when B sends concurrently | Read–modify–write race | Concurrent requests on one conversation |

Never fix every symptom by raising `maxMessages` or extending timeouts. Distinct causes require distinct checks.

## 8. Fast Diagnostic Workflow in One Reproducible Turn

Use **one fresh test conversation** and a mock model response emitting 3 chunks. Collect six signals:

```text
A. requestId, conversationId (opaque/masked), podId
B. Chunk count produced by ChatClient
C. SSE chunk count emitted by controller
D. Termination: COMPLETE, ERROR, or CANCEL
E. Did Memory Advisor invoke add(assistant), and did it succeed?
F. After publisher terminates: what does chatMemory.get(id) hold?
```

Interpretation:

- **B yes, C no** → controller/map/filter/gateway or client transport.
- **C yes, D=CANCEL** → subscriber cancelled; do not conclude model or memory “lost data”.
- **D=COMPLETE, E no** → check whether Memory Advisor is in the stream chain, aggregator, or short-circuited.
- **E throws exception** → persistence, serializer, or backend issue.
- **E succeeds, F missing** → different ID/repository instance, eviction, TTL, race, or read replica.
- **F intact yet next turn forgets** → next request uses different conversation ID, memory not loaded into prompt, or stripped by another Advisor.

This checklist isolates the failing layer **before opening raw prompt logs**, reducing privacy risk.

## 9. Step 1 — Verify the Right Streaming Path Is Invoked

A typical controller uses `ChatClient.stream().content()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

final class StudyChatService {

    private final ChatClient chatClient;

    StudyChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    Flux<String> streamAnswer(
            String authorizedConversationId, String question) {

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .stream()
                .content();
    }
}
```

This assumes:

- `chatClient` has `MessageChatMemoryAdvisor` registered on its builder if automatic persistence is desired.
- `authorizedConversationId` had access verified on the server.
- The project uses the compatible legacy `ChatMemory` API; newer versions can use `MemoryAdvisor.CONVERSATION_ID`/Session Memory.
- The controller or framework will **subscribe** to the returned Flux.

**Never call `chatMemory.add(...)` manually for the same turn** when the Advisor already manages persistence. Dual-writes create duplicate U/A messages or misordered turns.

### Inspect Your Actual Code

Many apps define two `ChatClient`s: the regular client has Memory Advisor attached while a dedicated streaming client **forgot `defaultAdvisors(...)`**. Result: `.call()` remembers, `.stream()` forgets. Inspect the exact bean/instance and Advisor list on both paths.

## 10. Step 2 — Never Manually Subscribe Inside a Controller

Anti-pattern:

```java
@GetMapping("/stream")
Flux<String> stream(String question) {
    Flux<String> flux = chatService.streamAnswer(id, question);

    flux.subscribe(chunk -> log.debug("chunk={} ", chunk));

    return flux;
}
```

With a cold `Flux`, every `subscribe()` can launch **an independent model turn**. The controller subscribes once to log, then the framework subscribes again to write the HTTP response, triggering two turns:

```text
Subscription #1: log/debug -> model #1 -> memory write #1
Subscription #2: HTTP/SSE  -> model #2 -> memory write #2
```

This can cause:

- Two different responses.
- Duplicate or overwritten messages in ChatMemory.
- One subscription completing while the other cancels.
- Traces showing “saved” for model #1 while the UI reads model #2's output.

The right way is **attaching Reactor operators to the same pipeline and returning the publisher**:

```java
@GetMapping(value = "/stream", produces = "text/event-stream")
Flux<String> stream(String question) {
    return chatService.streamAnswer(id, question)
            .doOnNext(chunk -> metrics.countChunk());
}
```

`id` and `metrics` here are illustrative variables; production endpoints must resolve conversation IDs through an authorization service.

### Hot/Shared Fluxes Do Not Automatically Fix Everything

`share()` or `cache()` alters subscription behavior, yet introduces lifecycle, replay, memory, and user-scoping hazards. Never slap them on just to mask double-subscription symptoms without clearly defining stream ownership.

## 11. Step 3 — Determine Whether the Client Cancelled the Subscription

Downstream causes of stream cancellation:

- User clicks Stop, closes the tab, or navigates away.
- JavaScript `AbortController.abort()` aborts `fetch`.
- Mobile app switches networks or enters background.
- Proxy/load balancer closes the SSE connection.
- Server or gateway timeout.
- Reactor `take(n)`, `takeUntil(...)`, `timeout(...)`, or `switchMap(...)` cancels upstream.
- UI fires a new request before the old one finishes.
- A transformer renders a UI response and terminates early.

Example:

```java
Flux<String> truncated = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .take(5);
```

`take(5)` **does not mean “take five chunks and let the model finish cleanly”**. After receiving five items, downstream completes and cancels upstream. If the Memory Advisor needs the full stream to aggregate, the response may never be saved as a complete reply.

### Clients Can Receive the Last Chunk and Still Cancel

The UI receiving the chunk with the final character does not prove upstream `onComplete`. The last chunk and completion are **two separate signals**. If the network drops right between them, the UI looks complete while the repository never reaches commit conditions.

## 12. Step 4 — Use Signal Observers Without Logging Sensitive Data

A wrapper can count chunks, completions, errors, and cancellations:

```java
import java.util.concurrent.atomic.AtomicLong;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

final class StreamSignalProbe {

    static Flux<String> observe(
            Flux<String> source,
            String opaqueRequestId,
            StreamProbeSink sink) {

        return Flux.defer(() -> {
            AtomicLong chunks = new AtomicLong();

            return source
                    .doOnSubscribe(subscription ->
                            sink.started(opaqueRequestId))
                    .doOnNext(chunk -> chunks.incrementAndGet())
                    .doOnError(error ->
                            sink.failed(
                                    opaqueRequestId,
                                    error.getClass().getSimpleName()))
                    .doOnComplete(() ->
                            sink.completed(opaqueRequestId))
                    .doFinally(signal ->
                            sink.terminated(
                                    opaqueRequestId,
                                    signal.name(),
                                    chunks.get()));
        });
    }
}

interface StreamProbeSink {
    void started(String requestId);
    void failed(String requestId, String errorClass);
    void completed(String requestId);
    void terminated(String requestId,
                    String signalType, long chunks);
}
```

This is a **custom helper**, not a built-in Spring AI API. To keep model outputs/errors unaltered, `StreamProbeSink` must have a **best-effort, non-throwing** telemetry implementation. If the sink throws inside `doOnNext` or `doFinally`, instrumentation itself alters pipeline behavior.

### Where to Place Probes

- Right after `ChatClient.stream().content()`: measures chunks/text produced by the client adapter.
- Right before the SSE mapper/controller: measures what leaves toward the client.
- Inside Advisor/ChatModel tests: measures `ChatClientResponse` or `ChatResponse` entering the aggregator.
- Before/at the repository: measures `add(U)`/`add(A)` calls and errors.

**A probe placed downstream of `.take(5)` misses upstream cancellation.** Compare probes at multiple points when suspecting mid-stream truncation.

## 13. Step 5 — Decouple Sending SSE From Completing the Turn

A Spring WebFlux endpoint using `ServerSentEvent`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
final class ChatStreamController {

    private final StudyChatService service;

    ChatStreamController(StudyChatService service) {
        this.service = service;
    }

    @GetMapping(
            value = "/api/chat/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<String>> stream(
            @RequestParam String question) {

        // In production, resolve conversation ID from principal
        // and verify ownership before reading/writing ChatMemory.
        String authorizedId = resolveAuthorizedConversationId();

        return service.streamAnswer(authorizedId, question)
                .map(delta -> ServerSentEvent.<String>builder()
                        .event("delta")
                        .data(delta)
                        .build());
    }

    private String resolveAuthorizedConversationId() {
        throw new UnsupportedOperationException(
                "Implement authenticated conversation resolver");
    }
}
```

**`resolveAuthorizedConversationId` intentionally fails closed**—it is not a complete sample implementation. Never deploy a production endpoint before authorization is wired.

### Receiving SSE Deltas Does Not Mean DONE

A frontend may render each `event=delta` chunk into the UI. If your protocol defines `event=committed`, emit it **only after canonical persistence confirms**. Never emit `committed` inside `doOnComplete` of one segment while the DB write runs detached.

Example protocol contract:

```text
event: delta
data: MessageWindow

event: delta
data: ChatMemory

event: committed
data: turn-9821
```

These events are an **application-defined protocol**, not built-in events emitted automatically by `ChatClient.stream().content()`.

## 14. Step 6 — Verify the Memory Advisor Is Properly Attached

With legacy Spring AI `ChatMemory`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient memoryClient(
        ChatClient.Builder builder, ChatMemory memory) {

    return builder
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build())
            .build();
}
```

Checkpoints:

- `ChatClient.Builder` must match the exact bean used by streaming requests.
- Do not build a separate streaming ChatClient omitting the Memory Advisor.
- Do not accidentally attach the Memory Advisor twice via `defaultAdvisors` and `.advisors(...)`.
- Pass `ChatMemory.CONVERSATION_ID` on every request; never use a shared default ID.
- If using a custom Advisor, verify it implements `StreamAdvisor`, not only `CallAdvisor`.

**`CallAdvisor` only intercepts `.call()`**, while `StreamAdvisor` handles `.stream()`. A custom observer or memory writer implementing only `adviseCall` will do nothing during streaming without `adviseStream`.

## 15. Advisor Order, Short-Circuiting, and Early-Return Branches

An illustrative chain:

```text
AuthorizationGuard
   -> MessageChatMemoryAdvisor
      -> CacheAdvisor
         -> ChatModel
```

If `CacheAdvisor` returns a cached response early without forwarding the stream, an upstream Memory Advisor may observe a different termination path than a standard model stream.

If `AuthorizationGuard` returns early **before** Memory Advisor, downstream memory never runs. For an unauthorized request, that is correct security behavior—not “lost data”.

| Order | Behavior | What to verify |
| --- | --- | --- |
| Guard → Memory → Model | Guard denies | Memory should neither read nor write |
| Memory → Guard → Model | Guard denies | `UserMessage` may already have been written before block |
| Cache → Memory → Model | Cache hit | Downstream memory may not be invoked |
| Memory → Cache → Model | Cache hit | Memory entered; post-processing depends on response |
| Custom StreamAdvisor → Memory | Advisor calls `nextStream` | Memory still has a chance to complete |
| Custom StreamAdvisor → Memory | Advisor skips `nextStream` | Memory never sees the new turn |
| Memory → Custom StreamAdvisor | Advisor shortens/`take`s stream | Memory may see cancel/incomplete aggregation |

Exact ordering follows `getOrder()`, not merely argument order in `defaultAdvisors(...)`. Measure actual execution order when investigating.

## 16. Step 7 — Compare Raw Stream vs. Aggregated Content

`.stream().content()` is a text-only projection of responses. With tool calls, media, or metadata, never assume manual string concatenation produces a valid `AssistantMessage`.

```text
Model emits:
  chunk #1 -> "I"
  chunk #2 -> " recommend"
  chunk #3 -> " PostgreSQL"
  stream end -> onComplete

Browser displays:
  "I recommend PostgreSQL"

Memory expects:
  A complete AssistantMessage per Advisor contract.
```

With tool calling:

```text
Model round 1 -> Assistant(tool call)
Tool result   -> ToolResponseMessage
Model round 2 -> Assistant(final text)
```

If a custom aggregator mashes chunks and tool metadata into an invalid message, the next call can be rejected by the provider due to an orphaned tool call or missing tool response. Never “fix missing memory” by concatenating with `StringBuilder` into an `AssistantMessage` that drops the tool sequence.

### Differences in Chunk Counts

Models can emit empty chunks, tool-metadata-only chunks, or usage chunks. Therefore:

- `onNext` count does not equal character count.
- `ChatResponse` chunk count does not equal `content()` delta count.
- Final results may include finish reasons, tool calls, or multiple generations beyond plain text.
- An `AssistantMessage.getText()` may be empty while its tool metadata is critical.

**Tests must compare data in its real structural format**, not merely sum text lengths.

## 17. Step 8 — Check Whether add(assistant) Ran and Its Write Outcome

Use a `ChatMemory` spy/wrapper to trace counts:

```text
conversationId=test-C
  get(C)           -> existing history
  add(C, User)     -> invoked/success
  stream chunks    -> 7 emitted
  add(C, Assistant)-> invoked/success/exception
  get(C)           -> persisted history
```

Four states to distinguish:

| State | Conclusion |
| --- | --- |
| **No `add(A)` call** | Check cancel/error, aggregator, Advisor chain |
| **`add(A)` called with empty list** | Check response aggregation, empty assistant, message filtering |
| **`add(A)` throws exception** | Repository/serialization/transaction error; never assume rollback |
| **`add(A)` returns normally yet readback misses it** | Different ID/repo, eviction, TTL, race, replica, or backend bug |

Never rely solely on a “Model completed” log line. That log can fire **before** the repository confirms persistence.

### Note on Event Provenance

Mark “write committed” only when the storage adapter confirms per contract. Over databases/networks, a post-commit timeout leaves true state **unknown**—reconcile by turn ID rather than blindly retrying.

## 18. Step 9 — Verify the Right Conversation ID at Every Layer

A frequent bug:

```text
Streaming request:
  conversationId = "chat-123"

User's next turn:
  conversationId = "session-123"

Repository:
  ["chat-123"] holds the reply, ["session-123"] is empty.
```

Or the frontend generates a new UUID on every render, reconnect, or tab. Here memory wasn't lost: **the new turn read the wrong key**.

Measure (masked/hashed) at each checkpoint:

1. Controller receives authenticated ID.
2. `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))`.
3. Memory Advisor calls `get/add` with that ID.
4. Repository writes under the matching physical key/namespace.
5. Next turn sends the same authorized ID.

IDs must be authorized per owner/tenant; knowing an ID never grants read access. In multi-tenant apps, prevent raw ID collisions that would mix memories.

## 19. Step 10 — Avoid Reading From a Different Repository or Pod

In multi-instance deployments:

```text
Request A -> pod-1 -> InMemoryChatMemoryRepository #1 -> saves A
Request B -> pod-2 -> InMemoryChatMemoryRepository #2 -> does not see A
```

The UI finishes streaming cleanly yet the next turn forgets, even though `add(A)` succeeded on pod-1. This is not a Reactor bug.

| Configuration | What to check |
| --- | --- |
| `InMemoryChatMemoryRepository` | Data lives only inside one JVM/instance |
| JDBC repository | Same datasource, schema, DB, transaction visibility |
| Redis/Mongo/Cassandra | Namespace/keyspace/collection/TTL, replication and consistency |
| Cache layer | Stale cache or reading from a different endpoint |
| Kubernetes | Pod ID, restarts, rollouts, session affinity |
| Multiple `ChatMemory` beans | Which bean Advisor uses vs. which bean service reads |
| Environments | Dev/staging/prod URLs mixed up |

**Sticky sessions are not a durable solution for conversation memory** when data must survive restarts or pod rescheduling. Use a supported durable backend and test the real topology.

## 20. Step 11 — Distinguish Missing Data Caused by Window Eviction

`MessageWindowChatMemory` keeps a finite message count, 20 by default per current docs. When exceeding `maxMessages`, older messages are evicted; current releases use turn boundaries to avoid retaining half of a tool turn.

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

Suppose turns include user, assistant, and tool messages:

```text
U1 A1
U2 Assistant(toolCall) ToolResponse A2
U3 A3

maxMessages=6
```

Actual message count can exceed the cap, causing one or more **older turns** to be dropped whole. Users may have seen A1 or A2 in the UI while `chatMemory.get` several turns later no longer holds them. That is **policy eviction**, not necessarily a streaming write bug.

### Test to Isolate the Cause

- Start a fresh conversation with a large window and a very short turn.
- Read back **right when the stream completes**.
- Verify the expected assistant message is present.
- Then add turns until the window evicts and compare behavior.
- Separate **“never saved”** from **“saved then evicted”**.

Never use `MessageWindowChatMemory` as a full transcript for UI history or auditing if policy permits eviction.

## 21. Step 12 — Check Repository Serialization, Especially With Tool Calls

Several legacy Spring AI repositories **do not persist full tool-call messages**. Current docs note limitations in JDBC, MongoDB, and Cassandra for `AssistantMessage`s containing tool calls and `ToolResponseMessage`s.

For a streaming turn with tools:

```text
UI:
  "Looking up..."
  "Found 3 classes."
  "You can register for class B."

Repo readback:
  U1, A(final)            <- may contain only the final reply
```

Not necessarily a bug: `MessageChatMemoryAdvisor` defaults to sitting **outside the tool loop** and typically persists only the user message and final assistant message, not every intermediate tool call/output.

However, if:

- Memory writes an `AssistantMessage` carrying tool-call IDs without its tool results,
- The backend filters out tool messages on save,
- And the provider rejects the next turn with HTTP 400,

then that is a **history validity bug**, not merely “missing text”. For setups streaming tool-call responses, write regression tests for your exact version. A public Spring AI issue has documented a case where merging tool-call chunks with final text produced orphaned tool calls under a specific setup.

**Avoid forcing all tool events into history when the backend does not support them.** If you need the full tool loop persisted, evaluate Session Memory with a tool-supporting repository or a dedicated business event store.

## 22. Step 13 — Client Reconnects Can Alter Turn Semantics

With `EventSource`, browsers reconnect automatically per protocol. With `fetch` + custom SSE, frontends often retry on network errors.

If each reconnect starts **a brand-new model stream**:

```text
Attempt 1:
  requestId = r1
  stream emitted 40 chunks, network drops

Attempt 2:
  requestId = r2  <-- newly generated
  model restarts from scratch, produces different output
```

The UI sometimes stitches attempt 1's text and attempt 2's text into one block while ChatMemory stores only attempt 2. Users perceive “I saw more than memory remembers”.

### How to Handle It

- Assign a single `turnId`/`requestId` to the **send intent**, not per TCP connection.
- Assign an `attemptId` per execution attempt.
- Never concatenate outputs from two attempts into one assistant reply without clear boundaries.
- If resume is needed, the server needs proper **stream replay/logging**. `Last-Event-ID` does not make ChatModel resume mid-generation.
- Retries after timeout must check turn status/idempotency and side effects, especially with tool calls.
- If a `COMMITTED` result already exists, return the saved result instead of calling the model a second time.

## 23. Step 14 — Use a Turn Ledger to Separate “Generated” From “Saved”

An application-designed state table:

```text
turn_id, conversation_id, request_id, status
  RECEIVED
  STREAMING
  MODEL_COMPLETED
  PERSISTING
  COMMITTED
  CANCELLED
  FAILED
  UNKNOWN
```

These **are not built-in Spring AI enums**. They distinguish:

| Status | Meaning |
| --- | --- |
| `STREAMING` | A turn is actively emitting chunks |
| `MODEL_COMPLETED` | Valid completion received from model |
| `PERSISTING` | Writing transcript/response |
| `COMMITTED` | Persistence confirmed per policy |
| `CANCELLED` | Subscriber cancelled; do not assume complete assistant |
| `FAILED` | Classified failure per taxonomy |
| `UNKNOWN` | Timeout/crash left true persistence outcome uncertain |

### When Is a Ledger Needed?

- The UI must distinguish “saved” from “pending save”.
- Safe retry/status polling is required after disconnect.
- Tool calls or external side effects occur.
- Full transcripts are needed without window eviction.
- Multiple replicas require strict turn ordering.

The ledger and canonical transcript should usually be **separate** from the working `MessageWindowChatMemory`. Memory windows can evict and cannot confirm transaction status.

## 24. Step 15 — Why Saving Every Chunk Into ChatMemory Is an Anti-Pattern

A seemingly quick fix:

```java
// ANTI-PATTERN: never use this to persist the final answer.
return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doOnNext(chunk ->
                chatMemory.add(
                        conversationId,
                        new AssistantMessage(chunk)));
```

Consequences:

1. One turn spawns dozens or hundreds of tiny `AssistantMessage`s.
2. `maxMessages` evicts rapidly and can wipe the turn.
3. Errors/cancels leave partial fragments with no status.
4. Synchronous repository calls run per chunk, blocking the event loop.
5. If Memory Advisor also writes on completion, **it double-writes**.
6. Chunks may be text-only, dropping tool calls, media, and finish reasons.
7. Retries/duplicates bloat data and scramble chronology.

**Never fix a missing commit by turning every delta into an independent conversation record.** Stream deltas to the UI for display, and persist the final result through aggregation/turn writers with clear policy.

## 25. Step 16 — Do Not Use collectList Before Returning if You Still Want Streaming

`collectList()` waits until the publisher completes before building a list:

```java
Mono<List<String>> all = tokenFlux.collectList();
```

If you write:

```java
return tokenFlux
        .collectList()
        .flatMapMany(chunks -> {
            saveAll(chunks);
            return Flux.fromIterable(chunks);
        });
```

then the browser **receives nothing while the model generates**, blocked until `collectList` finishes. This is **buffer-to-completion**, not streaming UX.

An architecture may choose this if it **must emit responses only after commit**, provided it explicitly accepts the latency/UX trade-off—never advertise it as real-time token streaming.

## 26. Fix Path A — Keep Built-In Memory Advisor and Fix Stream Lifecycle

For standard chat memory requirements, prefer **keeping a single write owner**:

1. `ChatClient` has the version-matched `MessageChatMemoryAdvisor`.
2. Use `.stream()` on the right path.
3. Return `Flux` to WebFlux without calling `subscribe()` yourself.
4. Do not blindly apply `take(n)` or `onErrorComplete` before the aggregation point.
5. Keep the same authorized `conversationId`.
6. Allow the publisher to reach `onComplete` normally.
7. Verify readback after completion in tests.
8. If callback/save fails, fix the repository/memory backend rather than stacking a second manual save on top of the Advisor.

### OnErrorResume Can Mask Root Causes

Anti-pattern:

```java
return source.onErrorResume(error ->
        Flux.just("An error occurred, please try again."));
```

Placed in the wrong spot, downstream sees **normal `onComplete`** after the fallback emits text, while an upstream Memory Advisor received `onError`. The UI displays the error text as if it were a successful assistant reply that memory failed to retain.

Use fallbacks only when **explicitly modeled** as error events rather than committed model replies. Record turn status in a ledger if needed.

## 27. Fix Path B — Orchestrate Completed Turns Manually Without Running Memory Advisor Alongside

If business rules mandate **the UI only marks “turn complete” after persistence succeeds**, build a dedicated pipeline:

```text
User message + authorized conversation
          |
          v
Read committed history
          |
          v
Model.stream() -> delta -> browser (real-time display)
          |
          v
Upstream onComplete
          |
          v
Validate final assistant content/tool state
          |
          v
Commit U/A (transaction, idempotency by turnId)
          |
          v
Emit "committed" event -> UI closes turn
```

This is a **custom turn-persistence** pattern, not a built-in flag on `MessageChatMemoryAdvisor`.

### Text-Only Illustration: Stream Deltas First, Commit Then Emit ACK

```java
import org.springframework.http.codec.ServerSentEvent;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

interface CompletedTurnWriter {
    // Must execute transactionally/idempotently with authorization checks.
    void commit(String conversationId, String turnId,
                String userQuestion, String assistantText);
}

final class CommitAcknowledgedSse {

    private final CompletedTurnWriter writer;

    CommitAcknowledgedSse(CompletedTurnWriter writer) {
        this.writer = writer;
    }

    Flux<ServerSentEvent<String>> stream(
            String authorizedConversationId,
            String turnId,
            String question,
            Flux<String> modelTextTokens) {

        return Flux.defer(() -> {
            StringBuilder collected = new StringBuilder();

            Flux<ServerSentEvent<String>> deltas = modelTextTokens
                    .doOnNext(collected::append)
                    .map(token -> ServerSentEvent.<String>builder()
                            .event("delta")
                            .data(token)
                            .build());

            Mono<ServerSentEvent<String>> committed =
                    Mono.fromCallable(() -> {
                        if (collected.isEmpty()) {
                            throw new IllegalStateException(
                                    "Model returned no text");
                        }

                        writer.commit(authorizedConversationId,
                                turnId, question, collected.toString());

                        return ServerSentEvent.<String>builder()
                                .event("committed")
                                .data(turnId)
                                .build();
                    }).subscribeOn(Schedulers.boundedElastic());

            // Begin commit ONLY AFTER the token stream completes.
            return deltas.concatWith(committed);
        });
    }
}
```

### What Is Guaranteed — and What Is Not?

- `deltas` emit to the UI as tokens arrive; it is not `collectList()` waiting for completion.
- `concatWith(committed)` executes only after `modelTextTokens` **completes normally**.
- If commit throws, the stream emits `onError` instead of a bogus `committed` event.
- `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` keeps blocking I/O off the Reactor event loop.
- `Flux.defer(...)` allocates a fresh buffer per subscription, avoiding shared `StringBuilder`s across turns.

**Limitations:** this is a **text-only custom pipeline example**—it does not handle tool calls/media, does not perform authorization itself, does not run a transaction itself, cannot guarantee browser ACK receipt, and does not persist partial output if the subscriber cancels before completion. `CompletedTurnWriter` requires a real implementation with unique turn IDs, transactions, and retry states. `modelTextTokens` must not also be written to the same canonical transcript by another Memory Advisor.

### When Commit Succeeds Yet the ACK Is Lost

If the server committed and then lost the connection while sending `committed`, the client **is unsure** whether it saved. On retry, query status by `turnId` and return the committed result instead of automatically re-invoking the model.

## 28. Fix Path C — Persist Partial Responses With Explicit Status

Some applications want to recover streamed text when a stream drops mid-flight. You can persist **partial chunks** in a dedicated event store/turn ledger with its own retention:

```text
turnId=r-5
status=STREAMING
chunks=[1,2,3]
lastSequence=3

Client cancels
status=CANCELLED
chunks=[1,2,3]
assistantFinal=false
```

Rules:

- Never promote a partial into a complete `AssistantMessage` without marking it.
- Attach sequence numbers/idempotency to chunks to avoid duplicates on reconnect.
- Enforce size limits and retention TTLs on partial data.
- When the model uses tool calls, persist structured events rather than plain text alone.
- Feed partials into subsequent turn prompts only when business policy explicitly allows it.
- Never use incomplete output to assert a transaction or tool action succeeded.

This is a **different strategy from the ChatMemory window**, suited for stricter audit or resume requirements.

## 29. Avoid Blocking the Event Loop on Repository Writes

A JDBC `ChatMemoryRepository` or synchronous driver can block threads. A pipeline like:

```java
Flux<String> bad = modelTokens
        .doOnComplete(() ->
                chatMemory.add(conversationId,
                        new AssistantMessage(completedText)));
```

introduces risks:

- Runs synchronous DB calls on the signal-emitting thread.
- Saves the response inside a side-effect hook with no ACK protocol.
- `completedText` may not be validly aggregated.
- If Memory Advisor also saves, double-writes occur.

**Fix:** use the built-in Advisor's scheduler/adapter per your version, or in a custom turn pipeline append an offloaded `Mono.fromCallable`/`fromRunnable` as shown in section 27. Never call `subscribe()` yourself to fire-and-forget persistence while reporting immediate success.

### A Scheduler Does Not Solve Race Conditions

`boundedElastic` avoids blocking the event loop, yet does not create transactions, serialize two turns on one conversation, or make two `saveAll` calls atomic. Serialize/coordinate concurrency at the proper layer.

## 30. Intermittent Bug: Multiple Concurrent Requests With One Conversation ID

Suppose questions U1 and U2 arrive before U1's stream finishes:

```text
t0: Request U1 -> ChatMemory.get(C) -> H
t1: Request U2 -> ChatMemory.get(C) -> H or H+U1
t2: Stream U2 completes -> saves U2/A2
t3: Stream U1 completes -> saves U1/A1
```

With repositories built on `findByConversationId + saveAll`, **lost updates** happen; in other pipelines, responses can still land out of intended UI order.

Recommendations:

1. Define **whether one conversation permits multiple concurrent active turns**.
2. If serialization is required, use per-conversation queues/actors/locks enforced across multiple replicas.
3. Use turn sequences/request IDs to identify turns.
4. Never rely solely on local `synchronized` blocks across multi-pod deployments.
5. Test reverse-order stream completion deterministically using latches/test harnesses.
6. If the user stops U1 and sends U2, transition U1 to `CANCELLED`/`UNKNOWN` before proceeding per policy.

Never assume `ConcurrentHashMap` inside the in-memory repository guarantees an atomic transaction across an entire turn.

## 31. Distinguishing Short-Term Memory, Transcripts, and Vector Memory

| Store | What may be written on stream completion? | Where to inspect if data is missing? |
| --- | --- | --- |
| `ChatMemory` / `MessageChatMemoryAdvisor` | User and assistant per Advisor lifecycle | Aggregate callback, `add(A)`, window |
| Canonical transcript (custom) | Full turn / turn status per policy | Commit, event log, idempotency |
| `VectorStoreChatMemoryAdvisor` | Semantic memory Documents for user/assistant | Embedding/write, filters, retrieval lag |
| Session Memory | Session events/messages with view/compaction | Write filter, event IDs, turn lifecycle |
| UI cache/history | Deltas and rendered messages | Reconnect, local storage, deduplication |
| Provider | Model response | External retention/usage, not app memory |

**Key difference:** `MessageChatMemoryAdvisor` saves sequential messages per conversation, whereas `VectorStoreChatMemoryAdvisor` embeds documents and retrieves by similarity. An answer absent from Vector Store retrieval can be due to filters or similarity—**not necessarily an unwritten record**.

Conversely, `chatMemory.get(id)` holding the full reply does not prove semantic memory indexed the corresponding document. They are two separate stores and policies.

## 32. When Using VectorStoreChatMemoryAdvisor

Trace its dedicated chain:

```text
ChatClient.stream()
  -> VectorStoreChatMemoryAdvisor
  -> embedding/retrieval before model
  -> model delta chunks to UI
  -> response aggregation
  -> embedding + vector write for assistant
  -> similarity query on next turn
```

When UI shows the answer yet next-turn retrieval misses it:

- Was an `AssistantMessage` document created after stream completion?
- Did the embedding service time out or hit 429 after the model emitted text?
- Did Vector Store `add` fail, or is the index not ready yet?
- Is `conversationId` metadata accurate and used by the retrieval filter?
- Did `topK`/threshold filter out the document even though it was saved?
- Does a new replica/index suffer eventual consistency lag?
- Did retention/TTL purge the document or did a duplicate-ID write overwrite it?

Never fix by dropping metadata filters. Doing so risks leaking other users' memories.

## 33. When Using Spring AI 2.1+ Session Memory

Spring AI 2.1 marks `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` deprecated (targeted for removal in 3.0) and introduces **Session Memory** with session events.

Session Memory separates:

- **Append-only event log**: recorded events.
- **Active view**: history injected into the prompt.
- **Write filter**: which messages may be persisted.
- **View/compaction**: what remains visible in prompts.
- **Turn management**: distinguishing tool rounds and turn states per config.

If streaming displays completely yet the next turn misses it, do not jump to a write bug. Possible causes:

1. The session event exists, yet `EventFilter`/active view excludes it.
2. `MessageFilter` dropped the message per policy (e.g., empty assistant).
3. Stream cancelled/errored before saving the response.
4. A new or different session ID was used between requests.
5. Session repository points to another instance or an unsynced backend.
6. A tool round remained incomplete; view excluded invalid messages.

In Session Memory, the built-in advisor configures a scheduler for session operations on call/stream paths; however, **using Session Memory does not automatically provide end-to-end exactly-once semantics** across ChatModel, tools, UI, and database.

## 34. Testing Reactor Signals With StepVerifier

The goal at this layer is proving **where completion vs. cancellation happens** without a real ChatModel.

### Test A: Normal Completion

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class StreamSignalTest {

    @Test
    void allChunksAndOnCompleteAreObserved() {
        AtomicBoolean completed = new AtomicBoolean();
        AtomicReference<SignalType> terminal =
                new AtomicReference<>();

        Flux<String> source = Flux.just("Hel", "lo", "!")
                .doOnComplete(() -> completed.set(true))
                .doFinally(terminal::set);

        StepVerifier.create(source)
                .expectNext("Hel", "lo", "!")
                .verifyComplete();

        assertTrue(completed.get());
        assertEquals(SignalType.ON_COMPLETE, terminal.get());
    }
}
```

### Test B: take(1) Completes Downstream Yet Cancels Upstream

```java
@Test
void takeOneCancelsUpstreamBeforeItCompletes() {
    AtomicBoolean upstreamCompleted = new AtomicBoolean();
    AtomicReference<SignalType> upstreamTerminal =
            new AtomicReference<>();

    Flux<String> upstream = Flux.just("Hel", "lo", "!")
            .doOnComplete(() -> upstreamCompleted.set(true))
            .doFinally(upstreamTerminal::set);

    StepVerifier.create(upstream.take(1))
            .expectNext("Hel")
            .verifyComplete();

    assertFalse(upstreamCompleted.get());
    assertEquals(SignalType.CANCEL, upstreamTerminal.get());
}
```

**This is the single most illuminating test for the symptom:** a downstream layer sees normal completion while an upstream Memory Advisor awaiting the model stream receives `CANCEL`.

### Test C: onError After Emitting Chunks

```java
@Test
void chunksCanBeVisibleBeforeFailure() {
    AtomicBoolean completed = new AtomicBoolean();
    AtomicReference<SignalType> terminal =
            new AtomicReference<>();

    Flux<String> source = Flux.concat(
            Flux.just("Part", "ial"),
            Flux.error(new IllegalStateException("provider failed"))
    )
    .doOnComplete(() -> completed.set(true))
    .doFinally(terminal::set);

    StepVerifier.create(source)
            .expectNext("Part", "ial")
            .expectError(IllegalStateException.class)
            .verify();

    assertFalse(completed.get());
    assertEquals(SignalType.ON_ERROR, terminal.get());
}
```

Tests B and C **do not directly verify what Spring AI persisted**; rather, they verify the exact Reactor semantics that allow text on screen while “on-completion” persistence callbacks never run.

## 35. Integration Testing Memory Advisor With a Fake ChatModel

A deterministic test should use:

- A fresh `InMemoryChatMemoryRepository` per test.
- `MessageWindowChatMemory` with a sufficiently large window.
- `MessageChatMemoryAdvisor` wired onto `ChatClient`.
- A fake `ChatModel` whose `stream(...)` emits controlled chunks (no provider calls).
- Distinct `conversationId` and `requestId`, zero production data.
- A `ChatMemory` spy or recording repository measuring write counts and timing.

### Test Matrix

| Test | Model stream | Client subscription | Expectation to verify |
| --- | --- | --- | --- |
| I1 | 3 chunks + complete | Consumes all | Assistant saved per release when write succeeds |
| I2 | 2 chunks + error | Received partial | Does not assume complete assistant |
| I3 | 3 chunks | `take(1)` | Upstream cancels, no committed completed assistant |
| I4 | 3 chunks + complete | Repository throws on `add(A)` | Error propagated/observed, no fake “saved” |
| I5 | 3 chunks + complete | Different conversation ID on readback | Detects key mismatch |
| I6 | 3 chunks + complete | Two `ChatMemory` beans | Detects reading/writing different instances |
| I7 | 3 chunks + complete | Very small window | Distinguishes eviction from unsaved |
| I8 | Tool-call chunks | Emits tool metadata too | Verifies role/tool-ID history and next-turn replay |
| I9 | Two parallel streams | Complete out of order | Detects lost updates/interleaving |
| I10 | 3 chunks + complete | SSE disconnect | Observes `CANCEL` and turn state |
| I11 | 3 chunks + complete | JDBC/backend failure | Distinguishes serializer/write/callback errors |
| I12 | Stream cache hit/short-circuit | Skips model call | Checks whether Memory Advisor ran |

### Proper Assertions

```text
Given:
  memory(id)=[]

When:
  fakeModel streams("A", "B", "C") -> onComplete
  subscribe to completion

Then:
  memory.get(id):
    Contains valid UserMessage.
    Contains final AssistantMessage with text "ABC"
    Roles and chronology are accurate.
    Does NOT contain three separate AssistantMessages "A", "B", "C".
    Other conversations are unchanged.
```

**Expectations must match your exact version and config**: if an implementation filters empty responses or handles tool loops differently, adjust tests with clear justification rather than forcing passes. For stream error/cancel cases, assert **your product policy** before drawing conclusions about the framework.

## 36. Testing to Catch Double-Subscription Bugs

A simple publisher can count subscriptions:

```java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicInteger subscriptions = new AtomicInteger();

Flux<String> cold = Flux.defer(() -> {
    subscriptions.incrementAndGet();
    return Flux.just("A", "B", "C");
});

StepVerifier.create(cold)
        .expectNext("A", "B", "C")
        .verifyComplete();

assertEquals(1, subscriptions.get());

// Any extra subscription can trigger an extra execution.
StepVerifier.create(cold)
        .expectNext("A", "B", "C")
        .verifyComplete();

assertEquals(2, subscriptions.get());
```

This tests **cold publisher** behavior without Spring AI. In integration tests, put a counter on the fake ChatModel and assert that a real HTTP/SSE request **never accidentally invokes the model twice** due to debug `subscribe()`, logging helpers, or uncontrolled retries.

## 37. Testing Custom Completed-Turn ACK to Never Report Success Before Commit

With `CommitAcknowledgedSse` from section 27 and a fake `CompletedTurnWriter`:

```text
Case A: stream "A","B","C" onComplete, writer succeeds
  UI sees deltas A,B,C.
  Writer.commit(id, turnId, question, "ABC") called exactly once.
  UI sees committed event after commit.

Case B: stream "A","B" then onError
  UI may have seen A,B.
  Writer.commit is NOT called.
  UI never sees committed.

Case C: client cancels after delta A
  Writer.commit is NOT called.
  UI never sees committed.

Case D: model onComplete yet writer throws exception
  UI saw deltas.
  Publisher emits onError; never emits committed.

Case E: writer succeeds yet ACK never reaches browser
  Status query by turnId returns COMMITTED.
  Retry does not call model again.
```

**This is an application contract, not Spring AI's default.** Tests must verify status/repository state, not merely count `Flux` events.

## 38. Backend and Real-Environment Verification Matrix

| Layer | What to verify |
| --- | --- |
| Spring AI BOM | `MessageChatMemoryAdvisor`, `ChatClientMessageAggregator`, and release lifecycle |
| ChatClient bean | Stream route uses the right Advisor |
| Reactor pipeline | `onNext`/`onComplete`/`onError`/`cancel` at multiple points |
| Frontend | Do Stop/`AbortController`/reconnect cancel the source? |
| SSE/HTTP | Proxy timeouts, buffering, HTTP connection close |
| Model provider | Finish reasons, tool metadata, stream errors |
| Memory policy | `maxMessages`, turn-boundary eviction, system preservation |
| Repository | Same instance/DS/namespace, write latency, exceptions |
| Serialization | Assistant text, tool calls, tool-result support |
| Transaction | Write ACKed vs. post-commit timeout |
| Concurrency | Two turns on one ID, lost updates, ordering |
| Scheduler | Is blocking I/O running on an event loop? |
| Security | Authorization before memory, no raw prompt logging |
| Vector memory | Embeddings, filters, index lag, and TTL |
| Deployment | Rolling restarts, replica routing, stale caches |
| Session Memory | Session ID, event filters, message filters, active view |

Never change model, repository, Advisor order, and timeouts simultaneously while debugging: you lose the ability to isolate root causes.

## 39. Production Incident Runbook

### Phase A — Scope Without Exposing Content

1. Obtain a masked `requestId` and `conversationId` from support.
2. Verify environment, pod, and proper permissions.
3. Pull chunk count metrics, duration, and Reactor terminal signals.
4. Check whether the callback/`add(A)` and DB ACK occurred.
5. Never ask users to paste full prompts or secrets into debug logs.

### Phase B — Reproduce With Harmless Synthetic Data

6. Create a fresh test conversation with one short question and fixed output.
7. Run both `.call()` and `.stream()` against the same memory fixture.
8. Test normal stream completion.
9. Test cancelling after the first chunk, then test `onError`.
10. Test routing the next request to another pod.

### Phase C — Fix the Exact Failing Layer

11. Missing Advisor: fix streaming client wiring.
12. Double-subscribe: remove redundant subscriptions.
13. Client cancel: adjust UX/protocol or add a partial-turn policy.
14. Repository errors: fix connections/serialization, add status/reconciliation.
15. Window eviction: raise limits per requirements or separate full transcripts.
16. Broken tool history: adjust Advisor/tool-loop/backend or Session Memory.
17. Concurrency: serialize turns per conversation or use optimistic versioning.

### Phase D — Verify and Prevent Recurrence

18. Re-run completion/error/cancel tests.
19. Inspect persisted data and the **next turn's** prompt.
20. Add safe metrics/tracing and alerts on failure windows.
21. Document the contract: when the UI may mark a turn “saved”.
22. Keep version-pinned regression tests running before every BOM upgrade.

## 40. Post-Fix Release Checklist

| Question | Required evidence |
| --- | --- |
| Does the stream route use the same memory ChatClient? | Bean/Advisor trace |
| Is the right conversation ID passed? | Context and readback match keys |
| Any early unsubscribe/cancel? | `doFinally(CANCEL)` upstream |
| Did `onComplete` reach the aggregator? | Test/trace at exact boundary |
| Did `add(A)` execute? | Repository spy/metrics |
| Did the write succeed? | Backend ACK / transaction log |
| Does readback hold the full response? | Roles, text, tool metadata |
| Any post-write eviction? | `maxMessages`/turn-boundary test |
| Are there two subscribers? | Fake model call / subscription count |
| Any cache/short-circuit? | Advisor chain order and outcome |
| Are streamed tool calls valid? | Tool IDs/results, next-turn replay |
| Cross-pod / cross-DS reads/writes? | Pod, schema, namespace |
| Proper retry/resume? | `turnId`/idempotency/status |
| Does UI separate “generating” from “saved”? | Event/UX contract |
| Is DB blocking offloaded? | Thread/latency trace |
| Any sensitive-data risk? | Redaction/log retention |
| Does Session Memory view hide messages? | Event log vs. active view |
| Real error/cancel tests executed? | Automated deterministic tests |

## 41. Self-Assessment Questions

1. Why does the UI displaying three chunks not prove `MessageChatMemoryAdvisor` saved the assistant message?
2. How do `onNext` and `onComplete` differ?
3. Why can `doFinally` execute even when a stream fails?
4. How does `SignalType.CANCEL` differ from `SignalType.ON_COMPLETE`?
5. When `take(1)` completes downstream, what signal does upstream receive?
6. Through which mechanism does `MessageChatMemoryAdvisor`'s assistant-save callback receive streamed data?
7. If `add(U)` succeeds yet the model errors, what state can memory be in?
8. If `add(A)` throws an exception, is it guaranteed nothing wrote to the DB?
9. Why can a cold `Flux` call the model twice if you `subscribe()` manually before returning it to WebFlux?
10. When a client clicks Stop, is the provider guaranteed to have stopped processing subsequent tokens?
11. Does `ChatMemory.get(id)` missing A always mean A was never saved?
12. How does `MessageWindowChatMemory.maxMessages` differ from a full transcript?
13. Why can two in-memory pods create the illusion of “lost memory”?
14. When using `VectorStoreChatMemoryAdvisor`, do empty similarity results prove the document was never written?
15. Does the default Memory Advisor save every intermediate tool call and result?
16. Why doesn't implementing only `CallAdvisor` cover `.stream()`?
17. Why is saving one `AssistantMessage` per streamed token wrong?
18. Why does calling `collectList()` before SSE fail to preserve real streaming UX?
19. How do you design a `committed` event that never fires before database confirmation?
20. When commit succeeds yet the ACK is lost, what should a client retry do?
21. How do you test `onError` after chunks have already been emitted?
22. Why must mock ChatModel tests pair with repository readback tests?
23. Which effects must be checked when two streams on the same conversation run concurrently?
24. If Session Memory holds the event yet active view omits it, was it definitely a write failure?
25. Which diagnostic data should be logged without storing private content?

## 42. Conclusion

**“Streaming displays yet is not fully saved” is primarily a data-lifecycle problem, not a question of why the model emitted fewer tokens.** A rendered `onNext` chunk does not confirm `onComplete`; downstream completion can correspond to upstream `CANCEL`; model completion does not prove `ChatMemory.add(AssistantMessage)` committed.

With legacy `MessageChatMemoryAdvisor`, verify the **live Advisor, Reactor signals, `ChatClientMessageAggregator` aggregation callback, `add` invocation, and readback under the exact same conversation ID**. Then rule out other causes: eviction, TTL, mismatched repository instances, multiple replicas, tool loops, and serialization.

If business rules require guaranteeing “saved before marking done”, implement **turn state/idempotency, a completed-turn writer, and post-commit ACK events**, rather than writing every delta to ChatMemory or emitting DONE before persistence confirms. For cancelled streams, store partial responses **under a separate status** if needed rather than posing as a completed assistant turn. On Spring AI 2.1+, evaluate Session Memory while still testing completion, cancellation, and recoverability.

A reliable streaming system does more than **emit replies quickly**—it accurately distinguishes **what was generated, what was delivered, what was persisted, and what qualifies to enter the next turn's memory**.

## Official References

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, repositories, and differences from transcripts.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`/`StreamAdvisor`, `StreamAdvisorChain`, and aggregation via `ChatClientMessageAggregator`.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.call()`, `.stream()`, `.content()`, passing conversation IDs.
- [Spring AI – MessageChatMemoryAdvisor source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before/after` and `adviseStream` on the development branch; verify against your release.
- [Spring AI – ChatClientMessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/current-SNAPSHOT/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html): streaming response aggregation utility.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor order relative to the tool loop, repository/role limits.
- [Spring AI – Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): schedulers, streaming, write filters, and session events.
- [Spring AI – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log, active view, and compaction.
- [Project Reactor – Reference Guide](https://projectreactor.io/docs/core/release/reference/): signal lifecycle, `doOnComplete`, `doFinally`, and cancellation.
- [Reactor Test / StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): testing publisher completion, error, and cancellation.
- [Spring AI issue #6340](https://github.com/spring-projects/spring-ai/issues/6340): reported incident example involving streaming and tool calls; do not generalize to all versions/configurations.

*Code snippets mark application abstractions and legacy API assumptions. Before production use, verify your Spring AI BOM, Reactor/Java versions, ChatModel, memory repository, and exact SSE route. Local authoring corresponds to STEP 4; compile/integration testing and academic Content QA occur in STEP 6 per workflow.*
