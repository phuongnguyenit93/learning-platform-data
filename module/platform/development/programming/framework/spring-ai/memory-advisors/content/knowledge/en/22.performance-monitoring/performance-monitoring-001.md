# Measuring Memory Read and Write Latency Separately from Model Latency

## 1. Scenario: Users Notice Slowness, Where Does the Root Cause Lie?

A **Spring AI** application acting as a Java tutor uses `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and `JdbcChatMemoryRepository`. Each time a learner asks a question, the application retrieves old messages, builds the prompt, calls the model, and writes the question/answer to the repository. When a Vector Store or tools are also enabled, a request additionally involves semantic retrieval, embedding generation, and external operations.

The operations team observes P95 HTTP response latency increasing from 2.4 seconds to 5.1 seconds. If you only have the metric "`ChatClient` took 5.1 seconds", no one knows whether the cause is:

- **Reading old messages** being slow due to the DB connection pool or cache misses.
- **Writing the user message** being slow because `saveAll` replaces a large snapshot.
- **The model** being slow due to queue/provider time or increased prompt tokens.
- **Writing the assistant message** being slow after the model has already responded.
- **The Vector Store** taking a long time to search or write embeddings.
- **Tool calling**, guardrails, summary/compaction, or application queues taking up time.

Therefore, this lesson guides you on **measuring stages with clear boundaries**, rather than calling everything "AI latency".

The lesson **"Measuring Memory Read and Write Latency Separately from Model Latency"** belongs to the **Performance and Monitoring** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module's goal is to learn how to manage conversational context using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; practice storing/retrieving messages, managing context windows, and semantic retrieval via Vector Store, while controlling privacy, cost, and consistency.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between `end-to-end latency`, `ChatClient latency`, `Advisor inclusive latency`, `model latency`, `repository read/write latency`, and streaming `TTFT`.
2. Read the built-in observations/metrics of **Spring AI 2.1** without mistaking Advisor duration for the Advisor's own exclusive time.
3. Use **Micrometer `Timer`** to write a decorator that separately measures `ChatMemoryRepository.findByConversationId`, `saveAll`, `deleteByConversationId`, and `findConversationIds`.
4. Add measurements at the `ChatMemory.get/add/clear` layer to know the window processing time outside the repository; avoid double-counting two nested metrics.
5. Configure Spring Boot Actuator + Prometheus and PromQL to view average, P95/P99, error rate, throughput, and cache hit/miss.
6. Compare sync/stream and measure **time to first token** separately from **time to last token**, including cancellation cases.
7. Further isolate the cost of embeddings, Vector Store, and tool calling; understand the boundaries of Session Memory 2.1.
8. Design traces, tags, and logs without leaking `conversationId`, prompts, or sensitive information.
9. Test instrumentation using a fake clock, without relying on `Thread.sleep` and without calling a real LLM.

> **API Scope:** This document is based on **Spring AI 2.1.0** and the corresponding Micrometer/Spring Boot Actuator versions. `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` have been marked *deprecated* as of 2.1.0 in favor of **Session Memory**. The repository decorator example applies to legacy/migrating systems; a later section explains how to measure Session Service/Repository without mixing storage types. **`VectorStoreChatMemoryAdvisor` is not deprecated**.

## 2. Breaking Down a Synchronous ChatClient Turn

A simple text request can be modeled as follows:

```mermaid
sequenceDiagram
    autonumber
    participant API as HTTP/API
    participant CLIENT as ChatClient
    participant MEM as MessageChatMemoryAdvisor
    participant CM as MessageWindowChatMemory
    participant REPO as ChatMemoryRepository
    participant MODEL as ChatModel/provider
    API->>CLIENT: user question + conversationId
    CLIENT->>MEM: before(request)
    MEM->>CM: get(id)
    CM->>REPO: findByConversationId(id)
    REPO-->>CM: old list
    CM-->>MEM: history
    MEM->>CM: add(id, UserMessage)
    CM->>REPO: findByConversationId(id)
    REPO-->>CM: snapshot
    CM->>REPO: saveAll(id, snapshot + USER)
    MEM->>MODEL: prompt + history + current question
    MODEL-->>MEM: assistant response
    MEM->>CM: add(id, AssistantMessage)
    CM->>REPO: findByConversationId(id)
    REPO-->>CM: snapshot
    CM->>REPO: saveAll(id, snapshot + ASSISTANT)
    MEM-->>CLIENT: response
    CLIENT-->>API: response
```

In the diagram, **the same request may call the repository multiple times**. For example, `MessageWindowChatMemory.add` reads the snapshot, processes it, and calls `saveAll`; the Advisor may have already called `get` beforehand. Reading after the assistant, synchronization/transactions, and exact operation counts depend on the specific implementation/version and Advisor configuration; the diagram is a **typical logical model**, not a promise of a fixed SQL query count for every backend.

A common misconception: `MessageChatMemoryAdvisor` writes the user message **before the model**, then the assistant message **after the model**. If total request time increases because writing the assistant message after the model finishes is slow, the user still has to wait, even though `ChatModel` returned a response quickly.

### 2.1. Time Intervals to Name

| Symbol | Measurement Boundary | What Is Actually Measured |
| --- | --- | --- |
| `T_http` | HTTP request received → HTTP response completed | Auth, queue, controller, ChatClient, serialization, network server; usually server-side end-to-end. |
| `T_client` | `ChatClient.call()` starts → completes | Entire Advisor chain, model, tools, memory, augmentation, and surrounding code. |
| `T_memory_get` | `ChatMemory.get(id)` | Building the memory list from the repository, potentially including internal processing. |
| `T_memory_add` | `ChatMemory.add(id, messages)` | Read–process–save snapshot; may include **both read and write**. |
| `T_repo_find` | `repository.findByConversationId(id)` | Duration of one repository API call; may only be a cache hit if wrapped at a higher layer. |
| `T_repo_save` | `repository.saveAll(id, messages)` | Duration of one **snapshot-replacement** save; includes serialization/driver/transaction depending on the instrumented layer. |
| `T_model_call` | Each `ChatModel.call` or model round | Model adapter, client SDK, network, and provider according to instrumentation; not inherently just GPU token generation time. |
| `T_vector_query` | `VectorStore.similaritySearch` | May include embedding generation and vector DB operations depending on the provider. |
| `T_tool` | Tool execution | Tool I/O/side effects, outside of model inference. |
| `T_compaction` | Post-turn summary/compaction | May be synchronous or async, with or without impact on response latency. |

Markers must share consistent units, sampling, and time windows. In Java, use **`System.nanoTime()`** or Micrometer's monotonic clock for durations; `System.currentTimeMillis()`/system timestamps are suitable for business timestamps, not ideal for calculating intervals because wall clocks can be adjusted.

### 2.2. Which Formula Is Valid?

If a request is a **non-overlapping sequential chain** and we instrument **exclusive segments**, we can approximate:

\[
T_{\text{client}} \approx T_{\text{memory-exclusive}} + T_{\text{RAG-exclusive}} + T_{\text{model}} + T_{\text{tool-exclusive}} + T_{\text{other}}
\]

However, in real implementations:
- `T_memory_add` **includes** `T_repo_find` and `T_repo_save`.
- `T_client` **includes** the duration of the Advisors/model inside it.
- `T_vector_query` may **include** an `EmbeddingModel` call.
- With streaming and async tasks, two steps may overlap or run after the response has been returned.
- One request may call the model **multiple rounds** due to tool calling or summarization.
- Timer metrics aggregate many requests; you cannot subtract two P95 histograms and treat the difference as the P95 of the remaining part.

**Therefore, you must not mechanically deduce `T_memory = T_client - T_model`.** That difference also contains RAG, tools, queues, prompt assembly, network/serialization, Advisor pre/post logic, and skew from multiple model rounds.

## 3. What Metrics Does Spring AI 2.1 Record Automatically?

Spring AI integrates Micrometer Observation with `ChatClient`, Advisors, `ChatModel`, `EmbeddingModel`, and `VectorStore`. **Standard observations do not automatically replace a granular Timer for `ChatMemoryRepository.findByConversationId` or `saveAll`**; to separate memory operations, you must instrument them at the right boundaries.

| Observation/Meter | Measurement Boundary | What Cannot Be Concluded From It Alone |
| --- | --- | --- |
| `spring.ai.chat.client` | Entire `ChatClient.call/stream`. | Cannot tell how much time was spent on memory writes. |
| `spring.ai.advisor` | One Advisor, **including inner Advisors**. | Cannot treat the entire Advisor duration as its own overhead. |
| `gen_ai.client.operation` | `ChatModel` and instrumented model operations. | Not the full HTTP response; does not distinguish memory read/write. |
| `gen_ai.client.token.usage` | Input/output tokens of models supporting reporting. | Does not represent DB read count; not exact cost if provider pricing/caching differs. |
| `db.vector.client.operation` | `VectorStore` `query/add/upsert/delete`. | Not `ChatMemoryRepository` JDBC/NoSQL; does not describe the whole request's time. |
| `spring.ai.tool` | Tool operations within a model call round. | Cannot be lumped together with model inference. |
| **Custom** `app.chat.memory.repository.operation` | Individual `find/save/delete/list` calls. | Excludes model; does not represent complete `ChatMemory.add` if only wrapping the repository. |
| **Custom** `app.chat.memory.operation` | `get/add/clear` at the ChatMemory layer. | Nests with repository metrics; must be separated when reporting. |

The **first name** in the table is Spring AI's observation name; when exported to Prometheus, series names are **normalized** with suffixes. Names starting with `app.` are **custom proposals in this lesson**, not built-in default metrics.

### 3.1. Prometheus Series Documented by Spring AI

| Meter | Commonly Exported Series | Meaning |
| --- | --- | --- |
| ChatClient | `gen_ai_chat_client_operation_seconds_count`, `..._sum`, `..._max` | Number of completed ChatClient calls and total duration. |
| ChatModel | `gen_ai_client_operation_seconds_count`, `..._sum` | Number of model operations and model layer duration. |
| Token usage | `gen_ai_client_token_usage_total` | Total tokens, labeled with `gen_ai_token_type`. |
| Vector Store | `db_vector_client_operation_seconds_count`, `..._sum` | Duration of `query/add/upsert/delete` operations. |

Some registries support `..._active_count` series for currently running measurements. **`_seconds_sum / _seconds_count`** gives the average of completed operations, **not P95**; `_seconds_max` does not replace percentiles. To get a P95 that can be aggregated across services/pods, appropriate histogram buckets are required.

**Remember to distinguish the source:** `gen_ai.client.operation` can be instrumented for both embedding models and chat models. When analyzing ChatModel latency, filter by the appropriate `gen_ai.operation.name` and model/provider rather than blindly summing every `gen_ai_client_operation`.

### 3.2. Advisor Duration Is Inclusive

`spring.ai.advisor` measures the execution time of an Advisor **including inner advisors**. For example, `MessageChatMemoryAdvisor` runs outside `ToolCallingAdvisor` and `QuestionAnswerAdvisor`. A trace might look like this:

```text
ChatClient                                  2.800 ms
└── MessageChatMemoryAdvisor               2.770 ms (inclusive)
    └── ToolCallingAdvisor                 2.660 ms (inclusive)
        └── QuestionAnswerAdvisor          2.600 ms (inclusive)
            └── ChatModel                  2.200 ms
