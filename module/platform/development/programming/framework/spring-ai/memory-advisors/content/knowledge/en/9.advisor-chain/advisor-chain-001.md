# Advisor, getName, and getOrder in the Processing Chain

> **Chapter:** Advisor Chain  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Context:** Managing conversational context with `ChatMemory`, `ChatMemoryRepository`, Advisors attached to `ChatClient`, combining semantic memory from `VectorStore`, and controlling privacy, cost, and consistency.  
> **API branch for examples:** Spring AI **2.0.x**, Java **17+**. Cross-check the API and default ordering when upgrading to another branch.

## 1. Why Does the Advisor Chain Need Explicit Ordering?

In a Spring AI application, a single model call often has to perform multiple tasks: identifying the user and conversation ID, injecting history into the prompt, retrieving relevant documents, blocking invalid requests, calling the model, saving new memory entries, and tracking costs. Spring AI organizes these reusable tasks into **Advisors** attached to `ChatClient`.

In the **SPRING_AI_MEMORY_ADVISORS** module, ordering is not a cosmetic detail. For example:

- If an access control check runs after an Advisor that reads memory, the application may have already retrieved someone else's context before blocking the request.
- If an Advisor that rewrites the question runs before the vector search step, the retrieval results may differ from searching with the original question.
- If logging happens outside the memory Advisor, it may see the request **before** history is merged into the prompt; logging inside may see longer and more sensitive content.
- If an Advisor that writes memory only sees the final answer after the tool loop, it will not automatically save every intermediate tool call/response.

Two methods sit at the center of how Spring AI orchestrates the chain:

- **`getName()`:** returns the name of the Advisor, used for identification in observability, logging, and chain analysis.
- **`getOrder()`:** returns an integer representing priority; **the smaller the number, the earlier the Advisor runs on the request path**.

The goal of this lesson is to understand the API contract clearly, trace request/response ordering accurately, write a simple custom Advisor, combine memory and retrieval appropriately, and detect common production pitfalls.

## 2. What Is an Advisor? Spring AI Interfaces

An `Advisor` is not the model itself; it is a component that **wraps** part or all of the model invocation workflow. An Advisor can read/transform the request, invoke the next step, read/transform the response, update the context, or refuse to continue the chain.

Key interfaces on the Spring AI 2.0.x branch:

```java
// Excerpted API signatures to show relationships; not a standalone Java file.
public interface Advisor extends org.springframework.core.Ordered {
    String getName();
}

public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain);
}

public interface StreamAdvisor extends Advisor {
    reactor.core.publisher.Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain);
}

public interface CallAdvisorChain extends AdvisorChain {
    ChatClientResponse nextCall(ChatClientRequest request);
    List<CallAdvisor> getCallAdvisors();
}

public interface StreamAdvisorChain extends AdvisorChain {
    reactor.core.publisher.Flux<ChatClientResponse> nextStream(
            ChatClientRequest request);
    List<StreamAdvisor> getStreamAdvisors();
}
```

**Packages of the types:** `Advisor`, `CallAdvisor`, `StreamAdvisor`, `CallAdvisorChain`, and `StreamAdvisorChain` belong to `org.springframework.ai.chat.client.advisor.api`; `ChatClientRequest` and `ChatClientResponse` belong to `org.springframework.ai.chat.client`. Distinguishing these packages avoids import errors when writing an Advisor.

| Component | Role | Example |
| --- | --- | --- |
| `Advisor` | Common contract with `getName()` and extending `Ordered` | Parent interface |
| `CallAdvisor` | Handles synchronous `.call()` invocations | Policy check or timing measurement |
| `StreamAdvisor` | Handles asynchronous `.stream()` flows | Stream event metrics, Flux transformation |
| `CallAdvisorChain` | Continues to the next link via `nextCall` | Invoking retrieval step then model |
| `StreamAdvisorChain` | Continues the streaming chain via `nextStream` | Returning `Flux<ChatClientResponse>` |
| `ChatClientRequest` | Holds the unsealed `Prompt` and accompanying context | `request.prompt()`, `request.context()` |
| `ChatClientResponse` | Holds `ChatResponse` and the chain's context | `response.chatResponse()`, `response.context()` |

