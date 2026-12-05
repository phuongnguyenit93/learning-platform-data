# Handling Mid-Stream Errors, Unsubscriptions, and Disconnects

## 1. Goal and Context

A Spring AI learning assistant uses `ChatClient` to stream partial responses to the browser. The user sees:

~~~text
[00:00] "To configure ChatMemory,"
[00:01] " first create..."
[00:02] Network connection lost.
~~~

The browser displayed two segments, yet the model never finished generating the answer. In this scenario, the application must properly handle **three distinct concerns**:

1. **Data stream:** what did HTTP/SSE send; can the client still receive anything?
2. **Reactive stream:** did the `Flux` end in completion, failure, or subscription cancellation (`cancel`)?
3. **Conversation memory:** what did `ChatMemory`, `ChatMemoryRepository`, or the Vector Store record; is it safe to continue on the next turn?

Never equate "emitted a few tokens," "finished sending the answer," "saved to memory," and "client received everything." They are separate milestones.

This lesson belongs to the **Streaming** chapter of the **SPRING_AI_MEMORY_ADVISORS** module: using `ChatMemory`, `ChatMemoryRepository`, and Advisors with `ChatClient` to manage context while balancing cost, privacy, window limits, semantic memory, and consistency.

After this lesson, you will be able to:

- Distinguish `onComplete`, `onError`, and `cancel` signals in Reactor.
- Return `Flux<String>` from `ChatClient.stream().content()` over HTTP streaming or SSE.
- Observe errors, unsubscriptions, and disconnects using `doOnError`, `doOnCancel`, and `doFinally`.
- Define policies for **incomplete** assistant messages to avoid mistakenly storing them as finished answers.
- Handle errors occurring **before** vs. **after** the HTTP response has begun streaming.
- Design retries, reconnects, idempotency, and per-`conversationId` synchronization without creating duplicate turns.
- Test using simulated `Flux` sources without calling an actual LLM or waiting for real network drops.

> **Version scope:** Main examples use `ChatClient`, `MessageChatMemoryAdvisor`, and `MessageWindowChatMemory` in Spring AI 1.x/2.1.x; in Spring AI **2.1.0**, the legacy Chat Memory API group is marked *deprecated*, moving toward **Session Memory**. Reactor/SSE rules and access controls still apply across both architectures. **Never assume error/cancel persistence behavior is identical across every version or Advisor.**

## 2. What States Can a Single Stream Enter?

In Reactor, a stream is not a method returning one finished string. `Flux<T>` emits a sequence of signals over time:

~~~mermaid
stateDiagram-v2
    [*] --> Prepared: Create publisher
    Prepared --> Subscribed: subscribe
    Subscribed --> Streaming: onNext
    Subscribed --> Completed: onComplete
    Subscribed --> Failed: onError
    Subscribed --> Cancelled: cancel
    Streaming --> Streaming: onNext
    Streaming --> Completed: onComplete
    Streaming --> Failed: onError
    Streaming --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

`onNext` may fire many times; after `onComplete` or `onError`, the stream emits no further elements. **Unsubscribing (`cancel`) is a signal from the Subscriber to the source, not a regular `onError`.**

| Outcome | Reactor Signal | Meaning to the User | Required Action |
|---|---|---|---|
| **Completed** | `onComplete` | Source ended normally | Confirm persistence policy, signal completion, release resources |
| **Error** | `onError(Throwable)` | Source failed to finish generating | Record failure state; do not treat partial output as a complete answer |
| **Client cancel** | `cancel`, observable via `doOnCancel`/`doFinally` | User clicked stop, navigated away, or downstream stopped consuming | Halt unnecessary work if supported; update cancel status |
| **Disconnect** | May be translated by HTTP framework into `cancel` or I/O error | Client can no longer receive the stream | Observe actual signals; never claim every disconnect surfaces as one identical type |

Important: `Flux` is **lazily executed** in standard Reactor usage. Constructing a `Flux` object does not guarantee the model was invoked; work starts on **subscription**. **Re-subscribing** can trigger a fresh model call and affect memory again.

### 2.1. Differences Between Cancel, Error, and Timeout

- User clicks "Stop": downstream typically sends `cancel`.
- Provider/model errors after two chunks: source emits `onError`.
- Applying `timeout(Duration)` in the pipeline: downstream of timeout typically observes `TimeoutException`; upstream may receive **cancel**. Thus two observation points in the same pipeline can record different signals.
- Calling `take(3)` to take three chunks: downstream may **complete normally** after the third chunk while upstream gets **cancelled**. Therefore, **`doOnComplete` on a stream truncated by `take` does not prove the model completed**.

## 3. ChatClient Streaming and Its Relationship with Memory Advisors

Spring AI provides two distinct invocation paths:

~~~java
// Single complete result (non-streaming).
String answer = chatClient.prompt()
    .user("Explain ChatMemory")
    .call()
    .content();

