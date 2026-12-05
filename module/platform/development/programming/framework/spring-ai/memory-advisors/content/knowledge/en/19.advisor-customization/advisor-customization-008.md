# Error Handling and Resource Cleanup in Custom Advisors

When developing with `ChatClient` in Spring AI, a custom `Advisor` may check conversation access permissions, enrich history from `ChatMemory`, call `VectorStore`, measure costs, or reject invalid requests. Yet what happens if **the model fails mid-response, the database write fails, the user cancels the stream, or a tool executes a side effect and then the connection drops**?

An implementation that works cleanly on the success path can still **leak resources**, hold a conversation lock forever, store half an answer as a complete result, or silently call the model a second time on retry. Therefore, error handling and resource cleanup are part of the **Advisor lifecycle contract**, not merely adding a `try/catch` at the end of a method.

This lesson belongs to the **Advisor Customization** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. We will compare `BaseAdvisor`, `CallAdvisor`, and `StreamAdvisor`, practice `try-with-resources` and Reactor `Flux.usingWhen`, classify errors, record completion/cancellation states, control memory/RAG/tool side effects, and design tests verifying resources are released in the proper scope.

> **Version:** examples use the `ChatClientRequest`, `ChatClientResponse`, and Advisor chain APIs of Spring AI **2.1.0**. `Flux` guidance is based on Reactor. `ChatMemory`/`MessageChatMemoryAdvisor` are deprecated as of Spring AI 2.1.0 in favor of **Session Memory**, yet resource and error principles still apply. Service types named `PermitService`, `Metrics`, or `ConversationAccessService` in this lesson are **application abstractions**, not built-in Spring AI classes.

## 1. Understanding What “an Advisor Completes” Actually Means

A normal call passes through these stages:

```mermaid
flowchart LR
    A["Controller + auth"] --> B["Outer Advisor: before"]
    B --> C["Memory / RAG / Tool Advisor"]
    C --> D["ChatModel / provider"]
    D --> E["Response returning up chain"]
    E --> F["Outer Advisor: after"]
    F --> G["Return result to caller"]
```

On the error path, however, not every box runs. For instance, if `before` throws an exception, `after` may not be invoked; if the provider errors, a normal response never appears; if the client cancels streaming, `onComplete` never fires.

| Event | Certain meaning | Do not infer |
| --- | --- | --- |
| `before(...)` runs | The Advisor began processing the request. | The model was called or a response exists. |
| `chain.nextCall(request)` returns | The rest of the chain returned a `ChatClientResponse` in synchronous mode. | All external stores/audits committed. |
| `after(...)` runs | The Advisor is processing a response along `BaseAdvisor`'s valid path. | No errors occurred in tools/repository, or the browser received the result. |
| `Flux.onNext` | An element passed through the publisher at the observation point. | The browser rendered it or the assistant message was saved. |
| `Flux.onComplete` | The publisher finished normally at the observation point. | All asynchronous cleanup in other systems has finished. |
| `Flux.onError` | The stream terminated with an error. | No side effects were previously committed. |
| `Flux.CANCEL` | The subscriber cancelled the subscription. | The model, tools, and all backend operations immediately halted. |

**Takeaway:** distinguish **request received**, **model finished generating**, **memory data persisted**, **client received result**, and **resources released**. These are distinct states.

## 2. Inventory Resources Before Writing Code

Not every object appearing inside an Advisor should be `close()`d.

| Resource type | Typical ownership scope | Who closes or releases? |
| --- | --- | --- |
| `ChatModel`, `ChatClient`, `VectorStore` beans | Application-wide; shared across requests. | Spring container / bean lifecycle config; **never close per request**. |
| `DataSource`, HTTP connection pool, embedding client | Application-wide shared. | Framework/pool manages lifecycle. |
| Directly borrowed JDBC `Connection`/`ResultSet` | One specific DB operation. | Service/repository; `try-with-resources` or Spring transaction. |
| Temp files, file streams, cursors, file descriptors | One request/attempt. | Component that created and owns it. |
| Semaphore permits, locks, in-flight quota slots | One request/subscription or critical section. | Whoever acquires must release on success/error/cancel. |
| Reactor subscription, timeout task | One stream/attempt. | Reactive lifecycle/cancellation; check release separately. |
| Committed memory/history records | Durable data, not transient RAM resources. | Retention/delete workflow; never “close” in `finally`. |
| Shared `Schedulers.boundedElastic()` | Reactor-managed scheduler. | Never call `dispose()` after each stream. |
| Application-created custom Scheduler | Per application declaration scope. | Scheduler owner, usually on bean shutdown. |

A common mistake is creating a fresh `ChatClient`/HTTP client inside `adviseCall` and closing it at the end of the method. Normally, **inject configured beans**, leverage connection pools, and let Spring manage shutdown. Only close resources **actually created or borrowed with explicit ownership**.

### Three Questions Governing Cleanup

1. **Who owns it?** If a service returns an `AutoCloseable` that callers must close, the Advisor carries that responsibility. If the service manages transactions/pools itself, do not close them in the Advisor.
2. **How long must it live?** In `.call()`, until before the method returns; in `.stream()`, usually until the subscription **completes/errors/cancels**, not when the method returns the `Flux`.
3. **Can cleanup fail or block?** If so, pick the right mechanism, scheduler, logs/metrics, and policy for cleanup failures.

