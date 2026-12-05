# Managing Per-Request State Instead of Shared Mutable Fields

## 1. Problem: Two Concurrent Users, One Advisor Accidentally Mixes Data

Suppose an application has a single `ChatClient` serving multiple Spring AI learners. User A asks about `ChatMemory` in conversation A; nearly simultaneously, User B asks about Vector Store in conversation B. The application registers a custom Advisor to measure latency, retrieve documents, and attach the conversation ID to the result.

If the Advisor holds `currentConversationId`, `startTime`, or `lastRetrievedDocuments` in **mutable fields of a shared object**, the two calls can overwrite each other's state. Turn A may receive B's metrics; worse, B's documents could leak into A's prompt. This bug rarely surfaces in sequential tests yet appears when the app serves concurrent requests, runs a `Flux` across threads, or uses tool calling.

This lesson belongs to the **Advisor Customization** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module teaches managing conversation context using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; combining message windows and Vector Stores; while controlling privacy, cost, and consistency. The direct theme here is that **state belonging to a single call must travel with that call**, never residing in variables shared across all calls.

### After This Lesson, You Will Be Able To

1. Classify **configuration**, **per-call**, **per-subscription**, **per-tool-round**, and **multi-turn conversation** state.
2. Explain why custom Advisors must generally be **stateless** and safe under concurrent calls to a single instance.
3. Use `ChatClientRequest.context()`, `ChatClientResponse.context()`, and `mutate().context(...).build()` per Spring AI 2.1.
4. Pass metadata through the Advisor chain without storing per-request data in mutable fields.
5. Write synchronous and streaming Advisors with isolated state, even when a `Flux` has multiple subscriptions.
6. Understand context boundaries with `ToolCallingAdvisor`, Session Memory, and retries.
7. Design tests for concurrency, tenant isolation, state lifecycles, and observability.

## 2. Classifying State by Lifecycle

Not every kind of state belongs in the same place. Before adding a variable to an Advisor, ask: “What does this variable **belong to, when is it created, and when does it end**?”

| State category | Example | Appropriate storage | Lifetime |
| --- | --- | --- | --- |
| **Advisor configuration** | `order`, safe templates, metric names | `private final` fields, immutable bean config | Advisor lifecycle |
| **Per ChatClient call** | Start timestamp, trace ID, retrieval results for current turn | Local variables + `ChatClientRequest.context()` | Single `.call()` |
| **Per streaming subscription** | Subscribe time, chunk counter, cancel state | Local variables **inside `Flux.defer(...)`** | Single subscription |
| **Per tool/recursive Advisor round** | Round number, context for one model call | Round context / local variables in orchestrator | Single downstream round |
| **Single turn with multiple model rounds** | Pending tool-call IDs, total usage, executed results | Orchestrator / Session event log with clear boundaries | Single turn |
| **Multiple turns of a conversation** | History, summary, memory window | `ChatMemory` / `SessionRepository` / transcript DB | Multiple requests |
| **Cross-conversation user profile** | Verified preferences, permissions, retention | Controlled business/profile store | Per product policy |
| **Durable business state** | Orders, access rights, idempotency keys | Authoritative database/system | Per business rules |

**Important distinction:** “per HTTP request” does not necessarily equal “per ChatClient call”. One HTTP request can call the model multiple times; one `Flux` can be subscribed to multiple times; one `ChatClient.call()` can trigger multiple **model rounds** via tool calling. Pick scope based on the **execution unit** you need to isolate, not merely by class name.

### 2.1. A Concise Design Principle

> **Per-call state lives in local variables or call context; state that must survive across turns belongs in managed, permission-checked storage; shared Advisor configuration should be immutable.**

`ChatClient` and Advisors registered in `defaultAdvisors(...)` are typically reused across many requests, so keeping user A's metadata in an Advisor field is unsafe.

## 3. Anti-Pattern: Mutable Fields Turn an Advisor into a Shared Data Store

The code below is **intentionally wrong**:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class UnsafeAuditAdvisor implements CallAdvisor {

    // WRONG: one instance can serve hundreds of concurrent requests.
    private String currentConversationId;
    private long startedNanos;

    @Override
    public String getName() {
        return "UnsafeAuditAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        currentConversationId =
            (String) request.context().get("conversationId");
        startedNanos = System.nanoTime();

        ChatClientResponse response = chain.nextCall(request);

        long elapsed = System.nanoTime() - startedNanos;
        System.out.printf("conversation=%s elapsed=%d%n",
            currentConversationId, elapsed);

        return response;
    }
}
```

### 3.1. Possible Race Condition

```text
Time            Thread A / conversation A          Thread B / conversation B
----------------------------------------------------------------------------
t1              currentConversationId = A
t2              startedNanos = 1,000
t3              nextCall(A) awaits model
t4                                                    currentConversationId = B
t5                                                    startedNanos = 2,000
t6                                                    nextCall(B) awaits model
t7              response A returns
t8              reads currentConversationId = B
t9              elapsed A computed from startedNanos = 2,000
t10             wrong log: conversation B + A's elapsed time
```

With RAG retrieval, if the field holds `lastDocuments` instead of a timestamp, the consequence can be **leaking document B into A's prompt**, not just skewed metrics.

### 3.2. Fixes That Miss the Root Cause

- Adding `volatile` to the field: only makes reads/writes more likely to observe recent values; it **does not isolate per request** and cannot keep multiple fields consistent as a unit.
- Using `AtomicReference<String>`: atomic assignment, yet **still a single shared memory slot** across all users.
- Marking the entire `adviseCall` `synchronized`: prevents overwrites yet **serializes all requests**, holds a lock while waiting on the LLM, degrades throughput, and invites bottlenecks.
- Declaring the Advisor `@RequestScope`: ties bean lifecycle to HTTP requests, yet **does not cover background calls, multi-round calls, streams, or subscriptions**; adds needless complexity.
- Using only `ThreadLocal`: with Reactor, `publishOn`, `subscribeOn`, or async callbacks, execution can hop threads; pool threads are also reused for other users.

**Right solution:** keep the Advisor free of per-call state in fields. Use local variables, context traveling with request/response, or durable storage when state must outlive a single call.

## 4. Spring AI 2.1: Both Request and Response Carry Their Own Context

Core APIs:

| Type | Package | Key data |
| --- | --- | --- |
| `CallAdvisor`, `CallAdvisorChain` | `org.springframework.ai.chat.client.advisor.api` | Synchronous Advisor chain |
| `StreamAdvisor`, `StreamAdvisorChain` | `org.springframework.ai.chat.client.advisor.api` | Streaming Advisor chain |
| `ChatClientRequest` | `org.springframework.ai.chat.client` | `Prompt` and `Map<String, Object> context` |
| `ChatClientResponse` | `org.springframework.ai.chat.client` | `ChatResponse` and context |
| `BaseAdvisor` | `org.springframework.ai.chat.client.advisor.api` | `before(...)`/`after(...)` pattern for both call/stream |

**Import note:** `ChatClientRequest` and `ChatClientResponse` reside in `org.springframework.ai.chat.client`, not in `...advisor.api`. Advisor interfaces reside in `...advisor.api`.

The two records simplified:

```java
public record ChatClientRequest(
    Prompt prompt,
    Map<String, Object> context) {}