// Incremental text segments (streaming).
Flux<String> chunks = chatClient.prompt()
    .user("Explain ChatMemory")
    .stream()
    .content();
~~~

With streaming:

- `stream().content()` returns `Flux<String>`, suitable for incremental client delivery.
- `stream().chatResponse()` returns `Flux<ChatResponse>` when model metadata is needed.
- `stream().chatClientResponse()` returns `Flux<ChatClientResponse>` when Advisor context is also needed.
- Chunks **are not necessarily complete words**, complete sentences, or already persisted messages.
- Actual execution begins when the stream is subscribed to, e.g., when WebFlux writes the HTTP response.

### 3.1. Configuring MessageChatMemoryAdvisor

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryStreamConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

`repository` is a configured bean from Spring AI/Spring Boot, such as in-memory for demos or JDBC for durable storage. Register the Advisor on `ChatClient` **once**—never instantiate a fresh in-memory store per HTTP request.

### 3.2. Streaming by Conversation ID

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

String conversationId = "student-17:lesson-005";

Flux<String> chunks = chatClient.prompt()
    .user("Explain MessageWindowChatMemory")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId
    ))
    .stream()
    .content();
~~~

`ChatMemory.CONVERSATION_ID` belongs in the **Advisor context**, not as a variable inside the user prompt. Subsequent requests must pass the same ID to retrieve the same conversation. In Spring AI 2.1.x, `MemoryAdvisor.CONVERSATION_ID` (same key value) may be used; passing an ID into builders as in old examples is no longer the current pattern.

**The ID specifies where data lives; it is not an access permission.** Verify the user/tenant has permission to continue that conversation before letting a subscription enter the Advisor chain.

## 4. How Mid-Stream Errors Alter ChatMemory Data

In a normal response flow, the Memory Advisor reads history and updates user/assistant messages. However, **an abnormally terminated stream can execute different code paths than a complete `call()`**.

For `BaseAdvisor` in Spring AI 2.1.x, the docs state:

- `before(...)` runs before calling the next link in the Advisor chain.
- In streaming, `after(...)` runs on the chunk carrying a **finish reason**, typically the last chunk.
- Other chunks pass through the chain without calling `after(...)`.

Hence, if no finishing chunk arrives due to error/cancel, **do not assume** the final assistant write ran as in a successful call. On the other hand, writing the **user message** or intermediate data may already have happened before failure; likewise, **do not assume** the whole invocation automatically rolls back.

| Scenario | Possible Memory State | How to Verify |
|---|---|---|
| Successful stream | Normally has user and final assistant | Read `chatMemory.get(id)` or repository |
| Error before first chunk | No output yet, though pre-model logic may have run | Inspect data post-error and your Advisor version's code |
| Error after several chunks | User may be saved without complete assistant; details depend on implementation | Read back memory, check finish reason and logs |
| Cancel right after subscribe | Model may not be called, or pre-model write already occurred | Check `onSubscribe`/`cancel` timing and memory |
| Cancel after provider finished before client received tail | Provider, Advisor, and HTTP may have different completion states | Reconcile via event/turn IDs and dedicated state |

**Design rule:** maintain a **separate** business status for each generation turn rather than inferring from an `AssistantMessage`'s existence that the user read all of it.

### 4.1. Do Not Save Every Chunk as a Complete AssistantMessage

A dangerous pattern:

~~~java
// AVOID: each chunk is treated as an independent assistant reply.
return chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doOnNext(chunk ->
        chatMemory.add(id, List.of(new AssistantMessage(chunk)))
    );
~~~

This creates many tiny messages, distorts turn boundaries, pushes `MessageWindowChatMemory` toward premature eviction, and turns incomplete text into valid history. It also **double-writes** alongside a Memory Advisor that already saves replies via its own mechanism.

Choose **one owner responsible for writing history**. When using a built-in Memory Advisor, do not write the assistant reply to the same repository again "just to be safe."

## 5. Defining a Policy for Incomplete Responses

Before writing error-handling code, the application must define what serves as its source of truth.

A controlled approach: store **each generation turn's state** in a dedicated business store, independent of how `ChatMemory` holds context.

~~~text
generation_attempt
  attempt_id        UUID / idempotency key
  conversation_id   String
  owner_user_id     String
  status            CREATED | STREAMING | COMPLETED
                    | FAILED | CANCELLED
  started_at        Timestamp
  finished_at       Timestamp nullable
  error_code        String nullable
  partial_text      Text nullable (if policy permits)
  final_text        Text nullable
  model_request_id  String nullable
  version           Number
~~~

Meaning of each status:

- `CREATED`: server accepted the generation attempt, no tokens emitted yet.
- `STREAMING`: source began emitting chunks.
- `COMPLETED`: application has verified stream completion per its definition and executed its commit policy—not merely seeing the UI still open.
- `FAILED`: model, network, or processing failure prevented a complete answer.
- `CANCELLED`: user or downstream requested stopping before completion.

This table is an **application-designed data model**, not a built-in Spring AI schema.

