# Avoiding Blocking Repository Calls on Reactive Threads in Spring AI Streaming

## 1. Real-World Problem: Token Streaming Can Still Stall Because of Memory

A Spring WebFlux application answers questions using `ChatClient.stream().content()`. The browser receives incremental text chunks via Server-Sent Events (SSE). The team adds conversational memory using `ChatMemory` and a JDBC repository to retain context across application restarts.

Initially the chatbot runs smoothly. When many users send questions concurrently, SSE connections slow down abnormally and unrelated requests also see rising latency. Thread inspection reveals several reactive threads blocked waiting for database connections.

The issue is not "streaming doesn't support memory." The issue is that **a synchronous memory lookup can hold a Reactor thread that is supposed to serve many concurrent connections**.

Pattern to avoid:

```java
Flux<String> reply(String conversationId, String question) {
    // DANGEROUS in a WebFlux endpoint if the memory backend uses synchronous I/O:
    List<Message> history = chatMemory.get(conversationId);

    // The method returns a Flux, yet the read above already blocked the caller.
    return callModelWithHistory(history, question);
}
```

Conversely, a **built-in** Spring AI Advisor may already perform appropriate scheduler offloading for the streaming branch. Do not apply fixes assuming "any `ChatMemoryRepository` definitely blocks the event loop." Distinguish **synchronous storage APIs**, **call sites**, **Advisor schedulers**, and the **actual executing threads**.

This lesson belongs to the **Streaming** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module covers managing conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, Memory Advisors on `ChatClient`, context window limits, semantic retrieval via Vector Store, and controlling privacy, cost, and consistency.

**Lesson goal:** identify and eliminate blocking repository calls **directly on reactive processing threads**, while preserving message roles, response persistence lifecycles, and streaming behavior.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a reactive publisher from genuinely non-blocking I/O operations.
2. Identify `ChatMemory` read/write sites that risk blocking threads.
3. Verify the scheduler used by built-in Memory Advisors on your active Spring AI version.
4. Use `Mono.fromCallable(...)` or `Mono.fromRunnable(...)` with `Schedulers.boundedElastic()` to isolate application-written synchronous operations.
5. Understand the difference between `subscribeOn` and `publishOn`, especially when building multi-step `Flux` pipelines.
6. Design memory persistence policies for stream completion, cancellation, errors, and retries.
7. Test threads, latency, backpressure, consistency, and authorization by `conversationId`.

## 2. What Does Reactor "Non-Blocking" Mean?

WebFlux and Project Reactor use `Mono<T>` and `Flux<T>` to model asynchronous data streams. Under an event-loop execution model, a small pool of threads serves many connections while waiting on network I/O.

When an event-loop thread waits on a JDBC query or a synchronous HTTP call, it cannot process other events during that wait. Consequently, latency rises even for unrelated requests.

```mermaid
flowchart TD
    R[WebFlux / SSE Request] --> E[Reactor event-loop]
    E --> A[Prepare prompt]
    A --> B{How is memory read?}
    B -->|Synchronous JDBC directly on event-loop| X[Thread waits on DB]
    X --> Y[Degrades capacity for other requests]
    B -->|Offload synchronous work| W[boundedElastic worker]
    W --> DB[(ChatMemoryRepository)]
    DB --> W
    W --> N[Resume reactive pipeline]
    N --> M[ChatModel streaming]
    M --> S[SSE to client]
```

### Note on the Nature of Reactor Types

Merely returning `Mono` or `Flux` **is insufficient** to prove a method is non-blocking.

For example:

```java
Mono<List<Message>> historyMono = Mono.just(chatMemory.get(id));
```

`chatMemory.get(id)` executes **eagerly** to produce the argument to `Mono.just(...)`. If that call hits synchronous JDBC, the calling thread blocks before the `Mono` is even constructed.

Similarly, inside `map(...)` or `doOnNext(...)`, calling `repository.save(...)` directly remains a synchronous call; sitting inside a Reactor operator does not automatically make blocking I/O asynchronous.

## 3. ChatClient Streaming and Repositories Are Different Kinds of Work

In Spring AI, `ChatClient` provides the standard streaming call path:

```java
Flux<String> output = chatClient.prompt()
        .user("Explain the difference between ChatMemory and Vector Store.")
        .stream()
        .content();
```

`Flux<String>` emits text segments while the model generates a response, provided the provider and model support streaming. It is not an immediate complete `String`.

Meanwhile, the legacy `ChatMemory` API exposes synchronous operations:

```java
List<Message> history = chatMemory.get(conversationId);
chatMemory.add(conversationId, messages);
chatMemory.clear(conversationId);
```

The backend behind `ChatMemoryRepository` may be in-memory or a database using a synchronous driver. The `get`/`add` methods in that interface **do not return publishers** and do not express asynchronous completion to Reactor.

| Component | Typical API Shape | What to Watch |
| --- | --- | --- |
| `ChatClient.stream().content()` | `Flux<String>` | Provider streaming, subscription, cancellation |
| `ChatMemory.get(id)` | `List<Message>` | May perform synchronous database reads |
| `ChatMemory.add(id, messages)` | `void` | May read/write/evict and persist synchronously |
| JDBC `ChatMemoryRepository` or sync adapter | Synchronous methods | Blocking I/O, connection pool |
| `VectorStore.similaritySearch(...)` on sync impl | List of documents | Can also block on network/database queries |
| `MessageChatMemoryAdvisor` | `CallAdvisor`/`StreamAdvisor` | Verify scheduler on the streaming branch |
| Custom `StreamAdvisor` | `Flux<ChatClientResponse>` | Never call blocking I/O directly inside `map/doOnNext` |