public record ChatClientResponse(
    ChatResponse chatResponse,
    Map<String, Object> context) {}
```

These are **explanatory signature sketches**, not source code redefining the classes; the real APIs include nullability annotations and builders. The accessors you can use are:

```java
request.prompt();
request.context();

response.chatResponse();
response.context();
```

Context is **advisor context**, not message content automatically seen by the model. An Advisor can copy context data into the prompt if designed to do so, yet calling `request.context().get(...)` by itself does not place that data into `SystemMessage`.

### 4.1. When Is Context Created?

When you call:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new ScopedDurationAdvisor())
    .build();

String answer = client.prompt()
    .user("Explain ChatMemory.")
    .advisors(a -> a.param(
        ScopedDurationAdvisor.TRACE_TAG,
        "lesson-request-123"))
    .call()
    .content();
```

`.advisors(a -> a.param(key, value))` injects **parameters for that call** into context. Another request using the same client **does not inherit the previous turn's trace tag**.

### 4.2. Context Is Structurally Immutable at the Map Level

Do not update it like this:

```java
// WRONG: never assume the API-returned map allows direct put.
request.context().put("com.example.started", System.nanoTime());
```

Spring AI provides a builder to create a modified copy of the request:

```java
ChatClientRequest changed = request.mutate()
    .context("com.example.started", System.nanoTime())
    .build();

return chain.nextCall(changed);
```

Likewise for the response:

```java
ChatClientResponse changedResponse = response.mutate()
    .context("com.example.elapsedMs", 250L)
    .build();
```

**Map-level immutability does not imply deep immutability.** If you place a mutable `ArrayList<Document>` into context, another Advisor can still mutate that list. Prefer `String`, `Long`, immutable `record` types, or `List.copyOf(...)` for safe metadata; never pass references to mutable request/session objects that could be altered arbitrarily.

## 5. Standard Example: Synchronous Advisor Using Locals and Context

The example below measures downstream duration and returns `elapsedMs` in `ChatClientResponse.context()`. It stores no per-user data in any Advisor field.

```java
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.core.Ordered;

public final class ScopedDurationAdvisor implements CallAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(ScopedDurationAdvisor.class);

    // Fixed, namespaced keys to avoid colliding with other Advisors.
    public static final String TRACE_TAG =
        ScopedDurationAdvisor.class.getName() + ".traceTag";
    public static final String ELAPSED_MS =
        ScopedDurationAdvisor.class.getName() + ".elapsedMs";

    private static final String START_NANOS =
        ScopedDurationAdvisor.class.getName() + ".startedNanos";

    @Override
    public String getName() {
        return "ScopedDurationAdvisor";
    }

    @Override
    public int getOrder() {
        // Place before tool loop to time the full ChatClient call.
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();

        ChatClientRequest scoped = request.mutate()
            .context(START_NANOS, started)
            .build();

        try {
            ChatClientResponse result = chain.nextCall(scoped);

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

            // Inspect request-scoped value in context.
            Object traceTag = result.context().get(TRACE_TAG);

            log.info("advisor={} hasTraceTag={} elapsedMs={}",
                getName(), traceTag != null, elapsedMs);

            // Attach measurement without storing it in an Advisor field.
            return result.mutate()
                .context(ELAPSED_MS, elapsedMs)
                .build();
        }
        catch (RuntimeException ex) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
            log.warn("advisor={} failed elapsedMs={}",
                getName(), elapsedMs);
            throw ex;
        }
    }
}
```

### 5.1. How to Call and Read the Result

```java
import org.springframework.ai.chat.client.ChatClientResponse;

ChatClientResponse full = client.prompt()
    .user("Recap the Advisor chain lesson.")
    .advisors(a -> a.param(
        ScopedDurationAdvisor.TRACE_TAG, "trace-abc"))
    .call()
    .chatClientResponse();

Object duration = full.context()
    .get(ScopedDurationAdvisor.ELAPSED_MS);

if (duration instanceof Long millis) {
    System.out.println("Downstream duration (ms): " + millis);
}
```

**Choose `.chatClientResponse()` if the caller needs context.** `.call().content()` returns only text; never invoke `.chatResponse()` or `.chatClientResponse()` again on the same response spec just to inspect metadata, because each terminal method can trigger another execution.

