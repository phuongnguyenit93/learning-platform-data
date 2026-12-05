# StreamAdvisor and StreamAdvisorChain for Streaming Calls

## 1. Objectives and Context

In Spring AI, `ChatClient` can return a single response with `.call()` or emit results incrementally with `.stream()`. With streaming, users see the first parts of an answer while the model is still generating the rest. Consequently, supporting steps such as loading conversation history, retrieving information from a Vector Store, validating data, measuring latency, and saving memory must participate in a **reactive stream** rather than assuming a complete response is available immediately.

Within the **SPRING_AI_MEMORY_ADVISORS** module, this lesson in the **Advisor Chain** chapter explains the roles of `StreamAdvisor` and `StreamAdvisorChain`. After this lesson, you will be able to:

- Distinguish `CallAdvisor`/`CallAdvisorChain` from `StreamAdvisor`/`StreamAdvisorChain`.
- Explain why `adviseStream(...)` returns `Flux<ChatClientResponse>` and `nextStream(...)` continues the advisor chain.
- Understand advisor ordering on the request and response paths, including handling individual data chunks and complete/error/cancel signals.
- Write a custom advisor that counts emitted chunks and measures stream duration, then register it on `ChatClient.Builder`.
- Combine streaming with `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, and `conversationId`.
- Avoid common mistakes involving blocking, data loss from stream cancellation, sensitive logging, tool calling, and concurrent updates.

**Version note:** `StreamAdvisor` and `StreamAdvisorChain` have been part of the stable Advisor API since Spring AI 1.0.0 and continue into Spring AI 2.x. Starting in **Spring AI 2.1.0**, `ChatMemory`/`ChatMemoryRepository` and `MessageChatMemoryAdvisor` are marked *deprecated* and scheduled for removal in 3.0.0; new projects should look into **Session Memory**. Moving memory to the new API **does not change the core streaming advisor chain concepts** presented in this lesson.

## 2. What Is Streaming in `ChatClient`?

A synchronous call returns data once the request completes:

```java
String answer = chatClient.prompt()
        .user("Explain StreamAdvisor in Spring AI.")
        .call()
        .content();
```

With streaming:

```java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
        .user("Explain StreamAdvisor in Spring AI.")
        .stream()
        .content();
```

`Flux<String>` represents a stream of content chunks emitted over time. It is **not** a finished `String`, nor is every element guaranteed to correspond to one word or one token. Providers may emit very short deltas, larger chunks, or multiple specialized events.

`ChatClient` exposes several output levels:

| Invocation | Return type | When to use |
| --- | --- | --- |
| `.call().content()` | `String` | Need the complete content for synchronous processing. |
| `.stream().content()` | `Flux<String>` | Need to stream text incrementally to a UI or SSE. |
| `.stream().chatResponse()` | `Flux<ChatResponse>` | Need model events with metadata; items may represent partial responses. |
| `.stream().chatClientResponse()` | `Flux<ChatClientResponse>` | Need both `ChatResponse` and the `ChatClient` advisor context. |

`StreamAdvisor` operates at the **`ChatClientResponse`** level, even when the end caller only invokes `.stream().content()`. The framework converts those responses into the shape matching the terminal `ChatClient` operation.

## 3. Four Key Interfaces in the Advisor API

The synchronous and streaming mechanisms use distinct interfaces:

```java
// Simplified standard signatures from the Spring AI Advisor API.

public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain);
}

public interface CallAdvisorChain extends AdvisorChain {
    ChatClientResponse nextCall(ChatClientRequest request);
    List<CallAdvisor> getCallAdvisors();
}

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain);
}