**Distinction:** a synchronous API is a signal to inspect further, yet an Advisor may already wrap that call on an appropriate scheduler. Which thread executes the work matters more than the repository's class name.

## 4. Where Can Memory Reads Block?

A streaming turn accesses memory at several points:

```mermaid
sequenceDiagram
    autonumber
    participant B as WebFlux/SSE
    participant A as Memory Advisor
    participant R as ChatMemoryRepository
    participant L as ChatModel
    B->>A: Request with conversationId
    A->>R: Read history by ID
    R-->>A: User/Assistant messages
    A->>L: Prompt with history + question
    loop Streaming
        L-->>A: Next chunk
        A-->>B: Forward chunk to client
    end
    Note over A,R: On completion, policy may save reply
    A->>R: Update memory per policy
    R-->>A: Success or error
```

Across this lifecycle, examine three points:

1. **Before the model runs:** reading history to build the prompt. If the repository is slow, the user waits longer for the first token.
2. **While the stream emits signals:** a custom Advisor might hit the repository on every chunk. This design is typically inefficient and dangerous.
3. **After the stream finishes or changes state:** persisting user/assistant messages or turn status. Synchronous writes inside a streaming thread callback can stall the signal-delivery thread.

In addition, **verifying ownership** of `conversationId`, writing audit logs, querying a Vector Store, or invoking tools may also use synchronous services. Never offload only `ChatMemory.get(...)` while forgetting other I/O calls.

## 5. Do Not Assume Built-In Advisors Always Block the Event Loop

Official Spring AI docs explain that built-in Advisors implement the streaming branch reactively and use a `Scheduler` configurable from their builder; many Advisor APIs expose a `scheduler(Scheduler)` method.

For instance, `MessageChatMemoryAdvisor` variants supporting the builder allow:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.scheduler.Schedulers;

MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .scheduler(Schedulers.boundedElastic())
                .build();
```

With `ChatMemory` backed by a synchronous JDBC repository, an appropriate scheduler keeps the blocking steps of the streaming path off the event loop. **This does not mean your own custom callbacks automatically switch threads.**

### Always Check Your Version

- `MessageChatMemoryAdvisor.Builder.scheduler(...)` exists in Javadocs of supporting versions; verify against your actual BOM and JARs.
- The Advisor's default scheduler may already be suitable. Do not attach a custom scheduler blindly based on generic advice.
- Starting in Spring AI 2.1, legacy `ChatMemory` and `MessageChatMemoryAdvisor` are marked deprecated; Session Memory provides the replacement. Session Advisor docs likewise describe running reads/writes on a Scheduler for streaming.
- `.call()` and `.stream()` are two distinct execution paths. A stream-safe configuration does not prove a synchronous `.call()` inside a WebFlux endpoint won't block.

**Verification order should be:** use the version-appropriate built-in API → inspect the scheduler the Advisor uses → observe actual runtime threads → customize only after pinpointing a real blocking site.

### Example ChatClient with Memory Advisor

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.scheduler.Schedulers;

@Configuration
class StreamingMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient streamingChatClient(
            ChatClient.Builder builder,
            ChatMemory memory) {

        var advisor = MessageChatMemoryAdvisor.builder(memory)
                .scheduler(Schedulers.boundedElastic())
                .build();

        return builder
                .defaultSystem("You are a Spring AI learning assistant. Answer clearly in English.")
                .defaultAdvisors(advisor)
                .build();
    }
}
```

This example uses the legacy `ChatMemory` API group. Spring AI may already auto-configure a `ChatMemory` bean; avoid duplicate bean definitions. When using Session Memory or another release, class and builder names may differ.

## 6. Wrong Pattern: Blocking Before Returning the Flux

```java
import reactor.core.publisher.Flux;

Flux<String> streamBad(String id, String question) {
    List<Message> history = chatMemory.get(id); // Executes immediately on caller thread.
    List<Message> messages = new ArrayList<>(history);
    messages.add(new UserMessage(question));
    return chatClientWithoutMemoryAdvisor
            .prompt(new Prompt(messages))
            .stream()
            .content();
}
```

This code uses valid prompt-building APIs yet **reads the repository at the wrong place**. In the hands-on section later, we will wrap `chatMemory.get(...)` inside `Mono.fromCallable(...)` to eliminate blocking on the caller thread.

The core issue: `chatMemory.get(id)` runs **before** Reactor has any chance to schedule subscription. Even if you subsequently write:

```java
return streamBad(id, question)
        .subscribeOn(Schedulers.boundedElastic());
```

`streamBad(...)` has already executed the memory read before `subscribeOn(...)` is attached. You cannot fix an already-executed blocking call by appending `subscribeOn` downstream.

## 7. Right Pattern: Wrap Each Blocking Call in a Lazy Mono

Project Reactor recommends a clear pattern for integrating synchronous APIs:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<List<Message>> historyMono =
        Mono.fromCallable(() -> chatMemory.get(conversationId))
                .subscribeOn(Schedulers.boundedElastic());
```

What happens here?

1. `Mono.fromCallable(...)` takes a lambda and **does not invoke the repository at declaration time**.
2. Upon subscription, `subscribeOn(Schedulers.boundedElastic())` runs the source work on a scheduler suited for blocking I/O.
3. Once `get(...)` returns the list, downstream reactive stages receive the history.
4. If the read throws, the `Mono` emits `onError` instead of swallowing the failure.

**This pattern fixes the read site.** It does not automatically offload writes at the end of the stream; writes must be handled separately.

### Writing Memory as a Mono<Void>

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Void> saveMessages(String id, List<Message> messages) {
    return Mono.fromRunnable(() -> chatMemory.add(id, messages))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
```