### 5.2. Why Is This Example Safer?

- Fields are `static final` or absent; there are no shared `currentRequest`, `currentUser`, or `lastElapsed`.
- `started` is a local variable: each invocation gets its own copy, even when one Advisor instance runs across multiple threads.
- `request.mutate().context(...)` produces a fresh request carrying that invocation's state.
- `result.mutate().context(...)` attaches measurements to that invocation's exact response.
- `try/catch` logs the failure and **rethrows**, never swallowing exceptions from Memory Advisor/Vector Store.
- Logs contain only safe metadata, never raw prompts, API keys, or retrieved content.

Note that the measurement includes everything **after the Advisor by order**: if the tool loop and Memory Advisor sit downstream, latency includes model/tool rounds and memory reads/writes. Do not label it “pure ChatModel time” when its actual scope is wider.

## 6. Sharing State Between Two Advisors via Context

The logic creating metadata and the logic reading it do not always live in the same Advisor. One Advisor placed early on the request path and another placed near the model can record technical observations and let results flow back up.

```text
ChatClientRequest (traceTag=abc)
   │
   ▼
Advisor A (order=100): puts startedNanos into request.context
   │
   ▼
Advisor B (order=200): reads startedNanos, attaches retrieval metadata
   │
   ▼
Chat Model
   │
   ▼
Advisor B (response): adds per-turn metadata
   │
   ▼
Advisor A (response): reads context + computes duration
   │
   ▼
ChatClientResponse
```

### 6.1. Writing Keys with a Namespace

```java
public final class AdvisorKeys {
    private AdvisorKeys() {}

    public static final String RETRIEVED_SOURCE_IDS =
        "com.example.ai.advisor.retrieval.sourceIds";

    public static final String REQUEST_KIND =
        "com.example.ai.advisor.requestKind";
}
```

Avoid overly generic keys such as `"id"`, `"docs"`, or `"started"` because another Advisor might pick the same key. Constant keys should be namespaced by class or organization. When integrating third-party plugins/Advisors, read the key contract defined by the library instead of inventing similar-looking keys and expecting support.

### 6.2. Passing Only Appropriate Information

For example, an Advisor that retrieved three documents from a Vector Store can pass a **list of source IDs** down the chain:

```java
import java.util.List;

List<String> sourceIds = documents.stream()
    .map(Document::getId)
    .filter(java.util.Objects::nonNull)
    .toList();

ChatClientRequest nextRequest = request.mutate()
    .context(AdvisorKeys.RETRIEVED_SOURCE_IDS,
        List.copyOf(sourceIds))
    .build();

return chain.nextCall(nextRequest);
```

This snippet is **part of a custom Advisor**, assuming `documents` were retrieved **after tenant permission checks**. It does not imply a `Document` is automatically authorized for external display.

When callers need RAG sources, map them to a DTO containing only publicly allowed fields. Never return raw `response.context()` because the map may hold internal parameters or objects with sensitive data.

### 6.3. The Response Path Can Also Enrich Context

```java
ChatClientResponse downstream = chain.nextCall(request);

ChatClientResponse enriched = downstream.mutate()
    .context("com.example.ai.advisor.qualityChecked", true)
    .build();

return enriched;
```

In this code, `qualityChecked=true` should only be set when **the application has genuinely executed the check step**. Never set a “verified” flag just because the model claimed its answer is correct. Security/authorization status must be confirmed by an authoritative system.

## 7. Context Is Not ChatMemory and Does Not Persist Across Turns

A common mistake is thinking that because context travels along the Advisor chain, it becomes long-term memory.

```mermaid
flowchart LR
    A["Call 1: request.context"] --> B["Advisor chain 1"]
    B --> C["response.context of call 1"]
    D["Call 2: new request.context"] --> E["Advisor chain 2"]
    C -. "Not auto-copied" .-> D
    F[("ChatMemory / SessionRepository")] <--> B
    F <--> E
```

**Per-call context** fits timing, trace metadata, retrieval choices, or transient state. Once `.call()` finishes, that context is not automatically persisted for the next `.call()`.

| What needs to be remembered? | What to use? |
| --- | --- |
| When did the current turn start? | Local variable/context |
| Which `traceTag` is this turn using? | Context, correlation ID |
| User/assistant messages from yesterday | `ChatMemoryRepository`/Session event log |
| Messages selected into the prompt window | `ChatMemory`/Session active view |
| Verified long-term preferences | Profile memory with explicit permissions and lifecycle |
| Similar memory snippets from past chats | Vector Store with source/tenant filtering |
| Idempotency across HTTP retries or tool re-runs | Durable store outside context |
| Tool approval state across server restarts | Durable workflow/session/event store |

### 7.1. With `MessageChatMemoryAdvisor`

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new ScopedDurationAdvisor(),
        MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();

String answer = chatClient.prompt()
    .user("What topic am I studying?")
    .advisors(a -> a
        .param(ChatMemory.CONVERSATION_ID, verifiedConversationId)
        .param(ScopedDurationAdvisor.TRACE_TAG, safeTraceTag))
    .call()
    .content();
```

`verifiedConversationId` must pass ownership checks on the backend. Putting `ChatMemory.CONVERSATION_ID` into Advisor context **does not grant permission** to access history. `ScopedDurationAdvisor` reads the trace tag for the current turn; `MessageChatMemoryAdvisor` reads the conversation ID to load/save conversation history. The two keys serve separate roles.

**Version note:** `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked deprecated starting in Spring AI 2.1.0, replaced by Session Memory; this example remains helpful when maintaining existing code.

### 7.2. With `SessionAdvisors` in Spring AI 2.1

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new ScopedDurationAdvisor())
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build())
    .build();

