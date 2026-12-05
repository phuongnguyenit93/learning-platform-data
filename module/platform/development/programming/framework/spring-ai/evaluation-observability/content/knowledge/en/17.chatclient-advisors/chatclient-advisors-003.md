# Observing Individual Advisors in the Processing Chain

## 1. The problem: ChatClient is slow, but which advisor caused it?

A Spring AI assistant answers questions about a refund policy. The application uses session memory, RAG, tool calling, and output format validation. On the dashboard, the `ChatClient` operation takes 2.8 seconds. Looking only at the aggregate metric, a developer might jump to the conclusion "the model responds slowly", whereas most of the time might actually sit in retrieval, memory, tool calls, or multiple format validation rounds.

To find the root cause, you need to understand the **advisor chain** and how Spring AI measures each advisor. In particular, an advisor observation **includes the execution time of advisors nested inside it**. Therefore, you cannot sum every advisor duration and call that request time, nor take the full duration of a RAG advisor and conclude that retrieval itself took that long.

This lesson belongs to the **ChatClient and Advisors** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests, alongside metrics, traces, cost, and latency to pinpoint quality regressions when changing prompts, models, or pipelines.

**Expected learning outcomes:**

1. Sketch and interpret advisor execution order along the request and response paths.
2. Recognize the `spring.ai.advisor` observation with its name, order, and relationships to ChatClient/model/vector store/tools.
3. Distinguish an advisor's **inclusive duration** from the **self/exclusive time** of the advisor's own logic.
4. Understand how advisors outside vs. inside the `ToolCallingAdvisor` loop affect observation counts.
5. Observe `call()` and `stream()` branches separately, including error and cancel outcomes.
6. Build a purpose-scoped timing advisor, unit-test it, and ensure instrumentation never alters behavior.
7. Correlate traces with datasets and factuality/relevance results to analyze quality–latency–cost regressions.

> This lesson uses Spring AI **2.1.0** documentation as the baseline. Observation names and APIs are taken from the stable release documentation; if your project uses 1.x, 2.0.x, 2.1.x, or another snapshot, verify against the corresponding Javadoc and dependencies.

## 2. What does an advisor actually do in ChatClient?

An advisor is not merely a small callback before a model call. Each advisor can:

- Read or modify the request: append conversation history, RAG documents, guardrails, or extra prompts.
- Invoke the next advisor to continue the chain.
- Read or modify the response on the return path.
- Respond early **without calling the model** (caching or guardrails).
- Call the downstream chain **multiple times**, such as a tool loop or JSON generation retry.

In Spring AI 2.1.0, the core interfaces live in package `org.springframework.ai.chat.client.advisor.api`:

```java
// Core signatures, omitting other declarations.
public interface Advisor extends org.springframework.core.Ordered {
    String getName();
}

public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain
    );
}

public interface StreamAdvisor extends Advisor {
    reactor.core.publisher.Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
    );
}
```

This is a **condensed API contract**, not the verbatim source file. The two forwarding methods:

```java
ChatClientResponse nextCall(ChatClientRequest request);
Flux<ChatClientResponse> nextStream(ChatClientRequest request);
```

belong to the respective chain interfaces. Any advisor that wants downstream steps to execute must call the appropriate method, unless it intentionally short-circuits the chain.

### 2.1. Visualizing the chain as nested layers

```mermaid
flowchart TB
    C["ChatClient"] --> MEM["SessionTurn / Memory advisor"]
    MEM --> TOOL["ToolCallingAdvisor"]
    TOOL --> RAG["QuestionAnswer / RetrievalAugmentationAdvisor"]
    RAG --> SAFE["Guardrail / Logger"]
    SAFE --> MODEL["ChatModelCallAdvisor or ChatModelStreamAdvisor"]
    MODEL --> LLM["ChatModel"]
    RAG -. "Retrieve docs" .-> VS["VectorStore"]
    TOOL -. "Execute" .-> FN["ToolCallback"]
```

This diagram is an **example of logical relationships**; the actual order is determined by each advisor's `getOrder()`, registered advisors, and the running version. In Spring AI 2.1.0, `ChatClient` automatically appends the model-calling advisor at the end and typically auto-registers `ToolCallingAdvisor` if not already present, unless disabled.

Observation traces reveal which components actually ran; they do not prove that RAG documents were accurate or tool arguments were valid. Quality assertions require separate content testing.

## 3. How getOrder() determines which observation wraps outside

Each advisor provides a `getOrder()`. **Lower numbers execute earlier on the request path and later on the response path**.

Suppose three advisors have these orders:

| Advisor | `getOrder()` | Request order | Response order |
|---|---:|---:|---:|
| A — Session | -100 | 1 | 3 |
| B — Retrieval | 0 | 2 | 2 |
| C — Logging | 100 | 3 | 1 |

Equivalent lifecycle:

```text
Request
  A.before
    B.before
      C.before
        ChatModel
      C.after
    B.after
  A.after
Response
```

Because A wraps the execution of B, C, and the model, A's `spring.ai.advisor` span can be nearly as long as the entire ChatClient span. That **does not mean** A's own processing logic consumed that much time.

If two advisors share the same order, **there is no guaranteed ordering between them**; do not rely on an accidental order observed in a single run as a business contract.