### Three Common Assistant Persistence Policies

| Policy | On Stream Error/Cancel | Pros | Cons |
|---|---|---|---|
| **Commit only complete replies** | Never promote partial reply to normal `AssistantMessage` | Model memory never treats unfinished answers as conclusions | Needs separate store if UI wants to display already-received text |
| **Save partial with status flag** | Save draft with `FAILED/CANCELLED`; excluded from prompt by default | Enables UI recovery and aids debugging | Must strictly filter partials and enforce retention |
| **Stream event sourcing** | Persist events/chunks with IDs and turn state | Fine-grained auditing and state reconstruction | More complex; requires ordering/idempotency and storage bounds |

This lesson **recommends for demos**: the UI may retain drafts in a separate store, while LLM memory only consumes properly validated messages. If full tool events and turn states must be retained, consider Session Memory or an event-log architecture.

### Business State Differs from Reactor Signals

`SignalType.ON_COMPLETE` on a `Flux` only proves **that publisher** completed. If you attach `take(n)`, `onErrorResume`, `switchIfEmpty`, or concatenate publishers, an **outer** completion does not prove the model source emitted its final chunk.

Define "completed" from **source signals and business invariants**: valid finishing reply, successful data persistence, and zero unhandled errors. Across multiple stores, state updates must be idempotent.

## 6. Reactor: doOnError, doOnCancel, and doFinally

Core operators:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = source
    .doOnNext(chunk -> metricsCountChunk())          // observe onNext
    .doOnError(error -> metricsCountError())         // observe onError
    .doOnCancel(() -> metricsCountCancel())           // observe cancel
    .doFinally(signal -> metricsCountTerminal(signal)); // complete/error/cancel
~~~

`metricsCountChunk`, `metricsCountError`, `metricsCountCancel`, and `metricsCountTerminal` are **illustrative application-defined helpers**, not Spring AI APIs. They must not block the emission thread when running inside callbacks.

Comparison table:

| Reactor Operator | When Invoked | Replaces Persistence Policy? |
|---|---|---|
| `doOnNext` | When a chunk arrives | No; cannot know if answer is complete |
| `doOnComplete` | Publisher ends normally | Does not prove model/source completed if pipeline altered termination |
| `doOnError` | Publisher emits error | Useful for logs/counters and controlled error state transitions |
| `doOnCancel` | Subscription is cancelled | Useful for observing cancel requests |
| `doFinally` | After complete, error, **or** cancel | Useful for cleanup/counters across all three outcomes |
| `onErrorResume` | Substitutes fallback publisher on error | Caution: downstream may observe normal completion |
| `timeout` | Caps wait duration | Can emit timeout error and cancel upstream |

**`doFinally` is not a transaction manager.** Callbacks may run after signals have already propagated downstream; never execute long blocking DB writes inside it or treat it as a commit guarantee.

### 6.1. Separating Model-Stream and HTTP-Stream Observation

~~~java
Flux<String> modelChunks = chatClient.prompt()
    .user("Explain Reactor")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doFinally(signal -> log.info("model flux end={}", signal));

Flux<String> delivered = modelChunks
    .doFinally(signal -> log.info("http-facing flux end={}", signal));
~~~

Here `log` is the application's SLF4J logger. The two observation points sit at distinct **positions**, so inserting operators like `take`, `timeout`, or `onErrorResume` between them can record different signals.

Never log raw tokens, prompts, conversation IDs, or exception messages carrying sensitive data. Log minimally: signal type, internal error code, duration, chunk count, and sanitized attempt ID.

## 7. Streaming via Spring WebFlux and SSE

The HTTP endpoint below lets client applications receive text segments formatted as **Server-Sent Events (SSE)**. It uses `POST` to avoid placing chat text in URLs, unlike browser `EventSource` which defaults to GET; with POST, clients can use `fetch`/WebClient or libraries supporting SSE over POST.

### 7.1. Dependencies Setup

For a Spring Boot application with compatible Maven dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
~~~

Alongside reactive web, you also need a Spring AI starter for a **streaming-capable `ChatModel`** and configured `ChatMemory`/Advisor dependencies. For durable repositories, configure JDBC/MongoDB/Redis explicitly rather than assuming WebFlux supplies storage.

### 7.2. Controller Observing All Three Termination Types

`ConversationPermission` and `StreamInput` below are **application types**, not Spring AI classes:

~~~java
public record StreamInput(String message) {}

public interface ConversationPermission {
    // Throws if Jwt lacks WRITE permission for conversationId.
    void requireWrite(Jwt jwt, String conversationId);
}
~~~

In a real project, place these public types in matching files and implement `ConversationPermission` using tenant ownership/permission data.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@RestController
@RequestMapping("/api/conversations")
public class StreamController {

    private static final Logger log =
        LoggerFactory.getLogger(StreamController.class);

    private final ChatClient chatClient;
    private final ConversationPermission permission;

