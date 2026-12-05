# BaseAdvisor and the before/after Extension Points

> **Chapter:** Advisor Chain  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — learn how to manage conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practice message windows, integrating Vector Store, and controlling privacy, cost, and consistency.

## 1. Lesson Objectives

After completing this lesson, you will be able to:

1. Explain how requests and responses flow through an Advisor chain, including before/after ordering by `getOrder()`.
2. Distinguish `BaseAdvisor` from `CallAdvisor` and `StreamAdvisor`; choose the right interface for each need.
3. Implement a `BaseAdvisor` with `before(ChatClientRequest, AdvisorChain)`, `after(ChatClientResponse, AdvisorChain)`, and `getOrder()`.
4. Pass per-turn state via advisor context without concurrent users' requests interfering with one another.
5. Position observability, memory, and semantic retrieval Advisors in the proper order.
6. Understand the limitations of `after` with streaming, exceptions, and tool-calling loops.
7. Design tests that verify ordering, consistency, latency, cost, and privacy.

**Version context:** Primary examples use `org.springframework.ai.chat.client.advisor.api.BaseAdvisor` from the Spring AI 1.0.x, 2.0, and 2.1 branches. APIs from pre-1.0 milestones had different names and signatures. Auto-registered tool calling and certain memory advisors vary by branch; verify the exact Spring AI version resolved by dependency management before deploying to production.

---

## 2. What Problem Does the Advisor Chain Solve?

Consider a Spring AI learning assistant supporting multi-turn conversations:

1. The learner asks: "What was I studying in the previous session?"
2. The application authenticates the user and verifies `conversationId`.
3. Memory retrieves history from `ChatMemory` and `ChatMemoryRepository`.
4. If prior materials are needed, a retrieval step queries a permission-filtered Vector Store.
5. `ChatModel` generates the answer.
6. The application saves the new messages and records latency, tokens, and errors.

Cramming every step into one method makes reordering or reuse difficult. `ChatClient` provides Advisors to compose behaviors sequentially, similar to filters or middleware. Each Advisor sits at a defined position; it can inspect and transform the request before the model sees it, then process the response on the way back.

### 2.1. Visualizing the Chain

~~~mermaid
flowchart LR
    U["Application calls ChatClient"] --> A["Advisor A: instrumentation"]
    A --> B["Advisor B: memory"]
    B --> C["Advisor C: retrieval"]
    C --> M["ChatModel"]
    M --> C2["Response via C"]
    C2 --> B2["Response via B"]
    B2 --> A2["Response via A"]
    A2 --> O["Application receives result"]
~~~

This diagram shows the normal path when all Advisors forward down the chain. A custom `CallAdvisor` can return early or invoke downstream steps multiple times; `BaseAdvisor` provides a simple before/after structure for a single pass.

### 2.2. Inbound and Outbound Paths Are Reversed

With A, B, and C having `getOrder()` values of 10, 20, and 30:

~~~text
Request path:
  A.before(10)
    B.before(20)
      C.before(30)
        ChatModel

Response path:
      C.after(30)
    B.after(20)
  A.after(10)
Application receives result.
~~~

An Advisor that runs earlier on the request path normally runs later on the response path. Therefore, the duration measured by A can include the time spent in B, C, and the model.

### 2.3. When Might the Chain Not Complete End-to-End?

- An Advisor can block a request and produce a response itself; Advisors downstream of it do not run.
- Tool calling or retries can invoke a downstream segment of the chain multiple times.
- Exceptions or stream cancellations can halt execution before a complete response exists.

Consequently, never treat `after` as a callback "guaranteed to run under all circumstances."

---

## 3. Interfaces and Extension Points

### 3.1. Component Roles

| API type | Role | Key takeaway |
| --- | --- | --- |
| `Advisor` | Base interface with `getName()` and `getOrder()`. | Name for identification; order for positioning. |
| `CallAdvisor` | Handles synchronous `call()` path. | Implement `adviseCall(request, chain)` and control `chain.nextCall(request)`. |
| `StreamAdvisor` | Handles reactive `stream()` path. | Implement `adviseStream(request, chain)` returning `Flux<ChatClientResponse>`. |
| `BaseAdvisor` | Interface extending both `CallAdvisor` and `StreamAdvisor`. | Only implement `before`, `after`, `getOrder`; includes default call/stream implementations. |
| `CallAdvisorChain` | Next link in synchronous mode. | `nextCall(request)`. |
| `StreamAdvisorChain` | Next link in streaming mode. | `nextStream(request)`. |
| `ChatClientRequest` | Prompt plus context on the request path. | `prompt()`, `context()`, `mutate()`. |
| `ChatClientResponse` | Result plus context on the response path. | `chatResponse()`, `context()`, and `mutate()`. |

`BaseAdvisor` is an **interface**. In Java, custom classes use `implements BaseAdvisor`, not `extends BaseAdvisor`.