### 3.1. Distinguishing negative orders and Ordered constants

Spring defines:

```java
Ordered.HIGHEST_PRECEDENCE == Integer.MIN_VALUE
Ordered.LOWEST_PRECEDENCE  == Integer.MAX_VALUE
```

Values closer to `HIGHEST_PRECEDENCE` grant higher precedence; values closer to `LOWEST_PRECEDENCE` grant lower precedence.

**Do not confuse "high order" in casual speech with a large numeric value.** In Spring, a *lower* numeric value runs *earlier* on the request path.

### 3.2. Representative default orders in Spring AI 2.1.0

According to the 2.1 advisor documentation:

| Advisor group | Typical order | Significance for call loops |
|---|---|---|
| `SessionTurnAdvisor` or earlier memory/cache advisors | `HIGHEST_PRECEDENCE + 200` | Outside the tool loop |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Orchestrates the tool calling loop |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Inside the tool loop |
| `QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor` | `0` | Inside the tool loop under default config |
| `SimpleLoggerAdvisor` and `SafeGuardAdvisor` | `0` | Can run on each loop round |
| `StructuredOutputValidationAdvisor` | `LOWEST_PRECEDENCE - 2000` | Close to model; may retry to fix output |
| `ChatModelCallAdvisor` / `ChatModelStreamAdvisor` | `LOWEST_PRECEDENCE` | End of chain; dispatches request to model |

**These are defaults for the documented version, not invariants.** Builders or custom configurations can change orders. Several advisors share order 0, so never assert relative ordering between them from this table alone.

## 4. Built-in observation spring.ai.advisor

Spring AI 2.1.0 records an observation named:

```text
spring.ai.advisor
```

whenever an advisor executes. According to the documentation, this observation measures advisor duration **including inner advisors**, while also propagating trace context along the processing path.

### 4.1. Low-cardinality keys

| Key | Meaning |
|---|---|
| `gen_ai.operation.name` | Value `framework` |
| `gen_ai.system` | Value `spring_ai` |
| `spring.ai.advisor.name` | Advisor name, taken from `getName()` |
| `spring.ai.kind` | Value `advisor` |

Low-cardinality tags are used for both **metrics and traces**. For aggregating by advisor, `spring.ai.advisor.name` is a key dimension—for example, comparing durations of RAG vs. session memory advisors.

### 4.2. High-cardinality key

| Key | Meaning |
|---|---|
| `spring.ai.advisor.order` | Position of the advisor in the chain, typically in traces |

The documentation classifies `spring.ai.advisor.order` as high-cardinality at the trace level; do not attach request IDs, retrieved document names, or user questions to metric labels "for easier debugging".

An advisor span carries its name and order, yet still needs its **parent/child relationship** in the trace to show what it wraps.

### 4.3. Related observations

| Observation | Component | Question answered |
|---|---|---|
| `spring.ai.chat.client` | Whole ChatClient operation | How long did `call()` or `stream()` take? |
| `spring.ai.advisor` | Single advisor | What was the **downstream-inclusive** duration? |
| `gen_ai.client.operation` | ChatModel | How long did each model/provider turn take? |
| `db.vector.client.operation` | VectorStore | How long did document retrieval take? |
| `spring.ai.tool` | Tool calling | How did tool execution succeed, slow down, or fail? |
| `gen_ai.client.token.usage` | Model usage | Input/output token counts when provided by provider? |

One `ChatClient` invocation can generate 0, 1, or multiple model operations. This distinction is especially important with caching, guardrails, tool loops, or validation retries.

## 5. Inclusive time vs. exclusive/self time

**Inclusive duration** is the wall-clock time from when an advisor starts until it finishes, including the work of advisors and models invoked inside it.

**Exclusive/self time** is the time the advisor itself spends on its own logic, *excluding time spent in measured child steps*. This is a trace-analysis concept, **not a default self-time meter that Spring AI guarantees to emit for every advisor**.

Example trace structure:

```text
ChatClient                          1800 ms
└─ SessionTurnAdvisor               1770 ms
   └─ ToolCallingAdvisor            1740 ms
      └─ RetrievalAugmentationAdvisor 1600 ms
         ├─ VectorStore query        220 ms
         └─ ChatModel operation     1150 ms
```

**Do not sum**:

```text
1770 + 1740 + 1600 + 220 + 1150 = 6480 ms   // Wrong
```

to claim the request took 6.48 seconds. Nested spans share most of the elapsed interval.

To see whether retrieval itself is slow, inspect `VectorStore query` directly or specific sub-steps inside `RetrievalAugmentationAdvisor`. Having only an advisor duration of 1600 ms and model duration of 1150 ms means the 450 ms gap **still contains** retrieval, prompt editing, reranking, document transformation, and uninstrumented intervals.

### 5.1. Exclusive time in traces is not always simple subtraction

If an advisor has a single child span completely nested inside it with no parallel branches, you can approximate:

\[
T_{\text{self}} \approx T_{\text{advisor}}-T_{\text{child}}
\]

However, when multiple child spans overlap or run in parallel, **never sum child durations** and subtract. Compute the union of child intervals along the timeline or use your trace backend's exclusive-time feature.