    public StreamController(ChatClient chatClient,
                            ConversationPermission permission) {
        this.chatClient = chatClient;
        this.permission = permission;
    }

    @PostMapping(path = "/{id}/stream",
                 produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<String>> stream(
            @PathVariable String id,
            @RequestBody StreamInput input,
            @AuthenticationPrincipal Jwt jwt) {

        // Check authorization before subscribing to Advisor/model chain.
        // If permission store uses blocking JDBC, offload check
        // to boundedElastic instead of blocking Netty event-loop.
        return Mono.fromRunnable(() -> permission.requireWrite(jwt, id))
            .subscribeOn(Schedulers.boundedElastic())
            .thenMany(Flux.defer(() ->
                chatClient.prompt()
                    .user(input.message())
                    .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                    .stream()
                    .content()
                    .doFinally(signal ->
                        log.info("upstream stream end={}", signal))
            ))
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("delta")
                .data(chunk)
                .build())
            .doOnError(error ->
                log.warn("stream failed, errorType={}",
                    error.getClass().getSimpleName()))
            .doFinally(signal ->
                log.info("response stream end={}", signal));
    }
}
~~~

**Illustrative limitation:** this controller shows how to connect a reactive stream with authorization checks; it is **not** a complete transaction/idempotency system. When permissions can change mid-turn or requests race with DELETE, add explicit state/locking controls.

Notes:

- `Mono.fromRunnable(...).subscribeOn(...)` offloads synchronous permission checks onto a scheduler; if reactive repositories exist, prefer reactive APIs over blocking JDBC.
- `Flux.defer(...)` builds a fresh stream per subscription, avoiding accidental shared state.
- `doFinally(...)` observes both completion and cancel; keep callbacks **lightweight** with no blocking DB writes.
- The controller **never calls `subscribe()` or `block()`**; Spring WebFlux manages the HTTP response subscription.
- With Spring Security, `@AuthenticationPrincipal Jwt` is only trustworthy when token validation (signature/issuer/audience as required) is properly configured. Never let clients submit a raw `userId` to spoof identity.

### 7.3. Client Consumption

A client can interact via the protocol:

~~~text
POST /api/conversations/{id}/stream
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: text/event-stream

{"message":"Create a Java example using ChatMemory"}

--- SSE stream ---
event: delta
data: To get started,

event: delta
data:  you need to create a ChatMemory...
~~~

In production, emit a **`done`** event only after completion policies have been verified. In the minimal controller above, `onComplete` closes the WebFlux SSE stream without a custom `done` event or commit confirmation.

## 8. Errors Before vs. After the HTTP Response Begins

HTTP has a crucial constraint: **once response headers have been sent, the server cannot simply switch the status code from `200` to `500` as it could before sending any bytes**.

| Error Timing | What HTTP/SSE Can Do | What the Client Must Understand |
|---|---|---|
| Before headers/first chunk sent | Can usually return HTTP 4xx/5xx via exception handler | Request never started successfully |
| After some `delta` events sent | Stream ends with error/connection drop; sent HTTP status usually stays unchanged | Output so far is only an incomplete draft |
| After source completes but app commit fails | Must use business state or controlled error event | Never infer persistence from observed token count |
| After client already disconnected | Cannot send `error`/`done` event to departed client | Persist state server-side for reconnect status queries |

### 8.1. Emitting an SSE Error Event

If your application's SSE protocol defines one, you can translate errors into controlled events:

~~~java
Flux<ServerSentEvent<String>> events = modelChunks
    .map(chunk -> ServerSentEvent.<String>builder()
        .event("delta")
        .data(chunk)
        .build())
    .doOnError(error -> recordFailureForAttempt(error))
    .onErrorResume(error -> Flux.just(
        ServerSentEvent.<String>builder()
            .event("error")
            .data("GENERATION_FAILED")
            .build()
    ));
~~~

`recordFailureForAttempt` is an application-defined business method; **never emit raw exception messages or stack traces over SSE**. Error-coded events inform the client that prior chunks **do not form a complete result**.

**Warning:** `onErrorResume` converts the stream into a publisher that can emit `onComplete` normally. Therefore, never put `COMPLETED` status logic solely in `doOnComplete` **after** the fallback branch. Record `FAILED` before error substitution and enforce rules preventing fallback `onComplete` from overwriting it.

A stream that was **already cancelled** does not necessarily trigger `onErrorResume`, and a disconnected client cannot receive the error event.

## 9. Unsubscribing When the User Clicks Stop

When the UI offers "Stop generating," the client cancels the HTTP connection or corresponding subscription. In Reactor, unsubscribing signals that downstream **no longer requests further items**.

### 9.1. Do Not Mistake Cancel for Rollback

`cancel` is not a transaction rollback. Certain work may already have occurred:

- Model/provider request was sent and likely consumed tokens.
- Tools already executed, emails sent, or external data mutated.
- Memory Advisor already persisted the user message or partial state.
- Several chunks already reached the client and rendered.
- Another repository or queue recorded logs/metadata.