String answer = client.prompt()
    .user("What did I ask in the previous turn?")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .advisors(a -> a.param(
        ScopedDurationAdvisor.TRACE_TAG, safeTraceTag))
    .call()
    .content();
```

Session Memory stores conversation events in `SessionRepository` and builds an active view; request context only carries the session ID and metadata for **the current execution turn**. Never bind the event log/`SessionService` to a static mutable Advisor field or let all users share an access key without permission checks.

## 8. Streaming: State Must Belong to Each Subscription

In Reactor, `.stream()` returns `Flux<ChatClientResponse>` at the `StreamAdvisor` level. A `Flux` is typically a **cold publisher**: constructing the `Flux` object does not prove the model was called; each subscription can trigger a new execution.

If a custom `StreamAdvisor` declares:

```java
// ANTI-PATTERN: counter is a shared field across all subscribers.
private final java.util.concurrent.atomic.AtomicLong chunkCount =
    new java.util.concurrent.atomic.AtomicLong();

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    return chain.nextStream(request)
        .doOnNext(chunk -> chunkCount.incrementAndGet());
}
```

then even though `AtomicLong` is thread-safe, the counter is a **shared total across multiple requests/subscriptions**, not the chunk count of a single call. You cannot fix it by resetting `chunkCount.set(0)` at subscription time: another subscriber may already be running.

### 8.1. StreamAdvisor Example Using `Flux.defer(...)`

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public final class ScopedStreamStatsAdvisor implements StreamAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(ScopedStreamStatsAdvisor.class);

    private static final String START_KEY =
        ScopedStreamStatsAdvisor.class.getName() + ".startedNanos";

    @Override
    public String getName() {
        return "ScopedStreamStatsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        // Each subscription gets a fresh start time and counter.
        return Flux.defer(() -> {
            long started = System.nanoTime();
            AtomicLong chunks = new AtomicLong();

            ChatClientRequest scoped = request.mutate()
                .context(START_KEY, started)
                .build();

            return chain.nextStream(scoped)
                .doOnNext(chunk -> chunks.incrementAndGet())
                .doFinally(signal -> {
                    long ms = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - started);

                    // Do not print chunks, prompt, or context data.
                    log.info("advisor={} endSignal={} chunks={} elapsedMs={}",
                        getName(), signal, chunks.get(), ms);
                });
        });
    }
}
```

**Safety properties:** `started` and `chunks` are created **inside `Flux.defer(...)`**, so each subscription receives its own objects. The Advisor holds only a logger and constant keys; one instance can safely serve many streams.

### 8.2. Do Not Equate All Terminal Signals

- `SignalType.ON_COMPLETE`: the observed publisher completed normally.
- `SignalType.ON_ERROR`: the publisher errored.
- `SignalType.CANCEL`: the subscriber stopped receiving, e.g., SSE client disconnected or `take(n)` stopped early.
- `doFinally` runs in all three cases, so **never** treat every run of this callback as “complete answer”.
- Seeing `onNext` chunks alone does not prove a complete assistant message was saved in the Memory Advisor.

`ScopedStreamStatsAdvisor` only measures the lifecycle of **the publisher at its observation point**. To verify memory was committed, read the repository/session log after normal completion per the Memory Advisor's contract; never use duration logs as proof of persistence.

### 8.3. Why Not Just Use `ThreadLocal`?

A pipeline can switch threads:

```java
return chain.nextStream(request)
    .publishOn(reactor.core.scheduler.Schedulers.boundedElastic())
    .map(response -> {
        // Never assume HTTP-thread ThreadLocals still exist here.
        return response;
    });
```

`ThreadLocal` binds data to a **thread**, not to a subscription. When Reactor or a scheduler switches threads, it can vanish; on a thread pool, uncleaned values risk leaking across requests. Use Spring AI's advisor context for Advisor metadata; when Reactor `Context` is needed, pass/read it using Reactor APIs and verify library bridging rather than assuming the two contexts are the same.

### 8.4. `BaseAdvisor` and Streamed Chunks

`BaseAdvisor` provides `before(...)`/`after(...)` usable for both `call()` and `stream()`, fitting simple request/response inspection or transformation. Yet in streaming, responses arrive across **multiple chunks**. If the goal is “measure **once** when the entire stream ends”, do not rely on `after(...)` always firing once: use `StreamAdvisor` with lifecycle signals or a response aggregator built for streaming.

If a complete assistant response is needed, `ChatClientMessageAggregator` can aggregate the stream to observe a final response, while avoiding calling `block()` on a `Flux` inside a reactive pipeline. Note that an aggregator is not the right place to arbitrarily edit chunks already being streamed downstream.

## 9. Multiple Tool Rounds: Each Round May Have Its Own Context

A single `ChatClient.call()` can cause multiple model calls if `ToolCallingAdvisor` executes tools and continues the conversation. In Spring AI 2.1, some Advisors sit **inside** the tool loop and can run on every model round.

```text
Custom Advisor (small order, runs outside loop)
  ├─ Initialize trace for the ChatClient turn
  │
  └─ ToolCallingAdvisor
       ├─ Round 1: Inner Advisor + Model → tool call
       ├─ Round 2: Inner Advisor + Model → tool call
       └─ Round 3: Inner Advisor + Model → final
  │
  └─ Finish outer-layer trace
```

**Important point:** context added by an inner Advisor in **round 1** should only be considered data for that round. A recursive Advisor constructs requests for subsequent rounds; **a new key from round 1 is not guaranteed to carry into round 2**.

### 9.1. Choosing Order by Goal

