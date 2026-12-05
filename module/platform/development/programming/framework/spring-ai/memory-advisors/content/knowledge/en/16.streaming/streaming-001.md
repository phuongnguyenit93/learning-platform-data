# Stream Processing Flow from ChatClient to StreamAdvisor

> **Chapter:** Streaming  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — managing conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practicing storing/retrieving messages, window limits, semantic memory via Vector Store, and controlling privacy, cost, and consistency.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Trace the path of a `ChatClient.prompt().stream()` call from the application to `StreamAdvisorChain`, `ChatModelStreamAdvisor`, `ChatModel.stream(Prompt)`, and back to the consumer.
2. Distinguish `Flux<String>`, `Flux<ChatResponse>`, and `Flux<ChatClientResponse>`, and know which layer provides text, metadata, and advisor context.
3. Implement a `StreamAdvisor` with `adviseStream(ChatClientRequest, StreamAdvisorChain)`, invoke `chain.nextStream(request)`, and attach Reactor operators following the proper lifecycle.
4. Explain `getOrder()` ordering in both request and response directions; predict the positions of Memory Advisor, RAG Advisor, and ToolCallingAdvisor.
5. Understand when `BaseAdvisor.before` and `BaseAdvisor.after` are invoked in streaming; distinguish response aggregation from per-chunk processing.
6. Handle completion, errors, timeouts, cancellation, backpressure, and how to avoid blocking the response emission stream.
7. Design tests ensuring memory is neither duplicated nor missed when a stream is interrupted, and that data does not leak between `conversationId` values.

**Key takeaway:** `.stream()` creates a **multi-element reactive** processing pipeline. `StreamAdvisor` intercepts the stream of `ChatClientResponse` objects; `ChatClient` can transform this stream into text chunks for the application. Completing a text segment in the UI **does not mean** JDBC memory has finished saving or that every processing step succeeded.

**Version scope:** Main code signatures target Spring AI 2.0.x and 2.1.x, with comparisons to APIs since 1.0.0. The 2.1 documentation introduces Session Memory and the tool loop inside the advisor chain; legacy memory APIs are marked deprecated. Always compile and test against your project's actual dependencies; the examples below do not require a specific LLM provider.

---

## 2. User Experience and Actual Flow

A Java learner asks:

> "Explain `MessageWindowChatMemory` step by step."

With a synchronous `call().content()`, the client typically receives a single `String` after processing finishes. With `stream().content()`, the application can receive multiple consecutive text segments and display them incrementally.

~~~java
// Synchronous: a single result when the call completes.
String answer = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .call()
        .content();

// Streaming: a Publisher of content chunks.
Flux<String> pieces = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .stream()
        .content();
~~~

On the `Flux<String>` side, **each element is a text segment (chunk)**. A chunk is not guaranteed to equal one token, one word, or one sentence; boundaries depend on the provider, converters, and how ChatClient processes responses.

### 2.1. Diagram from API to Provider

~~~mermaid
flowchart TD
    U["Controller / Service creates prompt"] --> C["ChatClient.prompt().stream()"]
    C --> S["StreamResponseSpec: content() / chatResponse() / chatClientResponse()"]
    S --> A1["StreamAdvisor A, lower order"]
    A1 --> A2["StreamAdvisor B: memory / retrieval"]
    A2 --> T["ToolCallingAdvisor if present"]
    T --> M["ChatModelStreamAdvisor"]
    M --> L["ChatModel.stream(Prompt)"]
    L --> PR["Model provider: emits response chunks"]
    PR --> L
    L --> M
    M --> T
    T --> A2
    A2 --> A1
    A1 --> S
    S --> O["Flux for SSE/WebFlux/UI"]
~~~

The diagram only illustrates the **logical** path and does not imply that all steps run on the same thread. If ToolCallingAdvisor calls the model across multiple rounds, the inner part of the chain may be traversed multiple times. An Advisor can short-circuit a request or return data without calling the model, so not every invocation reaches the provider.

### 2.2. Request Path and Response Path

Given three StreamAdvisors with orders 10, 20, and 30:

~~~text
Request:
  Advisor A (10) -> Advisor B (20) -> Advisor C (30)
                 -> ChatModelStreamAdvisor -> ChatModel

Response Flux:
  ChatModel -> C -> B -> A -> application
~~~

**A smaller order processes the request earlier**, yet acts as an outer wrapper on the response side. This follows the same stack principle used by synchronous Advisors, except that on the response side there are **multiple signals and multiple elements**, rather than a single object.

---

## 3. Three Data Types on the Streaming Path

`ChatClient` distinguishes several layers of information:

| Caller API | Return type | When to use |
| --- | --- | --- |
| `.stream().content()` | `Flux<String>` | UI wants to receive content chunks for incremental display. |
| `.stream().chatResponse()` | `Flux<ChatResponse>` | Need richer response data than text, including provider/chunk-dependent metadata. |
| `.stream().chatClientResponse()` | `Flux<ChatClientResponse>` | Need both `ChatResponse` and advisor context, such as RAG retrieval info. |
| `.call().content()` | `String` | Synchronous path, only the final content is needed. |
| `.call().chatClientResponse()` | `ChatClientResponse` | Synchronous path and advisor context is needed. |

### 3.1. ChatResponse and ChatClientResponse Are Not Identical

- `ChatResponse` represents the model-layer response, containing `Generation` objects and metadata such as finish reason or usage depending on provider support.
- `ChatClientResponse` is the ChatClient-layer wrapper, containing `chatResponse()` and `context()` passed through Advisors.
- `StreamAdvisor.adviseStream(...)` processes **`Flux<ChatClientResponse>`**, not `Flux<String>` directly.
- `.content()` at the ChatClient output converts response chunks into a text stream for the caller.

Code illustrating return types:

~~~java
Flux<ChatResponse> modelChunks = chatClient.prompt()
        .user("Describe the stream flow.")
        .stream()
        .chatResponse();

Flux<ChatClientResponse> clientChunks = chatClient.prompt()
        .user("Describe the stream flow.")
        .stream()
        .chatClientResponse();
~~~

**The two variables above represent two independent ChatClient calls if subscribed to/consumed separately.** Do not treat them as a way to "split two branches from the same call" without a properly designed and tested Publisher-sharing mechanism. To both display content and measure metadata, handle a single result stream consistently at the needed layer.

### 3.2. Data in Each Chunk Is Not Always Complete