If an internal step is uninstrumented, the "self" time computed from a trace will include that step. Thus, high self-time is an **investigation lead**, not proof that the advisor's Java code is CPU-bound.

## 6. Advisor traces behave like a call stack

With order A→B→C→Model:

```mermaid
sequenceDiagram
    participant User
    participant A as Advisor A
    participant B as Advisor B
    participant C as Advisor C
    participant M as ChatModel

    User->>A: ChatClient request
    A->>B: nextCall()
    B->>C: nextCall()
    C->>M: invoke model
    M-->>C: ChatResponse
    C-->>B: response
    B-->>A: response
    A-->>User: final response
```

When opening a trace, check:

1. Which advisor is the parent span, and which is the child span?
2. Do the start/end timestamps nest cleanly?
3. Are VectorStore, tool, and model spans located inside the advisor?
4. Does the same advisor name appear multiple times?
5. Did a short-circuit occur so no model span exists?
6. Are there signs of error/cancel or lost trace context due to reactive/SDK threading?

**A long advisor span alone is not proof that the advisor itself is slow.** Traces are meant to analyze execution flow, not to naively rank durations.

## 7. Observing tool loops: advisor position determines occurrence count

In Spring AI 2.1.0, `ToolCallingAdvisor` is a **recursive** advisor. When the model requests a tool, it can re-invoke the remainder of the chain after executing the tool.

Suppose a single question "Where is order A123 in delivery?" requires two model rounds:

```text
ChatClient (1 user request)
  SessionTurnAdvisor (1 turn)
    ToolCallingAdvisor (1 orchestration loop)
      Round 1:
        RetrievalAugmentationAdvisor
        ChatModel → requests lookupOrder(A123)
        Tool lookupOrder
      Round 2:
        RetrievalAugmentationAdvisor
        ChatModel → final answer
```

Depending on position and code path, a trace may show **two RAG advisor observations** alongside **one session-turn advisor observation**. This can be completely expected behavior, not a duplication bug.

### 7.1. Placement rules by getOrder

- Advisors with an order **lower** than `ToolCallingAdvisor.DEFAULT_ORDER` typically sit **before the tool loop**, running once per ChatClient call.
- Advisors with an order **higher** than that default order sit **inside the tool loop**, potentially running on every model round.
- Other recursive advisors such as validation-retry can also repeat downstream advisors.
- Two nested recursive loops can multiply downstream execution counts.

Therefore, **advisor span counts differ from HTTP request counts** and from the number of user messages sent.

### 7.2. Key design questions

| Purpose | Typically suitable placement |
|---|---|
| Count one user invocation | Before recursive advisors |
| Observe each model turn inside the tool loop | After ToolCallingAdvisor |
| Record a single session turn | Outside the tool loop |
| Update memory with tool results per round | Inside the tool loop per memory design |
| Retry model only when JSON is invalid | Place validation advisor close to model |
| Measure total time of the entire tool loop | Timer outside the loop |
| Measure individual model rounds | Observation inside the loop/tool or at ChatModel |

Never alter the order of memory/tool advisors solely to make a "cleaner trace"; changing position also **alters conversation behavior**. Whenever adjusting order, run corresponding quality and tool-flow tests.

## 8. Short-circuiting: why is there an advisor span without a model span?

An advisor can return a response without calling `nextCall()` or `nextStream()`:

- A semantic cache finds a previous answer.
- A guardrail blocks the request or returns a refusal.
- A custom advisor applies a business condition and returns early.
- An error is handled or transformed before reaching the model, depending on design.

Example:

```text
ChatClient
└─ SemanticCacheAdvisor
   └─ cached response returned
// No ChatModel operation in this branch.
```

This is **not necessarily missing instrumentation**. Check whether a valid short-circuit occurred.

The converse is equally important: seeing a ChatModel span does not prove RAG ran; a RAG advisor might have been skipped, unregistered, or inapplicable to the current call mode. Verify the active advisor chain and context data.

## 9. How observing call() differs from observing stream()

Spring AI uses `CallAdvisor` for `call()` and `StreamAdvisor` for `stream()`. A class implementing only `CallAdvisor` **does not automatically** provide equivalent logic in streaming mode.

| Aspect | call() | stream() |
|---|---|---|
| Advisor interface | `CallAdvisor` | `StreamAdvisor` |
| Return type from chain | Single `ChatClientResponse` | `Flux<ChatClientResponse>` |
| Proper measurement start | When terminal method like `content()` is called | Upon publisher subscription |
| Normal completion | Full response returned | `onComplete` |
| Error | Exception thrown | `onError` |
| Mid-stream cancellation | Typically client disconnect/HTTP layer | `cancel` from subscriber |
| Response content | Complete text | Sequence of chunks, potentially truncated |

If you only instrument code that runs while constructing the `Flux` without waiting for a subscriber, the measurement may reflect only **publisher assembly time**, not streaming execution time.

### 9.1. How BaseAdvisor helps

`BaseAdvisor` in Spring AI 2.1.x lets you implement before/after logic without manually writing separate call/stream chains:

```java
public interface BaseAdvisor extends CallAdvisor, StreamAdvisor {
    ChatClientRequest before(
        ChatClientRequest request,
        AdvisorChain chain
    );

    ChatClientResponse after(
        ChatClientResponse response,
        AdvisorChain chain
    );
}
```

