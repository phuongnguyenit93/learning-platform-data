# Using BaseAdvisor to Share Pre-Call and Post-Call Logic

> **Chapter:** Advisor Customization  
> **Scope:** Spring AI Memory Advisors — writing a custom Advisor for `ChatClient` using `BaseAdvisor` to reuse **pre-call request** and **post-call response** processing logic. This content connects `ChatMemory`, `ChatMemoryRepository`, Memory Advisors, `VectorStore`, and requirements for privacy, cost, and consistency when handling multiple conversations.

## Learning Objectives

In a Spring AI learning assistant, every chat turn may need formatting instructions added, history read, RAG documents retrieved, latency measured, and responses checked. If you have to write both `adviseCall(...)` and `adviseStream(...)` manually for the same simple operations, developers quickly duplicate code, forget one branch, or accidentally alter streaming results.

`BaseAdvisor` consolidates both processing points into a single interface: `before(request, chain)` and `after(response, chain)`. The framework handles chain continuation for both synchronous calls and streaming.

After this lesson, you will be able to:

1. Distinguish `BaseAdvisor` from implementing `CallAdvisor` and `StreamAdvisor` directly.
2. Explain the `before → next advisor/model → after` lifecycle and `getOrder()` ordering.
3. Write a custom Advisor that both transforms requests and inspects responses without duplicating chain-invocation boilerplate.
4. Use **per-call Advisor context** to share state between `before` and `after`, instead of storing it in fields of a singleton bean.
5. Understand streaming differences: the scheduler of `before`, the terminal response, and error/cancellation cases.
6. Know when to switch to `CallAdvisor`/`StreamAdvisor` to control retries, short-circuiting, the full stream, or cleanup.
7. Test ordering, memory, tenant isolation, token budget, idempotency, and sensitive data.

**Version note:** the API examples below follow the Spring AI branch containing `org.springframework.ai.chat.client.advisor.api.BaseAdvisor`, `ChatClientRequest`, `ChatClientResponse`, and `AdvisorChain` (especially 2.1.x). Older milestone versions used different interface names. Verify the BOM, packages, method signatures, streaming behavior, and auto-registered Advisors of the exact release you deploy; this lesson does not replace compiling and testing in a real project.

## 1. Problem: Two Execution Paths, One Business Rule

Suppose a development team wants:

- **Before the call:** record a start timestamp, apply a static instruction “answer clearly with a short example”, and validate certain input conditions.
- **After the call:** record duration metrics, inspect response data, or update operational statistics.
- **Without changing:** how `ChatClient` invokes the next Advisor, selects `ChatModel`, and emits streaming chunks.

If using `CallAdvisor` alone:

```java
// Simplified pattern: runs only on ChatClient.call().
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    ChatClientRequest changed = beforeLogic(request);
    ChatClientResponse response = chain.nextCall(changed);
    return afterLogic(response);
}
```

To support `stream()`, the developer must also implement `StreamAdvisor.adviseStream(...)` and handle Reactor `Flux` manually. When the use case only needs request transformation and response handling following a shared template, this boilerplate adds little value.

**Solution:** use `BaseAdvisor` and focus logic in `before(...)` and `after(...)`, letting the interface's default implementations orchestrate call/stream. This suits many straightforward Advisors such as prompt augmentation, metric recording, or querying metadata before calling the model.

## 2. What Is BaseAdvisor and How Does It Differ from Other Interfaces?

`BaseAdvisor` extends both `CallAdvisor` and `StreamAdvisor`. It provides default implementations for:

- `adviseCall(ChatClientRequest, CallAdvisorChain)`.
- `adviseStream(ChatClientRequest, StreamAdvisorChain)`.

You focus on implementing:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class MyAdvisor implements BaseAdvisor {
    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        return request;
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response;
    }

    @Override
    public int getOrder() {
        return 100;
    }
}
```

In current versions, `BaseAdvisor` supplies a default `getName()` derived from the class name. You can override it if you need a stable name to distinguish multiple instances in metrics/tracing.

| Interface | What you actively implement | When to use |
| --- | --- | --- |
| `BaseAdvisor` | Shared `before` and `after` | Simple before/after operations applying to both call and stream |
| `CallAdvisor` | Full `adviseCall`, including calling/skipping `nextCall` | Early blocking, returning a response instead of the model, retries, or custom synchronous error handling |
| `StreamAdvisor` | Full `adviseStream` and Reactor operators | Observing individual chunks, handling cancel/error, aggregating streams, lifecycle control |
| Both `CallAdvisor` and `StreamAdvisor` | Two implementations tailored to each mode | Distinct semantics needed while still supporting both sync and streaming |

**Not every Advisor should be a BaseAdvisor.** If your requirement is “when the user clicks stop, cancel the external task and release the permit” or “serve a cached response without calling the model”, orchestrating the chain directly usually requires the more specific interfaces.

### 2.1. The Contract of before and after

| Method | Input | Output | Responsibility |
| --- | --- | --- | --- |
| `before(request, chain)` | Request at the **current stage** | A valid `ChatClientRequest` | Validate or adjust prompt/context before inner Advisors |
| `after(response, chain)` | Response returning from the rest of the chain | A valid `ChatClientResponse` | Observe or adjust response within defined bounds |
| `getOrder()` | None | `int` value | Determines the Advisor's order across the entire chain |
| `getName()` | None | Advisor name | Aids tracing, differentiation, and observability |
| `getScheduler()` | None | Reactor `Scheduler` | Controls where `BaseAdvisor` logic executes during streaming per implementation |

You do not need to call `chain.nextCall(...)` or `chain.nextStream(...)` yourself inside `before`/`after` in the standard `BaseAdvisor` pattern. The default implementation is responsible for traversing the remainder of the chain. **Calling the chain manually inside either hook can trigger extra model calls, wrong ordering, or unintended loops.**

## 3. Request/Response Lifecycle and Execution Order

Suppose there are three Advisors:

| Advisor | App-chosen order | Position on request path | Position on response path |
| --- | ---: | ---: | ---: |
| A — input validation | 100 | 1 | 3 |
| B — Memory Advisor | 200 | 2 | 2 |
| C — info enrichment | 300 | 3 | 1 |

```mermaid
flowchart LR
    U["ChatClient request"] --> A["A.before, order 100"]
    A --> B["B.before, order 200"]
    B --> C["C.before, order 300"]
    C --> L["ChatModel"]
    L -. "response" .-> CA["C.after"]
    CA -.-> BA["B.after"]
    BA -.-> AA["A.after"]
    AA -.-> O["ChatClient response"]
