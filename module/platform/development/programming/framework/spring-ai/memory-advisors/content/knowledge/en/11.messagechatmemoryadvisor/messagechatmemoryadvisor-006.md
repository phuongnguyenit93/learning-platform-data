# Configuring Execution Order and Scheduler by API Version

> **Chapter:** MessageChatMemoryAdvisor  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — managing conversation context with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; combining with a Vector Store when needed while controlling privacy, cost, and consistency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the two configurations on `MessageChatMemoryAdvisor.Builder`: `order(int)` and `scheduler(Scheduler)`.
2. Explain the rule that an Advisor with a lower order value runs earlier on the request path and later on the response return path.
3. Place the Memory Advisor before/after retrieval Advisors and determine its relative position to `ToolCallingAdvisor` in Spring AI 2.x.
4. Analyze why `scheduler` primarily affects the `stream()` path; never use `scheduler` expecting to turn synchronous `call()` into async.
5. Choose an appropriate Reactor `Scheduler` for potentially blocking memory read/write operations and identify limits when streams error or cancel.
6. Distinguish API signatures and default orders across Spring AI 1.x, 2.0, and 2.1.
7. Design tests to verify order, threads, latency, errors, concurrent conversations, and data ownership.

**Core question:** When `ChatClient` has a Memory Advisor, a RAG Advisor, and a tool-calling loop, how do you know when the Memory Advisor reads/writes, where it runs, and how to configure it so the system maintains accurate context?

The Java examples focus on the `MessageChatMemoryAdvisor.builder(chatMemory).order(...).scheduler(...).build()` API confirmed by the Spring AI 2.0.1 Javadoc. Other versions must be checked against your actual dependencies before use. Spring AI 2.1 marks the legacy Chat Memory API as deprecated and points toward Session Memory.

---

## 2. Role of MessageChatMemoryAdvisor

`ChatModel` by itself has no persistent conversation history across independent calls. `MessageChatMemoryAdvisor` is the bridge from `ChatClient` to `ChatMemory`.

On the request path, the Advisor fetches history by `conversationId`, appends messages to the prompt, and records the current user message according to the version's mechanism. On the response path, the Advisor stores the assistant message. The underlying repository can store data in RAM, JDBC, or another suitable backend.

Two-turn example:

~~~text
Turn 1
User:      I am learning Spring AI with Java.
Assistant: We will use Java examples.

Turn 2
User:      Give me an example based on the context we just discussed.
~~~

When both turns use a conversation ID whose ownership has been verified by the server, Memory Advisor lets turn 2 see turn 1's history. This relies on the repository, window configuration, and Advisor ordering—not on the model retaining memory on its own.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Learner
    participant A as Application
    participant C as ChatClient
    participant M as MessageChatMemoryAdvisor
    participant R as ChatMemory / Repository
    participant L as ChatModel
    U->>A: Question
    A->>A: Verify conversationId permission
    A->>C: prompt + conversationId
    C->>M: Request
    M->>R: get(conversationId)
    R-->>M: History
    M->>R: Save user message per version
    M->>L: Prompt with history
    L-->>M: ChatResponse
    M->>R: Save assistant message
    M-->>C: Response
    C-->>A: Content
    A-->>U: Answer
~~~

This diagram shows the normal flow. Reading memory, calling the model, and writing memory **do not automatically form an atomic transaction**. If writing after a response fails or two requests arrive concurrently, the application needs dedicated handling.

---

## 3. Three Easily Confused Configuration Settings

| Setting | Meaning | What It Determines | What It Does Not Determine |
| --- | --- | --- | --- |
| `order(int)` on Advisor | Priority value inside the `ChatClient` chain. | Relative position compared to Memory, RAG, `ToolCalling`, and other custom Advisors. | Does not pick threads; does not guarantee durable persistence. |
| `scheduler(Scheduler)` on Advisor | Reactor `Scheduler` for the Advisor's streaming path. | Where scheduled parts of `adviseStream` run, especially `before` reading memory. | Does not adjust Advisor order, force all I/O to be non-blocking, or serialize conversations. |
| `maxMessages(int)` on `MessageWindowChatMemory` | Memory window size by message count. | Which messages remain in the managed context. | Not a token budget; does not select threads or Advisor position. |