public interface StreamAdvisorChain extends AdvisorChain {
    Flux<ChatClientResponse> nextStream(ChatClientRequest request);
    List<StreamAdvisor> getStreamAdvisors();
}
```

These are **illustrative signatures**, not a standalone Java file to compile on its own: the actual interfaces include inheritance relationships and additional version-specific methods. `Advisor` requires `getName()` and `getOrder()`; `ChatClientRequest` holds the unsealed prompt and advisor context, while `ChatClientResponse` holds the response and shared context.

| Aspect | `CallAdvisor` | `StreamAdvisor` |
| --- | --- | --- |
| Primary method | `adviseCall(request, chain)` | `adviseStream(request, chain)` |
| Forward to next advisor | `chain.nextCall(request)` | `chain.nextStream(request)` |
| Return type | A single `ChatClientResponse` | `Flux<ChatClientResponse>` |
| Result handling | One response after completion | Multiple `onNext` events, then `onComplete` or `onError`; may be `cancel`ed. |
| Used for | `.call()` | `.stream()` |
| Common hazards | Blocking and slow response processing | Blocking the event loop, collecting the whole stream, ignoring cancellation, or mistaking a chunk for the final result. |

**An advisor that only implements `StreamAdvisor` will not automatically run on the `.call()` path.** If you want behavior like logging or policy checks on both paths, implement both `CallAdvisor` and `StreamAdvisor`, or use a framework abstraction that supports both modes.

## 4. How Does `StreamAdvisorChain` Orchestrate Calls?

Spring AI builds the advisor chain from the advisors registered on the builder and on the request. Each advisor has `getOrder()`: **smaller numbers execute first on the request path**. The framework automatically appends a final advisor to invoke `ChatModel`.

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as Advisor A (order 0)
    participant B as Advisor B (order 10)
    participant C as Advisor C (order 20)
    participant M as ChatModel
    U->>A: subscribe to Flux
    A->>B: nextStream(request)
    B->>C: nextStream(request)
    C->>M: send streaming prompt
    M-->>C: onNext(chunk 1)
    C-->>B: onNext(chunk 1)
    B-->>A: onNext(chunk 1)
    A-->>U: onNext(chunk 1)
    M-->>C: onNext(chunk 2 ...)
    C-->>B: forward chunk
    B-->>A: forward chunk
    A-->>U: forward chunk
    M-->>C: onComplete
    C-->>B: onComplete
    B-->>A: onComplete
    A-->>U: onComplete
```

Key takeaways from the diagram:

1. `getOrder()` determines the **logical order in the chain**. A prepares the request before B and C; on the response path, C's result operators run before B's and A's.
2. `nextStream(request)` returns the `Flux<ChatClientResponse>` of the remaining chain. An advisor can attach reactive operators like `map`, `doOnNext`, `doOnError`, and `doFinally`, then **return that Flux upstream**.
3. **Chain assembly** can happen before subscription, whereas stream/model execution typically begins upon **subscription**. Do not infer from creating a `Flux` expression alone that the model was already called; that depends on who subscribes and when.
4. `getStreamAdvisors()` inspects the list of advisors in the chain; you do not iterate through it yourself to invoke each advisor. The framework handles that.
5. If multiple advisors share the same `getOrder()`, their relative order **is not guaranteed**. Assign distinct values to steps where ordering changes the outcome.

Sometimes an advisor needs to block a request (e.g., invalid input validation). It can skip calling `nextStream` and decide what stream or error to return. This is deliberate; **forgetting to call `nextStream`** in a regular advisor means the model will never be called.

## 5. Writing a `StreamAdvisor`: Counting Chunks and Completion Time

The example below counts emitted `ChatClientResponse` items and measures the elapsed time from stream subscription until completion, error, or cancellation. It does not log message content or personal tokens. Counters are initialized per **subscription**.

Create `StreamMetricsAdvisor.java`:

```java
package com.example.springai.advisor;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class StreamMetricsAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(StreamMetricsAdvisor.class);

    @Override
    public String getName() {
        return "StreamMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        // Run before most standard advisors on the request path.
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        // Continue the chain only once for this advisor invocation.
        Flux<ChatClientResponse> downstream = chain.nextStream(request);

        return Flux.defer(() -> {
            long startedNanos = System.nanoTime();
            AtomicInteger chunkCount = new AtomicInteger();

            return downstream
                    .doOnNext(chunk -> chunkCount.incrementAndGet())
                    .doOnError(error ->
                            log.warn("Streaming failed: advisor={}, type={}",
                                    getName(), error.getClass().getSimpleName()))
                    .doFinally(signalType -> {
                        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedNanos);
                        log.info(
                                "advisor={}, signal={}, chunks={}, elapsedMs={}",
                                getName(), signalType,
                                chunkCount.get(), elapsedMs);
                    });
        });
    }
}
```