```

Ideal execution sequence for a successful `call()`:

```text
A.before
  B.before
    C.before
      ChatModel.call
    C.after
  B.after
A.after
```

**Rule:** the smaller `getOrder()` is, the earlier the Advisor runs on the **request path** and the later it runs on the **response path**. Declaration order in `defaultAdvisors(...)` does not override `getOrder()`. If two Advisors share the same order, never rely on their relative execution order.

### 3.1. When Does after See the Final Response?

If A sits outside B, `A.after` sees the response after `B.after`, yet if another Advisor sits **outside A** and keeps modifying the response, A cannot know the final pipeline output. When you need to inspect **the exact response the user will receive**, account for every Advisor outside yours.

This matters especially for output guardrails and formatters: placing a checker at one point and letting an outer Advisor alter the reply afterward can leave the policy unenforced on the final data.

### 3.2. With the Tool-Calling Loop

In recent Spring AI releases, `ToolCallingAdvisor` may orchestrate multiple model/tool exchanges within a single user turn. The custom Advisor's order relative to it determines whether it runs **once for the outer turn** or **on every model/tool round**.

If an Advisor only needs to start a timer once, place it outside that loop (a lower order than `ToolCallingAdvisor.DEFAULT_ORDER` in configurations using that ordering). If you want to monitor each tool round, place it inside, understanding that `before`/`after` may run multiple times for a single user request.

Do not hardcode built-in Advisor orders from memory; check `getOrder()` and auto-registration behavior in your exact version.

## 4. Complete Java Example: Timing with Context

A fitting use case for `BaseAdvisor` is measuring the processing duration of the chain **inside** the Advisor. We store the start timestamp in `before` and read it in `after`. Storing the timestamp in a singleton bean field is **wrong under concurrent requests**; use the Advisor context traveling with the request/response.

### 4.1. Application-Provided Metric Sink

```java
// Application example contract; not a Spring AI API.
interface TimingMetricSink {
    void recordDownstreamMillis(String advisorName, long millis);
}
```

Production can back the sink with Micrometer, OpenTelemetry, or a custom metrics system, using bounded-cardinality labels. Avoid attaching raw conversation IDs, usernames, prompts, or answers as metric labels.

### 4.2. BaseAdvisor with Per-Request State

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class DownstreamTimingAdvisor implements BaseAdvisor {

    // Namespaced key name to avoid collisions with other Advisors.
    private static final String START_NANOS =
        DownstreamTimingAdvisor.class.getName() + ".startNanos";

    private final int order;
    private final TimingMetricSink metricSink;

    public DownstreamTimingAdvisor(int order, TimingMetricSink metricSink) {
        this.order = order;
        this.metricSink = metricSink;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        return request.mutate()
            .context(START_NANOS, System.nanoTime())
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {

        Object raw = response.context().get(START_NANOS);
        if (raw instanceof Long startedNanos) {
            long elapsed = System.nanoTime() - startedNanos;
            metricSink.recordDownstreamMillis(
                getName(), elapsed / 1_000_000L);
        }
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
```

**Why does this example fit BaseAdvisor's design?**

1. `before` puts `startNanos` into the context **of the current request**.
2. The default implementation forwards that request through inner Advisors and `ChatModel`.
3. `after` reads the timestamp from context as the response returns.
4. The same logic works across `call()` and `stream()`, within the semantic limits of both modes.
5. Advisor fields hold only **immutable configuration** and a thread-safe shared sink, never chat-turn state.

`System.nanoTime()` is suitable for measuring durations within the same process because it is a monotonic clock. Do not use it as a business timestamp or store it in a database as a UTC instant.

### 4.3. Configuring and Calling via ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;

DownstreamTimingAdvisor timing =
    new DownstreamTimingAdvisor(100, timingMetricSink);

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(timing)
    .build();

String answer = client.prompt()
    .user("Explain ChatMemory with a Java example.")
    .call()
    .content();