```

**Do not read "MessageChatMemoryAdvisor took 2,770 ms" as "memory read/write took 2,770 ms".** It includes both the model and RAG. To know memory-specific time, add spans/timers to `ChatMemory.get/add` and `ChatMemoryRepository.find/save`; when analyzing traces, use self-time/exclusive duration according to the tracer's semantics rather than summing parent spans.

## 4. Three-Layer Measurement Model to Avoid Double Counting

You should instrument at **three boundary layers** instead of a single stopwatch:

```mermaid
flowchart TD
    HTTP["T_http: full HTTP request"] --> CLIENT["T_client: ChatClient + Advisor chain"]
    CLIENT --> MEM["T_memory: ChatMemory.get/add/clear"]
    MEM --> REPO["T_repo: ChatMemoryRepository.find/save/delete"]
    CLIENT --> VECTOR["T_vector: vector query/add"]
    CLIENT --> MODEL["T_model: ChatModel model rounds"]
    CLIENT --> TOOL["T_tool: tool execution"]
    CLIENT --> OTHER["Prompt/template, authz, app code"]
```

Here the arrows represent **containment/contribution relationships**, not necessarily chronological order. If using Session Memory, replace the `ChatMemory`/`ChatMemoryRepository` branch with `SessionService`/`SessionRepository` while keeping the layered approach.

**One request corresponds to many samples.** For instance, a turn with three `find` calls and two `saveAll` calls produces **five repository observations**, whereas `ChatClient` has only one call and `ChatModel` has one or more operations. The sample-to-call ratio is useful diagnostic data.

### 4.1. Clearly Layered Custom Metrics

| Custom meter | Unit | **Allowed** Tags | Question Answered |
| --- | --- | --- | --- |
| `app.chat.memory.repository.operation` | seconds (Timer) | `operation=find/save/delete/list`, `outcome=success/error`, `backend=jdbc/redis/mongo/inmemory` | How long does each repository operation take? |
| `app.chat.memory.operation` | seconds (Timer) | `operation=get/add/clear`, `outcome` | How long do window processing + repository I/O take? |
| `app.chat.memory.messages` | messages (DistributionSummary) | `stage=read/after_write`, `backend` | Is the number of messages in snapshots growing? |
| `app.chat.memory.cache.calls` | calls (Counter) | `tier=l1/l2`, `result=hit/miss` | Is the cache reducing backend reads? |
| `app.chat.stream.ttft` | seconds (Timer) | `mode`, `outcome` depending on design | How long after subscribe does the first chunk arrive? |
| `app.chat.stream.total` | seconds (Timer) | `terminal=complete/error/cancel` | How long does a stream stay alive? |
| `app.chat.turn.queue.wait` | seconds (Timer) | `policy=serial/none` | How long is the delay waiting for a per-session lock/turn? |

**Unbounded-value labels are prohibited**: `conversationId`, `userId`, raw queries, requestId, document IDs, exception messages, arbitrary paths, or full model prompts. They cause high cardinality and data exposure risks. For traces that need per-request identification, use an authorized/masked correlation ID—never put it in metric labels.

## 5. Choosing Exact Instrumentation Points

There are three useful placement points, each measuring a different purpose:

1. **Wrap `ChatMemoryRepository`**: reveals the duration of read/write/delete operations called by Spring AI; if a cache decorator sits in between, place the wrapper **below the cache** when you want to measure actual DB latency.
2. **Wrap `ChatMemory`**: reveals the total cost of `get/add/clear`, including deserialization, window processing, and repository read/write; do not sum directly with repository timers because they overlap.
3. **Use built-in observations on `ChatClient`/`ChatModel`**: reveals downstream model, tool, and full request costs; measures a broader scope, not a substitute for storage instrumentation.

### 5.1. Cache Boundaries

```text
MessageWindowChatMemory
   |
   +--> TimedChatMemoryRepository(outer)
          |
          +--> L1 Cache
                 +--> L2 Cache (optional)
                        +--> TimedChatMemoryRepository(inner)
                               +--> Durable JDBC/NoSQL repository