Line-by-line explanation:

- **`chain.nextStream(request)`:** passes the request to subsequent advisors and ultimately the model; do not call `chatModel.stream(...)` directly inside a custom advisor unless you are intentionally replacing the chain mechanism.
- **`Flux.defer(...)`:** creates fresh counters and timestamps per subscription, avoiding shared counters across subscribers. The downstream Flux is constructed during the advisor call, while measurement code inside `defer` runs upon subscription.
- **`doOnNext`:** records each element passing through the advisor without assuming each element is one token or a complete message.
- **`doOnError`:** observes errors without hiding them or converting them into a successful response.
- **`doFinally`:** runs when the stream emits `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` per Reactor signals. `elapsedMs` reflects duration observed at the subscriber layer, which may include consumer backpressure wait time, not strictly model inference time alone.

`Flux.defer` does not make a side-effecting stream automatically idempotent. If a caller subscribes multiple times to a cold source, the model request may execute multiple times, incurring extra cost or duplicate memory writes; manage subscriptions and retries at the API layer.

**Why avoid `collectList().block()` inside an advisor?** That forces waiting for the entire response, losing incremental delivery benefits and risking deadlocks or blocking WebFlux event-loop threads. When you need to observe an aggregated response, use the dedicated aggregator in Section 8.

## 6. Registering the Advisor on `ChatClient.Builder`

With a Spring Boot-configured `ChatClient.Builder`, you can register a default advisor for streaming calls.

```java
package com.example.springai.config;

import com.example.springai.advisor.StreamMetricsAdvisor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamingChatConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem(
                        "You are a Spring AI learning assistant. Explain concisely.")
                .defaultAdvisors(new StreamMetricsAdvisor())
                .build();
    }
}
```

A `ChatClient.Builder` bean is usually auto-configured when a `ChatModel` starter and corresponding provider are present. For example, to use OpenAI on a compatible Spring AI branch, you can declare `org.springframework.ai:spring-ai-starter-model-openai` and the `OPENAI_API_KEY` environment variable. When just studying the chain, you can use a mock `ChatModel` in tests without calling a real provider.

In a service, use:

```java
import reactor.core.publisher.Flux;

public Flux<String> explain(ChatClient chatClient, String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content();
}
```

For stream requests, the custom advisor will count `ChatClientResponse` items flowing through the chain. If you switch to `.call().content()`, the advisor above **will not run** because it only implements `StreamAdvisor`. This is a frequent source of confusion when testing an advisor via the synchronous API.

## 7. Combining Streaming with `MessageChatMemoryAdvisor`

In Spring AI branches still using `ChatMemory`, a multi-turn chat application needs memory and an advisor so each request retrieves history by `conversationId`. Example:

```java
package com.example.springai.config;

import com.example.springai.advisor.StreamMetricsAdvisor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryStreamingConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        new StreamMetricsAdvisor(),
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

**`StreamingChatConfiguration` and `MemoryStreamingConfiguration` are two alternative configurations.** In the lab, only use the second configuration when enabling memory; do not copy both at once to create two competing `ChatClient` beans.

`MessageChatMemoryAdvisor` is responsible for:

1. Fetching conversation history from `ChatMemory` using `ChatMemory.CONVERSATION_ID`.
2. Injecting relevant historical messages into the prompt before sending it to the model.
3. Updating memory via `ChatMemoryRepository` once the response has the required data.

With **streaming**, chunks flow gradually through the advisor chain, while persisting the full answer typically requires aggregating chunks or waiting for stream completion. Exact persistence behavior when a stream is **cancelled early**, when the model errors, or across multiple tool-calling rounds depends on the library version and advisor implementation. Never assume a cancelled stream was saved intact. Check `chatMemory.get(conversationId)` after testing cancellation.

### Streaming Does Not Make `conversationId` Optional

In modern Spring AI versions using `MessageChatMemoryAdvisor`, each request still needs:

```java
import org.springframework.ai.chat.memory.ChatMemory;