In streaming, a provider may send text incrementally, usage metadata near the end, or finish reason in the final chunk. There is no universal guarantee that **every** `ChatResponse` contains the entire answer, all metadata, or non-empty text.

Conceptual stream example:

~~~text
chunk 1: text = "In"
chunk 2: text = " Spring AI"
chunk 3: text = ", ChatMemory ..."
chunk 4: text = "" ; finish reason = "stop" ; usage if supported by provider
onComplete
~~~

Do not pick an arbitrary chunk and store it as the **full response**, and do not assume that upon `onComplete`, metadata that the provider never sent will magically appear.

### 3.3. The Final Chunk Differs from a Terminal Signal

Reactor has several kinds of signals:

- `onNext`: a `ChatClientResponse` is emitted.
- `onComplete`: the Publisher completes normally, with no more elements.
- `onError`: the Publisher terminates with an error.
- `cancel`: the Subscriber cancels its subscription.

A chunk carrying a **finish reason** is data emitted in `onNext`. `onComplete` is a **signal**. They are often related, but should not be treated as the same event. A stream can complete or be cancelled in situations where the expected finish reason is never received.

---

## 4. Core APIs: StreamAdvisor and StreamAdvisorChain

### 4.1. Exact Signatures

Since Spring AI 1.0.0, the core API is:

~~~java
package org.springframework.ai.chat.client.advisor.api;

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain);
}
~~~

This is an **abbreviated signature excerpt for learning**, not the complete source file. Essential imports when writing code:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;
~~~

`ChatClientRequest` and `ChatClientResponse` live in package `org.springframework.ai.chat.client` in the stable API published by the 2.0/2.1 Javadocs. Do not use `AdvisedRequest` or `AdvisedResponse` classes from old milestone docs.

`StreamAdvisorChain` provides:

~~~java
Flux<ChatClientResponse> nextStream(ChatClientRequest request);
List<StreamAdvisor> getStreamAdvisors();
~~~

`chain.nextStream(request)` continues the part of the chain **after the current Advisor** and returns a response Flux. A StreamAdvisor can choose not to call it (short-circuit), or invoke the rest according to a designed policy. However, calling it multiple times requires understanding the chain copying mechanism and state safety; do not write naive retry loops on your own.

### 4.2. Comparison with CallAdvisor

| Difference | `CallAdvisor` | `StreamAdvisor` |
| --- | --- | --- |
| API | `adviseCall(request, chain)` | `adviseStream(request, chain)` |
| Continuation | `chain.nextCall(request)` | `chain.nextStream(request)` |
| Result | Single `ChatClientResponse` | `Flux<ChatClientResponse>` |
| Per-element interception? | No, receives complete response | Yes, via Reactor operators |
| Errors/cancellation | Exception on call | `onError`, `cancel`, `onComplete` |
| Threading | Follows caller's synchronous path | Follows scheduler and Publishers/operators |
| Primary focus | Complete request/response processing | Non-blocking stream, lifecycle and streaming management |

In `ChatClient`, `.call()` and `.stream()` are two distinct execution paths. If a custom Advisor needs to work on **both**, implement both `CallAdvisor` and `StreamAdvisor`, or use `BaseAdvisor` when the before/after model fits.

### 4.3. ChatModelStreamAdvisor Sits at the End

Spring AI provides `ChatModelStreamAdvisor` to convert a `ChatClientRequest` into a streaming call to `ChatModel`. It is a framework-managed `StreamAdvisor` at the end of the chain, with the lowest precedence in the standard chain model.

You do not need to register `ChatModelStreamAdvisor` manually when using a standard `ChatClient`. If you manually add an endpoint or Advisor that calls `chatModel.stream(...)` outside the chain and also calls `chain.nextStream(...)`, you risk **calling the model twice**.

---

## 5. From User to Stream: Execution Timing

### 5.1. Flux and Subscription

Writing:

~~~java
Flux<String> stream = chatClient.prompt()
        .user("List three benefits of ChatMemory.")
        .stream()
        .content();
~~~

usually only **builds the Publisher/pipeline**. Typically, upstream signals and work begin when a subscriber attaches (for example, when the WebFlux HTTP response subscribes). Therefore:

- Do not call `subscribe()` inside a controller just to "trigger" execution and then return the same Flux to WebFlux, as this can cause unintended duplicate subscriptions and model calls.
- Do not call `block()` or `collectList().block()` on an HTTP streaming path just to wait for the full result: this defeats incremental streaming and can block threads.
- Do not assume re-subscribing to the same Flux is completely free or safe. Depending on design, a new subscription can issue another request, re-run side effects, or hit a stateful advisor chain.

To stream over HTTP, **return the Flux** for Spring WebFlux to manage instead of subscribing manually in normal request code.