`Mono.fromRunnable` handles synchronous work with no return value. In the pipeline, **compose/chain this publisher** so it actually executes:

```java
return saveMessages(id, messages)
        .thenReturn("Saved");
```

Never invoke `saveMessages(...)` and discard the `Mono` without subscribing, or the write will never run. At the same time, never call `subscribe()` inside a business service to "push writes to the background": doing so detaches error handling and commit lifecycle from the request.

## 8. subscribeOn vs. publishOn: Similar Names, Not Interchangeable

| Operator | Typical Role | How to Use for Synchronous Repositories? |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Selects scheduler for upstream subscription | Place right next to `Mono.fromCallable`/`fromRunnable` wrapping I/O |
| `publishOn(scheduler)` | Switches execution thread for downstream operators | Useful for downstream work, but cannot undo blocking that already happened upstream |
| `flatMap(...)` | Chains asynchronous publishers | Safe only if inner blocking calls are properly wrapped |
| `map(...)` | Synchronous data transformation | Never call slow repositories directly in a mapper |
| `doOnNext(...)` | Signal observation side-effect | Not a reliable or auto-offloaded database write mechanism |
| `doFinally(...)` | Observes COMPLETE/ERROR/CANCEL | Should not perform direct blocking I/O |
| `then(...)`/`concatWith(...)` | Establishes ordering between publishers | Ideal when stream must complete before writing |

### Bad Example: Blocking Inside map

```java
return questionMono.map(question -> {
    chatMemory.add(id, List.of(new UserMessage(question)));
    return question;
});
```

`map` runs on whatever scheduler carries the signal at that point. If that is an event-loop thread, JDBC blocks it.

### Controlled Approach

```java
return questionMono.flatMap(question ->
        Mono.fromRunnable(() ->
                        chatMemory.add(id, List.of(new UserMessage(question))))
                .subscribeOn(Schedulers.boundedElastic())
                .thenReturn(question)
);
```

This snippet still does not decide **whether the user message should be saved before the model responds**; that is a consistency choice, not a scheduler question. The example purely illustrates isolating blocking I/O from the signal thread.

### Do Not Blindly Shift the Entire Stream onto boundedElastic

Putting `flux.publishOn(Schedulers.boundedElastic())` at the start of a pipeline shifts all token processing onto worker threads, adds scheduling overhead, and **does not retroactively cover** an eager read that ran earlier. Better to pinpoint synchronous I/O and wrap each call in its own lazy publisher.

## 9. Two Architectural Options: Built-In Advisor or Manual Orchestration

Both architectures are valid, with different responsibilities.

### Option A — Keep Using a Memory Advisor

```text
WebFlux endpoint
  -> ChatClient.stream()
      -> Memory Advisor (appropriate scheduler)
          -> ChatMemory / synchronous repository
          -> ChatModel streaming
          -> Memory Advisor updates when criteria are met
  -> SSE client
```

Advantage: minimal code, adheres to Spring AI contracts, and delegates memory management to the Advisor.

Required actions:

- Verify the Advisor's scheduler in your exact version.
- Never make extra blocking `chatMemory.get` or `add` calls in the controller.
- Never manually inject history when the Advisor already does so.
- Test behavior on stream complete/cancel/error and tool calls.
- Observe actual thread names like `reactor-http-...`, `boundedElastic-...`, or other pools in tests—do not guess from class names.

### Option B — Orchestrate Read, Stream, and Write Manually

```text
Authorized request
  -> Mono.fromCallable(memory.get) on boundedElastic
  -> Build Prompt from history + current UserMessage
  -> ChatClient WITHOUT Memory Advisor
  -> Flux<String> model chunks
  -> Accumulate valid text
  -> Mono.fromRunnable(memory.add) on boundedElastic
  -> Complete stream
```

This option fits when custom persistence rules are required—for example, keeping full transcripts, tracking turn states, or handling cancellation explicitly. However, the app becomes responsible for **no duplicate writes**, **preserving roles**, **not mangling tool parts**, and **managing concurrency**.

Never mix the two options by letting `MessageChatMemoryAdvisor` write automatically while also calling `chatMemory.add` manually for the same user/assistant pair.

## 10. Sample Code: Streaming with an Offloaded Synchronous Repository

The example below uses `ChatClient.prompt(Prompt)` and `ChatClient.stream().content()` to demonstrate reads and writes on proper schedulers. This is the **manual orchestration** path: the passed `ChatClient` **has no default Memory Advisor**.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

class OffloadedMemoryStreamingService {

    private final ChatMemory chatMemory;
    private final ChatClient clientWithoutMemoryAdvisor;
    private final Scheduler blockingIoScheduler = Schedulers.boundedElastic();

    OffloadedMemoryStreamingService(
            ChatMemory chatMemory,
            ChatClient clientWithoutMemoryAdvisor) {
        this.chatMemory = chatMemory;
        this.clientWithoutMemoryAdvisor = clientWithoutMemoryAdvisor;
    }

    Flux<String> stream(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            return Flux.error(
                    new IllegalArgumentException("conversationId is required"));
        }
        if (question == null || question.isBlank()) {
            return Flux.error(new IllegalArgumentException("question required"));
        }

        UserMessage current = new UserMessage(question);