This is an **abbreviated API shape**. The actual `BaseAdvisor` provides default methods managing the next chain.

In streaming, `after(...)` processing is tied to the **final chunk carrying a finish reason**, not necessarily invoked for every chunk. If a stream is cancelled, do not rely on `after(...)` to guarantee capturing the `CANCEL` status. To measure complete/error/cancel, use appropriate reactive lifecycle hooks.

## 10. Configuring Spring Boot for observations

Merely adding an advisor to `ChatClient` **does not guarantee metrics/traces appear in your backend**. Spring AI needs an `ObservationRegistry` wired with appropriate observation handlers and exporters.

Common components:

- Spring Boot Actuator providing metrics/health infrastructure.
- Micrometer `MeterRegistry` storing or exporting metrics to Prometheus or another backend.
- Micrometer Tracing bridge + trace exporter/collector for distributed traces.
- Provider/model starters and the project's advisor/vector store dependencies.

Conceptual Maven dependency snippet:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

This is not a complete POM. You still need dependency management matching your Spring Boot/Spring AI version, a provider starter, and a tracing bridge if spans are required. These two dependencies **do not automatically export traces to a collector**.

### 10.1. A minimal application.yml

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  tracing:
    sampling:
      probability: 0.10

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
```

The `spring.ai.chat.client.observations.*` and `spring.ai.chat.observations.*` properties control content logging, **not a master switch guaranteeing tracing works**. Sampling `0.10` here is an example; test environments can choose another rate while balancing load, cost, and diagnostic needs.

Do not expose metrics/trace endpoints containing operational details publicly to the Internet. Enforce authentication, administrative network isolation, and proper retention.

### 10.2. Using the auto-configured builder

In a Spring Boot application, prefer injecting the framework-configured `ChatClient.Builder`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ChatClientConfig {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Calling `ChatClient.builder(chatModel)` manually from scratch can bypass the `ObservationRegistry` and `ChatClientBuilderCustomizer` beans applied by Boot. When multiple models need separate clients, configure the builder, registry, and customizers explicitly for your version rather than assuming automatic instrumentation.

## 11. Registering advisors and observing a RAG trace

The following example registers a RAG advisor and a supplemental timing advisor while preserving the auto-configured `ChatClient.Builder`:

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration(proxyBeanMethods = false)
public class RagChatClientConfig {

    @Bean
    ChatClient ragChatClient(
            ChatClient.Builder builder,
            VectorStore vectorStore,
            MeterRegistry meters) {

        return builder
            .defaultAdvisors(
                new AdvisorBoundaryTimer(
                    meters, Ordered.HIGHEST_PRECEDENCE + 100
                ),
                QuestionAnswerAdvisor.builder(vectorStore).build()
            )
            .build();
    }
}
```

Because `AdvisorBoundaryTimer` has a very low order (high precedence), it sits **outside** the default `ToolCallingAdvisor` in Spring AI 2.1.0 and is expected to run once per ChatClient invocation unless chain configuration is altered.

Inspect the trace to verify:

- Are there `spring.ai.advisor` observations named `AdvisorBoundaryTimer` and `QuestionAnswerAdvisor`?
- Does the RAG advisor sit inside the tool loop and execute multiple times?
- Is there a corresponding vector store span for document retrieval?
- Is the model span the final downstream call?
- Do spans terminate with error on failures, and are cancelled streams recorded?

**Do not confuse the custom timer example below with built-in observation.** If you only need inclusive advisor duration by name, Spring AI already provides `spring.ai.advisor`. A custom timer is only useful when you want a distinct, well-defined KPI such as stream outcomes or a specific boundary.

## 12. Custom advisor measuring downstream time for call and stream