| Goal | Where to place the Advisor? | What to verify |
| --- | --- | --- |
| Measure once for the **entire ChatClient call** | Before `ToolCallingAdvisor`, smaller order | Includes tool rounds and downstream Advisors |
| Observe **every model round** | After `ToolCallingAdvisor`, larger order | May receive prompts ending with tool results, not user text |
| Enforce limits across the **entire turn** | Outside loop + orchestrator state with matching scope | No repeated side effects |
| Inspect/transform each model response | Inside loop | Distinguish intermediate tool-call responses from final assistant |
| Write durable events | Session repository/workflow DB | No duplicates on retries, restarts, or repeated callbacks |

`ToolCallingAdvisor.DEFAULT_ORDER` in 2.1 sits around `Ordered.HIGHEST_PRECEDENCE + 300`. With multiple recursive advisors, an Advisor placed even deeper can execute even more times.

### 9.2. Why Can `getLastUserMessage()` Mislead You?

In the first round, the request likely contains the user's question. In the next round, however, the request may end with a `ToolResponseMessage` and have no new user message. A custom Advisor that always reads `request.prompt().getUserMessage().getText()` assuming it is the current request can behave incorrectly.

Define clearly when you need **the turn's original question**. If it must be known across rounds, obtain it from orchestrator state outside the loop with an explicit contract or from sourced messages stored in the session; never store a mutable `lastUserQuestion` field on the Advisor.

### 9.3. Retries and Side Effects

Per-call context does not survive HTTP retries, server restarts, or multiple model rounds unless the application deliberately propagates it. Therefore:

- Use a `requestId`/idempotency key in a **durable store** for sending emails, payments, orders, or data deletion.
- Never use `context.put("alreadySent", true)` as the sole guard against executing a tool twice.
- When a custom recursive Advisor uses `CallAdvisorChain.copy(this)`, set round limits, aggregate usage, and distinguish round-scoped vs. turn-scoped state.
- With Session Memory 2.1, the event log manages tool calls/results and the active view; context does not replace the event log.

## 10. Context with Mutable Values Inside Can Still Race

A map that forbids direct `put` does not guarantee its **values** are safe to share. Consider:

```java
// ANTI-PATTERN: the object placed in context is still mutable.
List<String> sharedSourceIds = new ArrayList<>();

ChatClientRequest scoped = request.mutate()
    .context("com.example.sourceIds", sharedSourceIds)
    .build();

// Elsewhere:
sharedSourceIds.add("document-owned-by-another-request");
```

If that value is held in a singleton field or reused across requests, data still bleeds across calls. `Map<String, Object>` does not automatically deep-copy objects.

### 10.1. Prefer Immutable Snapshots

```java
List<String> stableSourceIds = List.copyOf(sourceIds);

ChatClientRequest scoped = request.mutate()
    .context(AdvisorKeys.RETRIEVED_SOURCE_IDS, stableSourceIds)
    .build();
```

For multi-attribute metadata, use a `record`:

```java
public record RetrievalAudit(
    String verifiedTenantId,
    String queryCategory,
    List<String> sourceIds
) {
    public RetrievalAudit {
        sourceIds = List.copyOf(sourceIds);
    }
}
```

A `record` prevents setter mutations, though if a component still points to a mutable list, copy it as above. Never stuff `DataSource`, `HttpServletRequest`, user credentials, access tokens, connections, or lifecycle-managed objects into context merely for convenience in another Advisor.

### 10.2. When to Use `ConcurrentHashMap`?

Only when you **genuinely need a registry outliving a single request**, such as in-flight background tasks awaiting cancellation, and you implement size caps, TTL, cleanup, authorization, and stable IDs. At that point it is a dedicated **subsystem**, not a default solution for Advisor state. Across multiple JVMs/pods, `ConcurrentHashMap` does not share state across instances; use durable/distributed storage per product requirements.

## 11. Protecting Privacy and Per-Request Metadata

Context can hold `tenantId`, `conversationId`, `sessionId`, trace IDs, and retrieval metadata. Yet **putting a value into context does not mean that value was authenticated**.

### 11.1. Safe Workflow

```mermaid
sequenceDiagram
    participant U as Client
    participant B as Backend service
    participant A as ChatClient + Advisors
    participant R as Memory/Vector Store
    participant M as Chat Model
    U->>B: question + appConversationId
    B->>B: Authenticate principal / check conversation access
    B->>A: question + verifiedConversationId + safeTraceTag
    A->>R: Access by verified tenant and conversation
    R-->>A: Properly scoped data
    A->>M: Prompt with authorized context
    M-->>A: ChatResponse
    A-->>B: Content + internal context metadata
    B-->>U: DTO containing only display-permitted fields
```

`.advisors(a -> a.param(...))` is a parameter-passing mechanism; it **does not authenticate principals**, does not stop users from forging IDs, and does not guarantee Vector Store tenant filtering.

### 11.2. What Should Never Enter Context/Logs

| Data type | Problem | How to handle |
| --- | --- | --- |
| API keys/access tokens | Can leak via debug/logs/exceptions | Keep in secret manager and protected services |
| Verbatim prompts/conversations | Often contain PII and sensitive content | Log minimal metrics; if logging text, enforce access/retention |
| Full `List<Document>` | May include internal unauthorized content | Keep only verified IDs, minimize |
| `tenantId` taken from model output | Model is vulnerable to prompt injection | Derive from authenticated principal |
| Unbounded trace tags | High cardinality and accidental ID exposure | Generate correlation IDs server-side with format rules |
| Tool results with side effects | Not harmless transient state | Persist events/transactions with idempotency |

Never use `request.toString()` or `response.toString()` to log whole records in production: those representations can expose prompts, context, and related data.

### 11.3. Deleting a Conversation While a Turn Is Still Running

If a user deletes conversation A at the exact moment an Advisor is retrieving or awaiting the model, **turn A's context still resides in RAM**. When the late response arrives, the app must not automatically write memory and “resurrect” deleted data.