## 3. Classify Errors Before Choosing Catch, Fallback, or Retry

| Error category | Example | Preferred handling | Should you retry the whole call? |
| --- | --- | --- | --- |
| Invalid input | Empty `conversationId`, negative `topK`. | Reject early, return safe business error. | **No**. |
| Unauthorized | User A requests tenant B's history/docs. | Fail closed before memory/RAG/tools; minimal audit metadata. | **No**. |
| Budget exhausted | Context too long, request quota reached. | Trim context per policy or reject clearly. | Do not retry the same payload. |
| Transient I/O | Timeout searching public docs, brief DB connection blip. | Bound duration, retry **only safe operations**, observe. | Conditionally if operation is idempotent. |
| Model/provider | Rate limit, service unavailable, model error. | Propagate/map properly, cap retries and cost. | Only if no side effects occurred or idempotency holds. |
| Tool ran action then response failed | Email sent or order updated, then connection dropped. | Query business status via idempotency key. | **Do not** auto-reinvoke tool. |
| History persistence failed | Repository added user yet failed assistant; Session event write errored. | Record uncertain state, reconcile/recover with control. | Do not assume the whole transaction rolled back. |
| Stream cancelled | Browser closed tab, `take(n)` cancelled upstream. | Release resources, record `CANCEL` metric, handle partial reply. | Do not restart stream automatically. |
| Cleanup failed | `close()` errored, lock release errored. | Record, preserve primary cause when possible, raise ops alert. | Retry cleanup only if designed safely. |

Never use a single `catch (Exception e) { return "Try again later"; }` across every case. That hides authorization failures, turns memory-save errors into fake successes, and leaves callers unable to tell whether actions committed.

## 4. Pick the Right Handling Point: Service, Advisor, or Repository?

**Not every error during chat should be caught inside an Advisor.**

| Layer | Appropriate responsibilities |
| --- | --- |
| Controller/Spring Security | Principal authentication, tenant resolution, input and request ID validation. |
| Business service | ACLs, quotas, conversation/session management, idempotency, and transactions. |
| Custom Advisor | Cross-cutting `ChatClient` policies, observability enrichment, context checks, downstream call limits. |
| Memory/Session repository | Transactions and consistency of message reads/writes. |
| RAG retrieval service | Metadata/ACL filter enforcement, timeouts, and vector backend errors. |
| Tool service | Permission checks, argument validation, idempotency for side effects. |
| HTTP/SSE gateway/client | Completion/error signaling, event replay by request ID if designed. |

For instance, if `VectorStore` fails to find documents due to a timeout, an **optional RAG** setup may permit answering without documents and labeling the answer as ungrounded if product policy allows. Yet **never** turn a tenant-filter failure into an unfiltered search just to “produce an answer”.

An Advisor is well-suited to **orchestrate** those decisions; closing a repository `Connection` belongs in the repository rather than scattering cleanup across multiple Advisors.

## 5. Three Interfaces Directly Affecting Error Paths

Spring AI 2.1 offers three familiar choices:

| Interface | Behavior | Relation to error handling |
| --- | --- | --- |
| `BaseAdvisor` | Orchestrates `before(request, chain)`, `after(response, chain)`, and supports `call/stream`. | Convenient for transforming **successful** requests/responses; `after` does not replace `finally`. |
| `CallAdvisor` | Explicitly calls `chain.nextCall(request)`, can short-circuit or coordinate multiple calls. | Can wrap downstream in `try/catch/finally` / `try-with-resources`. |
| `StreamAdvisor` | Returns `Flux<ChatClientResponse>` from `chain.nextStream(request)`. | Use `doOnError`, `doFinally`, `using`, or `usingWhen` per **subscription**. |

On the streaming path, `BaseAdvisor` runs `before(...)` on the scheduler specified by `getScheduler()` (bounded elastic by default). `after(...)` runs only on chunks containing a **finish reason**, typically the end of the stream. When upstream errors, cancels, or lacks an expected finish reason, `after` **is not a reliable cleanup callback**.

A broken design:

```java
// Anti-pattern: does not own resources per stream lifecycle.
@Override
public ChatClientRequest before(ChatClientRequest req, AdvisorChain chain) {
    this.permit = permits.acquire(); // shared field, also broken under concurrency
    return req;
}

@Override
public ChatClientResponse after(ChatClientResponse res, AdvisorChain chain) {
    this.permit.close(); // may never run on stream error/cancel
    return res;
}
```

Beyond `after` being skipped, Advisor beans are usually shared across requests, so the `permit` field can be overwritten by another request. Scope **resources per call/subscription**, not per Advisor instance.

## 6. Synchronous Path: try-with-resources Around nextCall

When a resource must live for an entire `.call()`, Java's `try-with-resources` is the natural choice.

Suppose the application has a permit service limiting **one active ChatClient turn per conversation**. These interfaces are application-defined:

```java
// Two interfaces placed in appropriate application Java files.
public interface CallPermit extends AutoCloseable {
    @Override
    void close(); // Override to drop checked Exception.
}

public interface PermitService {
    // Check ACL and acquire here; may throw.
    CallPermit acquire(String conversationId);
}
```

Custom `CallAdvisor`:

```java
import java.util.Objects;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.core.Ordered;

public final class PerConversationPermitCallAdvisor implements CallAdvisor {

    private final PermitService permitService;

    public PerConversationPermitCallAdvisor(PermitService permitService) {
        this.permitService = permitService;
    }

    @Override
    public String getName() {
        return "PerConversationPermitCallAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        String id = Objects.requireNonNull(
                (String) request.context().get(MemoryAdvisor.CONVERSATION_ID),
                "Missing conversationId");

        try (CallPermit permit = permitService.acquire(id)) {
            // Scope ends only after downstream completes or throws.
            return chain.nextCall(request);
        }
    }
}
```

**Guaranteed by Java:** if `acquire` returns a permit, `close()` is called when leaving the block whether downstream returns or throws. If both the main call and `close()` throw, `try-with-resources` preserves the primary exception and attaches the close error as a `suppressed exception`. That removes the need for verbose, error-prone manual `finally` blocks.

**Not automatically guaranteed:**

- If a tool already updated a database or sent an email before downstream failed, `close()` on the permit **does not roll back** that side effect.
- If `acquire` fails before returning a permit, there is no permit to close; `PermitService` must handle partial-acquisition failures itself.
- If `chain.nextCall` spawns background threads/async work outliving the call, the permit may be released when the method returns even while background work keeps running. Scope must match the real lifecycle.
- The `CallAdvisor` above only protects **`.call()`**, not `.stream()`.

Avoid unbounded global locks. A hung request or unexpected exception must never hold a permit forever. `PermitService` needs timeouts, metrics, and for distributed locks, lease expiration/fencing tokens matching your backend architecture.

## 7. Do Not Turn Original Errors into Fake “Successes”

A custom Advisor can add error observability while still letting callers handle the exception:

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {

    try {
        return chain.nextCall(request);
    }
    catch (RuntimeException ex) {
        metrics.countFailure("chatclient", classify(ex));
        // Never log raw prompts, API keys, auth tokens, or plaintext memory.
        throw ex;
    }
}
```

`metrics` and `classify` are application components. If translating to a business error with a stable code, wrap the exception preserving `cause`, yet **never** let HTTP responses leak stack traces or sensitive contents.

```java
// Illustrates mapping a recognized error only.
catch (TransientBackendException ex) {
    throw new ChatBackendUnavailableException(
            "Storage backend temporarily unavailable", ex);
}
```

Both exception types in the example are **application-defined business types**, not default Spring AI classes. Retry transient errors only when operations are safe and commit state is clear. `SecurityException` or validation failures must map to their proper categories, never arbitrarily labeled `5xx`.

### What If You Want a Refusal Reply Instead of Throwing?

A `CallAdvisor` can **skip `nextCall`** and return a `ChatClientResponse` containing `GuardrailRefusal.generation(...)`. That is an **intentional refusal** path for policies allowing an in-chat refusal message, distinct from dropped connections or database write errors.

Never use refusals to mask data authorization bugs or integrity incidents. For unauthorized requests, the service should reject at the security boundary **before** any memory/RAG Advisor can read data.

## 8. Streaming Path: Creating a Flux Does Not Mean Resources Are Active Yet

`ChatClient.prompt().stream().content()` returns a `Flux<String>`, and `StreamAdvisor.adviseStream(...)` returns `Flux<ChatClientResponse>`. A `Flux` is usually **lazy (cold)**: most work happens only when subscribed.

If you acquire a permit **before** returning the `Flux`:

```java
// ANTI-PATTERN:
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    CallPermit permit = permits.acquire(id);
    Flux<ChatClientResponse> result = chain.nextStream(request);
    permit.close();
    return result; // permit closed before the stream emits a single chunk!
}
```

Worse, if nobody subscribes, acquisition happened even though the model was never called. With multiple subscribers, one permit could be shared improperly.

**Rule:** stream-owned resources must be **acquired per subscription** and released when that subscription **completes, errors, or is cancelled**.

```mermaid
sequenceDiagram
    participant UI as Subscriber
    participant Adv as StreamAdvisor
    participant P as Permit / Resource
    participant Down as Next stream
    UI->>Adv: subscribe()
    Adv->>P: acquire resource
    Adv->>Down: chain.nextStream(request)
    loop onNext
        Down-->>UI: ChatClientResponse chunk
    end
    alt Complete
        Down-->>Adv: onComplete
        Adv->>P: cleanup
    else Error
        Down-->>Adv: onError
        Adv->>P: cleanup
    else Client cancels
        UI->>Adv: cancel
        Adv->>P: cleanup
    end
