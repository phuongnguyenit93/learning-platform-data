# Distinguishing Parent-Child Spans from Span Links for Async Tasks

A Spring AI request may answer a user in one second, after which a worker spends several minutes grading relevance, groundedness, and fact checking. Another message may gather dozens of results from multiple requests to run a batch evaluation. If every task is attached as a **child span of the initial HTTP request**, traces can stay open far too long, become hard to sample, and misrepresent work lifecycles. Yet if every worker creates a new trace without preserving its relationship to the source request, we lose the ability to trace root causes backward.

In the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, this lesson focuses on two distinct distributed tracing relationships:

- **Parent–child:** an operation executes inside another operation, sharing the same trace tree with exactly one parent.
- **Span link:** an operation has a causal or contextual association with another span/trace without necessarily belonging to its parent–child tree. A single span can carry multiple links.

We will use Spring AI async executors, `@Async`, Reactor, message queues, retries, batch/fan-in, and evaluation workers to decide which relationship applies. We also connect traces with `runId`, `caseId`, prompt/model/index/rubric versions, metrics, latency, tokens, and cost to investigate RAG or tool-calling regressions.

> **Principle:** Choose the relationship based on **the operation's lifecycle and causal semantics**, not merely whether code runs on another thread. Async does not automatically mean span link; running on the same thread does not automatically guarantee parent–child is right either.

## 1. Trace trees and span links answer two different questions

A **trace tree** models operations organized by parent–child hierarchy. Every span (except the root) has a single parent. Child spans can execute sequentially or in parallel, yet all belong to the same trace.

A **span link** expresses a relationship between the current span and one or more other span contexts. A link does not make the source span a parent, and does not merge two traces into one tree.

| Characteristic | Parent–child | Span link |
|---|---|---|
| Relationship | Exactly one direct parent per child span | One span can link to multiple span contexts |
| Trace ID | Typically same trace as parent | Can be same or different trace |
| Use when | Operation is part of the parent operation's lifecycle | Causally related, but independent lifecycle/ownership |
| Example | HTTP request → synchronous RAG retrieval | HTTP answer → judge job running after response ends |
| Representation | Span tree | Link metadata between spans |
| Sampling effect | Parent-based sampler can inherit upstream decision | Link does not automatically inherit source trace's sampled decision |

### 1.1. Parent–child: operations within a single workflow

Suppose an HTTP request receives a question and **waits** for retrieval, model, and tool calls to complete before returning a response:

```text
TRACE T1
SERVER POST /api/answers                 [root]
└── app.ai.answer
    ├── app.rag.retrieve
    │   └── vectorstore.search
    ├── chat.model.call
    ├── tool.getOrderStatus
    └── chat.model.call.after_tool
```

These steps directly produce the response. Parent–child lets us read a single timeline from request to output, measure end-to-end latency, and find which operation caused delays.

### 1.2. Span link: related work running independently

Suppose the API has saved the answer and returned the HTTP response. A queue receives an event, and a worker grades the answer afterward:

```text
TRACE T1: answer request
SERVER POST /api/answers
└── app.ai.answer
    └── answer.persist

TRACE T2: asynchronous evaluation
app.ai.evaluation.process
  links:
    - answer.persist (span in TRACE T1)
  ├── judge.model.call
  ├── rubric.validate
  └── evaluation.result.persist
```

The worker gets its own trace T2. The link states that this job was triggered by the answer span in T1, yet **T2 is not a child inside trace tree T1**. This layout fits when the HTTP request has finished, queues introduce wait time, workers retry, or jobs are rescheduled.

### 1.3. Never use a span link to mask a broken trace tree

If a synchronous retrieval call runs inside `app.rag.pipeline` yet loses its parent due to broken context propagation, adding a link to the parent **does not fix the propagation bug**. Restore context propagation so retrieval is a real child. Span links are for intentionally independent relationships, not patching unexpected root spans.

## 2. Decision rules: parent–child or span link?

Answer four questions:

1. **Is the parent operation still running and genuinely owning this work?** If yes, parent–child usually fits.
2. **Must the child work finish before the parent completes?** If yes, that strongly signals parent–child.
3. **Is the work split into an independent transaction/job that can start after the parent finishes, retry, or be picked up by another worker?** Span links usually fit better.
4. **Does one operation depend on multiple distinct sources/requests?** If yes, a single parent cannot express full provenance; use links to the sources.

| Scenario | Usually appropriate choice | Why |
|---|---|---|
| HTTP calls RAG synchronously and awaits result | Parent–child | Retrieval is part of building the response |
| ChatClient calls model then tool before returning answer | Parent–child | Tool loop belongs to the same answer operation |
| Fan-out two retrievers then join before answering | Parent–child with two child spans | Both belong to the same pipeline |
| Short executor task awaited before HTTP completes | Parent–child | Same operation and parent lifecycle covers the task |
| Fire-and-forget notification after response | Separate trace + link, per business semantics | Notification operation has an independent lifecycle |
| Judge worker processes event after answer API responded | Separate trace + link | Avoids extending HTTP span |
| Batch grading 100 answers from multiple requests | Batch trace + multiple links | One batch has multiple sources |
| Nightly scheduled dataset evaluation | Batch root trace; links if tied to specific answer sources | No single HTTP parent exists |
| Queue consumer processes one message right after publish | Parent or link per messaging/lifecycle model | Ownership and timing must be explicitly chosen |
| Queue consumer batches multiple messages | Consumer span with multiple links | A span cannot have multiple parents |