Spring AI also provides `BaseAdvisor` for implementations following the `before()/after()` pattern. In this lesson, we implement `CallAdvisor` directly to make the control flow explicit.

## 3. Role of getName()

`getName()` returns a `String` used to identify the Advisor in the chain. For example:

```java
@Override
public String getName() {
    return "LearningMemoryTraceAdvisor";
}
```

Names are useful when:

1. Finding the Advisor that is increasing latency when inspecting traces/metrics.
2. Auditing the list of Advisors wired into a `ChatClient`.
3. Identifying which component modified the prompt or blocked the request.
4. Analyzing logs when multiple layers perform retrieval, memory persistence, and safety checks.

### Naming Guidelines

- Choose names that are **stable, meaningful, and distinguishable** among Advisors used together in the same chain.
- If creating multiple instances of the same class for different responsibilities, provide distinct names such as `"tenant-access-check"` and `"memory-window-trace"`.
- Avoid putting user IDs, API keys, private data, or per-request dynamic values into `getName()`.
- `getName()` **does not determine execution order**; renaming does not change position in the chain. Ordering must go through `getOrder()`.

The documentation refers to this as a **unique** name. Applications should ensure distinctiveness when configuring Advisors, though you should not assume every library version automatically rejects all duplicate-name cases.

## 4. Role of getOrder()

`Advisor` extends `org.springframework.core.Ordered`, so every Advisor has `int getOrder()`. Spring AI sorts Advisors by this value before executing the chain.

| `getOrder()` | Request-path priority | Meaning |
| ---: | --- | --- |
| `-100` | Earlier | Runs before `0` and `100` |
| `0` | Middle | Runs after `-100`, before `100` |
| `100` | Later | Runs after `0` |

Spring constants:

```java
Ordered.HIGHEST_PRECEDENCE == Integer.MIN_VALUE; // -2147483648
Ordered.LOWEST_PRECEDENCE  == Integer.MAX_VALUE; //  2147483647
```

Therefore, **negative values with larger magnitude generally have higher priority than `0`**. Given two Advisors `A(-100)` and `B(100)`, A runs before B on the request path, even if B was declared first in `defaultAdvisors(...)`.

### Do Not Share the Same Order If Order Matters

If two Advisors both return `getOrder() == 0`, **their relative order is not guaranteed**. Even if one run appears to match declaration order, that is not a contract to rely on. Assign distinct values to Advisors that depend on each other:

```text
Access control check:  -100
Input normalization:    -50
Data retrieval:         100
Completion logging:     200
```

This is only an illustrative ordering among **custom Advisors**. When combining with Spring AI's memory or tool advisors, you must also consider default orders (Section 10); a value of `-100` does not mean "first in the entire chain."

**Note on calculating order:** expressions like `Ordered.HIGHEST_PRECEDENCE + 200` add to `Integer.MIN_VALUE` to reserve an early-priority range. Avoid adding/subtracting past the `int` bounds or overriding framework Advisor orders without understanding the consequences.

## 5. Request and Response Paths Form a Stack

Suppose there are three custom Advisors:

| Advisor | getName() | getOrder() |
| --- | --- | ---: |
| A | `"validate"` | `-100` |
| B | `"retrieve"` | `0` |
| C | `"trace"` | `100` |

Execution order:

```text
REQUEST:
A.before -> B.before -> C.before -> ChatModel.call()

RESPONSE:
ChatModel.call() -> C.after -> B.after -> A.after
```

```mermaid
sequenceDiagram
    participant Client as ChatClient
    participant A as A (-100)
    participant B as B (0)
    participant C as C (100)
    participant LLM as ChatModel
    Client->>A: ChatClientRequest
    Note over A: before A
    A->>B: chain.nextCall(request)
    Note over B: before B
    B->>C: chain.nextCall(request)
    Note over C: before C
    C->>LLM: nextCall -> call model
    LLM-->>C: ChatClientResponse
    Note over C: after C
    C-->>B: response
    Note over B: after B
    B-->>A: response
    Note over A: after A
    A-->>Client: final response
```

Rules to remember:

