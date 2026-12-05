# Implementing StreamAdvisor Without Breaking the Response Stream

## 1. Objective and Context

A Java learning application uses `ChatClient`, `MessageChatMemoryAdvisor`, and a RAG Advisor to stream partial answers over HTTP/SSE. The development team wants to add an Advisor that measures chunk count, duration, and errors per request. An approach that looks simple:

~~~java
// WRONG: waiting to collect the entire response breaks true streaming.
return chain.nextStream(request)
    .collectList()
    .flatMapMany(Flux::fromIterable);
~~~

The snippet still returns a `Flux`, yet **delays every chunk until the source completes**, preventing users from seeing tokens while the model generates them. Another mistake is calling `subscribe()` manually to log and then returning the same `Flux`, leading to **two subscriptions**, two model calls, or two memory updates.

This lesson belongs to the **Advisor Customization** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. In this system, `ChatMemory`, `ChatMemoryRepository`, Advisors wired to `ChatClient`, and semantic memory via a Vector Store all participate in the request lifecycle. Therefore, a custom `StreamAdvisor` must not inadvertently break message ordering, mishandle completion signals, or duplicate storage/retrieval operations.

After this lesson, you will be able to:

1. Properly implement the `StreamAdvisor` interface and invoke `StreamAdvisorChain.nextStream(request)`.
2. Observe chunks using Reactor operators **without consuming or delaying** the stream.
3. Distinguish `onNext`, `onComplete`, `onError`, and `cancel`, including their impact on SSE.
4. Use `ChatClientRequest.context()` safely without storing per-request state in fields of a shared Advisor.
5. Set `getOrder()` appropriately relative to Memory Advisor, RAG Advisor, and `ToolCallingAdvisor`.
6. Offload blocking work to an appropriate Scheduler; avoid `block()`/`subscribe()` inside an Advisor.
7. Observe the final aggregated response with `ChatClientMessageAggregator` when truly needed, instead of calling `collectList()` yourself.
8. Test completion, error, cancellation, ordering, and chain invocation counts using `StepVerifier`.
9. Preserve authorization, memory consistency, token budget, and traceability by conversation ID.

> **Version note:** examples use `ChatClientRequest`/`ChatClientResponse` and `StreamAdvisor` in Spring AI 1.1–2.1.0, prioritizing current API styles in Spring AI 2.1.0 documentation. Starting in 2.1.0, traditional `ChatMemory` and `MessageChatMemoryAdvisor` are marked deprecated in favor of **Session Memory**; the `StreamAdvisor` design principles themselves still apply. Check dependencies and Javadoc for your exact version before integrating into your application.

## 2. The StreamAdvisor Contract: Pass Forward a Flux, Not a String

Spring AI defines `StreamAdvisor` with its main methods:

~~~java
package org.springframework.ai.chat.client.advisor.api;

public interface StreamAdvisor extends Advisor {

    Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
    );
}
~~~

Key components:

| Component | Meaning |
|---|---|
| `ChatClientRequest` | Holds the `Prompt` and advisor context of the call |
| `StreamAdvisorChain` | Remaining Advisor chain, providing `nextStream(request)` |
| `Flux<ChatClientResponse>` | Streamed responses; can carry chunks, metadata, and context |
| `Advisor.getOrder()` | Determines the Advisor's position as the request enters the chain |
| `Advisor.getName()` | Name used for logging and observability |
| `ChatClientResponse.chatResponse()` | `ChatResponse` from the model, may be null in some situations |
| `ChatClientResponse.context()` | Advisor context data flowing through the chain |

`StreamAdvisor` **does not directly return `Flux<String>`**. The `Flux<String>` a controller receives from `ChatClient.stream().content()` is converted by `ChatClient` after Advisor processing.

The typical action of an Advisor is:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    return chain.nextStream(request); // Pass-through, no lost chunks.
}
~~~

If an Advisor wants to block a request due to policy, it must follow an explicit handling contract. For applications learning conversational memory, observing/measuring Advisors should **forward** requests rather than synthesizing empty responses, because empty responses can mislead the controller and Memory Advisor about state.

## 3. How Does a Streaming Response Flow Through the Advisor Chain?

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant O as Custom StreamAdvisor
    participant M as Memory/RAG Advisor
    participant L as ChatModel
    U->>C: prompt + conversationId
    C->>O: ChatClientRequest
    O->>M: chain.nextStream(request)
    M->>L: Prompt with context
    L-->>M: ChatResponse chunk 1
    M-->>O: ChatClientResponse chunk 1
    O-->>C: Same chunk 1
    C-->>U: delta 1
    L-->>M: ChatResponse chunk 2
    M-->>O: ChatClientResponse chunk 2
    O-->>C: Same chunk 2
    C-->>U: delta 2
    L-->>M: finish / completion
    M-->>O: Final chunk if any
    O-->>C: Forwarded unchanged
    C-->>U: End of stream
~~~

The diagram is a **conceptual flow**; not every provider emits the same chunk count, the same finish reason, or always a final chunk containing content. With tool calling, a single user request can also trigger multiple model call rounds.