Use durable states `ACTIVE/DELETING/DELETED`, check before appending to Session/ChatMemory/Vector Store, allow at most one active turn per policy, and reconcile in-flight tasks. A boolean in context cannot enforce deletion across multiple instances.

## 12. Observability/Metrics: Avoid Confusing Total Counts with Per-Turn Status

A measurement Advisor should answer clearly:

- **Which call?** controlled correlation/request ID.
- **Which scope?** entire `ChatClient.call()` vs. single model round.
- **How did it end?** success, error, cancel.
- **Token count and model rounds?** taken from properly scoped usage/observability.
- **Was memory saved?** verified from repository/session events, never inferred from `doFinally`.
- **Which failure?** model/provider, vector search, DB, timeout, or access denied.

### 12.1. Differentiation Table

| Counter/metric | Scope | How to interpret |
| --- | --- | --- |
| `requestDurationMs` | One `ChatClient` call | Includes downstream Advisors and tool rounds if wrapped |
| `roundDurationMs` | One model round | Can occur multiple times within one `ChatClient` call |
| `streamChunkCount` | One subscription | Not equivalent to tokens or model call count |
| `memoryMessagesWritten` | One repository/session write | Affected by filters, window eviction, write errors |
| `retrievedDocumentCount` | One Vector Store query | Does not guarantee every document is accurate or authorized |
| `tokenUsage` | Response per provider/Spring AI contract | Must account for usage across rounds, caching, output |
| `errorCount` | Specific branch | Must clarify whether errors are caught/translated |

Some metrics may already be supplied by the framework via Micrometer Observation. You do not always need a custom Advisor just to recreate existing spans/timers; cross-check first to avoid double-counting nested span durations.

### 12.2. Never Use `getName()` as a Per-Request ID Label

`getName()` should be a **fixed, class-distinguishing Advisor name**. Returning a user ID or trace ID from `getName()` creates high-cardinality span/metric names, hinders observability, and risks leaking info. Attach safe observability attributes via proper channels; never assume context can be dumped straight into telemetry.

## 13. Unit Testing: Verify Context Propagation and Absence of Field Overwrites

Example using Mockito and JUnit 5, **without calling a real Chat Model**. A mocked `CallAdvisorChain` returns a `ChatClientResponse` carrying the context of the request it received, verifying that context propagates and the response gains duration metadata.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

class ScopedDurationAdvisorTest {

    @Test
    void contextIsPerInvocationAndForwarded() {
        ScopedDurationAdvisor advisor = new ScopedDurationAdvisor();
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        when(chain.nextCall(any(ChatClientRequest.class)))
            .thenAnswer(invocation -> {
                ChatClientRequest received = invocation.getArgument(0);
                return new ChatClientResponse(null, received.context());
            });

        ChatClientRequest request = new ChatClientRequest(
            new Prompt("Explain memory."),
            Map.of(ScopedDurationAdvisor.TRACE_TAG, "trace-A")
        );

        ChatClientResponse response =
            advisor.adviseCall(request, chain);

        assertEquals("trace-A",
            response.context().get(ScopedDurationAdvisor.TRACE_TAG));
        assertTrue(response.context()
            .get(ScopedDurationAdvisor.ELAPSED_MS) instanceof Long);

        // Caller's original context does not get the timing key added.
        assertFalse(request.context()
            .containsKey(ScopedDurationAdvisor.ELAPSED_MS));

        verify(chain, times(1)).nextCall(any(ChatClientRequest.class));
    }
}
```

Test expectation: the downstream callback receives a request containing `startedNanos`, the returned response keeps `traceTag` and gains `elapsedMs`, and the original input `request` is not mutated in place.

### 13.1. Testing That Errors Propagate Outward

```java
@Test
void rethrowsDownstreamFailure() {
    ScopedDurationAdvisor advisor = new ScopedDurationAdvisor();
    CallAdvisorChain chain = mock(CallAdvisorChain.class);

    when(chain.nextCall(any(ChatClientRequest.class)))
        .thenThrow(new IllegalStateException("DB unavailable"));

    ChatClientRequest request = new ChatClientRequest(
        new Prompt("Hello"), Map.of());

    assertThrows(IllegalStateException.class,
        () -> advisor.adviseCall(request, chain));
}
```

This is an example test method inside a test class using the Mockito/JUnit imports above. Never swallow exceptions and return a fake “success” reply when memory writes or permission checks fail.

## 14. Concurrency Testing: Intentionally Overlapping Two Calls

A unit test calling A and then B sequentially cannot catch mutable-field bugs. You must simulate **overlap** where both invocations are inside `chain.nextCall(...)` simultaneously.

### 14.1. Scenario Using CountDownLatch

```text
1. Use the SAME ScopedDurationAdvisor instance.
2. Create request A with traceTag=A, request B with traceTag=B.
3. Two threads start adviseCall nearly simultaneously.
4. Fake chain blocks until both requests have entered nextCall.
5. Let both threads proceed and return responses with their respective contexts.
6. Verify result A retains tag A and result B retains tag B.
7. Repeat with UnsafeAuditAdvisor to observe shared-field overwrites.
```

### 14.2. Deterministic Concurrency Test Example

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.Map;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

class ScopedDurationConcurrencyTest {

    @Test
    void concurrentCallsKeepTheirOwnContext() throws Exception {
        var advisor = new ScopedDurationAdvisor();
        var bothInsideChain = new CountDownLatch(2);

        CallAdvisorChain fakeChain = mock(CallAdvisorChain.class);
        when(fakeChain.nextCall(any(ChatClientRequest.class)))
            .thenAnswer(invocation -> {
                ChatClientRequest received = invocation.getArgument(0);
                bothInsideChain.countDown();

                if (!bothInsideChain.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test did not overlap");
                }

                return new ChatClientResponse(null, received.context());
            });

        ChatClientRequest a = new ChatClientRequest(
            new Prompt("Question A"),
            Map.of(ScopedDurationAdvisor.TRACE_TAG, "A"));
        ChatClientRequest b = new ChatClientRequest(
            new Prompt("Question B"),
            Map.of(ScopedDurationAdvisor.TRACE_TAG, "B"));

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<ChatClientResponse> fA =
                CompletableFuture.supplyAsync(
                    () -> advisor.adviseCall(a, fakeChain), executor);
            CompletableFuture<ChatClientResponse> fB =
                CompletableFuture.supplyAsync(
                    () -> advisor.adviseCall(b, fakeChain), executor);

            ChatClientResponse rA = fA.get(8, TimeUnit.SECONDS);
            ChatClientResponse rB = fB.get(8, TimeUnit.SECONDS);

            assertEquals("A", rA.context()
                .get(ScopedDurationAdvisor.TRACE_TAG));
            assertEquals("B", rB.context()
                .get(ScopedDurationAdvisor.TRACE_TAG));

            assertTrue(rA.context()
                .get(ScopedDurationAdvisor.ELAPSED_MS) instanceof Long);
            assertTrue(rB.context()
                .get(ScopedDurationAdvisor.ELAPSED_MS) instanceof Long);
        }
        finally {
            executor.shutdownNow();
        }
    }
}
```