- **Smallest order -> first on the request path.**
- **Smallest order -> last on the response path.**
- An Advisor sitting **outside** another Advisor can act before sending the request down and after receiving the response back.
- The final link is provided by the framework to invoke `ChatModel`. You do not need to write a terminal Advisor for standard `ChatClient` usage.

If you want a task to run **first in both directions**, you cannot achieve that with a single standard Advisor just by changing `getOrder()`: one position in the stack always yields symmetric before/after ordering. Split it into separate Advisors or design the logic/context accordingly.

## 6. Complete Java Example: TraceCallAdvisor

The example below implements an Advisor that records only **phase names**, without logging the learner's prompt or answer. This is a safer way to observe ordering without accidentally leaking private data into logs.

```java
package com.example.springai.advisor;

import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class TraceCallAdvisor implements CallAdvisor {

    private final String name;
    private final int order;
    private final Consumer<String> recorder;

    public TraceCallAdvisor(
            String name, int order, Consumer<String> recorder) {
        this.name = Objects.requireNonNull(name);
        this.order = order;
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        recorder.accept(name + ".before");

        // This is the point that delegates processing to the next advisor.
        ChatClientResponse response = chain.nextCall(request);

        recorder.accept(name + ".after");
        return response;
    }
}
```

`getName()` and `getOrder()` are properties of the **instance**; `adviseCall()` is the logic that executes on each request. In this example, `nextCall(request)` is invoked **exactly once**, so a normal request passes through the rest of the chain once.

> If `nextCall()` throws an exception, the `".after"` line in this example will not run. To capture both success and failure outcomes, use `try/finally` or catch errors intentionally; when using `finally`, distinguish a "finished" event from a "succeeded" event.

### 6.1. Self-Checking Metadata Order Without Calling a Model

```java
import java.util.Comparator;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;

Queue<String> events = new ConcurrentLinkedQueue<>();

CallAdvisor late = new TraceCallAdvisor("late", 100, events::add);
CallAdvisor early = new TraceCallAdvisor("early", -100, events::add);
CallAdvisor middle = new TraceCallAdvisor("middle", 0, events::add);

List<String> orderedNames = List.of(late, early, middle).stream()
        .sorted(Comparator.comparingInt(CallAdvisor::getOrder))
        .map(CallAdvisor::getName)
        .toList();

// ["early", "middle", "late"]
System.out.println(orderedNames);
```

This checks **metadata and sorting rules**, without executing `adviseCall` or `ChatClient`. It requires no network or API key. To test actual runtime ordering, see the next section.

### 6.2. Attaching Advisors to ChatClient

```java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

// chatModel is already provided by a model starter or configuration bean.
Queue<String> events = new ConcurrentLinkedQueue<>();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new TraceCallAdvisor("late", 100, events::add),
                new TraceCallAdvisor("early", -100, events::add),
                new TraceCallAdvisor("middle", 0, events::add))
        .build();

String answer = chatClient.prompt()
        .user("Give one use case for ChatMemory.")
        .call()
        .content();

System.out.println(events);
```

If the call completes normally, the **relative event order among the three Advisors above** will be:

```text
early.before
middle.before
late.before
late.after
middle.after
early.after
```

With Spring AI 2.0.x `ChatClient`, the framework may also automatically add Advisors for tool calling and the model; they do not appear in the queue because we only record events from the three `TraceCallAdvisor` instances. Running the real example requires a working `ChatModel`, provider configuration, and may incur cost.

## 7. The Chain Is Not a One-Way Callback List

At each Advisor, you have three main handling options:

1. **Read or modify the request**, then call `chain.nextCall(updatedRequest)`.
2. **Forward and process the response**, receiving the result from `chain.nextCall` and transforming or recording information before returning it.
3. **Short-circuit the chain** when an appropriate result is already available or when the request must be blocked; in that case, the Advisor is responsible for how the result/error is reported.

For example, a policy Advisor that detects a user lacks access to a conversation ID can **throw a business exception** before calling `nextCall`. The request will not reach inner Advisors. This is an additional defense layer; authorization checks at the API/service layer still need to be enforced independently.