        // Reading history is synchronous I/O, run on a suitable worker.
        Mono<List<Message>> history =
                Mono.fromCallable(
                        () -> chatMemory.get(authorizedConversationId))
                        .subscribeOn(blockingIoScheduler);

        return history.flatMapMany(previous -> Flux.defer(() -> {
            List<Message> messages = new ArrayList<>();
            messages.add(new SystemMessage(
                    "You are a Spring AI learning assistant. Answer clearly in English."));
            messages.addAll(previous);
            messages.add(current); // Add the current question once.

            // Intended for a simple single-subscription text stream.
            StringBuilder completedText = new StringBuilder();

            Flux<String> modelText = clientWithoutMemoryAdvisor
                    .prompt(new Prompt(messages))
                    .stream()
                    .content();

            Mono<Void> persistCompletedTurn =
                    Mono.fromRunnable(() -> chatMemory.add(
                            authorizedConversationId,
                            List.of(
                                    current,
                                    new AssistantMessage(completedText.toString())
                            )))
                            .subscribeOn(blockingIoScheduler)
                            .then();

            return modelText
                    .doOnNext(completedText::append)
                    // Persist only after the model Flux COMPLETES normally.
                    .concatWith(persistCompletedTurn.thenMany(
                            Flux.<String>empty()));
        }));
    }
}
```

### Detailed Lifecycle Explanation

- `Mono.fromCallable(...)` defers `chatMemory.get` until subscription and schedules it on `boundedElastic`.
- `Flux.defer(...)` allocates a fresh `StringBuilder` **per subscription** and builds the Prompt from retrieved history.
- `ChatClient.prompt(new Prompt(messages))` constructs the prompt with `SystemMessage`, history, and exactly one new `UserMessage`.
- `.stream().content()` streams chunks to the client; `doOnNext` only appends text to an in-memory JVM buffer, **performing zero blocking I/O**.
- `concatWith(...)` ensures the persistence Mono is subscribed to **only after `modelText` completes successfully**.
- `Mono.fromRunnable(...).subscribeOn(...)` moves `ChatMemory.add` off the token-emitting thread.
- If the model emits `onError` or the subscription cancels early, the `concatWith` tail **does not run**, so the turn pair is not saved by this path.

**Warning:** this illustrates **text-only** chat, not a complete production solution. A `StringBuilder` does not replace an aggregator that understands tool/media/reasoning parts; use proper `ChatResponse` aggregation when storing structured messages. A request can also deliver tokens to the client yet cancel before commit; the app must define states and retry rules.

### Why Not Self-Subscribe Inside the Service?

Do not write:

```java
chatMemoryWriteMono.subscribe(); // Fire-and-forget loses errors and detaches lifecycle.
return modelText;
```

Write failures could go unreported to the request; writes could proceed after user cancellation, and ordering against the next turn becomes fragile. When asynchronous persistence decoupled from the HTTP request is truly needed, use a managed job/event/outbox mechanism with state tracking and idempotency—never an ad-hoc `subscribe()`.

## 11. Pattern Boundary: Streaming Does Not Equal Successful Persistence

The pattern above streams tokens first and persists afterward. Distinguish two facts:

- **Delivery:** the user may have seen response text over SSE.
- **Persistence:** the repository accepted and stored the message pair per policy.

Example timeline:

```text
12:00:00.000  Model starts streaming
12:00:00.800  Client sees chunk "You can use..."
12:00:01.400  Model finishes
12:00:01.450  Memory write starts
12:00:02.100  JDBC timeout
```

Here, the client saw the answer, yet the request fails with a write error after the chunks. The next turn will lack complete memory. Never infer from "stream finished" that "durable save succeeded."

### When Stronger Guarantees Are Required

If the product requires **not reporting completion before persistence succeeds**, you can:

1. Stream chunks alongside an `IN_PROGRESS` state.
2. After persistence succeeds, emit an application `COMMITTED` or `DONE` event.
3. If persistence fails, emit a `PERSISTENCE_FAILED` event / controlled termination.
4. On retry, rely on `requestId` and persistence state to avoid generating duplicate replies.

This is a **custom application protocol**, not mandatory Spring AI SSE event names. Once HTTP response headers/SSE stream have started, you cannot retroactively change the entire HTTP status to 500 like an unsent synchronous response.

### Alternative: Respond Only After Commit

If persistence must succeed before any answer appears, the app can buffer all output, write to the repository, and then send data to the client. This **trades away true streaming** in exchange for strict publish-vs-persist consistency. Never describe such a buffer-to-completion flow as token-by-token streaming.

## 12. Cancellation and Errors: Never Save Partial Responses as Complete

Key Reactor signals:

| Signal | Meaning | Recommended Memory Policy |
| --- | --- | --- |
| `onNext(chunk)` | New chunk arrived | Buffer/display; never write DB per chunk |
| `onComplete` | Publisher finished | May proceed to persist completed turn |
| `onError` | Stream failed | Log error in audit/event store; decide whether to retain user input |
| `cancel` | Subscriber stopped receiving | Explicitly decide partial retention, model cancellation, retry |
| `doFinally(signalType)` | Observes completion including cancel/error/complete | Lightweight logging/metrics; no direct blocking I/O |

**Subtle detail:** `onComplete` from `.stream().content()` only means the `Flux` ended per its publisher contract. If the provider stopped due to **truncation/content filter/tool call**, business rules may not consider it a complete answer. When you need finish reason or usage, use `.stream().chatResponse()` or metadata-rich response types per your API version rather than joining raw `String` chunks.

### Should Text Be Saved When the Client Cancels?

There is no single universal rule:

- **Do not save:** prevents unfinished answers from entering history; however, the user may have read text that the model won't recall next turn.
- **Save tagged partial:** fits dedicated transcripts/audit logs; must never masquerade as a complete `AssistantMessage` in `ChatMemory`.
- **Continue server-side work and commit:** only if architecture permits and business rules demand it, with deduplication and cost caps.

If state must be saved on cancel after the subscriber disconnected, do not rely on `concatWith` running. Use an intentionally designed request-independent persistence mechanism.

## 13. Why Not Save One Message per Token?

Anti-pattern example:

```java
return modelText.doOnNext(chunk ->
        chatMemory.add(id, List.of(new AssistantMessage(chunk))));
