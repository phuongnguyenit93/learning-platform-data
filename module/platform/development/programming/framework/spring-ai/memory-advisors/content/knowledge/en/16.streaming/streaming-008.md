# Choosing Schedulers and Load Control Under Many Concurrent Streaming Conversations

> **Chapter:** Streaming  
> **Scope:** Spring AI Memory Advisors — coordinating `ChatClient.stream()` response flows, Reactive Streams/Reactor, `ChatMemory`, `ChatMemoryRepository`, and Advisors in environments with many active conversations. Focuses on **placing work on the right scheduler**, **limiting resources before accepting streams**, **handling backpressure and disconnects**, plus privacy, cost, and consistency requirements.

## Learning Objectives

Streaming lets users see response content as the model generates tokens instead of waiting for the entire answer. Yet when hundreds of conversations stream at once, the system must serve many long-lived connections, access memory, receive payloads from the model provider, save history, and handle clients reading at varying speeds.

By the end of this lesson, you will:

1. Distinguish **scheduler**, **concurrency limit**, **rate limit**, **queue**, and **backpressure**, knowing which mechanism addresses which kind of load.
2. Select `Schedulers.boundedElastic()` for potentially blocking synchronous tasks, keep reactive I/O non-blocking, and use `Schedulers.parallel()` appropriately.
3. Explain the difference between `subscribeOn(...)` and `publishOn(...)` when handling a `Flux` from `ChatClient.stream().content()`.
4. Build global, per-tenant, and per-conversation concurrent stream limits; reject early under overload.
5. Design subscription, cancellation, timeout, and SSE delivery lifecycles without losing data or leaking unbounded resources.
6. Understand what must be verified when a Memory Advisor saves user/assistant turns on completion, error, or cancellation.
7. Evaluate via load tests, p95/p99 metrics, time-to-first-token, model cost, and security boundaries.

**Running scenario:** a programming-tutor assistant built with Spring AI. Each call submits a question by `conversationId`, loads history via an Advisor, and streams partial answers. When 300 users ask simultaneously, the service must not let JDBC queries block the event loop, must not buffer thousands of streams in unbounded queues, and must never mix histories across conversations.

## 1. Streaming Is a Long-Lived Lifecycle, Not Just an API Returning Flux

A common call:

```java
Flux<String> content = chatClient.prompt()
    .user("Explain how to use ChatMemory in Spring AI.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
```

`content` is a Reactor `Flux<String>` publisher. It represents content pieces as the model emits them, not a finished `String`. In WebFlux, the framework **subscribes and forwards data to the HTTP response**. A service should never call `subscribe()` itself while also returning the `Flux` to the controller, as that can start **two subscriptions** or complicate error/cancel lifecycles.

Logical lifecycle:

```mermaid
sequenceDiagram
    participant Browser as SSE Client
    participant Web as WebFlux/HTTP
    participant Advisor as Memory Advisor
    participant Repo as ChatMemoryRepository
    participant LLM as ChatModel/Provider

    Browser->>Web: Open streaming request
    Web->>Web: Authorize + admission control
    Web->>Advisor: Subscribe Flux
    Advisor->>Repo: Read history if needed
    Advisor->>LLM: Chat request with context
    loop Per chunk
        LLM-->>Advisor: Content chunk
        Advisor-->>Web: Chunk
        Web-->>Browser: SSE data
    end
    LLM-->>Advisor: Complete or error/cancel
    Advisor->>Repo: Update memory per Advisor behavior
    Web->>Web: Release permit and resources
```

This diagram is conceptual. An Advisor may persist messages at different points, save after aggregating the stream, or handle cancellation differently. **Never conclude memory definitely committed just because the browser received the last chunk.** Verify against your actual Spring AI version, Advisor, and repository.

### 1.1. Three Levels of "Completed"

| Level | Indicator | Not Yet Guaranteed |
| --- | --- | --- |
| Model generated some chunks | User sees streaming text | Complete response, saved memory |
| `Flux` publisher finished | Stream signaled complete | History persistence transaction, business logs, or downstream steps all succeeded |
| Business turn committed | Completed status and verified readback | External systems (tools, vectors, media) are consistent without explicit checks |

The application should clearly define states for **sent to client**, **complete assistant response obtained**, **written to memory**, and **business turn committed**. These can occur at different times.

## 2. A Scheduler Is Not a Load Limit

In Reactor, a scheduler determines **where** processing steps run. It does not answer **how many requests are allowed to run concurrently**.

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Scheduler** | Which thread/pool runs this task? | `boundedElastic()` for synchronous JDBC calls |
| **Concurrency limit / bulkhead** | How many streams share resources simultaneously? | Max 150 active streams per instance |
| **Rate limit** | How many new requests are admitted over time? | 10 turns/minute/user |
| **Queue** | When capacity is full, where and how long do requests wait? | Queue max 30 requests, expire after 5 seconds |
| **Backpressure** | At what rate does the consumer request/buffer items? | Subscriber requests more items via Reactive Streams |
| **Timeout/deadline** | How long can one task hold resources? | End-to-end turn deadline, idle timeout between chunks |
| **Idempotency** | Do retries create duplicate turns or invoke tools twice? | `turnId` and processed state |