Do not call `nextCall` twice in a regular Advisor: doing so can invoke the model twice, incur extra cost, write duplicate memory, or produce unpredictable results. Only **intentionally recursive**, retry, or orchestration Advisors should invoke the downstream chain multiple times, with explicit call limits, error handling, and idempotency policies.

### ChatClientRequest and ChatClientResponse

These classes hold the main payload and a `context` map for Advisors to coordinate:

```java
ChatClientRequest updated = request.mutate()
        .context("app.trace.phase", "memory-checked")
        .build();

ChatClientResponse response = chain.nextCall(updated);

Object phase = response.context().get("app.trace.phase");
```

The snippet puts **non-sensitive metadata** into the context; `ChatClientRequest`/`ChatClientResponse` provide corresponding builder/mutate APIs. Avoid mutating `request.context()` directly as a shared global mutable map; prefer building a new request via `mutate().context(...).build()` and passing the new request down the chain.

`context` passes data between Advisors within **a single invocation**; it does not replace `ChatMemoryRepository` for storing multi-turn messages, nor does it automatically guarantee that state persists across the next invocation. Do not place API keys, session tokens, raw prompts, or unnecessary PII in the context.

## 8. Synchronous and Streaming Advisors

`CallAdvisor` handles requests of the form `chatClient.prompt().call()`. To make the logic also work for `.stream()`, you must implement `StreamAdvisor`. Implementing only `CallAdvisor` and assuming it always runs during streaming can silently drop checks, tracing, or memory on the streaming path.

Example of a stream Advisor that records **subscription start and termination**, without storing chunk content:

```java
package com.example.springai.advisor;

import java.util.Objects;
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

public final class StreamLifecycleAdvisor implements StreamAdvisor {
    private final String name;
    private final int order;
    private final Consumer<String> recorder;

    public StreamLifecycleAdvisor(
            String name, int order, Consumer<String> recorder) {
        this.name = Objects.requireNonNull(name);
        this.order = order;
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            recorder.accept(name + ".subscribed");
            return chain.nextStream(request)
                    .doFinally(signal ->
                            recorder.accept(name + ".terminated:" + signal));
        });
    }
}
```

Key differences to understand:

- A `Flux` is typically executed upon **subscription**; the time the method is called and the time the response completes can differ.
- `doFinally` runs on completion, error, or subscription cancellation; `CANCEL` is not a successful completion.
- A single model message may be split across many chunks. Do not treat each chunk as a completed chat turn to save into `ChatMemory`.
- If you need to read the full content before measuring or inspecting it, you must aggregate with bounded memory and handle cancellation; Spring AI documentation provides `ChatClientMessageAggregator` for scenarios that observe the complete response.

In this lesson, `TraceCallAdvisor` and `StreamLifecycleAdvisor` can be registered separately for demonstration. In an application needing the same policy for both `call()` and `stream()`, design **one Advisor implementing both interfaces** or components sharing the same rule, and test both execution paths.

## 9. Registering Default Advisors and Per-Request Advisors

Spring AI lets you attach Advisors at the `ChatClient.Builder` level:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new TraceCallAdvisor("outer-check", -100, events::add),
                new TraceCallAdvisor("inner-trace", 100, events::add))
        .build();
```

Or add one for a single request:

```java
String answer = chatClient.prompt()
        .user("What does ChatMemory store?")
        .advisors(new TraceCallAdvisor("one-request", 50, events::add))
        .call()
        .content();
```

**Execution order still depends on `getOrder()`**, not on the position written in `defaultAdvisors(...)` or when `advisors(...)` is called. A request uses the default Advisors plus any Advisors declared for that turn, after the framework applies its chain building and sorting rules.

For context parameters, use `.advisors(a -> a.param(key, value))`:

```java
String answer = chatClient.prompt()
        .user("What was I studying in the previous lesson?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

This snippet requires a memory Advisor to already be registered and `conversationId` to be resolved/authorized by the backend. **Adding a parameter does not automatically register `MessageChatMemoryAdvisor`**. Merely declaring `defaultAdvisors(...)` also does not automatically supply a conversation ID to the request.

## 10. Ordering When Combining Memory, Vector Store, and Tool Calling

In Spring AI 2.0.x, `MessageChatMemoryAdvisor` loads history from `ChatMemory` and saves user/assistant turns via `ChatMemoryRepository`. `QuestionAnswerAdvisor` can fetch documents from a `VectorStore` for RAG, while `VectorStoreChatMemoryAdvisor` retrieves conversational memories semantically. These Advisors alter the context sent to the model, so you must inspect their **actual order**, not just the configuration list.

### 10.1. Memory and RAG

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel, chatMemory, and vectorStore are configured elsewhere.
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory).build();
var ragAdvisor = QuestionAnswerAdvisor.builder(vectorStore).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor, ragAdvisor)
        .build();