```

Here `timingMetricSink` and `chatModel` are configured by the application. A metric measuring time inside an Advisor typically **excludes** processing outside its order, time spent waiting at the HTTP gateway, or total operational overhead.

### 4.4. Do Not Store Timestamps in Advisor Fields

```java
// ANTI-PATTERN — the same instance handles many concurrent requests.
final class BadTimingAdvisor implements BaseAdvisor {
    private long startNanos;

    @Override
    public ChatClientRequest before(ChatClientRequest request,
                                    AdvisorChain chain) {
        startNanos = System.nanoTime();
        return request;
    }

    @Override
    public ChatClientResponse after(ChatClientResponse response,
                                    AdvisorChain chain) {
        long elapsed = System.nanoTime() - startNanos;
        return response;
    }

    @Override
    public int getOrder() {
        return 100;
    }
}
```

If request A writes `startNanos` and request B overwrites the field before A finishes, A measures inaccurately. Adding `synchronized` around the entire call to dodge this bug would serialize all users and hurt throughput. Using per-request context sets the right data boundary.

## 5. Java Example: Transforming the Prompt in before

Besides observation, `BaseAdvisor` also works well for appending a static application directive. For example, adding formatting rules to an existing user message:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.messages.UserMessage;

public final class VietnameseExampleAdvisor implements BaseAdvisor {
    private final int order;

    public VietnameseExampleAdvisor(int order) {
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        UserMessage userMessage = request.prompt().getUserMessage();
        if (userMessage == null || userMessage.getText() == null) {
            return request;
        }

        String instruction =
            "Please answer in English, include a short Java example, "
            + "and explain the example's limitations.";

        return request.mutate()
            .prompt(request.prompt().augmentUserMessage(instruction))
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        // Response untouched; preserves BaseAdvisor streaming behavior.
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
```

The example uses `Prompt.augmentUserMessage(...)` on Spring AI versions that provide this method. It fits when the request has a text user message and the application wants to adjust presentation instructions. With multimodal messages or tool rounds, inspect existing roles, media, and message structure; never rebuild a prompt from text alone and discard other parts.

**Key point:** `before` receives **the current request in the chain**, which may already have been modified by earlier Advisors. Always transform from the current `request`; never save an old request in a field and reuse it across turns.

### 5.1. Do Not Promote Untrusted Data into High-Privilege Directives

A trusted static application directive differs from text supplied by users, vector stores, or tools. Never take retrieved RAG snippets and inject them as a high-privilege `SystemMessage` policy without distinguishing them as data.

To present summaries/memories, label them clearly as **reference data**, and enforce provenance and access permissions. Prompts do not replace backend authorization.

### 5.2. Avoid Repeated Additions in the Tool Loop

On the second tool round, the request may **have no new user message** or may contain intermediate messages instead of a simple question. That is why the example checks `userMessage == null` and does not assume the last element is always the user.

For Advisors that modify prompts, test the case where they run multiple times in a tool loop or during an HTTP retry. If the logic is not idempotent, an instruction can be appended repeatedly, inflating tokens and polluting context.

## 6. Sharing State via Advisor Context

`ChatClientRequest` and `ChatClientResponse` both carry **Advisor context** so steps in the chain can share processing data. In modern Spring AI, use `mutate()` to create a new request instead of relying on directly mutating a map that may be immutable.

### 6.1. Passing Values from before to after

```java
private static final String START =
    MyAdvisor.class.getName() + ".start";

@Override
public ChatClientRequest before(ChatClientRequest request,
                                AdvisorChain chain) {
    return request.mutate()
        .context(START, System.nanoTime())
        .build();
}

@Override
public ChatClientResponse after(ChatClientResponse response,
                                AdvisorChain chain) {
    Long start = (Long) response.context().get(START);
    if (start != null) {
        long elapsed = System.nanoTime() - start;
        // Send metric or reconcile; never log verbatim user content.
    }
    return response;
}
```

**Do not use** `ThreadLocal` to store start timestamps for streaming by default. A reactive request can switch schedulers/threads between steps; a thread does not correspond to a chat turn. Nor should you use a static mutable map without cleanup to hold per-turn state.

### 6.2. Context Is Orchestration Data, Not Long-Term Memory

| Information | Where should it live? | Why |
| --- | --- | --- |
| Timestamps, processing flags | Advisor context | Only useful during a single call lifecycle |
| `conversationId` for selecting history | Context per Memory Advisor contract | No need to put inside user text |
| User/assistant history | `ChatMemory` / `ChatMemoryRepository` | Persisted across turns per policy |
| Embeddings and RAG results | `VectorStore` / retrieval context | Sourced relevant data, needs permission filters |
| Committed `turnId` status | Business store | Must survive HTTP retries/process restarts |
| Principal and ACL | Backend/security layer | Never trust prompt text for permission decisions |

Do not confuse `Advisor context` with the LLM's context window. Advisor context holds orchestration metadata; only data intentionally placed into the prompt is seen by the model.

### 6.3. Avoid Context Key Collisions

Two Advisors both using the key `"start"` can overwrite each other. Namespace keys by package/class name and purpose, such as `"com.example.ai.DownstreamTimingAdvisor.startNanos"`. For framework-defined context keys, use public constants such as `ChatMemory.CONVERSATION_ID` instead of guessing strings.