```

The diagram shows **one subscription's lifecycle within a healthy process**; it does not promise cleanup runs if the host is killed, the JVM crashes, or infrastructure suffers a hard outage.

## 9. Observing Terminal Signals with doOnError and doFinally

When you only need **lightweight metrics** with no async resource awaiting release, `doFinally` fits well.

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class StreamLifecycleMetricsAdvisor implements StreamAdvisor {

    private final StreamMetrics metrics;

    public StreamLifecycleMetricsAdvisor(StreamMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "StreamLifecycleMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 110;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            long started = System.nanoTime(); // one variable per subscription
            return chain.nextStream(request)
                    .doOnNext(chunk -> metrics.countChunk())
                    .doOnError(error -> metrics.countFailure(classify(error)))
                    .doFinally(signal -> metrics.recordEnd(
                            signal.name(), System.nanoTime() - started));
        });
    }
}
```

`StreamMetrics` and `classify(...)` are application-defined APIs. They must be **fast, thread-safe, and never log raw output**. `Flux.defer` scopes `started` to **each subscription** rather than storing it in a singleton field.

| Reactor operator | When it runs | Suitable for cleanup? |
| --- | --- | --- |
| `doOnNext` | Every chunk passing the operator. | No; chunks are not terminal signals. |
| `doOnComplete` | Stream completes normally. | Insufficient because it misses errors/cancellations. |
| `doOnError` | An error passes through. | For measuring errors; does not intercept/recover errors. |
| `doOnCancel` | Subscriber cancels upstream. | Observation signal for cancel; cleanup still needs clear ownership. |
| `doFinally` | Complete, error, or cancel. | Good for small synchronous metrics/cleanup; **never await async I/O**. |
| `onErrorResume` | Switches error path to fallback publisher. | Not cleanup; can hide real errors. |
| `Flux.using` | Creates resource per subscriber and cleans up synchronously. | Fits resources with a fast `close()`. |
| `Flux.usingWhen` | Acquires/cleans up via publishers across all three terminal paths. | Fits I/O or asynchronous cleanup. |

`doFinally` is a post-termination callback at the operator's position; it is not a transaction coordinator. If code must **await release confirmation** before reporting success, use a cleanup publisher managed by `usingWhen` or a proper transaction rather than a fire-and-forget async call inside `doFinally`.

## 10. Flux.using for Lightweight Synchronous Resources

A permit whose `close()` is fast, non-blocking, and performs no I/O can use `Flux.using`:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    String id = requiredConversationId(request);

    return Flux.using(
            () -> permitService.acquireFast(id),   // acquire permit on subscribe
            permit -> chain.nextStream(request),    // stream lives while permit held
            CallPermit::close                       // complete/error/cancel
    );
}
```

`requiredConversationId(...)` and `acquireFast` are custom helpers; **`acquireFast` must be genuinely non-blocking** if this runs on an event loop. If `acquire` must call JDBC, Redis, a distributed lock, or wait on a semaphore, switch to `usingWhen` and an appropriate scheduler.

Advantages:

- Each subscription gets its own resource.
- When the source publisher terminates or is cancelled, cleanup runs.
- `chain.nextStream(request)` executes within the permit-holding scope.
- No need to store the permit on singleton Advisor state.

**Do not** place per-execution resource acquisition in the Advisor constructor, the `defaultAdvisors` builder, or directly inside the `Flux`-returning method body outside deferred operators. Those scopes do not match subscription lifecycles.

## 11. Flux.usingWhen for Asynchronous Acquisition and Cleanup

With a `PermitService.acquire(...)` that can block (such as a Redis lock or database), the application can offload it to `Schedulers.boundedElastic()`. `Flux.usingWhen` provides separate handlers for **cleanup on completion**, **cleanup on error**, and **cleanup on cancellation**.

Assume two custom abstractions:

```java
// Defined in application Java files:
public interface CallPermit {
    void release(); // may touch external systems
}

public interface PermitService {
    CallPermit acquireBlocking(String conversationId);
}
```

Example custom `StreamAdvisor`:

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class StreamPermitAdvisor implements StreamAdvisor {

    private final PermitService permits;

    public StreamPermitAdvisor(PermitService permits) {
        this.permits = permits;
    }

    @Override
    public String getName() {
        return "StreamPermitAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        String id = (String) request.context()
                .get(MemoryAdvisor.CONVERSATION_ID);
        if (id == null || id.isBlank()) {
            return Flux.error(new IllegalArgumentException(
                    "Missing conversationId"));
        }

        // Each subscriber acquires a fresh permit; does not block event loop.
        Mono<CallPermit> acquire = Mono.fromCallable(
                () -> permits.acquireBlocking(id))
                .subscribeOn(Schedulers.boundedElastic());

        return Flux.usingWhen(
                acquire,
                permit -> chain.nextStream(request),
                permit -> cleanup(permit),              // complete
                (permit, error) -> cleanup(permit),     // error
                permit -> cleanup(permit)               // cancel
        );
    }

    private Mono<Void> cleanup(CallPermit permit) {
        return Mono.fromRunnable(permit::release)
                .subscribeOn(Schedulers.boundedElastic())
                .then();
    }
}
```

In this code, `Mono.fromCallable` runs on subscription, and `Mono.fromRunnable` executes cleanup when `usingWhen` subscribes to the cleanup publisher. `Schedulers.boundedElastic()` handles blocking work without stalling chunk emission threads.