A system can use `Schedulers.boundedElastic()` properly and still crash from opening too many connections, exceeding model quotas, or letting request queues bloat. Conversely, a 100-stream limit cannot fix code calling blocking JDBC on the event loop.

**Principle:** a scheduler is an **execution mechanism**; admission control and quotas are **capacity policies**; backpressure is a **stream flow-control mechanism**. They work together and do not replace one another.

## 3. Choosing a Reactor Scheduler by Workload Type

| Execution Context | Suitable For | Avoid Using For |
| --- | --- | --- |
| Event loop managed by WebFlux/Reactor Netty | Non-blocking reactive I/O, fast callback coordination | Synchronous JDBC/JPA, `Thread.sleep`, slow blocking file reads, heavy CPU math |
| `Schedulers.boundedElastic()` | Wrapping blocking tasks lacking reactive APIs: JDBC, JPA, sync file I/O, blocking SDKs | Treating as an infinite queue or raising admitted stream counts without bounds |
| `Schedulers.parallel()` | Short parallelizable CPU-bound tasks; non-blocking data transforms | Running synchronous DB queries, blocking network calls, or long waits |
| `Schedulers.single()` | Very small tasks needing a single sequential thread in a bounded scope | Serializing all conversations globally or running blocking I/O |
| Dedicated scheduler from executor | Isolating a group of blocking tasks with dedicated quotas/metrics | Spawning a new thread pool per request and forgetting shutdown |

`boundedElastic()` has bounded threads and queues per Reactor configuration—**it is not infinite**. When incoming blocking work outpaces completion, queues still build up and latency spikes. Certain Reactor/JDK combinations support running bounded-elastic work on virtual threads when configured, yet virtual threads do not eliminate DB connection pool limits, model quotas, or database load.

### 3.1. ChatMemoryRepository Reads/Writes Can Block

A `ChatMemoryRepository` backed by JDBC/JPA typically performs synchronous I/O. If an Advisor calls the repository while building a streaming request, that code **may block the subscribing thread**.

With other backends, operations may be synchronous or reactive depending on the adapter. Never assume from labels like "NoSQL" or "VectorStore" that every call is non-blocking.

Identify the **actual blocking sites** via tracing/testing and place schedulers at the right boundaries. Offloading a single auth check in a controller does not guarantee repository reads/writes inside an Advisor are offloaded too.

### 3.2. Do Not Put Everything on parallel()

Embedding generation, encryption, or heavy computation can consume CPU. However, `Schedulers.parallel()` is wrong when tasks primarily **wait** on JDBC or a blocking HTTP SDK. Blocking `parallel` workers can starve other reactive pipelines.

Meanwhile, streaming responses from model providers are typically asynchronous I/O. Without extra blocking or CPU-bound work, do not switch schedulers out of habit: extra thread hops only add overhead without boosting throughput.

## 4. subscribeOn and publishOn: Different Points of Effect

Two commonly used operators:

```java
Mono.fromCallable(() -> legacyRepository.load(conversationId))
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn(...)` affects **subscription and upstream source execution** of the reactive chain; the pattern above runs a blocking call on an appropriate pool instead of the event loop.

By contrast:

```java
chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .publishOn(Schedulers.parallel())
    .map(this::cheapCpuTransform);
```

`publishOn(...)` switches **downstream signal processing** after the operator onto the chosen scheduler. It does not retroactively move blocking work that an Advisor or repository already performed **upstream** onto that pool.

### 4.1. Execution Flow Diagram

```mermaid
flowchart LR
    A["Source publisher / subscribe"] --> B["Memory / model upstream"]
    B --> P["publishOn(parallel)"]
    P --> C["map: CPU transform"]
    C --> D["SSE Subscriber"]
    E["subscribeOn(boundedElastic)"] -. "Changes source subscribe context" .-> A
```

**Do not put `publishOn(boundedElastic())` at the end of a stream to "fix" a JDBC query that already executed earlier.** Pinpoint where the library actually calls the repository—whether at subscribe time or in callbacks at other stages.

### 4.2. Dangerous Habit: block() Inside Reactive Handlers

```java
// WRONG: blocks event-loop and causes errors/throughput collapse.
String answer = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .collectList()
    .block()
    .toString();
```

This eliminates client streaming and can hold threads for a long time. In WebFlux, let the framework subscribe to `Flux`; if you must integrate a blocking SDK, wrap that part on a dedicated, quota-bounded scheduler rather than calling `block()` inside a reactive chain.

**Note:** replacing `block()` with a manual `subscribe()` inside a controller is not a fix either. It detaches the HTTP lifecycle from the work and can leave subscriptions uncancelled when clients disconnect.

## 5. Spring AI + WebFlux Example with Conversation Memory