If an Advisor adds a key inside a tool loop, that key is not guaranteed to survive across every subsequent round. Do not use context as the source of truth for idempotency across multiple model calls or HTTP retries.

## 7. Streaming: What BaseAdvisor Helps With and What It Does Not

The strength of `BaseAdvisor` is sharing `before` and `after` across both paths:

```java
String complete = client.prompt()
    .user("Explain ChatMemory.")
    .call()
    .content();

Flux<String> chunks = client.prompt()
    .user("Explain ChatMemory.")
    .stream()
    .content();
```

You do not need to write `adviseStream(...)` yourself just to perform the same request transformation as `call()`.

### 7.1. after Is Not a Per-Token Callback

Per how `BaseAdvisor` handles streaming in Spring AI 2.1 docs, `before(...)` runs on the scheduler dedicated to Advisor logic; `after(...)` is invoked **on the response chunk carrying a finish reason** (typically the final chunk), while other chunks pass through.

```mermaid
sequenceDiagram
    participant Client as ChatClient.stream
    participant Base as BaseAdvisor
    participant Inner as Chain + ChatModel
    participant UI as SSE Client
    Client->>Base: Subscribe / request
    Base->>Base: before(request)
    Base->>Inner: Stream with transformed request
    loop Non-terminal chunks
        Inner-->>Base: ChatClientResponse chunk
        Base-->>UI: Forward chunk
    end
    Inner-->>Base: Chunk with finish reason
    Base->>Base: after(response)
    Base-->>UI: Forward final chunk
```

This has three consequences:

1. Do not use `BaseAdvisor.after` to **transform every token** of a streaming response.
2. Do not assert that `after` ran if the stream was cancelled, errored, or lacked a finish reason on the actual execution path.
3. If you need a callback **after all content has been aggregated**, or upon `CANCEL/ERROR/COMPLETE`, design an appropriate `StreamAdvisor` and test against your provider.

Even seeing a “finish reason” does not prove history has been committed to `ChatMemoryRepository`. It is a milestone in the response pipeline, while persistence may happen in another step.

### 7.2. BaseAdvisor's Scheduler During Streaming

In API 2.1, `BaseAdvisor.getScheduler()` lets you specify which scheduler runs Advisor logic during streaming; the default implementation uses a scheduler suited for potentially blocking work, typically `Schedulers.boundedElastic()`.

This keeps a `before` containing JDBC or synchronous SDK calls from blocking the event loop simply because `ChatClient` runs in WebFlux. However:

- The scheduler is not a concurrency limit on accepted streams/tenants.
- It does not turn a blocking backend or SDK into a non-blocking one.
- It does not replace deadlines, backpressure, or provider quotas.
- Heavy logic or blocking I/O outside `before`'s boundary must still be reviewed separately.

Example override:

```java
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Override
public Scheduler getScheduler() {
    // Use a shared scheduler; do not create a new pool per request.
    return Schedulers.boundedElastic();
}
```

Do not misuse `Schedulers.parallel()` for blocking JDBC; `parallel()` is meant for short CPU-bound tasks. If you have no reason to change the default, do not override `getScheduler()` just to show it can be configured.

## 8. When Must You Implement CallAdvisor and StreamAdvisor Directly?

`BaseAdvisor` is not optimal for every flow-control need:

| Requirement | Is BaseAdvisor sufficient? | Choice |
| --- | --- | --- |
| Add instructions to request, observe final response | Usually sufficient | `BaseAdvisor` |
| Record timestamps before/after normal calls | Usually sufficient, with error/cancel caveats | `BaseAdvisor` |
| Reject prompt and return a synthetic response | Not the right hook for custom short-circuiting | `CallAdvisor` and matching `StreamAdvisor` logic |
| Retry inner chain according to policy | Needs control over the `nextCall/nextStream` loop | Direct custom Advisor handling idempotency |
| Inspect **every** chunk | Do not rely on `after` | `StreamAdvisor.adviseStream` |
| Catch every complete/error/cancel signal | `after` does not cover all signals | Reactor `doFinally`/`usingWhen` inside `StreamAdvisor` |
| Aggregate full streaming response before inspection | Does not guarantee complete response | `StreamAdvisor` + proper aggregator/buffer |
| Hold a permit until stream ends/cancels | before/after alone is insufficient | Subscription scope and resource cleanup |

### 8.1. Example StreamAdvisor Observing Lifecycle

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

final class StreamLifecycleAdvisor implements StreamAdvisor {
    private final LifecycleMetrics metrics;

    StreamLifecycleAdvisor(LifecycleMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return chain.nextStream(request)
            .doFinally(signal -> {
                if (signal == SignalType.ON_COMPLETE) {
                    metrics.completed();
                } else if (signal == SignalType.ON_ERROR) {
                    metrics.failed();
                } else if (signal == SignalType.CANCEL) {
                    metrics.cancelled();
                }
            });
    }

    @Override
    public String getName() {
        return "StreamLifecycleAdvisor";
    }

    @Override
    public int getOrder() {
        return 200;
    }
}