**This is decision guidance, not a mandatory rule for every system.** Messaging semantic conventions, frameworks, and backends may choose different parent/link models. Define a consistent policy, inspect real trace data, and document the rationale.

### 2.1. Async does not automatically mean span link

A method annotated `@Async` may run on another thread while remaining **part of the HTTP operation**. If the caller awaits the `Future` and only responds once the task finishes, a child span is the natural choice. Context must be captured/propagated to the executor.

Conversely, work running on the same thread yet dispatched as an independent job outside the current operation's transaction may still warrant its own root span and link. **Thread is an execution detail; span relationships reflect operation semantics.**

### 2.2. Async does not mean holding the parent span open forever

There is no need to hold an HTTP server span open for minutes waiting for a post-response evaluation job. Doing so inflates HTTP latency, retains request lifecycles longer than needed, and complicates trace sampling. For independent jobs, use a separate trace and link to the source.

Technically, a child span can still be created from a **captured `SpanContext`** after the parent span ends; the tracing model does not require the parent to still be active when the child starts. However, the parent's duration will not cover the late work, exporters/collectors may already have flushed the source trace, and the job lifecycle no longer aligns with the request. Only keep the same trace when the job truly belongs to the parent operation and your system accepts that model; if the job is an independent transaction, a new trace + link is usually much clearer.

## 3. A span tree has one parent; links can have many sources

In the trace tree model, a span has at most **one parent**. That fits standard nested calls, yet fails to capture **fan-in** scenarios:

- A batch evaluator collecting answers from 20 separate requests.
- An aggregate report drawing results from multiple evaluation runs.
- A workflow merging results from independent semantic and keyword searches.
- An incident handler processing messages/alerts from multiple origins.

Making the batch span a child of the first request falsely implies that the first request owns the entire batch. Making the other requests children of the batch is impossible too—you cannot rewrite parents of existing spans into a multi-parent tree. **Span links** solve multi-source relationships.

### 3.1. Example: batch judge with three sources

```text
TRACE A: request A -> answer span A
TRACE B: request B -> answer span B
TRACE C: request C -> answer span C

TRACE D: evaluation.batch
  links:
    - answer span A
    - answer span B
    - answer span C
  ├── judge.case A
  ├── judge.case B
  └── judge.case C
```

Trace D has its own root. Links indicate the batch depends on the three answer spans. Child case spans inside the batch remain children of the batch span, since they run inside the batch lifecycle.

### 3.2. Links do not replace business correlation

Links are tracing metadata for querying relationships. To ensure a case is graded exactly once and can be replayed, you still need business keys:

```text
runId
caseId
variant
answerId
rubricVersion
attemptId
answerTraceId
answerSpanId
judgeTraceId
```

`answerTraceId` alone is insufficient to create an OpenTelemetry span link: a link requires a **valid `SpanContext`**, including trace ID, span ID, and matching flags/tracestate. Propagate tracing context via carriers/headers or store structured SpanContext per policy. Never fabricate a link from a trace ID without a span ID.

## 4. SpanContext and Span Links in OpenTelemetry

In OpenTelemetry, **`SpanContext`** holds the identifiers and state required to connect spans—typically trace ID, span ID, trace flags, and trace state. A **`Link`** holds a related span's `SpanContext`, optionally with attributes explaining the relationship.

Span links are normally added at **span creation time** via `SpanBuilder.addLink(...)`. This matters for samplers: sampling decisions made at span start may inspect existing links. Do not start a span first and expect adding links afterward to alter an already-made head sampling decision.

### 4.1. What links do NOT do

- They do not merge two traces into one trace.
- They do not establish a parent–child relationship.
- They do not propagate Chat Memory or user context.
- They do not guarantee the source trace was retained in the backend.
- They do not replace `runId`, `caseId`, message IDs, or idempotency keys.
- They are not created automatically just because a JSON payload contains `answerTraceId`.

### 4.2. Span links can carry attributes

A link can hold low-sensitivity attributes, such as:

| Suggested attribute | Example | Purpose |
|---|---|---|
| `link.type` | `answer_source` | Role of the source span |
| `message.operation` | `process` | Messaging operation |
| `evaluation.variant` | `prompt-B` | Experiment variant |
| `batch.position` | `3` | Position of source in batch |

These are application conventions, not mandatory W3C attributes. Never put full prompts, document text, emails, tokens, or secrets in link attributes.

## 5. Choosing a model for each async task pattern

### 5.1. Short task awaited before returning a response

For example, a request invokes semantic retrieval and keyword retrieval in parallel, then joins results before generating an answer. Both operations belong to **the same answer**:

```text
TRACE T1
SERVER POST /api/answers
└── app.ai.answer
    └── app.rag.hybrid.retrieve
        ├── app.rag.semantic.search
        └── app.rag.keyword.search
```

Parent–child fits here even though the two searches run on two threads. The caller retains ownership, awaits both results, and finishes HTTP only after both branches finish or cancel per policy.

### 5.2. Fire-and-forget after response completes

For example, the API saves an answer and emits an analytics event that does not affect the response. The analytics operation may run after the HTTP span finishes:

```text
TRACE T1
SERVER POST /api/answers
└── app.ai.answer
    └── answer.persist

TRACE T2
app.analytics.record
  link -> answer.persist in T1
```

A span link traces back to the originating request. If analytics were instead a small awaited step within the same request, parent–child would still make sense; the choice depends on **ownership/lifecycle**, not the keyword "async".

### 5.3. Queue consumer processing a single message

For a single message, two common options exist:

- **Continue context as parent:** the consumer span uses the context injected in the message as its parent. Useful when viewing producer → queue → consumer as one continuous causal trace and treating queue wait as part of the logical transaction.
- **New trace + link:** the consumer starts its own trace and links to the producer span. Useful when the consumer is an independent transaction, may run late, retries/redelivers, or outlives the producer.

There is no universal choice across every broker/framework. Check which semantic convention your messaging instrumentation applies and **avoid creating duplicate parents/links alongside it** if instrumentation already chose one model.

### 5.4. Batch consumer receiving multiple messages

A batch consumer span may receive messages produced by many different traces. A span has only one parent, so it cannot be a child of every producer span. A clean layout is:

```text
TRACE T_BATCH
messaging.process.batch
  links:
    - producer span from TRACE T_A
    - producer span from TRACE T_B
    - producer span from TRACE T_C
  ├── process.message A
  ├── process.message B
  └── process.message C
```

### 5.5. Scheduled jobs and replays

A nightly job re-evaluating a dataset has no single HTTP parent. Create a root span for the job run; if individual cases tie back to prior answers/requests with source traces, add links to those sources. If it is simply a fresh benchmark over an independent corpus/dataset, do not fabricate links to unrelated requests.

Replays should also receive a new trace/run ID to separate original runs from reproductions. Record `sourceRunId`, `sourceCaseId`, and `sourceAnswerId` in the result manifest. If a replay was directly triggered from a specific source span, you may add a link; otherwise, business correlation suffices for provenance.

## 6. Spring Boot/Micrometer: preserving parent context for async children

Micrometer Observation/Tracing integrates with the current context to emit child spans when an observation starts inside an active scope. When execution moves to an executor, **capture and restore context** using a supported mechanism.