This test verifies **data does not mix even when calls overlap**, rather than benchmarking throughput. In slow CI environments, adjust timeouts accordingly. For integration tests, add a fake Chat Model and inspect each request's prompt, because a unit context test does not prove the entire Memory Advisor/Vector Store is properly authorized.

### 14.3. Streaming Tests Should Verify Each Subscription

A similar scenario can use `StepVerifier` with two independent subscribers. Construct one Advisor-processed `Flux` and subscribe twice:
- Each subscription must have its own start time/chunk count.
- Both must emit their own terminal events, including when one stream cancels.
- Never claim the two subscriptions share **one model execution**; if the publisher is cold, the model may run twice.
- If side-effecting tools exist, never use double-subscription to “test” against live systems.

## 15. Regression Testing Matrix

| Scenario | How to reproduce | What to confirm |
| --- | --- | --- |
| Two concurrent `.call()`s | Overlap inside `nextCall` | Trace and elapsed stay bound to their turn |
| Immutable `request.context()` | Attempt direct `put` | Unsupported for mutation; use builder |
| Mutable value inside map | Insert `ArrayList` then mutate later | Demonstrates need for defensive copying |
| Two Advisors share key | Intentionally collide `"started"` | Key overwritten; use namespaces |
| Request omits optional key | Omit `traceTag` | Advisor handles optional metadata cleanly |
| Downstream call throws | Fake chain throws | Never swallows exception; safe logging |
| `.call().content()` | Read String response | Do not expect advisor context returned |
| `.call().chatClientResponse()` | Return full record | Carries custom metadata if chain preserves key |
| Two subscriptions | Subscribe to same cold `Flux` twice | Per-subscription state; recognize two executions |
| Streaming `cancel` | `StepVerifier.thenCancel()` | Never marked as normal completion |
| Streaming `onError` | Fake model emits error | Distinct error signal, state cleaned up |
| Multi-round tool loop | Advisor before/after loop | Invocation count matches `getOrder()` |
| Round 1 context | Add key after a recursive Advisor | Never assume it survives automatically into round 2 |
| HTTP retry | Resend same request ID | Side effects do not repeat thanks to durable idempotency |
| New turn same conversation ID | Real ChatMemory/Session | History stays accurate; transient context not reused |
| Multi-tenant | B tries using A's ID | Backend blocks before retrieval/memory |
| Delete while model still runs | Mark conversation `DELETING` | Deleted data is not written back |
| Oversized request / broad RAG | Many documents | Context holds neither unauthorized data nor over-budget content |
| Metrics cardinality | Many trace IDs | Arbitrary IDs never placed in span/Advisor names |

## 16. Typical Mistakes When Customizing Advisors

### Mistake 1 — Holding `currentConversationId` in a Field

**Consequence:** conversations A and B can mix under concurrent calls. **Fix:** read the backend-verified ID from context in each invocation; keep conversation history in an authorized store.

### Mistake 2 — Thinking `AtomicReference` Makes State Per-Request

**Consequence:** individual writes are atomic at the primitive level, yet one value is still shared. **Fix:** use local variables or context.

### Mistake 3 — Using `synchronized` to Hold a Lock Across LLM Network Calls

**Consequence:** all users queue behind one slow request. **Fix:** design statelessly; if serializing **one conversation**, use a per-conversation queue/lease rather than locking the entire Advisor.

### Mistake 4 — Writing `request.context().put(...)`

**Consequence:** map forbids direct mutation or breaks transformation contracts. **Fix:** `request.mutate().context(key,value).build()`.

### Mistake 5 — Placing a Mutable `ArrayList` into Context

**Consequence:** other code mutates data while the request is in flight. **Fix:** defensive copy/snapshot, immutable records.

### Mistake 6 — Using `ThreadLocal` to Pass IDs Across Streaming

**Consequence:** context disappears on thread switches or leaks across pool threads if cleanup is missed. **Fix:** Spring AI advisor context / properly scoped Reactor `Context`.

### Mistake 7 — Storing Per-Request State in Fields of a Singleton `@Component`

**Consequence:** isolated tests pass while production mixes data. **Fix:** final config + context, plus overlap tests.

### Mistake 8 — Assuming Previous-Round Context Exists in Every Tool Round

**Consequence:** missing state or duplicated processing across rounds. **Fix:** define order and keep orchestrator/Session state per contract.