Hence, stopping UI display does not mean the provider stops immediately, stops billing, or undoes tool side effects.

### 9.2. Observing Cancel at the Source

~~~java
Flux<String> source = chatClient.prompt()
    .user("Explain Reactive Streams")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doOnCancel(() -> log.info("upstream cancelled"))
    .doFinally(signal ->
        log.info("upstream terminal={}", signal));
~~~

When the client cancels, the goal is propagating `cancel` up to cancellable sources. Yet **there is no guarantee every provider aborts remote work instantaneously**; observe and measure actual connection-release latency.

### 9.3. Never Call subscribe() Twice

~~~java
// WRONG: background subscription and HTTP subscription can trigger two model calls.
Flux<String> flux = chatClient.prompt()
    .user(question)
    .stream()
    .content();

flux.subscribe(token -> writeToAuditLog(token));
return flux;
~~~

Both manually calling `subscribe()` and returning `Flux` to WebFlux can create **two independent subscriptions**: double cost, double memory writes, divergent outputs, and tangled cancellation.

For auditing or metrics, add operators onto **the same pipeline**, or emit events into a system with explicit idempotency. Avoid slapping `cache()` on as a quick fix, since it retains sensitive tokens in RAM and alters cancel and memory behavior.

## 10. SSE Disconnects, Reconnects, and Resume Limits

In HTTP streaming, the browser may lose Wi-Fi, close a tab, refresh, or hit a proxy disconnect. The server may see cancellation, an I/O error, or only notice belatedly when writing the next chunk.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant W as WebFlux SSE
    participant A as ChatClient + Advisor
    participant L as LLM Provider
    U->>W: POST /stream (conversationId, message)
    W->>A: Subscribe Flux
    A->>L: Streaming model request
    L-->>A: Chunk 1
    A-->>W: Delta 1
    W-->>U: Delta 1
    L-->>A: Chunk 2
    A-->>W: Delta 2
    W-->>U: Delta 2
    U-xW: Network drop / connection closed
    W--xA: cancel or I/O error (timing-dependent)
    Note over A,L: Provider may not cancel instantly; verify empirically
    U->>W: New connection + attemptId
    W-->>U: Return attempt status; do not re-run unconditionally
~~~

### 10.1. Reconnecting Does Not Automatically Resume From the Last Token

`ChatClient.stream().content()` provides no universal protocol guaranteeing **exact resume at offset N** after a disconnect. Re-sending the same prompt in a new model call can generate a **different** answer that cannot be arbitrarily spliced onto the old prefix.

Separate two distinct actions:

- **Reconnect to read saved status/draft:** client queries `attemptId`; server returns `STREAMING`, `COMPLETED`, `FAILED`, or `CANCELLED` along with authorized stored data.
- **Request a fresh generation:** create a new attempt with an idempotency key linked to the prior request; re-apply access checks, deduplication, and memory policies.

To support true SSE replay, the app must **explicitly persist ordered events with event IDs**, define `Last-Event-ID` semantics, ensure once-only acceptance per event, and handle expired/evicted events. This does not appear automatically just because an endpoint uses `text/event-stream`.

### 10.2. Timeouts, Keepalives, and Proxies

A stream can be aborted by timeouts in the client, reverse proxy, load balancer, or gateway. For slow-generating models, **SSE heartbeats** and tuned timeouts may be needed. However, heartbeats only keep the transport channel alive—they neither substitute for stalled-model timeouts nor confirm a complete answer.

Track durations separately:

- From request to first chunk.
- Between consecutive chunks.
- Total model duration.
- From client cancel to provider connection release.

## 11. Retries: Easy to Produce Duplicate Answers and Corrupted Memory

A dangerous Reactor habit is slapping `retry(...)` onto the entire stream:

~~~java
// DANGEROUS: can re-subscribe the entire ChatClient/Advisor chain.
Flux<String> result = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .retry(1);
~~~

`retry(1)` can **re-send the model call** mid-stream, causing:

- A brand new answer that diverges from the prefix already sent to the client.
- Repeated `ChatMemory` reads/writes and Advisor side effects.
- Repeated execution of already-invoked tools.
- Inflated token costs and UI splicing two incompatible answers together.

### Practical Retry Policy

| Situation | Recommendation |
|---|---|
| Provider connection fails **before first token** | Can consider bounded retry if side-effect-free and idempotent |
| Partial `delta` already sent to client | Never "silently" retry inside the same stream; transition to failed/partial and let client choose |
| Tool already mutated external state | Never replay blindly; require tool idempotency keys and verify state |
| Client cancelled | Do not treat as an error for automatic retry |
| Timeout where model completion is unknown | Check attempt and backend state before deciding to regenerate |
| Retrying with same conversation ID | Serialize or enforce version/attempt checks to prevent duplicate history |

**Specifically:** with nondeterministic generative models, even with the identical prompt, a "retry" can emit different tokens. Never assume its output is a continuation of the previous partial sentence.