**Ownership note:** the two `CallPermit` interfaces in the `try-with-resources` example and the `usingWhen` example illustrate **two alternative API styles**, not a requirement to define two identically named interfaces in the same package. In a real project, use one unified abstraction, such as `PermitLease extends AutoCloseable` with `close()` implemented per your chosen contract.

### How Do Cleanup Errors Affect Outcomes?

Unlike `doFinally` which is a side effect, `usingWhen` **awaits the cleanup publisher** before propagating certain terminal signals downstream. If cleanup itself fails, the cleanup error can replace or supplement the source error depending on the overload and termination path.

Therefore:

- Cap cleanup duration if the backend can hang; protect against holding requests indefinitely.
- Emit a dedicated `resource.cleanup.failure` metric and alert.
- Never log locks, tokens, prompts, or memory contents for debugging.
- For prior source errors, preserve cause/suppressed exceptions in internal telemetry where possible; never return raw exception messages to users.
- Write cleanup to be **idempotent** where possible so retries recover state harmlessly.

Never claim `usingWhen` “guarantees 100% close even if the JVM dies”; crashes require **lease TTL/expiration** or startup recovery mechanisms.

## 12. Using Reactor Operators Properly Without Swallowing Errors

Error-handling operators differ in critical ways:

```java
Flux<ChatClientResponse> original = chain.nextStream(request);

// Observe the error and re-emit it:
Flux<ChatClientResponse> observed = original
        .doOnError(ex -> metrics.recordFailure(classify(ex)));
```

`doOnError` **does not** convert an error into success. To map a recognized backend error:

```java
Flux<ChatClientResponse> mapped = original
        .onErrorMap(
                KnownBackendTimeout.class,
                ex -> new ChatDependencyUnavailableException(
                        "Backend temporarily unavailable", ex));
```

Both exception types shown are **application-defined classes** to import/implement in a real project. Map only recognized errors and preserve the cause.

Be careful with:

```java
// Anti-pattern: every error turns into normal completion.
Flux<ChatClientResponse> dangerous = original.onErrorComplete();
```

If `onErrorComplete` sits **inside** a memory Advisor or before assistant aggregation, a mid-stream failure can look like **normal completion**; persistence/observability logic may misinterpret it. `onErrorResume` also creates a new fallback publisher rather than “resurrecting” the failed source stream.

If the UI needs a failure notification after already receiving several deltas, prefer emitting **a dedicated error event at the HTTP/SSE layer** with business state rather than turning half-finished deltas into a complete `AssistantMessage` inside `ChatMemory`.

## 13. Timeouts, Retries, and Cancellation: What Is Actually Being Cancelled?

A request can time out at multiple layers: HTTP gateway, WebFlux, Vector Store, embedding client, ChatModel provider, tool service, or repository. Because each has its own lifecycle, **an outer timeout does not guarantee inner work stops immediately**.

```mermaid
flowchart TD
    I["Stream / model call"] --> T{"How did it end?"}
    T -- "Complete" --> C["Cleanup + commit per policy"]
    T -- "Error" --> E["Cleanup + record error state"]
    T -- "Cancel/timeout" --> X["Cleanup + cancel upstream when possible"]
    C --> S["Reconcile persistence / metrics"]
    E --> S
    X --> S
    S --> R["Caller receives appropriate status"]
```

A **timeout** on a `Flux` typically triggers upstream cancellation. Yet the provider may already have generated tokens or a tool may already have emitted side effects before cancellation arrives. Never treat “request timed out” as proof that “definitely nothing changed”.

### Retries Can Duplicate Chat Turns

Reactor `retry()`/`retryWhen()` works by **re-subscribing** to upstream. If upstream includes `MessageChatMemoryAdvisor`/`SessionAdvisors`/tool calling, the next subscription can:

- Write `UserMessage` a second time.
- Call the model and incur extra charges.
- Run tools or write session events again.
- Acquire/release a fresh permit.
- Replay deltas the browser already saw, duplicating output.

Never slap `.retry(3)` blindly around an entire `ChatClient.stream()`. Retry **only isolated sub-operations** whose idempotency you control (such as a read-only query), or use request/attempt IDs and durable state to decide whether an attempt may safely repeat.

### Managing Locks and State on Cancellation

When a client cancels while the model is streaming back:

1. `usingWhen` in a live app receives cancellation and runs cleanup.
2. If `chain.nextStream(...)` performs genuinely asynchronous I/O, cancellation can propagate to the downstream provider.
3. If blocking work inside does not support interruption, it may keep running and emitting side effects even after downstream cancelled.
4. Before granting a new turn on the same `conversationId`, know which generation completed or was invalidated for the old request.
5. Do not let cleanup release a lock too early while a stale tool can still commit. For strict consistency, use **fencing tokens, version/lease checks, and commit validation**.

An in-JVM semaphore only limits requests hitting the same process; when scaling across multiple instances, use shared coordination in a database/queue/lock service or per-conversation serialization.

## 14. Impact on ChatMemory, Session Memory, and VectorStore

### Legacy ChatMemory API

`MessageChatMemoryAdvisor` may write `UserMessage` before calling the model, then add `AssistantMessage` once a response arrives. With streaming, the Advisor aggregates chunks before saving the assistant message. If downstream errors/cancels, history may **already contain the user message without an assistant reply**.