// Application interface, not part of Spring AI.
interface LifecycleMetrics {
    void completed();
    void failed();
    void cancelled();
}
```

This intentionally uses **`StreamAdvisor` instead of `BaseAdvisor`**, because `doFinally` must observe subscription termination states, including mid-stream cancellation. `StreamLifecycleAdvisor` illustrates a focused task; if per-chunk observation is needed, add `doOnNext` without logging raw content.

### 8.2. Why Doesn't after Replace try/finally?

On `.call()`, if `chain.nextCall(...)` throws an exception, default `BaseAdvisor`'s `after` handling may not run. On `.stream()`, `CANCEL` may also bypass any completion chunk.

Never rely on `after` as the **sole** place to release locks, close transactions, return permits, or mark a business task “committed”. Use the resource-management boundary of the corresponding model: `try/finally` for synchronous code or `doFinally/usingWhen` for Reactor, paired with transactional state.

### 8.3. When You Need to Read the Aggregated Response

Streaming emits multiple `ChatClientResponse` chunks. To count complete tokens or inspect the final response, define how aggregation and termination semantics work. Spring AI includes utilities such as `ChatClientMessageAggregator` in matching versions, letting you observe the aggregated response while continuing to forward chunks per its API.

Do not write `collectList().block()` inside WebFlux just to grab the whole response and call it streaming; it blocks threads and delays tokens to the user. If policy demands moderating the **entire** reply before sending anything, consider `call()` or design a bounded buffer with explicitly documented latency.

## 9. Integrating BaseAdvisor with ChatMemory and Memory Advisors

In the Spring AI Memory Advisors module, applications typically configure:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new DownstreamTimingAdvisor(100, timingMetricSink),
        MessageChatMemoryAdvisor.builder(memory).build(),
        new VietnameseExampleAdvisor(300)
    )
    .build();
```

The snippet assumes `chatModel`, `repository`, and `timingMetricSink` beans already exist and match the version. **Listing order in `defaultAdvisors(...)` does not guarantee execution order**; check `getOrder()` across all built-in and custom Advisors. The numbers 100/300 are application choices.

Invoking a conversation:

```java
String answer = client.prompt()
    .user("Continue the previous JDBC Memory example.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

### 9.1. When before Runs Before vs. After Memory

If `VietnameseExampleAdvisor` runs **before** `MessageChatMemoryAdvisor`, the custom Advisor may modify the current question before memory reads/writes depending on the implementation.

If it runs **after** memory, it sees the request already enriched with history, yet you must check **which message** it alters. Do not rely on assuming “the last message is always the user”; inside a tool loop or after other Advisors, the request may contain multiple roles.

More importantly, the Memory Advisor may store the **modified** user text depending on execution path/version. If you want to persist the original verbatim question, design and test write ownership explicitly rather than picking an order by guesswork.

### 9.2. Single Owner Responsible for Writing Memory

A `BaseAdvisor` that adds instructions or metrics has no reason to call `ChatMemory.add(...)` for the same turn already managed by `MessageChatMemoryAdvisor`. If both Advisors write history, the repository can accumulate duplicate messages and `maxMessages` eviction happens prematurely.

Likewise, do not both call `.messages(chatMemory.get(id))` manually and enable a Memory Advisor to insert the same history. In tests, read back `ChatMemory.get(id)` and inspect the actual request sent to the model to distinguish duplication in the **repository** from duplication **in the prompt**.

### 9.3. BaseAdvisor Does Not Replace ChatMemoryRepository

`ChatMemoryRepository` stores/reads messages; `ChatMemory` applies policies; the Memory Advisor orchestrates inserting history in `ChatClient`. `BaseAdvisor` only gives a before/after skeleton for **one custom Advisor**.

Writing a `BaseAdvisor` does not make storage persistent or cap token counts. Persistence requires an appropriate repository; limiting context requires memory, RAG, budget, or summarization policies; authorization requires backend enforcement.

## 10. BaseAdvisor Alongside RAG and VectorStore

A `ChatClient` can also use `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` to supplement knowledge from a `VectorStore`.

```mermaid
flowchart TD
    U["User request"] --> AUTH["Backend: verify owner/tenant"]
    AUTH --> BEFORE["Custom BaseAdvisor.before"]
    BEFORE --> MEM["Memory Advisor loads history by ID"]
    MEM --> RAG["RAG Advisor fetches filtered docs"]
    RAG --> LLM["ChatModel"]
    LLM --> RAG2["RAG after"]
    RAG2 --> MEM2["Memory after"]
    MEM2 --> AFTER["Custom BaseAdvisor.after"]
    AFTER --> U2["Response"]