### 3.2. Two Key Signatures

~~~java
ChatClientRequest before(
        ChatClientRequest request,
        AdvisorChain chain
);

ChatClientResponse after(
        ChatClientResponse response,
        AdvisorChain chain
);
~~~

- `before` runs as the request goes down the chain: it can read data, build a new request with `mutate()`, or pass the request through unchanged.
- `after` runs when a response comes back: it can observe, apply controlled transformations, or pass the response through unchanged.
- `BaseAdvisor` provides default `adviseCall` and `adviseStream` methods to invoke the rest of the chain.
- In a standard `BaseAdvisor`, **do not call `chain.nextCall` or `chain.nextStream` from inside `before/after`**; the framework already orchestrates forwarding.

If you need to return early without calling the model, retry a sub-chain, or transform every chunk, the right choice is usually implementing `CallAdvisor` or `StreamAdvisor` directly.

### 3.3. Interface Selection Matrix

| Requirement | Suitable choice | Reason |
| --- | --- | --- |
| Add context before model and inspect response | `BaseAdvisor` | Provides `before`/`after` for both call and stream. |
| Attach correlation ID, measure duration | `BaseAdvisor` | Per-call data carried in context. |
| Block content and respond immediately | `CallAdvisor`, plus `StreamAdvisor` if needed | Direct control over chain forwarding. |
| Retry, loop, or invoke sub-chain multiple times | `CallAdvisor` / `StreamAdvisor` | Must explicitly control when `nextCall` / `nextStream` is called. |
| Modify individual stream chunks | `StreamAdvisor` | `BaseAdvisor.after` only processes chunks with a finish reason. |
| Clean up even on stream error/cancel | `StreamAdvisor` with Reactor terminal signals | `after` is not guaranteed to receive terminal error/cancel signals. |

### 3.4. Beware Old Spring AI Milestone Examples

Some articles written before Spring AI 1.0 GA still use `CallAroundAdvisor`, `StreamAroundAdvisor`, `AdvisedRequest`, and `AdvisedResponse`. In Spring AI 1.0.0, those names were replaced by `CallAdvisor`, `StreamAdvisor`, `ChatClientRequest`, and `ChatClientResponse`.

Do not copy milestone code directly into 1.x/2.x without checking the matching docs and Javadoc.

---

## 4. Processing Order Determined by getOrder

Per the `Ordered` contract:

- **Smaller order runs earlier** on the request path.
- **Larger order runs closer to the model** and typically earlier when the response returns.
- `Ordered.HIGHEST_PRECEDENCE` is the lowest integer bound; `Ordered.LOWEST_PRECEDENCE` is the highest.
- **Two Advisors with the same order have no reliable relative ordering**. When dependencies exist, assign distinct orders.

An example of **application-chosen** ordering:

~~~text
A.getOrder() -> 10
B.getOrder() -> 20
C.getOrder() -> 30
Model        -> end of chain
~~~

These numbers are not the defaults of built-in Spring AI Advisors. Actual order values for Memory Advisors, RAG, and `ToolCallingAdvisor` must be checked for your exact version.

~~~mermaid
sequenceDiagram
    autonumber
    actor App as Application
    participant A as A (10)
    participant B as B (20)
    participant C as C (30)
    participant M as ChatModel
    App->>A: request
    Note over A: A.before
    A->>B: updated request
    Note over B: B.before
    B->>C: updated request
    Note over C: C.before
    C->>M: prompt
    M-->>C: response
    Note over C: C.after
    C-->>B: response
    Note over B: B.after
    B-->>A: response
    Note over A: A.after
    A-->>App: final response
~~~

B sees request changes inserted by A. `A.after` can see response changes from B/C. An **outermost** Advisor is often suitable for measuring total duration or setting trace IDs; an inner Advisor can measure model/retrieval work specifically.

---

## 5. Writing a BaseAdvisor to Measure Request Duration

The first exercise creates an Advisor dedicated to measuring the runtime of the chain segment downstream of it.

### 5.1. Java Implementation

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class RequestTimingAdvisor implements BaseAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(RequestTimingAdvisor.class);

    private static final String START_KEY =
            RequestTimingAdvisor.class.getName() + ".startNanos";

    private final int order;

    public RequestTimingAdvisor(int order) {
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain
    ) {
        return request.mutate()
                .context(START_KEY, System.nanoTime())
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain
    ) {
        Object raw = response.context().get(START_KEY);
        if (raw instanceof Long startedNanos) {
            long elapsedNanos = System.nanoTime() - startedNanos;
            log.info("Inner advisor chain completed in {} ms",
                    elapsedNanos / 1_000_000);
        }

        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }

    // getName() is provided as a default method on BaseAdvisor.
}
~~~

**Walking through the code step by step:**