A conceptually simple configuration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamingMemoryConfig {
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
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

This snippet assumes the project configured a `ChatModel` and a matching `ChatMemoryRepository` bean. Different Spring AI versions organize Advisor APIs differently; never assume an example from one version works verbatim across all releases. Also check whether the chosen Advisor **supports streaming** and how it persists history on completion or cancellation.

### 5.1. Service: Offload Synchronous Authorization Separately

Suppose the app uses a synchronous JDBC/JPA registry to verify conversation permissions:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
class StreamingChatService {
    private final ChatClient client;
    private final ConversationAccess access;

    StreamingChatService(ChatClient client, ConversationAccess access) {
        this.client = client;
        this.access = access;
    }

    Flux<String> stream(String authenticatedUserId,
                        String conversationId,
                        String question) {
        return Mono.fromCallable(() -> {
                // Assumes this implementation uses blocking JDBC/JPA.
                access.requireWritableByOwner(
                    authenticatedUserId, conversationId);
                return conversationId;
            })
            .subscribeOn(Schedulers.boundedElastic())
            .flatMapMany(verifiedId ->
                client.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, verifiedId))
                    .stream()
                    .content()
            );
    }
}

// Business contract defined by application, not part of Spring AI.
interface ConversationAccess {
    void requireWritableByOwner(String userId, String conversationId);
}
```

Here, `Mono.fromCallable(...)` wraps the synchronous permission check. `subscribeOn(boundedElastic)` offloads that check. `flatMapMany(...)` continues with the streaming Flux.

**Example limitation:** this **does not automatically offload blocking I/O inside the Advisor or `ChatMemoryRepository`**. Inspect the actual memory read/write path for your version. If the repository hits synchronous JDBC inside the streaming pipeline, ensure an Advisor/adapter scheduler boundary prevents blocking the event loop.

`authenticatedUserId` must come from backend-authenticated identity, never an arbitrary user ID sent by the client. `conversationId` must belong to an active, authorized conversation.

### 5.2. Controller Emitting Server-Sent Events

```java
import java.security.Principal;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

record ChatStreamRequest(String conversationId, String question) {}

@RestController
class StreamingChatController {
    private final StreamingChatService service;

    StreamingChatController(StreamingChatService service) {
        this.service = service;
    }