```

This ordering illustrates when `getOrder()` matches the diagram, not the default order of every instance.

**Three questions to measure explicitly:**

1. **RAG query:** is it built from the original question or from a question altered by an Advisor?
2. **Returned data:** is it restricted by `tenantId/conversationId` and access rights?
3. **Token budget:** does pre-model measurement already include history, RAG chunks, tool responses, and summaries?

A `BaseAdvisor` checking `request.prompt().getInstructions().size()` at the start of the chain cannot know the prompt size **after** memory/RAG add content. To enforce a final budget, place the measurement point at an appropriate order and count tokens matching the provider.

### 10.1. Do Not Use BaseAdvisor as the Final Authorization Layer

If Memory/RAG already retrieved unauthorized data and an outer Advisor only strips it from the response, that data may already have entered the prompt or model request earlier. Check permissions **before invoking the pipeline** and apply proper filters at the data store.

A `conversationId` passed into Advisor metadata is not proof of ownership. The backend must verify the user is authorized to access that ID before reading `ChatMemory` or `VectorStore`.

## 11. Repeatability, Recursion, Retries, and Side Effects

An Advisor can run multiple times because:

- It sits inside an Advisor with a model/tool loop.
- The backend retries the request on timeout.
- The client resends the same `turnId` after disconnecting.
- The user intentionally asks the question again.

**Idempotent within request processing** means re-running the Advisor does not unintentionally multiply results.

| What the Advisor does | Risk on repeated runs | Proper design |
| --- | --- | --- |
| Appends same instruction to prompt | Duplicated prompt, wasted tokens | Check a trusted source/marker or place outside the loop |
| Records metrics | Counts multiple rounds as multiple user turns | Scope metrics properly (turn vs. model round) |
| Writes “processed” state to context | Context can be lost on a new request | Durable state store if protecting against cross-request retries |
| Calls tool with side effects | Sends emails, creates orders, or updates repeatedly | Idempotency by `turnId` in business systems |
| Writes memory via `add` | Duplicate history | Single owner for writing turns |
| Writes sensitive data to logs | Multiplies places holding secrets | Reduced-data metrics, minimal logging |

### 11.1. Context Is Not a Durable Source of Truth

A flag in `request.context()` can help two Advisors coordinate **within one chain run**, yet has no guarantee of surviving an HTTP retry or a new request created in a tool round. Never use context as the sole store preventing duplicate emails, order writes, or account updates.

### 11.2. Do Not Call next Multiple Times in before

`BaseAdvisor`'s `before`/`after` logic is not the place to design model retries. If conditional retries are required, coordinate `CallAdvisorChain` or `StreamAdvisorChain` through an explicit contract so you do not accidentally call and bill the model twice.

If external tools have side effects, retrying may be unsafe even when language generation looks similar. Every retry needs a deadline, idempotency, and an explicit error policy.

## 12. Security and Handling Untrusted Prompts

Custom Advisors are typically registered as singleton beans shared across conversations. Risks to audit:

- **Mixing users:** storing a user's ID, history, or text in a field and reusing it on another request.
- **Bypassing ACLs:** using a client-supplied `conversationId` to read `ChatMemoryRepository` without verifying ownership.
- **Prompt injection:** user text, tool results, or vector documents masquerading as a “system policy” inside the request.
- **Data leaks via logs:** `log.info("{}", request)` dumping raw prompts, file metadata, and personal data.
- **Over-retention:** metrics/traces containing sensitive IDs or summaries with no expiration.
- **Role elevation:** turning historical data into high-privilege instructions without an authenticated source.
- **Streaming before moderation:** chunks already emitted cannot be recalled merely by checking at the end.

### 12.1. Safe Observability Rules

Good to record:

```text
advisor.name = "DownstreamTimingAdvisor"
advisor.order = 100
phase = "after"
duration_ms = 870
conversation_scope = "authorized"  // status code, no raw ID
request_status = "completed"
```

Avoid recording:

```text
full_prompt = "I lost my password ... "
system_message = "..."
tool_response = "{ full_customer_record: ... }"
raw_embedding_payload = "..."
```

Even prompt length metrics or source ID lists need appropriate permission and retention policies, especially in multi-tenant systems.

## 13. Testing for call: before/after and Ordering

Real model calls can return different text across runs. When testing Advisors, prefer a mocked `ChatModel` or deterministic test double to assert **chain events**, rather than asserting unpredictable model wording.

### 13.1. A TraceAdvisor for Testing Order

```java
import java.util.List;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class TraceAdvisor implements BaseAdvisor {
    private final String id;
    private final int order;
    private final List<String> events;

    TraceAdvisor(String id, int order, List<String> events) {
        this.id = id;
        this.order = order;
        this.events = events;
    }

    @Override
    public String getName() {
        return "trace-" + id;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        events.add("before:" + id);
        return request;
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        events.add("after:" + id);
        return response;
    }
}
```

With two Advisors, A at order 100 and B at order 200, and one successful `call()`:

```text
before:A
before:B
after:B
after:A
```

In tests, `events` can be a synchronized list/`ConcurrentLinkedQueue` or dedicated collector; do not share an unprotected `ArrayList` across concurrent requests. Events from two different requests can interleave; include a test request ID to distinguish them if testing concurrency.

### 13.2. What to Assert

1. `before` receives the actual current request and edits only what it owns.
2. `after` receives the response already processed by inner Advisors.
3. `getOrder()` values determine actual execution sequence.
4. `request.context()` preserves per-request data into the response.
5. State from request A never appears in request B.
6. The Memory Advisor is neither skipped nor duplicated by the custom Advisor.
7. Exception cases are never misrecorded as success.

## 14. Testing for stream: Finish Reason, Error, and Cancellation

This is the easiest area to misunderstand when using `BaseAdvisor`. Do not write a test that only checks `stream().content()` emits two strings and conclude `after` always runs exactly once.

### 14.1. Test Matrix

| Scenario | Observation in BaseAdvisor | Expectation to verify |
| --- | --- | --- |
| Successful `call()` | `before` then `after` | One pair of events per chain execution |
| Stream has final chunk carrying finish reason | `before`, and `after` at the final response | Matches version behavior; other chunks are not altered unintentionally |
| Stream has intermediate chunks only, no finish reason | `before` may run, `after` may not | Never infer turn completion solely from received content |
| Stream `CANCEL`led by client | `after` is not guaranteed to run | Resource cleanup and cancel metrics need a dedicated mechanism |
| Provider throws error | `after` does not replace exception handling | Error reported accurately, no fake success recorded |
| Two concurrent streams on the same Advisor | Contexts must stay isolated | No mixing of timestamps/history across requests |
| Multi-round tool loop | Hooks may repeat per order | No duplicated side effects |
| Memory Advisor in stream | Timing of history writes | Readback verifies which messages were or were not saved |

### 14.2. Using StepVerifier in Reactive Tests

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> content = Flux.just("Hello ", "world", "!");

StepVerifier.create(content)
    .expectNext("Hello ", "world", "!")
    .verifyComplete();
```