```text
Memory before request:          [U1, A1]
Request U2 starts:              [U1, A1, U2]      (may already be saved)
LLM emits a few chunks, errors: [U1, A1, U2]      (no complete A2 yet)
Next request:                   must treat U2 as a failed/incomplete turn
```

A custom Advisor's `finally` cannot automatically “roll back” entries saved in another repository. Exact behavior depends on version, order, and callbacks. Never write a fake `"Completed"` `AssistantMessage` to mask errors.

### Session Memory 2.1

`SessionService` and `SessionRepository` maintain an append-only event log; `SessionAdvisors` comprises two Advisors with distinct roles:

- `SessionTurnAdvisor` sits **outside** the tool loop; it manages the full turn and compaction.
- `SessionMemoryAdvisor` sits **inside** the tool loop; it records events for each model round and tool messages.

Therefore, a custom Advisor placed **after** `ToolCallingAdvisor` may run multiple times and must handle cleanup/metrics per **model round**, not mistake each round for a user turn. Session Memory guidelines require **at most one active `ChatClient` call per session at a time** to prevent interleaved tool events.

**Do not treat compaction as rollback.** Compaction alters the active view while the event log may still retain old events; to delete a session or perform erasure, use a dedicated workflow.

### VectorStoreChatMemoryAdvisor and RAG

A `VectorStoreChatMemoryAdvisor` may trigger embeddings/writes behind an answer; a `QuestionAnswerAdvisor`/`RetrievalAugmentationAdvisor` may invoke vector search. Failures here differ from model errors:

| Error | Suggested rule |
| --- | --- |
| RAG retrieval finds no documents | If the question requires verified sources, reply “insufficient data”; if RAG is optional, fall back with clear notice. |
| Vector Store timeout | Cap timeouts/retries for read-only ops; never drop ACLs. |
| Metadata filter fails to apply | **Fail closed**; never re-query the entire corpus unfiltered. |
| Embedding/memory write fails | Mark memory as unpersisted; do not promise the next turn will remember. |
| Tool mutated data then returned error | Check operation ID status before retrying; never re-execute blindly. |

A custom Advisor must never call `chatMemory.add(...)` concurrently for a turn already written by a memory Advisor, as that duplicates history. Define **one clear owner per write operation**.

## 15. Resource Pooling, Connections, and Schedulers: Avoiding Silent Leaks

Commonly mismanaged resource groups:

**Connection pools.** When using Spring Data JDBC, MongoDB, Redis, or WebClient, inject beans/pools. Never create a dedicated connection client per chunk; never close the pool in `doFinally`.

**Temporary files.** If a request creates temp files for document uploads, assign clear ownership: the file must live until tools finish reading it, then be deleted whether the response succeeds or fails. For streaming, place file deletion inside `usingWhen` or a service layer whose lifecycle is awaited, never right before `return Flux`.

**Large buffers.** Never keep entire chat histories or RAG documents in singleton fields. If using `collectList()` to aggregate a stream, an unbounded chunk count can trigger OOM; use `ChatClientMessageAggregator` when an aggregated response is genuinely needed and enforce size/timeout bounds.

**Schedulers.** The default `Schedulers.boundedElastic()` is shared. Never call `dispose()` on the shared scheduler after each request. If creating custom `Schedulers.newBoundedElastic(...)`, bind its lifecycle to a bean/application rather than shutting it down per chunk.

**Locks.** Distinguish releasing a resource lock after a request from the validity of a write already in flight. If a lock has a TTL and a request exceeds the TTL, two writers may overlap; fencing/version checks at commit time are what protect data.

**Context.** `Advisor context` is per-request state; entries created in one tool round may not survive into the next round. Never use context as a durable idempotency store or to hold resources longer than a single request.

## 16. Security and Privacy When Reporting Errors

Errors are one of the easiest places to leak data. Exceptions from an LLM, SQL, vector DB, or tool can contain queries, parameters, or parts of user content.

Good to log:

- Internal error codes, component names, `complete/error/cancel` status.
- Normalized request type, model/provider, processing duration, retry count.
- Message count, estimated tokens, RAG document count, active held resource count.
- `requestId`/`conversationId` in traceable form without exposing identities unnecessarily.
- Cleanup success/failure and duration to spot leaks.

Avoid logging:

- Plaintext chat history, prompt/system secrets, API keys, access tokens.
- Contents of RAG documents that log viewers are not authorized to see.
- Full HTTP headers or tool arguments containing private data.
- Provider stack traces returned in browser responses.

If an error occurs accessing someone else's conversation, **never send history contents into the prompt and check permissions afterward**. Authorization must be enforced before the memory Advisor reads data; a custom Advisor is only an extra defensive layer, not the sole ACL system.

### Distinguishing Cleanup from Data Erasure

`permit.release()` or `Connection.close()` does **not** delete `ChatMemory`, Session events, embeddings in `VectorStore`, logs, caches, or backups. When a user requests data deletion, run a dedicated erasure workflow and confirm scope separately; never try to “wipe history” in `finally` after every request.

## 17. Testing All Three Terminal Paths: Complete, Error, and Cancel