Flux<String> response = chatClient.prompt()
        .user("Remember that I am learning Spring AI.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

`conversationId` must belong to the authenticated user/tenant. Do not use a single shared constant for all users, and do not treat a client-supplied ID as proof of conversation ownership.

## 8. When You Need the Full Response: `ChatClientMessageAggregator`

An advisor may need to inspect metadata on the completed response, diagnose finish reasons, or record statistics after the model finishes. Processing only individual chunks may yield incomplete or fragmented data. Spring AI provides `ChatClientMessageAggregator` in `org.springframework.ai.chat.client` to produce an **aggregated copy for observation** while still forwarding the original chunks to subscribers.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class AggregateObservingAdvisor implements StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(AggregateObservingAdvisor.class);

    @Override
    public String getName() {
        return "AggregateObservingAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        Flux<ChatClientResponse> chunks = chain.nextStream(request);

        return new ChatClientMessageAggregator()
                .aggregateChatClientResponse(chunks, aggregated -> {
                    // Observation-only callback; do not mutate the answer from here.
                    log.info("Aggregated streaming response.");
                });
    }
}
```

Why is this better than `collectList()`? The aggregator **passes through the original elements** while building an aggregated response for the callback; the UI still receives incremental results. If you actually need to modify the response stream, use proper operators on `Flux<ChatClientResponse>`, not by mutating objects inside a read-only callback.

**Limitations:** The aggregator merges chunks of a single response stream; it does not turn every multi-round model/tool stream into an exact business transcript. When a stream errors or is cancelled, do not assume the callback ran with a complete response. Avoid logging customer data or full response contents. To persist complete tool chains, use an appropriate tool-loop/session memory strategy and verify it explicitly.

## 9. HTTP Streaming Communication: An SSE Example

With Spring WebFlux, a controller can return `Flux<String>` and declare `text/event-stream` so clients receive data over time.

```java
package com.example.springai.web;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/chat")
public class StreamingController {

    private final ChatClient chatClient;

    public StreamingController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public record StreamRequest(String conversationId, String message) {}

    @PostMapping(
            value = "/stream",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestBody StreamRequest input) {
        if (input == null
                || input.conversationId() == null
                || input.conversationId().isBlank()
                || input.message() == null
                || input.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId and message must not be blank");
        }

        // In a real system: authenticate and verify ID ownership here.
        return chatClient.prompt()
                .user(input.message())
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        input.conversationId()))
                .stream()
                .content();
    }
}
```

Test with `curl`:

```bash
curl -N -X POST "http://localhost:8080/api/chat/stream" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{"conversationId":"demo-stream-01","message":"Summarize Java Streams."}'
```

`-N` tells curl to disable client-side buffering so incoming chunks are immediately visible. Prefer **POST** for payloads containing questions to avoid putting prompts into URLs and access logs; browser `EventSource` only supports GET, so POST clients can use `fetch` with a streaming reader or an appropriate SSE library.

Not every proxy or gateway forwards each event immediately. If streaming works locally but production receives the entire result at the end, check buffering, HTTP timeouts, compression, keep-alive, provider streaming support, and reverse proxy settings.

## 10. Reactor: Backpressure, Errors, Cancellation, and Threads

A `Flux` has a different lifecycle from a call returning `String`:

```mermaid
flowchart TD
    A["subscribe"] --> B["onSubscribe / request(n)"]
    B --> C["onNext: receive chunks"]
    C --> D{"Which signal occurs?"}
    D -->|More data| C
    D -->|Completed| E["onComplete"]
    D -->|Error| F["onError"]
    D -->|Client disconnects| G["cancel"]