This snippet only illustrates the `Flux` lifecycle. It is not yet a `BaseAdvisor` test, because `Flux.just(...)` lacks `ChatClientResponse` instances with finish reasons. When testing a real Advisor, use an appropriate fake/model emitting streaming response structures and verify `after` timing for your version.

### 14.3. Measuring Duration After a Stream

`DownstreamTimingAdvisor.after` records metrics only when the hook is invoked. In an abnormally terminated stream, that metric may be missing. If the product requires counting **all** complete/error/cancel outcomes, use `StreamAdvisor` with `doFinally` or instrumentation at the WebFlux/model-stream layer.

Do not count “number of `after` calls” as “token count” or “chat turn count” without proving actual semantics.

## 15. Testing Together with ChatMemoryRepository

Because this module focuses on managing context, tests should inspect not only the Advisor but also memory data:

| Case | Test setup | What to verify |
| --- | --- | --- |
| Two turns same ID | `MessageChatMemoryAdvisor` + test repository | Next turn receives accurate history per policy |
| Different IDs | Conversations A and B | No mixed messages in either prompts or repository |
| Custom Advisor rewrites question | Place order before/after Memory Advisor | Know whether memory saves original or rewritten text |
| Custom Advisor adds history manually | Also enable Memory Advisor | Detect prompt duplication and remove one insertion path |
| Stream cancelled mid-way | Fake model emits a few chunks then cancels | Do not claim history was saved completely |
| Model succeeds, repository write fails | Fake repository throws error | Do not report memory durable when readback fails |
| Retry/loop | Same `turnId` re-runs | Do not duplicate tool events or memory per policy |
| TTL/deletion | Conversation transitions to `DELETING` | No in-flight turn recreates messages after deletion |

`ChatMemoryRepository` does not manage user or tenant permissions on its own. Authorization must happen before the `ChatClient` request, and every RAG/Vector Store retrieval path must also filter by permissions. Do not rely on `BaseAdvisor` as a lone post-check for secrets already sent to the model.

## 16. Five Lab Exercises

### Exercise A — Write a BaseAdvisor and Verify Bidirectional Flow

1. Write `TraceAdvisor` as in the example, creating A with order 100 and B with order 200.
2. Register them in reverse order `B, A` in `defaultAdvisors(...)`.
3. Call a mocked `ChatModel` using `call()`.
4. Check the event log: `before:A → before:B → after:B → after:A`.
5. Swap orders, rerun, and explain the new sequence.

**Pass criteria:** prove that `getOrder()` governs ordering, with requests entering and responses exiting in opposite directions.

### Exercise B — Share State via Context, Not Fields

1. Create `DownstreamTimingAdvisor` and a thread-safe metric sink.
2. Send two concurrent requests simulating different delays.
3. Verify start timestamps and durations match the proper request.
4. Intentionally try a version storing `startNanos` in a field to observe race risk.
5. Fix it with `request.mutate().context(...)` and rerun.

**Pass criteria:** no state from turn A appears in B's metrics, without needing `ThreadLocal` or locking the whole Advisor.

### Exercise C — Modify the Prompt While Preserving History

1. Configure `MessageWindowChatMemory` with a test repository.
2. Register `VietnameseExampleAdvisor` alongside `MessageChatMemoryAdvisor`.
3. Send at least two turns with the same `conversationId`.
4. Inspect the final request before `ChatModel` to see where instructions and history sit.
5. Try swapping order and check which text gets saved to memory; confirm no duplicated messages or lost roles.

**Pass criteria:** clearly identify who edits the prompt, who saves history, and the impact of order, rather than guessing from LLM output alone.

### Exercise D — How Does Streaming Differ from Call?

1. Run `call()` to confirm `before` and `after`.
2. Use a fake model producing a stream with a finish-reason chunk and observe `after`.
3. Create a stream cancelled before the finish-reason chunk; check whether `BaseAdvisor` recorded metrics.
4. Use `StreamLifecycleAdvisor` with `doFinally` to record `CANCEL/COMPLETE/ERROR`.
5. Compare outcomes when the stream errors vs. completes normally.