### 5.2. An SSE Controller Example

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingLessonController {

    private final ChatClient client;

    public StreamingLessonController(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    @GetMapping(
        value = "/lesson/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> streamLesson(
            @RequestParam String question
    ) {
        return client.prompt()
                .user(question)
                .stream()
                .content();
    }
}
~~~

This is a **single-turn stateless example without memory** to show the HTTP → ChatClient → Reactor path. In real applications, you need authentication, question size validation, rate limiting, error handling, and passing a verified conversation ID if a memory Advisor is attached. SSE emits events over an HTTP connection; the client can cancel by closing the tab.

### 5.3. Do Not Equate Streaming with Tokenization

Each `onNext(String chunk)` can contain part of a token, multiple tokens, empty strings, or segments aggregated by the provider. The UI should concatenate text chunks in the **emission order** of a single stream, not count tokens by chunk count. To measure cost, use usage metadata when available or official provider billing information.

---

## 6. The Advisor Chain Operates Like a Stack

### 6.1. getOrder Determines Request Direction

Hypothetical example:

| Advisor | Illustrative order | Responsibility |
| --- | --- | --- |
| `MetricsStreamAdvisor` | 10 | Observe chunk count, duration, and terminal signals. |
| `MemoryAdvisor` | 20 | Read context by conversation. |
| `RetrievalAdvisor` | 30 | Fetch relevant documents from the Vector Store. |
| `ChatModelStreamAdvisor` | `LOWEST_PRECEDENCE` | Call `ChatModel.stream(...)`. |

~~~mermaid
sequenceDiagram
    autonumber
    actor Client as HTTP subscriber
    participant A as Metrics (10)
    participant B as Memory (20)
    participant C as Retrieval (30)
    participant L as ChatModelStreamAdvisor
    Client->>A: subscribe to Flux
    A->>B: nextStream(request)
    B->>C: nextStream(request + history)
    C->>L: nextStream(request + retrieval)
    L-->>C: onNext response chunk
    C-->>B: onNext response chunk
    B-->>A: onNext response chunk
    A-->>Client: onNext text chunk
    L-->>C: onComplete or onError
    C-->>B: terminal
    B-->>A: terminal
    A-->>Client: terminal
~~~

The diagram simplifies Reactor subscription mechanics. In a real system, signals may cross threads and some Advisors may aggregate, filter, or transform chunks. Do not assume the number of `onNext` events at each layer is always identical when transforming operators are present.

### 6.2. Cases That Break Linear Flow

- **Short-circuit:** A guardrail/cache Advisor can return an alternative Flux without calling `nextStream`.
- **Tool loop:** `ToolCallingAdvisor` can call the model, receive tool calls, invoke tools, and loop back through the downstream chain.
- **Retry/validator:** A recursive Advisor can issue multiple downstream calls and only emit results that satisfy a condition.
- **Timeout/cancel:** The subscriber stops before the model/Advisor completes.
- **Filter/aggregation:** An Advisor can process, aggregate, or drop certain elements according to its designed contract.

Therefore, "one user turn = one model invocation = one message write" is **not** a statement that holds for all streaming configurations.


---

## 7. Writing a Custom StreamAdvisor to Observe Stream Lifecycle

A practical requirement is measuring chunk count and latency of a streaming call **without logging personal content**. `StreamAdvisor` fits well because it lets you attach operators to `Flux<ChatClientResponse>`.

### 7.1. StreamMetricsAdvisor

The following Java example demonstrates an observing Advisor that neither modifies response content nor alters model metadata.

~~~java
import java.util.concurrent.atomic.AtomicLong;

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
        return order;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain
    ) {
        Flux<ChatClientResponse> downstream =
                chain.nextStream(request);

        // transformDeferred creates separate state per subscription.
        return downstream.transformDeferred(source -> {
            long startNanos = System.nanoTime();
            AtomicLong seenChunks = new AtomicLong();

            return source
                    .doOnNext(chunk -> seenChunks.incrementAndGet())
                    .doOnError(error ->
                            log.warn("Stream failed: {}",
                                    error.getClass().getSimpleName()))
                    .doFinally(signal -> {
                        long elapsedMillis =
                                (System.nanoTime() - startNanos)
                                        / 1_000_000;

                        log.info(
                                "Stream finished: signal={}, chunks={}, durationMs={}",
                                signal,
                                seenChunks.get(),
                                elapsedMillis
                        );
                    });
        });
    }
}
~~~

**Intentional design decisions:**

- `chain.nextStream(request)` lets the rest of the chain execute when the Publisher is subscribed to.
- `transformDeferred(...)` creates a fresh `AtomicLong` and timestamp per subscription, avoiding a shared mutable field across conversations.
- `doOnNext` only counts elements emitted at the observed segment of the chain; this is **not equivalent** to counting tokens.
- `doOnError` observes terminal errors and logs only the **error class name**, never dumping prompts or conversation content.
- `doFinally` receives `onComplete`, `onError`, or `cancel`, making it useful for terminal metrics. It does not turn JDBC operations or side effects into a transaction.
- `return source` with attached operators continues forwarding chunks to the subscriber; it does not block or buffer the entire response.

**Limitation:** If a stream is subscribed to multiple times, you must understand the semantics of the source and advisor chain. `transformDeferred` isolates counters per subscription, but does not automatically guarantee that the downstream chain is reusable or avoids calling the model multiple times. When operations have side effects, never treat calling `subscribe()` a second time as a "read-only" action.

### 7.2. Registering with ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(new StreamMetricsAdvisor(10))
        .build();

Flux<String> content = client.prompt()
        .user("Explain the steps in the stream.")
        .stream()
        .content();
~~~

`StreamMetricsAdvisor` only implements `StreamAdvisor`. If the same client uses `.call()`, this Advisor **will not automatically apply to the synchronous path**, because it does not implement `adviseCall`. When you want shared observability across both, implement both `CallAdvisor` and `StreamAdvisor`, or choose `BaseAdvisor` with its default behavior.

### 7.3. When to Place It on the Outside?

If you want to measure total latency—including memory read, RAG, tool calls, and the model—set `getOrder()` low enough to sit outside those Advisors. If you want to measure individual model invocation rounds inside a tool loop, place an Advisor **inside the loop**. In that case, `adviseStream` execution count can exceed the number of user requests.

Do not sum durations of nested Advisors as disjoint intervals. For instance, an outer Advisor taking 400 ms and an inner one taking 310 ms does not mean the request took 710 ms. They are overlapping spans.

---

## 8. BaseAdvisor in the Streaming Flow

`BaseAdvisor` is a convenience interface extending both `CallAdvisor` and `StreamAdvisor`, designed for sharing the same `before(...)` / `after(...)` logic across both paths.

### 8.1. Before and After in call()

You can picture the default flow as:

~~~text
request2 = before(request, chain)
response = chain.nextCall(request2)
return after(response, chain)
~~~

For a successful `call()`, the logic receives the complete response and runs in stack order.

### 8.2. Before and After in stream()

On the streaming path, `BaseAdvisor` behaves differently:

- `before(...)` runs on the scheduler returned by `getScheduler()`, defaulting to `Schedulers.boundedElastic()`. This offloads potentially blocking pre-processing, such as reading JDBC memory, away from sensitive chunk-emitting threads.
- `after(...)` is called **only for the chunk carrying a finish reason**, usually the last chunk; it does not receive every small chunk like `StreamAdvisor.map(...)`.
- Remaining chunks pass through without invoking `after`.
- If the stream is cancelled or fails before a matching chunk arrives, `after` may **never run**.

~~~mermaid
flowchart TD
    A["BaseAdvisor.adviseStream"] --> B["before(request) on scheduler"]
    B --> C["chain.nextStream(adjustedRequest)"]
    C --> D{"Chunk has finish reason?"}
    D -->|No| E["Pass chunk through"]
    D -->|Yes| F["after(response) once on matching chunk"]
    E --> D
    F --> G["End stream when source completes"]
~~~

This diagram is conceptual; with multiple generations or special models, termination data must be interpreted according to the actual version/provider behavior.