### Mistake 9 — Using Context to Prevent a Tool Running Twice After Retry

**Consequence:** process restarts or retries lose the flag, causing duplicate tool execution. **Fix:** durable idempotency and target-system reconciliation.

### Mistake 10 — Returning Raw `ChatClientResponse.context()` to Clients

**Consequence:** leaks metadata, documents, conversation IDs, or internal data. **Fix:** map to a small DTO and verify source permissions.

### Mistake 11 — Treating `BaseAdvisor.after(...)` as a Guaranteed End-of-Stream Callback

**Consequence:** measures duration or records events inconsistently across streamed chunks. **Fix:** `StreamAdvisor` with `Flux.defer`/`doFinally` or dedicated aggregation.

### Mistake 12 — Believing an Unpredictable Trace ID Equals Access Permission

**Consequence:** cross-tenant retrieval if the backend skips verification. **Fix:** verify principal/tenant/owner before entering Advisors, filter Vector Stores, and guard tools.

## 17. Lab Exercises with Verifiable Outcomes

### Exercise A — Refactor an Unsafe Advisor to Stateless

Take `UnsafeAuditAdvisor` from section 3. Remove all mutable fields. Use a local `System.nanoTime()` and `request.mutate().context(...)` to record the start time. Run two threads simultaneously, simulating model A responding slower than B. Confirm A/B logs and contexts never mix.

**Pass criteria:** a single Advisor instance withstands concurrent calls without `synchronized` on the entire method.

### Exercise B — Passing Metadata Between Two Advisors

Create `RetrievalMetadataAdvisor` putting `List.copyOf(sourceIds)` into context. Create `DisplaySourceAdvisor` reading that key to record how many sources are permitted for display. Swap `getOrder()` values and explain why reading before the key is added finds no data.

**Pass criteria:** uses namespaced keys, stores no documents in fields, and leaks no source content.

### Exercise C — Subscription-Local Streaming

Use a `Flux` emitting three fake `ChatClientResponse` items and a `ScopedStreamStatsAdvisor`. Subscribe twice: let one complete and cancel the other after two chunks. Record `chunkCount` and `SignalType` for each subscription.

**Pass criteria:** two independent counters, never treating cancel as complete, no `ThreadLocal` needed.

### Exercise D — RAG and Multi-Tenant Authorization

Create two sets of mock documents for tenants A and B, and write an Advisor querying the Vector Store with a backend-verified tenant ID. Run two concurrent requests with similar questions and capture the prompts.

**Pass criteria:** no document B appears in request A and vice versa; no `lastDocuments` field on a singleton Advisor.

### Exercise E — Multi-Round Tools and Durable State

Register `ToolCallingAdvisor` with a read-only tool, placing one custom Advisor before and one after the tool loop. Have the model run two tool rounds and count how many times each Advisor executes. Next, simulate a duplicate request after timeout and design a durable `requestId` to prevent duplicate side effects if switched to a mutating tool.

**Pass criteria:** distinguishes one `ChatClient.call()` from multiple model calls; never relies on single-round context to decide whether an operation already ran system-wide.

### Self-Assessment

**1. Why is a singleton Advisor with a `currentUserId` field dangerous?** Because multiple concurrent requests share the same instance and can overwrite each other's values.

**2. Do `volatile` or `AtomicReference` turn a field into per-request state?** No. They do not create a separate state instance per invocation.

**3. Which API should be used to attach per-turn data?** `ChatClientRequest.mutate().context(key,value).build()`, with properly scoped values.

**4. What does `ChatClientResponse` provide that `content()` does not?** Both `ChatResponse` and the execution turn's advisor context, allowing callers to read Advisor-added metadata.

**5. Why is `Flux.defer(...)` useful in streaming?** It creates fresh state per subscription, avoiding shared counters and start timestamps.

**6. Does `SignalType.CANCEL` mean the assistant completed and saved memory?** No. Cancellation is not normal upstream completion.

**7. Does context from the first model round automatically survive into the next round?** Do not assume so; recursive Advisors may construct new requests per round.

**8. Should cross-conversation user preferences be stored in context?** No. Use a profile/business store with clear permissions and retention.

**9. Is tenant ID metadata taken from a model's answer trustworthy?** No. Derive it from authenticated identity and an authoritative backend.

**10. When is `ConcurrentHashMap` an acceptable option?** When you need an explicitly designed registry with IDs/cleanup/TTL and clear single-instance scope; never as the default for per-request state.

## 18. References

- [Spring AI 2.1 — Advisors API: `CallAdvisor`, `StreamAdvisor`, context, and ordering](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1 — `ChatClientRequest` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI 2.1 — `ChatClientRequest.Builder`: `context(...)`](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.1 — `ChatClientResponse` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI 2.1 — `BaseAdvisor` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html)
- [Spring AI 2.1 — `ChatClient.AdvisorSpec` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.AdvisorSpec.html)
- [Spring AI 2.1 — Recursive Advisors and `CallAdvisorChain.copy(this)`](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1 — ToolCallingAdvisor, tool-loop ordering, and state](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Session Memory and Session Advisors](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Project Reactor — `Flux.defer`](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html#defer-java.util.function.Supplier-)
- [Project Reactor — `doFinally` and terminal signals](https://projectreactor.io/docs/core/release/reference/coreFeatures/side-effect.html)
- [Spring Framework — `Ordered` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html)

> **Remember:** **One Advisor instance can serve many calls concurrently**, so mutable fields are never the place for `conversationId`, timestamps, document lists, or user state. For `.call()`, use **local variables and request/response context**. For `.stream()`, initialize state **inside each subscription**. For state that must survive across turns, tool rounds, retries, or restarts, use **Session/ChatMemory, repositories, or business stores with authorization and idempotency**, never a shared variable inside an Advisor.