## 12. Contention Between Streaming, Follow-Ups, and DELETE

A conversation may concurrently experience:

- Stream A generating a very long answer.
- User sending question B before A finishes.
- User simultaneously clicking delete conversation.

If A and B both read stale history and write via `ChatMemoryRepository`, message order can flip or one update can overwrite the other. Under legacy APIs, `ChatMemoryRepository.saveAll(...)` replaces the message list, so multi-stream writes to one ID require extreme care.

Recommended design for multi-instance apps:

1. **Serialize one active generation per conversation ID** or enforce verified locking/leasing/versioning.
2. Persist attempt IDs and states, allowing only one `STREAMING` attempt if business rules require.
3. When DELETE starts, transition conversation state to `DELETING` and reject new turns.
4. Fence previously authorized turns so they cannot commit **after** deletion finishes.
5. Apply conditional final-state transitions, e.g., `STREAMING → COMPLETED` only if the attempt was not already `CANCELLED/FAILED`.
6. Enforce user/tenant authorization before reading history or emitting chunks; a random conversation ID never replaces ownership checks.

### Never Let doFinally Blindly Clear a Conversation

~~~java
// WRONG: stream cancel does not mean user asked to wipe entire history.
.doFinally(signal -> chatMemory.clear(conversationId))
~~~

`doFinally` runs even on normal completion. Calling **`clear` memory** inside it can erase valid history and create race conditions. Cancelling a generation and deleting a conversation are separate business actions with distinct permissions and policies.

## 13. Observability and Resource Cleanup

### 13.1. What to Measure

| Metric | Why It Helps |
|---|---|
| `attempt_started` | Volume of actually subscribed requests |
| `first_chunk_latency` | Detect slow models/proxies |
| `chunks_emitted` and total characters | See how much was sent before cutoff without logging content |
| `terminal_signal=ON_COMPLETE/ON_ERROR/CANCEL` | Distinguish the three outcomes |
| `stream_duration` | Spot hung streams or premature terminations |
| `provider_error_type` | Classify timeout, quota, auth, and network failures |
| `memory_commit_status` | Catch streams that finished yet failed history persistence |
| `attempt_status` | Support reconnects and UI error reporting |
| `prompt_tokens` / `completion_tokens` (if provider supplies) | Cost analysis, including failed requests when reported |
| `cancel_to_resource_release_latency` | Verify cancel actually frees provider connections |

Never ship raw prompts, tokens, tool response payloads, secrets, or unmasked `conversationId` values to centralized logs. Use protected attempt IDs and appropriate identifier masking.

### 13.2. Cleaning Up Resources When a Stream Ends

For per-subscription resources, options include:

- `doFinally` for fast, non-blocking counters, metrics, or cleanup.
- `Flux.using(...)` for synchronous `AutoCloseable`-style resources.
- `Flux.usingWhen(...)` for reactive resources needing distinct cleanup branches across complete, error, and cancel.
- If persisting status to a blocking database, dispatch to a task on an isolated scheduler/queue with idempotency—**never block Netty's event loop with JDBC**.

Never do synchronous DB writes per token in `doOnNext`. It breaks backpressure, adds latency, risks data exposure, and makes cancellation sluggish.

### 13.3. Bounded Partial-Text Storage

If the UI needs drafts for recovery, never use a shared `StringBuilder` across users or streams. Each subscription needs isolated state with size and TTL limits. For long streams, use batched event storage or bounded buffers; avoid unbounded `collectList()`/`reduce()` just for observation, as that defeats streaming and spikes RAM.

## 14. Testing Without a Live LLM

Start with synthetic `Flux` publishers to emit exact outcomes and verify the states observed by your application.

### 14.1. Normal Completion

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

import java.util.concurrent.atomic.AtomicReference;

AtomicReference<SignalType> terminal = new AtomicReference<>();

Flux<String> success = Flux.just("Hel", "lo")
    .doFinally(terminal::set);

StepVerifier.create(success)
    .expectNext("Hel", "lo")
    .verifyComplete();

// terminal is set by doFinally after termination;
// in async checks, await completion of the observing signal.
~~~

`StepVerifier` comes from `reactor-test` (test-scoped dependency):

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

### 14.2. Error After Tokens Already Emitted

~~~java
Flux<String> failed = Flux.concat(
    Flux.just("Step 1", " / Step 2"),
    Flux.error(new IllegalStateException("provider unavailable"))
);

StepVerifier.create(failed)
    .expectNext("Step 1", " / Step 2")
    .expectError(IllegalStateException.class)
    .verify();
~~~

The test must not expect a `done` event or mark the attempt `COMPLETED` when the source errors. If an adapter turns errors into an SSE `error` event, assert the **event type** and business status `FAILED` rather than assuming HTTP 200 implies success.

### 14.3. Cancellation After One Chunk

~~~java
Flux<String> neverEnding = Flux.concat(
    Flux.just("Started"),
    Flux.never()
);

StepVerifier.create(neverEnding)
    .expectNext("Started")
    .thenCancel()
    .verify();