**Pass criteria:** do not equate `BaseAdvisor.after` with a per-token callback or a guaranteed cleanup hook for every stream.

### Exercise E — Privacy, Tool Loops, and Cost

1. Create conversations A and B belonging to two different owners and verify ACLs before `ChatClient`.
2. Verify memory/RAG retrieves only authorized-scope data.
3. Test an Advisor inside vs. outside a tool loop, observing before/after invocation counts.
4. Measure tokens before and after Memory/RAG add context; do not equate message count with token count.
5. Add a retry with the same `turnId` for a simulated task with side effects; block duplicate execution using business state.

**Pass criteria:** the Advisor leaks no data, causes no duplicate side effects, emits cost metrics, and test results prove ordering/repeatability.

## 17. Common Mistakes

| Mistake | Why it is dangerous | How to address |
| --- | --- | --- |
| Implementing identical `adviseCall` and `adviseStream` for simple before/after | Code duplication and semantic drift | Prefer `BaseAdvisor` |
| Using `after` to process every chunk | In streaming, `BaseAdvisor` does not guarantee per-chunk callbacks | Use `StreamAdvisor.doOnNext` when needed |
| Assuming `after` always runs despite errors/cancels | No completed response exists to trigger the hook | Use `try/finally` or `doFinally` appropriately |
| Storing per-request state in singleton fields | Races and cross-request data leaks | Advisor context or scoped turn state |
| Using `ThreadLocal` with Reactor | Reactive pipelines can switch threads | Use Advisor context/Reactor context per contract |
| Rebuilding prompt from a stale request | Drops modifications from earlier Advisors | Always transform from the current request |
| Calling `chain.nextCall` manually inside `before` | Model may run redundantly or out of order | Let default `BaseAdvisor` orchestrate |
| Two Advisors with equal order | No relative ordering guarantee | Assign explicit orders and test |
| Adding memory manually when Memory Advisor already inserts it | Duplicate history, higher tokens | Single owner for insertion/writes |
| Checking permissions only after RAG on the prompt | Unauthorized data was already retrieved | Enforce ACLs before pipeline, filter at backend |
| Logging raw `request/response` | Leaks prompts, PII, tool data | Log reduced-data metrics |
| Relying on a context flag against HTTP retries | Context does not persist across requests | Idempotency keys and business state store |
| Using `maxMessages` as a token budget | Message count differs from tokens/cost | Tokenizer/usage and post-context budget |
| Inferring stream display completion means memory committed | Persistence has a separate lifecycle | Repository readback and turn state |

## 18. Self-Check Questions

1. Which two interfaces does `BaseAdvisor` extend, and which default methods does it provide?
2. Why does using `BaseAdvisor` avoid code duplication between `call()` and `stream()`?
3. At which points in the chain are `before(...)` and `after(...)` invoked?
4. Why does `getOrder()=100` run before `getOrder()=200` on the request path yet after it on the response path?
5. Should you call `nextCall(...)` manually inside `before(...)`? Why or why not?
6. What race condition does `request.mutate().context(KEY, value)` resolve?
7. Why should `startNanos` not be stored in an Advisor bean field?
8. What state can `response.context()` carry from request to response?
9. If the prompt has no `UserMessage` because execution is in a tool round, what should an Advisor that edits user text do?
10. Does `BaseAdvisor.after` run for **every** streaming chunk?
11. Which `BaseAdvisor` step may be skipped if a stream receives `CANCEL` before its final chunk?
12. When do you need `StreamAdvisor` with `doFinally` instead of `BaseAdvisor` alone?
13. If both a Memory Advisor and a `BaseAdvisor` write messages for the same turn, what can happen?
14. Why does an Advisor positioned before RAG not automatically prove it measured final input tokens accurately?
15. Where must `conversationId` ACL checks happen in a multi-user application?
16. Why is context unsuitable for storing idempotency state across HTTP retries?
17. When `ToolCallingAdvisor` executes multiple rounds, what must you watch out for when counting `before` invocations?
18. How can you test an Advisor without depending on non-deterministic responses from a real model?

**Key takeaway:** `BaseAdvisor` lets you centralize logic **before** and **after** the rest of the Advisor Chain processes a request, reusing it across both `call()` and `stream()`. Use `getOrder()` to control placement, `request.mutate().context(...)` to share per-turn state, and always transform from the current request. Never use `after` as a substitute for per-chunk, error, or cancellation callbacks; when deeper lifecycle control is needed, implement `CallAdvisor`/`StreamAdvisor` directly. In Spring AI applications with Memory Advisors, keep authorization boundaries, `ChatMemoryRepository` writes, token budgets, idempotency, and `VectorStore` retrieval crisp so custom Advisors remain both reusable and concurrency-safe.

## References

- [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/advisors/custom.html): guidance on choosing `BaseAdvisor`, passing state through context, handling streaming, and tool loops; cross-check against your active release.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `ChatClientRequest`/`ChatClientResponse` structure, Advisor Chain, ordering, and implementation examples.
- [Spring AI — BaseAdvisor Javadoc 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): `before/after/adviseCall/adviseStream/getScheduler` methods.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): using Memory Advisors and conversation IDs by version.