Let us build an advisor that **does not alter request/response content**, only measuring processing time **from its position down the remaining chain** using Micrometer. Its purpose is to demonstrate measurement placement, not to replace the built-in `spring.ai.advisor`.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class AdvisorBoundaryTimer
        implements CallAdvisor, StreamAdvisor {

    private final MeterRegistry meters;
    private final int order;

    public AdvisorBoundaryTimer(MeterRegistry meters, int order) {
        this.meters = java.util.Objects.requireNonNull(meters);
        this.order = order;
    }

    @Override
    public String getName() {
        return "AdvisorBoundaryTimer";
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        String outcome = "complete";

        try {
            return chain.nextCall(request);
        }
        catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        }
        finally {
            record("call", outcome, started);
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            long started = System.nanoTime();

            return chain.nextStream(request)
                .doFinally(signal -> {
                    String outcome = switch (signal) {
                        case ON_COMPLETE -> "complete";
                        case ON_ERROR -> "error";
                        case CANCEL -> "cancel";
                        default -> "other";
                    };

                    record("stream", outcome, started);
                });
        });
    }

    private void record(String mode, String outcome, long started) {
        Timer.builder("app.ai.advisor.downstream")
            .description("Inclusive downstream time at an advisor boundary")
            .tag("advisor", getName())
            .tag("mode", mode)
            .tag("outcome", outcome)
            .register(meters)
            .record(
                System.nanoTime() - started,
                TimeUnit.NANOSECONDS
            );
    }
}
```

**Key properties:**

1. `CallAdvisorChain.nextCall(request)` forwards to the inner chain. The timer measures **the entire downstream**, not just this advisor's CPU work.
2. For `call()`, `finally` records the timer whether returning a normal response or throwing a `RuntimeException`.
3. For `stream()`, `Flux.defer()` creates an independent clock per subscription; it does not time mere `Flux` construction.
4. `doFinally(...)` distinguishes complete/error/cancel. A cancelled stream is never counted as complete.
5. `advisor`, `mode`, and `outcome` all belong to finite value sets in this example, making them safe as metric labels.
6. The class never logs prompts, chunks, or responses, preventing content leaks.
7. The code stores no per-request state in fields of the singleton advisor.
8. If a publisher is unexpectedly subscribed to multiple times, the chain may not be designed for repeated runs; control subscriptions at the web layer.
9. A single Spring AI call may involve **multiple rounds** after `ToolCallingAdvisor`. How many times the timer fires depends on the advisor's order.
10. The metric `app.ai.advisor.downstream` is **application-defined**, not a default Spring AI metric name.

*Java note:* Examples require matching versions of Spring AI, Reactor, and Micrometer dependencies. Avoid duplicating timers in production without a clear KPI goal.

### 12.1. Measuring before/after logic instead of downstream

If the goal is **self-processing time** inside `before(...)` or `after(...)`, place the timer directly around that specific block:

```java
long started = System.nanoTime();
try {
    return enrichRequestWithMetadata(request);
}
finally {
    recordBeforeTime(System.nanoTime() - started);
}
```

This is **pseudocode inside a custom advisor method**, not a standalone function with full imports. It differs from a timer wrapping `nextCall(...)`, because the latter includes the entire downstream chain and model.

Never treat `spring.ai.advisor` inclusive duration as a retrieval-only or memory-only measurement without isolating child work.

## 13. Using BaseAdvisor with per-turn context

Another example uses `BaseAdvisor`: instead of storing `started` in a singleton bean field (which would be overwritten across concurrent requests), store data **in the current turn's context**:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.core.Ordered;

public final class ContextTimingAdvisor implements BaseAdvisor {

    private static final String START =
        ContextTimingAdvisor.class.getName() + ".startNanos";

    private final MeterRegistry registry;

    public ContextTimingAdvisor(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain) {

        return request.mutate()
            .context(START, System.nanoTime())
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain) {

        Object value = response.context().get(START);

        if (value instanceof Long started) {
            registry.timer("app.ai.advisor.context.timing")
                .record(
                    System.nanoTime() - started,
                    TimeUnit.NANOSECONDS
                );
        }

        return response;
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }
}
```

In API branches where `BaseAdvisor` supplies a default `getName()`, the default advisor name is the simple class name; override `getName()` whenever a fixed custom name is needed.

**Important for streaming:** according to Spring AI 2.1 documentation, `BaseAdvisor.after(...)` runs on the final response containing a finish reason and is not guaranteed to fire for every chunk; if a stream is cancelled or errors before the final chunk, metrics inside `after(...)` may **never be recorded**. If you must count cancel/error outcomes, use the `StreamAdvisor`/`doFinally` pattern shown earlier.

**Important for tool loops:** context carries state within a single round; a recursive advisor may build a fresh request for the next round. Do not assume a context key set in one round will automatically persist into the next round. Data that must survive across multiple user turns belongs in an appropriate session/store, not in an advisor field.

## 14. Testing a timing advisor without a real model

You can verify that the advisor forwards `nextCall(...)` exactly once and records a timer without needing a `ChatModel` or API key. Example using JUnit 5, Mockito, and `SimpleMeterRegistry`:

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AdvisorBoundaryTimerTest {

    @Test
    void recordsOneCompletedCallWithoutChangingResponse() {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            var request = mock(ChatClientRequest.class);
            var response = mock(ChatClientResponse.class);
            var chain = mock(CallAdvisorChain.class);

            when(chain.nextCall(request)).thenReturn(response);

            var advisor = new AdvisorBoundaryTimer(meters, -100);
            var actual = advisor.adviseCall(request, chain);

            assertSame(response, actual);
            verify(chain).nextCall(request);

            Timer timer = meters.find("app.ai.advisor.downstream")
                .tag("advisor", "AdvisorBoundaryTimer")
                .tag("mode", "call")
                .tag("outcome", "complete")
                .timer();

            assertNotNull(timer);
            assertEquals(1L, timer.count());
        }
    }
}
```

This is a unit test for the **custom advisor**. It proves the timer code ran and the response remained unaltered; it does not prove that the Spring AI framework emits `spring.ai.advisor` observations at runtime.

### 14.1. Additional tests needed in a real application

- When `nextCall(...)` throws an exception: the error outcome is recorded and the exception still propagates.
- For `nextStream(...)`: completed stream → complete; errored stream → error; cancelled subscriber → cancel.
- Advisors registered via `defaultAdvisors(...)` appear in real traces when ChatClient runs.
- When a tool loop repeats two rounds, verify execution counts of advisors before vs. after `ToolCallingAdvisor` according to their order.
- When a cache short-circuits, confirm no model span is emitted while a valid response is still returned.
- When an advisor modifies the prompt, verify the content is accurate and no context leaks occur across concurrent requests.

For streaming, use Reactor `StepVerifier` and `reactor-test` to deterministically trigger cancel and error signals. Assert timers only after the terminal signal; `doFinally` executes after completion callbacks, so avoid race conditions in asynchronous test assertions.

## 15. RAG: connecting advisor duration with retrieval evidence

For instance, `RetrievalAugmentationAdvisor` or `QuestionAnswerAdvisor` produces grounded answers. To diagnose a slow or off-topic case, separate:

| Data | Source | Used to conclude |
|---|---|---|
| Advisor inclusive duration | `spring.ai.advisor` | How long execution through the RAG advisor took including downstream |
| Vector search duration | `db.vector.client.operation` | How long the vector store query took |
| Retriever candidates / rank | Application-stored pipeline/retrieval trace | Whether the necessary documents were retrieved |
| Final generation context | Prompt/context snapshot | What data the model actually saw |
| Model duration and tokens | `gen_ai.client.operation` / usage | Model latency and cost |
| Factuality verdict | Evaluator on output + context | Whether the answer is supported by context |

Suppose after changing the RAG advisor from version A to B:

```text
A:
  RAG advisor duration  1.5 s
  VectorStore duration  0.5 s
  ChatModel duration    0.9 s
  Factuality pass rate  92%