```

- **Outer timer** measures the read experience at the repository port called by memory: fast L1 hits, slow misses reaching the DB.
- **Inner timer** only runs when the cache actually has to query the backend; it measures DB round trip/serialization. Without a cache, only one timer is needed.
- **Cache hit/miss counter** helps explain why outer is faster than inner.
- **Note:** use the same metric name with a distinct `layer=logical/backend` tag if two wrappers are genuinely needed; do not merge them and interpret them as a single layer. The main code example below uses only **one wrapper**, so it will not emit duplicate measurements unless configured otherwise.

### 5.2. Identifying Types of Slowness

| Symptom | Suggested Metric to Check | Suspects |
| --- | --- | --- |
| `T_repo_find P95` increases | `app.chat.memory.repository.operation{operation=find}` | DB/index/network, cache miss, connection pool. |
| `T_repo_save P95` increases | `operation=save` | Transaction locks, snapshot size, serialization, DB writes. |
| `T_memory_add` increases but `T_repo_save` does not | `app.chat.memory.operation{operation=add}` | Read and window processing, metadata/serialization. |
| `T_model` increases while repo is stable | `gen_ai.client.operation` and token usage | Provider/network, long inputs, long outputs, rate limits/retries. |
| `T_client` increases while model & repo are stable | Advisor, RAG, tools, queue, application code | Other steps or async/round overlap. |
| `T_vector_query` increases | `db.vector.client.operation{db.operation.name=query}` | Embedding, vector index, filter, DB/query. |
| `TTFT` increases while throughput is stable | Custom streaming TTFT | Cold start, queue, network, prompt prefill, or memory before stream. |

**Remember:** "slow model" in framework metrics only identifies the **model API layer**; to attribute blame to provider inference, network, or rate limits, you need provider and lower-level HTTP client logs/telemetry.

## 6. Java Example: A Decorator That Properly Measures ChatMemoryRepository

The most reliable measurement method in the legacy persistence path is creating a **decorator** implementing all four `ChatMemoryRepository` methods, forwarding calls, and only recording timing. The decorator **does not modify messages**, does not alter `MessageWindowChatMemory` policies, and does not add caching on its own. Crucially, it records **both success and error**.

### 6.1. Complete Code

```java
import java.util.List;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.util.Assert;

public final class TimedChatMemoryRepository
        implements ChatMemoryRepository {

    private static final String METER_NAME =
            "app.chat.memory.repository.operation";

    private final ChatMemoryRepository delegate;
    private final MeterRegistry registry;
    private final String backend;

    public TimedChatMemoryRepository(
            ChatMemoryRepository delegate,
            MeterRegistry registry,
            String backend) {

        Assert.notNull(delegate, "delegate must not be null");
        Assert.notNull(registry, "MeterRegistry must not be null");
        Assert.hasText(backend, "backend is required");

        this.delegate = delegate;
        this.registry = registry;

        // backend must be a FIXED value selected by the application,
        // e.g. jdbc, redis, mongodb; never a raw connection string.
        this.backend = backend;
    }

    @Override
    public List<String> findConversationIds() {
        return measure("list", delegate::findConversationIds);
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        return measure("find",
                () -> delegate.findByConversationId(conversationId));
    }

    @Override
    public void saveAll(
            String conversationId, List<Message> messages) {

        measure("save", () -> {
            delegate.saveAll(conversationId, messages);
            return null;
        });
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        measure("delete", () -> {
            delegate.deleteByConversationId(conversationId);
            return null;
        });
    }

    private <T> T measure(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        }
        catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            Timer timer = Timer.builder(METER_NAME)
                    .description("Latency of one chat memory repository call")
                    .tag("operation", operation)
                    .tag("backend", backend)
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);

            sample.stop(timer);
        }
    }
}
```

**Key design points:**

- `Timer.Sample.start(registry)` uses the **registry's monotonic clock** for duration; it never subtracts wall-clock timestamps.
- `try/finally` ensures samples are recorded whether the operation succeeds or throws an exception; exceptions **are rethrown**, never swallowed into a successful response.
- `operation` has only four fixed values: `find`, `save`, `delete`, `list`.
- `backend` comes from a bounded set of values controlled by trusted configuration, never a JDBC URL or tenant ID.
- `outcome` has two values: `success/error`. You must count errors as well instead of measuring only successful requests.
- `publishPercentileHistogram()` builds histogram buckets that can be aggregated for P95/P99 in Prometheus; enabling histograms across **too many series** increases memory/metrics cost, so limit tags and bucket ranges/SLOs.
- The code **does not log** `conversationId`, `Message.getText()`, SQL parameters, or query results. This is safe by default.
- `saveAll` is measured as **one snapshot-replacement operation**, not an append. How many rows are written depends on the backend, dialect, and conversation state.

**Exact boundary:** if `delegate` is a repository with an internal cache, the Timer measures **cache + backend**, not SQL alone. To measure actual DB latency, the decorator must sit **closest to the backend** or be paired with corresponding JDBC/driver/pool observations.

### 6.2. Why Not Just Use @Timed on ChatClient?

`@Timed` placed on a controller or service calling `ChatClient` (with the corresponding instrumentation/AOP enabled) typically measures **the entire call**: model, advisors, repository, RAG, and tools. It is useful for user-facing SLAs, but **cannot answer how slow `saveAll` is**.

Putting `@Timed` on `MessageChatMemoryAdvisor` also fails to isolate memory because the Advisor measures an **inclusive scope**. A repository-boundary decorator provides the necessary precision without depending on Advisor ordering.

### 6.3. Recording Snapshot Size Without Leaking Content

If you want to correlate latency with the number of messages written, add a `DistributionSummary` to the decorator:

```java
import io.micrometer.core.instrument.DistributionSummary;

// After delegate.saveAll(...) succeeds:
DistributionSummary.builder("app.chat.memory.snapshot.messages")
        .description("Number of messages in saved snapshot")
        .baseUnit("messages")
        .tag("backend", backend)
        .register(registry)
        .record(messages.size());
```

This is an **optional extension snippet**, not part of the class in section 6.1. If added, place it on the **successful write** path; saving a snapshot of 20 messages should record **20**, not "20 messages added" (because `saveAll` is a replace). If you want to measure size in bytes, compute byte count only after safe serialization and consider the overhead of counting itself.

Do not put `messages.size()` or `conversationId` in tags. The message count goes into the **measurement**; only finite grouping dimensions belong in tags.

## 7. Measuring ChatMemory.get/add/clear for Total Processing Cost

`MessageWindowChatMemory` is responsible for combining messages, handling `SystemMessage`, trimming the window, and calling the repository. Consequently, `ChatMemory.add` can spend time on **read + processing + save**.

A separate `ChatMemory` decorator helps answer: "How long does each Advisor call to `memory.add` take?", while the repository decorator reveals each underlying storage call.

### 7.1. TimedChatMemory Example

```java
import java.util.List;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class TimedChatMemory implements ChatMemory {

    private final ChatMemory delegate;
    private final MeterRegistry registry;

    public TimedChatMemory(ChatMemory delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public List<Message> get(String conversationId) {
        return timed("get", () -> delegate.get(conversationId));
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        timed("add", () -> {
            delegate.add(conversationId, messages);
            return null;
        });
    }

    @Override
    public void clear(String conversationId) {
        timed("clear", () -> {
            delegate.clear(conversationId);
            return null;
        });
    }

    private <T> T timed(String operation, Supplier<T> work) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return work.get();
        }
        catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.chat.memory.operation")
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

`ChatMemory` has `add(String, Message)` as a **default method** that delegates to `add(String, List<Message>)`; therefore, the implementation above only needs to override the list overload, `get`, and `clear`.

### 7.2. Reading Both Metric Layers Together

Suppose a single `memory.add(C1, U1)` call has these timings:

```text
ChatMemory.add(C1)                     25 ms  (parent)
├── ChatMemoryRepository.find(C1)       8 ms  (child)
├── merge/window processing             2 ms  (self work)
└── ChatMemoryRepository.save(C1)      15 ms  (child)
```

Here:

\[
25 \text{ ms (add)} = 8 \text{ ms (find)} + 2 \text{ ms (processing)} + 15 \text{ ms (save)}
\]

However, do **not** report 25 + 8 + 15 = 48 ms as the actual time, because 8 and 15 sit **inside** 25. If you want to report `T_processing` separately, measure exclusive segments within an application-controlled window implementation; **do not subtract the P95 of different meters** to compute processing P95.

### 7.3. When Results Do Not Match Expectations

If `ChatMemory.add` timer = 100 ms, while repository `find` = 20 ms and `save` = 30 ms, the remaining 50 ms could be:
- lock contention at the memory/cache layer;
- serialization/copying of metadata outside the repository wrapper;
- queuing or scheduling used by custom code;
- other overhead.

Only when durations belong to **the same call, without overlap, using the same clock/range** can you subtract them to estimate self-time. You cannot subtract **aggregated averages across different sample sets** and deduce the cause for a specific request.

## 8. Wiring Instrumentation into Spring Boot and ChatClient

The following example assumes the project already has **one durable `ChatMemoryRepository` bean** (JDBC/Redis/MongoDB or custom) and a `ChatModel`. Create a `ChatMemory` bean that wraps the repository itself; do not expose another repository bean of the same type via `@Bean` as that easily causes multiple candidates during auto-wiring.

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryMonitoringConfiguration {

    @Bean
    ChatMemory monitoredChatMemory(
            ChatMemoryRepository durableRepository,
            MeterRegistry meterRegistry) {

        ChatMemoryRepository repositoryWithTimers =
                new TimedChatMemoryRepository(
                        durableRepository, meterRegistry, "jdbc");

        ChatMemory windowMemory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repositoryWithTimers)
                .maxMessages(12)
                .build();

        return new TimedChatMemory(windowMemory, meterRegistry);
    }

    @Bean
    ChatClient monitoredChatClient(
            ChatModel chatModel,
            ChatMemory monitoredChatMemory) {

        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "You are a Java tutor. Respond in English.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(monitoredChatMemory)
                                .build())
                .build();
    }
}
```

**Conditions:** replace `"jdbc"` with a declared backend value matching reality; this snippet **does not configure a DataSource or model provider on its own**. If other `ChatMemory` or `ChatClient` beans already exist, check auto-configuration and bean qualifiers. Do not run two memory Advisors writing to the same conversation simultaneously without designing against duplication.

### 8.1. Running Two Turns to Observe

```java
String conversationId = java.util.UUID.randomUUID().toString();