1. `before` runs first on entry, capturing `System.nanoTime()` to measure duration.
2. The timestamp is stored in `request.context()` via `request.mutate().context(...).build()`.
3. Downstream steps run; context travels with request/response.
4. `after` reads the timestamp from `response.context()` and computes elapsed duration.
5. The method returns `response` intact without altering model output.

`System.nanoTime()` is meant for measuring elapsed intervals, **not** wall-clock timestamps for displaying "user sent at 10:30." If you need request arrival time, capture `Instant.now()` at the appropriate business boundary and store it per policy.

### 5.2. Per-Request State Must Not Be Stored in Mutable Fields

If you write:

~~~java
// Do not use for per-request state.
private long startNanos;

@Override
public ChatClientRequest before(
        ChatClientRequest request, AdvisorChain chain
) {
    startNanos = System.nanoTime();
    return request;
}
~~~

then a single Advisor instance can be invoked concurrently by multiple requests. Request B overwrites `startNanos` before Request A runs `after`, corrupting the timing result.

Using request context prevents this. Namespaced keys (like `RequestTimingAdvisor.class.getName()`) prevent collisions with keys from other Advisors.

### 5.3. When Context Lacks the Key

`after` checks `instanceof Long`. That prevents exceptions when a custom response alters or omits expected context. In production, an unexpectedly missing key may warrant its own metric. Never print raw prompts or sensitive data just to debug a timing anomaly.

### 5.4. Do Not Treat Nested Durations as Independent Segments

If A wraps B, A's duration includes B. For example:

~~~text
A.duration = 180 ms
B.duration = 120 ms
ChatModel = 95 ms
~~~

**Do not add 180 + 120 + 95 to get total request time.** These are nested spans. Spring AI provides built-in Observability for Advisors; in real systems, prefer existing traces/metrics and add custom metrics only when needed.

---

## 6. Registering BaseAdvisor on ChatClient

### 6.1. Registering on the Builder for All Turns

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

public ChatClient newClient(ChatModel model) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    new RequestTimingAdvisor(
                            Ordered.HIGHEST_PRECEDENCE + 100
                    )
            )
            .build();
}
~~~

`defaultAdvisors(...)` applies to calls made through that client.

### 6.2. Registering for a Single Call

~~~java
String answer = chatClient.prompt()
        .user("Explain BaseAdvisor with a Java example.")
        .advisors(
                new RequestTimingAdvisor(
                        Ordered.HIGHEST_PRECEDENCE + 100
                )
        )
        .call()
        .content();
~~~

Use the builder for rules that apply broadly; use per-call registration for rules that apply only in one scenario. Avoid registering **the same capability** in both places, which duplicates logs or side effects.

### 6.3. Pairing with MessageChatMemoryAdvisor

When your project uses a compatible Chat Memory API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

public ChatClient newClientWithMemory(
        ChatModel model,
        ChatMemory memory
) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    new RequestTimingAdvisor(
                            Ordered.HIGHEST_PRECEDENCE + 100
                    ),
                    MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
}
~~~

Each call passes a conversation ID **whose ownership has been verified by the server**:

~~~java
String answer = client.prompt()
        .user("Where did I leave off last time?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

This example targets the `ChatMemory`/`MessageChatMemoryAdvisor` branch. Several legacy Chat Memory APIs are marked deprecated starting in Spring AI 2.1, which introduces Session Memory and corresponding Advisors. Choose configuration according to your version and goals.

**Position in the registration list does not replace `getOrder()`**. If you want timing to wrap memory, ensure its order is smaller. Do not manually inject the same history into the prompt again if the Memory Advisor already handles it.

---

## 7. Writing a BaseAdvisor That Modifies the Request in `before`

Not every Advisor is passive. For example, to remind the model to re-read the question when explaining a Java lesson, we can append a clause to `UserMessage` inside `before`.

### 7.1. ReReadingAdvisor

~~~java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class ReReadingAdvisor implements BaseAdvisor {

    private final int order;

    public ReReadingAdvisor(int order) {
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain
    ) {
        var currentUser = request.prompt().getUserMessage();
        if (currentUser == null
                || currentUser.getText() == null
                || currentUser.getText().isBlank()) {
            return request;
        }

        String question = currentUser.getText();
        String augmented = question
                + "\nRead the question again before answering: "
                + question;

        return request.mutate()
                .prompt(request.prompt().augmentUserMessage(augmented))
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain
    ) {
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
~~~

This snippet illustrates a request transformation, **not a claim that repeating the question always improves quality**. Benchmark on representative conversations and measure tokens, latency, and accuracy.

When tool calling is active, the second model round's request may end with a `ToolResponseMessage` and have no trailing user message. The null check prevents immediate crashes, yet if your intent is only to transform the initial user prompt, place the Advisor **before** the tool loop and verify its exact order.

### 7.2. Transformations to Avoid

A custom `BaseAdvisor` must never arbitrarily:

- Replace `conversationId` with an unverified user-supplied ID.
- Fetch data from another tenant and insert it into the prompt.
- Promote chat text or external documents into a high-privilege `SystemMessage`.
- Log full prompts/responses or user secrets.
- Duplicate history already inserted by a Memory Advisor.
- Persist temporarily retrieved documents as long-term memory without policy governance.

`MessageWindowChatMemory.maxMessages` only caps **message count**, not tokens. Whenever `before` appends lengthy text, the risk of exceeding context limits grows.

---

## 8. Context in the Advisor Chain

### 8.1. Context Lives Only for a Single Call

`ChatClientRequest` holds two pieces of data:

- `prompt()` describes the text/messages being prepared for the model.
- `context()` is a context map for Advisors (and the Advisor itself) to exchange data within a single processing pass.

`ChatClientResponse` also carries context, so values placed in `before` can be read when `after` receives the result. Typical flow:

~~~text
TimingAdvisor.before:
  context["app.timing.startedNanos"] = 1234

MemoryAdvisor.before:
  reads conversationId from context and loads history

RetrievalAdvisor.before:
  reads retrieval scope metadata

ChatModel:
  generates result

TimingAdvisor.after:
  reads context["app.timing.startedNanos"]
~~~

### 8.2. What Metadata Belongs in Context?

| Field | Suitable for context? | Notes |
| --- | --- | --- |
| `startedNanos` | Yes | Ephemeral per-call timing state. |
| `traceId` | Yes, once obtained from a trusted observability layer | Does not by itself prove authorization. |
| `documentCount` | Yes | Just a metric, not proof of document authorization. |
| Verified `conversationId` | Yes, when required by Memory Advisor | Still requires server-side permission checks. |
| Long-term learning preferences | Not sufficient | Requires ChatMemory/Session Memory or a dedicated business store. |
| Payment status | Never treat context as source of truth | Verify against an authoritative billing system. |
| Passwords, access tokens | Never store or log casually | Avoid copying secrets across multiple components. |

Context keys should be namespaced, such as `com.example.TimingAdvisor.startNanos`, so they do not overwrite library or other Advisor keys.

### 8.3. How Does Context Differ from ChatMemory and Vector Store?

| Mechanism | Lifecycle | Purpose |
| --- | --- | --- |
| **Advisor context** | Single invocation and its chain traversal | Pass parameters and transient state between Advisors. |
| **ChatMemory / Session Memory** | Multi-turn conversations per configuration and retention policy | Restore essential conversation messages or events. |
| **Vector Store** | Per indexing and deletion policy | Semantic search over relevant content; requires permission and freshness filtering. |
| **Business store** | Application domain data lifecycle | Authoritative state such as enrollment rights, billing, and progress. |

If you only call `request.mutate().context("learningGoal", ...)` on turn 1, do not assume the value will automatically reappear on turn 2. Context is not persistent memory. To retain knowledge across turns, use an appropriate memory mechanism and retention policy.

### 8.4. Do Not Use Context as a Long-Lived Deduplication Key

An Advisor inside a tool loop or retry can process a request multiple times. A flag like `alreadySaved=true` in context cannot prevent duplicate client retries submitted at different times.

For operations that must execute once—such as recording transactions, sending notifications, or writing an event—use a `requestId`, durable store state, and dedicated idempotency logic. Chain ordering does not substitute for business-layer correctness.

---

## 9. BaseAdvisor in `call()` and `stream()`

### 9.1. Synchronous Path

Call:

~~~java
String answer = client.prompt()
        .user("Explain the role of BaseAdvisor.")
        .call()
        .content();
~~~

`BaseAdvisor` orchestration can be visualized with **pseudocode**:

~~~text
adjustedRequest = before(request, chain)
response = chain.nextCall(adjustedRequest)
adjustedResponse = after(response, chain)
return adjustedResponse
~~~

On a successful non-looping call, `before` runs once before downstream, and `after` runs once when the response returns.

### 9.2. Streaming Path

Example:

~~~java
Flux<String> chunks = client.prompt()
        .user("Explain the Spring AI Advisor chain.")
        .stream()
        .content();
~~~

`BaseAdvisor.adviseStream(...)` provides default chain wiring, with differences compared to `call()`:

1. `before(...)` executes on the `Scheduler` returned by `getScheduler()`. By default that is `Schedulers.boundedElastic()`, allowing blocking work such as JDBC reads when necessary.
2. `after(...)` **runs only for chunks carrying a finish reason**, typically at the end of the stream. Intermediate chunks without a finish reason pass through without invoking `after`.
3. If the stream errors or is cancelled before a finishing chunk arrives, `after` may never execute.

This matters especially for `RequestTimingAdvisor`: it does not measure `time-to-first-token` separately, nor does it guarantee a completion metric when a client cancels a stream. To capture completion, error, and cancellation reliably, implement `StreamAdvisor` directly with Reactor terminal signals.

### 9.3. Behavior Matrix

| Scenario | `before` | `after` |
| --- | --- | --- |
| `call()` succeeds | Runs before remaining chain. | Runs when response returns. |
| `call()` fails downstream | May already have run. | Not guaranteed to run if no response returns. |
| `stream()` completes with finish reason | Runs on configured scheduler. | Runs on the appropriate finishing chunk. |
| Mid-stream chunk | Not re-invoked per chunk. | Does not process intermediate chunks. |
| Stream errors or client cancels early | May already have run. | Not guaranteed to run. |
| Advisor sits inside recursive tool loop | Can run per round. | Can run per round that yields a terminal response. |

Never rely on `after` as your sole `finally` block for closing connections, releasing resources, or recording mandatory failure states.

### 9.4. When Per-Chunk Processing Is Required

A custom `StreamAdvisor` can use Reactor operators to inspect or transform individual chunks:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
) {
    return Mono.just(request)
            .publishOn(Schedulers.boundedElastic())
            .map(this::augmentRequest)
            .flatMapMany(chain::nextStream)
            .map(this::inspectChunk);
}
~~~

This is an **illustrative snippet** assuming the class defines `augmentRequest` and `inspectChunk`. In real code, add Reactor imports, match method types, and isolate per-subscription state.

In streaming, never execute blocking JDBC calls or heavy work directly on the chunk delivery thread. If you need the complete final text for logging or inspection, use a version-appropriate aggregator such as `ChatClientMessageAggregator` rather than ad-hoc buffering.

---

## 10. Combining Memory Advisors with Vector Store Retrieval

### 10.1. Ordering Changes What Subsequent Steps See

A chain designed for conversational Q&A:

~~~mermaid
flowchart TD
    In["Authenticated user"] --> T["Timing.before"]
    T --> Mem["Memory Advisor: inject history"]
    Mem --> RAG["Retrieval Advisor: search relevant content"]
    RAG --> Model["ChatModel"]
    Model --> RAG2["Retrieval response path"]
    RAG2 --> Mem2["Memory response path"]
    Mem2 --> T2["Timing.after"]
    T2 --> Out["Return response"]
~~~

This diagram shows the conceptual model when Advisors forward normally. Memory can supply history before RAG so retrieval has context to resolve phrases like "that issue" or "last session." Reversing the order lets retrieval operate more independently on the current question.

Which order is better depends on your retrieval query design. Stale history can also introduce noise, so never assume **memory before retrieval is always superior**. Measure retrieval and answer quality on representative conversations.

### 10.2. Accounting for Total Token Budget

A Prompt may include:

~~~text
system instruction
+ content added by BaseAdvisor.before
+ ChatMemory history
+ Vector Store document chunks
+ current question
+ tool outputs (if any)
~~~

`MessageWindowChatMemory.maxMessages(12)` caps **message count**, not tokens. If `ReReadingAdvisor` duplicates a long question and retrieval injects many document chunks, cost can climb sharply.

Measure actual tokens sent to the model and p95 latency, not merely `ChatMemory.get(...).size()`. Apply token budgets per source, filter retrieved chunks, and trim according to application goals.

### 10.3. Never Use Advisors as a Substitute for Authorization

A `SystemMessage` instruction saying "only answer using the current user's data" does not stop an unfiltered Vector Store query from fetching another tenant's documents. The API and data layers must enforce:

1. Server-side user/tenant authentication.
2. Ownership verification on `conversationId` before reading `ChatMemory`.
3. `tenantId`, source, and validity filters inside Vector Store queries.
4. Injecting only authorized, grounded data into the prompt.
5. Cross-tenant isolation tests for both `call()` and `stream()`.

Content from history or external sources may carry prompt injection; a `BaseAdvisor` must never promote such snippets into high-privilege system directives.

---

## 11. BaseAdvisor and ToolCallingAdvisor in Spring AI 2.1

### 11.1. The Tool Loop Changes How Often Advisors Run

In Spring AI 2.1, `ChatClient` auto-configures `ToolCallingAdvisor` in the chain. A single user request can cause the model to call tools, receive tool results, and run additional model turns.

- An Advisor with a **smaller order** than `ToolCallingAdvisor` sits outside the tool loop and typically runs **once per user turn**.
- An Advisor with a **larger order** sits inside the tool loop and can run **on every model invocation**.
- Similarly, for another recursive advisor like a retry validator, Advisors downstream of it can execute multiple times.

### 11.2. Reference Default Orders in 2.1

| Advisor | Default order (per 2.1 docs) | Position |
| --- | --- | --- |
| `SessionTurnAdvisor`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` | `HIGHEST_PRECEDENCE + 200` | Before the tool loop. |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Wraps tool rounds. |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Inside the tool loop. |
| `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor` | `0` | Inside the loop by default. |
| `ChatModelCallAdvisor` / `ChatModelStreamAdvisor` | `LOWEST_PRECEDENCE` | End of chain, calls the model. |

These values belong to the **2.1 branch**; they can be customized via builders and may change across upgrades. Do not assume these exact orders hold on 1.x.

Example layout:

~~~text
RequestTimingAdvisor (low order, outside loop)
  ToolCallingAdvisor
    Memory / Retrieval Advisor (higher order, inside loop)
      ChatModel
~~~

Place `TimingAdvisor` outside the loop to measure the entire request. Place an Advisor inside the loop to measure each round. If auditing per turn, avoid emitting duplicate events caused by Advisor placement.

### 11.3. Watch the Prompt on Later Rounds

On the second round, the request may contain tool results rather than a fresh user question. Never assume `request.prompt().getUserMessage()` always has text. If a transformation targets only the initial user utterance, place the Advisor before the loop and guard against missing user messages.

Likewise, when a Memory Advisor manages history inside the tool loop, clarify which component appends tool messages to avoid duplicate injection or dropped intermediate messages.

### 11.4. Side Effects and Idempotency

An Advisor that sends notifications or writes to a DB may be re-executed due to:

- `ToolCallingAdvisor` running multiple rounds.
- A validator triggering a model retry.
- Client retries after timeouts.
- A user resubmitting the same action.

Never rely on mutable fields or context to guarantee **exactly-once** execution. Implement `requestId`/`operationId`, unique constraints, and explicit business state transitions.

---

## 12. What Happens When before/after Fails?

### 12.1. Exception in `before`

~~~text
A.before() -> OK
B.before() -> throws exception
C.before() -> never ran
ChatModel  -> never called
A.after()  -> not guaranteed to run
~~~

Never open transactions or acquire critical resources in `before` assuming `after` will always close them. For guaranteed cleanup, manage `try/finally` where you control the actual call (e.g., a custom `CallAdvisor`) or use terminal signals in `StreamAdvisor`.

### 12.2. Model or Repository Failures

A request may call the model successfully yet fail when the Memory Advisor writes the reply to JDBC. Conversely, the model may time out before returning a response. Observing request/response in `BaseAdvisor` does not create a single distributed transaction spanning:

~~~text
read ChatMemory -> retrieve Vector Store -> call model -> write ChatMemory
~~~

When consistency matters, define retry policies, idempotency, per-conversation serialization, error metrics, and accurate user-facing error states.

### 12.3. `after` and What the User Sees

Suppose a custom Advisor modifies the answer text in `after`. If the Memory Advisor persisted the reply **before** that modification while the application returns the modified text, history on the next turn will diverge from what the user actually saw.

Before altering responses, verify:

- Which Advisor saves messages to `ChatMemory`/Session Memory?
- Does it sit before or after your custom Advisor on the request path?
- When does its `after` run on the response path?
- Is the persisted text the raw output or the transformed output?
- Does streaming preserve expected metadata and finish reasons?

If transformation is unnecessary, returning `response` unchanged is far easier to verify.

### 12.4. When an Advisor Short-Circuits or Serves from Cache

A `CallAdvisor` can return a response without calling `chain.nextCall`, such as from a cache or guardrail. Advisors **downstream of the short-circuit** do not run. Outer Advisors still receive the response on the normal return path.

Therefore, never place a mandatory audit step downstream of an Advisor that may short-circuit and assume the audit always runs. Define execution scope and failure paths explicitly.

---

## 13. Production Observability and Security

### 13.1. Built-In Observability

Spring AI provides Advisor observations/traces, typically under `spring.ai.advisor` with attributes such as name and order. An outer Advisor's duration generally includes the time of Advisors nested inside it.

In production, monitor:

| Metric | Meaning | Proper interpretation |
| --- | --- | --- |
| p50/p95 total latency | Response speed. | Separate ordinary requests from long sessions. |
| Input/output tokens | Model cost drivers. | History + retrieval + prompt augmentation all contribute. |
| Tool loop rounds | Model invocations per user request. | Advisors inside the loop execute multiple times. |
| Memory read/write errors | Context durability health. | A successful model reply does not prove JDBC persistence succeeded. |
| Retrieval errors | External knowledge availability. | Track timeouts, filter errors, and stale documents. |
| Authorization violations | Tenant leakage or misreads. | Hard requirement, never traded off for answer quality. |

Never log verbatim prompts/responses just to collect metrics. When diagnostic payloads are required, enforce redaction, access controls, sampling, and retention limits.

### 13.2. Context, Memory, and the Right to Forget

`ChatMemory.clear(conversationId)` deletes history managed by the configured memory backend; it does not automatically purge embeddings, summaries, logs, or other replicas. A `BaseAdvisor` may help tag sources or check deletion state, but real erasure workflows must coordinate across all stores under data governance policies.

Retaining many messages to boost answer quality also increases token cost and data exposure. Set appropriate window bounds, retain only necessary data, and enforce access checks on retrieval.

---

## 14. Step-by-Step Practice

### Exercise A — Verify before/after Order

Create three minimal `BaseAdvisor` classes A, B, and C with `getOrder()` returning 10, 20, and 30. In a test harness, record event names into a separate collector containing no chat content. Run a successful `call()` without triggering tools.

**Expected output:**

~~~text
A.before
B.before
C.before
C.after
B.after
A.after
~~~

Swap registration order. As long as `getOrder()` values stay unchanged, the expected sequence remains identical. Test two Advisors with equal orders and explain why undefined relative order must never be part of your contract.

### Exercise B — Safe Duration Measurement

1. Register `RequestTimingAdvisor` with a lower order than the Advisors you want to wrap.
2. Trigger two concurrent requests.
3. Verify the two durations never mix.
4. Compare with Spring AI observations/traces (if enabled).
5. Explain why nested span durations must not be summed together.

**Passing criteria:** no mutable instance fields holding per-request state; metrics contain no sensitive data.

### Exercise C — Compare with ReReadingAdvisor Enabled

1. Create three short questions and three long questions about Spring AI.
2. Call the model without this Advisor, recording answers, tokens, and latency.
3. Repeat the same question set with the Advisor enabled.
4. Score quality using predefined criteria and note the cost increase.
5. Test a prompt with no user message during a tool loop.

**Passing criteria:** code handles missing user messages cleanly without crashing; you do not conclude that repeating questions always improves model output.

### Exercise D — Memory and Vector Store

1. Create two demo conversations for two distinct users.
2. For user A, first state `"I am learning JDBC on PostgreSQL"`.
3. Next turn, ask `"Are there docs about my error?"`.
4. Inspect history retrieved by the Memory Advisor and documents retrieved from Vector Store.
5. Deliberately swap memory/retrieval order and compare.
6. Verify user B's data can never be retrieved.

**Passing criteria:** understand how ordering affects retrieval context; authorization remains enforced at the data source.

### Exercise E — Streaming and Cancellation

1. Call `stream()` with a `BaseAdvisor` recording `before`/`after` events.
2. Count chunks and locate the chunk carrying a finish reason.
3. Confirm `after` does not run on every intermediate chunk.
4. Cancel the stream early and check which callbacks executed.
5. Propose a `StreamAdvisor` to observe terminal signals where needed.

**Passing criteria:** never rely on `BaseAdvisor.after` as a universal `finally` block.

### Exercise F — Tool Loops and Idempotency

1. On Spring AI 2.1 with `ToolCallingAdvisor`, place one Advisor before the tool loop and one Advisor after the tool loop.
2. Use a mock request requiring multiple tool rounds.
3. Count `before/after` invocations for each Advisor.
4. If side effects exist, add a `requestId` and test retries.
5. Design a mechanism preventing duplicate business records from being created.

**Passing criteria:** Advisor invocation counts match chain position; exactly-once operations rely on durable controls outside context.

### Minimum Test Matrix

| Scenario | Assertion to verify |
| --- | --- |
| Three Advisors ordered 10/20/30 | `before` ascending, `after` descending. |
| Context across both paths | `after` reads the exact key written in `before`. |
| Two concurrent requests | Timings/context never cross-contaminate. |
| `before` modifies prompt | Model receives modified text exactly once. |
| `after` observes only | Response remains unaltered when no edit is intended. |
| `before` or model errors | Never assume `after` always runs. |
| Stream completes | `after` runs on the chunk carrying finish reason. |
| Stream cancelled early | Cleanup does not rely solely on `after`. |
| Multi-round tool loop | Advisor execution count matches order placement. |
| Memory + RAG | No duplicated history and strict tenant isolation. |
| Retry same request | Side effects do not duplicate per business rules. |
| Unauthorized user | `ChatMemory`/Vector Store access blocked before any data leaks. |

---

## 15. Common Pitfalls

**Pitfall 1 — Calling `nextCall` manually inside `BaseAdvisor.before`.**  
`BaseAdvisor` already orchestrates forwarding. When you need manual control, implement `CallAdvisor`/`StreamAdvisor` directly.

**Pitfall 2 — Relying on argument order in `defaultAdvisors`.**  
Execution order is governed by `getOrder()`. Two Advisors with equal orders have no guaranteed relative sequence.

**Pitfall 3 — Storing timing start values in a mutable field.**  
A single instance is shared across requests; use per-call context instead.

**Pitfall 4 — Treating `after` as a `finally` block.**  
Exceptions, cancellations, or special responses can bypass `after`. Handle errors and cleanup where actual call flow is controlled.

**Pitfall 5 — Using `BaseAdvisor` to inspect every stream chunk.**  
`after` runs by default only on chunks with a finish reason, not every token.

**Pitfall 6 — Re-appending the user question on every tool round.**  
Later rounds may contain only tool responses. Check message types and placement relative to the tool loop.

**Pitfall 7 — Treating context as a memory store.**  
Context only holds state for a single call; cross-turn memory requires a store with a proper lifecycle.

**Pitfall 8 — Injecting history manually when a Memory Advisor is active.**  
The prompt gets duplicated content, inflating tokens and hurting accuracy.

**Pitfall 9 — Replacing authorization checks with prompt instructions.**  
Filter tenant, user, and data sources at the data layer before anything enters the prompt.

**Pitfall 10 — Relying on the chain to provide distributed transactions.**  
Memory, Vector Store, model, and business DB do not share a single transaction; use idempotency, state tracking, and proper error handling.

---

## 16. Pre-Deployment Checklist

- [ ] Spring AI version and exact `BaseAdvisor` signatures verified.
- [ ] `BaseAdvisor` used only for standard before/after logic; direct interfaces chosen when manual call/stream control is required.
- [ ] `getOrder()` values chosen explicitly according to Advisor dependencies.
- [ ] No reliance on ordering between two Advisors sharing the same order.
- [ ] Per-call state stored in context using namespaced keys.
- [ ] Zero per-request state held in shared instance fields.
- [ ] `before` transforms prompts intentionally without duplicating content.
- [ ] `after` is not assumed to run unconditionally on exceptions/cancellations.
- [ ] Streaming tested for final chunk, errors, and early cancellation.
- [ ] Relative position against `ToolCallingAdvisor` verified for the deployed version.
- [ ] Important side effects protected by idempotency and business constraints.
- [ ] `ChatMemory` history and Vector Store results enforce user/tenant authorization.
- [ ] Tokens, latency, and errors monitored without logging sensitive data.
- [ ] Tests cover ordering, concurrency, errors, retries, and how memory stores transformed responses.
- [ ] Retention, expiration, and deletion policies cover all related data stores.

## 17. Self-Assessment Questions

1. Why does A with the lowest order run first in `before` yet last in `after`?
2. How does `BaseAdvisor` differ from `CallAdvisor` when a request must be blocked before calling the model?
3. Inside a `BaseAdvisor`, why must you not call `chain.nextCall` from `before`?
4. Why is `private long startNanos` unsafe under concurrent callers?
5. Does Advisor context persist user preferences across turns by default?
6. What can change when placing a Memory Advisor before a Retrieval Advisor?
7. Why does `maxMessages(12)` not represent a token budget?
8. During streaming, how many chunks does `BaseAdvisor.after` process?
9. If a stream is cancelled early, should `after` be your sole resource-cleanup mechanism?
10. How many times might an Advisor placed after `ToolCallingAdvisor` run in one request?
11. Why is durable-layer idempotency needed for once-only operations?
12. Why cannot a prompt saying "do not reveal other users' data" replace Vector Store permission filtering?
13. If `after` edits the response after the Memory Advisor has already saved it, what consistency issue arises?

**Answer hints:** (1) the chain behaves like a stack; (2) `CallAdvisor` decides directly whether to forward or return early; (3) `BaseAdvisor` already handles forwarding; (4) per-call state gets overwritten; (5) no, requires memory/repository; (6) retrieval may see injected history; (7) message count differs from tokens and other prompt sections exist; (8) only chunks carrying a finish reason, usually the final chunk; (9) no; (10) once per tool round; (11) loops/retries can repeat side effects; (12) security must be enforced at the data source; (13) saved history diverges from what the user actually saw.

---

## 18. References

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor interfaces, chains, and extension APIs.
- [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor.before/after` examples, context, streaming, and recursive advisors. Note this is snapshot documentation; verify against your project's stable version.
- [Spring AI — Advisors & Order (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/index.html): ordering, tool loops, and built-in Advisors.
- [BaseAdvisor Javadoc — Spring AI 1.0.1](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): `before`, `after`, `adviseCall`, and `adviseStream` signatures.
- [BaseAdvisor Javadoc — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): 2.1 branch API.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): registering Advisors on builder/per-call and context parameters.

### Takeaway

`BaseAdvisor` lets you add behavior **before** a request descends into the rest of the chain and **after** the response returns. Accurate coordination relies on `getOrder()`, per-call context, understanding how `call()` and `stream()` differ, and knowing whether your Advisor sits inside or outside tool/retry loops. Conversation memory, semantic retrieval, privacy, and business transactions still require dedicated management mechanisms; a custom Advisor is most useful when it does one concrete, testable thing without duplicating data or side effects.