B:
  RAG advisor duration  1.1 s
  VectorStore duration  0.2 s
  ChatModel duration    0.8 s
  Factuality pass rate  79%
```

These are **illustrative figures**, not benchmarks. B may be faster because retrieval fetched fewer documents, applied different filters, or truncated context; the drop in factuality requires inspecting **document IDs, versions, and snapshot contents**, not just timers. A fast advisor does not imply accurate retrieval.

### 15.1. Case-by-case regression analysis

A practical workflow:

1. Maintain the same dataset with `caseId` and expected behavior.
2. Record prompt version, model version, retriever/index version, advisor config, and judge/rubric version.
3. Run the pipeline, linking `runId`/trace ID with the question, context, and output.
4. Score relevance, factuality, or retrieval metrics against their respective criteria.
5. Compare cases that flipped from pass to fail and inspect each run's trace.
6. Pinpoint whether the defect originated in retrieval, prompt assembly, model, tool, or evaluator.
7. Draw conclusions about root cause only after cross-checking both content and timing.

`EvaluationRequest` does not carry `traceId`, `runId`, or metrics on its own; retain them at the orchestration/reporting layer.

## 16. Tool calling: advisor span count and cost per round

A single request can invoke the model, a tool, and the model again multiple times. If a RAG advisor sits **after** `ToolCallingAdvisor`, it can execute before every model round. That entails:

- Multiple vector queries for a single user question.
- Repeated prompt/context assembly.
- Multiple `ChatModel` operations and increased token usage.
- Repeated advisor spans with the same name belonging to different rounds.
- Higher latency and cost despite only **one** HTTP request and one final answer.

To observe this thoroughly, capture at least:

```json
{
  "runId": "eval-tool-001",
  "userTurn": 1,
  "advisor": "RetrievalAugmentationAdvisor",
  "round": 2,
  "modelCallIndex": 2,
  "toolCallCount": 1,
  "retrievalDocumentIds": ["policy-v3-section-2"],
  "outcome": "complete"
}
```

This is an **illustrative application-designed schema**, not default output of `spring.ai.advisor`. `round` and document IDs must come from actual tool/retrieval logic and be stored in access-controlled datasets/traces. Do not equate repeated span counts with tool call counts, because other recursive advisors can also cause repetition.

### 16.1. Use spans to spot tool failures, not to conclude tool correctness

`spring.ai.tool` tracks execution duration and errors of tool calls. It **does not tell you** whether the tool name, arguments, or business outcome matched user expectations.

Evaluating tool correctness requires comparing actual tool calls, expected calls, and tool results:

```text
Expected: lookupOrder(orderId="A123")
Actual:   lookupOrder(orderId="A132")
```

An accidentally plausible final answer can still mask argument errors. A dedicated tool-use evaluator must score that discrepancy; advisor timing only helps locate **cost/latency** and failure points.

## 17. Building dashboards by advisor name

To compare advisors across runs, assign stable names via `getName()` and group by tag `spring.ai.advisor.name`. A dashboard should include:

| Chart / signal | Meaning | Interpretation caveat |
|---|---|---|
| Observation count by advisor | How many times the advisor executed | Tool loops can multiply execution counts |
| Mean duration by advisor | Average inclusive time | Not equal to self-time |
| P95/P99 duration by advisor | Tail latency of path through advisor | Requires histograms and sufficient samples |
| Error rate by advisor | Errors observed at the boundary | Errors may originate in downstream advisors |
| Model calls per ChatClient call | Detects tool/retry loops | Both counts must be correlated per run |
| Vector queries per question | Retrieval cost | Multiple queries are not automatically wrong |
| Cache hit rate | Short-circuits avoiding model calls | Requires custom metric if not built-in |
| Quality pass rate by advisor config | Impact on answers | Do not infer causality from correlation alone |

A common question: "The RAG advisor P95 is higher than the ChatModel P95, so how much extra latency did RAG add?". **Never subtract two P95s** to derive retrieval/overhead P95: percentiles are nonlinear operators and may come from completely different cases.

To measure non-model time, compute a **per-run/per-trace breakdown** respecting start-end intervals, and then compute percentiles over that new distribution.

### 17.1. PromQL examples after verifying series names

With Prometheus, the meter `spring.ai.advisor` may export as series such as:

```text
spring_ai_advisor_seconds_sum
spring_ai_advisor_seconds_count
```

On actual series with normalized advisor tags, compute mean inclusive duration:

```promql
sum by (spring_ai_advisor_name) (
  rate(spring_ai_advisor_seconds_sum[5m])
)
/
sum by (spring_ai_advisor_name) (
  rate(spring_ai_advisor_seconds_count[5m])
)
```

This is an **illustrative query**. Confirm exact series and label names via `/actuator/prometheus` or your backend; naming depends on the Micrometer registry and version. Handle division-by-zero when the denominator is empty.

P95 per advisor can only be computed from histograms if buckets are enabled:

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_ai_advisor_name) (
    rate(spring_ai_advisor_seconds_bucket[5m])
  )
)
```