String a1 = monitoredChatClient.prompt()
        .user("My project uses Java 21.")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();

String a2 = monitoredChatClient.prompt()
        .user("Which Java version did I choose?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`monitoredChatClient` here is a Spring-injected variable, not a static API. Both turns use the same **server-issued** ID. In multi-user deployments, always verify the ID belongs to the current user/tenant; never use a shared default ID.

Observe the results:
- `app.chat.memory.operation{operation=get}` shows history loading time.
- `app.chat.memory.operation{operation=add}` shows USER/ASSISTANT adding time.
- `app.chat.memory.repository.operation{operation=find/save}` shows each backend operation's duration.
- `gen_ai.client.operation` shows model operations.
- Observation `spring.ai.chat.client` shows end-to-end ChatClient duration (in Prometheus: `gen_ai_chat_client_operation_seconds_*`).

**Note:** the number of `get`/`add` calls in a turn depends on the implementation/Advisor; do not write a default alert saying "every ChatClient call must have exactly 2 `find` and 2 `save` calls" without verifying.

## 9. JUnit 5: Testing Timers with MockClock, Without Real Sleeps

Instrumentation should be tested **independently** of the model provider. Micrometer provides `MockClock`; we can advance fake time whenever the delegate runs, then verify that the Timer captures the expected samples. The test calls no LLM, creates no log files, and never uses `Thread.sleep`.

### 9.1. Fake Repository with Deterministic Latency

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class TimedChatMemoryRepositoryTest {

    @Test
    void distinguishesFindAndSaveLatency() {
        MockClock clock = new MockClock();
        try (SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock)) {

            ChatMemoryRepository storage =
                    new InMemoryChatMemoryRepository();

            ChatMemoryRepository delegate = new ChatMemoryRepository() {
                @Override
                public List<Message> findByConversationId(String id) {
                    clock.add(Duration.ofMillis(7));
                    return storage.findByConversationId(id);
                }

                @Override
                public void saveAll(String id, List<Message> messages) {
                    clock.add(Duration.ofMillis(13));
                    storage.saveAll(id, messages);
                }

                @Override
                public void deleteByConversationId(String id) {
                    storage.deleteByConversationId(id);
                }

                @Override
                public List<String> findConversationIds() {
                    return storage.findConversationIds();
                }
            };

            var timed = new TimedChatMemoryRepository(
                    delegate, registry, "fake");

            assertTrue(timed.findByConversationId("c1").isEmpty());
            timed.saveAll("c1", List.of(new UserMessage("Hello")));

            Timer read = registry.find(
                    "app.chat.memory.repository.operation")
                    .tags("operation", "find",
                            "backend", "fake", "outcome", "success")
                    .timer();

            Timer write = registry.find(
                    "app.chat.memory.repository.operation")
                    .tags("operation", "save",
                            "backend", "fake", "outcome", "success")
                    .timer();

            assertNotNull(read);
            assertNotNull(write);
            assertEquals(1L, read.count());
            assertEquals(1L, write.count());
            assertEquals(7.0,
                    read.totalTime(TimeUnit.MILLISECONDS), 0.0001);
            assertEquals(13.0,
                    write.totalTime(TimeUnit.MILLISECONDS), 0.0001);
        }
    }
}
```

This is a single-JVM **metric contract** test, not a database benchmark. It proves the Timer separates `find` and `save` correctly, not that PostgreSQL actually takes 7 or 13 ms.

### 9.2. Verifying Errors Are Recorded Too

Extend the fake `saveAll` to throw `IllegalStateException`, then verify:
- the caller **receives the exception** rather than having the decorator swallow it;
- the `Timer` with `operation=save`, `outcome=error` increments its count;
- no `outcome=success` sample is recorded for the failed write;
- the timer stops in `finally` even when the backend throws;
- if tracing is enabled, the span records an error outcome but **does not contain secret exception messages** in tags.

**Never create a tag named `exceptionMessage` containing the actual exception text**: SQL errors can include user input or SQL literals. If categorization is needed, use a bounded set like `error_kind=timeout/constraint/unavailable/other` classified by the application.

### 9.3. Testing Four Independent Timing Layers

A complete test strategy:
- fake `ChatMemoryRepository` advancing `MockClock` in `find/save`;
- custom `ChatMemory` wrapping the repository and advancing `MockClock` for window processing;
- fake `ChatModel` controlling its own latency without HTTP calls;
- `ChatClient` configured with a Memory Advisor like production;
- assert that the model Timer does not change when only `saveAll` latency increases, and the repository Timer does not change when only model latency increases;
- run **per request**, using correlation/traces in the test to verify parent-child relationships rather than inferring from aggregate histograms.

If a fake `ChatModel` via SPI is impractical due to provider requirements, you can unit-test the repository layer separately and use integration tests with a fake model supported by the corresponding test library. Never make real network calls in unit tests.

## 10. Enabling Spring Boot Actuator and Prometheus

To export metrics, the project needs Micrometer/Actuator and an appropriate registry. If the application uses Spring Boot managed by the Spring AI/BOM, add dependencies as follows:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Do not pin arbitrary versions different from the Spring Boot/Spring AI BOM, especially when upgrading across major lines. You do not need a real database/model provider to test **custom timers**; however, to observe real model or Vector Store observations, calls must reach those components.

### 10.1. Safe Initial Configuration

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: never

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    vectorstore:
      observations:
        log-query-response: false
    tools:
      observations:
        include-content: false
```

This is an **illustrative** Spring Boot configuration; verify the corresponding properties against the library version in your application. Per Spring AI 2.1 documentation, logging prompts, completions, Vector Store responses, or tool content is **disabled by default** because it can expose user data. In real environments, `/actuator/prometheus` and `/actuator/metrics` endpoints must be **access-protected** via network policies/authorization—never exposed publicly to the Internet just because they are enabled.

### 10.2. Checking Generated Metrics

After running a ChatClient turn, inspect internally, for example:

```text
GET /actuator/metrics
GET /actuator/metrics/app.chat.memory.repository.operation
GET /actuator/metrics/app.chat.memory.repository.operation?tag=operation:find
GET /actuator/prometheus
```

`/actuator/metrics` uses **original dot-separated Micrometer names**, whereas Prometheus exports series converted to underscore-separated names. Custom meters do not appear until an operation/timer is registered; an error path that has not occurred yet will not have an `outcome=error` series.

### 10.3. Custom Series in Prometheus

With `Timer.builder("app.chat.memory.repository.operation")` and histograms, you may see:

```text
app_chat_memory_repository_operation_seconds_count{operation="find",backend="jdbc",outcome="success"} 540
app_chat_memory_repository_operation_seconds_sum{operation="find",backend="jdbc",outcome="success"} 2.16
app_chat_memory_repository_operation_seconds_bucket{operation="find",backend="jdbc",outcome="success",le="0.05"} 530
```

**Numbers are illustrative examples**, not measurements from a real project. Duration units are **seconds** in Prometheus, even if in Java you read `Timer.totalTime(TimeUnit.MILLISECONDS)`. The histogram label `le` represents the bucket upper bound. Actual buckets depend on the Micrometer registry, `publishPercentileHistogram`, and distribution/SLO settings.