~~~

With `doFinally(signal -> ...)` placed in the **right position**, you expect `SignalType.CANCEL`. In automated tests, account for `doFinally` potentially executing right after the signal propagates downstream; avoid racy assertions.

### 14.4. Application-Layer Scenarios to Test

| Test | Behavior to Verify |
|---|---|
| Error before first chunk | No `done` emitted; status `FAILED`; no false complete assistant written |
| Error after two chunks | UI marks partial; memory avoids treating partial as conclusion under commit-complete policy |
| Cancel right after subscribe | Source receives cancel if supported; non-blocking cleanup; no auto-retry |
| Cancel after a few chunks | No more items emitted; attempt marked `CANCELLED` per policy |
| Proxy disconnect | Distinguish I/O error vs. cancel; server state queryable |
| `take(2)` downstream | Upstream sees cancel; never infer model completion from downstream completion |
| `timeout` | Downstream sees timeout; upstream may receive cancel |
| `onErrorResume` | Error recorded before fallback; fallback completion does not overwrite `FAILED` |
| Two subscribers on one Flux | Never triggers two unintended model calls |
| Retry after partial output | Never duplicates tools or saves assistant twice |
| Two requests same `conversationId` | Message order preserved or serialized |
| Delete while stream running | No stale messages written after `DELETING/DELETED` |
| Read memory after fail/cancel | Verify exact `UserMessage`/`AssistantMessage` written by active version |
| Network drop and reconnect | Never treat a new request as "resume from last token" |

### 14.5. Testing Memory Advisor with a Fake ChatModel

In integration tests, use a fake streaming `ChatModel` and an in-memory repository to build deterministic publishers emitting `onNext`, `onError`, or `cancel`. Attach `MessageChatMemoryAdvisor` as in production and inspect `chatMemory.get(conversationId)` after each scenario.

Crucially, **test the actual behavior of the Spring AI version you run**, because whether the Advisor writes user before or after, writes assistant on finish reason, and its Scheduler ordering can vary. Never extrapolate outcomes from bare `Flux.just(...)` tests without an Advisor.

## 15. Cost, Privacy, and Long-Term Memory

**Privacy.** The user no longer viewing a stream does not mean data was wiped from the server, provider, or caches. When storing partial text, enforce access controls, TTLs, encryption, and deletion policies. Data from another conversation must never leak into a stream merely because a caller guessed `conversationId`; authorize **before subscription**.

**Cost.** Cancelling does not guarantee the model provider refunds or instantaneously halts token generation. Silent retries after partial output can double charges. With RAG/Vector Stores, embedding, search, and indexing costs may already have been incurred before the stream failed.

**Consistency.** A conversation needs clear rules when an assistant stops mid-answer: keep the user message or not, mark the attempt `FAILED/CANCELLED`, and what should the next turn see? Under `maxMessages`, evicted entries also do not automatically reappear on retry.

**Semantic memory.** With `VectorStoreChatMemoryAdvisor`, adding Documents to the Vector Store may happen on its own schedule. Verify what it persists on stream cancellation and have strategies to purge invalid partial fragments. `ChatMemory.clear(id)` on a repository **does not automatically delete** Documents from the Vector Store.

**Long-term storage.** When complete histories and complex error-turn policies are required, **Session Memory** storing session events replaces legacy ChatMemory in Spring AI 2.1+. Even so, do not assume Session Memory automatically solves every cancel/reconnect edge case or offers cross-model/tool/DB/HTTP transactions. Always test incomplete branches.

## 16. Common Issues

| Symptom | Likely Cause | Fix |
|---|---|---|
| Network dropped yet logs only show `onComplete` | `onErrorResume` or `take` made downstream completion differ from upstream | Place hooks carefully; observe source termination |
| `doOnError` did not fire when user clicked Stop | Cancel is not `onError` | Use `doOnCancel` or `doFinally` |
| SSE returns HTTP 200 despite mid-stream model failure | Headers already flushed | Use error events/attempt state; never infer from status 200 |
| Next turn sees truncated assistant reply | Partial saved as complete message or Advisor-specific behavior | Adopt commit-complete policy and test actual repository |
| Next turn missing user message | Request cancelled before Advisor wrote; version difference | Verify actual lifecycle and save business transcript separately if needed |
| Duplicate tokens/chunks emitted | Two subscriptions, `retry`, or client reconnect re-running call | Use attempt IDs, forbid manual subscribe, enforce idempotency |
| Cancel doesn't stop billing immediately | Provider didn't release immediately or request already ran | Monitor cancel latency and provider accounting |
| Error event never received | Client disconnected or upstream cancelled | Persist server-side state so client can poll |
| Memory wiped on successful stream | `chatMemory.clear` inside `doFinally` | Clear only on explicit authorized delete action |
| Netty slow / stream stalls | Blocking JDBC in `doOnNext` or event loop | Use reactive APIs, schedulers, or queues |
| Two streams scramble conversation order | Concurrent writes to same `conversationId` | Serialize per ID or enforce version checks |
| Reconnect appends different text onto old prefix | Assumed model natively supports token-level resume | Separate event replay from new generation; never splice arbitrarily |