A `StreamAdvisor` that only counts chunks must uphold these invariants:

- **Exact element count passing through**, if not tasked with filtering.
- **Exact order** among chunks.
- **Do not alter `ChatResponse` or advisor context** inadvertently.
- **Do not replay elements** upon error.
- **Do not turn errors/cancellations into success** unless the application protocol explicitly requires it.
- **Do not create extra subscriptions** just for logging.
- **Do not force the model stream to wait for complete aggregation** before emitting the first chunk.

## 4. Safe Pattern: Observing StreamAdvisor Without Mutating Data

Below is a complete Java example of an Advisor that only records **chunk count**, **duration**, and **terminal signal**. It does not log prompt contents, answers, or conversation IDs.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;

public final class StreamMetricsAdvisor implements StreamAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(StreamMetricsAdvisor.class);

    private final int order;

    public StreamMetricsAdvisor(int order) {
        this.order = order;
    }

    @Override
    public String getName() {
        return "StreamMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return this.order;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        // Local variables created per subscription.
        return Flux.defer(() -> {
            AtomicInteger chunks = new AtomicInteger();
            long startedAt = System.nanoTime();

            return chain.nextStream(request)
                .doOnNext(response -> chunks.incrementAndGet())
                .doOnError(error ->
                    log.warn("stream failed, type={}",
                        error.getClass().getSimpleName()))
                .doOnCancel(() ->
                    log.debug("stream subscription cancelled"))
                .doFinally(signal ->
                    log.info("stream ended, signal={}, chunks={}, elapsedMs={}",
                        signal, chunks.get(),
                        (System.nanoTime() - startedAt) / 1_000_000));
        });
    }
}
~~~

Strengths of this implementation:

1. `Flux.defer(...)` creates a dedicated counter per subscription; the shared Advisor has no `chunks` field where users could overwrite each other.
2. `chain.nextStream(request)` is invoked to let the request continue through Advisors and `ChatModel`.
3. `doOnNext` only observes, **without altering or dropping `ChatClientResponse`**.
4. `doOnError` records the failure while letting the error continue propagating.
5. `doOnCancel` distinguishes cancelled subscriptions from errors.
6. `doFinally` sees `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`, useful for lightweight metrics/cleanup.

**Warning:** `defer` does not make re-subscribing to the same stream business-safe. If the caller uses `retry` or subscribes twice, the Advisor chain and model may be invoked again. In an app with a Memory Advisor, that can double costs or corrupt conversation state. The design must ensure one business request results in the intended subscription count.

### 4.1. Choosing Advisor Order Deliberately

~~~java
import org.springframework.core.Ordered;

var metricsAdvisor = new StreamMetricsAdvisor(
    Ordered.HIGHEST_PRECEDENCE + 100
);
~~~

In Spring AI 2.1.x, `ToolCallingAdvisor.DEFAULT_ORDER` defaults near `HIGHEST_PRECEDENCE + 300`. Placing the metrics Advisor **before** the tool loop measures one user-level turn rather than once per tool round.

If you place the Advisor **after** an Advisor capable of re-invoking the remainder of the chain, such as `ToolCallingAdvisor` or a validation/retry Advisor, it may run multiple times per request. **Do not equate Advisor execution count with user request count** without considering ordering.

## 5. Registering in ChatClient and Calling Streaming

Suppose Spring Boot has already configured a compatible `ChatModel` and `ChatMemory`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new StreamMetricsAdvisor(Ordered.HIGHEST_PRECEDENCE + 100),
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

Send a request with the proper conversation ID:

~~~java
import reactor.core.publisher.Flux;

String conversationId = "student-17:ai-memory-001";

Flux<String> output = client.prompt()
    .user("Please explain how ChatMemoryRepository works.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId
    ))
    .stream()
    .content();
~~~

`ChatClient.stream().content()` returns a `Flux<String>` after traversing the Advisor chain. A WebFlux controller can return that publisher for the framework to manage the subscription; the application **does not need to call `subscribe()` itself**.

In Spring AI 2.1.x, use `MemoryAdvisor.CONVERSATION_ID` instead of the deprecated constant on `ChatMemory`, though the key value is unchanged. Every request using a Memory Advisor must provide a conversation ID; read/write permissions for the conversation must be verified server-side before the model or Advisor retrieves history.

### What If an Advisor Only Supports Streaming?

`StreamMetricsAdvisor` in section 4 only implements `StreamAdvisor`, so it fits `.stream()`. If the application also calls `.call()`, either:

- Provide an additional `CallAdvisor` implementation for the same feature; **or**
- Separate stream/non-stream ChatClient configurations; **or**
- Switch to `BaseAdvisor` if the logic only consists of `before/after` without manual stream control.

Never assume a standalone `StreamAdvisor` is automatically handled like a `CallAdvisor` on all call paths.

## 6. BaseAdvisor or Direct StreamAdvisor?

Spring AI provides `BaseAdvisor` to reduce boilerplate when you only need before/after request handling:

| Need | Choice |
|---|---|
| Read request metadata, transform prompt before model, inspect final response | `BaseAdvisor` with `before/after` |
| Observe individual chunks and error/cancel signals | Direct `StreamAdvisor` |
| Control subscription, retries, filtering, or combining multiple publishers | Direct `StreamAdvisor`, while preserving semantics |
| Same logic for `.call()` and `.stream()` | `BaseAdvisor`, or implement both `CallAdvisor` and `StreamAdvisor` |
| Receive aggregated response during streaming while still emitting chunks immediately | `ChatClientMessageAggregator` |
| Read complete response only after model finishes | `BaseAdvisor.after` or aggregator, depending on need and stream type |

With `BaseAdvisor` in Spring AI 2.1.x:

- `before(...)` runs on the scheduler chosen by `getScheduler()`; bounded elastic by default.
- `after(...)` only processes chunks carrying a **finish reason**, usually the last chunk.
- Other chunks are forwarded unchanged.
- When the source errors or is cancelled **before a finish reason arrives**, do not assume `after(...)` always runs.

If you need to observe `onError` and `cancel`, direct `StreamAdvisor` with Reactor hooks expresses that more cleanly.

## 7. Advisor Order Affects Memory and RAG

Example of a conceptual chain:

~~~mermaid
flowchart LR
    Q["ChatClient request"] --> O["Metrics StreamAdvisor<br/>low order"]
    O --> M["Memory Advisor"]
    M --> T["ToolCallingAdvisor<br/>tool loop"]
    T --> R["RAG/Guardrail Advisor"]
    R --> L["ChatModel stream"]
    L --> R
    R --> T
    T --> M
    M --> O
    O --> S["ChatClient response"]
~~~

**Smaller `getOrder()` values run earlier on inbound requests**, yet run later on outbound responses. Assigning equal numbers to two Advisors does not guarantee a stable order.

In Spring AI 2.1:

- `MessageChatMemoryAdvisor` sits outside the tool loop by default, typically seeing the initial user message and final assistant message.
- `ToolCallingAdvisor` can run multiple model → tool → model rounds.
- An Advisor placed after the tool loop can be re-invoked on each round.
- A RAG Advisor placed inside the tool loop can re-retrieve documents multiple times if uncontrolled.
- An observing Advisor positioned before all loops is better suited to count **one user attempt**.

Avoid changing `order` just for nicer logs: moving a Memory Advisor can change which message types are stored in `ChatMemoryRepository`. If storing both tool calls and tool responses, the repository must support those message types, while also factoring in context budget, privacy, and cost.

## 8. Advisor Context: Passing Properly Scoped State

`ChatClientRequest.context()` holds request parameters and data passed by other Advisors. For example, a service calling ChatClient:

~~~java
client.prompt()
    .user("Explain Advisor")
    .advisors(a -> a
        .param("app.stream.category", "education")
        .param(ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
~~~

An Advisor can read:

~~~java
Object category = request.context().get("app.stream.category");
Object id = request.context().get(ChatMemory.CONVERSATION_ID);
~~~

**Advisor context is not a prompt template.** Values in `.advisors(a -> a.param(...))` do not automatically fill a `{category}` placeholder in user/system prompts.

### 8.1. Do Not Keep Per-Conversation State in Fields

Wrong:

~~~java
public final class UnsafeAdvisor implements StreamAdvisor {

    // WRONG: one Advisor instance can serve many users concurrently.
    private String currentConversationId;
    private int chunks;

    // getName/getOrder/adviseStream omitted for illustration.
}
~~~

If requests A and B run concurrently, fields can be overwritten and logs, quotas, stats, or temporary data get tagged with the wrong conversation ID.

Better:

- Keep data **needed only for one subscription** in local variables created inside `Flux.defer`.
- Keep data shared **between Advisors within one request** in `ChatClientRequest.context()` via `request.mutate()`.
- Keep data that must persist **across multiple requests** in a permission-checked durable store, not in Advisor context/fields.

### 8.2. To Add Context, Create a New Request via the Builder

~~~java
String tag = "stream-observation";

ChatClientRequest enriched = request.mutate()
    .context("app.stream.tag", tag)
    .build();

return chain.nextStream(enriched);
~~~

This preserves `Prompt` and existing context keys while adding a clearly named key. Do not build a new map containing only `app.stream.tag` and drop `MemoryAdvisor.CONVERSATION_ID` or RAG data attached by other Advisors.

**Avoid stuffing raw transcripts or tokens into advisor context** just for logging; that is sensitive data and may appear across multiple observability sinks.

## 9. Transforming Requests Before Streaming Without Blocking the Event Loop

A custom Advisor sometimes needs to query a database to check metadata, read policies, or fetch metrics before calling the model.

If that work is **blocking**, do not execute it directly on the Netty/Reactor thread emitting chunks. Spring AI provides a pattern for offloading blocking tasks to a dedicated scheduler:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

// Inside adviseStream(...):
return Mono.fromCallable(() -> {
        // Blocking business function; runs on boundedElastic.
        policyService.validateRequest(request);
        return request; // Does not modify prompt or context.
    })
    .subscribeOn(Schedulers.boundedElastic())
    .flatMapMany(chain::nextStream);
~~~

`policyService.validateRequest` is an **application-implemented function**, not a Spring AI API. If verifying conversation ownership, it must rely on the **server-authenticated identity** and current permission state, never trusting a self-declared `userId` inside the prompt.

Points to distinguish:

- `Mono.fromCallable(...)` defers execution until subscription time.
- `subscribeOn(Schedulers.boundedElastic())` shifts blocking execution to an appropriate scheduler.
- `flatMapMany(chain::nextStream)` forwards the validated request to the rest of the chain.
- If validation fails, the error flows to `onError` and **the model is not called**.
- If the check already has a reactive API, use reactive publishers instead of wrapping blocking JDBC unnecessarily.

**Never call `.block()` inside `adviseStream`.** Blocking the event loop stalls or slows all streaming connections sharing that resource, and increases deadlock risk when reactive code depends on the same scheduler.

## 10. Transforming Responses: Preserve Data and Metadata

To count chunks or read response info, use `doOnNext(...)`: it **does not replace** flowing elements.

~~~java
return chain.nextStream(request)
    .doOnNext(response -> {
        if (response.chatResponse() != null) {
            // Observe metadata safely, without logging raw messages.
            recordChunkObserved();
        }
    });
~~~

`recordChunkObserved()` is an application-provided metrics function; the callback must be short, non-blocking, and never throw on missing metadata fields.

If you truly must attach a marker to **advisor context**, create a new `ChatClientResponse` from the existing one:

~~~java
return chain.nextStream(request)
    .map(response -> response.mutate()
        .context("app.stream.observed", Boolean.TRUE)
        .build());
~~~

This example uses `ChatClientResponse`'s `mutate()` method to **preserve `chatResponse()` and existing context keys**. Weigh the allocation cost per chunk and avoid redundant context updates when unnecessary.

### Why Should You Not Mutate Chunk Contents Blindly?

`ChatClientResponse` may carry:

- Assistant text deltas.
- Token, finish reason, or tool metadata.
- Provider-specific messages/formats.
- Advisor context needed for Memory/RAG/observability.

A `map` that constructs a new `ChatClientResponse` dropping `chatResponse`, or keeping only a text string and discarding the rest, can prevent `ChatClient` from knowing when the stream truly ended, break memory-saving logic, or lose tool call metadata.

If the requirement is solely **observation**, do not use `map` or `flatMap` for heavy transformations. Choose `doOnNext` and pass elements through intact.

## 11. Observing the Complete Response While Still Emitting Chunks Immediately

Occasionally you need the assembled result, such as recording total token metrics or evaluating final turn quality. **Do not use `collectList().block()` in an Advisor**; it blocks streaming and holds the entire output in RAM until the source finishes.

Spring AI provides `ChatClientMessageAggregator`:

~~~java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;

// Inside adviseStream(...):
Flux<ChatClientResponse> upstream = chain.nextStream(request);

return new ChatClientMessageAggregator()
    .aggregateChatClientResponse(
        upstream,
        aggregated -> observeAggregatedResult(aggregated)
    );
~~~

`observeAggregatedResult` is an **application-defined** callback. The aggregator collects chunks to build an aggregated response for the callback while **forwarding the original stream** so callers continue receiving chunks normally.

**Limitations and risks:**

- Aggregation requires memory proportional to accumulated content; consider reply size and retention policies.
- Do not log the aggregated response verbatim: it may contain private data or internal details.
- The callback only **observes**; do not use it as a substitute for emitted chunks.
- Do not assume the callback runs when the stream is cancelled (`cancel`) or errors (`onError`) before normal completion.
- If preserving tool events or full-fidelity state, choose dedicated event storage with controlled permissions and size.

In Spring AI 2.x, this class is in package `org.springframework.ai.chat.client.ChatClientMessageAggregator`. Older examples using `MessageAggregator.aggregateChatClientResponse(...)` from earlier APIs must be updated.

## 12. Operations That Easily Break Streaming

| Operation | Risk | Alternative/proper usage |
|---|---|---|
| `collectList()` before forwarding | Waits for the entire response before emitting chunks | Use `doOnNext`; use Spring AI's aggregator if aggregation is needed |
| `block()` inside `adviseStream` | Blocks event loop and breaks reactive behavior | `Mono.fromCallable(...).subscribeOn(boundedElastic)` for blocking work |
| Manual `subscribe()` then returning the same Flux | Creates two subscriptions and doubles model calls/memory | Only **return the publisher**; let ChatClient/WebFlux subscribe |
| `flatMap(...)` with async work per chunk | Can reorder chunks | Use `concatMap` when ordering is strictly needed, or better avoid per-chunk async |
| `filter(...)` accidentally dropping chunks | Can lose tokens, finish reason, or tool metadata | Filter only if an explicit contract demands it and it is tested |
| `onErrorResume(...)` returning `Flux.empty()` | Turns failure into fake completion | Propagate `onError` or emit stateful error events |
| `retry(...)` on the whole ChatClient stream | Can replay prompts, tool calls, and memory writes multiple times | Conditional retry with attempt ID and idempotency |
| `take(n)` to “cap output” | Downstream completes while upstream is cancelled mid-way | Cap tokens at model/config or design explicit partial-output states |
| Unbounded `bufferTimeout(...)` | Batches chunks, increases latency and RAM | Bound buffers deliberately and verify SSE UX |
| `cache()/replay()` on streams with private data | Retains content in memory, alters cancel/resubscribe | Use only with clear retention/authorization strategies |
| Blocking DB writes in `doOnNext` | Latency scales with chunk count and stalls pipeline | Lightweight metrics, batching, or backpressured queues |
| Shared mutable fields as accumulators | Concurrent requests overwrite each other | Per-subscription/per-request local variables |

### 12.1. Do Two Subscriptions Mean Two Model Calls?

A `Flux` created by `ChatClient` is usually a live source performing real work on subscription. If downstream re-subscribes, model invocation and Advisor side effects may repeat.

Unsafe example:

~~~java
Flux<String> chunks = client.prompt()
    .user("Explain Reactor")
    .stream()
    .content();

chunks.subscribe(System.out::println); // Subscription 1
return chunks;                           // WebFlux may subscribe a 2nd time
~~~

Besides increasing cost, two independently generated replies may differ and leave `ChatMemory` with unwanted history. For a single HTTP request, let WebFlux manage the subscription; use Reactor hooks inside the publisher to measure metrics.

## 13. Mid-Stream Errors, Cancellation, and Completion Must Be Distinguished

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Streaming: subscribe / onNext
    Created --> Failed: onError
    Created --> Cancelled: cancel
    Streaming --> Streaming: onNext
    Streaming --> Completed: onComplete
    Streaming --> Failed: onError
    Streaming --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

| Signal | Meaning on the observed publisher | Appropriate behavior |
|---|---|---|
| `SignalType.ON_COMPLETE` | This stream finished normally | Count success **if** this is the model/source stream and commit policy is met |
| `SignalType.ON_ERROR` | This stream failed | Record failure; do not treat partial reply as complete |
| `SignalType.CANCEL` | Subscriber no longer wants to continue | Clean up resources, manage partial response, do not auto-retry |
| HTTP I/O error after several chunks | May surface as cancel or error depending on network layer | Observe actual signals; do not assume only one type |

`doFinally` sees all three signals but runs **after the terminal signal is pushed downstream**. In unit tests, an assertion right after `verifyComplete()` may run before `doFinally` side effects; use a latch or proper synchronization.

### 13.1. Avoid “Swallowing Errors” and Faking Success

Do not do this:

~~~java
return chain.nextStream(request)
    .onErrorResume(error -> Flux.empty());
~~~

If the model emits several chunks and then errors, this makes downstream see a **normal completion**, making an incomplete output indistinguishable from a finished answer.

If the HTTP layer needs an `error` event rather than abruptly closing the stream, perform that mapping **at the SSE protocol boundary** with independent attempt state. Do not let `MessageChatMemoryAdvisor` or a logging Advisor infer that all chunks arrived completely.

### 13.2. Stop or Disconnect Is Not a Rollback

When a user clicks Stop or disconnects, already-emitted tokens, executed tool calls, and previously written data may still exist. Cancellation does not guarantee the provider stops instantaneously, nor does it guarantee cost refunds.

**Never place `chatMemory.clear(conversationId)` inside `doFinally`**. `doFinally` also runs when a stream succeeds; wiping the entire conversation when a request ends is semantically wrong and can create race conditions.

## 14. Avoiding Breaking ChatMemory and Session Memory State

A Memory Advisor may read history **before** the model call and update memory when the response completes per its internal rules. With streaming, details such as “save user before or after”, “save assistant on finish reason”, and “what happens on cancel” depend on version and implementation.

Therefore, a custom `StreamAdvisor` must never assume:

- “First chunk arrived” = complete `AssistantMessage`.
- “An `onComplete` after `take(n)`” = model finished generating.
- “Error” = all repository writes automatically roll back.
- “Cancel” = guaranteed zero remaining cost or side effects.
- “Conversation ID present” = user is authorized to access it.

### 14.1. Separating Generation Attempts from Model-Visible History

For production, you can use a business status table:

~~~text
generation_attempt
    attempt_id         UUID
    conversation_id    UUID / String
    status             CREATED | STREAMING
                       | COMPLETED | FAILED | CANCELLED
    started_at         Timestamp
    finished_at        Timestamp nullable
    last_error_code    String nullable
    partial_ref        String nullable
    version            Number
~~~

`generation_attempt` is an **application design**, not an auto-generated Spring AI schema. A cancelled request can save a separate draft with appropriate TTL and permissions, while the ChatMemory/Session view exposed to the model contains only policy-approved content.

Do not let a logging Advisor save each `ChatClientResponse` as a separate `AssistantMessage`: this easily duplicates content alongside the Memory Advisor, distorts turn boundaries, and pushes `maxMessages` into premature eviction.

### 14.2. Concurrent Streams on the Same conversationId

Two streaming requests sharing a conversation ID can both read old history and write results in an unexpected order. In traditional repositories, `saveAll(...)` is often a list-replacing write; it does not guarantee an atomic merge for two writers.

Choose an appropriate strategy:

- Serialize requests with the same ID.
- Use a lease/lock or version check with TTL on the durable store.
- Reject new requests when the conversation is already `DELETING`.
- Define a cancellation policy when the user asks another question or starts a new conversation.
- Do not treat Advisor context as a cross-request coordination store.

With Spring AI 2.1+, **Session Memory** builds context views from an event log, yet it does not automatically eliminate all concurrency/cancellation or authorization issues.

## 15. SSE and WebFlux: Keep the Transport Boundary Simple

A WebFlux endpoint can return text chunks from `ChatClient`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/lessons")
class LessonStreamController {

    private final ChatClient client;

    LessonStreamController(ChatClient client) {
        this.client = client;
    }

    @GetMapping(path = "/stream",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(
            @RequestParam String conversationId,
            @RequestParam String question) {

        // DEMO: production must authenticate and authorize
        // conversationId BEFORE subscribing to Memory/RAG Advisors.
        return client.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .stream()
            .content()
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("delta")
                .data(chunk)
                .build());
    }
}
~~~

The GET example is for **non-sensitive demos only**. In production, use POST with a JSON body to avoid exposing questions and conversation IDs in URLs, browser history, and access logs. Whether using POST or GET, the server must authenticate the actor and check permissions before allowing the Advisor chain to read history.

A `StreamAdvisor` does not need to perform SSE framing itself. It should return `Flux<ChatClientResponse>` intact and let the **HTTP layer** turn chunks into `delta` events. `error/done` events, resume mechanisms, idempotency, and retries must be explicitly designed at the protocol layer.

Once SSE has sent headers/chunks, you cannot simply switch the HTTP status from 200 to 500 if the source errors later. The client must distinguish partial streaming replies from finalized answers.

## 16. Testing StreamAdvisor with StepVerifier

Verify **publisher invariants** before using a real LLM. The tests below use `Mockito` to mock `StreamAdvisorChain` and `reactor-test` to assert signals.

Example test-scoped Maven dependencies:

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-core</artifactId>
    <scope>test</scope>
</dependency>
~~~

### 16.1. Must Preserve Element Count and Order

~~~java
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamMetricsAdvisorTest {

    @Test
    void preservesEveryChunkAndCompletes() {
        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        ChatClientResponse first = ChatClientResponse.builder()
            .context(Map.of("index", 1))
            .build();

        ChatClientResponse second = ChatClientResponse.builder()
            .context(Map.of("index", 2))
            .build();

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
        when(chain.nextStream(request))
            .thenReturn(Flux.just(first, second));

        var advisor = new StreamMetricsAdvisor(0);

        StepVerifier.create(advisor.adviseStream(request, chain))
            .assertNext(chunk -> assertSame(first, chunk))
            .assertNext(chunk -> assertSame(second, chunk))
            .verifyComplete();

        verify(chain, times(1)).nextStream(request);
    }
}
~~~

The test uses `ChatClientResponse` with `chatResponse == null` to test **pass-through** behavior rather than constructing real text deltas. This is valid for testing the forwarding layer because the response API permits a nullable chat response; to test text content, construct version-compatible `ChatResponse`/`Generation` instances.

### 16.2. Errors Must Reach the Subscriber

~~~java
@Test
void propagatesErrorAfterPartialOutput() {
    ChatClientRequest request = ChatClientRequest.builder()
        .prompt(new Prompt("test"))
        .build();

    ChatClientResponse partial = ChatClientResponse.builder()
        .context("index", 1)
        .build();

    IllegalStateException failure =
        new IllegalStateException("provider unavailable");

    StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
    when(chain.nextStream(request))
        .thenReturn(Flux.concat(
            Flux.just(partial),
            Flux.error(failure)
        ));

    StepVerifier.create(
            new StreamMetricsAdvisor(0).adviseStream(request, chain))
        .expectNext(partial)
        .expectErrorSatisfies(error -> assertSame(failure, error))
        .verify();
}
~~~

If the Advisor mistakenly uses `onErrorResume(error -> Flux.empty())`, the test fails because the stream completes instead of emitting the error.

### 16.3. Cancellation Must Not Turn into an Error or Fake Completion

~~~java
@Test
void supportsCancellationAfterFirstChunk() {
    ChatClientRequest request = ChatClientRequest.builder()
        .prompt(new Prompt("test"))
        .build();

    ChatClientResponse partial = ChatClientResponse.builder()
        .context("index", 1)
        .build();

    StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
    when(chain.nextStream(request))
        .thenReturn(Flux.concat(
            Flux.just(partial),
            Flux.<ChatClientResponse>never()
        ));

    StepVerifier.create(
            new StreamMetricsAdvisor(0).adviseStream(request, chain))
        .expectNext(partial)
        .thenCancel()
        .verify();
}
~~~

To assert the exact `doFinally(SignalType.CANCEL)` callback count, add a `CountDownLatch` or test-only observer. Note that the `doFinally` callback may run **after** downstream has observed the terminal signal, so synchronize rather than asserting racy timing.

### 16.4. Integration Testing with ChatClient and Memory

Pure publisher tests do not yet prove the `ChatClient` chain works properly. Add tests using a fake streaming `ChatModel` and in-memory repository:

1. Stream succeeds through `MessageChatMemoryAdvisor`; inspect stored message count.
2. Stream errors after two chunks; read `ChatMemory.get(conversationId)` and compare with your version's rules.
3. Cancel mid-stream; verify no incomplete reply is treated as a final assistant message if business rules forbid it.
4. Attach a `ToolCallingAdvisor` and check how many times `StreamMetricsAdvisor` runs as order changes.
5. Add a RAG Advisor and verify retrieved source documents are not duplicated.
6. Send two distinct conversation IDs; ensure separate logs/counters and no cross-reading of history.
7. Switch from `stream().content()` to `stream().chatClientResponse()` to confirm context/metadata are forwarded.

**You do not need to call a paid model to verify Reactor logic**; mocked publishers reproducibly simulate completion, error, and cancellation signals.

## 17. Security, Tokens, Cost, and Observability

### 17.1. Privacy

Each `ChatClientResponse` may contain information from conversation, memory, and RAG. Never log raw `request`/`response` objects or all chunks in production because of simple debug examples. An observing Advisor typically only needs:

- Advisor name and order.
- Safely sanitized attempt/trace ID.
- Chunk count and response duration.
- Terminal outcome `ON_COMPLETE/ON_ERROR/CANCEL`.
- Normalized error type, avoiding exception messages containing secrets.

**A conversation ID is not proof of authorization.** Before `StreamAdvisor`/Memory Advisor runs, the server layer must verify the actor has read/write permission for that exact conversation ID and tenant. For Vector Stores, document filters must likewise be constructed from the authenticated identity rather than trusting prompts or user-supplied parameters.

### 17.2. Cost and Context Budget

A `StreamAdvisor` does not automatically make prompts shorter. If the Memory Advisor loads many messages, RAG retrieves many Documents, or tools return long JSON, input tokens still grow. Observing chunk count helps monitor streaming UX, yet **chunk count is not token count**.

If the provider supplies usage metadata, use official `ChatResponse`/metrics to measure input/output tokens. On cancellation, usage may be incomplete; do not infer cost from emitted chunk count. `ChatClientMessageAggregator` can help observe complete responses, but avoid aggregating every stream purely for statistics without commensurate need.

### 17.3. Consistency and Idempotency

`doOnNext` runs whenever upstream emits an element; with retries or multiple subscriptions, side effects can run multiple times. Never send emails, record transactions, or append memory inside an observing Advisor callback without idempotency keys and rollback/compensation policies.

A good `StreamAdvisor` should **leave business state unchanged** by default. When writes are mandatory, decouple actor, attempt ID, commit conditions, and concurrency control from token-handling code.

## 18. Common Pitfalls and How to Diagnose Them

| Symptom | Possible cause | Fix |
|---|---|---|
| User sees output only when the model finishes | `collectList()`/`reduce()` before forwarding | Use pass-through or Spring AI's aggregator |
| Streaming hangs or slows unusually | `block()`/blocking JDBC on the event loop | Move blocking work to bounded elastic |
| Tokens appear out of order | Async `flatMap` per chunk | Avoid per-chunk async or use controlled `concatMap` |
| Missing final chunk / memory not saved | `filter`/`take` dropped the finish reason | Keep the stream intact; inspect metadata and signals |
| Model invoked twice | Advisor/caller manually called `subscribe()` twice | Return a single publisher for the framework |
| Model failure turns into success | `onErrorResume(error -> Flux.empty())` | Let errors propagate or handle in stateful SSE layer |
| Cannot distinguish Stop from provider error | Only watching `doOnError` | Also use `doOnCancel`/`doFinally` |
| Attempt metric counted multiple times | Advisor sits inside tool/retry loop | Order before recursive Advisors or use idempotency |
| Chunk counts mixed across users | Mutable field in singleton Advisor | Keep state in `Flux.defer` or request context |
| Memory uses wrong conversation | Wrong ID or key dropped from context | Use `request.mutate().context(...)` and verify permissions |
| Tool/RAG JSON context saved repeatedly | Advisor order or callback re-saving data | Inspect memory view; exclude raw tool/RAG output |
| Deleted data reappears | In-flight stream writes after DELETE | Serialize by ID, `DELETING` state, version/lease |
| No metadata when stream errors | Provider emitted no final chunk | Handle failure independently without waiting for aggregator callback |
| Logs leak conversations | Logging raw request/response | Redact and log numeric metrics instead of content |

## 19. Lab Exercises

### Exercise A — Pass-Through StreamAdvisor

Create `StreamMetricsAdvisor` from section 4 and attach it to `ChatClient`. Send a `.stream().content()` question and observe chunks arriving incrementally. Place the Advisor before the tool loop and compare against placing it after.

**Pass criteria:** replies still stream continuously; no chunks lost or reordered; metrics store no sensitive content.

### Exercise B — Demonstrating the collectList Bug

Add an experimental Advisor using `collectList().flatMapMany(Flux::fromIterable)`. Use a mocked source emitting three chunks spaced apart in time; compare when the first chunk reaches downstream against the safe Advisor.

**Pass criteria:** explain why completing at the end is not a streaming experience, even though the method still returns `Flux`.

### Exercise C — Error, Cancel, and Retry

Use `StepVerifier` with `Flux.concat(Flux.just(...), Flux.error(...))`, then `Flux.never()` for cancellation. Add experiments with `onErrorResume` and `retry(1)` to observe the differences.

**Pass criteria:** explain why a fallback's completion is not model success and why retries can create extra subscriptions/side effects.

### Exercise D — Blocking Authorization

Write an Advisor checking user/tenant permissions via a database before the model. Compare running directly on the event loop against `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic()).flatMapMany(...)`. Ensure the model never receives any memory data when the caller is unauthorized.

**Pass criteria:** permission check runs before the chain, does not block the event loop, and permission errors are never turned into fake success replies.

### Exercise E — Memory and Final State

Create a `ChatClient` with `MessageChatMemoryAdvisor` and `StreamMetricsAdvisor`. Use a fake `ChatModel` returning normally, then simulate an error/cancel after two chunks. Read the repository and compare with what the application permits saving.

**Pass criteria:** no `doFinally` code deleting history automatically, no partial assistant reply saved as final, and no duplicate messages caused by the observer.

### Exercise F — Observing Aggregate Without Breaking the Stream

Add `ChatClientMessageAggregator` to a test Advisor. Compare chunk timing/throughput on the caller side before and after the change. Ensure the aggregation callback does not modify chunks, does not log full replies, and test cancellation behavior.

**Pass criteria:** the aggregator supplies summary info when the source completes without losing early chunk delivery.

### Self-Check Questions

1. Which types does `StreamAdvisor.adviseStream` accept and return?
2. Why must you call `StreamAdvisorChain.nextStream(request)` to let a request proceed?
3. Why is `doOnNext` better suited for logging than `collectList()`?
4. Which signals trigger `doFinally`? Should `ChatMemory` be cleared there?
5. How does placing an Advisor after `ToolCallingAdvisor` affect its invocation count?
6. Why should an Advisor instance not keep `currentConversationId` in a field?
7. Why does `Flux.defer` not make retrying the entire `ChatClient` call harmless?
8. When should you use `BaseAdvisor` instead of `StreamAdvisor`?
9. Does `ChatClientMessageAggregator` replace access control or event logs?
10. Why does `onErrorResume` require an explicit business rule if converting errors into fallbacks?
11. What risks arise from running blocking JDBC on the Netty event loop?
12. Does a completed HTTP stream guarantee the reply was committed to memory?
13. What should happen when a streaming request is still running at the exact moment a conversation is deleted?
14. Why is returning `Flux<String>` directly from an Advisor a contract violation, even though `ChatClient` offers `stream().content()`?

## 20. Summary

To implement **`StreamAdvisor` without breaking the response stream**, first honor the contract: accept `ChatClientRequest`, invoke `StreamAdvisorChain.nextStream(request)`, and return `Flux<ChatClientResponse>`. For observing Advisors, prefer `doOnNext`/`doOnError`/`doOnCancel`/`doFinally` because they neither buffer, drop, nor reorder chunks.

Never `block()` or manually `subscribe()` inside an Advisor; if blocking work is required, use an appropriate Scheduler. Avoid async `flatMap` that reorders chunks, `collectList` that stalls streaming, `onErrorResume` that hides failures, or non-idempotent `retry`. If you need an aggregated response, consider `ChatClientMessageAggregator` while still forwarding chunks and handling failure/cancellation cases.

In **SPRING_AI_MEMORY_ADVISORS** applications, you must also preserve the conversation ID and context, choose order intentionally relative to Memory/RAG/`ToolCallingAdvisor`, enforce user/tenant permissions, and avoid duplicate memory writes. Effective streaming is not just fast token emission: it must **preserve ordering, accurate terminal states, proper permissions, and consistency with conversation memory**.

### References

- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, `getOrder`, and streaming/non-streaming.
- [Spring AI Reference — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): implementing `BaseAdvisor`, `StreamAdvisor`, context, and `ChatClientMessageAggregator`.
- [Spring AI Java API — StreamAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisor.html): `adviseStream` contract.
- [Spring AI Java API — StreamAdvisorChain](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisorChain.html): `nextStream`, `copy`, and chain list.
- [Spring AI Java API — ChatClientMessageAggregator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html): streaming response aggregation methods.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, `stream().chatResponse()`, and `stream().chatClientResponse()`.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageChatMemoryAdvisor`, and the Session Memory path.
- [Project Reactor — Flux Javadoc](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): observation operators, error handling, Schedulers, and lifecycle.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, testing completion/error/cancellation.