    @PostMapping(path = "/api/chat/stream",
                 produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<String>> stream(
            @RequestBody ChatStreamRequest request,
            Principal principal) {
        return service.stream(
                principal.getName(),
                request.conversationId(),
                request.question())
            .map(chunk -> ServerSentEvent.<String>builder()
                .event("token")
                .data(chunk)
                .build());
    }
}
```

This demonstrates WebFlux/POST streaming. Native browser `EventSource` typically uses GET; to send a POST body and read the stream, frontends can use `fetch` with a stream reader. Do not call `subscribe()` in the controller: WebFlux handles it.

In real applications, add authentication/authorization, request validation, CSRF/CORS policies, input size limits, and error handling. Once the HTTP response starts streaming, you **cannot change the status code**; errors after sending chunks must terminate the stream or emit a protocol error event understood by the client.

## 6. Capacity Math: Long-Lived Streams Multiply In-Flight Requests

Suppose an average of 12 requests arrive per second and each stream lasts 25 seconds. By Little's Law intuition under steady conditions:

```text
concurrentStreams ≈ arrivalRate × averageStreamDuration
                  ≈ 12 × 25
                  ≈ 300 active streams
```

This is an **estimate**, not a measure of server capacity. If generation time doubles during overload, concurrent stream counts climb too, creating a negative feedback loop.

Each active stream can hold:

- An HTTP connection or equivalent streaming transport resource.
- Request state, context, buffers, and observability metadata.
- An active call to a billed/quota-limited model provider.
- Multi-step memory, Vector Store, or tool tasks.
- Internal permits/quotas until completion, cancellation, or error.

### 6.1. Define Measurable SLOs

Example application-level policies:

| Metric | Illustrative Load-Test Target | Meaning |
| --- | --- | --- |
| Active streams per instance | Max 150 | Application-level bulkhead |
| Active streams per tenant | Max 30 | Prevents one tenant from starving others |
| Concurrent streams per conversation | Max 1 | Avoids two turns reading the same stale history |
| New requests/user | 10 requests/minute | Rate limit distinct from concurrency |
| Max admission wait time | 0–3 seconds | Fail fast or bound queuing |
| Time from request to first token | Defined p95 target | Measures perceived user responsiveness |
| Stream idle timeout | Aligned with provider timeout/heartbeat | Detects hung upstreams |

These numbers are **purely illustrative** and require real benchmarking. An instance might handle many open sockets while the provider quota or database connection pool bottlenecks first.

### 6.2. Do Not Equate Thread Count with Stream Count

A single event loop can serve many non-blocking I/O requests while streams stay open. Therefore, **150 streams do not require 150 threads**. Conversely, if every stream invokes a slow blocking SDK, a single thread can stay occupied for seconds; hence checking whether code is truly non-blocking is vital.

A more reliable approach tracks **in-flight streams**, **per-stage latencies**, **connection pools**, **CPU/memory**, **provider quotas**, and **costs** instead of using thread count as the sole gauge.

## 7. Admission Control: Reject Early Rather Than Queuing Unboundedly

When capacity is exhausted, there are usually three choices:

1. **Reject fast:** return 429 Too Many Requests or 503 Service Unavailable per cause/API convention, with `Retry-After` when appropriate.
2. **Bounded queue:** accept only a small waiting queue with an explicit deadline.
3. **Controlled degradation:** reduce RAG sources, switch to a lighter model, or lower output tokens **if product rules allow**, without ever skipping authorization/security checks.

Never choose "shove everything onto `boundedElastic()` so it's safe": that pool has its own queue/thread limits, and provider load still climbs.

### 7.1. Java Example: Limiting Concurrent Streams

The example below uses a `Semaphore` for **a single instance**. Crucially, the permit is held **across the entire subscription lifecycle** and released on complete, error, or cancel. `Flux.usingWhen(...)` manages all three cleanup paths.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Supplier;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class StreamCapacity {
    private final Semaphore globalPermits;

    StreamCapacity(int maxConcurrent) {
        this.globalPermits = new Semaphore(maxConcurrent, true);
    }

    <T> Flux<T> guard(Supplier<Flux<T>> source) {
        return Flux.usingWhen(
            Mono.fromCallable(() -> {
                if (!globalPermits.tryAcquire()) {
                    throw new StreamCapacityExceededException();
                }
                return new Permit(globalPermits);
            }),
            ignored -> Flux.defer(source::get),
            permit -> Mono.fromRunnable(permit::releaseOnce),
            (permit, error) -> Mono.fromRunnable(permit::releaseOnce),
            permit -> Mono.fromRunnable(permit::releaseOnce)
        );
    }

    private static final class Permit {
        private final Semaphore semaphore;
        private final AtomicBoolean released = new AtomicBoolean();

        private Permit(Semaphore semaphore) {
            this.semaphore = semaphore;
        }

        void releaseOnce() {
            if (released.compareAndSet(false, true)) {
                semaphore.release();
            }
        }
    }
}

final class StreamCapacityExceededException
        extends RuntimeException {}
```

Using it in an authorized service layer:

```java
Flux<String> limited = capacity.guard(() ->
    chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
);
```

This is an **admission-control pattern**, not a full multi-tenant quota system. Key properties:

- Avoids starting the model stream before acquiring a permit via `Flux.defer(...)`.
- If no permit is available, fails with a dedicated exception so the HTTP layer maps it per overload policy.
- Once acquired, the permit is released on completion, error, or cancellation.
- `AtomicBoolean` ensures a permit is never double-released if cleanup runs more than once in extended paths.

If rejected **before the SSE response starts**, the API can return HTTP 429/503 cleanly. Once the response has started, HTTP status cannot change; use an explicit error event and close the stream.

### 7.2. Global Limits Alone Are Not Enough

One tenant could open 149 out of 150 streams, starving all other tenants. Multi-tenant products must combine:

- **Global limit:** protects shared instance resources.
- **Tenant/user limit:** ensures fairness and prevents abuse.
- **Per-conversation limit:** preserves logical turn ordering.
- **Provider quota:** requests/tokens per model and API key.
- **Database/Vector Store pool:** prevents queuing too many waits on each dependency.

When acquiring multiple permits, enforce a consistent acquire/release order and clean up acquired permits if any later acquisition fails. Across multiple instances, an in-JVM `Semaphore` only limits **per instance**, not cluster-wide.

### 7.3. Queues: Small, Deadlined, and Observable

Unbounded queues make requests look accepted while users wait so long they think the system hung. If queuing is required, enforce:

| Property | Why It Matters |
| --- | --- |
| Bounded length | Prevents unbounded memory growth |
| Max wait time | Users do not wait indefinitely |
| Fair ordering | Prevents one tenant/user from monopolizing the queue |
| Cancel queued work | Closing the client page must free the queue slot |
| Cost-weighted quota | Expensive video or tool requests may not equal simple text requests |
| Observable state | Distinguish queued requests from active model calls |

A long queue before the model can make **conversation state go stale**: a queued request was prepared against old history. Before starting execution, re-verify permissions, state, and turn order if required by product rules.

## 8. Multiple Requests on One Conversation: Serialize or Reject

Suppose two turns in the same conversation arrive nearly simultaneously:

```text
T1: reads memory = [U1, A1], sends U2 to model
T2: reads memory = [U1, A1], sends U3 to model
T2: completes first, writes U3/A3
T1: completes later, writes U2/A2
```

Here A3 was generated unaware of U2/A2. Depending on the repository implementation, writes can also overwrite each other or scramble ordering. Streaming lengthens in-flight durations, making overlaps far more likely.

### 8.1. Three Strategies

| Strategy | Mechanism | Trade-off |
| --- | --- | --- |
| **One stream per conversation** | Reject new turn while same ID is active | Simple, clear ordering; UI shows "responding..." |
| **Per-conversation queue** | New turn waits for prior turn to finish/commit | Preserves order, but must manage queue, timeout, and cancel |
| **Independent branches** | Each request gets a branch/version, merged by business rules | Complex; diverges from linear history |

A global `Schedulers.single()` is not the right way to serialize conversations: it forces **every conversation** onto a single thread, ignores business boundaries, and has no effect across multiple instances.

If using Reactor's `groupBy(conversationId)` to serialize, beware of huge numbers of distinct keys, group lifecycles, and unbounded inner queues. Systems with many IDs usually need a keyed gate/queue with cleanup, sharding, or an external coordinator.

### 8.2. Enforce Guards at Both Entry and Commit

The backend should:

1. Verify caller ownership of the ID and that the conversation is `ACTIVE`.
2. Ensure no conflicting in-flight turn exists per policy.
3. Assign a `turnId`/version to track retries and ordering.
4. Before committing history, verify the conversation wasn't deleted/closed and the version matches.
5. Release in-flight state on complete, error, or cancel.

Specifically, when a conversation transitions to `DELETING`, an already-started stream must never write history back after `ChatMemory.clear(id)` finishes. That is a **data lifecycle coordination** issue—not solvable merely by changing schedulers.

## 9. Backpressure: Helpful, Not a Guarantee That the Model Slows Down

Reactive Streams lets subscribers signal demand so operators align consumption rates. Yet in an AI pipeline:

- The model provider generates tokens on external infrastructure; Reactor `request(n)` signals **do not guarantee** the model pauses token generation when a browser reads slowly.
- SDKs/providers may do internal buffering or stream framing.
- WebFlux/Netty manages network writes, while memory inside operators or external libraries still needs monitoring.
- Using an unbounded `onBackpressureBuffer()` can spike RAM rapidly when clients read slowly.

### 9.1. Avoid Unbounded Buffers

```java
// RISKY if using an unbounded buffer:
Flux<String> risky = upstream.onBackpressureBuffer();
```

If buffering is unavoidable, bound capacity and define an overflow policy, ensuring critical data is not silently dropped.

```java
// Illustrative: signal error when buffer overflows limit.
Flux<String> bounded = upstream
    .onBackpressureBuffer(128);
```

Verify exact overflow semantics and operator overloads for your Reactor version. When buffer space runs out to maintain answer integrity, **failing the stream with a clear error** is usually better than silently dropping tokens and misleading the user.

### 9.2. limitRate and delayElements Are Not Request Rate Limits

`limitRate(...)` tunes how downstream requests elements from upstream; it does not limit how many conversations open. `delayElements(...)` artificially slows chunks yet can back up payloads at the source. Neither replaces concurrency limits on active streams.

If a client is too slow, set duration/lag limits, close the stream, and prompt for a fresh turn per policy. Monitor CPU, heap, queue depths, and active connections—not just model tokens/sec.

## 10. Cancellation and Timeouts: Must Release Resources

Users close tabs, click "Stop generating," lose network, or cancel requests. In Reactor, a stream can receive `CANCEL` instead of `COMPLETE`.

A simple observation chain:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = upstream
    .doOnCancel(() -> metrics.recordClientCancel())
    .doFinally(signal -> {
        if (signal == SignalType.ON_COMPLETE) {
            metrics.recordComplete();
        } else if (signal == SignalType.ON_ERROR) {
            metrics.recordFailure();
        } else if (signal == SignalType.CANCEL) {
            metrics.recordCancel();
        }
    });
```

This is illustrative code using an application-supplied `metrics` object. Never log raw user prompts or chunks when recording metrics.

### 10.1. Distinguish Timeout Types

| Timeout Type | Purpose | What to Watch |
| --- | --- | --- |
| Admission wait | Avoid waiting too long for a permit | On expiry, never call the model |
| Provider connect | Avoid hanging before connection opens | Depends on HTTP client/SDK config |
| Time to first token | Protect TTFT user experience | May differ from full-turn timeout |
| Inter-chunk idle | Detect streams silent too long | `Flux.timeout(Duration)` usually tracks idle gaps, **not** total deadline |
| Total turn deadline | Cap total duration/resource cost | Needs explicit deadline check if stream keeps trickling tokens |
| SSE/proxy heartbeat | Keep connection open through proxies/LBs | Heartbeats must never be stored as assistant content in memory |

`timeout(Duration.ofSeconds(30))` on a `Flux` triggers an error when no signal arrives within 30 seconds; a stream emitting steady chunks can run far longer than 30 seconds. To cap total wall-clock time, enforce an explicit deadline policy and ensure proper cleanup. Never blindly raise all timeouts to infinity when proxies drop connections.

### 10.2. Downstream Cancel Does Not Guarantee Provider Billing Stops Instantly

Reactor cancellation can propagate upstream and free local resources, yet the model provider may have already billed tokens in flight, or an external tool may have already acted. Never assume client cancellation rolls back all costs and side effects.

For side-effecting tools, enforce idempotency keys and business states. For memory, define explicit policies on whether partial responses are saved or discarded.

## 11. Memory Advisors and Incomplete Response States

Streaming sharpens the question: **should a half-generated answer enter history for the next turn?**

Example:

```text
USER: Explain how to configure JDBC memory in 5 steps.
Streamed ASSISTANT: "Step 1. Add the dependency; Step 2. Configure..."
Client CANCELS.
```

If memory saves that fragment as a finished assistant response, the next turn may assume all 5 steps were already explained. If the entire turn is discarded, the user might ask "continue from step 3" and the model won't know what was shown.

### 11.1. Recommended Business-Layer Policies

| Stream Outcome | Storage Choice | Consequence |
| --- | --- | --- |
| `COMPLETED` and save succeeded | Save user + complete assistant | Next turn has clean history |
| `CANCELLED` after partial emission | Do not save assistant as complete; or save separate tagged partial | Requires resume/display rules for partial text |
| `FAILED` mid-stream | Record failed status; decide whether to keep or drop partial | Prevents mistaking fragments for full answers |
| Provider completed but repository failed | Mark unsynced and retry under control | Never claim "memory saved" when it wasn't |
| HTTP client timed out after model finished | Avoid re-running full turn without checking `turnId` | Prevents duplicate memory and tool calls |

These are **application policies**, not guaranteed defaults of every `MessageChatMemoryAdvisor`. Verify how your actual Advisor version aggregates chunks and updates `ChatMemory` on complete, error, and cancel.

### 11.2. Do Not Double-Write If an Advisor Already Manages Memory

A common bug:

```java
// ANTI-PATTERN if advisedClient already persists the turn.
chatMemory.add(id, List.of(new UserMessage(question)));

Flux<String> tokens = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content();

// Collecting and calling add again elsewhere causes duplicates.
```

If you need `PARTIAL`/`COMPLETED` state control, pick one history write owner—either rely on the Advisor per its version contract alongside a separate turn-state store, or orchestrate manually with a client lacking a memory Advisor. Never mix both mechanisms on the same turn.

### 11.3. Stream Retry and Resume

An SSE disconnect does not mean the provider supports resuming generation from the exact dropped token. True stream resume requires persisting ordered chunks with offsets/sequences and running status, plus authorized replay of missed chunks.

Without resume support, treat it as an **interrupted turn** where "retry" initiates a new processing attempt. Use `turnId` to detect duplicate requests and prevent generating two replies or running side-effecting tools twice.

## 12. Scaling Across Multiple Instances: Local Quotas Are Not Enough

With 5 instances each capping at 100 streams, the cluster **might** hold ~500 streams, though uneven routing, failovers, and shared provider quotas can overload individual instances sooner.

Design considerations:

- **Global concurrency:** cluster-wide or per-model/key quotas.
- **Per-tenant fairness:** stop one tenant from opening hundreds of streams across instances.
- **Per-conversation serialization:** prevent the same ID from running concurrently on two instances.
- **State ownership:** `conversationId` may hit another instance, so local in-memory locks fail.
- **Resilience:** quota coordinators (Redis/DB) need timeouts, fencing/leases, and cleanup after worker crashes.
- **Idempotency:** load-balancer retries must not spawn unintended new logical turns.

A JVM semaphore protects one instance well, yet does not solve distributed locking. Options include conversation-sharded queues, leased locks, or versioned state tables with conditional updates. Each has distinct failure modes—test process crashes, flaky networks, and lease expirations.

### 12.1. Virtual Threads and Scale

Virtual threads help scale blocking tasks on compatible Java stacks, yet they **do not** make model APIs or JDBC connection pools infinite. Switching schedulers or enabling virtual threads only lowers thread-management overhead; admission control, quotas, deadlines, and memory lifecycles remain mandatory.

## 13. Protecting Privacy During Streaming

A response stream can leak information before the complete output is inspected. When using `ChatMemory` or `VectorStore`, prioritize:

1. Authenticate identity and verify owner/tenant of `conversationId` **before reading history**.
2. Inject only permission-filtered memory/RAG data; never pass someone else's documents into the prompt hoping the model keeps secrets.
3. Decide whether output moderation is needed before emitting tokens. Post-stream checks **cannot recall already-sent chunks**.
4. Avoid logging raw tokens, history, tool responses, or media in telemetry; prefer durations and counts.
5. When a user deletes a conversation, block new turns and fence in-flight streams so deleted history isn't written back.
6. If the frontend caches displayed chunks, define client-side chunk/cache lifecycles per product rules.
7. Transport over encrypted connections and enforce timeouts, CORS/CSRF, and API access controls.

### 13.1. Streaming and Guardrails

If policy mandates moderating **the entire** answer before the user sees anything, immediate token streaming cannot satisfy that requirement. Consider:

- Using non-streaming `call()` for high-risk request classes.
- Moderating per chunk/sliding window with a bounded buffer, accepting added latency and partial-context limits.
- Enforcing input, retrieval, and tool permissions before calling the model.
- Aligning controls with data sensitivity; never claim "pre-moderated" if checks only run post-emission.

The right trade-off depends on risk level and how clearly behavior is communicated to users.

## 14. Observability Metrics for Concurrent Streaming

| Metric Group | Examples | What to Detect |
| --- | --- | --- |
| Admission | `activeStreams`, rejected, queue depth, wait time | Rejecting promptly or queuing excessively? |
| User Experience | Time-to-first-token (TTFT), p95/p99 total duration | Slow model or service bottleneck before streaming? |
| Flow Rate | Chunks/sec, bytes/sec, idle gaps | Slow client/network or stalled provider? |
| Scheduler | Active tasks, queued tasks, saturation, blocking duration | Blocking event loop or saturating `boundedElastic`? |
| Memory | `get/add` latency, repository errors, message counts, payload sizes | History retrieval slowing turns or writes failing? |
| Model/Provider | Request/token quotas, 429s, latency, call counts | Is the bottleneck at the provider? |
| Reliability | Cancel, timeout, error, completed, partial counts | Is memory committing the right states? |
| Isolation | In-flight by tenant/conversation, ACL denials | Which tenant is hogging capacity or probing unauthorized IDs? |
| Cost | Input/output tokens, model calls, tool calls, vector queries | Are retries or loops inflating spend? |

Never log sensitive production prompts, RAG results, or chunks verbatim just for debugging. Log `turnId`, message counts, message types, controlled hashes/IDs, lengths, and error codes.

### 14.1. Breaking Down Latency

A turn can stall in multiple places:

```text
Time to first token:
  quota wait
  + owner check
  + memory read / vector search
  + prompt assembly
  + provider connection setup
  + model generates first token

Total stream duration:
  time to first token
  + generating and streaming remaining chunks
  + cleanup/commit work
```

Lumping everything into one `duration` metric hides whether to adjust schedulers, enlarge DB pools, trim RAG chunks, or address provider quotas.

## 15. Testing Streaming by Signals, Not Just UI Appearance

### 15.1. Testing Flux Lifecycle

In Reactor tests, `StepVerifier` verifies signal sequences deterministically:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> chunks = Flux.just("Hel", "lo", "!");

StepVerifier.create(chunks)
    .expectNext("Hel", "lo", "!")
    .verifyComplete();
```

This is a basic test that does not call an LLM. For real code, use mock/fake models or test doubles to simulate complete, error, and cancel while asserting permits and history after each outcome. Avoid asserting lifecycle correctness against nondeterministic live LLM text.

### 15.2. Mandatory Test Scenarios

| Scenario | What to Observe | Expectation |
| --- | --- | --- |
| Stream completes normally | Permits, memory readback, turn status | Resources released; history matches policy |
| Client cancels after first chunk | Cancel signal, provider/callback cleanup | Permit released; no claim of complete saved response |
| Provider errors mid-stream | Error, turn status, scrubbed logs | No resource leaks; error handled cleanly |
| Slow repository | Event-loop responsiveness, scheduler metrics | Event loop unblocked; blocking work bounded |
| 200 streams vs. quota 50 | Accepted/rejected/queued counts | Rejected requests never call the provider |
| Two streams same conversation | Ordering, duplicate/missing messages | Enforces 1-stream or per-ID queuing policy |
| Two tenants with distinct quotas | Rejection rates, active stream distribution | Tenant A cannot starve Tenant B |
| Very slow client reader | Heap/queue, timeouts, cancellation | Bounded memory; no silent data loss |
| Retry with same `turnId` | Model/tool call counts, history | Idempotent per policy |
| Delete conversation mid-stream | In-flight state, `DELETING`, readback | No resurrection of data after delete |
| Multi-instance, single ID | Cross-instance lock/queue | No policy-violating parallel execution |
| Stream with RAG/tools | Provider and repository quotas, Advisor order | No duplicate history; retrieval permissions enforced |

### 15.3. Do Not Benchmark Only by Requests/Second

For streaming, throughput must be evaluated alongside **stream hold time**. Two systems both serving 10 requests/sec—one finishing in 5 seconds and the other in 45 seconds—have vastly different concurrent stream counts and connection footprints.

Measure p95/p99 TTFT, stream durations, peak concurrency, cancel rates, buffer memory, error rates, cost/token, and history correctness. Also test slow networks, disconnects, proxy timeouts, and provider HTTP 429s.

## 16. Five Practice Exercises

### Exercise A — Distinguishing subscribeOn and publishOn

1. Wrap a simulated blocking query in `Mono.fromCallable(...)` using a test double; attach `subscribeOn(Schedulers.boundedElastic())` and record thread names (without user data).
2. Add a lightweight `map(...)` after `publishOn(Schedulers.parallel())`; observe where the mapper runs.
3. Place `publishOn` **after** an already-blocking source and explain why it fails to fix the upstream block.
4. Compare wait times and thread usage across multiple concurrent subscriptions.
5. Explain when you should avoid switching schedulers for non-blocking model I/O.

**Pass criteria:** identify exact scheduler boundaries and never confuse thread switching with request concurrency limits.

### Exercise B — Protecting the Service with a Bulkhead

1. Use `StreamCapacity(3)` from the example and a fake streaming source holding each subscription for a few seconds.
2. Open four subscriptions simultaneously; verify at most three sources are active.
3. Let one stream complete and submit a new request; confirm the permit was returned.
4. Cancel one stream and fail another; ensure each releases its permit exactly once.
5. Repeat under burst load and track active/denied counts.

**Pass criteria:** zero permit leaks across complete/error/cancel; rejected requests never invoke the model.

### Exercise C — Two Requests on the Same Conversation

1. Create conversation A with initial history.
2. Send two turns on A nearly simultaneously through a fake model whose completion order you control.
3. Inspect history and demonstrate the risk of A2/A3 both generating against stale history.
4. Add a per-conversation gate to reject or queue the second turn.
5. Repeat with two distinct IDs to ensure they still run concurrently.

**Pass criteria:** enforce turn order per policy without serializing the entire system.

### Exercise D — Stream Cancellation and Memory State Integrity

1. Enable a version-appropriate Memory Advisor with a test `ChatMemoryRepository`.
2. Start a multi-chunk stream and cancel after the first chunk.
3. Read `ChatMemory.get(id)` to observe whether your implementation wrote user/assistant/partial data.
4. Test complete and error outcomes and compare results.
5. Define `COMPLETED/CANCELLED/FAILED` persistence rules at the business layer and re-test.

**Pass criteria:** never mark a cancelled stream as a complete response; never double-write messages between service and Advisor.

### Exercise E — Multi-Tenant Load and Slow Readers

1. Create multiple conversations and two tenants with distinct quotas.
2. Simulate 50–100 streams using test payloads, with a subset of slow-reading clients.
3. Measure `activeStreams`, TTFT, permit hold duration, queue depths, heap, and cancel rates.
4. Add bounded buffers/timeouts and observe behavior when limits trip.
5. Have one tenant exceed its quota and verify the other tenant continues receiving service; repeat across two instances if available.

**Pass criteria:** verifiable global/tenant limits, clean overload handling, and zero cross-tenant/message mixing.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Returning `Flux` means everything is non-blocking." | Advisors, repositories, SDKs, or custom code may still block |
| "`boundedElastic` guarantees infinite load capacity." | It has thread/queue bounds; admission control is still required |
| "`parallel` fits JDBC because it has multiple threads." | It targets CPU-bound work; never block it with I/O |
| "`publishOn` at the end moves upstream DB queries." | It affects downstream only, not blocking calls already executed earlier |
| "One stream needs one dedicated thread." | Non-blocking I/O serves many streams across a few event-loop threads |
| "Unbounded `onBackpressureBuffer` is safer." | Buffers can grow RAM without bound |
| "`limitRate` limits concurrent streaming users." | It regulates element demand, not request admission |
| "`timeout(30s)` always caps the entire stream at 30s." | It bounds inter-signal gaps, not total duration |
| "Client cancel means the LLM incurred zero cost." | Provider may have already generated tokens or invoked tools |
| "Displayed answer means history committed." | Must check memory write timing and verify via readback |
| "An in-JVM Semaphore limits the whole cluster." | Limits only one instance unless coordinated across nodes |
| "Two concurrent streams on one conversation are safe because of the DB." | Both can read stale history or overwrite each other |
| "Moderating after streaming stops users from seeing bad output." | Already-emitted chunks cannot be recalled |
| "Changing schedulers fixes every memory bug." | Still need idempotency, ordering, TTLs, authorization, and turn state |

## 18. Self-Check Questions

1. How do a scheduler, a bulkhead, and a rate limit differ in responsibility?
2. Why is running blocking JDBC/JPA on Reactor Netty's event loop risky?
3. When should you pick `Schedulers.boundedElastic()` vs. `Schedulers.parallel()`?
4. How do `subscribeOn(...)` and `publishOn(...)` differ for upstream vs. downstream?
5. Why doesn't placing `publishOn(boundedElastic())` at the end of a stream fix a blocking Memory Advisor?
6. At 12 requests/second and 25 seconds average stream duration, how do you estimate in-flight streams?
7. Why can an unbounded `onBackpressureBuffer()` exhaust RAM?
8. Why doesn't Reactor backpressure necessarily throttle a model provider's token generation rate?
9. Across what span should a capacity permit be held, and on which signals must it be released?
10. Why is a local semaphore insufficient to cap streams across multiple instances?
11. In what ways can two concurrent streaming turns with the same `conversationId` corrupt memory?
12. Why must conversation status be re-checked before commit, especially during deletion?
13. What distinguishes a completed stream, emitted model tokens, and committed history?
14. Why may `Flux.timeout(Duration)` fail to cap the total runtime of a steadily emitting stream?
15. Should a mid-stream cancelled assistant reply be saved as a complete answer? Who decides?
16. Why shouldn't a frontend auto-retry a turn with side-effecting tools without a `turnId`/idempotency?
17. When pairing `VectorStore` with memory, along which paths must you bound load and protect data?
18. Which metrics would you inspect to distinguish scheduler saturation, slow databases, and slow provider time-to-first-token?

**Key takeaway:** to operate many concurrent streaming conversations in Spring AI, first identify **which segments truly block** and choose the right scheduler; next enforce limits on **active stream count**, per-tenant quotas, and concurrent turns per `conversationId`. Reactor helps orchestrate publishers and cancellation, yet does not replace bulkheads, idempotency, or memory transactions. Consider a turn finished only when business state and `ChatMemoryRepository` match your policy; enforce retrieval permissions, control model costs, and verify complete/error/cancel handling across all load tests.