```

This causes:

1. **Blocking I/O on the signal thread** for every received chunk.
2. Hundreds or thousands of writes for a single answer.
3. History cluttered with fragmented `AssistantMessage`s instead of one coherent turn.
4. `MessageWindowChatMemory` prematurely evicting earlier context as chunks flood in.
5. Untagged partial content left in memory when streams fail mid-way.
6. Duplicate entries in the repository if chunks replay or clients retry.
7. Severe write contention across concurrent conversations.

**Proper practice:** aggregate results per **complete turn** and write at a well-defined point, or use built-in Session/Advisor APIs that manage lifecycle. For responses with tool calls or media, use an aggregator that understands message structure rather than plain text joining.

## 14. Custom StreamAdvisor: Where Must Blocking Work Move to a Scheduler?

In Spring AI, `StreamAdvisor` exposes `adviseStream(...)` and `StreamAdvisorChain.nextStream(...)`. A custom Advisor might fetch extra business data before the model runs:

```java
// Structural pseudocode; constructors/APIs vary by version.
Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return Mono.fromCallable(() -> blockingDataSource.read(request))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(data -> {
                ChatClientRequest enriched = enrich(request, data);
                return chain.nextStream(enriched);
            });
}
```

`blockingDataSource` and `enrich` are **application-built components**. Check exact `StreamAdvisor` signatures and request/response types for your version. The goal is illustrating **deferred, offloaded synchronous sources** while keeping the stream composed reactively.

### Anti-Pattern Inside an Advisor

```java
return chain.nextStream(request)
        .map(response -> {
            jdbcRepository.save(entity); // Not guaranteed safe on the signal thread.
            return response;
        });
```

If persisting response-driven data, hand it off to an ordered, scheduler-managed write flow—**do not** slap `publishOn` somewhere blindly without checking which threads run what.

### Where to Place Guards?

If an authorization check hits a synchronous database, it must also be offloaded inside a reactive pipeline. Even more importantly, enforce checks **before retrieving conversation memory**; never simply offload history loading onto `boundedElastic` and read unauthorized data on a worker thread.

## 15. Spring WebFlux Controller: Return the Publisher, Never Block or Subscribe Manually

A simple SSE endpoint:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class StreamingController {

    private final OffloadedMemoryStreamingService service;

    StreamingController(OffloadedMemoryStreamingService service) {
        this.service = service;
    }

    @GetMapping(value = "/api/chat/stream",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<String> stream(@RequestParam String conversationId,
                        @RequestParam String question) {

        // ILLUSTRATIVE: production must authenticate, verify ownership, and
        // prefer POST for sensitive questions or long payloads.
        return service.stream(conversationId, question);
    }
}
```

`GetMapping` is used here for a quick SSE demo; it is **not recommended for production sensitive chat data** because query strings land in URL logs and caches. In real systems, use an appropriate route, authenticate and authorize before calling the service, and if authorization hits a sync DB in WebFlux, make it reactive or offload it too.

**Do not write:**

```java
String text = service.stream(id, question)
        .collectList()
        .block()  // Blocks request thread; destroys streaming benefits.
        .toString();
```

Nor write:

```java
service.stream(id, question).subscribe(System.out::println);
return Flux.empty();
```

The framework must own the subscription and response lifecycle. Calling `subscribe()` inside a controller detaches work from the client connection, breaking backpressure, cancellation, and error propagation.

## 16. High-Frequency Reads/Writes: Batching, boundedElastic, and Load

`Schedulers.boundedElastic()` adapts blocking libraries, yet **it does not convert JDBC into a non-blocking driver**. Each pending query still ties up a worker thread for its duration.

### Under Rising Traffic

| Symptom | What Can Happen |
| --- | --- |
| Many concurrent requests | Many tasks waiting on I/O inside `boundedElastic` |
| Small connection pool | Workers block waiting for DB connections, spiking latency |
| Slow database | Queues grow, lengthening time-to-first-token |
| Writing once per token | Task and write volume explodes |
| Creating a fresh scheduler per request | Wastes threads/memory and complicates resource lifecycle |
| Unbounded concurrent conversations | Exhausts threads/connections or builds huge backlogs |

Use the shared scheduler or **a single bounded dedicated scheduler** when load isolation is needed, with proper shutdown cleanup on application exit. Never create a new `Schedulers.newBoundedElastic(...)` per message or subscription.

Under heavy throughput with a **truly reactive database driver**, consider building an appropriate reactive storage layer. Note, however, that as long as calls pass through the synchronous `ChatMemoryRepository` interface, swapping the underlying backend **does not automatically make that API non-blocking**. You may need an adapter/API at a different layer.

### Concurrency Bounds

A practical policy may:

- Cap total concurrent streaming requests across the service.
- Cap concurrent turns for the **same conversation ID**.
- Configure repository read/write timeouts and circuit breakers where appropriate.
- Monitor scheduler queue delay and connection pool utilization.
- Minimize repository round-trips: one read before model call, one write per completed turn where business rules allow.
- Trim prompt history via `MessageWindowChatMemory`/view selection without compromising full transcript retention.

Never mistake increasing thread counts for infinite scalability; the database, network, and model provider remain hard system bottlenecks.

## 17. Backpressure, SSE, and Client Speed

Reactor `Flux` enforces demand/backpressure at the Reactive Streams level. At the HTTP/SSE boundary, however, network speed, server/client buffers, and model streaming do not always regulate each other cleanly.

Questions to observe:

- Is the client reading SSE fast enough?
- When the client disconnects, does upstream receive cancellation?
- If the model emits chunks faster than the network drains, where do they buffer and how large does the buffer grow?
- Does an accumulating `StringBuilder` buffer enforce a size cap?
- How long does the post-stream repository write take before the HTTP response closes?
- If the server enforces an SSE timeout, does persistence continue or get cancelled?

**Backpressure cannot fix a thread-blocking JDBC call.** It regulates signal demand within the pipeline, whereas synchronous calls must be properly isolated and wrapped.

### Bounding Accumulated Responses

The `StringBuilder` in Section 10 had no size limit. In production apps, enforce:

- Model max output token limits when supported by the API.
- Memory buffer caps if answers grow abnormally long.
- Avoiding copying the entire accumulated response on every chunk.
- Alternative strategies when streaming large files, media, or tool payloads.
- Separating display payloads from content suitable for long-term memory.

## 18. Consistency: Multiple Parallel Streams on the Same conversationId

Suppose two requests A and B share a `conversationId`:

```text
A: read memory = H
B: read memory = H
A: stream many chunks...
B: stream many chunks...
B: saveAll(id, H + B)
A: saveAll(id, H + A)
```

Even when **all reads/writes are offloaded onto `boundedElastic`**, lost updates or out-of-order writes remain possible. A scheduler only changes **where I/O runs**—it provides no turn-wide transaction.

Separate each concern:

| Concern | Primary Solution |
| --- | --- |
| Event-loop blocking | Schedulers or reactive I/O |
| Two interleaved streams on same ID | Serialize turns per conversation ID / actor / queue |
| Retries duplicating messages | Idempotency keys + request state |
| Overwritten turn lost | Versioning / optimistic concurrency or matching storage semantics |
| Data lost on restart | Durable repository and backup configuration |
| Context forgotten outside window | Dedicated retention / views / semantic memory |
| Uncertainty whether stream finished | Explicit turn state and completion events |

Never use `synchronized` on a local JVM object and assume the conversation is locked across multiple replicas. Distributed deployments require properly scoped ID coordination.

## 19. Safe Vector Store Handling in Streaming

If, prior to streaming, the app executes:

```java
List<Document> matches = vectorStore.similaritySearch(request);
```

and the backend's `similaritySearch` blocks, it poses the same risk as `chatMemory.get`. In a reactive pipeline you can write:

```java
Mono<List<Document>> matches =
        Mono.fromCallable(() -> vectorStore.similaritySearch(request))
                .subscribeOn(Schedulers.boundedElastic());
```

Then combine it with history without losing ordering, precedence, or access controls—for example via `Mono.zip(historyMono, matches)` inside an appropriate pipeline.

However:

- **Authorize before retrieval:** never query globally and rely on the model to filter out unauthorized data.
- **Do not assume every Vector Store is blocking:** some adapters/backends expose different APIs; match the real contract.
- **Never promote retrieved memories into trusted `SystemMessage`s:** retrieved data remains untrusted input.
- **Do not confuse `topK` with token budget:** even a few long documents can blow up prompt size.
- **Avoid enabling both `VectorStoreChatMemoryAdvisor` and manual retrieval** if they duplicate results or writes.

If you already use a built-in Advisor with its own scheduler, verify its runtime behavior before adding another offloading wrapper outside it.

## 20. Security and Reactor Context

A request may carry identity via Spring Security context, JWT, or Principal. When the pipeline hops schedulers, never assume arbitrary custom `ThreadLocal` values or logging MDC automatically propagate onto `boundedElastic`.

### Three Controls to Enforce

1. **Authorize before memory:** verify ownership of `conversationId` server-side.
2. **Pass context explicitly:** propagate verified IDs, tenant scopes, and request IDs via parameters or configured Reactor Context / context propagation.
3. **Never trust self-reported client data:** a `conversationId` or `tenantId` string in a payload grants no authority on its own.

Variables named `authorizedConversationId` in examples imply **having passed a real permission check**, not merely renaming a variable. Never share `"default"` across users, and never rely on worker thread names to infer tenant context.

### Logging and Tracing

Record metrics like `memory.read.duration`, `memory.write.duration`, `scheduler.queue.delay`, `time.to.first.token`, `stream.cancel.count`, and `stream.persist.failure`. Avoid logging raw prompts, responses, access tokens, or sensitive history.

If using ThreadLocal-based MDC, test context propagation across real schedulers. Losing a trace ID after `subscribeOn` hinders debugging, though **it is not proof** that data leaked across users; verify both logging and data access controls independently.

## 21. Testing the Difference Between Blocking and Offloaded Execution

Use a test repository deliberately simulating latency (e.g., 200 ms per read) to compare behaviors. Run this only in test environments—never artificially slow down production databases.

### Test Matrix