### 10.4. Protecting Dashboard Access

Metrics can reveal backend names, model versions, workload patterns, tool usage frequency, or system state. Protect `/actuator/prometheus`, limit monitoring retention, and never export raw IDs or request payloads. If tracing a specific conversation, apply access control, sampling, masking of sensitive fields, and appropriate retention periods.

## 11. PromQL: Average, P95, Error Rate, and Throughput

### 11.1. Average Repository Latency by Operation

```promql
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_sum{
    backend="jdbc",outcome="success"
  }[5m])
)
/
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_count{
    backend="jdbc",outcome="success"
  }[5m])
)
```

Results are in **seconds/operation**. This calculates over operations that **have completed** in the recent 5-minute window; it does not reflect the latency of a currently hung request.

### 11.2. P95 Repository Latency by Operation

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(app_chat_memory_repository_operation_seconds_bucket{
      backend="jdbc",outcome="success"
    }[5m])
  )
)
```

Requirement: histogram buckets must actually be exported (e.g., code called `publishPercentileHistogram()`), and services/scopes must use compatible bucket layouts. Never aggregate buckets from services with completely different semantics under one name and treat the result as a unified P95.

**P95 = 0.080s** means roughly 95% of operations in the observed distribution (via histogram estimation) completed in ≤ 80ms. It does **not** mean 95% of chat requests had total memory time ≤ 80ms if each request executes multiple find/save operations.

### 11.3. Error Rate by Operation

```promql
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_count{
    outcome="error"
  }[5m])
)
/
sum by (operation) (
  rate(app_chat_memory_repository_operation_seconds_count[5m])
)
```

When there are no errors, no error series may exist beforehand; dashboards should handle empty results gracefully rather than displaying `NaN` as a system error. Timeout/connection errors can take longer and reduce completed throughput, so also monitor **in-flight operations** and connection pools.

### 11.4. Memory Write Throughput

```promql
sum by (backend) (
  rate(app_chat_memory_repository_operation_seconds_count{
    operation="save",outcome="success"
  }[5m])
)
```

This is **completed `saveAll` calls per second**, not tokens, new messages, user turns, or SQL rows written. One `saveAll` can replace an entire snapshot containing many messages.

### 11.5. Comparing ChatClient and the Model Layer

Average ChatClient duration:

```promql
sum(rate(gen_ai_chat_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
```

Average **model operation** duration (filter provider/model/operation name according to labels present in real data):

```promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
```

**Do not subtract these two expressions to infer memory latency.** They can have **different sample counts**, since one ChatClient call may trigger multiple model operations, embedding operations, or other caching/summarization. Without proper model filtering, `gen_ai_client_operation` may also include embeddings.

### 11.6. Proper Conditions for Reading P95/P99

- Each latency histogram must have **distinct semantics**, such as a single `repository.find`.
- Have **enough samples** in the statistical window; P99 over 20 requests is very noisy.
- Track errors, timeouts, and **in-flight hangs** alongside success percentiles; measuring only successes misses slow failures.
- Use the same aggregation window, environment, backend, and version when comparing.
- When evaluating changes, measure before/after with the **same workload** and similar concurrency levels.
- Never use `avg(P95 instance A, P95 instance B)` as the cluster P95; aggregate histograms first, then run `histogram_quantile`.

## 12. Streaming: Measuring TTFT, Total Stream, and Memory Post-Processing

With `ChatClient.stream()`, there are at least three critical milestones:

1. **Subscription start**: the reactive stream actually starts, distinct from merely constructing the `Flux` object.
2. **First non-empty content chunk**: the user sees output for the first time — commonly used to estimate `TTFT`.
3. **Terminal signal**: the stream completes, errors, or is cancelled (`complete/error/cancel`).

`TTFT` **is not model latency**: it also includes memory reads, retrieval, prompt assembly, waiting for model prefill, and network transit up to the first chunk. Total stream duration **is not the user-perceived time from clicking send** if the application queues before subscribing.

### 12.1. Reactor Code Measuring from Subscribe

The snippet below creates per-subscription timers using `Flux.defer`, avoiding shared timing variables across requests:

```java
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import reactor.core.publisher.Flux;

public final class StreamingLatencyService {

    private final ChatClient chatClient;
    private final MeterRegistry registry;

    public StreamingLatencyService(
            ChatClient chatClient, MeterRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    public Flux<String> stream(
            String authorizedConversationId, String question) {

        // Authorization occurs in the caller before this method.
        return Flux.defer(() -> {
            long start = System.nanoTime();
            AtomicBoolean sawFirstContent = new AtomicBoolean();

            return chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            MemoryAdvisor.CONVERSATION_ID,
                            authorizedConversationId))
                    .stream()
                    .content()
                    .doOnNext(chunk -> {
                        if (chunk != null
                                && !chunk.isEmpty()
                                && sawFirstContent.compareAndSet(false, true)) {
                            registry.timer("app.chat.stream.ttft")
                                    .record(
                                            System.nanoTime() - start,
                                            TimeUnit.NANOSECONDS);
                        }
                    })
                    .doFinally(signal -> {
                        String terminal =
                                signal.name().toLowerCase(Locale.ROOT);

                        registry.timer(
                                "app.chat.stream.total",
                                "terminal", terminal)
                                .record(
                                        System.nanoTime() - start,
                                        TimeUnit.NANOSECONDS);
                    });
        });
    }
}
```

`terminal` is drawn from Reactor's finite `SignalType` set, never raw user input. In production, you can normalize it down to `complete/error/cancel` if strictly low cardinality is required.

**Meaning and limitations:**

- `Flux.defer` is invoked upon subscription; if the caller creates a `Flux` and never subscribes, **there is no model call and no Timer** in this example.
- `doOnNext` records TTFT **once** on the first non-empty content chunk.
- If the stream errors or cancels **before the first chunk**, no TTFT sample is recorded; the total timer is still recorded via `doFinally`. Dashboards should distinguish "no tokens produced" from "fast TTFT".
- `doFinally` on `content()` reflects the subscription lifecycle of the content stream at the measurement point; it does not implicitly guarantee the database has committed every cleanup/assistant write in another stage.
- `doOnNext/doFinally` callbacks must be lightweight; heavy synchronous logging inside callbacks can itself add latency.
- A provider may batch multiple tokens into one chunk or emit empty chunks first; **first chunk ≠ technical first token from the provider** strictly.

### 12.2. Separating Memory Read/Write During Streaming

With `SessionAdvisors` and Memory Advisors:
- **Reading view/history** typically happens on the request path before the model begins emitting content.
- **Writing user/tool events** may occur before the model round.
- **Writing the assistant message** depends on response aggregation/finalization; a cancelled stream might not produce a complete assistant message.
- **Async compaction** can run after the response has been returned, so it is excluded from TTFT and may also fall outside the total stream timer at the measurement point above.

Spring AI 2.1 documentation notes that Session Advisors use a `Scheduler` to execute session reads/writes for `call()` and `stream()`; some reactive segments switch threads. If building custom Observations/traces, ensure **Reactor context propagation**, and never store `startTime` or `conversationId` in a mutable singleton field.

### 12.3. Do Not Mix Streaming and Sync Statistics

`ChatClient` observations include the tag `spring.ai.chat.client.stream=true/false`. Queries/dashboards should separate:
- Sync end-to-end latency.
- Stream TTFT.
- Stream total duration (complete/error/cancel).
- Model `call` duration versus model `stream` duration.
- Memory read/write per operation.
- Synchronous/async session compaction.

A 45-second stream with a 500ms TTFT delivers a completely different UX than a synchronous 45-second `call()`. Do not compare those two total durations under the same SLO.

## 13. Tool Calling, RAG, and Vector Memory: Each Layer Can Have Multiple Calls

When adding `QuestionAnswerAdvisor` or `VectorStoreChatMemoryAdvisor` and tools:

```mermaid
flowchart TD
    C["ChatClient"] --> M["Memory load/write"]
    M --> V["VectorStore similaritySearch / embed query"]
    V --> ROUND["ToolCallingAdvisor"]
    ROUND --> MODEL1["ChatModel round 1"]
    MODEL1 --> TOOL["Tool execution"]
    TOOL --> MODEL2["ChatModel round 2"]
    MODEL2 --> ANSWER["Final assistant"]
    ANSWER --> MW["Memory assistant write"]
```

The diagram only illustrates **the items to measure**; actual ordering and round counts depend on `Advisor.getOrder()` and configuration. In Spring AI 2.1, `MessageChatMemoryAdvisor` sits outside `ToolCallingAdvisor` by default, while `SessionMemoryAdvisor` sits inside the tool loop; a single turn can have **multiple session read/write operations and multiple model calls**.

### 13.1. When Is Vector Store Automatically Measured?

Spring AI provides the `db.vector.client.operation` observation for `query`, `add`, `upsert`, `delete` along with a DB type label. With `VectorStoreChatMemoryAdvisor`, both searching similar memory **and writing new memory** can generate Vector Store operations, often triggering embeddings.

Do not call Vector Store time "`ChatMemoryRepository read/write`":
- `VectorStoreChatMemoryAdvisor` **does not use `ChatMemoryRepository`**.
- `VectorStore` time can include embedding/query/index/network.
- If a retrieval requires embedding the question, the embedding model also emits `gen_ai.client.operation` metrics. Do not double-count this nested portion.
- `TOP_K` is the number of retrieved documents, not the message count in `MessageWindowChatMemory` or a token limit.
- Vector search uses metadata filters per conversation; you must enforce authorization and ensure tags/traces do not log raw filters containing user IDs.

### 13.2. Model Count Differs from ChatClient Count

A turn with tool calling:

```text
ChatClient call count             = 1
Model operation count             = 3
Tool execution count              = 2
Memory get/add count              = depends on Advisor
VectorStore query count           = depends on RAG order and model rounds
Session compaction model calls    = may add 0/1+ outside response
```

This is a **single-turn example**, not a mandatory rule. When alerting, track `model_calls_per_chat_turn` aggregated by the application from traces/counters; an increase in that ratio may stem from tool loops adding extra rounds rather than a slower provider.

### 13.3. Know Model Cost Without Equating Tokens with Time

Spring AI exports `gen_ai.client.token.usage` (Prometheus `gen_ai_client_token_usage_total`), categorized by `gen_ai_token_type=input/output/total` when supported by the provider. Track:
- input tokens per model call;
- output tokens;
- model rounds per turn;
- output length vs. latency;
- provider/model/version;
- retries/rate limits;
- vector embedding requests.

Increasing the memory window, RAG topK, or summary text **increases input tokens**, which typically impacts cost and processing time, though the relationship is not always linear. **Token count is not DB latency**; measuring each layer and correlating them reveals the true cause.

## 14. Session Memory 2.1: New Measurement Points Are Service and Repository

If the system uses `SessionAdvisors.builder(sessionService)` instead of legacy Chat Memory, do not try to attach `TimedChatMemoryRepository`: Session Memory does not call that SPI. It uses `SessionService` and `SessionRepository` storing an **append-only event log**, with an active view and compaction.

### 14.1. Measurement Table for Session Memory

| Proposed Measurement | Where to Place | Meaning |
| --- | --- | --- |
| `session.find_or_create` | `SessionService.findOrCreate` | Metadata/session creation and repository round trip. |
| `session.read_active` | `SessionService.getActiveMessages` / filtered view | Time to select the **active view**, not the full log. |
| `session.get_event_version` | `SessionRepository.getEventVersion` | Version-check overhead and cache consistency. |
| `session.append_event` | `SessionRepository.appendEvent` | Writing one event, potentially idempotent by event ID. |
| `session.append_events` | `SessionRepository.appendEvents` | Batch append with expectedVersion; both conflicts and latency. |
| `session.read_events` | `SessionRepository.findEvents`/`SessionService.getEvents` | Full/filtered event queries; distinguish SQL vs. view processing. |
| `session.compact` | `SessionService.compact` / compaction trigger/strategy | Summarization, writing boundaries, and version checks. |
| `session.delete` | `SessionService.delete` | Deleting session/events; does not replace all cache/vector retention. |

Operations/tags starting with `session.` are **proposed instrumentation**, not a list of built-in Spring AI meters. Choose **one appropriate placement** at `SessionService` or `SessionRepository` and ensure no double counting in reports.

### 14.2. Spring AI 2.1 Service Decorator

The Session Extension Points documentation describes the `SessionServiceDecorator` extension point for auto-configured services. You can use it to add instrumentation:

```java
// PSEUDOCODE — not a standalone compilable implementation.
@Bean
SessionServiceDecorator metricsForSession(MeterRegistry registry) {
    return delegate -> new InstrumentedSessionService(delegate, registry);
}
```

`InstrumentedSessionService` is a class **the application must implement itself** and must delegate every `SessionService` method. `SessionServiceDecorator` is only applied automatically to a Spring AI auto-configured service; a custom `SessionService` bean must be wrapped manually. **Do not** replace `SessionService` just to add a metric if doing so drops session lifecycle or compaction logic.

### 14.3. What Additional Latency Types Does Session Memory Introduce?

```text
SessionTurnAdvisor — full turn (inclusive)
  -> SessionMemoryAdvisor — per model round (inclusive)
     -> SessionService.getActiveMessages (read active view)
     -> SessionService.appendEvent (USER/TOOL)
     -> ChatModel (round)
     -> SessionService.appendEvent(s) (ASSISTANT)
  -> SessionTurnAdvisor.compaction
     -> Trigger/WindowCompactionStrategy
     -> ChatModelSummarizer (if any)
     -> appendEvents(expectedVersion) boundary/summary
```

With `asyncCompaction(true)`, compaction is scheduled **after the response**, so summarization latency may **stay out of user-facing latency** while still affecting system CPU/DB/model quota and active-view freshness. Track separately:
- `compaction.duration`, `compaction.error`, `compaction.conflict`;
- `compaction.queue_delay` and pending count;
- number of events covered, estimated tokens saved;
- time from turn completion until the summary takes effect.

**Do not conclude "compaction is free" just because the response does not wait for it.** It consumes resources and can contend with other requests.

### 14.4. Reading Session Active View Differs from Reading Raw Log

If you measure `SessionRepository.getEvents`, the result may contain **more events** than the active view. If you measure `SessionService.getActiveMessages`, it includes the additional cost of applying compaction boundaries, filtering/windowing, and constructing typed messages. The two read paths **do not share the same semantics**; dashboards should keep them separate rather than merging them into one "session.read" group.

Session JDBC documentation notes that `AI_SESSION_EVENT` has indexes on `session_id`/`seq`, boundary, and event type. An active view typically requires finding the boundary and loading relevant events; the number of queries is not a constant across every filter/window. Analyze SQL pool/index behavior **alongside** API Timers to pinpoint latency.

## 15. Proper Tracing: Measuring Each Span Without Doubling Latency

Metrics answer "how slow is the system?"; traces answer "where is a **specific request** slow?". When a conversation responds unusually slowly, a valid trace should distinguish multiple segments:

```text
trace: HTTP POST /api/chat                         3.200 ms
└── ChatClient                                      3.120 ms
    └── MessageChatMemoryAdvisor                   3.100 ms  [inclusive]
        ├── ChatMemory.get                            18 ms
        │   └── repository.find                       16 ms
        ├── ChatMemory.add(USER)                       31 ms
        │   ├── repository.find                        10 ms
        │   └── repository.save                        18 ms
        ├── RAG / VectorStore query                   180 ms
        ├── ChatModel call                          2.810 ms
        └── ChatMemory.add(ASSISTANT)                  36 ms
            ├── repository.find                        9 ms
            └── repository.save                       24 ms
```

This is an **illustrative trace**, not data taken from a real system. Child line figures are only meaningful if measured within the **same request** with proper clock/trace scoping; they may not sum to the exact millisecond due to overhead, other code, and scheduling. `MessageChatMemoryAdvisor` is an inclusive span containing the model as well, so the entire 3,100ms must not be labeled "memory".

### 15.1. ObservationRegistry When Custom Traces Are Needed

If the project enables Micrometer Tracing/Observation, you can use `ObservationRegistry` to create a **span/metric for a specific operation**. This example is independent of the `Timer` decorators above:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

final class ObservedMemoryRead {

    private final ObservationRegistry observations;

    ObservedMemoryRead(ObservationRegistry observations) {
        this.observations = observations;
    }

    <T> T traceRead(java.util.function.Supplier<T> readOperation) {
        Observation observation = Observation
                .createNotStarted("app.chat.memory.repository.read",
                        observations)
                .lowCardinalityKeyValue("operation", "find")
                .lowCardinalityKeyValue("component", "chat_memory");

        observation.start();

        try (Observation.Scope ignored = observation.openScope()) {
            try {
                return readOperation.get();
            }
            catch (RuntimeException | Error ex) {
                observation.error(ex);
                throw ex;
            }
        }
        finally {
            observation.stop();
        }
    }
}
```

**Instrumentation choice:** if the same call is wrapped with **both `Timer` and `Observation`**, both can record two meters for the same duration under different names; label them clearly or choose **one mechanism** as the source metric while keeping tracing complementary. `Observation` creates spans when tracing is configured accordingly, and does not guarantee export without an exporter/tracer.

The code above does not record IDs or message text in tags. **Do not** add `conversationId` as a low-cardinality key: Spring AI separates high-cardinality information for traces, and even traces must be authorized/anonymized when containing user IDs.

### 15.2. Sampling and Correlation

A monitoring architecture can:
- Collect **aggregated metrics** from all requests with minimal tags.
- Sample traces at an appropriate rate for latency debugging; increase sampling temporarily and under control during incidents.
- Use an opaque `requestId`/correlation ID in access-controlled logs, never as a metric label.
- Use trace/span IDs to connect HTTP → Advisor → DB → model → Vector Store/tools when context propagation succeeds.
- Never log verbatim prompts/completions or SQL values just to "have enough debug data".

**Practical limitation:** provider SDKs/streaming may switch threads, causing HTTP spans not to nest as expected. Spring AI 2.1 documents cases in async OpenAI streaming where the HTTP span does not sit under the model span because thread context was lost across a specific boundary. If you see an "orphaned" span, do not conclude there was no network call; check native HTTP telemetry and proper correlation.

## 16. SLO Set, Alert Thresholds, and Investigation Playbook

### 16.1. Layered SLO Examples

The values below are **illustrative examples**, not universal recommendations for every database/model:

| Component | Hypothetical SLO | Why Measure Separately? |
| --- | --- | --- |
| `repository.find` | P95 under **50 ms** | History reads should not be masked by model latency. |
| `repository.save` | P95 under **80 ms** | Slow message saves hurt both before and after the model. |
| `ChatMemory.add` | P95 under **120 ms** | Covers read, window processing, and write. |
| `VectorStore query` | P95 under **200 ms** | RAG/semantic memory can be a separate bottleneck. |
| Streaming TTFT | P95 under **1.5 s** | Focuses on perceived time to start responding. |
| ChatClient sync | P95 under **5 s** | SLO for the entire AI request. |
| Memory write error rate | Under **0.1%** | Lost memory can break subsequent conversation turns. |

SLOs must fit the workload, model/provider, message count, and actual load conditions. **P95 of `ChatMemory.add` does not equal P95(find) + P95(save)** because percentiles do not add linearly; do not treat the table as an exact mathematical decomposition.

### 16.2. Multi-Signal Alerts, Not Single Indicators

A useful alert can combine:
- `repository.save` P95 rising continuously for 10 minutes;
- `save` error rate exceeding threshold;
- DB connection pool active/idle/wait increasing or unusual lock contention;
- `ChatClient` P95 rising simultaneously while model latency remains stable;
- thread pool/queue lengths increasing.

If model latency increases while read/write remain steady, inspect input/output tokens, provider quotas, network, and tool rounds before optimizing the database. If memory latency increases while ChatClient barely changes, the model provider may still dominate total time, yet memory still requires separate tracking because write errors risk losing state.

### 16.3. Diagnostic Matrix

| Symptom | Data to Observe | Verifiable Conclusion |
| --- | --- | --- |
| First turn fast, second turn slow | `find/save`, snapshot message count, cache miss | Snapshot/window or repository is growing. |
| `save` slow when snapshot has ~20 messages | DB locks, serialization, transaction size | Likely writing many rows/JSON even when adding one message. |
| Model call takes 3–5 seconds while repo is under 30ms | `gen_ai.client.operation`, token usage | Latency is mainly outside DB; investigate model/provider. |
| Model P95 stable, ChatClient P95 rises | Memory, VectorStore, tools, queue | Another Advisor/task is consuming time. |
| Enabling RAG increases input tokens | Vector Store topK, prompt size, token usage | Prompt cost rose, potentially affecting model latency. |
| Sync is fast, stream has slow first token | TTFT, auth/queue, memory before stream | Pre-first-chunk phase is slow, not necessarily model throughput. |
| Streaming loses assistant memory | Terminal `cancel/error` and save timings | Cancelled/errored before finalization; inspect actual persisted state. |
| `SessionMemoryAdvisor` appears multiple times | Model rounds and tool calls | Advisor runs per model round, not once per turn. |
| Async compaction slow while HTTP is fast | Compaction duration, backlog | Background work is slow; risk of stale/delayed view updates. |
| `save` errors rise with load | Pool/DB transactions, timeouts | Storage is overloaded or facing contention. |
| One node fast, another node slow | instance tag, JVM GC, DB routing, cache | Heterogeneous nodes, warm cache, read replica lag. |
| User reports lost history despite fast repo | Conversation ID, version, read consistency, eviction | Likely a consistency bug rather than latency. |

### 16.4. An Incident Analysis Example

Assume measurements taken **on the same request group during stable load**:

```text
Before:
  ChatClient P95            3.2 s
  Model operation P95       2.8 s
  repository.find P95        12 ms
  repository.save P95        25 ms

After:
  ChatClient P95            4.7 s
  Model operation P95       2.9 s
  repository.find P95       140 ms
  repository.save P95       580 ms
  DB pool wait P95          spiked sharply
```

**Primary hypothesis:** the repository/database or connection pool has an issue, especially on the write path. However, **do not subtract P95 4.7 − 2.9 = 1.8s and claim memory accounts for 1.8s**. You need actual slow traces to determine how many memory calls occurred, whether there was overlap, and how much time went to queues/provider/serialization.

Diagnostic actions should proceed in order:
1. Verify sample counts and error/timeout rates.
2. Filter by the same model, backend, endpoint, version, and instance.
3. Pull slow traces containing repo read/save and model spans.
4. Inspect snapshot size, transactions/locks, pool wait, and indexes.
5. Tune the backend or window/summary as appropriate.
6. Re-measure under the same workload; monitor recall accuracy, not just latency.

## 17. Correctness Before Performance: Fast Writes That Lose Data Are Failures

Low latency alone is insufficient to evaluate a memory system. With `MessageWindowChatMemory`, `add` is typically **read–process–saveAll**; two instances sharing a repository can read the same snapshot and overwrite each other. A fast L1 cache can return **stale history** after another app instance updates it.

Therefore, a performance dashboard should include at least these correctness indicators:

| Metric or Check | What It Detects |
| --- | --- |
| `chat.memory.write_error_rate` | User/assistant messages failing to persist. |
| `chat.memory.read_stale` | A node reading an older version than the authoritative source, if the backend supports versioning. |
| `conversation.turns_inflight` | Two turns with the same ID running concurrently when policy requires serialization. |
| `session.append_version_conflict` | `appendEvents(expectedVersion)` failing due to legitimate contention. |
| `session.compaction_conflict` | Compaction rejected/adjusted when the log changed concurrently. |
| `conversation.deleted_write_attempt` | An old worker attempting to write back to a deleted conversation. |
| `cache.hit_rate` alongside `cache.stale_detected` | Cache is fast but serving stale data. |
| `memory.snapshot_size` | Window too large or retrieval documents mistakenly stored. |

The meters in the table above are **application-level proposals**, not built-in Spring AI standard names. Without a reliable version/last-write timestamp from the backend, **do not fabricate an exact stale metric** solely from cache hit occurrences.

### 17.1. Timeouts and Ambiguous Write Outcomes

A `repository.saveAll` may have committed while the driver returned a timeout waiting for acknowledgment, or it may not have committed at all. The Timer only sees an **errored, long-running** operation and cannot determine final database state. You need application-level reconciliation/idempotency and history verification by requestId; never naively retry by appending a duplicate message if the operation is a snapshot replacement.

### 17.2. Security of Memory Telemetry

- **Never put raw `conversationId` or `userId` in metric labels**. Use normalized backend, operation, outcome, and model/instance names.
- **Do not log prompts, assistant responses, RAG documents, or tool parameters** into persistent spans/logs; Spring AI disables content logging options by default due to privacy risks.
- Do not let metrics/traces bypass authorization. User B must not see traces belonging to conversation A.
- If analyzing a specific conversation is necessary, use a hashed/opaque correlation ID inside an access-controlled tracing system, avoiding naive hashes that can be brute-forced when ID spaces are small.
- Trace/log retention must align with conversation retention and data deletion obligations; deleting a conversation does not automatically erase all traces.
- Log only necessary aggregate metadata; never put raw exception messages containing SQL/PII data into tags.
- Consider data residency and observability exporters; OpenTelemetry traces may travel to a third-party external service.

## 18. Hands-On Exercises

### Exercise A — Distinguishing Time Intervals

In one request, `ChatMemory.add` takes 25ms, consisting of `find` 8ms, window processing 2ms, and `save` 15ms. `ChatModel` takes 2,300ms.

**Pass criteria:** explain why you cannot add 25+8+15 to find the total; the 8 and 15 are already inside 25, while `T_client` must account for other stages.

### Exercise B — Writing a Repository Decorator

Create `TimedChatMemoryRepository` wrapping `InMemoryChatMemoryRepository`, execute `find/save/delete/list`, and observe `Timer.count()` for each operation. Add a case where the backend throws `IllegalStateException`.

**Pass criteria:** both success and error samples are recorded, the exception is rethrown, and no message content is logged.

### Exercise C — Testing with a Fake Clock

Use `MockClock` to simulate `find=7ms` and `save=13ms`; run the test in section 9 without using `Thread.sleep`.

**Pass criteria:** `find` count=1, total=7ms; `save` count=1, total=13ms. No real provider needed.

### Exercise D — Measuring the ChatMemory Layer

Use `TimedChatMemory` wrapping `MessageWindowChatMemory` with an inner timed repository. Send three turns using the same conversation ID.

**Pass criteria:** distinguish `ChatMemory.add/get` counts from repository `find/save` counts without assuming they are equal.

### Exercise E — Prometheus P95

Enable `publishPercentileHistogram()` and run enough test requests. Query `histogram_quantile(0.95, sum by (le,operation)(rate(..._bucket[5m])))`.

**Pass criteria:** read seconds properly and understand P95 is a bucket estimate, not an average or maximum.

### Exercise F — Separating Model and Memory

In a fake/integration test, fix the model delay and increase the database save delay. Observe `app.chat.memory.repository.operation` and `gen_ai.client.operation`.

**Pass criteria:** verify the model did not slow down even though end-to-end ChatClient increased; do not blame the LLM for everything.

### Exercise G — Streaming TTFT

Use `StreamingLatencyService` across two cases: a normally completing stream and a stream cancelled before the first chunk. Observe `ttft` and `total{terminal=...}`.

**Pass criteria:** distinguish missing TTFT samples from TTFT=0; measure from subscription, not from `Flux` creation.

### Exercise H — Tool Loop

Configure a `ChatClient` with tool calling performing two model rounds; enable a RAG Advisor and trace the number of model/vector operations.

**Pass criteria:** understand that one ChatClient call can trigger multiple model operations and multiple retrievals rather than assuming count=1.

### Exercise I — Session Memory

Use `SessionAdvisors` and instrument `SessionService.getActiveMessages`, `SessionRepository.appendEvent/appendEvents`, or an equivalent service wrapper. Enable async compaction.

**Pass criteria:** measure session read/write and recognize that compaction can run after the response and consume separate model quota.

### Exercise J — Privacy

Create a table of fields allowed as metric tags, trace attributes, and data that must never be stored. Toggle prompt/completion logging properties in a test environment containing synthetic data.

**Pass criteria:** no per-conversation/user labels, `/actuator/prometheus` is not public, and sensitive raw contents are identified.

### Exercise K — Diagnosing Large Snapshots

Create 5, 20, and 100 messages (only in a controlled test environment), measure `saveAll`, `find`, and message counts; compare JDBC and cache if available.

**Pass criteria:** identify latency trends relative to snapshot size without translating message count into an exact token count.

### Exercise L — Evaluating Correctness Alongside Latency

Simulate two concurrent requests for the same conversation running on two instances and measure `saveAll` on each instance; inspect the resulting data to see whether all messages survived.

**Pass criteria:** recognize that two fast, successful writes can still suffer a **lost update**; serial processing/CAS is required beyond instrumentation.

## 19. Production Deployment Checklist

1. Define **measurement goals**: history load latency, USER/ASSISTANT save latency, total ChatClient, model operations, Vector Store, stream TTFT, and session compaction.
2. Attach **timers at real boundaries**: repository read/write and ChatMemory get/add; do not rely solely on inclusive Advisor spans.
3. Define **metric names, units, and tags with bounded value sets**. Never use conversation/user/request IDs as labels.
4. Capture both **success and error**, as well as cancelled/in-flight operations.
5. Enable Actuator/Prometheus under **access control**; keep prompt/completion logging disabled by default.
6. Use **histograms** if P95 must be aggregated across multiple instances; control bucket ranges, cardinality, and registry overhead.
7. **Never add or subtract P95s** across multiple meters to fabricate a "memory-only P95" or "self-time P95".
8. Track **model call count**, input/output tokens, tool rounds, vector operations, and cache hit/miss to explain fluctuations.
9. For streaming, measure from **subscription**, reporting TTFT, total, and complete/error/cancel; do not treat an unsubscribed `Flux` as an executed request.
10. For Session Memory 2.1, measure `SessionService`/`SessionRepository` and **async compaction** separately, rather than legacy `ChatMemoryRepository`.
11. Automate `MockClock` tests and integration workloads; compare before/after under equivalent load conditions.
12. Monitor **correctness, privacy, retention, and token cost** together—never optimize latency at the expense of losing messages.

## 20. Key Takeaways

1. **`ChatClient` latency is not model latency**, and `Advisor duration` is usually **inclusive**, containing inner Advisors and model calls.
2. To know **memory read/write latency**, measure directly at `ChatMemoryRepository.findByConversationId` and `saveAll`; to also know window processing time, measure `ChatMemory.get/add`.
3. **Avoid double counting:** `ChatMemory.add` already encloses inner repository operations; `VectorStore.query` may enclose embeddings; one ChatClient call may execute multiple model rounds.
4. Spring AI 2.1 provides built-in observability for `ChatClient`, Advisors, models, tools, and Vector Store; **memory repository latency requires custom instrumentation** at specific boundaries.
5. Use **Micrometer Timer/Observation** with bounded tags; compute Prometheus averages from `_sum/_count`, while P95/P99 require histogram `_bucket` series.
6. For streaming, **TTFT** runs from subscribe to first chunk; total stream duration, model latency, and assistant persistence time must be examined **separately**.
7. For **Session Memory 2.1**, measure active-view reads, event appends, version checks, and compaction; event logs/active views differ from `ChatMemoryRepository` snapshots.
8. **A fast memory system that drops writes or leaks another tenant's conversations is unacceptable.** Always pair latency monitoring with consistency, access control, retention, and telemetry safety checks.

### Official References

- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/): `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, `db.vector.client.operation` observations and Prometheus series.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, conversation ID, and deprecation status.
- [Spring AI 2.1 — ChatMemoryRepository Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `find`, `saveAll`, `delete`, `list` methods; `saveAll` snapshot replacement.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): default placement of Memory Advisor, ToolCallingAdvisor, and model/tool rounds.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log and active view.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor`, `SessionMemoryAdvisor`, scheduler, streaming, and async compaction.
- [Spring AI 2.1 — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `SessionServiceDecorator`, version-checked writes, and custom Advisor ordering.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): session/events tables, indexes, append-only log, and active view queries.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, `/actuator/metrics`, `/actuator/prometheus`, percentiles/histograms, metric naming.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, `Timer.Sample`, and duration measurement.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram buckets, P95/P99, and percentile aggregation.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): `ObservationRegistry`, scope, metrics, and tracing.