Do not assume buckets exist unless histograms are enabled for that meter. Histograms multiply time series counts; enable them only for necessary metrics.

### 17.2. Advisor call count differs from user turn count

If `spring.ai.advisor` observation counts rise after enabling tool calling, cross-check:

- Actual `ChatClient` call count.
- Number of model rounds per call.
- Advisor position by order.
- Number of retry/validation loops.
- Cache hit rate.

Never use total advisor count to estimate the number of users or questions served.

## 18. Security, cardinality, and instrumentation overhead

Observing advisors does not require logging full prompts. Data from RAG and tools can contain PII, user secrets, and internal policies.

**Principles:**

- Keep `spring.ai.chat.client.observations.log-prompt=false` and `log-completion=false` unless explicitly intended and properly controlled.
- Never place full questions, responses, retrieved documents, or tool arguments in metric tags.
- Use finite criterion/advisor/outcome codes for dashboards.
- Store `caseId`, trace IDs, and document IDs in access-controlled reports or traces when investigation is needed.
- Enable content logging only in environments with redaction, retention policies, and auditing.
- Do not log every streaming chunk; high volume can leak sensitive data.
- Ensure any custom logging/metrics advisor never inadvertently mutates prompts/responses or swallows exceptions.

### 18.1. Avoid duplicating observations

Spring AI already instruments `spring.ai.advisor`. If a custom advisor merely starts a timer right before `nextCall(...)` and stops it right after, the measurement essentially duplicates the built-in inclusive observation. That adds telemetry cost with no new insight.

Add a custom meter only for a **distinct, meaningful boundary or business label**, such as:

- Self-processing duration prior to forwarding.
- Cache hit/miss status.
- Number of documents actually injected into the prompt.
- Number of validation attempts.
- Stream outcomes complete/error/cancel at a specific boundary.

Evaluate instrumentation overhead under high load using controlled sampling and selective histograms.

## 19. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Summing all advisor durations | Double-counts nested spans | Inspect waterfall and critical path |
| Treating RAG advisor duration as retrieval time | Includes model and downstream advisors | Check vector store span or dedicated retrieval timer |
| Treating advisor span count as user request count | Tool loops, retries, and validation repeat advisors | Attach run IDs and separate rounds |
| Changing advisor order just for a cleaner dashboard | Can alter memory/tool behavior | Re-test the entire pipeline |
| Giving two advisors the same order and assuming fixed order | Execution depends on implementation | Assign distinct orders if ordering is mandatory |
| Instrumenting only `adviseCall()` | Misses streaming | Implement `StreamAdvisor`/`BaseAdvisor` for your version |
| Timing a stream from Flux creation | Does not reflect subscription time | Use `Flux.defer` or appropriate lifecycle hooks |
| Treating cancelled chunks as completion | Corrupts SLAs and content evaluation | Separate complete/error/cancel |
| Storing per-request timestamps in singleton fields | Race conditions across concurrent requests | Use local variables or request context |
| Relying on `BaseAdvisor.after()` to count cancellations | `after` may not run on interrupted streams | Use `doFinally` on streams |
| Seeing no model span and blaming instrumentation | Cache/guardrail may have short-circuited | Cross-check execution flow |
| Reading `main` branch source for an older release | Mismatched APIs and default orders | Check docs/source for your exact version |
| Putting question/document IDs in metric labels | High cardinality and data exposure | Use finite tags; put details in traces/reports |
| Failing to separate judge and generation spans | Misattributes cost and latency | Measure generation pipeline and evaluator separately |
| Assuming a fast advisor means accurate answers | Metrics do not measure factuality | Score against sources and datasets |

## 20. Self-check exercises

### Exercise 1 — Why do all three advisors have long timers?

A trace shows: Session advisor 1,600 ms, RAG advisor 1,400 ms, ChatModel 1,000 ms, all within a single 1,700 ms request.

**Answer:** The spans are nested, so advisor durations include downstream work. Do not sum them to 4,000 ms. Check the vector store span to isolate retrieval time.