```

Important principles:

- **Backpressure:** Reactor lets subscribers signal demand via `request(n)`. However, not every AI provider or HTTP transport halts token generation strictly at `n`; you still need timeouts, bounded buffers, and load limits.
- **Do not block the event loop:** Never call `.block()`, `.blockLast()`, or synchronous JDBC I/O directly inside an operator running on a Netty event loop. If you must call a blocking repository or vector store before the model call, offload it to an appropriate scheduler (e.g., `Schedulers.boundedElastic()`) or use a supported reactive adapter.
- **Do not accidentally collect the stream:** `.collectList()`, `.reduce()`, or `.collect(Collectors.joining())` only emit after receiving everything; using them on an SSE path removes the streaming experience for users.
- **Preserve ordering:** `map` processes items in arrival order. Using `flatMap` for async work can reorder chunks; when order must be preserved, consider `concatMap` or `flatMapSequential`.
- **Errors:** Use `onErrorResume` only for intentional fallbacks. Never turn provider errors into an empty stream that reports success, or clients and memory persistence may assume the turn completed cleanly.
- **Cancellation:** When a client disconnects or navigates away, the subscription may cancel. `doFinally` observes `CANCEL`, but does not guarantee the provider stops processing or billing immediately, nor does it guarantee the full answer was saved to memory.
- **Retries:** Resubscribing to a stream can invoke the model again. Unconditional retries easily inflate cost, produce two different answers, or write duplicate memory; retry only under an explicit policy with idempotency and proper request state tracking.

### When Should Blocking Work Be Offloaded to Another Scheduler?

Suppose a custom advisor must query a synchronous database or perform a blocking Vector Store lookup **before** calling `nextStream`. In that case, offload the blocking work to a suitable thread, for example:

```java
// Conceptual example: loadContextBlocking must be implemented by you
// and return a ChatClientRequest enriched with context.
return Mono.fromCallable(() -> loadContextBlocking(request))
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(enrichedRequest -> chain.nextStream(enrichedRequest));
```

This snippet illustrates operator composition, **not a built-in `loadContextBlocking` method in Spring AI**. Adding threads does not solve everything: you still must bound concurrent queries, timeouts, total tokens, and repository update ordering. A reactive API does not automatically turn blocking dependencies into non-blocking ones.

## 11. Advisor Ordering with Memory, RAG, and Tool Calling

In practice, a chain may include multiple components:

```text
Request
  -> Telemetry / Authentication / Policy advisor
  -> Memory advisor (load history by conversationId)
  -> RAG / QuestionAnswerAdvisor (load relevant chunks)
  -> ToolCallingAdvisor (if the model requests tools)
  -> ChatModel streaming

Response chunks
  <- Telemetry
  <- Memory
  <- RAG
  <- Tool loop
  <- ChatModel