### 8.3. Before and After Example

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public final class PromptMarkerAdvisor implements BaseAdvisor {

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain
    ) {
        // Example only attaches temporary metadata for a single chain traversal.
        return request.mutate()
                .context("app.promptMarker.seen", Boolean.TRUE)
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain
    ) {
        // Do not assume this runs on every chunk or when the stream is cancelled.
        return response;
    }

    @Override
    public int getOrder() {
        return 20;
    }
}
~~~

This example only illustrates the extension point; it neither writes to memory nor stores secrets in context. **Context is not durable memory** across Q&A turns. For data to persist to the next turn, you must use `ChatMemory`/Session Memory or a business data store with an explicit persistence policy.

### 8.4. Choosing BaseAdvisor or StreamAdvisor?

| Goal | Choice | Why? |
| --- | --- | --- |
| Add instructions before calling, inspect final response | `BaseAdvisor` | Framework handles both call and stream via before/after lifecycle. |
| Count chunks, process each element | `StreamAdvisor` | Directly use `map`, `doOnNext`, `filter`, or other operators. |
| Measure terminal signals including cancel | `StreamAdvisor` | Can use `doFinally`. |
| Block request from proceeding | Direct `StreamAdvisor` | Decide explicitly not to call `nextStream`. |
| Retry chain segment, alter model invocation strategy | Direct `StreamAdvisor`, using chain copy API | May need to invoke downstream multiple times. |
| Modify a completed response | Consider aggregator + policy | Do not mutate inside the read-only aggregator callback. |

**Avoid calling `chain.nextStream(...)` manually from `BaseAdvisor.before/after`.** `BaseAdvisor` already invokes the rest of the chain. When you need full control, implement `StreamAdvisor.adviseStream`.

---

## 9. Response Aggregation and Aggregator Limitations

Sometimes an application wants to **inspect the entire final answer** to measure length or record metrics while still streaming chunks to the user.

`ChatClientMessageAggregator` is a Spring AI utility:

~~~java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
) {
    return new ChatClientMessageAggregator()
            .aggregateChatClientResponse(
                    chain.nextStream(request),
                    aggregated -> recordSafeMetrics(aggregated)
            );
}
~~~

This is an **illustrative method snippet**, where `recordSafeMetrics` is application-defined. According to documentation, the aggregator concatenates response chunks into an aggregated response for the callback while **letting the original chunks continue passing through**. The aggregator callback is **read-only for observation**; do not use it to alter the response being streamed to the user.

### 9.1. When to Aggregate?

- Counting characters of the completed answer.
- Checking certain metadata/finish reasons when supported by the provider.
- Saving the complete response once the pipeline has met completion criteria.
- Recording a single summary/event according to policy, instead of saving every chunk as a separate message.

### 9.2. When Not to Aggregate?

- When incremental display is needed, never do `collectList().block()` just to gather all text before replying to the client.
- When only counting chunks, `doOnNext` suffices; no need to retain the full content.
- When transcripts must record every individual tool event, a text aggregator is **not** a complete event log.
- When deletion rules or privacy policies restrict storing responses, do not persist an aggregated copy just for debugging.

### 9.3. Events That Are Insufficient to Confirm Memory Persistence

| Observation | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| First text chunk seen | Model/provider has started emitting content up to the observed point. | `AssistantMessage` is complete and persisted. |
| Chunk with finish reason received | Model emitted a stop indicator for that generation. | All JDBC, event log, and vector writes succeeded. |
| `onComplete` reached subscriber | Flux finished normally at that subscriber. | All derived data is synced to the Vector Store. |
| `doFinally(CANCEL)` | Subscriber cancelled its subscription on the observed segment. | Server/provider stopped billing tokens immediately; JDBC rolled back. |
| `ChatMemory.get(id)` returns last message | Memory backend holds that message. | Full transcript or all tool events are present. |

For workflows requiring strong durability, **read back from the repository/event log** or rely on system-confirmed commit states, rather than inferring persistence from UI text.

---

## 10. Scheduler, Blocking I/O, and Chunk Emission Threads

### 10.1. Why Offload Blocking Work?

A Memory Advisor may call a JDBC repository or vector backend via a blocking API. If `ChatMemory.get` holds a reactive signal-emitting thread for a long time, other streams can slow down.

Spring AI uses `getScheduler()` on `BaseAdvisor`'s streaming path, defaulting to `Schedulers.boundedElastic()` for the `before` stage. With a custom `StreamAdvisor`, you manage this yourself:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
) {
    return Mono.just(request)
            .publishOn(Schedulers.boundedElastic())
            .map(this::augmentRequest)  // may query JDBC
            .flatMapMany(chain::nextStream)
            .map(this::inspectChunk);   // do not block per chunk
}
~~~

This is a code snippet; `augmentRequest` and `inspectChunk` must be defined appropriately in the class. Only the potentially blocking work in `map(this::augmentRequest)` is scheduled onto the chosen scheduler via `publishOn`. Downstream/provider code may switch to other threads.

### 10.2. Scheduler Selection Table

| Reactor Scheduler | Appropriate Use Case | Risk |
| --- | --- | --- |
| `Schedulers.boundedElastic()` | Potentially blocking tasks like JDBC, bounded file I/O. | Finite worker pool and queue; heavy load can still slow down or reject tasks. |
| `Schedulers.newBoundedElastic(...)` | Isolate memory I/O threads from other tasks. | Must enforce bounds and dispose on application shutdown. |
| `Schedulers.parallel()` | Short, non-blocking CPU work. | Blocking JDBC calls can starve CPU workers. |
| `Schedulers.single()` | Short tasks truly needing one worker. | Creates a bottleneck; does not guarantee ordering across multiple nodes. |
| `Schedulers.immediate()` | Run immediately on the current thread. | Blocking can stall the delivery stream. |

**A scheduler is not a conversation lock.** Even with `single()`, two requests can read the same history and write concurrently from different paths. To maintain consistent turn ordering, you need conversation-level coordination, versioning/transactions, or a dedicated queue.

### 10.3. Do Not Block Inside doOnNext

`doOnNext` is invoked as each chunk passes through; opening JDBC connections, making synchronous HTTP calls, or performing heavy encryption inside this callback slows the entire stream and disrupts backpressure.

To persist an aggregated response, pick a completion point and a separately monitored write mechanism. If the application must write synchronously before acknowledging completion, design an explicit confirmation protocol instead of sneaking blocking I/O onto a provider thread.

---

## 11. Backpressure, Buffering, and Stream Consumption

### 11.1. What Is Backpressure?