### Exercise 2 — One ChatClient call, three RAG advisor spans

An app uses tool calling. The RAG advisor sits after `ToolCallingAdvisor` and appears three times in a trace, while there was only one HTTP request.

**Answer:** Tool rounds can re-invoke the downstream chain. Check the model rounds, advisor order, and tool spans before concluding there is a duplication bug.

### Exercise 3 — Advisor A needs to record once per user turn

Advisor A counts user turns. Should it be placed before or after `ToolCallingAdvisor`?

**Answer:** Usually **before** recursive advisors so it runs once per `ChatClient` invocation. Assign a lower order than `ToolCallingAdvisor` and verify behavior against your actual dependencies.

### Exercise 4 — Why is there no model observation?

A trace shows `SemanticCacheAdvisor` returning data and no `ChatModel` span.

**Answer:** The cache likely short-circuited and skipped calling the model. This is not necessarily an observability defect.

### Exercise 5 — BaseAdvisor misses cancellations

A custom `BaseAdvisor` records duration inside `after()`. When users cancel streams mid-way, no record appears.

**Answer:** In stream mode, `after()` typically fires on the terminal response with a finish reason; cancelling before the final response can skip `after()`. Use `StreamAdvisor` + `doFinally` to capture complete/error/cancel.

### Exercise 6 — Quality drops even though the advisor is faster

After changing RAG configuration, RAG advisor duration drops 20%, yet factuality pass rate also drops.

**Answer:** You cannot call this an improvement. Compare document IDs, final context, index version, and outputs. Retrieval may have fetched fewer required sources or altered filtering/reranking.

### Exercise 7 — Can P95s be subtracted?

Advisor P95 is 2.8 seconds and model P95 is 1.9 seconds. Can you conclude advisor self-time P95 is 0.9 seconds?

**Answer:** No. The two percentiles do not necessarily come from the same runs, and subtracting percentiles is generally invalid. Analyze per-run timing first and compute a new distribution.

### Exercise 8 — Choosing the right tool data

Tool `lookupOrder("A132")` was called by mistake when the user asked about A123. `ToolCallingAdvisor` timer looks normal. Does that mean the tool flow is correct?

**Answer:** No. The timer only confirms execution duration. Verify actual vs. expected tool arguments, tool results, and business rules with dedicated tests.

## 21. Implementation checklist

- [ ] Verified exact Spring AI/Boot/Micrometer/provider versions in use.
- [ ] Used the auto-configured `ChatClient.Builder` or configured `ObservationRegistry` completely.
- [ ] Configured a `MeterRegistry`/tracing bridge/exporter matching requirements.
- [ ] Checked `spring.ai.advisor.name` and `spring.ai.advisor.order` in traces.
- [ ] Understood advisor order and placement before/after `ToolCallingAdvisor` and other recursive advisors.
- [ ] Avoided summing nested durations or improperly subtracting P95s.
- [ ] Distinguished ChatClient, advisor, VectorStore, ChatModel, and Tool spans.
- [ ] Distinguished cache/guardrail short-circuits from missing model span bugs.
- [ ] Added tests covering both `call()` and `stream()`, including complete/error/cancel.
- [ ] Avoided storing per-request state in singleton advisor fields.
- [ ] Used custom timers only for distinct meaningful intervals without duplicating built-in metrics.
- [ ] Excluded prompts, completions, document IDs, and run IDs from custom metric labels.
- [ ] Linked trace/run IDs with datasets and prompt/model/index/judge versions.
- [ ] Evaluated relevance/factuality/tool correctness separately from operational metrics.
- [ ] Tested new versions before relying on legacy orders or stream semantics.

## 22. Summary and references

**Observing individual advisors** is more than reading a duration column by name. `spring.ai.advisor` measures **inclusive duration** across the advisor chain, requiring attention to `getOrder()`, nested spans, and multi-round execution inside recursive advisors. With RAG, memory, caching, or tool calling, a single HTTP request can trigger varying numbers of advisor and model invocations; only properly correlated per-run traces show what actually happened.

When timing streams, start clocks at subscription and record outcomes across complete/error/cancel; never assume a trailing callback always runs if a subscriber cancels early. Combine observation telemetry with datasets, RAG sources, and relevance/fact-checking evaluations to confirm whether a performance optimization harms answer quality.

**Official references:**

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): `spring.ai.advisor`, low/high-cardinality keys, `ChatClient`, `ChatModel`, VectorStore, and tool observations.
2. [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): order, chain lifecycle, `CallAdvisor`/`StreamAdvisor`, memory/RAG/tool advisors.
3. [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): custom `BaseAdvisor`, context, streaming lifecycle. Snapshot URL should be verified if targeting a stable release.
4. [Spring AI — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): tool loops and downstream re-execution.
5. [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): registering advisors, `defaultAdvisors(...)`, invoking ChatClient.
6. [Spring AI 2.1 — BaseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): before/after signatures and default implementations.
7. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer config, timers/histograms, and exporters.
8. [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool calling loops and associated observations.

*Status codes, `app.ai.*` metric names, timeline tables, and illustrative datasets in this lesson are application-defined examples. They do not replace verifying dependencies, real traces, and rubric validity in your target project environment.*