Testing only the happy path is insufficient. A custom `StreamAdvisor` must pass **stream completion, upstream error, subscription cancellation, cleanup error, retry, and multiple subscriber** scenarios.

A small Reactor test illustrates verifying release on cancellation. This tests the **resource mechanism** only, requires no model/API key, and does not replace real Advisor integration tests.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LeaseCleanupTest {

    record Lease(AtomicInteger released) {
        void release() {
            released.incrementAndGet();
        }
    }

    @Test
    void cancellationReleasesResource() {
        AtomicInteger releases = new AtomicInteger();

        Flux<String> stream = Flux.usingWhen(
                Mono.fromSupplier(() -> new Lease(releases)),
                lease -> Flux.concat(
                        Flux.just("chunk-1"),
                        Flux.<String>never()),
                lease -> Mono.fromRunnable(lease::release),
                (lease, failure) -> Mono.fromRunnable(lease::release),
                lease -> Mono.fromRunnable(lease::release)
        );

        StepVerifier.create(stream)
                .expectNext("chunk-1")
                .thenCancel()
                .verify();

        assertEquals(1, releases.get());
    }
}
```

For Reactor tests, include `reactor-test` in test scope. **Never use `Thread.sleep` to measure cancellation timing**; `StepVerifier` is reproducible and supports virtual time when needed.

### Additional Test Cases

| Case | Input | Expectation |
| --- | --- | --- |
| T1 — complete | `Flux.just(...)` then `onComplete`. | Released once, `ON_COMPLETE` metric. |
| T2 — error | `Flux.concat(Flux.just(...), Flux.error(...))`. | Released once, error propagates, never faked as success. |
| T3 — cancel | `Flux.never()` then `thenCancel()`. | Release runs, zero permits left held. |
| T4 — acquire fails | `Mono.error(...)` in resource supplier. | Downstream not called; unacquired resource not cleaned up. |
| T5 — cleanup fails | Cleanup publisher throws. | Cleanup error observed; does not silently return wrong state. |
| T6 — multiple subscriptions | Subscribe twice to same cold `Flux`. | Each subscription acquires/releases its own resource; avoid unintended second model call. |
| T7 — retry | Retry after upstream failure. | Recognizes new attempt; no duplicate memory/tool side effects. |
| T8 — multi-tenant | Two principals/conversations run concurrently. | No mixing of permits/context, no cross-reading memory/RAG. |
| T9 — reset mid-stream | Call `ChatMemory.clear(id)` or delete session while model still runs. | Blocks late writes or switches generation/ID per policy. |
| T10 — timeout | Provider wait exceeds limit. | Cancels upstream when feasible, releases permit, accurate timeout/cancel metrics. |

One critical integration test: register the Advisor before `SessionAdvisors` or `MessageChatMemoryAdvisor`, make the model fail after a few chunks, then **read back the repository**. Record memory state, release count, and model call count; never rely on UI alone.

## 18. Lab Exercise: Build an Advisor That Never Leaks Permits

**Scenario:** a Java learning chatbot with memory, RAG, and a document-reading tool. Each conversation may have at most **one active `ChatClient` call** at a time, while users can cancel streaming.

### Part A — Define Ownership

1. Use `ChatClient` with `SessionAdvisors` in Spring AI 2.1, or `MessageChatMemoryAdvisor` for legacy projects.
2. Define `PermitService` managing concurrency per conversation ID.
3. Ensure conversation ID is authorized in the service **before** acquiring a permit.
4. Pick a permit type with idempotent `close()/release()` and track active permit counts.
5. Verify `ChatModel`, `VectorStore`, and `DataSource` beans are shared resources and **never** closed inside the Advisor.

### Part B — Support Call and Stream

1. Write `PerConversationPermitCallAdvisor` with `try-with-resources` for `.call()`.
2. Write `StreamPermitAdvisor` with `Flux.usingWhen` for `.stream()`.
3. Register both Advisors in the right chain; if the app uses both `call` and `stream`, ensure they share the same acquire/release policy.
4. Test `.call()` succeeding and then failing; permits always return to 0 when scope exits.
5. For `.stream()`, use `StepVerifier` for complete, error, and cancel; verify matching cleanup.
6. Never call `chain.nextCall` on the stream branch or `chain.nextStream` on the call branch.

### Part C — Failure Injection and Retries

1. Simulate a Vector Store timeout before the model: verify tenant filters are never dropped on retry.
2. Simulate the provider emitting 3 chunks then `onError`: confirm partial UI text is never marked as a completed assistant message.
3. Simulate cleanup failure: log an error code, preserve causal context, and verify permits are not held forever if TTL exists.
4. Try two subscriptions on the same stream; explain why this can cause two model calls and two memory writes.
5. Test retrying after a timeout when an earlier tool already caused a side effect; use an operation ID to look up status instead of re-executing.
6. Test cancelling after `ChatMemory.add` or Session event writes already occurred; distinguish cancelling the model from rolling back persisted data.

### Part D — Evaluating Performance and Safety

1. Measure `.call()` latency and streaming time-to-first-token; `usingWhen` must never block chunk emission threads.
2. Verify zero resource leaks while running many concurrent requests across different conversations.
3. Cap maximum concurrent requests, permit hold duration, and retry counts.
4. Reconcile actual token usage/costs; cancelled streaming is not automatically free.
5. Verify HTTP errors never return stack traces, history, tool results, or secrets.
6. Verify User B cannot supply User A's `conversationId` to acquire a permit and read A's memory.

**Pass criteria:** across all complete/error/cancel paths, permits are released whenever acquired and the process stays healthy; errors are never masked as successful assistant replies; requests do not duplicate side effects; metrics, tests, and repository readbacks provide proof. Only after passing these checks is a custom Advisor ready for production flows.

## 19. Operations and Troubleshooting Checklist

| Symptom | Possible cause | Diagnosis and fix |
| --- | --- | --- |
| Permit count rises and never drops | Acquired before creating `Flux`, released only in `BaseAdvisor.after`. | Move to `using/usingWhen` per subscription; add metrics. |
| User cancels yet permit stays held | Cleanup only in `doOnComplete`. | Add cancel cleanup and test with `thenCancel()`. |
| `.call()` works, `.stream()` leaks | Implemented only `CallAdvisor` or stream acquires outside subscription. | Test both interfaces and separate ownership. |
| Stream hangs calling RAG/JDBC | Blocking on the event loop. | Move blocking ops to `boundedElastic` or use reactive drivers. |
| Cleanup error obscures model error | Cleanup lacks telemetry or overwrites upstream error. | Track both upstream and cleanup failures; preserve cause/suppressed. |
| Client sees reply yet model “forgets” next turn | Memory/Session/VectorStore write failed after emitting output. | Read back repository; track `PERSISTED` separately from `DELIVERED`. |
| `onErrorComplete` turns error into success | Recovery placed in the wrong spot. | Never swallow persistence/authorization errors; use clear business status. |
| Two subscriptions invoke LLM twice | Cold publisher and retry/reconnect. | Use request/attempt IDs, one subscription per attempt. |
| Email sent twice | Retries or Advisor inside tool loop. | Move email to tool/service with durable idempotency key. |
| Memory mixes two users' messages | `conversationId` ownership unverified. | AuthZ before memory, tenant filters at stores, cross-tenant tests. |
| Memory saves user without assistant | Provider failed or stream cancelled after `before`. | Keep `PARTIAL/FAILED` status in business history; never fabricate fake assistant replies. |
| Cleanup fails only under high load | Blocking close on event loop or pool exhaustion. | Measure pools, schedulers, cleanup timeouts, load tests. |
| Incomplete history deletion | Confused resource cleanup with data erasure. | Dedicated workflow for memory, Session, VectorStore, caches, and backups. |

## 20. Self-Check Questions

1. Why should `BaseAdvisor.after` not be used as the sole place to release a permit during streaming?
2. When `chain.nextCall(request)` throws an exception, how does `try-with-resources` handle `close()`?
3. If both a model error and a `close()` error occur, which one does Java keep as the primary exception?
4. Why is creating a `Flux` without a subscriber yet a reason not to acquire resources immediately inside `adviseStream(...)`?
5. How do `doOnComplete` and `doFinally` differ when a browser closes its tab?
6. Why is `doFinally` unsuitable for awaiting a slow asynchronous lock-release operation?
7. In what kind of cleanup do `Flux.using` and `Flux.usingWhen` differ?
8. What can a single `retryWhen` do to `ChatMemory`/Session Memory and tool side effects?
9. Why is `onErrorComplete` not a valid way to “fix” errors from a Memory Advisor?
10. Which information must be protected when logging exceptions from RAG or a model provider?
11. Why does permit cleanup not automatically roll back `ChatMemory.add` or delete embeddings?
12. When should an Advisor sit before vs. after `ToolCallingAdvisor`?
13. How do you use `StepVerifier` to prove a resource is released after cancellation?
14. If the resource supplier fails before issuing a permit, should the cleanup callback be invoked?
15. Why do two concurrent requests sharing a conversation ID require coordination that Advisor context alone cannot provide?
16. If a streaming request completes normally yet saving memory fails, what should the UI reflect?
17. When migrating from Chat Memory to Session Memory 2.1, which error-handling and resource principles stay unchanged?
18. Why must you never close a `ChatModel` or `DataSource` bean inside a per-request `finally` block?

## References

- [Spring AI 2.1 — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor chain, order, memory/RAG/tools, and extension interfaces.
- [Spring AI — Writing an Advisor (2.1-SNAPSHOT)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor`, schedulers, response handling, and tool loops; cross-check against stable dependency versions.
- [Spring AI — BaseAdvisor Javadoc (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): `before`, `after`, `getScheduler`, and `adviseStream`.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, memory, and advisor context.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, schedulers, event writes, tool loops, and concurrency.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): placing custom Advisors alongside Session Memory, ordering, and session state.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and deprecation warnings.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, tool execution, and recursion.
- [Project Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `doOnError`, `doFinally`, `using`, and retries.
- [Project Reactor — Flux Javadoc](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `usingWhen`, async cleanup on complete/error/cancel, `doOnCancel`, and `doFinally`.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and terminal/cancellation testing.