In Reactor, a subscriber can signal its demand for elements. Some publishers can throttle element emission to match demand. However, networked model sources, token generation, and HTTP adapters do not necessarily slow down strictly per demand signal.

**Do not assume** using `Flux` automatically caps token costs on the provider side or prevents buffer overflow at every layer.

### 11.2. Common Mistakes

~~~java
// Avoid doing this in a streaming controller:
List<String> all = client.prompt()
        .user("A very long answer...")
        .stream()
        .content()
        .collectList()
        .block();

// Returns to the user only after collecting everything:
// loses incremental streaming.
~~~

`collectList()` holds all chunks in memory; `block()` waits until completion. For long responses or many concurrent users, this eliminates streaming and increases memory consumption risks.

### 11.3. Do Not Subscribe Twice to Both Log and Serve SSE

~~~java
Flux<String> flux = client.prompt()
        .user("Explain Spring AI.")
        .stream()
        .content();

// Avoid: creating a side subscription and then returning the same flux.
flux.subscribe(chunk -> log.debug("chunk arrives"));
return flux;
~~~

This can trigger two upstream executions/side effects, duplicating model costs or creating races. To observe on the same stream, attach controlled `doOnNext` / `doFinally` operators and **return the single Publisher** to the HTTP framework. Do not log raw chunks as they may contain personal data.

### 11.4. Timeout and Cancellation

Example setting a timeout at the API layer:

~~~java
Flux<String> bounded = chatClient.prompt()
        .user("Explain StreamAdvisor.")
        .stream()
        .content()
        .timeout(Duration.ofSeconds(30));
~~~

`Duration` comes from `java.time.Duration`. Under Reactor's single-Duration `timeout` semantics, this limits the idle time between signals—**not necessarily the total request deadline**. If you need an overall deadline, use a different design, such as a controller/gateway limit, tracking elapsed time, and cancelling via an explicit policy.

When a timeout emits `onError` and cancels upstream, cancellation may not immediately halt provider billing or undo started side effects. Monitor streams and clearly define persistence rules for incomplete answers.


---

## 12. Streaming with ChatMemory and Session Memory

### 12.1. Memory Is Read Before the Stream, Saving Responses Requires Conditions

In the legacy Chat Memory API model, `MessageChatMemoryAdvisor` retrieves `ChatMemory` history to build the prompt and writes messages according to its implemented lifecycle. When streaming, saving the reply usually requires aggregating enough content to avoid storing each chunk as a separate `AssistantMessage`.

~~~mermaid
flowchart TD
    R["User request"] --> A["Authorize conversationId"]
    A --> B["Memory Advisor: get history"]
    B --> C["ChatClient -> StreamAdvisor chain -> ChatModel.stream"]
    C --> D["Flux chunks returned to user"]
    C --> E{"Stream completed validly?"}
    E -->|Yes| F["Save response to ChatMemory / Session per policy"]
    E -->|Cancel or error| G["Record error/cancel state if policy requires"]
    F --> H["Read back store to verify persistence"]
    G --> I["Do not claim full memory if unconfirmed"]
~~~

This diagram is **conceptual architecture**: exactly when the Memory Advisor calls `add`, whether the user message is saved before or after model execution, and whether partial answers are retained depend on the Spring AI version, Advisor type, and repository.

### 12.2. MessageChatMemoryAdvisor Example on Legacy API

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import reactor.core.publisher.Flux;

public ChatClient buildMemoryClient(ChatModel model, ChatMemory memory) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    new StreamMetricsAdvisor(10),
                    MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
}

public Flux<String> streamForAuthorizedConversation(
        ChatClient client,
        String authorizedConversationId,
        String question
) {
    // Must verify ID ownership at the service layer before calling.
    return client.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                    ChatMemory.CONVERSATION_ID,
                    authorizedConversationId
            ))
            .stream()
            .content();
}
~~~

This example targets versions that still have `MessageChatMemoryAdvisor`/`ChatMemory.CONVERSATION_ID`. In Spring AI 2.1, those legacy Chat Memory components are deprecated in favor of **Session Memory**, where `SessionTurnAdvisor` and `SessionMemoryAdvisor` play distinct roles.

### 12.3. Avoid Mixing Temporary Context with Durable History

- `ChatClientRequest.context()` carries temporary parameters/metadata through the Advisor chain for a single call.
- `ChatMemoryRepository` manages messages currently belonging to conversation memory according to policy.
- `SessionService` manages the session/event log in the newer architecture.
- Vector Store can store embeddings and summaries for semantic retrieval—**it is not a full transcript**.
- Dedicated business systems manage critical state such as orders, learning progress, or permissions.

Never treat a key in advisor context as permanently saved. If a user asks "What did I study in the previous turn?", you must ensure memory/session was actually persisted and subsequent requests use the right `conversationId`.

### 12.4. Stream and Context Window

`MessageWindowChatMemory.maxMessages(12)` counts **messages**, not chunks, tokens, or turns. A stream with 500 chunks that produces one complete `AssistantMessage` can still occupy a single slot in the window, depending on provider/message aggregation and advisor storage.

Final prompt length depends on history, RAG documents, system instructions, tool outputs, and the current question. Streaming enables incremental display; it **does not automatically reduce** total input tokens sent to the model or output tokens generated by the model.

### 12.5. Durability When Web Client Disconnects

There are at least three valid policies depending on the product:

1. **Save only when the response completes:** if cancelled early, do not record a complete assistant answer.
2. **Save partial answer with status:** mark as `INCOMPLETE` and prevent the model from treating it as a finished answer.
3. **Continue running and saving even if client disconnects:** requires server-side work decoupled from the HTTP subscription, with its own ID/status, authorization, and cost limits.

Choose one policy and implement it intentionally. Never assume an HTTP disconnect stops every provider immediately, or that Flux `onComplete` lets you save and delete other records in a single transaction.

---

## 13. ToolCallingAdvisor and Streaming Loops

In Spring AI 2.x branches featuring `ToolCallingAdvisor`, a prompt may cause the model to invoke tools and continue processing after receiving tool results. In 2.1, `ToolCallingAdvisor` is auto-registered by `ChatClient` unless disabled by configuration.

### 13.1. One Request, Multiple Model Rounds