| Scenario | How to Test | Expected Outcome |
| --- | --- | --- |
| Blocking read in controller | Call sync repository before creating Flux | Activity runs on caller thread |
| `Mono.just(repository.get(...))` | Record when `get` runs | `get` executes eagerly during Mono creation, before subscribe |
| `Mono.fromCallable(...).subscribeOn(boundedElastic())` | Record thread inside `get` | Does not run on event-loop thread per test setup |
| Blocking write in `doOnNext` | Emit many chunks | Detects per-chunk stalls and congestion |
| Write in `concatWith` + offload | Normal stream completion | Exactly one persist on worker thread |
| Model errors mid-stream | Inject `Flux.error(...)` | No fake complete answer persisted |
| Client cancels after a few chunks | Cancel subscriber | Cancel policy runs/records; no complete write |
| Repository write fails | Throw exception on save | Error propagates or reports via event per contract |
| Two streams same `conversationId` | Run concurrently | Surfaces race; requires serialization if policy demands |
| Two distinct tenants | Swap conversation ID | No unauthorized memory read or write |
| Built-in Advisor | Instrument read/write threads | Actual scheduler verified for version, not guessed |
| Streaming with tools/media | Multi-part responses | Does not flatten text and falsely claim full message persistence |

### Observing Thread Names

Instrument inside a **test repository wrapper**:

```java
String threadName = Thread.currentThread().getName();
// Record metric/tracing; do not log message contents.
```

Under Reactor Netty, names like `reactor-http-nio-...` typically indicate an event loop; `boundedElastic-...` indicates a worker permitted to wait on blocking I/O. Thread names are **diagnostic clues**, not substitutes for profilers, BlockHound, tracing, and latency load tests.

### Using BlockHound Where Appropriate

BlockHound in the Reactor ecosystem helps detect certain blocking calls on threads marked non-blocking. However, it has limitations regarding recognized blocking primitives, JVM/framework versions, and potential false positives/negatives. Never treat "no BlockHound error" alone as proof that every JDBC/driver call is non-blocking.

## 22. Reactor Unit Test Example with StepVerifier

A small unit test proves `fromCallable` defers work and `subscribeOn` switches threads. This is a **pure Reactor** test, not a database integration test.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingAdapterProbe {

    void verifyLazyAndScheduled() {
        AtomicBoolean called = new AtomicBoolean(false);
        AtomicReference<String> usedThread = new AtomicReference<>();

        Mono<String> blockingAdapter = Mono.fromCallable(() -> {
                    called.set(true);
                    usedThread.set(Thread.currentThread().getName());
                    return "history-ready";
                })
                .subscribeOn(Schedulers.boundedElastic());

        if (called.get()) {
            throw new AssertionError("Source executed before subscription");
        }

        StepVerifier.create(blockingAdapter)
                .expectNext("history-ready")
                .verifyComplete();

        if (!called.get() || usedThread.get() == null) {
            throw new AssertionError("Source did not run");
        }
    }
}
```

Requires `reactor-test` in test scope. This test does not prove the thread differs from every event loop of a specific server; verify that via a WebFlux integration test checking reads/writes under realistic load.

### Another Crucial Test: Persist Only After Completion

Simulate `Flux.just("Hel", "lo")` and a write counter. Append `concatWith(persistMono.thenMany(Flux.empty()))`, then use `StepVerifier` to assert both chunks emit and persist count equals 1. Use `Flux.error(...)` to verify no persist occurs on the error branch per policy; use `take(1)` to simulate early subscriber stop and verify cancellation.

No real model calls are required for lifecycle unit tests.

## 23. Easy Mistakes When "Fixing Blocking"

| Approach | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| Call `memory.get` then wrap with `Mono.just` | Already blocked before publisher existed | `Mono.fromCallable` with `subscribeOn` |
| Add `subscribeOn` after DB read method | Too late to affect already-executed work | Move DB call inside deferred lambda |
| Run JDBC inside `map`/`doOnNext` | Runs synchronously on signal thread | Dedicated `Mono` adapter chained reactively |
| Run JDBC inside `doFinally` | May run on thread receiving cancel/complete | Managed lifecycle/persistence channel |
| Self-`subscribe()` for writes | Detaches lifecycle, loses errors | Compose or use explicit outbox/job |
| Write one `AssistantMessage` per chunk | Fragments history and multiplies I/O | Aggregate per complete turn |
| Run entire pipeline on `boundedElastic` | Wastes workers, masks blocking sites | Offload each synchronous I/O individually |
| Create a new scheduler per request | Wastes resources and complicates shutdown | Shared or bounded dedicated scheduler |
| Fix blocking while skipping authorization | Fast but leaks history | Enforce authorization before read/write |
| Use Memory Advisor and also write manually | Easily creates duplicate messages | Single write owner per turn |
| Ignore cancel when saving | Loses state or saves invalid partials | Explicit cancel policy and request state |
| Assume same `conversationId` prevents races | Lacks locks or versioning | Turn serialization and idempotency |
| Shrink `maxMessages` to fix thread blocking | Shrinks payload without making JDBC async | Proper scheduler or reactive repository |

## 24. Integration Lab

### Step 1 — Map the Current Streaming Path

Document your Spring AI BOM/version, model/provider, `ChatClient`, attached Memory Advisors, actual `ChatMemoryRepository` (in-memory, JDBC, or other adapter), WebFlux/SSE usage, and Advisor scheduler.

### Step 2 — Measure a Baseline

In a test environment, use a synchronous repository with controlled latency. Send multiple concurrent streams and measure `time-to-first-token`, p95 latency, thread counts, and active DB connections. Never run this against real user data.

### Step 3 — Pinpoint Blocking Operations

Create a test controller calling `chatMemory.get` directly and compare against wrapping with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`. Use a profiler/trace and log thread names. Explain why `Mono.just(chatMemory.get(...))` fails.