## 17. Practice Exercises

### Exercise A — Distinguishing the Three Signals

Create three mock Reactor publishers: (1) `Flux.just(...)` completing; (2) `Flux.concat(..., Flux.error(...))` failing after two chunks; (3) `Flux.concat(..., Flux.never())` then cancelled. Attach `doOnError`, `doOnCancel`, and `doFinally`, and record which callbacks fire.

**Pass criteria:** explain why `doFinally` covers all three cases while `doOnError` does not run on cancel.

### Exercise B — SSE with MessageChatMemoryAdvisor

Create a `ChatClient` with `MessageWindowChatMemory` (in-memory repository), attach `MessageChatMemoryAdvisor`, and expose `POST /api/conversations/{id}/stream`. Send two turns with the same conversation ID, then inspect `chatMemory.get(id)` after turn one completes.

**Pass criteria:** client receives multiple `delta` events, follow-up uses the same ID, and no accidental second subscription occurs.

### Exercise C — Interrupting After Two Tokens

Swap the provider with a fake streaming model emitting two chunks then erroring. Inspect memory and attempt status afterward. Repeat with cancel after two chunks. Compare remaining records across tested Spring AI versions.

**Pass criteria:** never claim partial text is a complete assistant reply; identify when separate drafts and state tracking are required.

### Exercise D — Retries and Idempotency

Simulate a network drop after the second chunk. Apply `retry(1)` on a fake source and count subscriptions. Remove automatic retry and replace it with generating an attempt ID and querying attempt status before regenerating.

**Pass criteria:** explain why retrying after partial output is not resuming, and why duplicate side effects must be prevented.

### Exercise E — Concurrent Disconnect and Conversation Deletion

Open a stream for conversation A, keep it running, and send a DELETE request for A. Design a `DELETING` state, block new requests, cancel or finish the attempt per policy, and guarantee no stale data writes back after deletion is marked.

**Pass criteria:** distinguish "stopping a generation" from "deleting a conversation," without using `doFinally` to clear memory.

### Self-Check Questions

1. What is the difference between `onError` and `cancel`?
2. Why does `doOnComplete` on a publisher after `take(3)` not prove the model source completed?
3. Once SSE sends the first chunk, why can't you simply change HTTP 200 to HTTP 500?
4. Does cancelling HTTP streaming guarantee the provider stops counting tokens immediately?
5. Why shouldn't every chunk be written as a separate `AssistantMessage` in `ChatMemory`?
6. How can `onErrorResume` distort `COMPLETED/FAILED` statuses?
7. Why shouldn't you call `flux.subscribe()` and then return `flux` to WebFlux?
8. Is resending a request after a disconnect "resuming from the last token"?
9. When must you inspect the actual `ChatMemoryRepository` after an error or cancel?
10. What must be handled when DELETE runs concurrently with an active stream?
11. Why does a conversation ID not inherently grant permission to access history?
12. What must be observed to confirm both normal stream completion and memory commit?

## 18. Summary

In Spring AI streaming, **`onComplete`, `onError`, and `cancel` are three distinct outcomes**. Mid-stream errors and disconnects can strike after the client already received partial text; thus **displayed text neither means a complete answer nor guarantees `ChatMemory` persisted all of it**.

Use `ChatClient.stream().content()`, appropriate Reactor hooks, and SSE to deliver data; observe signals at the **exact source boundary**. Separate generation attempt state from `ChatMemory`, define partial-storage policies, make retries and reconnects idempotent, serialize turns per conversation ID, and never run blocking DB writes on the event loop.

Finally, enforce user/tenant authorization **before Advisors retrieve history**, manage costs of cancelled turns, and keep `ChatMemoryRepository`, transcripts, and the Vector Store consistent. For projects upgrading to Spring AI 2.1+, adopt **Session Memory**, while still testing every complete/error/cancel branch rather than assuming they behave identically.

### References

- [Spring AI 2.1.0 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `stream().content()`, `stream().chatResponse()`, and `stream().chatClientResponse()`.
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, and Advisor chaining mechanics.
- [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor` streaming, finish reasons, Schedulers, and `ChatClientMessageAggregator`.
- [Spring AI 2.1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, and Session Memory direction.
- [Spring AI 2.1.0 — Session Memory/ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): streaming and schedulers, event logging, and turn bounds.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `doOnError`, `doOnCancel`, `doFinally`, `onErrorResume`, and `timeout`.
- [Reactor 3 Reference Guide](https://projectreactor.io/docs/core/release/reference/): lifecycle, cancellation, error handling, and testing with `StepVerifier`.
- [Spring Framework — WebFlux Reference](https://docs.spring.io/spring-framework/reference/web/webflux.html): Reactive HTTP streaming and SSE.