~~~mermaid
sequenceDiagram
    actor User as User
    participant Outer as StreamAdvisor outside tool loop
    participant Tool as ToolCallingAdvisor
    participant Inner as Advisor inside loop
    participant Model as ChatModelStreamAdvisor
    participant Exec as ToolCallback
    User->>Outer: Request "Compute result..."
    Outer->>Tool: nextStream
    Tool->>Inner: model round #1
    Inner->>Model: prompt with tools
    Model-->>Inner: tool call request
    Inner-->>Tool: response round #1
    Tool->>Exec: Invoke tool
    Exec-->>Tool: tool result
    Tool->>Inner: model round #2
    Inner->>Model: prompt with tool result
    Model-->>Inner: final answer
    Inner-->>Tool: response round #2
    Tool-->>Outer: Result Flux
    Outer-->>User: Stream final content per policy
~~~

This diagram simplifies how tool results/chunks are published to subscribers. Do not conclude that all intermediate tool calls must appear verbatim in `.content()`; filtering and signal emission behavior belongs to ToolCallingAdvisor/provider.

### 13.2. Advisor Position Determines Execution Count

According to 2.1 branch documentation, illustrative defaults:

~~~text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
SessionMemoryAdvisor:      HIGHEST_PRECEDENCE + 1000
ChatModelStreamAdvisor:    LOWEST_PRECEDENCE
~~~

- An Advisor with a smaller order than `ToolCallingAdvisor` sits **outside** the loop. It typically sees the request once at the turn level.
- An Advisor with a larger order sits **inside** the loop and may be called multiple times, once per model round.
- These are **branch-reference values**, not constants guaranteed across all versions. Measure actual `getOrder()` values.

If `StreamMetricsAdvisor` sits outside, its duration may include tool rounds. If inside, each round has its own metrics; summing the rounds may still omit time spent in outer processing.

### 13.3. Storing History When Tools Are Used

Do not assume legacy `JdbcChatMemoryRepository` retains every `AssistantMessage` containing tool calls and `ToolResponseMessage`. To audit tool executions, use a structured event log or 2.1 Session Memory, and verify which event types are actually appended.

A key danger is **triggering side effects multiple times** due to retries or tool loops. When a tool can mutate data (such as recording lesson progress), the tool itself must authorize the principal and enforce idempotency if business rules require it.

---

## 14. Error Scenarios and Responses

### 14.1. Error Before the First Chunk

For example, `ChatMemoryRepository` times out in `BaseAdvisor.before`, or the Vector Store is unavailable. The subscriber may receive `onError` without seeing any text. The UI should display an appropriate error and avoid fabricating a completed answer.

### 14.2. Error After Several Chunks

The model emits several chunks and then the provider drops the connection. The user has already seen part of the answer, yet no complete response or valid finish signal arrived.

Handling approaches:

- Display "Response interrupted" and let the user retry.
- If saving partial answers, clearly mark the status in the transcript and do not treat it as a complete `AssistantMessage`.
- Avoid automatically stitching an old partial answer with a new retry into a single answer without a mechanism to detect overlapping text.
- Record errors and chunk counts in metrics without logging sensitive payloads verbatim.

### 14.3. Error Inside StreamAdvisor

A `StreamAdvisor.map(...)` or `doOnNext(...)` can throw an exception. Reactor converts it to `onError`; outer Advisors can observe the error via `doOnError` or `doFinally`.

Do not let your measurement/logging code accidentally break responses. For example, in `doOnNext`, only increment a chunk counter; any transformation capable of failing should be tested separately and have a fallback policy.

### 14.4. Cache or Guardrail Returns an Alternative Flux

A StreamAdvisor can short-circuit, returning `Flux.just(...)`, `Flux.empty()`, or an error stream per contract. When it does, downstream Advisors do not run, including `ChatModelStreamAdvisor`.

When designing memory/auditing, consider whether a blocked request still needs an event recording the denial reason. Do not place a mandatory step after an Advisor that can short-circuit and assume it always executes.

### 14.5. Error in Memory Write After the Response

The model's `onComplete` does not prove the repository write succeeded. If the memory write sits inside the pipeline and fails, the stream can turn into an error after already emitting partial content. You cannot retract chunks already rendered in the UI.

If strict durability is required, use a protocol separating **output generated**, **output persisted**, and **confirmed to user**, instead of treating SSE closure as proof.

### 14.6. Cancellation and Resource Cleanup

A user closing a tab, an HTTP disconnect, a gateway timeout, or a `.take(5)` operator can send a cancel upstream. `doFinally(signal)` in `StreamAdvisor` is a good place to record terminal metrics, but cancellation is not equivalent to a transaction rollback.

For self-opened resources (files, connections, subscriptions), use Reactor resource management such as `usingWhen` or `doFinally` as appropriate; closing JDBC connections must follow the proper owner/lifecycle. Do not keep a JDBC connection/transaction open across an entire long-running stream by default.

---

## 15. Privacy, Security, and Data Boundaries

### 15.1. Authorization Occurs Before Memory/Retrieval Runs

A client-supplied `conversationId` is a **lookup key**, not proof of authorization. The API layer must:

1. Authenticate the user and tenant.
2. Verify the user has read/write permission for that conversation.
3. Enforce access permissions on documents retrieved from the Vector Store.
4. Only then invoke `ChatClient` with the authorized conversation ID.
5. Apply the same policy to both `.call()` and `.stream()`; never skip authorization just because it is streaming.

A prompt saying "do not disclose other people's data" cannot replace backend authorization checks.

### 15.2. Every Chunk May Contain Sensitive Data

Because streaming displays incrementally, content can reach the client **before** a final-response checker has enough data to decide. If the product requires blocking **before emitting any data**, post-completion inspection is insufficient: design buffering/guardrails/tools at appropriate stages and accept the latency trade-off.

Do not enable `SimpleLoggerAdvisor` with raw requests/responses in production without redaction, access controls, and retention policies. Metrics like chunk count, duration, and error types carry much lower risk than logging content.

### 15.3. Data from ChatMemory/Vector Store Is Not Trusted System Instruction

A RAG document or user history entry can contain prompt injection commands. When injecting them into prompts, preserve source roles, provenance, and data boundaries. Never elevate external content into tool-control authority. Permission checks at the tool/database layer must remain independent of the model's output.

### 15.4. Deletion Requests While a Stream Is Running

A user might delete a conversation while an old stream is still emitting or about to write memory. To avoid "resurrecting" deleted data:

- Bind requests/streams to a verified conversation ID and source version.
- Define a stream cancellation policy when a deletion request is accepted.
- Check deletion/tombstone status **before the final write step**.
- Delete/update embeddings, summaries, caches, and transcripts within scope.
- Track incomplete stores with retries and verification.