### 6.1. Configuring an executor for Spring Framework 6.1+

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class ObservedExecutorConfiguration {
    @Bean("observedExecutor")
    Executor observedExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("ai-work-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Spring Framework 6.1+'s `ContextPropagatingTaskDecorator` captures context upon task submission and restores it during execution. It propagates registered/framework-supported contexts only; **it does not turn a long-running job into a span link**, nor does it decide business lifecycle. On older Spring Framework versions, use a version-compatible context propagation mechanism rather than copying this class if it is absent from your dependencies.

### 6.2. Awaited async children

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class HybridRetrievalService {
    private final ObservationRegistry registry;
    private final SearchPort semantic;
    private final SearchPort keyword;

    HybridRetrievalService(
            ObservationRegistry registry,
            SearchPort semantic,
            SearchPort keyword) {
        this.registry = registry;
        this.semantic = semantic;
        this.keyword = keyword;
    }

    @Async("observedExecutor")
    public CompletableFuture<SearchResult> semanticSearch(String query) {
        SearchResult result = Observation.createNotStarted(
                        "app.rag.semantic.search", registry)
                .observe(() -> semantic.search(query));
        return CompletableFuture.completedFuture(result);
    }

    @Async("observedExecutor")
    public CompletableFuture<SearchResult> keywordSearch(String query) {
        SearchResult result = Observation.createNotStarted(
                        "app.rag.keyword.search", registry)
                .observe(() -> keyword.search(query));
        return CompletableFuture.completedFuture(result);
    }
}

interface SearchPort {
    SearchResult search(String query);
}

record SearchResult(int hitCount) {}
```

The caller can combine both futures and await them before finishing the operation:

```java
CompletableFuture<SearchResult> semantic =
        retrieval.semanticSearch(question);
CompletableFuture<SearchResult> keyword =
        retrieval.keywordSearch(question);

CompletableFuture.allOf(semantic, keyword).join();
SearchResult semanticResult = semantic.join();
SearchResult keywordResult = keyword.join();
```

These snippets illustrate **a design**, not a standalone compilable class: you need wired `SearchPort` beans, `SearchResult`, and a caller. `@Async` must be invoked via a Spring proxy; self-invocation skips async interception. When the caller awaits both results inside an HTTP request, both observations become children of the active operation **when context propagation is configured properly**.

**Never blindly call `CompletableFuture.supplyAsync` on the common pool** assuming parent context will follow. Use a managed executor and inspect real traces. Also ensure tasks do not keep running after the parent ends on timeout/cancellation; if a task becomes an independent background job, switch to a separate trace/link per policy.

### 6.3. Do not double-wrap instrumentation

If your `@Async` executor already uses `ContextPropagatingTaskDecorator` and Spring Observation instrumentation is active, do not add another manual `ThreadLocal` capture/restore layer. Double propagation obscures which context is active. Standardize on one mechanism, test parent IDs, and verify post-task cleanup.

## 7. Creating a new root span with links using the OpenTelemetry API

Micrometer Observation works well for standard operations and emitting metrics/traces through a bridge. **Span links are a tracing-specific capability**; if your abstraction lacks a suitable link API, you can use the OpenTelemetry API configured on the **same tracing SDK** to create spans with links.

Do not initialize a second standalone OpenTelemetry SDK just to add links when the app already uses the Micrometer Tracing bridge. You want one unified tracing pipeline so spans export and query in the same backend.

### 7.1. Example: detached evaluation span with a link

Suppose the worker receives the answer span's `SpanContext` extracted from message headers by the propagator. The worker starts a new root span and adds a link to the answer span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

final class EvaluationTraceWorker {
    private final Tracer tracer;
    private final JudgeService judge;

    EvaluationTraceWorker(Tracer tracer, JudgeService judge) {
        this.tracer = tracer;
        this.judge = judge;
    }

    JudgeResult evaluate(
            EvaluationEvent event, SpanContext answerSpanContext) {
        var builder = tracer.spanBuilder("app.ai.evaluation.process")
                .setNoParent()
                .setSpanKind(SpanKind.CONSUMER)
                .setAttribute("evaluation.variant", event.variant())
                .setAttribute("evaluation.rubric.version",
                        event.rubricVersion());

        if (answerSpanContext != null && answerSpanContext.isValid()) {
            builder.addLink(answerSpanContext);
        }

        Span span = builder.startSpan();
        try (Scope scope = span.makeCurrent()) {
            return judge.evaluate(event);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}

interface JudgeService {
    JudgeResult evaluate(EvaluationEvent event);
}

record EvaluationEvent(
        String runId, String caseId,
        String variant, String rubricVersion) {}

record JudgeResult(String status) {}
```

This example uses the OpenTelemetry Java API. Dependencies, the `Tracer` bean, and Micrometer bridge wiring must match your project's Spring Boot/OTel versions. `setNoParent()` explicitly creates a new root; `addLink(answerSpanContext)` attaches the link to the answer span. Without `setNoParent()`, the builder may pick up the worker's current context as parent, defeating the intended independent root.

### 7.2. When should you NOT add a link?

- There is no real source span—only a `caseId` in a dataset.
- The task is simply a synchronous child and current context is already accurate.
- Only a trace ID is known, without a valid span ID/`SpanContext`.
- The link would expose sensitive metadata in attributes.
- Backend/sampler policy does not need it and the result store already satisfies simple correlation.

In those situations, keeping business correlation in the result store is enough; do not fabricate links.

## 8. Propagating SpanContext over message queues to create links

For a worker to link to an answer span, it must receive the **source span's `SpanContext`**, not just a trace ID. With message queues, the standard pattern is injecting/extracting context via message headers using the configured propagator.

### 8.1. Producer injects context

The example below uses `Map<String, String>` as an illustrative carrier. Real Kafka/RabbitMQ headers have their own types; use library instrumentation or a matching carrier adapter:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

final class EvaluationEventPublisher {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    private final OpenTelemetry openTelemetry;
    private final MessageBroker broker;

    EvaluationEventPublisher(
            OpenTelemetry openTelemetry, MessageBroker broker) {
        this.openTelemetry = openTelemetry;
        this.broker = broker;
    }

    void publish(EvaluationEvent event) {
        Map<String, String> headers = new HashMap<>();

        // Call while publish span/current context is active.
        openTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);

        broker.send(event, headers);
    }
}

interface MessageBroker {
    void send(EvaluationEvent event, Map<String, String> headers);
}
```

The propagator may write `traceparent`, `tracestate`, and baggage if enabled. **Never overwrite tracing headers with values from payloads or user inputs.** If Spring Kafka/AMQP or an agent already injects context automatically, standardize on one mechanism and inspect real headers; do not inject a second time manually.

### 8.2. Consumer extracts context

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;

final class EvaluationMessageContextExtractor {
    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(
                        Map<String, String> carrier, String key) {
                    return carrier.get(key);
                }
            };

    private final OpenTelemetry openTelemetry;

    EvaluationMessageContextExtractor(OpenTelemetry openTelemetry) {
        this.openTelemetry = openTelemetry;
    }

    SpanContext extractProducerSpan(Map<String, String> headers) {
        Context extracted = openTelemetry.getPropagators()
                .getTextMapPropagator()
                .extract(Context.root(), headers, GETTER);

        return Span.fromContext(extracted).getSpanContext();
    }
}
```

If headers are missing or malformed, the extracted context may lack a valid `SpanContext`. The worker can still process the event per policy, without creating a fake link. Record missing/invalid tracing context using a safe attribute if diagnostics need it; message processing must never rely on trace headers for business authorization.

### 8.3. Choosing parent or link after extraction

After extraction, **pick one approach**—never apply both to the same relationship:

```java
// Option A: consumer continues producer context as parent.
var continued = tracer.spanBuilder("evaluation.consume")
        .setParent(extractedMessageContext)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();

// Option B: consumer starts a separate trace and links back to producer.
var detached = tracer.spanBuilder("evaluation.consume")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER)
        .addLink(producerSpanContext)
        .startSpan();
```

These are **mutually exclusive pattern options**, not meant to run simultaneously. Option A keeps a single continuous trace; Option B starts a new root with a link. If messaging instrumentation already creates a consumer span, do not create another `evaluation.consume` span wrapping the same work unless it represents a distinct business operation.

## 9. Fan-in and batches: one span linking to multiple sources

Batch evaluation is a classic use case for span links. A batch can grade many answers produced by independent requests. A parent–child tree cannot have multiple parents, so a batch span can be a new root linked to each answer span.

### 9.1. Creating a batch span with multiple links

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.List;

final class BatchEvaluationTracer {
    private final Tracer tracer;
    private final BatchJudge judge;

    BatchEvaluationTracer(Tracer tracer, BatchJudge judge) {
        this.tracer = tracer;
        this.judge = judge;
    }

    BatchResult evaluate(
            String runId,
            List<EvaluationEvent> events,
            List<SpanContext> sourceContexts) {
        var builder = tracer.spanBuilder("app.ai.evaluation.batch")
                .setNoParent()
                .setSpanKind(SpanKind.INTERNAL)
                .setAttribute("evaluation.run.id", runId)
                .setAttribute("evaluation.batch.size", events.size());

        sourceContexts.stream()
                .filter(context -> context != null && context.isValid())
                .forEach(builder::addLink);

        Span span = builder.startSpan();
        try (Scope scope = span.makeCurrent()) {
            return judge.evaluateBatch(events);
        } finally {
            span.end();
        }
    }
}

interface BatchJudge {
    BatchResult evaluateBatch(List<EvaluationEvent> events);
}

record BatchResult(int completed, int failed) {}
```

This snippet only illustrates adding multiple links. In production:

- Bound link counts to batch size and backend/SDK limits.
- Never put full `caseId` lists or raw payloads into link attributes.
- If a batch is too large, split into sub-batches, each linking to a subset of sources.
- Ensure `sourceContexts` genuinely come from trusted internal message headers/span contexts; never accept arbitrary `SpanContext`s from external clients.
- Store the list of case IDs and source trace/span IDs in an access-controlled result store for complete querying, as backends may cap displayed links.

### 9.2. Batch spans and child case spans

```text
TRACE T_BATCH
app.ai.evaluation.batch
  links -> answer A, answer B, answer C
  ├── app.ai.evaluation.case A
  ├── app.ai.evaluation.case B
  └── app.ai.evaluation.case C
```

The `case` spans are children because they execute inside the batch lifecycle. If each case is dispatched further to an independent worker, each worker can start its own trace and link to both the source answer and the batch span if meaningful. Never attach everything to one arbitrary parent just to get a single giant trace.

## 10. Retries, redelivery, and idempotency are distinct concepts

An async task can execute multiple times because of:

- HTTP client retries on 503/429.
- Queue redelivery when a consumer crashes before acking.
- Worker retries after judge timeouts.
- An operator replaying a case to investigate a regression.
- A scheduler re-running the entire dataset in a new run.

Traces must reveal **every attempt** and its link to the source work, while the result store guarantees **one final outcome per business key**.

### 10.1. Trace model for retries inside one worker invocation

If one worker invocation retries the judge three times before finishing, attempts can be child spans under the processing operation:

```text
TRACE T_WORKER
app.ai.evaluation.process
  links -> source answer span
  ├── judge.attempt 1   ERROR: timeout
  ├── retry.backoff    event or span if meaningful enough
  ├── judge.attempt 2   ERROR: HTTP 503
  └── judge.attempt 3   PASS: valid verdict
```

The worker invocation is the parent operation; attempts are child operations. Do not start a new trace per retry when they are attempts inside a single handling pass sharing one budget/deadline.

### 10.2. Redelivery as a new worker invocation

If the broker redelivers a message after a consumer crash or lease expiration, the subsequent handling can be an independent invocation. It can start a new trace, link to the producer context, and keep the same `messageId`/`eventId`. Use `attemptNo`/delivery count to distinguish executions rather than overwriting the earlier trace.

### 10.3. Idempotency keys

For evaluation:

```text
final_result_key =
  (runId, caseId, variant, rubricVersion)

attempt_key =
  (runId, caseId, variant, rubricVersion, attemptNo)

delivery_key =
  (messageId, deliveryCount)
```

These keys are **illustrative conventions**. A real system may need `pipelineVersion`, `judgeModelVersion`, or `datasetVersion` in its unique key. Trace ID is not an idempotency key: retries may share a trace or create new traces depending on the model, while final results must always obey the business contract.

### 10.4. Do not fish for PASS by retrying FAIL

Retries recover transient failures—they are not a mechanism for rerolling until a desired verdict appears. If the judge returns a valid FAIL, do not retry hoping for PASS. On timeouts/429s/invalid JSON, record ERROR/INVALID or retry within budget; if a later attempt yields a valid PASS, the final outcome may be PASS while preserving prior attempt history and cost.

## 11. Sampling and span links

Parent-based sampling typically relies on the parent's sampled decision. For a new root span with links, **a link does not automatically cause the root to inherit the source's sampled decision**. If job T2 is triggered from answer span T1 yet T2 calls `setNoParent()`, T2's sampler applies its root sampling policy.

Consequences:

- T1 may be kept while T2 is dropped by head sampling.
- T2 may be kept independently even though T1 was dropped.
- Links can help a collector's tail sampler spot related traces, if spans/links are exported completely and policy supports it.
- If a sampler needs to inspect links, links must be provided **before the span starts** so the sampler sees them.

### 11.1. Choosing sampling by objective

| Objective | Consideration |
|---|---|
| Inspect full parent–child trees in integration tests | 100% sampling in isolated test environments |
| Keep error/slow traces after observation | Tail sampling at the collector if infrastructure supports it |
| Keep independent workers linked to critical requests | Link-aware root sampling policy or decisions on safe attributes |
| Aggregate stats across all evaluation cases | Metrics/result store always record per case, independent of trace sampling |
| Control production cost | Head/parent-based sampling and appropriate retention |

**Never compute pass rates from sampled traces.** An unsampled trace does not mean the case did not run. The result store must retain PASS/FAIL/INVALID/ERROR and coverage across the entire scheduled dataset.

### 11.2. Links and head samplers

With head sampling, decisions usually happen when the span starts. Therefore:

1. Collect source `SpanContext`s before building the batch/worker span.
2. Add links via `SpanBuilder.addLink(...)`.
3. Only then call `startSpan()`.
4. If links are discovered only after the span started, the head sampler could not use them.

Tail sampling can inspect entire traces after receiving spans, but requires the collector to buffer long enough and handle skewed arrival times between source and linked traces. Never assume a span link guarantees the backend retains both source and destination traces.

## 12. Spring AI integration: answer request and independent evaluation job

In a Spring AI application, the answer flow may use `ChatClient`, a RAG advisor, a model, and tools. The evaluation worker may use a separate `ChatClient` or another evaluator. Distinguish:

- **Answer operation:** synchronous work answering the user, typically inside the HTTP trace.
- **Evaluation operation:** grading work per dataset/rubric, possibly running asynchronously after the response.
- **Case attempt:** a specific judge execution, possibly a child of the evaluation operation.
- **Provider request:** each real model call, potentially wrapping internal transport retries.

### 12.1. Creating an event carrying business correlation

Message payload might contain:

```json
{
  "eventId": "evaluation-event-017",
  "runId": "run-2026-11-demo",
  "caseId": "rag-017",
  "answerId": "answer-017",
  "variant": "prompt-B",
  "datasetVersion": "policy-eval-v3",
  "promptVersion": "rag-prompt-07",
  "modelId": "configured-app-model",
  "indexVersion": "policy-index-v2",
  "rubricVersion": "groundedness-v2",
  "answerTraceId": "trace-id-for-lookup",
  "answerSpanId": "span-id-for-lookup"
}
```

Values are illustrative. The payload carries **business correlation and provenance**; trace context should travel in headers via the propagator when parent or link relationships are needed. Storing `answerTraceId`/`answerSpanId` as lookup strings does not count as a telemetry link until a valid `SpanContext` is constructed/restored.

### 12.2. Two worker processing models

| Model | Worker trace | When suitable |
|---|---|---|
| Consumer continues message context | Worker span is a child of producer context | Want one trace across producer → queue → consumer, with queue wait part of logical operation |
| Worker creates new root and links | Worker starts a new trace, links to producer span | Independent job, long processing, retries/redelivery, batches, or multiple sources |

With Spring Kafka/AMQP instrumentation, the framework may already choose a propagation model. Before adding manual spans, inspect real spans and your version's semantic conventions; never create a duplicate consumer span alongside automatic instrumentation.

### 12.3. Spans for judge attempts

A worker trace might look like:

```text
app.ai.evaluation.process
  link -> answer span
  ├── app.ai.judge.attempt
  │     └── HTTP CLIENT / model provider
  ├── app.ai.judge.retry
  ├── app.ai.judge.attempt
  │     └── HTTP CLIENT / model provider
  └── app.ai.result.persist
```

Each attempt records model ID, rubric version, provider status, duration, and usage if available. Never place full prompts/evidence into span attributes. Final outcomes record explicit statuses:

| Judge execution | Verdict | Meaning |
|---|---|---|
| Succeeded | PASS | Judge returned a valid passing verdict |
| Succeeded | FAIL | Judge returned a valid failing verdict |
| Non-conforming output | INVALID | No valid verdict produced |
| Timeout/429/5xx | ERROR | Grading did not complete |

A technically successful worker trace does not mean the answer PASSED; evaluation execution status and quality verdict are distinct data.

## 13. Security and limits when using span links

Trace context crosses HTTP headers, queue metadata, and telemetry backends. Links also carry a source's `SpanContext`; therefore, govern **who is allowed to create/read these relationships**.

| Risk | Mitigation |
|---|---|
| External caller sends fake `traceparent` | Handle at trust boundary per policy; never use for auth |
| Payload contains untrusted trace/span IDs | Extract context only from controlled propagators/carriers; validate `SpanContext` |
| Baggage carries emails/API keys | Allowlist and strip before egress |
| Link attributes contain prompts/document text | Use low-sensitivity metadata only |
| Batch links too many sources | Bound batch size, split batches, and store provenance in result store |
| Source trace expired past retention | Link remains, source unviewable; store independent business correlation |
| Tenant A inspects tenant B's traces | Enforce tenant/run RBAC on trace backend and result store |
| Metric labels contain trace IDs | Never use unique IDs as metric labels |

### 13.1. Never use links to bypass trust boundaries

A syntactically valid span link only says a `SpanContext` exists. It does not prove the source span came from a trusted service, nor grant access to source data. When receiving external context, the gateway decides whether to continue it or start a fresh trace; never use it to select tenants, read memory, or open result artifacts.

### 13.2. Links may point to traces no longer viewable

The trace backend may apply different sampling or retention between T1 and T2. Worker T2 may link to T1 while T1 has been deleted or dropped. This is not necessarily a link-creation bug. Keep `answerId`, `runId`, `caseId`, and provenance in the result store under suitable retention so investigations survive expired traces.

## 14. Testing parent–child spans and span links

Tests must verify **relational semantics**, not merely that spans share a name. Use fake workers and an in-memory span exporter in integration tests; you do not need real LLMs to verify parent IDs or links.

### 14.1. Test matrix

| ID | Scenario | Assertion |
|---|---|---|
| `TRACE-REL-01` | Synchronous RAG in HTTP request | RAG span shares trace; parent is the right operation |
| `TRACE-REL-02` | Async task awaited inside request | Child span preserves trace context across executor |
| `TRACE-REL-03` | Fire-and-forget after response | Job gets separate trace and links to source per policy |
| `TRACE-REL-04` | Worker receives message context | Consumer consistently uses either parent or link |
| `TRACE-REL-05` | Batch receives 3 messages from 3 traces | Batch span carries links to all 3 source contexts |
| `TRACE-REL-06` | Invalid source context | No fake link created; worker still handles event per policy |
| `TRACE-REL-07` | Link added before `startSpan` | Sampler can inspect links |
| `TRACE-REL-08` | Link added after span starts | Test does not expect altered head sampling |
| `TRACE-REL-09` | Judge retries in one worker invocation | Attempts are child spans of the worker |
| `TRACE-REL-10` | Queue redelivery as new invocation | New trace/attempt, same business event key |
| `TRACE-REL-11` | Two cases run concurrently | Parent contexts never mix |
| `TRACE-REL-12` | Parent span ends before detached job | Job still gets independent trace and link |
| `TRACE-REL-13` | Partial sampling | Result counts do not depend on kept trace counts |
| `TRACE-REL-14` | Baggage contains fake secret | Secret never appears in spans/links |
| `TRACE-REL-15` | Answer trace deleted by retention | Result store still resolves provenance via business IDs |

### 14.2. Parent–child assertions

With a test exporter, retrieve exported spans and check:

```text
parentSpan.traceId == childSpan.traceId
childSpan.parentSpanId == parentSpan.spanId
childSpan.spanId != parentSpan.spanId
```

When intermediate HTTP client/server instrumentation exists, the server span's parent may be the client span rather than the business span. Tests should match the **exact span right across the service boundary**, not compare mistakenly against the root.

### 14.3. Span link assertions

```text
workerSpan.traceId != answerSpan.traceId       # if worker is a new trace
workerSpan.parentSpanId is empty/root          # no answer parent
workerSpan.links contains answerSpan.context
workerSpan.links.count == expected source count
```

When the worker runs in a separate trace, differing trace IDs are expected. If it shares a trace while linking to another span, the link can still be valid, though check whether a link was truly needed instead of parent–child. Never assert differing trace IDs alone and declare everything working.

### 14.4. A test exporter is not a live quality test

An in-memory exporter/fake tracer verifies span structure, parents, links, attributes, and errors. It does not prove:

- Whether the judge grades factuality accurately.
- Whether the retriever fetches relevant sources.
- Whether a real model chooses the right tools.
- How a real provider bills tokens/cost.

Quality questions require golden datasets, verified facts, tool trace expectations, and budgeted real-model evaluations. Never conflate technical instrumentation results with quality verdicts.

## 15. Analyzing traces when async evaluation fails

Suppose the answer API succeeds, publishes an event, and the judge worker times out:

```text
TRACE T1: answer-api
SERVER POST /api/answers
└── app.ai.answer
    ├── app.rag.retrieve
    ├── chat.model.call
    └── answer.persist

TRACE T2: judge-worker
app.ai.evaluation.process
  link -> answer.persist in T1
  ├── judge.attempt-1: TIMEOUT
  ├── judge.attempt-2: HTTP 429
  └── evaluation.result.persist: ERROR
```

Outcome:

- The HTTP answer API can return 2xx; the answer was produced.
- RAG/model spans in T1 show source IDs, prompt/model version, latency, and tokens.
- T2 shows which answer spawned the worker and how many times the judge tried.
- The evaluation result is ERROR because no valid verdict exists.
- Release gates must never treat this case as PASS; track valid coverage and retry/defer per policy.

### 15.1. Worker has its own trace, yet source trace is missing

Check in order:

1. Did message headers carry tracing context when the producer published?
2. Did the producer inject context while the source span was active or after it closed/dropped?
3. Did the consumer extract with the matching carrier and propagator?
4. Did the worker call `setNoParent()` and add the link before `startSpan()`?
5. Does the trace backend store both traces and render links?
6. Did retention/sampling remove the source trace from query visibility?
7. Does the result store hold `answerId`, `answerTraceId`, `runId`, and `caseId` as lookup fallback?

Never work around this by assigning `answerTraceId` as `parentSpanId`; the two IDs have different formats and meanings.

### 15.2. Worker mistakenly attached as child of the request

If the HTTP root closed right after enqueuing while the worker span remains a child:

- Context may have been captured from the producer and continued by the consumer.
- That is not automatically wrong if your messaging model intends one continuous causal trace.
- If the job has an independent lifecycle, long retries, batch/fan-in, or needs separate sampling, consider a new root trace + link.
- Do not fix by deleting propagation altogether; you still need links or business correlation to keep provenance.

## 16. Hands-on exercise: designing traces for answer and judge worker

**Context:** A Spring AI application receives a question, queries PGvector, calls `ChatClient`, and returns an answer. Then a queue sends an event to a worker grading relevance, groundedness, and fact checking. The dataset has many cases, retries, and batch reports.

### Part A — Decide relationships

1. Draw trace T1 for the HTTP answer: retrieval, model, tool (if any), and persist as child operations.
2. Determine whether the judge worker runs before or after the HTTP response; if after, give it an independent trace/job.
3. Choose between continuing message context as parent vs. new root + link; document the rationale based on lifecycle and ownership.
4. For a batch grading multiple answers, create a batch root span with links to the answer spans.
5. Keep `runId`, `caseId`, `variant`, `rubricVersion`, and `answerId` as business correlation.

### Part B — Implement propagation and links

1. Enable one unified tracing SDK via Micrometer/OTel aligned with your pinned Spring Boot version.
2. Have the producer inject context into queue headers using the propagator.
3. Have the consumer extract context; validate `SpanContext` before creating links.
4. Use `SpanBuilder.setNoParent().addLink(...).startSpan()` for detached workers.
5. For short awaited tasks, use a context-propagating executor and child spans instead of links.

### Part C — Retries, batches, and idempotency

1. Simulate judge timeout, then HTTP 503, then success; make attempts child spans under the worker invocation.
2. Simulate queue redelivery; the new invocation gets a separate trace or parent per policy, sharing the event ID.
3. Run a batch of three answer traces; assert the batch span holds three links.
4. Ensure unique final result keys prevent double-writing verdicts.
5. Never retry a valid FAIL just to fish for PASS.

### Part D — Verify and investigate

1. Use an in-memory exporter to verify trace IDs, parent IDs, and links.
2. Feed missing/invalid headers to the worker; do not create fake links and still handle the event per policy.
3. Run A/B on the same dataset/rubric; store `answerTraceId`/`judgeTraceId` and prompt/model/index versions.
4. When the judge ERRORS, verify the answer trace stays queryable and valid coverage drops accurately.
5. When lowering sampling, verify metrics/result stores still record all cases.

### Self-check questions

**1. A task runs on another thread, yet the caller awaits its `Future` before returning the HTTP response. Should we use a link or a child span?**  
Usually a child span. The task belongs to the parent operation; propagate context to the executor. Running on another thread does not automatically make it an independent operation.

**2. A worker grades the answer after the HTTP request finishes. Why do we typically create a separate trace and link?**  
The worker has its own lifecycle, retries, and sampling; keeping the HTTP span open distorts request latency. A link preserves the relationship to the source answer without stretching the root trace.

**3. A batch grades 50 answers from 50 traces. Can we make the first request the parent?**  
No, because that misrepresents ownership and drops the other 49 sources. Create a batch root with links to the source spans, and store full correlation in the result store.

**4. Given only `answerTraceId`, can you call `addLink` with that ID?**  
No. A link requires a valid `SpanContext`—at minimum trace ID and span ID plus trace state/flags; extract it from a carrier or retrieve it from trusted storage.

**5. A worker root span links to an answer span—will it automatically be sampled if the answer span was sampled?**  
No. Links do not inherit the source's sampled decision; the root span uses its own sampler. You can use tail sampling or a link-aware policy if infrastructure supports it.

**6. The judge timed out twice and PASSED on the third try. Can we discard the two failed attempts?**  
No. Keep the attempt history, latency, and usage/cost if known; the final PASS verdict is only valid if the final attempt returned a valid verdict per policy.

## 17. Pitfalls to avoid

| Pitfall | Consequence | Fix |
|---|---|---|
| Using span links for every async task | Awaited task trace tree breaks | Use child spans if owned by parent operation |
| Making every background job an HTTP child | Bloated HTTP traces, wrong ownership | Separate trace + link for independent jobs |
| Using links to patch broken propagation | Hides instrumentation bugs | Fix parent context propagation |
| Picking one request as parent for multi-source batch | Lost provenance and wrong hierarchy | Batch root + multiple links |
| Saving trace ID without span ID | Cannot construct accurate links | Store/extract full `SpanContext` |
| Adding links after `startSpan` expecting head sampling | Sampling decision already occurred | Add links before `startSpan` |
| Thinking links merge two traces into one | Misunderstanding trace trees | Links only express associative relationships |
| Assuming links inherit source sampled flag | Workers get sampled independently | Explicit sampling policy / tail sampling |
| Using trace ID as idempotency key | Retries/redeliveries overwrite or double-count | Business keys + attempt/delivery IDs |
| Conflating retries with redeliveries | Lost execution history | Distinct worker invocation and attempt spans |
| Initializing a second SDK/tracer to call `addLink` | Fragmented tracing pipeline | Share one tracing SDK/bridge |
| Injecting/extracting message context twice | Duplicate parents/links, hard to debug | Single instrumentation owner |
| Trusting baggage/trace headers for auth | Privilege escalation risk | Independent authentication |
| Computing pass rates from sampled traces | Wrong evaluation denominator | Sampling-independent result store/metrics |
| Treating judge ERROR as PASS | Inflated quality metrics | Explicit ERROR/INVALID and separate coverage |

## 18. Key takeaways

- **Parent–child** models sub-operations within a parent's lifecycle and ownership; each span has at most one parent.
- **Span links** model associations to one or more other spans without merging them into the same trace tree.
- **Async alone does not dictate the relationship:** short awaited tasks can be children; post-response independent jobs usually fit separate traces + links.
- **Multi-source fan-in/batches** are the classic use case for one span with multiple links, since a span cannot have multiple parents.
- **A complete `SpanContext`** is required to build a link; a bare trace ID in a payload is not enough.
- **OpenTelemetry `SpanBuilder`** lets you attach links before `startSpan()`; this matters when samplers inspect links.
- **Micrometer Observation** fits standard operations; for links, use compatible APIs on the same tracing SDK or supported messaging instrumentation.
- **Queue producers inject, consumers extract** context via propagators; choose parent or link based on semantic conventions/lifecycle and avoid double instrumentation.
- **Retries, redeliveries, and replays** need explicit trace/attempt tracking alongside business idempotency keys; never retry valid FAILs hoping for PASS.
- **Sampling must stay decoupled from evaluation coverage:** metrics and result stores must capture every case even when traces are sampled.
- **Trace links do not replace authentication, authorization, business correlation, or result provenance.**
- **Quality verdicts are not span statuses:** OK HTTP/model/worker spans do not prove relevance, groundedness, fact checking, or tool accuracy PASSED.

Properly distinguishing parent–child spans from span links enables a Spring AI system to represent both **in-request execution** and **independent background work triggered by that request**. When answer traces, RAG/tool spans, and async judge traces are linked with accurate semantics, engineering teams can trace every result to its origin, preserve clean lifecycles, control retries and sampling, and explain shifts in quality, latency, tokens, and cost across prompt, model, and pipeline versions.