`conversationId` is the indispensable fourth setting: it identifies which history to read/write. However, an ID is a routing key, **not authorization proof**. The server must bind it to an authorized user/tenant.

### 3.1. Why Configure order?

Suppose there is an Advisor that retrieves from a Vector Store. If memory runs before retrieval, retrieval can use conversation context to interpret phrases like “the issue just mentioned.” If retrieval runs first, it may rely primarily on the current question.

Both orders can make sense in a given application. What matters is choosing deliberately for your goal and testing it rather than relying on registration order.

### 3.2. Why Configure scheduler?

The `stream()` path typically uses Reactor; if `ChatMemoryRepository` uses JDBC, read/write operations may block. An appropriate `Scheduler` moves the **scheduled unit of work** off I/O-sensitive threads. Changing the `Scheduler` does not change Advisor ordering.

---

## 4. Differences Across Spring AI Versions

### 4.1. API and Defaults Matrix

| Version | Builder API | Order and Tool Loop | Implementation Notes |
| --- | --- | --- | --- |
| **Pre-1.0 Milestones** | Some older guides use `CallAroundAdvisor` style or different constructors. | Do not infer order from stable APIs. | Consult that exact milestone's Javadoc or upgrade. |
| **Spring AI 1.0.x** | Javadoc lists `order(int)` and `scheduler(Scheduler)`. Early builds also had `conversationId(String)` on builder, removed in later builds. | `Advisor.DEFAULT_CHAT_MEMORY_PRECEDENCE_ORDER` in the `HIGHEST_PRECEDENCE + 1000` family; tool calling was not yet coordinated inside the Advisor chain like 2.x. | Pass conversation ID per call. |
| **Spring AI 2.0.x** | Javadoc 2.0.1 has `order(int)`, `scheduler(Scheduler)`, and `build()`. | 2.0 tool-calling docs describe memory at `HIGHEST_PRECEDENCE + 200` and `ToolCallingAdvisor` at `+300`. | Can choose memory outside/inside tool loop; verify constants at runtime. |
| **Spring AI 2.1.x** | `order(int)` and `scheduler(Scheduler)` remain; `MessageChatMemoryAdvisor` is marked deprecated. | 2.1 docs describe default memory `+200`, tool `+300`. | For new projects, consider Session Memory; legacy Chat Memory API slated for removal in 3.0. |

**Note:** Upgrade notes state the default changed from `HIGHEST_PRECEDENCE + 1000` to `+200`, while some 2.0 docs also list `+200`. Do not base behavior on a single tutorial line; inspect `advisor.getOrder()` and constants from your actual artifact.

### 4.2. Builder Signatures to Remember

~~~java
MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(customOrder)
                .scheduler(customScheduler)
                .build();
~~~

Related methods:

~~~text
Builder.order(int)
Builder.scheduler(reactor.core.scheduler.Scheduler)
Builder.build()
MessageChatMemoryAdvisor.getOrder()
MessageChatMemoryAdvisor.getScheduler()
~~~

Some upgrade-note examples mention `advisorOrder(...)`, whereas the 2.0.1 and 2.1 builder Javadocs list `order(int)`. If your IDE reports `advisorOrder` does not exist, check your dependency's Javadoc and use `order`. Do not copy code blindly from guides targeting another version.

### 4.3. Conversation ID per API

Snippet using the Chat Memory API:

~~~java
String answer = chatClient.prompt()
        .user("Where am I in my study?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

In Spring AI 2.1, the key `MemoryAdvisor.CONVERSATION_ID` is shared across memory/session advisors and has the same value as the legacy `ChatMemory.CONVERSATION_ID` key. Choose the constant matching your compile version.

**Never use a single fixed ID for all users.** Require an authenticated session, verify conversation ownership, and enforce tenant scope. Newer versions require the ID on every turn; omitting it causes the Advisor to throw `IllegalArgumentException`.

### 4.4. Checking the Version in Your Project

With Maven:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

These are reference commands you can run in your own project. This article does not assume a code snippet from 2.1 compiles verbatim in 1.0.

---

## 5. Execution Order in the Advisor Chain

### 5.1. The getOrder Rule

Spring AI uses `getOrder()` to sort Advisors. Lower values run earlier on the request path and typically run later on the response path, like nested wrappers. Two Advisors with equal order **have no guaranteed relative order**.

An **illustrative custom** ordering example (not library defaults):

~~~text
TracingAdvisor: 10
MemoryAdvisor:  20
RagAdvisor:     30
~~~

Request path:

~~~text
Tracing.before
  Memory.before  -> fetch history
    RAG.before   -> retrieve documents
      ChatModel
~~~

Response path:

~~~text
      ChatModel
    RAG.after
  Memory.after   -> save response
Tracing.after
~~~

~~~mermaid
sequenceDiagram
    participant App as ChatClient
    participant T as Timing(10)
    participant M as Memory(20)
    participant R as RAG(30)
    participant L as ChatModel
    App->>T: Request
    Note over T: before
    T->>M: Request
    Note over M: before
    M->>R: Request with history
    Note over R: before
    R->>L: Prompt
    L-->>R: Response
    Note over R: after
    R-->>M: Response
    Note over M: after
    M-->>T: Response
    Note over T: after
    T-->>App: Result
~~~

In streaming, `after` calls are tied to stream completion signals and may not execute if the stream errors or cancels before producing a qualifying response.

### 5.2. Do Not Rely on Registration Order Instead of getOrder()

~~~java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor, retrievalAdvisor)
        .build();
~~~

This is **registration**, which does not guarantee execution order matches argument order in every case. If retrieval must see history, verify explicitly:

~~~java
int memoryOrder = memoryAdvisor.getOrder();
int retrievalOrder = retrievalAdvisor.getOrder();

if (memoryOrder >= retrievalOrder) {
    throw new IllegalStateException(
            "This application requires memory to run before retrieval"
    );
}
~~~

This check enforces a **specific design requirement**; not every RAG system requires memory before retrieval.

### 5.3. Order Does Not Grant Extra Access Privileges

An Advisor running earlier does not make the data it retrieves more trustworthy. A Vector Store must filter by tenant, user, and data source at query time. Prompt instructions telling the model “only use data for the right person” do not replace authorization checks.

---

## 6. Basic ChatClient Configuration

Snippet using the stable Spring AI 2.0.1-style API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

public final class MemoryClientFactory {