`ChatMemory.clear` does not automatically wipe every copy of the data. A single StreamAdvisor cannot replace cross-store deletion coordination.


---

## 16. End-to-End Stream Testing

A streaming test must verify more than the final text. It must observe **signal ordering**, model invocation count, authorization, and memory state after completion or interruption.

### 16.1. Representative Scenario Matrix

| Scenario | Input | What to verify |
| --- | --- | --- |
| Short answer | "List 3 points about ChatMemory." | Chunks reassemble in order. |
| Long answer | "Explain JDBC memory thoroughly." | Time-to-first-chunk, latency, and buffering. |
| Follow-up question | "Continue the example from the previous turn." | History retrieved for the right conversation. |
| RAG | "Find documentation on PostgreSQL." | Correct tenant retrieval, valid sources. |
| Tool calling | "Compute value using test tool." | Model/Advisor execution count across loop. |
| Early error | Fake provider throws immediately. | `onError`, no fabricated assistant answer. |
| Mid-stream error | Fake model emits two chunks then errors. | Partial text not treated as completed. |
| Early cancel | Subscriber cancels after 2 chunks. | `CANCEL`, memory follows policy. |
| Two users | Two distinct conversation IDs. | No cross-leakage of context, memory, or permissions. |
| Two requests same ID | Two concurrent calls. | Ordering/concurrent write policy enforced. |