```

This is a conceptual diagram. **Actual order is determined by each advisor's `getOrder()`**, not the text lines above. For example, in Spring AI 2.0, `MessageChatMemoryAdvisor` defaults to `Ordered.HIGHEST_PRECEDENCE + 200`, while `ToolCallingAdvisor` is `+ 300`. Thus memory sits **outside** the tool loop and usually records only the user question and the final assistant answer. Placing the memory advisor inside the tool loop lets it observe intermediate messages, but requires backend support and version-accurate configuration.

With streaming, tool calling can produce multiple model call rounds and varied event types. Do not assume every emitted `ChatClientResponse` is user-visible text. When you need to store full tool transcripts, test tool-call IDs, arguments, and tool results rather than inspecting only `.stream().content()`.

**Data saved to memory does not always match what the UI received:** the user may cancel mid-stream, a tool may fail, or a response may be filtered. The application should clearly define when a turn counts as complete, who can retry, and which states are allowed into subsequent turn context.

For projects on Spring AI **2.1.0+**, `SessionAdvisors` uses Session Memory, keeping an event log and building context from a session view. When migrating, the principles around ordering, streaming, cancellation, and response observation still apply; the `MessageChatMemoryAdvisor` example in Section 7 is updated per the migration guide.

## 12. Security, Cost, and Consistency in Streaming Advisors

| Issue | Risk | Recommended design |
| --- | --- | --- |
| Logging private data | `doOnNext` logs entire responses or user prompts | Log aggregate metrics; redact/mask sensitive content if logging is strictly required. |
| Cross-talk conversations | Two users share the same `conversationId` | Bind IDs to user/tenant and enforce server-side authorization on every request. |
| Concurrent memory updates | Two streams with the same ID finish out of order | Serialize turns per conversation or use versioning/transactions. |
| Token limits | Stream output looks short, but prompt has long history and RAG | Measure provider tokens; cap history, RAG, tool outputs, and reserve output tokens. |
| Disconnections | Client cancels while background work continues consuming resources | Set timeouts, track cancel metrics, define clear turn completion/save policies. |
| Retry costs | Multiple subscriptions or retries repeatedly call the model | Manage single-request lifecycle, cap retries, and enforce idempotency. |
| Blocking | Synchronous DB/vector store calls on the event loop | Offload blocking work to an appropriate scheduler or use non-blocking APIs. |
| History prompt injection | Old user text or RAG documents contain fake commands | Preserve message role boundaries; never elevate retrieved data into system instructions. |

When measuring streaming quality, track **time-to-first-chunk**, completion time, chunk count, error rate, cancel rate, model/provider, total tokens, and memory write success rate. Time-to-first-chunk and total completion time are two distinct metrics. With modern `ChatClient`, Micrometer Observability can also supply metrics/traces; consider using that stack before manually logging raw request payloads.

## 13. Verification Labs and Exercises

### Exercise 1 — Inspect the Chain and Chunk Count

Register `StreamMetricsAdvisor` with `ChatClient`. Send a request asking for a long explanation via `.stream().content()`. Observe chunks emitted before the stream completes. Compare the chunk count in logs with the number of text strings delivered to the UI; they may differ due to conversion or filtering layers, so interpret each metric within its own collection scope.

### Exercise 2 — Change Advisor Order

Write another `StreamAdvisor` with `getOrder() == 10` that logs when starting request processing and when receiving `doOnNext`. Register both advisors; explain why the advisor with the smaller order forms the outer layer on the request path and receives results after the inner layer on the response path. Try giving both advisors the same order and explain why you must never rely on accidental ordering.

### Exercise 3 — Streaming with Memory

Using `MemoryStreamingConfiguration`, store `"My name is Minh and I am learning Spring AI"`, then ask `"What is my name?"` with the **same** `conversationId`. Read `ChatMemory.get(id)` after the stream completes to verify history was saved. Try a different ID and verify data does not leak. Abort the client mid-stream to observe the `CANCEL` signal and inspect what ends up in memory afterward.

### Exercise 4 — Errors and Cancellation

Simulate a timeout or provider error and inspect `onError`, `doFinally`, and the HTTP error. Ensure the system never reports a turn as completed when it was actually cancelled; do not save an empty answer as a valid result unless business policy explicitly permits it.

### Exercise 5 — RAG, Tokens, and Latency

Add retrieval of 1 document chunk and then 10 document chunks before the model emits output. Compare time-to-first-chunk, input tokens, and completion time. Explain why `maxMessages` only caps the number of messages in memory, not tokens from the system prompt, RAG documents, or tool results.

### Production Readiness Checklist

- Advisors have clear `getName()` values and intentional `getOrder()` values; never rely on registration order when orders tie.
- Custom `StreamAdvisor` forwards requests via `nextStream` exactly once in normal flows and returns the `Flux` to the caller.
- No `block()` or full-stream collection on the path returning early chunks to the UI.
- `ON_COMPLETE`, `ON_ERROR`, and `CANCEL` are tracked separately; memory persistence behavior for each case is verified.
- Access to `conversationId` is enforced server-side, and sensitive content is kept out of logs.
- Retries, tool loops, and concurrent requests have explicit rules so they neither inflate costs nor corrupt history.
- When using a real provider, verify time-to-first-chunk, proxy timeouts, and prompt/token capacity.

## 14. Conclusion and References

`StreamAdvisor` lets applications add behavior to `ChatClient`'s streaming path while still delivering incremental responses to users over time. `StreamAdvisorChain` connects advisors in `getOrder()` sequence; custom advisors usually only need to transform or observe the `Flux` returned by `chain.nextStream(request)`. When combining memory, RAG, and tools, pay special attention to processing order, cancellation, the difference between chunks and complete responses, and the consistency of persisted data.

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, `StreamAdvisorChain`, `adviseStream`, `nextStream`, order, and `ChatClientMessageAggregator`.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.call()`, `.stream()`, `content()`, `chatResponse()`, and `chatClientResponse()`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID, repository, and moving to Session Memory.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool calling loop and memory advisor placement.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes and `ChatClientMessageAggregator` relocation.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): subscription, `Flux`, backpressure, error/cancel signals, and schedulers.