String answer = client.prompt()
        .user("Relate the current question to what I have already studied.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Do not assume "memory runs before RAG" simply because it appears earlier in the `defaultAdvisors` call. On the Spring AI 2.0.x branch, memory usually has very early priority, but the order of every Advisor should be verified via `getOrder()` on the constructed object.

Example printing info to confirm:

```java
System.out.println(memoryAdvisor.getName()
        + " order=" + memoryAdvisor.getOrder());
System.out.println(ragAdvisor.getName()
        + " order=" + ragAdvisor.getOrder());
```

**Distinguishing RAG from memory:** `QuestionAnswerAdvisor` retrieves knowledge from a vector store to answer questions; `VectorStoreChatMemoryAdvisor` retrieves semantically relevant conversation content. Similarity retrieval does not guarantee chronological order, so it must not replace a transcript with `sequenceId` when tracking how decisions evolved.

### 10.2. Memory Outside the Tool Loop: Default in the 2.0.x Branch

Spring AI 2.0.x automatically registers `ToolCallingAdvisor` in `ChatClient`, unless intentionally disabled. According to the documentation for this branch:

| Advisor | Default `getOrder()` | Relative position |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | **Outside** the tool loop: reads memory first, saves final answer afterward |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | **Inside** the execution loop wrapped by the memory Advisor |
| Business Advisor with order `0` | `0` | Inside (after) both Advisors above, if registered together |

Because `Integer.MIN_VALUE + 200` is smaller than `Integer.MIN_VALUE + 300`, the memory Advisor runs before the tool Advisor on the request path and runs after the tool loop finishes on the response path.

```mermaid
flowchart TD
    M["Memory Advisor (+200)<br/>reads conversation history"] --> T["ToolCallingAdvisor (+300)<br/>manages multi-round model/tool loop"]
    T --> L["Model / Tool / Model ..."]
    L --> T2["ToolCallingAdvisor<br/>completes turn"]
    T2 --> M2["Memory Advisor<br/>writes user + final assistant"]
    M2 --> R["ChatClient returns response"]
```

In the default configuration, the memory Advisor **does not see all intermediate tool calls and tool responses**. This is intentional for safety because many traditional `ChatMemoryRepository` implementations do not yet fully support those message types.

If you want to place the memory Advisor **inside the tool loop**, you must set its order greater than the tool Advisor's, such as `HIGHEST_PRECEDENCE + 400`, while ensuring the repository can store tool messages and avoiding duplicate writes. For the auto-registered tool Advisor, Spring AI provides mechanisms to coordinate internal conversation history; when creating a custom tool Advisor, consult the version-specific docs on disabling internal history. Do not change the order just to "see more messages" without a concrete requirement and tool-flow testing.

### 10.3. Do Not Accidentally Attach Two Overlapping Memory Advisors

If both `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` are registered, they may both inject historical data using **two different strategies**: a recent message window and semantic retrieval. You should check:

- Is the same old content being added twice to the prompt?
- Do the Advisors have the same order or modify the system/user message in conflicting ways?
- Is vector retrieval partitioned by tenant and conversation ID?
- Does content deleted from the repository still remain in the vector index?
- Are total tokens and costs increasing unexpectedly?

Registering multiple Advisors with distinct purposes is valid when explicitly configured; do not assume adding Advisors automatically keeps memory consistent across all data stores.

## 11. Common Pitfalls with getName/getOrder

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| Advisor runs out of declaration order | Framework sorts by `getOrder()` | Print `getName/getOrder` and assign distinct values |
| Response runs in "reverse" order | Chain is a stack; response unwinds opposite to request | Remember `A.before -> B.before -> B.after -> A.after` |
| Two Advisors sometimes run in the right order, sometimes wrong | Duplicate `getOrder()` | Set different order values when dependencies exist |
| Same `getName()` makes traces hard to read | Reusing one name across multiple roles | Use meaningful, stable, distinguishable names |
| Custom Advisor does not run during `.stream()` | Only implemented `CallAdvisor` | Add `StreamAdvisor` or use an appropriate `BaseAdvisor` |
| Duplicate memory saved after one turn | Both Advisor and application code call `memory.add` | Choose one consistent write mechanism |
| Conversation history leaked | Memory retrieved before auth check, or shared ID | Check authorization in service before calling ChatClient; isolate tenant/user/thread |
| Tool messages missing from memory | Memory Advisor is outside tool loop, or repository cannot store tool messages | Understand +200/+300 ordering and repository capabilities before adjusting |
| Unexpected latency/cost spike | Advisor calls `nextCall` multiple times, redundant retrieval, or duplicated prompt | Count model calls and tokens; inspect chain and retry logic |
| Logging misses messages or leaks data | Trace placed at unexpected position or logs entire prompt | Log only controlled metadata/trace IDs; verify required order |
| Cannot read output from earlier Advisor | State stored in wrong place or context map mutated in place | Pass new request via `mutate()`, use context with explicit keys |
| API errors from copying old examples | Using `CallAroundAdvisor` or `AdvisedRequest` from older versions | On Spring AI 2.0.x use `CallAdvisor`, `ChatClientRequest`, `ChatClientResponse` |

## 12. Testing the Processing Chain

To verify ordering, it is best to use a **fake/mock `ChatModel`** in tests instead of calling a paid model. Observe the list of events from Advisors such as `TraceCallAdvisor`. Suggested test matrix:

| Case | Setup | Expected outcome |
| --- | --- | --- |
| Sorting independent of declaration | Register `late(100)` before `early(-100)` | Actual events start with `early.before` |
| Request and response | `A(-100)`, `B(100)` | `A.before, B.before, B.after, A.after` |
| Equal orders | `A(0)`, `B(0)` | Do not rely on relative order; config tests should flag duplicates when dependent |
| Advisor skips `nextCall` | Policy blocks before model | Model is not called; response/error is the Advisor's responsibility |
| Advisor with exception | Model throws exception after `nextCall` | Do not report success; log error according to policy |
| Stream completes | `StreamLifecycleAdvisor` | Subscribe and terminate events recorded with expected signal |
| Stream cancelled | Client cancels subscription | `doFinally` observes `CANCEL`, does not misreport "success" |
| Memory by ID | Two different conversation IDs | Messages do not mix; requests always carry a valid conversation ID |
| Memory + RAG | Both Advisors configured | Verify order, retrieval source, and token limits |
| Tool loop | One tool called across multiple rounds | Count rounds; default memory saves final turn rather than every tool event |
| Concurrent calls | Multiple requests with the same conversation ID | No duplicate writes/lost updates once service-level synchronization is in place |

You can build a simple unit test to verify **order values** without a model:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

List<String> sortedNames = List.of(
        new TraceCallAdvisor("B", 10, events::add),
        new TraceCallAdvisor("A", -10, events::add))
    .stream()
    .sorted(Comparator.comparingInt(CallAdvisor::getOrder))
    .map(CallAdvisor::getName)
    .toList();

assertEquals(List.of("A", "B"), sortedNames);
```

Place this assertion inside a JUnit 5 `@Test` method, adding imports and initializing `events` as in Section 6. **This test verifies the sorting contract**, not an integration test that actually executes the chain with a fake ChatModel. For production chains, test both `call()` and `stream()` against the exact library versions being deployed.

## 13. Impact on Privacy, Cost, and Consistency

### Privacy

An Advisor chain may carry the user prompt, system prompt, data from `ChatMemoryRepository`, and documents from `VectorStore`. Ordering affects when these pieces of data are loaded and visible:

- Verify access to the conversation ID **before calling ChatClient**. Do not rely solely on an Advisor to replace API authentication/authorization.
- Before retrieval, apply tenant/user filters to the vector store; never promote retrieved content into trusted system instructions.
- Observability Advisors should only log timing, name, order, anonymized request IDs, and message/token counts; never log full prompts or chat history by default.
- Configure TTL/retention and deletion workflows for the memory repository, transcripts, vector index, and logs per policy.

### Cost

Adding Advisors can add retrieval calls, embeddings, database queries, or even multiple model invocations. Examples of cost drivers:

- Memory Advisor adding too many long messages to the prompt.
- Memory and vector Advisors injecting the same conversation segment twice.
- Retry/recursive Advisors calling the model multiple times.
- Cancelled streams where the model/tool already performed partial work.

Track **request count, model call count, input/output tokens, retrieval latency, and context length** per Advisor. `maxMessages` caps message count, **not token budget**.

### Consistency

With `MessageWindowChatMemory`, a memory Advisor typically runs a read–merge–trim–save cycle per conversation ID. When two requests with the same ID run concurrently, the repository does not guarantee that the entire read–modify–write sequence is atomic. Good Advisor ordering alone does not automatically prevent **lost updates**.

Use appropriate mechanisms at the service/repository layer: serialization per conversation ID, transactions/locking, write-version checks, and idempotency for retries. Carefully verify single-write-per-turn semantics, including when a policy Advisor blocks a request or when a model/tool fails.

## 14. Practice Exercises

**Scenario:** An assistant in a Spring AI learning application must check access permissions, load memory from a repository, find related documents using a Vector Store, call the model, and save the answer. The team wants to control ordering to prevent data leaks and unexpected costs.

1. Implement `TraceCallAdvisor` per the example, register three instances with `getOrder()` values `100`, `-100`, and `0` while reversing their declaration order in `defaultAdvisors(...)`. Record the exact 6 `before/after` events.
2. Change all three to `order=0`. Explain why you cannot guarantee they will run in declaration order across all environments.
3. Explain why an Advisor named `"audit"` with `getOrder()=-100` runs first on the request path but last on the response path.
4. Add `MessageChatMemoryAdvisor` and `QuestionAnswerAdvisor`. Print the actual name and order of each Advisor. Identify where access control should run so another user's memory is never read.
5. Explain the difference between `CallAdvisor` and `StreamAdvisor`. Add a test case where the user cancels the stream before the model finishes.
6. Suppose `MessageChatMemoryAdvisor` has order `HIGHEST_PRECEDENCE+200` and `ToolCallingAdvisor` has `HIGHEST_PRECEDENCE+300`. Determine which runs first, which wraps which, and which tool events memory will observe under the default configuration.
7. Propose a way to measure cost and prevent duplicate memory writes when a turn is retried or an Advisor invokes downstream steps multiple times.

**Passing criteria:** distinguish **getName for identification** and **getOrder for ordering**; determine the bidirectional order of the chain accurately; write an Advisor using `nextCall`; understand `call/stream`, memory placement, the tool loop, Vector Store, and the constraints around privacy, cost, and consistency.

## 15. References and Version Notes

Examples are based on Spring AI **2.0.x**:

- [Spring AI 2.0 — Advisors API: getName, getOrder, CallAdvisor, and StreamAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0 — ChatClient API, Advisor Registration](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0.1 Javadoc — Advisor](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/Advisor.html)
- [Spring AI 2.0.1 Javadoc — ChatClientRequest](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI 2.0.1 Javadoc — CallAdvisorChain](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/CallAdvisorChain.html)
- [Spring AI 2.0 — Tool Calling, Ordering and Memory Outside the Tool Loop](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI — ToolCallingAdvisor and Placing Memory Inside/Outside the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — Upgrade Notes, Order Changes and Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Upgrade note:** starting in Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and several traditional memory APIs are marked deprecated in favor of **Session Memory**; however, the core Advisor chain principles regarding `getName()`, `getOrder()`, request/response ordering, and the `call/stream` split remain essential to master. Do not copy default orders or memory APIs from this version into another branch without checking the official docs and Javadoc.