    public ChatClient create(
            ChatModel model,
            ChatMemory chatMemory
    ) {
        MessageChatMemoryAdvisor memoryAdvisor =
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .order(Ordered.HIGHEST_PRECEDENCE + 200)
                        .build();

        return ChatClient.builder(model)
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
~~~

Explanation:

- `.order(...)` demonstrates setting an explicit position; overriding is unnecessary when the default matches your goal.
- If no scheduler is set, the builder uses `BaseAdvisor.DEFAULT_SCHEDULER`.
- `ChatMemory` must be supplied from an appropriate bean/repository.
- `conversationId` must still be passed on every request.
- For tool loops on 2.x, `+200` normally places memory outside `ToolCallingAdvisor` (`+300`).

### 6.1. Memory Window Is Independent of Order

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
~~~

`maxMessages(12)` caps message count, not 12 turns or 12 tokens. Long individual messages plus Vector Store retrieval can still make prompts token-heavy even with a small window.

### 6.2. Avoid Saving or Injecting History Twice

Once `MessageChatMemoryAdvisor` puts history into the prompt, a custom Advisor should not re-inject the entire list from `ChatMemory.get(conversationId)`. Duplicate injection adds noise, inflates token cost, and distorts fact salience.

Conversely, when calling `ChatModel.call(...)` directly, Memory Advisors attached to `ChatClient` do not run automatically. In that case the application must manage `get/add` itself or switch to `ChatClient`.

---

## 7. Which Processing Path Does Scheduler Affect?

### 7.1. `call()` Is the Synchronous Path

~~~java
String answer = chatClient.prompt()
        .user("Please explain ChatMemory.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

This is a synchronous `call()`. Reading memory, calling the model, and writing memory run on that call's execution path. `MessageChatMemoryAdvisor.builder(...).scheduler(...)` **does not turn `call()` asynchronous** or offload all JDBC queries to a separate pool. To optimize latency on this path, inspect the model, JDBC, connection pool, timeouts, contention, and concurrent load.

### 7.2. `stream()` Uses Reactor

~~~java
Flux<String> chunks = chatClient.prompt()
        .user("Please continue the lesson we just discussed.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .stream()
        .content();
~~~

`MessageChatMemoryAdvisor` implements `adviseStream`; its published implementation structure can be summarized in **pseudocode**:

~~~text
Mono.just(request)
    .publishOn(getScheduler())
    .map(request -> before(request, streamAdvisorChain))
    .flatMapMany(streamAdvisorChain::nextStream)
    .transform(aggregateResponseAndCallAfter)
~~~

Key points:

- The `Scheduler` from `getScheduler()` is used at `publishOn(...)`; the `before` step that reads history from `ChatMemory` is scheduled onto that `Scheduler`.
- `nextStream` continues the chain and returns the stream from downstream models/advisors.
- Saving the response in `after` is invoked through the response aggregator; it is not a callback per **every token**.
- **Do not assume** every `after` operation, every publisher signal, and every downstream step runs on the exact configured `Scheduler`. Reactor or providers can switch threads in other operators.

If you strictly need **every JDBC operation** offloaded to a dedicated pool, verify the actual runtime threads and consider a custom `StreamAdvisor` or a repository with an appropriate reactive contract. Changing `scheduler(...)` alone is not enough to conclude no blocking occurs in other steps.

### 7.3. Default Scheduler

The builder takes the default `Scheduler` from `BaseAdvisor.DEFAULT_SCHEDULER`. Spring AI documentation describes this default as `Schedulers.boundedElastic()`, suited for potentially blocking work. Reactor still enforces resource limits; do not treat it as an infinite pool.

If the default already meets your goals, there is no need to configure a custom `Scheduler`.

### 7.4. Reactor Scheduler Options

| Scheduler | Purpose | Assessment for Blocking JDBC |
| --- | --- | --- |
| `Schedulers.boundedElastic()` | Shared pool for potentially blocking tasks with bounded limits. | Reasonable starting point in many cases. |
| `Schedulers.newBoundedElastic(threads, queued, name)` | Dedicated pool with capped workers and queue. | Useful for workload isolation; requires lifecycle management. |
| `Schedulers.parallel()` | Short, non-blocking CPU work. | Avoid for long-running blocking JDBC calls. |
| `Schedulers.single()` | Single shared worker. | Easily bottlenecks when many conversations query DB concurrently. |
| `Schedulers.immediate()` | Executes immediately on the current thread. | Risks blocking sensitive reactive event-loop threads. |
| `Schedulers.newSingle(...)` | Dedicated single worker. | Use only when truly needed; does not guarantee cross-JVM ordering. |

Do not confuse using a single worker with conversation consistency. Two requests with the same ID can still read the same history and race on writes. A `Scheduler` does not replace queues, locks, or versioning at the business layer.

---

## 8. Configuring a Dedicated Scheduler in Spring Boot

### 8.1. Complete Example

Assuming the application already has a `ChatMemory` bean and a `ChatClient.Builder` for the model provider:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
public class MemoryAdvisorConfiguration {

    @Bean(name = "memoryAdvisorScheduler", destroyMethod = "dispose")
    Scheduler memoryAdvisorScheduler() {
        // 4 workers, max 128 queued tasks per worker.
        // Example only; benchmark against a real database.
        return Schedulers.newBoundedElastic(
                4, 128, "memory-advisor-io"
        );
    }

    @Bean
    MessageChatMemoryAdvisor messageChatMemoryAdvisor(
            ChatMemory chatMemory,
            @Qualifier("memoryAdvisorScheduler") Scheduler scheduler
    ) {
        return MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 200)
                .scheduler(scheduler)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            MessageChatMemoryAdvisor memoryAdvisor
    ) {
        return builder.defaultAdvisors(memoryAdvisor).build();
    }
}
~~~

- `newBoundedElastic` creates a new bounded `Scheduler`; it is not Reactor's shared global instance.
- `destroyMethod = "dispose"` ensures the application-created `Scheduler` bean is released when the Spring context shuts down.
- `.order(...)` sets the Advisor's position in the chain; `.scheduler(...)` sets the `Scheduler` used for scheduled streaming work.
- `ChatMemory` needs its own repository configuration, such as `MessageWindowChatMemory` with a JDBC backend.
- If the project already auto-configures `ChatClient` or another Memory Advisor, avoid creating duplicate beans or attaching the same capability twice.

**Do not manually dispose Reactor's shared `Schedulers.boundedElastic()`.** Only manage disposal for custom `Scheduler` instances you create.

### 8.2. When Should You Keep the Default?

Simpler configuration:

~~~java
MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(desiredOrder)
                .build(); // BaseAdvisor.DEFAULT_SCHEDULER
~~~

Keep the default unless you have a clear performance reason. When considering changes, compare p50/p95 latency, saturation, scheduling errors, JDBC speed, and concurrent conversation volume. A 4-worker pool may be too small when 100 requests wait on the DB, while raising to 100 workers can overwhelm a connection pool with only 10 connections.

### 8.3. Do Not Misunderstand Backpressure

A `Scheduler` only decides where certain tasks execute. Blocking JDBC still occupies a worker while waiting on I/O; backpressure does not create extra database connections, does not fix loading too much history, and does not guarantee write ordering. You still need request limits, timeouts, connection pool tuning, and cancellation handling appropriate for your product.

---

## 9. Order of Memory vs. Vector Store and RAG

A programming study assistant has this conversation:

~~~text
Previous turn: I am debugging JDBC with PostgreSQL.
Current turn:  Is there any documentation about that issue?
~~~

### 9.1. Memory Before RAG

~~~mermaid
flowchart TD
    U["Question: that issue"] --> M["Memory Advisor: adds history to prompt"]
    M --> R["RAG Advisor: retrieves using context"]
    R --> L["ChatModel"]
    L --> O["Grounded response"]
~~~

A RAG pipeline capable of using history will better resolve “that issue.” However, this is not guaranteed for every RAG Advisor: some implementations search using only the new user message.

### 9.2. RAG Before Memory

~~~mermaid
flowchart TD
    U["Question: that issue"] --> R["RAG: queries before history is added"]
    R --> M["Memory: appends history afterward"]
    M --> L["ChatModel"]
    L --> O["Answer"]
~~~

This case may retrieve the wrong documents or miss keywords even though `ChatModel` eventually receives the history. For RAG setups with standalone per-turn queries, this order can still be reasonable. Evaluate on representative conversations rather than declaring it always wrong.

### 9.3. Application-Chosen Ordering Rules

If you want retrieval to use memory:

~~~text
TimingAdvisor.order() < MemoryAdvisor.order()
MemoryAdvisor.order() < RetrievalAdvisor.order()
RetrievalAdvisor.order() < ChatModelAdvisor.order()
~~~

These are desired relationships, not default constants. Especially if `ToolCallingAdvisor` is involved, verify the positions of all Advisors in the sorted chain.

### 9.4. Security Does Not Depend on Order

RAG/Vector Stores must filter by tenant, user, source, and validity state at query time. A high-similarity retrieved chunk is not automatically accurate or currently valid. History content and RAG results can contain prompt injections; never elevate them into a higher-privilege `SystemMessage`.

---

## 10. Placing Memory Advisor Relative to the ToolCallingAdvisor Loop

### 10.1. Default Position in Spring AI 2.x

Spring AI 2.0/2.1 brings the tool-calling loop into the Advisor chain. According to documentation for those 2.x releases:

~~~text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
~~~

A smaller order places Memory Advisor **outside** the tool loop. It loads history before the loop and only saves the final user/assistant pair once the loop finishes. `ToolCallingAdvisor` manages intermediate messages within the current loop itself.

~~~mermaid
flowchart TD
    M1["Memory before tool loop"] --> T["ToolCallingAdvisor"]
    T --> L["ChatModel"]
    L --> D{"Model wants to call tool?"}
    D -->|Yes| X["Call tool, append tool result"]
    X --> T
    D -->|No| M2["Memory after tool loop"]
    M2 --> O["Final result"]
~~~

### 10.2. Why Is This Usually a Good Default?

Legacy Chat Memory repositories vary in their ability to store tool messages; `JdbcChatMemoryRepository` does not fully persist `AssistantMessage` entries with tool calls and `ToolResponseMessage` objects. Keeping Memory Advisor outside the loop avoids depending on message types that legacy repositories may not support.

### 10.3. When You Want Memory Inside the Tool Loop

In Spring AI 2.1, you can intentionally choose an order greater than `ToolCallingAdvisor`:

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 400)
                .build();
~~~

Only do this when:

- Your backend actually supports the tool message types you need to record.
- You prevent duplicate history saving between memory and `ToolCallingAdvisor`.
- You have tested tool failures, stream cancellations, and multi-round tool calls.
- You have measured message counts, tokens, latency, and round ordering.

Spring AI 2.1 documentation notes that `DefaultChatClient` can auto-detect a `MemoryAdvisor` inside the loop and disable the internal conversation history of an auto-registered `ToolCallingAdvisor`. If you **create `ToolCallingAdvisor` manually**, configure `disableInternalConversationHistory()` according to your version's API.

### 10.4. Session Memory Direction in 2.1

`MessageChatMemoryAdvisor` and the legacy Chat Memory API are deprecated as of Spring AI 2.1 and slated for removal in 3.0. Session Memory builds on `Session`, `SessionEvent`, and Session Advisors to preserve events and build an active view; consider this direction for new applications requiring full tool history. `VectorStoreChatMemoryAdvisor` serves semantic memory and has a different API status—do not assume it is deprecated solely because `ChatMemoryAdvisor` appears in its name.

---

## 11. Errors, Stream Cancellation, and Consistency

### 11.1. Model Completes but Memory Save Fails

~~~text
1. ChatModel responds successfully.
2. Memory Advisor calls ChatMemory.add(...).
3. JDBC reports timeout or dropped connection.
4. The next turn must not assume the reply was remembered.
~~~

Changing `order` or `scheduler` does not automatically handle failed transactions. The application needs request state tracking, error metrics, bounded retries, and accurate reporting of which steps succeeded. When persistence is mandatory, add a `requestId` and business-layer idempotency.

### 11.2. Stream Cancelled Mid-Flight

The client may close the connection before the final chunk. At that point the response aggregator callback or `after` step may not have run; **do not assert the assistant persisted a complete `AssistantMessage`** unless confirmed by the repository. If cancellation events must be recorded for follow-up, use a dedicated event store with an appropriate policy rather than putting incomplete output into history as a settled answer.

### 11.3. Two Requests Sharing a conversationId

A and B may both read snapshot `H` and call the model concurrently; writes can land out of order. A single-threaded `Scheduler` **does not** guarantee ordering across multi-node apps and does not turn `get → call → add` into a transaction. If a conversation requires strict serialization, implement per-conversation queues, locks, or version/optimistic locking at the appropriate layer.

### 11.4. Deletion and Privacy

`ChatMemory.clear(conversationId)` deletes messages from the memory backend, **not automatically** from Vector Store embeddings, summaries, caches, logs, or backups. Verify ownership before read/write/delete operations and govern derived data under the same deletion scope. Never log raw prompts, API tokens, or sensitive content just to benchmark a `Scheduler`.

---

## 12. Properly Testing Both Settings

### 12.1. Unit Testing the Builder

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

class MemoryAdvisorSettingsTest {

    @Test
    void keepsOrderAndScheduler() {
        ChatMemory memory = MessageWindowChatMemory.builder().build();
        Scheduler scheduler = Schedulers.newBoundedElastic(
                2, 32, "memory-test"
        );
        try {
            MessageChatMemoryAdvisor advisor =
                    MessageChatMemoryAdvisor.builder(memory)
                            .order(1234)
                            .scheduler(scheduler)
                            .build();

            assertEquals(1234, advisor.getOrder());
            assertSame(scheduler, advisor.getScheduler());
        }
        finally {
            scheduler.dispose();
        }
    }
}
~~~

This test confirms the builder stores the values, yet **does not prove** runtime chain ordering or which thread JDBC actually runs on. Integration tests with a mock `ChatModel` and repository are needed for those.

### 12.2. Integration Test Matrix

| Scenario | Condition to Verify |
| --- | --- |
| Advisors ordered 10/20/30 | `before` runs ascending, `after` runs descending when `call()` succeeds. |
| Two Advisors with equal order | No reliance on accidental registration order. |
| `advisor.getOrder()` | Matches the configured value for the target version. |
| `advisor.getScheduler()` | Same `Scheduler` instance passed to the builder. |
| `call()` | Do not treat `scheduler` as turning `call` asynchronous. |
| `stream()` | Memory `before` executes on the scheduled segment. |
| Early stream cancellation | Do not assume assistant response was saved unless readback confirms it. |
| Slow JDBC | Measure queues, latency, errors, and connection pool saturation. |
| Memory before RAG | Retrieval sees the exact history scope intended by design. |
| Memory outside/inside tool loop | Check read/write counts and repository-supported message types. |
| Two requests on same conversation | Ordering/versioning rules enforced if required by business logic. |
| Two tenants | No reads of unauthorized users' history or vectors. |
| Retry with same `requestId` | Critical business side effects are not duplicated. |

A fake repository can record `Thread.currentThread().getName()` in `get/add`. During streaming, inspect the thread reading memory, but do not write assertions forcing **every** downstream callback or `after` onto a single thread: providers or Reactor may switch threads. For errors/cancellations, observe terminal signals and actual memory state afterward.

---

## 13. Hands-On Exercises

### Exercise A — Predicting Order

Create an observer Advisor with order 10, Memory Advisor with order 20, and a mock RAG Advisor with order 30. Run a request without tools and record `before/after` events using synthetic data.

**Expected result:**

~~~text
Observer.before
Memory.before
Rag.before
Model
Rag.after
Memory.after
Observer.after
~~~

Then change Memory Advisor to order 40 and explain whether the RAG query can see history.

### Exercise B — Comparing Schedulers

Run the same synthetic conversation via `stream()` with the default `Scheduler` and a `newBoundedElastic(4, 128, "memory-test")`. Measure p50/p95, memory read duration, worker counts, and overload errors.

**Pass when:** you evaluate the `Scheduler` using measured metrics rather than assuming adding another pool is always faster.

### Exercise C — Call vs. Stream

Using the same scheduler-configured Advisor, invoke once with `call()` and once with `stream()` against a mock model. Observe the threads inside `ChatMemory.get/add`.

**Pass when:** you distinguish the `Scheduler`'s effect between the two paths and do not confuse `scheduler` with `order`.

### Exercise D — Tool Loop

On Spring AI 2.x, run a tool-requiring request with Memory Advisor at order `+200`; log memory read/write counts and message types. Then design a test for `+400` with a repository that supports tool messages.

**Pass when:** you understand why memory defaults outside the loop and why legacy JDBC chat memory is not a complete event log.

### Exercise E — Concurrency and Authorization

Create two conversations belonging to two synthetic users; attempt to fetch the other user's conversation ID, send two nearly simultaneous requests for the same ID, and then test deleting derived data.

**Pass when:** all unauthorized access is blocked server-side, and consistency and deletion requirements are verified across every store.

---

## 14. Common Misconceptions

**“A smaller order means the Scheduler has higher priority.”** False: `order` is chain position; `scheduler` dispatches execution work.

**“Changing scheduler makes call() non-blocking.”** False: this builder setting primarily concerns the streaming path.

**“Every add() call always runs on the configured Scheduler.”** Not generally guaranteed; inspect threads in downstream callbacks.

**“A single-thread Scheduler serializes every conversationId.”** False: multiple instances, retries, and work outside the scheduler can still race.

**“defaultAdvisors registration order always sets execution order.”** Do not rely on that when Advisors implement `getOrder()`.

**“Every version has an advisorOrder() method.”** The 2.0.1/2.1 `MessageChatMemoryAdvisor.Builder` Javadoc lists `order(int)`.

**“Having a Memory Advisor means all tool messages are stored.”** Legacy JDBC Chat Memory has limitations with tool calls/responses.

**“maxMessages(12) means 12 tokens.”** False: the window counts messages, while tokens depend on content length.

**“conversationId is proof of authorization.”** False: enforce server-side authorization before accessing the repository.

---

## 15. Implementation Checklist

- [ ] Confirm the Spring AI version from resolved dependencies.
- [ ] Verify the Javadoc of `MessageChatMemoryAdvisor.Builder`.
- [ ] Know `getOrder()` for memory, RAG, tool, and custom Advisors.
- [ ] Set ordering based on actual dependencies, avoiding duplicate orders where order matters.
- [ ] Know whether memory sits before or after the `ToolCallingAdvisor` loop.
- [ ] Pick a `Scheduler` suited for the `stream()` path and repository in use.
- [ ] If creating a custom `boundedElastic`, cap workers/queue and dispose properly on shutdown.
- [ ] Test `call()`, `stream()`, errors, cancellation, and readback.
- [ ] Measure connection pool usage, p95 latency, tokens, queue depth, and error rates.
- [ ] Never substitute `scheduler` for locks, transactions, or idempotency.
- [ ] Bind `conversationId` to authenticated user/tenant permissions.
- [ ] Ensure memory, summaries, and Vector Store comply with retention/deletion policies.
- [ ] If on 2.1+, evaluate Session Memory to replace deprecated APIs.

## 16. Self-Assessment Questions

1. What separate responsibilities do `order` and `scheduler` solve on the builder?
2. Why does a Memory Advisor with order 20 run before a RAG Advisor with order 30 on request, yet its `after` runs afterward?
3. Why is `Schedulers.parallel()` poorly suited for long-running blocking JDBC calls?
4. Does changing the `Scheduler` guarantee `after` runs on that `Scheduler`'s thread?
5. On 2.x, where do memory order `+200` and tool order `+300` place memory?
6. If memory is set to `+400`, what message types and history mechanisms must you watch out for?
7. Can two requests with the same ID still write out of order when using `boundedElastic`?
8. Why isn't a cancelled stream sufficient proof that an `AssistantMessage` was persisted?
9. Why shouldn't an `advisorOrder(...)` example from another version's docs be treated as the sole reference?
10. Does `maxMessages(12)` impose an absolute token limit?
11. Why must tenant filtering be enforced directly at the data layer?
12. Which conversation memory API does Spring AI 2.1 introduce to replace legacy Chat Memory?

**Answer key:** (1) chain order and streaming execution environment; (2) stack-like nesting; (3) blocking stalls CPU workers; (4) no; (5) outside the loop; (6) tool message support and avoiding duplicate history; (7) yes; (8) final callback may not run; (9) API signatures differ; (10) no; (11) prompts cannot replace authorization; (12) Session Memory.

---

## 17. Official References

- [MessageChatMemoryAdvisor.Builder 1.0.1 Javadoc](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): `order`, `scheduler`, and legacy builder API.
- [MessageChatMemoryAdvisor.Builder 2.0.1 Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): stable builder signatures.
- [BaseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): `DEFAULT_SCHEDULER` and `getScheduler`.
- [Spring AI Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `getOrder()` rules.
- [Spring AI Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID, and Session Memory direction.
- [Spring AI Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): placement inside/outside the tool loop.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): default orders and deprecations.
- [MessageChatMemoryAdvisor source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): reference `before`, `after`, `adviseStream`; `main` branch may differ from released artifacts.

### Key Takeaway

`MessageChatMemoryAdvisor.builder(...).order(...)` governs **logical position in the Advisor chain**; `scheduler(...)` chooses the **Scheduler for scheduled streaming steps**. These two settings are independent, depend on your Spring AI API version, and must be verified alongside RAG, JDBC, or tool loops. Repository durability, conversation ordering, privacy, token cost, and forgetting policies still require dedicated management at the data and application layers.