### 16.2. Reactor Unit Tests Without a Model

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamSignalTest {

    @Test
    void forwardsChunksInOrder() {
        AtomicInteger count = new AtomicInteger();
        Flux<String> chunks = Flux.just("Spring ", "AI ", "stream")
                .doOnNext(chunk -> count.incrementAndGet());

        StepVerifier.create(chunks)
                .expectNext("Spring ", "AI ", "stream")
                .verifyComplete();

        assertEquals(3, count.get());
    }

    @Test
    void reportsUpstreamError() {
        Flux<String> chunks = Flux.concat(
                Flux.just("Partial"),
                Flux.error(new IllegalStateException("provider failed"))
        );

        StepVerifier.create(chunks)
                .expectNext("Partial")
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

`reactor-test` must be in test dependencies. This test only verifies the Flux contract and **does not test the Spring AI chain**. For integration tests, use a fake `ChatModel` or fake `StreamAdvisorChain` matching the API, along with a test memory repository.

### 16.3. Testing Advisor Ordering

Create A with order 10, B with order 20, and a fake model emitting two chunks. Expected sequence:

~~~text
A receives request, passes down chain
B receives request, passes down chain
Model emits chunk 1
B observes chunk 1
A observes chunk 1
Model emits chunk 2
B observes chunk 2
A observes chunk 2
Flux completes
~~~

Verify **element order** using `StepVerifier`; do not rely on log timestamps from different threads to prove ordering. If two Advisors share the same order, relative ordering is not guaranteed.

### 16.4. Testing Cancellation

Configure a fake model to emit a stream with controlled delays. Cancel before the final chunk:

- Was `doFinally(CANCEL)` invoked in the observing Advisor?
- How did the backend/provider react to cancellation?
- Was a chunk with a finish reason received?
- What is in memory after cancellation? Are partials marked?
- Are any tasks, subscriptions, or connections left open?

Do not assert that every provider must stop generating tokens instantaneously upon cancel.

### 16.5. Concurrency and Readback Tests

Two simulated requests sharing the same `StreamMetricsAdvisor` instance:

~~~text
conversation-A -> "I am learning JDBC."
conversation-B -> "I am learning Spring Security."
~~~

Ensure per-subscription counters/durations do not mix. After the streams complete, read back from the repository: correct conversations, no duplicate messages, and completed/partial states matching policy. For errors, cancellations, or retries, run separate readback checks. With tool loops, count model invocations using mocks or observations—**do not infer it from chunk counts**.

---

## 17. Guided Exercises

### Exercise A — Observing the Streaming Flow

Create a `ChatClient` with `StreamMetricsAdvisor` order 10, a fake model returning three chunks, and an SSE controller. Predict the request → StreamAdvisorChain → ChatModel path; measure three `onNext` events, the terminal signal, and duration. Try one failing run and one cancelled after two chunks.

**Pass criteria:** Distinguish chunks, finish reasons, terminal signals, and the response path through Advisors.

### Exercise B — Comparing StreamAdvisor and BaseAdvisor

Use `StreamAdvisor.doOnNext` to count every chunk; use `BaseAdvisor.before/after` to observe the request and final response. Test a successful stream, an error before finish reason, and cancellation.

**Pass criteria:** Explain why `BaseAdvisor.after` is neither a per-chunk callback nor a cleanup hook for all errors.

### Exercise C — Streaming with JDBC Memory

Create a `MessageWindowChatMemory` backed by a test JDBC repository, send turn one, then stream turn two asking about turn one. Inspect history before and after. Simulate slow/failing JDBC writes; measure time-to-first-chunk and token usage.

**Pass criteria:** Distinguish output rendered in the UI from persisted messages; do not treat `maxMessages` as a token limit.

### Exercise D — RAG and ToolCallingAdvisor

Attach a RAG Advisor with tenant metadata filtering and a mock tool on Spring AI 2.x. Measure metrics outside and inside the tool loop, checking model call counts, authorized documents, and which store retains tool events if auditing is required.

**Pass criteria:** Understand that a single request can trigger multiple model rounds without assuming every tool event appears in legacy chat memory.

### Exercise E — Errors, Cancellations, and Timeouts

Use a fake model emitting one chunk then throwing an error, or subscriber cancellation, or a gateway timeout. Read back memory/transcript after each scenario. Design `INCOMPLETE` or `FAILED` statuses per policy.

**Pass criteria:** Never treat an unconfirmed partial answer as a completed response.

### Exercise F — Authorization and Deletion During Active Streaming

Create conversations A and B owned by two different users. Attempt cross-ID access to verify denial; stream legitimately for A, then request deleting A while the stream is still running. Check tombstones, late writes, and copies across memory/transcript/Vector Store.

**Pass criteria:** No cross-tenant leaks or resurrection of deleted data from late callbacks.


---

## 18. Pitfall Matrix to Avoid

| Misconception | Why is it wrong? | How to handle it |
| --- | --- | --- |
| "`StreamAdvisor` receives `Flux<String>`." | `adviseStream` operates on `Flux<ChatClientResponse>`. | `.content()` is a text projection at the ChatClient layer. |
| "Each chunk is one token." | Providers determine chunk boundaries. | Measure tokens from appropriate usage/metadata. |
| "`BaseAdvisor.after` runs on every chunk." | By default it only runs on the chunk carrying a finish reason. | Use `StreamAdvisor` for per-element handling. |
| "`onComplete` proves JDBC write succeeded." | Memory commit is a separate step that can fail. | Verify persistence status or perform readback. |
| "`doFinally` always indicates completion." | It also fires for error and cancel. | Classify the terminal signal. |
| "Subscribe twice to log and stream SSE." | Can execute upstream and side effects multiple times. | Use a single Flux with observing operators. |
| "`collectList().block()` still streams incrementally." | Waits and buffers everything before returning. | Return the Publisher directly. |
| "A Scheduler makes JDBC non-blocking." | JDBC still occupies a worker thread while waiting on I/O. | Isolate blocking tasks and bound concurrency. |
| "Cancel guarantees provider billing stops immediately." | Upstream/network may handle cancellation with delay. | Measure behavior and set provider limits. |
| "One request calls the model only once." | ToolCallingAdvisor can loop. | Track invocation count and enforce idempotency. |
| "Having memory means tool history is always complete." | Legacy Chat Memory repositories have limits on tool messages. | Choose an appropriate event log or Session Memory. |
| "Conversation ID alone proves authorization." | The ID is only a routing key. | Enforce server-side authorization and metadata filters. |
| "Deleting from the window forgets everywhere." | Vectors, summaries, transcripts, and caches are independent. | Run a deletion workflow verified per store. |

---

## 19. Safe Streaming Implementation Checklist

- [ ] Verify Spring AI version, Reactor version, and `StreamAdvisor`/`ChatClient` signatures.
- [ ] Understand how `.stream().content()` differs from `chatResponse()` and `chatClientResponse()`.
- [ ] Know Advisor ordering via `getOrder()` and the terminal ChatModel invocation point.
- [ ] Do not manually invoke the model a second time when the chain already includes a terminal Advisor.
- [ ] Custom `StreamAdvisor` continues the chain exactly once in the standard case.
- [ ] Process individual chunks with `StreamAdvisor`, not `BaseAdvisor.after` for every element.
- [ ] Observe complete, error, cancel, time-to-first-chunk, and total duration separately.
- [ ] Use an appropriate scheduler for blocking work; never block chunk-emitting threads.
- [ ] SSE controller returns the Flux without self-subscribing and returning the same Publisher.
- [ ] Do not use `collectList().block()` when incremental display is desired.
- [ ] Test long responses, backpressure, timeouts, buffering, and provider failures.
- [ ] Distinguish the Memory window from transcripts/event logs and the Vector Store.
- [ ] Define persistence policies for partial/complete answers on errors, retries, or client disconnects.
- [ ] Ensure idempotency when tool loops and retries cause side effects.
- [ ] Enforce user/tenant authorization before retrieving memory or RAG data.
- [ ] Maintain a forget policy and prevent late writes from active streams to tombstoned conversations.
- [ ] Do not log raw prompts or raw chunks unredacted in production logs.
- [ ] Have fake-model tests covering `onComplete`, `onError`, `CANCEL`, and concurrency.

## 20. Self-Assessment Questions

1. What is the return type of `chatClient.prompt().stream().content()`?
2. What types does `StreamAdvisor.adviseStream` accept and return?
3. Which method continues the streaming Advisor chain?
4. Why does `ChatModelStreamAdvisor` typically sit at the end of the chain?
5. How does `ChatClientResponse` differ from `ChatResponse`?
6. Can a chunk be treated as equal to a token?
7. Why is `BaseAdvisor.after` not a callback for every chunk?
8. How do `onNext`, `onComplete`, `onError`, and cancel differ?
9. What does `doFinally` help measure, and why does it not prove memory persistence succeeded?
10. Why is `collectList().block()` unsuitable for HTTP streaming?
11. What risk arises when a Flux is subscribed to a second time?
12. Does a stream cancelled after two chunks mean a complete `AssistantMessage` was saved?
13. How does `ToolCallingAdvisor` in Spring AI 2.x affect how many times the model is called?
14. Why does `maxMessages(12)` not strictly bound token cost?
15. If a vector document matches a question but belongs to another tenant, where must it be checked?
16. When a user deletes a conversation while a stream is still running, what must the final write step check?

**Hints:** (1) `Flux<String>`; (2) `ChatClientRequest` and `StreamAdvisorChain`, returning `Flux<ChatClientResponse>`; (3) `nextStream(request)`; (4) calls `ChatModel.stream` after Advisors; (5) includes advisor context; (6) no; (7) only runs on chunks carrying a finish reason; (8) element/completion/error/cancellation; (9) terminal metrics, not a transaction replacement; (10) waits for all data before returning; (11) may re-run upstream and side effects; (12) no; (13) multiple model/tool rounds; (14) messages vary in length and prompts include other sources; (15) backend and server-side authorization; (16) deletion/tombstone status, version, and policy.

---

## 21. Official References

The following documents may change across release branches. Cross-check against your application's dependencies:

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, ordering, and Reactor examples.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, `chatResponse()`, `chatClientResponse()`, and HTTP streaming.
- [Spring AI — Writing an Advisor (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor`, `StreamAdvisor`, schedulers, aggregators, and response handling.
- [Spring AI — StreamAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisor.html): `adviseStream` signature.
- [Spring AI — ChatModelStreamAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ChatModelStreamAdvisor.html): terminal streaming model Advisor.
- [Spring AI — ChatClientMessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html): response aggregation for observation.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): context windows, repositories, and MessageChatMemoryAdvisor.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): session event log and active view.
- [Spring AI — Tool Calling Loop (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/loop.html): tool loops and recursive Advisors.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): Flux, subscriptions, terminal signals, schedulers, and backpressure.
- [Project Reactor — Testing](https://projectreactor.io/docs/test/release/reference/): `StepVerifier` and reactive testing.

### Key Takeaway

**`ChatClient.stream()` builds a reactive pipeline through `StreamAdvisorChain` to `ChatModelStreamAdvisor`, then propagates `ChatClientResponse` chunks back through the Advisors to the consumer.** `StreamAdvisor` suits per-element or terminal-signal handling; `BaseAdvisor` suits before/after logic, though `after` does not run on every chunk. Reliable systems must properly manage ordering, schedulers, stream cancellation, tool loops, retrieval authorization, and memory persistence status—never assuming from characters appearing on screen that every step has completed.