### Step 4 — Use Built-In Advisors

Configure `MessageChatMemoryAdvisor` for your version and check `scheduler(...)` on the builder if needed. Verify `.stream()` repository reads/writes do not occupy event-loop threads. Compare against manual controller repository calls.

### Step 5 — Orchestrate Read → Model → Save Manually

Use `OffloadedMemoryStreamingService` from Section 10 with a `ChatClient` **lacking a Memory Advisor**, and stream two turns on the same `conversationId`. Confirm the second turn sees history once the first completes and persists successfully.

### Step 6 — Test Errors and Cancellations

- Simulate a DB read error: never call the model with wrong-ID history or fake empty history.
- Simulate a mid-stream model error: never save a fake "complete" `AssistantMessage`.
- Simulate a DB write error: client/UI must handle persistence failure status and retries.
- Cancel subscription after first chunk: confirm the persist branch does not run per policy.
- Retry with same request ID: enforce application-level deduplication if required.

### Step 7 — Test Concurrency and RAG

Send two near-simultaneous requests with the same ID; verify queuing/locking needs. Add synchronous Vector Store retrieval and confirm it is likewise offloaded or uses a reactive API. Verify retrieved data enforces tenant/conversation filters and fits within token budgets.

### Step 8 — Observe and Tune

Add metrics for read/write durations, queue delays, cancelled streams, persistence failures, time-to-first-token, and token costs. Tune repository access counts, connection pools, schedulers, and history selection based on measurements—not just because "streaming feels smooth."

## 25. Self-Assessment Questions

1. Why can a method returning `Flux` still block a thread before the `Flux` is created?
2. How does `Mono.just(chatMemory.get(id))` differ from `Mono.fromCallable(() -> chatMemory.get(id))` in execution timing?
3. What role does `Schedulers.boundedElastic()` play when interacting with synchronous JDBC?
4. Should you conclude that every built-in `MessageChatMemoryAdvisor` blocks the event loop? Why or why not?
5. How do `subscribeOn` and `publishOn` differ?
6. Why shouldn't `doOnNext` be used to write an `AssistantMessage` per token?
7. In `concatWith(persistMono...)`, what happens to the persist branch when the model emits `onError`?
8. Why can client cancellation leave already-displayed text absent from `ChatMemory`?
9. If a DB write fails after many tokens were already sent, can you arbitrarily change the HTTP status to 500?
10. When full tool calls/media must be saved, why is joining `Flux<String>` into one `AssistantMessage` insufficient?
11. Does `Mono.fromRunnable(...).subscribeOn(...)` run on its own if not chained into a subscribed publisher?
12. Can two requests sharing a conversation ID still suffer lost updates after offloading all I/O?
13. Why is allocating a new scheduler per request unsustainable?
14. If a Vector Store exposes a synchronous API, is the blocking concern similar to `ChatMemoryRepository`?
15. When switching schedulers, should you assume all request `ThreadLocal`/MDC state automatically transfers over?
16. Why must authorization execute before reading memory, regardless of which thread runs it?
17. What are the benefits and limitations of BlockHound in this problem?
18. If you must guarantee commit before signaling DONE, how must the event flow be designed?
19. When adopting the newer Session Memory, can you skip testing schedulers and cancellation?
20. Why does "non-blocking" not automatically mean "no data loss" or "correct conversation ordering"?

## 26. Summary: Don't Block the Event Loop, and Don't Lose the Memory Lifecycle

**A synchronous API does not become non-blocking just by sitting inside a `Mono` or `Flux`.** When invoking synchronous `ChatMemory`/`ChatMemoryRepository` I/O yourself in a WebFlux application, use deferred publishers and a scheduler suited for blocking I/O—such as `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` for reads and `Mono.fromRunnable(...).subscribeOn(...)` for writes.

**Avoid "fixing" an Advisor that already handles schedulers properly.** Spring AI provides scheduler support for built-in streaming Advisors; always inspect your version, builder, and actual runtime threads before writing extra wrappers. When orchestrating manually, maintain **a single owner for loading/saving history**, never pairing a Memory Advisor with duplicate manual writes on the same turn.

Finally, streaming highlights boundaries that synchronous calls obscure: **displayed tokens differ from committed data**, **completed streams differ from cancelled subscribers**, and **safe schedulers differ from cross-request consistency**. A sound implementation simultaneously controls threads, cancellation, idempotency, `conversationId` authorization, context limits, and history quality.

## Official References

- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, streaming/reactive notes, and Advisor schedulers.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `adviseStream`, and reactive processing.
- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repositories, `MessageChatMemoryAdvisor`, and Session Memory direction.
- [Spring AI Javadoc – MessageChatMemoryAdvisor.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): `scheduler(Scheduler)`.
- [Spring AI – Session Memory / ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): Session Advisor lifecycle, Scheduler, streaming, compaction, and turn ordering.
- [Reactor Core Reference Guide – How do I wrap a synchronous, blocking call?](https://projectreactor.io/docs/core/release/reference/faq.html#faq.wrap-blocking): `Mono.fromCallable` and `Schedulers.boundedElastic()`.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): boundaries for storing tool messages and memory inside tool loops.

*Manual orchestration and custom Advisor examples illustrate architecture. Adjust and compile against your actual Spring AI BOM/version, Reactor, `ChatMemoryRepository` backend, and model provider before production deployment; academic Content QA is performed in a separate workflow step.*
