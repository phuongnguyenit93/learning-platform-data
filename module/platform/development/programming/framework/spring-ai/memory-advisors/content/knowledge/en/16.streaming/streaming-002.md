# Flux Subscription Timing and the Impact of Multiple Subscriptions

In Spring AI, calling `chatClient.prompt().stream().content()` typically returns a **`Flux<String>`** so the application can receive model response chunks over time. Receiving a `Flux` object **does not mean** the entire conversation has finished running, nor does it necessarily mean a network request has even been sent. Most Reactor pipelines for I/O sources are structured so that actual work starts when a **subscriber** attaches.

This creates an important issue for **ChatMemory** and **Advisors**: if the same cold stream (*cold Flux*) is subscribed to twice, downstream processing may run twice—from fetching history, calling `ChatModel`, retrieving context from the Vector Store, to saving new messages. Depending on the implementation and when failures occur, the outcome can be **two text generations, double billing, duplicated history writes, or out-of-order updates**.

This lesson belongs to the **Streaming** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module covers managing context with `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, message window limits, combining semantic memory with Vector Store, and controlling privacy, cost, and consistency. Specifically, this lesson focuses on **when a Flux is subscribed to** and the **consequences of multiple subscriptions**, while presenting safer pipeline patterns.

> **Core rule:** for a cold Flux backed by an AI call, **every subscription can trigger a new execution**. Never call `subscribe()` yourself to log or inspect results and then return that same Flux to WebFlux or another subscriber. When observation is needed, attach Reactor operators onto the same stream that the actual subscriber consumes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **assembly** (pipeline declaration), **subscription**, and **signals** (`onNext`, `onError`, `onComplete`, `cancel`).
2. Explain **cold publisher** vs. **hot publisher** without assuming every Flux behaves identically.
3. Predict when a ChatClient streaming request might re-invoke ChatModel due to multiple subscriptions.
4. Spot manual `subscribe()` bugs in services, controllers, loggers, or test branches.
5. Use `doOnSubscribe`, `doOnNext`, `doOnError`, and `doFinally` to observe without creating extra subscribers.
6. Distinguish the impact of `retry`, `repeat`, `share`, `cache`, and `Flux.defer` on execution counts.
7. Analyze when MessageChatMemoryAdvisor/VectorStore Advisor may write duplicate history or records.
8. Write Reactor tests verifying subscription counts, completion, errors, and stream cancellation.
9. Design HTTP/SSE applications with authorization, correlation IDs, cost caps, and idempotency.

Prerequisites: Java, ChatClient, ChatMemory, and Reactor `Flux`/`Mono` fundamentals.

## 2. Three Distinct Moments: Assembly, Subscription, and Termination

A streaming pipeline progresses through these stages:

~~~mermaid
flowchart LR
    A["1. Assembly\nCreate Flux and attach operators"] --> B["2. Subscription\nSubscriber attaches, requests items"]
    B --> C["3. Signals\nonNext(chunk), onError, or onComplete"]
    C --> D["4. Termination\nComplete, error, or cancel"]
~~~

### 2.1. Assembly — Building the Processing Recipe

~~~java
Flux<String> response = chatClient.prompt()
        .user("Explain Spring AI Memory.")
        .stream()
        .content();
~~~

Here the variable `response` holds a **Publisher**. Depending on the ChatClient implementation and individual Advisors, some initialization or parameter validation may already occur during pipeline construction. **Do not claim unconditionally that all side effects wait for subscribe**. However, for standard cold streaming pipelines, **subscribing** is what triggers fetching data from upstream.

### 2.2. Subscription — Starting or Connecting to the Source

~~~java
response.subscribe(chunk -> {
    // Handle a chunk of content.
});
~~~

`subscribe()` is a **real action**. It creates a subscriber, attaches it to upstream, causes the Publisher to emit data upon demand, and can trigger a request to the model provider. With a cold source, another `subscribe()` call can re-run the entire work.

In a **Spring WebFlux** application, you normally **do not call subscribe manually** in a controller. The controller returns the `Flux`; WebFlux is the component that subscribes to write data to the HTTP response.

### 2.3. Signals — Data, Errors, and Completion

| Signal | Meaning | Notes for AI streaming |
|---|---|---|
| `onSubscribe` | Subscriber receives Subscription | Can observe the start of **one subscription** |
| `request(n)` | Downstream requests up to n more items | Reflects backpressure mechanics, not necessarily n tokens |
| `onNext` | One response chunk is emitted | One item is not necessarily one token or one complete sentence |
| `onComplete` | Stream finished normally | Can perform post-processing once full data is available |
| `onError` | Stream terminated with an error | Previously sent chunks are not automatically retracted |
| `cancel` | Subscriber stops receiving, not an `onComplete` signal | Can leave partial responses and affect memory saving logic |

**Termination** is when one of **complete/error/cancel** is observed. `doFinally` is useful because it observes all three; `doOnComplete` only runs on normal completion.

## 3. Pure Reactor Example: Subscribing Twice Runs Twice

The snippet below needs no AI model and makes the concept concrete:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;

public class ColdFluxDemo {

    public static void main(String[] args) {
        AtomicInteger executions = new AtomicInteger();

        Flux<String> source = Flux.defer(() -> {
            int attempt = executions.incrementAndGet();
            System.out.println("Creating source attempt " + attempt);
            return Flux.just(
                    "attempt-" + attempt + ":A",
                    "attempt-" + attempt + ":B");
        });

        System.out.println("After assembly: " + executions.get());

        source.collectList().block();
        System.out.println("After subscription 1: " + executions.get());

        source.collectList().block();
        System.out.println("After subscription 2: " + executions.get());
    }
}
~~~

Expected logical output:

~~~text
After assembly: 0
Creating source attempt 1
After subscription 1: 1
Creating source attempt 2
After subscription 2: 2
~~~

Reason: `Flux.defer(...)` only invokes the **factory** upon subscription; each subscription creates a new source Publisher. `collectList().block()` in this console example is synchronous **purely for demonstration**; in real WebFlux request handling, never call `block()` to wait for AI responses on an event loop.

**Important detail:** not every `Flux` defers **value computation**. For example:

~~~java
String value = expensiveOperation(); // Executes immediately.
Flux<String> eager = Flux.just(value);
~~~

`Flux.just(value)` emits data on subscribe, but `expensiveOperation()` already ran during **assembly**. To defer the computation itself, use:

~~~java
Flux<String> lazy =
        Flux.defer(() -> Flux.just(expensiveOperation()));
~~~

Therefore, when analyzing code, check **where side effects live**, rather than just seeing `Flux`.

## 4. Cold vs. Hot Publishers: Same Flux Type, Different Semantics

### 4.1. Cold Publisher

A **cold publisher** typically generates or replays data **separately per subscriber**. With an HTTP request or ChatModel call as the source, a new subscription can access external resources all over again.

~~~text
Cold Flux
  ├── Subscriber A → executes source A → chunk A1, A2, ...
  └── Subscriber B → executes source B → chunk B1, B2, ...
~~~

This **does not mean** two subscriptions always yield identical text: the model may produce different outputs due to sampling, external state, or memory access order.

### 4.2. Hot Publisher

A **hot publisher** shares an ongoing emission stream among subscribers. Late subscribers may miss earlier chunks, depending on the replay mechanism.

~~~text
Hot Source
   request → chunk1 → chunk2 → chunk3 → complete
                    │           │
   subscriber A ────┴───────────┴── receives ongoing emissions
                         │
   subscriber B ──────────┴─────── receives from join point
~~~

Operators such as `share()`, `publish()`, and certain `replay`/`cache` configurations can share or replay a source. They **alter the lifecycle contract** and should not be added casually just to reduce request counts.

### 4.3. Comparison Table

| Question | Standard Cold Flux | Shared/Hot Flux |
|---|---|---|
| Do two subscribers trigger two distinct upstreams? | **Possible**, usually yes for cold sources | Can share one upstream while concurrently subscribed |
| Does a late subscriber receive the first chunks? | Usually receives its own sequence from the start | Not guaranteed; depends on share/replay/cache |
| Suitable for broadcasting one AI answer to multiple HTTP clients? | Each client can trigger a separate call | Requires fan-out design, permission isolation, and late-join handling |
| Automatically prevents duplicate writes to ChatMemory? | No | No; depends on lifecycle, retries, and side-effect placement |
| Automatically preserves the entire transcript? | No | No |

**Conclusion:** "One Flux" is a **Publisher object**, not a promise that it represents exactly **one model call** or **one memory write**.

## 5. ChatClient Streaming: Who Is the Subscriber?

A simple service:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

public final class StreamingChatService {

    private final ChatClient chatClient;

    public StreamingChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public Flux<String> answer(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .stream()
                .content();
    }
}
~~~

The snippet above assumes **`ChatClient` already has a default Memory Advisor configured** and `conversationId` was authorized server-side. Passing the ID via `.advisors(...param(...))` only supplies a parameter to the attached Advisor—it **does not register the Advisor a second time**.

For a caller:

~~~java
Flux<String> answer = service.answer(
        "conv-lab-01", "Summarize Java records.");

// At this point we only have a Publisher; no need to call subscribe manually.
return answer;
~~~

In WebFlux, the HTTP framework layer is usually the **real subscriber**. If outer code **subscribes first to log** and then returns `answer`, there will be one subscriber from the logger and a second subscriber from HTTP.

### 5.1. Classic Bug: Subscribing to Log and Returning the Same Flux

~~~java
// ANTI-PATTERN: can trigger two upstream executions.
Flux<String> answer = service.answer(conversationId, question);

answer.subscribe(chunk ->
        log.debug("received chunk length={}", chunk.length()));

return answer; // WebFlux may subscribe a second time!
~~~

Consequences can include:

- two calls to ChatModel instead of one;
- two retrievals from ChatMemory or VectorStore;
- two USER/ASSISTANT write paths for the same conversation ID;
- the logger subscriber receiving different text than the HTTP subscriber;
- delayed HTTP responses due to resource contention;
- higher token usage or API charges than expected.

`subscribe()` generally **does not wait for the stream to finish**; it can kick off an asynchronous task and return immediately. Thus logging and HTTP emission can interleave, making message ordering even harder to predict.

### 5.2. The Right Way: Observing Directly on the Returned Stream

~~~java
Flux<String> answer = service.answer(conversationId, question);

return answer
        .doOnSubscribe(subscription ->
                log.debug("subscriber attached"))
        .doOnNext(chunk ->
                metrics.incrementChunkCount())
        .doOnError(error ->
                log.warn("stream failed: {}",
                        error.getClass().getSimpleName()))
        .doFinally(signal ->
                log.debug("stream terminated: {}", signal));
~~~

`metrics` is an application-provided metrics object, not a default Spring AI API. Most importantly, the code **does not create a second subscriber**. The operators execute when the **primary subscriber** of the HTTP route subscribes and receives signals.

**Do not log raw prompts, chunks, or secret tokens.** When multiple users share infrastructure, use a server-generated correlation ID to link metrics without exposing messages.

## 6. The Role of StreamAdvisor and nextStream

At the Spring AI layer, a **StreamAdvisor** receives a request and `StreamAdvisorChain`, then calls:

~~~java
Flux<ChatClientResponse> downstream = chain.nextStream(request);
~~~

The Advisor layer works with **`Flux<ChatClientResponse>`**, whereas code calling `chatClient.prompt().stream().content()` typically receives **`Flux<String>`**. The two streams are related but **carry different types**.

An Advisor that solely records lifecycle metrics:

~~~java
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class StreamLifecycleAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(StreamLifecycleAdvisor.class);

    @Override
    public String getName() {
        return "stream-lifecycle";
    }

    @Override
    public int getOrder() {
        return 50;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        // Invoke the next chain element once at the chain structure level.
        Flux<ChatClientResponse> source = chain.nextStream(request);

        // Separate timer and counter per subscription.
        return Flux.defer(() -> {
            long startedAt = System.nanoTime();
            AtomicLong chunks = new AtomicLong();

            return source
                    .doOnSubscribe(s ->
                            log.debug("AI stream subscribed"))
                    .doOnNext(response ->
                            chunks.incrementAndGet())
                    .doOnError(error ->
                            log.warn("AI stream error: {}",
                                    error.getClass().getSimpleName()))
                    .doFinally(signal ->
                            log.debug(
                                    "AI stream signal={}, chunks={}, elapsedNs={}",
                                    signal,
                                    chunks.get(),
                                    System.nanoTime() - startedAt));
        });
    }
}
~~~

**Design explanation:**

1. `nextStream(request)` is called **once per `adviseStream` execution**, avoiding accidental chain loops in Advisor code.
2. `Flux.defer` gives **each subscription its own start time and counter** when the downstream Publisher is subscribed to.
3. `doOnNext` counts **ChatClientResponse items**, not exact token counts.
4. `doFinally` observes complete/error/cancel without creating a separate subscription.
5. If the same Publisher is subscribed to twice, the `defer` branch and metrics will run twice. **This Advisor only observes; it does not turn a cold source into a shared source.**

**Limitation:** Spring AI versions may build the chain and preparation steps at different times. If downstream triggers side effects immediately inside `nextStream` during assembly, the timing code above will not capture that work. To measure end-to-end latency accurately, use request/client-level observability and test against your actual version.

## 7. When a Memory Advisor Participates in Streaming

In a conversational request with memory, a typical pipeline looks like:

~~~mermaid
sequenceDiagram
    participant H as HTTP Subscriber
    participant A as Memory Advisor
    participant R as ChatMemoryRepository
    participant L as ChatModel
    H->>A: subscribe()
    A->>R: Read history by conversationId
    R-->>A: Messages
    A->>L: ChatModel.stream(prompt)
    L-->>A: onNext(chunk 1)
    A-->>H: onNext(chunk 1)
    L-->>A: onNext(chunk 2), ...
    A-->>H: onNext(chunk 2), ...
    L-->>A: onComplete
    Note over A,R: Save messages per policy/version
    A-->>H: onComplete
~~~

This is a **conceptual model**, not a guarantee that Spring AI always writes strictly at `onComplete`. Some Advisors record the USER message before calling the model, aggregate ASSISTANT text, or update history on completion; error/cancel paths can yield different states. The key fact is that **re-executing the pipeline can duplicate side effects**.

### 7.1. Same Conversation ID, Two Subscriptions

Suppose:

~~~java
Flux<String> answer = service.answer("conv-01", "Explain Java records.");

// Two independent subscribers:
answer.subscribe(chunk -> consumeForAudit(chunk));
answer.subscribe(chunk -> sendToClient(chunk));
~~~

With a cold source, you may trigger two history reads and two answer generations. If the Memory Advisor writes USER/ASSISTANT messages on each execution, the repository may contain duplicate messages or altered ordering. **Never assert unconditionally that every implementation writes exactly four messages**: it depends on the Advisor, backend, windowing, errors, and concurrency.

Even more dangerous is **two executions for the same ID running concurrently**. Both can read the same initial history and then write results back to the same repository; response order, message count, and updates may no longer reflect a single user turn.

### 7.2. MessageWindowChatMemory Does Not Prevent Duplicate Subscriptions

`MessageWindowChatMemory.maxMessages(20)` bounds the window by message count and turn-preservation rules—**it is not a deduplication filter by request ID**. If history contains duplicates, the window retains less useful context. Shrinking `maxMessages` to cut tokens does not fix the root cause of calling upstream multiple times.

### 7.3. Vector Store Can Also Be Read or Written Multiple Times

When an application uses `VectorStoreChatMemoryAdvisor` or a custom semantic memory pipeline, a duplicate execution can:

- invoke `EmbeddingModel` again for the question or new content;
- run another similarity search;
- create new Documents or write Documents with different IDs;
- increase indexing cost and potentially surface duplicate records in retrieval results.

If creating semantic memory from a chat turn is isolated into a service with idempotency keyed by `turnId`, re-executions can be handled safely. **Do not rely on `Flux.cache()` as your sole long-term deduplication mechanism**; caching only distributes signals within a single Publisher lifecycle, not across a transactional ledger.

### 7.4. Spring AI Version Note

Examples using `ChatMemory.CONVERSATION_ID` and `MessageChatMemoryAdvisor` illustrate the ChatMemory API in Spring AI 1.x/2.0. **Starting in Spring AI 2.1, ChatMemory and MessageChatMemoryAdvisor are marked deprecated**, moving toward **Session Memory** with `SessionService` and Session Advisors. Use the exact API for your project version; do not mix 1.x and 2.1 examples without consulting the migration guide. **Regardless of the memory backend, Reactive Streams rules remain identical:** re-subscribing to a cold publisher can still re-execute upstream and its side effects.

## 8. Retry and Repeat Can Also Increase Subscription Counts

### 8.1. retry Re-subscribes on Error

~~~java
Flux<String> stream = service.answer(conversationId, question)
        .retry(1);
~~~

`retry(1)` allows **one retry when upstream signals an error**, which can produce **up to two subscriptions to the source** if the first attempt fails. With `ChatModel`, this can trigger two network requests and two rounds of memory processing. If the first attempt already emitted some chunks before failing, the retry can restart from the beginning, creating **unnaturally spliced content** over HTTP unless handled by protocol design.

Example:

~~~text
Subscription 1:
  "Java records are..." -> network error

Subscription 2:
  "Records in Java..." -> completes

Subscriber may see:
  "Java records are...Records in Java..."
~~~

This is an **illustration of the risk** of retrying after partial output, not guaranteed output from every model.

**Do not wrap `stream().content()` indiscriminately with retry.** Before retrying, check:

1. Is the error genuinely transient and retryable?
2. Have any chunks already been sent to the user?
3. Does the provider support idempotency or request ID reconciliation?
4. Could memory or the Vector Store already have been updated?
5. What are the total deadline, retry cap, and maximum cost?

When backoff is needed, Reactor provides `retryWhen(Retry.backoff(...))`; **backoff does not automatically ensure idempotency**.

### 8.2. repeat Re-subscribes After Completion

~~~java
Flux<String> repeated = service.answer(conversationId, question)
        .repeat(1);
~~~

With a cold source, `repeat(1)` can **re-run the source again after normal completion**. It does not merely replay previously buffered data. When backed by a `ChatModel` call, you may accidentally issue an extra request with the same question.

### 8.3. Timeout and Cancellation

~~~java
Flux<String> bounded = service.answer(conversationId, question)
        .timeout(java.time.Duration.ofSeconds(45));
~~~

If no signal arrives within the timeout window as configured on the operator, the pipeline can emit an error and cancel upstream. Still, **cancelling a subscription does not guarantee the provider stopped billing or that all side effects were rolled back**. Dispatched calls or persisted records may be irreversible.

Therefore, maintain **turn states** such as `STARTED`, `STREAMING`, `COMPLETED`, `FAILED`, and `CANCELLED` if the business logic requires accurate reconciliation.

## 9. Do share() and cache() Solve This?

### 9.1. share() — Sharing an Active Stream

~~~java
Flux<String> shared = service.answer(conversationId, question)
        .share();
~~~

When multiple subscribers join **an active source simultaneously**, `share()` lets them receive data from one upstream execution. However:

- late subscribers may **miss initial chunks**;
- once all subscribers leave, upstream may be cancelled;
- after the stream finishes or cancels completely, a new subscriber may **trigger a fresh upstream execution**, depending on lifecycle;
- sharing an AI response across multiple users raises **authorization questions about who may see those chunks**.

`share()` is useful for intentional fan-out scenarios, **not as a default replacement for serving one HTTP response to one user**.

### 9.2. cache() — Replaying Received Results

~~~java
Flux<String> cached = service.answer(conversationId, question)
        .cache();
~~~

Once consumption begins, `cache()` retains emitted items and completion/error signals to replay to later subscribers. It can prevent **re-calling upstream** within the lifetime of that exact **`Flux` instance**.

However:

- `cache()` **stores response content in memory**; long streams or high concurrency risk RAM growth.
- Cache can retain an **error signal**; a cached failure will not automatically retry.
- Mis-scoped caching can expose **unauthorized content to other users or tenants**.
- If every HTTP request constructs a new `Flux`, each request has its own cache, providing no cross-request deduplication.
- Caching does not replace an **idempotency** policy for ChatMemory writes, tool invocations, or Vector Store updates.

To bound retention, inspect `cache` overloads with history/TTL and eviction rules, but define your product goals clearly and evaluate the impact on real-time streaming.

### 9.3. Quick Operator Comparison

| Operator | Typical Effect | Guarantees a Single Chat Turn Alone? |
|---|---|---|
| `defer(...)` | Defers source creation until subscribe; runs factory per subscriber | No |
| `doOnSubscribe(...)` | Observes subscription | No; creates no new subscriber |
| `doOnNext(...)` | Observes or applies side effects per item | No; avoid heavy I/O |
| `doFinally(...)` | Observes complete/error/cancel | No |
| `retry(n)` | Re-subscribes on error | **No**; can invoke model multiple times |
| `repeat(n)` | Re-subscribes after completion | **No**; can invoke model multiple times |
| `share()` | Shares an active upstream | No; does not preserve earlier chunks for latecomers |
| `cache()` | Retains and replays items/signals on the same instance | No; only handles replay within one Publisher's lifetime |

## 10. WebFlux Controller: Avoid Manual Subscribing

An appropriate controller example:

~~~java
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/conversations")
public class ChatStreamController {

    private final StreamingChatService chat;
    private final ConversationAccessService access;

    public ChatStreamController(
            StreamingChatService chat,
            ConversationAccessService access) {
        this.chat = chat;
        this.access = access;
    }

    @GetMapping(
            value = "/{id}/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(
            Authentication authentication,
            @PathVariable String id,
            @RequestParam String question) {

        access.requireWriteAccess(authentication, id);

        return chat.answer(id, question)
                .doOnSubscribe(s ->
                        access.recordStreamSubscribed(id))
                .doFinally(signal ->
                        access.recordStreamFinished(id, signal));
    }
}
~~~

`ConversationAccessService` is a **custom application service** for authorization and metrics, not a Spring AI API:

~~~java
public interface ConversationAccessService {
    void requireWriteAccess(
            org.springframework.security.core.Authentication actor,
            String conversationId);
    void recordStreamSubscribed(String conversationId);
    void recordStreamFinished(
            String conversationId,
            reactor.core.publisher.SignalType signal);
}
~~~

**Example limitations:** controller authorization runs before returning the Publisher; if permissions can change while the stream awaits subscription or is emitting, the application needs a session/lease policy, re-checks at appropriate points, and handling for late emissions. If `requireWriteAccess` uses JDBC or blocking I/O in a pure reactive WebFlux stack, offload blocking work to **boundedElastic** or build a reactive auth/DB layer; never block the event loop.

In practice, **GET** may be inappropriate for creating a conversation turn that mutates memory. Products may use **POST** streaming with a request body, SSE, or an equivalent protocol; the GET example illustrates subscription ownership, not a mandatory REST contract.

### 10.1. Why Not Call subscribe in a Controller?

WebFlux is the final consumer of the `Flux`. When a controller calls subscribe itself, it spawns an extra consumer **outside** the pipeline controlled by the HTTP framework. That consumer can keep running even after the HTTP connection drops, inflating costs and causing state drift.

To perform separate auditing work, use an **event service/outbox** with an explicit contract or an inline operator on the primary stream—never silently open a second subscription to the same AI source.

### 10.2. What If You Need Both UI Streaming and Transcript Saving?

Do not save transcripts via:

~~~java
answer.subscribe(transcriptStore::appendChunk); // extra subscriber
return answer;
~~~

Instead, when permitted and backed by an error recovery strategy, keep persistence inside **one pipeline**:

~~~java
return answer
        .doOnNext(chunk -> transcriptBuffer.append(chunk))
        .doOnComplete(() -> transcriptStore.saveCompleted(
                conversationId, transcriptBuffer.toString()))
        .doOnError(error -> transcriptStore.markFailed(conversationId))
        .doOnCancel(() -> transcriptStore.markCancelled(conversationId));
~~~

`transcriptBuffer` and `transcriptStore` are illustrative application components. **Do not use this snippet verbatim in production** without per-subscription isolated buffers, size limits, concurrency controls, storage authorization, and non-blocking write handling. `doOn...` operators run on the signal path, and synchronous DB calls can stall the stream; production designs typically require an **asynchronous backpressure-aware write pipeline, outbox, or dedicated event consumer**.

The essential rule is **never create a second subscription to the model call itself**. If saving individual chunks, emit events carrying `turnId` and a sequence number instead of sharing a single `StringBuilder` across requests.

## 11. Using Flux.defer to Isolate Per-Execution State

Another common mistake is placing a mutable variable outside the Publisher and reusing it across multiple subscriptions:

~~~java
StringBuilder buffer = new StringBuilder();

Flux<String> answer = service.answer(conversationId, question)
        .doOnNext(buffer::append);
~~~

If `answer` gets two subscribers, **both write into the same buffer**. Content may repeat, interleave, or scramble; `StringBuilder` is also not thread-safe for concurrent writes.

To create a **separate buffer per subscription**, instantiate it inside `Flux.defer`:

~~~java
Flux<String> answer = Flux.defer(() -> {
    StringBuilder perSubscription = new StringBuilder();

    return service.answer(conversationId, question)
            .doOnNext(perSubscription::append)
            .doOnComplete(() ->
                    log.debug("Completed chars={}",
                            perSubscription.length()));
});
~~~

This creates **isolated state per subscription**, though it also means **each subscriber calls `service.answer` independently**, which can still trigger multiple model calls. `defer` solves **state sharing**, not **duplicate execution**.

### 11.1. When to Assign a Turn ID

A clean design pattern:

- **conversation ID** is generated/managed for the whole conversation.
- **turn ID** is generated once when the server accepts a **logical user turn**.
- **attempt ID** can be generated per model execution attempt.
- Each retry/resubscribe must stay bound to the same turn ID when retrying that same turn.

Business metadata example:

~~~text
conversationId = conv-714
turnId         = turn-b842
attemptId      = attempt-01
status         = STREAMING
~~~

With client-supplied idempotency keys, the server must verify ownership context and bind the key to the right user/tenant/turn. Do not use a random ID generated inside `Flux.defer` to assume two subscriptions belong to different turns; it only identifies an **execution attempt**.

## 12. Consistency Under Multiple Subscriptions

Suppose the memory repository initially holds:

~~~text
U1: I am learning Spring AI.
A1: I will help you.
~~~

The user submits one turn:

~~~text
U2: Explain streaming.
~~~

If the application creates **two subscriptions** using the same conversation ID, the flow may look like:

~~~mermaid
sequenceDiagram
    participant S1 as Subscriber A
    participant S2 as Subscriber B
    participant M as Memory Repository
    participant L as ChatModel
    par Attempt A
        S1->>M: Read history
        M-->>S1: U1, A1
        S1->>L: U2 + history
    and Attempt B
        S2->>M: Read history
        M-->>S2: U1, A1
        S2->>L: U2 + history
    end
    L-->>S2: A2-B
    S2->>M: Update history
    L-->>S1: A2-A
    S1->>M: Update history
~~~

The final state depends on implementation details: append-only writes, list replacement, turn-based window trimming, or write contention. **You cannot deduce from `Flux` alone whether the final history will contain U2/A2-A and U2/A2-B in a specific order**.

### 12.1. Invariants to Protect

In applications requiring strong correctness, define:

1. One **turnId** has at most one recognized official final response.
2. Retries never silently duplicate USER–ASSISTANT pairs.
3. Chunks belonging to the same attempt carry sequence numbers if persisted.
4. When a stream fails or cancels, records are only marked completed after meeting valid completion criteria.
5. Authorization for the conversation ID is checked before every read/write operation.
6. Tool call states and external side effects have their own idempotency if they mutate real state.

### 12.2. Do Not Use ChatMemory as a Ledger

`ChatMemory` and `MessageWindowChatMemory` are designed for **model context**, not as the sole source of truth for request counts or billing charges. For auditing and deduplication, use a `turnId`/attempt registry with explicit states, store complete transcripts per policy, and link to `ChatMemory` via conversation ID.

### 12.3. Multiple Instances Still Require Coordination

Even with a shared JDBC/Redis repository, two concurrent HTTP requests can read the same history and update concurrently. A shared backend does not automatically create an atomic transaction spanning **read memory → call ChatModel → write response**. If strict turn ordering is needed, consider per-conversation queues/locks, optimistic versioning, or workflow coordination with timeouts and recovery.

## 13. Backpressure, Cancellation, and Cost

Reactor supports **backpressure**, but do not assume every LLM provider or network link can smoothly pause token generation when downstream reduces demand. Adapter, model, and provider mechanics dictate actual throttling.

If the user closes the browser tab:

~~~text
Client disconnect
  → HTTP subscription cancelled (when framework propagates signal)
  → may cancel upstream
  → may leave no complete AssistantMessage
  → incurred charges do not vanish automatically
~~~

`cancel` is **not** `onComplete`. If you only save complete transcripts in `doOnComplete`, a cancelled connection leaves no complete record. If persisting chunk-by-chunk, you need **PARTIAL/CANCELLED** states and a policy on whether to display incomplete text to the user.

### 13.1. Recommended Metrics

| Metric | What to understand |
|---|---|
| Logical request count | How many turns the user actually requested |
| Subscription count | How many times the Publisher was subscribed to |
| Model attempt count | How many requests were actually sent to the provider |
| Memory read/write count | Whether unintended duplicate side effects occurred |
| Complete/error/cancel counts | Classify outcomes per attempt |
| Time to first chunk | Latency to the first piece of data |
| Total stream duration | End-to-end turn latency |
| Provider tokens/cost | Actual cost if provider supplies reliable usage |
| Deduplication hits by turnId | Whether duplicate retries were caught |

Do not treat `onNext` count as token count: one chunk can contain many characters/tokens, and some chunks carry metadata or empty text.

### 13.2. Privacy When Logging Streaming

Logging `conversationId`, `userId`, prompts, and content can expose sensitive data. Use non-sensitive correlation IDs, aggregate metrics, and strict log access policies. Never log raw chunks just to count subscriptions; `doOnSubscribe` and a counter suffice.

## 14. Unit Testing with StepVerifier

`reactor-test` provides `StepVerifier`, letting you verify Publisher behavior with deterministic signals without calling paid models. JUnit 5 and AssertJ example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class FluxSubscriptionTest {

    @Test
    void eachSubscriptionInvokesColdFactory() {
        AtomicInteger executions = new AtomicInteger();

        Flux<String> cold = Flux.defer(() -> {
            executions.incrementAndGet();
            return Flux.just("chunk-A", "chunk-B");
        });

        assertThat(executions.get()).isZero();

        StepVerifier.create(cold)
                .expectNext("chunk-A", "chunk-B")
                .verifyComplete();

        assertThat(executions.get()).isEqualTo(1);

        StepVerifier.create(cold)
                .expectNext("chunk-A", "chunk-B")
                .verifyComplete();

        assertThat(executions.get()).isEqualTo(2);
    }
}
~~~

This test proves **two subscriptions invoke the factory twice** for a `Flux.defer` source. It does not prove how many times a specific `ChatClient` invokes a provider; add integration tests at the `ChatModel`/Advisor layer to verify that behavior.

### 14.1. Testing Cache After Completion

~~~java
@Test
void cacheReplaysWithoutSecondSourceSubscription() {
    AtomicInteger executions = new AtomicInteger();

    Flux<String> cached = Flux.defer(() -> {
        executions.incrementAndGet();
        return Flux.just("A", "B");
    }).cache();

    StepVerifier.create(cached)
            .expectNext("A", "B")
            .verifyComplete();

    StepVerifier.create(cached)
            .expectNext("A", "B")
            .verifyComplete();

    assertThat(executions.get()).isEqualTo(1);
}
~~~

This tests the **caching mechanism with short, fixed data**. In production, caching full AI output keeps potentially sensitive data in RAM and does not prevent duplicate calls across separate HTTP requests.

### 14.2. Testing Cancellation

~~~java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.SignalType;

@Test
void doFinallyObservesCancellation() {
    AtomicReference<SignalType> lastSignal =
            new AtomicReference<>();

    Flux<String> source = Flux.<String>never()
            .doFinally(lastSignal::set);

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertThat(lastSignal.get())
            .isEqualTo(SignalType.CANCEL);
}
~~~

`Flux.never()` emits neither items nor completion, so the test explicitly triggers cancellation. **Do not rely on timers to guess when a model emits chunks** in unit tests of cancellation semantics.

### 14.3. Testing That Retry Re-executes the Source

~~~java
@Test
void retryResubscribesOnError() {
    AtomicInteger executions = new AtomicInteger();

    Flux<String> source = Flux.defer(() -> {
        if (executions.incrementAndGet() == 1) {
            return Flux.error(
                    new IllegalStateException("temporary"));
        }
        return Flux.just("recovered");
    });

    StepVerifier.create(source.retry(1))
            .expectNext("recovered")
            .verifyComplete();

    assertThat(executions.get()).isEqualTo(2);
}
~~~

This test shows `retry(1)` can re-subscribe upstream. In AI applications, attach an **`attemptId`** and only retry when business rules permit; never assume calling the model or tools twice is safe.

**Dependency note:** these test snippets use JUnit Jupiter, AssertJ, and `reactor-test`. Add `reactor-test` in test scope if your project lacks it. These tests do not require calling a `ChatModel`.

## 15. Integration Testing with ChatClient and Memory Advisor

After Reactor unit tests, create a **fake `ChatModel`** that counts stream executions and emits deterministic chunks. Register **`MessageChatMemoryAdvisor`** with `MessageWindowChatMemory` and a test repository. Avoid hitting live providers solely to test lifecycle behavior.

### 15.1. Scenarios to Cover

| Test Case | Action | What to Observe |
|---|---|---|
| Assembly | Only build `Flux`, do not subscribe | Actual model executions and repository reads/writes |
| Single subscription | One subscriber consumes fully | Model call count and saved state |
| Two subscriptions | Sequentially subscribe to same cold Flux | Whether a second execution happens; do not guess from class names |
| Two concurrent subscriptions | Same conversation ID | Order changes, side effects, and races |
| Proper logging via operators | `doOnNext/doFinally` then return Flux | No extra subscriber |
| Controller manual subscribe | Extra subscriber + HTTP subscriber | Catch duplicate calls and block the anti-pattern |
| Retry on error before chunks | `retry(1)` | Extra attempt and deduplication policy |
| Retry after partial chunks | Emit partial then error | Do not send accidentally spliced answers |
| Client cancel | Cancel on first chunk | Do not mark completed; handle partial |
| Cache single instance | Subscribe twice after complete | Evaluate replay, retention, security |
| Two distinct tenants | Deliberately supply unauthorized ID | Rejected before memory retrieval |

**Do not set rigid assertions** like "one request always performs exactly one `add` call": Advisors, repositories, and Spring AI versions may split writes across multiple operations. Establish a **single-subscription baseline**, then compare before and after adding a second subscriber.

### 15.2. Instrumenting the Repository or Model

You can wrap `ChatMemory` or a fake `ChatModel` to count `get`/`add`/`stream`. When counting repository operations in tests, ensure that **reading back results for assertions** does not accidentally increment your counters. Track counters by **`conversationId` and `turnId`**, not global totals when tests run in parallel.

### 15.3. Verifying That StreamAdvisor Actually Runs

Note that Spring AI has two paths:

- `CallAdvisor.adviseCall(..., CallAdvisorChain)` for `call()`;
- `StreamAdvisor.adviseStream(..., StreamAdvisorChain)` for `stream()`.

An Advisor implementing only **`CallAdvisor`** does not automatically observe streams. To instrument streaming lifecycles, implement **`StreamAdvisor`** or use appropriate observability and register it on `ChatClient`.

## 16. Common Pitfalls

| Symptom | Likely Cause | Fix |
|---|---|---|
| Model called twice for a single user turn | Manual `subscribe()` plus WebFlux subscribing | Return a single Flux and observe only via operators |
| Logger and UI see different text | Two independent cold subscriptions | Remove extra subscriber; attach logging on UI stream |
| USER/ASSISTANT history appears twice | Retry/resubscribe, duplicate Memory Advisor registration, or manual writes | Isolate cause; add turnId/idempotency |
| Prompt longer than expected | History or vector memory read/inserted twice | Inspect subscriptions and Advisor chain |
| Timeout occurs yet provider still bills | Stream cancel does not undo started work | Monitor actual usage, deadlines, and cancel policy |
| No `AssistantMessage` saved on client disconnect | Stream cancelled before completion | Design partial/cancel states; check Advisor/version |
| `retry` produces spliced response | Partial output already emitted before error | Retry only before emission or use explicit attempt/replace protocol |
| `cache` increases memory usage | Unbounded chunk retention | Avoid casual caching; enforce scopes and limits |
| `share()` drops beginning for new clients | Late subscriber joins a hot stream | Use bounded replay if fan-out is truly needed |
| Heavy logging slows streaming | Blocking I/O inside `doOnNext` | Use lightweight metrics; offload blocking to scheduler/event system |
| Subscription/chunk count mismatches token count | A chunk is not a token | Use usage metadata from provider |
| Two requests writing same ID lose order | Shared repository does not coordinate turns | Serialize per conversation ID or use versioning/queues |
| Another user receives cached content | Mis-scoped cache sharing | Scope cache by actor/tenant, enforce auth, never share secrets |

## 17. Practice Exercises

### Exercise 1 — Predict Execution Counts

Given:

~~~java
AtomicInteger counter = new AtomicInteger();
Flux<Integer> stream = Flux.defer(() ->
        Flux.just(counter.incrementAndGet()));

stream.subscribe(System.out::println);
stream.subscribe(System.out::println);
~~~

Predict the printed values and the final value of `counter`. Explain what changes if `Flux.defer` is replaced by `Flux.just(counter.incrementAndGet())`.

**Pass criteria:** distinguish **eager** computation at assembly from **lazy** execution upon subscription.

### Exercise 2 — Detect an Extra Subscription

Given the controller:

~~~java
Flux<String> answer = service.answer(id, question);
answer.subscribe(log::info);
return answer;
~~~

Refactor it to still collect timing, chunk count, and error metrics **without creating a second subscriber**. Do not log raw user content.

**Pass criteria:** use `doOnSubscribe`, `doOnNext`, `doOnError`, and `doFinally`; a single HTTP consumer.

### Exercise 3 — Compare retry and cache

Write a `StepVerifier` test for `Flux.defer` that counts executions. Try `retry(1)` when the first attempt errors and `cache()` after source completion, then compare the counters.

**Pass criteria:** understand that retry can **re-execute the source**, while cache replays on the **same instance** without providing cross-HTTP-request deduplication.

### Exercise 4 — Cancellation

Combine `Flux.never()` with `doFinally` and `StepVerifier.thenCancel()`. Then design a test stream emitting two chunks before cancelling, and describe the transcript status to persist.

**Pass criteria:** distinguish `CANCELLED` from `COMPLETED`, avoiding saving a complete `AssistantMessage` when data is incomplete.

### Exercise 5 — ChatMemory Under Two Subscriptions

Build a streaming `ChatClient` using a fake `ChatModel` and attach **`MessageChatMemoryAdvisor`** with an in-memory repository. Create one Flux for a turn and subscribe to it twice; count model calls, `get`/`add` operations, and remaining messages in the window.

**Pass criteria:** report the **observed behavior in your running version** instead of hardcoding message count assumptions; pinpoint what caused duplication.

### Exercise 6 — Cross-Request Deduplication Design

A user clicks "Send" twice because of a slow network. Design a `turnId` and idempotency key so the server does not treat this as two distinct valid turns. Propose how to record `STARTED/COMPLETED/FAILED` statuses and when retries are permitted.

**Pass criteria:** distinguish a **logical turn** from one or more **execution attempts**, incorporating tenant/user checks and failure recovery.

## 18. Self-Check Questions

1. Does creating a `Flux` object mean a request has already been sent to `ChatModel`?
2. Distinguish `assembly` and `subscription` using an example with a side effect.
3. Why is `Flux.defer` well-suited to demonstrate that distinction?
4. How do two subscribers on a cold Flux typically affect upstream?
5. Why can two invocations of the same prompt yield different outputs?
6. If a controller calls `subscribe()` itself and then returns the Flux, how many subscribers may occur?
7. Does `doOnNext` create another subscriber?
8. Which terminal signals does `doFinally` observe?
9. Why does `onComplete` differ from `cancel` for memory and transcripts?
10. How many source subscriptions can `retry(1)` trigger if the first attempt fails?
11. Why does retrying after partial output require a special policy?
12. How do `share()` and `cache()` differ in serving late subscribers?
13. Why does caching on a single Flux instance not replace cross-request idempotency?
14. If two subscriptions share the same conversation ID, why can history become out of order?
15. Does `MessageWindowChatMemory` deduplicate automatically by `turnId`?
16. Does counting `onNext` events measure token count or model cost?
17. When `ChatClient` uses a VectorStore Advisor, how does duplicate subscription affect embeddings/search?
18. How does a `StreamAdvisor` differ from a `CallAdvisor` in interface and return type?
19. How must user/tenant boundaries be protected when sharing or caching an AI stream?
20. Why must tests cover complete, error, cancel, and dual subscriptions?

## 19. Summary

**A `Flux` is a Publisher describing a data stream, not a pre-packaged, once-executed result.** With a **cold Flux**, downstream work generally starts upon subscription; re-subscribing can re-run the `ChatModel` call and Advisors. `retry` or `repeat` can also generate extra subscriptions, while `share` and `cache` alter sharing/replay mechanics without guaranteeing business-level correctness on their own.

When integrating **`ChatClient` streaming** with **`ChatMemory`** and a **Vector Store**, let **a single primary subscriber** drive the pipeline, observe using `doOn...` rather than spawning extra subscribers, distinguish `onComplete`/`onError`/`cancel`, and track **conversationId → turnId → attemptId** when deduplication is required. For sensitive data, enforce authorization before every retrieval/write and avoid logging conversation contents. These practices control costs, prevent duplicate memories, and keep history consistent under streaming.

### References

- [Project Reactor — Hot Versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html): cold/hot Publishers, `defer`, `share`, and subscription mechanics.
- [Project Reactor — Reactor Core Features](https://projectreactor.io/docs/core/release/reference/coreFeatures.html): reactive signals, backpressure, and Publisher lifecycle.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, Advisors, and streaming configuration.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, `nextStream`, and processing chains.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, window limits, and distinguishing memory/history.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): testing Publishers, errors, completion, and cancellation.
