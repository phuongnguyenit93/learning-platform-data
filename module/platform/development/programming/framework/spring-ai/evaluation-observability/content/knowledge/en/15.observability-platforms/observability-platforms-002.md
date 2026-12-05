# Observation and the Lifecycle of an Observation in Micrometer

When a request flows through a Spring AI application, it may sequentially retrieve documents, assemble a prompt, call a model, execute tools, and evaluate answer quality. If you only record total elapsed time, you know the request is slow, but you still do not know **which stage caused the slowdown**. If you write a separate `Timer` for each step, a separate tracing API, and yet another error-logging mechanism, maintaining correlation across signals becomes difficult.

**Micrometer Observation** solves this with an **API representing an activity to be observed**, featuring a consistent lifecycle and allowing `ObservationHandler` implementations to turn that activity into metrics, tracing, or other observability outputs. An `Observation` does not automatically equal a metric, a span, or a log: what is actually produced depends on the registry, handlers, and system configuration.

This lesson belongs to the **Observability Platforms** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module's goal is to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests, while measuring metrics, traces, cost, and latency to pinpoint the root cause of regressions across prompt, model, and pipeline versions. Within this scope, understanding the `Observation` lifecycle helps you **measure accurately what is happening** before drawing conclusions about quality.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `Observation`, `ObservationRegistry`, `Observation.Context`, `ObservationHandler`, and `ObservationConvention`.
2. Describe accurately the event sequence `createNotStarted → start → openScope → event/error → closeScope → stop`.
3. Distinguish between **activity lifecycle**, **current active scope**, and **measured duration**; avoid confusing `Scope.close()` with `Observation.stop()`.
4. Use the Micrometer Observation API in Java/Spring Boot and handle errors without losing observability data.
5. Distinguish **low-cardinality** and **high-cardinality** key-values, route each type appropriately to metrics/traces, and restrict sensitive data.
6. Connect custom observations with Spring AI observations such as ChatClient, ChatModel, and tool calling.
7. Design metrics, traces, and tests to support evaluating RAG, answer quality, latency, token usage, and cost.

## 2. What Is an Observation and What Is It Not?

An `Observation` represents **a named observation**, carrying context and lifecycle events. It can measure a broad operation (an entire request end-to-end) or a well-defined step (retrieval, validation, quality evaluation).

Example:

```text
Observation name : app.ai.rag.answer
Operation        : Handle a RAG question from start to final response
Attributes       : feature=policy-qa, pipeline.version=v3
Lifecycle        : created -> started -> scope opened -> ... -> stopped
Potential output : duration metric, trace span, error annotation
```

The name and attributes above are **illustrative custom conventions**, not Spring AI default names.

### 2.1. Core Components

| Component | Responsibility | What to remember |
|---|---|---|
| `Observation` | Represents an activity and emits lifecycle signals such as start, stop, error, and event. | Does not replace business logic or an evaluator. |
| `ObservationRegistry` | Configures and coordinates handlers, conventions, and predicates/filters to manage observations. | Having an observation without an appropriate handler produces no desired metric/span. |
| `Observation.Context` | Holds information associated with the observation, including key-values and data used by handlers. | Not an appropriate place to store secrets or unbounded payloads. |
| `ObservationHandler` | Reacts to lifecycle events to create timers, spans, logs, or other mechanisms. | A handler may support only a specific context type. |
| `ObservationConvention` | Standardizes names and low/high-cardinality key-values by operation type. | Helps multiple instrumentation points share the same semantic convention. |
| `Observation.Scope` | Places the observation into the current active context within a block of code. | Closing a scope does not necessarily stop the observation. |

**Observation is an instrumentation abstraction**, whereas metrics and tracing are forms of signals that can be emitted. When you need to confirm a transaction succeeded, query the authoritative result/backend; an error-free span only indicates the technical operation finished according to instrumentation semantics.

### 2.2. Flow from API to Observability Signals

```mermaid
flowchart TD
    A["Application code"] --> B["Observation: name + context"]
    B --> R["ObservationRegistry"]
    R --> H1["Metrics handler"]
    R --> H2["Tracing handler"]
    R --> H3["Custom handler"]
    H1 --> M["Timer / Counter / Metrics backend"]
    H2 --> T["Span / Trace backend"]
    H3 --> L["Custom event / diagnostic log"]
```

The diagram illustrates **configuration possibilities**; it does not imply `ObservationRegistry` automatically sends data over the network or always has all three handlers. An application configured with metrics only may have no distributed traces; an application without appropriate instrumentation enabled may capture no signals from a custom operation.

## 3. Full Lifecycle of an Observation

The lifecycle has six common steps:

1. **Create:** describe the name and context of the activity without starting measurement yet.
2. **Start:** notify that the activity has started so handlers can initialize state/timer/span as configured.
3. **Open scope:** set the observation as the current active context for the code section needing correlation propagation.
4. **Event/error:** record milestone events during execution or report actual exceptions.
5. **Close scope:** restore the previous active context from before the scope was opened.
6. **Stop:** mark the activity as finished, allowing handlers to complete timers/spans.

```mermaid
stateDiagram-v2
    [*] --> Created: createNotStarted
    Created --> Started: start()
    Started --> InScope: openScope()
    InScope --> InScope: event(...) / error(...)
    InScope --> Started: Scope.close()
    Started --> Stopped: stop()
    Stopped --> [*]
```

This diagram illustrates the typical path. The API also permits emitting `event` or `error` while the observation is active without an open scope, depending on the instrumentation point. **Scope is a context mechanism, not the only valid state between start and stop.**

### 3.1. Creating with `createNotStarted`

```java
Observation observation = Observation.createNotStarted(
    "app.ai.rag.answer",
    observationRegistry
);
```

This only creates an observation that **has not started yet**. If code exits before calling `start()`, you cannot assume handlers received a start event. Adding a name and tags alone is not enough to produce metric charts.

### 3.2. Starting with `start()`

```java
observation.start();
```

Micrometer notifies eligible handlers that the observation has started. A metrics handler may record the start timestamp, and a tracing handler may create a span. This differs from `openScope()`: **an activity can be started without yet being placed into the thread-local/current context**.

### 3.3. Opening and Closing a `Scope`

```java
try (Observation.Scope scope = observation.openScope()) {
    // Operations inside can access the current observation
    // if observation/tracing/context mechanisms are properly configured.
    performWork();
}
// The scope is closed here.
```

Scope allows nested operations to pick up the current active context. When the scope closes, the previous context is restored; the observation may continue living and **still needs to be stopped**.

### 3.4. Recording Milestones with `event()`

```java
observation.event(
    Observation.Event.of("rag.context.selected")
);
```

An event is a **milestone within an observation**, such as finishing context selection or starting a retry. Depending on the handler, it may become a span event/annotation or another signal. Do not equate this milestone with a **business event** like "RefundCompleted"; a business event should only be published when the business system has corresponding evidence.

### 3.5. Recording Failures with `error()`

```java
catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
}
```

Calling `error(ex)` informs handlers that an exception occurred; code must continue executing the appropriate error-handling policy. **Never swallow exceptions just to make a trace look "green".**

Conversely, a normal API response returning `INELIGIBLE` or `FAILED` as a business outcome is not necessarily a **technical exception**. Record separate business statuses/metrics instead of always throwing an exception or calling `error()` for every case where a user is not approved.

### 3.6. Ending with `stop()`

```java
finally {
    observation.stop();
}
```

This marks the observation as ended. Eligible handlers can finish the timer or span. With manual instrumentation, place `stop()` inside `finally` so it still executes when work throws an error; ensure `stop()` is not called multiple times across exit branches.

### 3.7. Event Sequence Diagram

```text
Application                   Observation                  Handlers
   |                               |                          |
   | createNotStarted(...)         |                          |
   |------------------------------>|                          |
   | start()                       |                          |
   |------------------------------>| onStart(context)         |
   | openScope()                   |                          |
   |------------------------------>| onScopeOpened(context)   |
   | performWork()                 |                          |
   | event("context.selected")     |                          |
   |------------------------------>| onEvent(...)             |
   | if error: error(exception)    |                          |
   |------------------------------>| onError(context)         |
   | Scope.close()                 |                          |
   |------------------------------>| onScopeClosed(context)   |
   | stop()                        |                          |
   |------------------------------>| onStop(context)          |
   |                               |                          |
```

The callback names above convey the semantics of `ObservationHandler`; do not infer from them that every handler is always invoked in every configuration. For instance, `onError` is only relevant when instrumentation reports an error; a handler only processes supported contexts, or observations may be disabled by configuration.

## 4. How Do Observation, Scope, Timer, and Span Differ?

| Concept | When does it start/end? | Role |
|---|---|---|
| **Observation** | `start()` to `stop()`. | Represents the observed activity and triggers handlers. |
| **Observation.Scope** | `openScope()` to `close()`. | Sets/restores current active context to correlate nested operations. |
| **Timer** | Recorded directly by code or by a handler following timer semantics. | Aggregates count and duration distribution in a metrics backend. |
| **Span** | Created and finished by a tracer/handler. | A stage in a distributed trace, carrying context and relationships with other spans. |
| **Log** | Written at a point in time. | Diagnostic detail, optionally carrying trace/span IDs. |

One Observation **can** yield both a timer and a span via two different handlers. However:

- `Scope.close()` does **not** mean the activity has finished.
- `Observation.stop()` does not mean "close all tools" or "finish the transaction".
- Not every Observation has a span.
- Summing span durations can exceed total latency if steps run in parallel.
- A successful span status does not prove the business goal was achieved.

### 4.1. Common Mistake: Closing Scope but Forgetting Stop

```java
Observation observation = Observation.createNotStarted(
    "app.ai.retrieval", registry
).start();

try (Observation.Scope scope = observation.openScope()) {
    retrieveDocuments();
}
// Wrong if observation.stop() is omitted: the activity was not properly ended.
```

If an observation stops too early, the timer/span will only measure part of the work; if `stop()` is forgotten, timing and trace data may not be recorded completely.

### 4.2. Opposite Mistake: Stopping Without Managing Scope

Opening a scope manually without closing it properly can leave the active context "leaking" into subsequent operations on the same thread. Use `try-with-resources` for `Observation.Scope` to restore context on errors.

## 5. Complete Java Example: Manual Lifecycle

This example wraps an **answer quality evaluation** step using `Observation`. The code uses the Micrometer API; in a real Spring Boot application, `ObservationRegistry` is typically injected via dependency injection once observability is configured.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Objects;
import java.util.function.Supplier;

public final class QualityEvaluationService {

    private final ObservationRegistry registry;

    public QualityEvaluationService(ObservationRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> T evaluate(
        String criterion,
        String pipelineVersion,
        Supplier<T> evaluator
    ) {
        Observation observation = Observation
            .createNotStarted("app.ai.quality.evaluation", registry)
            .lowCardinalityKeyValue("criterion", criterion)
            .lowCardinalityKeyValue("pipeline.version", pipelineVersion);

        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            observation.event(
                Observation.Event.of("evaluation.started")
            );

            T result = evaluator.get();

            observation.event(
                Observation.Event.of("evaluation.completed")
            );
            return result;
        }
        catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;
        }
        finally {
            observation.stop();
        }
    }
}
```

### 5.1. Usage

```java
String verdict = service.evaluate(
    "groundedness",
    "rag-v3",
    () -> checkGroundedness(question, answer, retrievedContext)
);
```

Here `checkGroundedness(...)` is a **custom business/evaluation function**, not a built-in Micrometer method. The code only observes the duration and execution errors of the evaluation. It **does not inspect groundedness content** unless `checkGroundedness` performs that logic.

**Very important note:** if the function returns `"FAIL"` normally, the observation still finishes cleanly at the technical level. To track quality verdicts, you need a separate metric or evaluation record:

```text
technical_outcome = SUCCESS    (evaluator function ran successfully)
quality_verdict   = FAIL       (answer did not pass)
```

Do not interpret `evaluation.completed` as "the answer passed". Likewise, do not treat a technical evaluator failure as an automatic 0 score for the answer when the grader failed to run.

## 6. Concise Syntax with `observe(...)`

Micrometer provides a concise syntax to wrap a lambda:

```java
String answer = Observation
    .createNotStarted("app.ai.rag.answer", observationRegistry)
    .lowCardinalityKeyValue("feature", "policy-qa")
    .observe(() -> generateAnswer(question));
```

According to the Observation API mechanics, `observe(...)` performs **start**, **open scope**, **run lambda**, **report error if the lambda throws an exception**, **close scope**, and **stop**. This is the right choice when the lifecycle maps directly to a synchronous block of code.

### 6.1. Which Variant Should You Use?

| Situation | Appropriate approach |
|---|---|
| Wrapping a synchronous function without manually orchestrating milestones | `observation.observe(() -> ...)`. |
| Needing events between phases or modifying attributes during execution | Manage `start/openScope/error/stop` manually. |
| Wanting a specialized context and reusable conventions | Custom `Observation.Context` and `ObservationConvention`. |
| Having multiple asynchronous steps or message queue processing | Design propagation/scope per callback; do not assume one synchronous lambda wraps the entire chain. |

For long-running workflows, an outer observation can represent the API request, while sub-steps create their own observations. Avoid keeping a scope open on a thread after the request has handed off to another thread.

## 7. ObservationHandler: What Happens When Lifecycle Signals Fire?

`ObservationHandler` instances are registered with `ObservationRegistry` and receive callbacks corresponding to lifecycle events, such as `onStart`, `onStop`, `onError`, `onEvent`, `onScopeOpened`, and `onScopeClosed`.

They can:

- Create or update a **timer** when an observation starts/stops.
- Open, close, or write data into a **trace span**.
- Convert events/errors into annotations/span events or access-controlled logs.
- Read and use custom contexts to keep metric/tracing metadata consistent.

A handler only performs the work it is configured and supported to do. This explains why **the exact same Observation API code** can emit metrics in environment A, traces in environment B, and both in environment C.

### 7.1. A Registry Does Not Automatically Mean "We Have a Dashboard"

```text
Application code
  -> Observation.start()
  -> ObservationRegistry
  -> registered ObservationHandler(s)
  -> MeterRegistry / Tracer / custom sink
  -> metrics/traces exporter
  -> backend
  -> dashboard
```

If a handler, tracer, exporter, endpoint, or send permission is missing, the chain can break at one link. Do not conclude "Micrometer cannot measure it" just because the dashboard is empty; inspect each layer.

### 7.2. Context-Specific Handlers

A handler can restrict processing via `supportsContext(...)`. A custom handler for RAG operations might only care about a specific `Observation.Context` subtype. When an observation uses a different context, that handler can ignore it even though the observation still starts and stops.

This is why you should standardize conventions and contexts for important operations, rather than choosing names and attributes ad hoc everywhere in the code.

## 8. ObservationConvention and Consistent Semantics

**ObservationConvention** decouples name/tag definitions from business code; thus, an operation type like `retrieval` gets consistent names and key-values across instrumentation points.

Example team-designed convention:

```text
Observation name   : app.ai.rag.retrieval
Contextual name    : retrieve-policy-documents
Low-cardinality    : feature, retrieval.outcome, pipeline.version
High-cardinality   : evaluation.case_id, corpus.snapshot_id
```

Micrometer does not mandate using these exact names. When using Spring AI conventions or third-party semantic conventions, prioritize matching the documentation of the version in use so you do not create two different names for the same operation type.

### 8.1. Low Cardinality and High Cardinality

| Key-value type | Suitable examples | Where should it be used? |
|---|---|---|
| **Low cardinality** | `feature=policy-qa`, `outcome=success/error`, `tool=lookupOrder` | Metric labels and trace attributes when supported by configured handlers. |
| **High cardinality** | `requestId=req-572`, `caseId=eval-814`, `operationId=RF-91` | Trace attributes or appropriately authorized logs; **do not put in metric labels**. |
| **Sensitive data** | Login tokens, personal content, raw prompts, account numbers | Never automatically record in metrics, traces, or logs. |

Under common Micrometer/Spring AI conventions, **low-cardinality key-values can appear in both metrics and traces**, while **high-cardinality key-values should only appear in tracing**, never as metric tags. Which fields are actually exported still depends on handlers/exporters; declaring a high-cardinality key-value does not guarantee it appears in every tracing backend.

### 8.2. Why Does Cardinality Matter?

Suppose every request has a new `requestId` and you attach it as a metric label. A `request.duration` metric will create a new time series for nearly every request. That can increase memory usage, storage cost, and query latency.

Use instead:

```text
metric tag: feature=policy-qa, outcome=timeout
trace/log : requestId=req-572, operationId=RF-91
```

In particular, never pass raw user questions or full prompts as key-values just for convenient querying: it explodes cardinality and risks exposing user information.

### 8.3. Avoid Uncontrolled Version Tags

`prompt.version=v3` or `model.id=model-small` can be useful when the value set is managed and bounded. However, if every request generates a new hash/version name, they become high cardinality. Limit versions used on primary dashboards; place unique IDs in traces/logs or the evaluation store.

## 9. Current Active Context and Nested Observations

An observation can run inside the **scope of a parent observation**. When tracing is properly configured, creating a child observation inside a parent scope establishes a parent-child relationship in the trace.

```java
Observation parent = Observation
    .createNotStarted("app.ai.request", registry)
    .start();

try (Observation.Scope outer = parent.openScope()) {
    // Within the parent scope, the child observation can use the current context.
    Observation child = Observation
        .createNotStarted("app.ai.rag.retrieval", registry)
        .start();

    try (Observation.Scope inner = child.openScope()) {
        retrieveDocuments();
    }
    catch (RuntimeException ex) {
        child.error(ex);
        throw ex;
    }
    finally {
        child.stop();
    }
}
catch (RuntimeException ex) {
    parent.error(ex);
    throw ex;
}
finally {
    parent.stop();
}
```

In the code above, `child` is created while the parent scope is active. The actual parent-child span relationship depends on tracing handlers and how context is wired. A parent observation will not automatically have a span if the application has not configured tracing.

### 9.1. An Open Scope Does Not "Follow" Across All Threads

Common pitfall:

1. Open a scope on thread A.
2. Dispatch work to thread B using `CompletableFuture`, an executor, callback, or stream.
3. Assume the thread-local context automatically carries over to thread B.

There is no such guarantee. You must use the **context propagation** mechanism matching your framework: Micrometer Context Propagation, executor instrumentation, Reactor Context, or appropriate tracing integration. When dispatching work over a message queue, propagate context via the appropriate protocol and consider span links for asynchronous relationships.

### 9.2. Example Failure and How to Spot It

If an application has HTTP request traces, yet the `ChatModel` span appears as an isolated trace, check:

- Was there a thread switch or execution context change before the model call?
- Was the parent scope still open during the relevant synchronous code?
- Do the Executor/Reactor pipelines have context propagation configured?
- Are both an observation handler and a tracer/exporter present?
- Does the streaming provider/SDK have propagation limitations in the current version?

Do not patch around this by manually logging identical `traceId` strings everywhere; trace propagation should be managed by the tracer/observation context to preserve parent-child links and accurate sampling.

## 10. Observations in Spring AI

Spring AI builds its observability features on top of Spring/Micrometer mechanisms. With proper configuration, observations can be captured at levels such as `ChatClient`, `ChatModel`, vector store, embedding model, advisors, and tool calling. **Exact names, attributes, and support coverage depend on the Spring AI version, model provider, and configuration.**

According to current Spring AI documentation, common observations include:

| Operation layer | Commonly seen observation name | Purpose |
|---|---|---|
| `ChatClient` | `spring.ai.chat.client` | Observes client calls, including the advisor chain when present. |
| `ChatModel` | `gen_ai.client.operation` | Observes model calls and provider-supplied metadata/usage. |
| Tool calling | `spring.ai.tool` | Observes tool invocations, durations, and tool definition details. |
| Vector store / embedding | Names per component/version convention | Observes search or embedding generation operations when supported. |
| Custom RAG/evaluation | Team-defined `app.ai.rag.*`, `app.ai.evaluation.*` | Fills domain-specific measurement gaps. |

The `app.ai.*` names are **not built-in**. When creating new observations, avoid double-instrumenting the exact segment already observed by Spring AI if doing so would double-count in the same metric. If you want an overarching workflow observation, give it a distinct name and define its outer boundary clearly.

### 10.1. Wrapping `ChatClient` in a Business-Level Observation

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;

public final class ObservedAssistant {

    private final ChatClient chatClient;
    private final ObservationRegistry registry;

    public ObservedAssistant(
        ChatClient chatClient,
        ObservationRegistry registry
    ) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    public String answer(String question) {
        return Observation
            .createNotStarted("app.ai.assistant.request", registry)
            .lowCardinalityKeyValue("feature", "policy-qa")
            .observe(() -> chatClient.prompt()
                .user(question)
                .call()
                .content());
    }
}
```

This is an observation **wrapping one application processing turn**. If `ChatClient`/`ChatModel` has appropriate instrumentation and context propagates properly, child operations can be linked in the trace. However, the snippet above **only calls the model**—it does not implement retrieval, tool authorization, evaluators, or source verification; do not treat it as a complete RAG example.

### 10.2. Observing Multiple Stages in RAG

A typical flow has these milestones:

```mermaid
flowchart TD
    Q["app.ai.assistant.request"] --> R["app.ai.rag.retrieval (custom if needed)"]
    Q --> P["Prompt / advisor processing"]
    Q --> M["spring.ai.chat.client"]
    M --> C["gen_ai.client.operation"]
    M --> T["spring.ai.tool (when calling a tool)"]
    Q --> E["app.ai.quality.evaluation (custom)"]
    E --> A["Response + evaluation record"]
```

**Conceptual diagram:** not every provider or configuration creates spans with these exact relationships. In a real application, an `Advisor` may execute retrieval inside the `ChatClient` scope; in that case retrieval would appear as a different child branch. Open a real trace to verify rather than treating this diagram as an internal Spring AI guarantee.

### 10.3. What Should You Let Spring AI Measure Out of the Box?

Prefer using the framework's default observations for what it already measures:

- Duration of model and tool calls.
- Model/provider metadata and usage (when available).
- Tracing context across instrumented components.

Create custom observations when needed to:

- Verify whether RAG retrieval covers required facets.
- Measure JSON Schema validation, fact checking, or business-rule gate steps.
- Measure an entire task from input to verified business outcome.
- Separate **evaluation execution status** from **quality verdict**.
- Reconcile the final answer with tool/backend outcomes.

## 11. Adding Observations for Retrieval and Evaluation

A RAG check may need to observe two distinct operations:

1. **Retrieval:** locate context and filter by authorization/version.
2. **Evaluation:** compare the answer against the question, sources, and rubric to determine relevance/groundedness.

Example:

```java
List<String> documents = Observation
    .createNotStarted("app.ai.rag.retrieval", registry)
    .lowCardinalityKeyValue("feature", "policy-qa")
    .observe(() -> retrieveAuthorizedDocuments(question));

String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();

EvaluationVerdict verdict = Observation
    .createNotStarted("app.ai.quality.evaluation", registry)
    .lowCardinalityKeyValue("criterion", "groundedness")
    .observe(() -> evaluateGroundedness(question, documents, answer));
```

`retrieveAuthorizedDocuments(...)`, `evaluateGroundedness(...)`, and `EvaluationVerdict` are custom-defined application code/types. In a real application, the query and documents must not be sent to the model if the user lacks authorization; verify sources before generating the answer.

**Do not confuse signals:** two observations completing normally do not say that retrieval had sufficient information or that groundedness passed. Store a separate evaluation result:

```json
{
  "caseId": "rag-014",
  "criterion": "groundedness",
  "evaluationExecution": "SUCCESS",
  "qualityVerdict": "FAIL",
  "unsupportedClaimCount": 2,
  "promptVersion": "support-v4",
  "pipelineVersion": "rag-v3",
  "traceId": "trace-014"
}
```

This schema is only an **illustrative custom evaluation result**. Do not put unique `caseId` and `traceId` values into metric labels; use an evaluation store/logs/traces with appropriate access controls.

## 12. Observations and Latency, Token, and Cost Metrics

### 12.1. Latency: Measuring Exact Boundaries

An Observation wrapping `ChatClient.call()` can measure time until a synchronous call returns. With streaming, distinguish:

- **Time to first token (TTFT):** time until the first token/chunk arrives.
- **Total generation time:** time until the stream actually completes.
- **End-to-end latency:** from receiving the request to completing the response per the API contract.
- **Tool duration:** tool execution time, which may include multiple retries.
- **Evaluation duration:** time to grade content if run before responding.

When measuring streaming, **stream completion time differs from when the Publisher/Flux object is returned**. Wrapping the stream-creation call in an observation does not automatically guarantee measuring the entire time the user receives data; instrumentation must be configured at subscribe/termination time according to reactive semantics.

### 12.2. Do Not Sum Per-Span p95 Values

Suppose retrieval p95 is 400 ms and generation p95 is 1,800 ms. You cannot conclude end-to-end p95 is 2,200 ms. Those percentiles may come from **different requests**, and stages may overlap. Observe total duration per request to compute end-to-end p95.

### 12.3. Token Usage and Estimated Cost

ChatModel providers may return usage with input/output tokens; Spring AI may emit related metrics depending on version and provider, such as `gen_ai.client.token.usage` in the reference documentation. Not every provider or call returns complete usage, especially in streaming scenarios or with some external components.

Simple estimate when reliable per-token pricing is available:

\[
\operatorname{ModelCost}
= \frac{T_{\mathrm{input}}\times P_{\mathrm{input}}
+T_{\mathrm{output}}\times P_{\mathrm{output}}}
{10^{6}}
\]

Where price `P` is assumed quoted per **1 million tokens** respectively, and `T` is the measured token count. Actual billing may also involve cached tokens, tiered pricing, tool charges, embeddings, rerankers, evaluation judges, and special token types. Therefore attach pricing/currency and effective date; never infer cost solely from Observation duration.

### 12.4. Cost per Resolved Task

When a system asks clarifying questions or retries frequently, low cost/request is not necessarily good. You can use:

\[
\operatorname{CostPerResolvedTask}
= \frac{\text{total cost of related turns}}
{\text{number of validly resolved tasks}}
\]

Completion must be grounded in task-success criteria or an authoritative backend, **not merely whether `Observation.stop()` ran**. If the denominator is 0, report `N/A`.

## 13. Handling Errors Properly: Error, Outcome, and Domain Events

A sound architecture distinguishes:

| Signal | Example | Where to record? |
|---|---|---|
| **Technical exception** | Model request timeout, parser throws an exception. | `observation.error(ex)`, access-controlled error log, technical error metric. |
| **Failing quality result** | Fact checker runs cleanly but grades `FAIL`. | Evaluation record, separate verdict metric, optionally an outcome attribute. |
| **Valid business rejection** | Order ineligible for refund. | Verified backend status/domain event; do not automatically treat as an exception. |
| **In-progress result** | Tool returns `QUEUED` or `IN_PROGRESS`. | Tool outcome/status, operation ID; do not claim completed. |
| **Unknown state** | Timeout after submitting a transaction. | UNKNOWN + reconciliation lookup flow; do not default to SUCCESS/FAILURE. |

An error-free span only tells you code did not throw an exception along the instrumented path. When evaluating **tool-result consistency**, cross-check actual status from the tool/backend; measuring tool call duration does not prove the transaction outcome.

### 13.1. Example: Investigating a Mismatch

```text
Observation "spring.ai.tool" :
  duration = 120 ms
  technical_error = false

Backend tool result:
  status = FAILED
  reason = BOOKING_ALREADY_STARTED

Assistant:
  "I have successfully cancelled booking BK-102."

Evaluation:
  tool_result_consistency = FAIL
  task_success = false
```

Looking only at the 120 ms observation duration reveals no error. Adding business metrics/verdicts is mandatory for this problem.

## 14. Testing the Observation Lifecycle

Not every lesson verification step requires running a full tracing stack. You can test **handler lifecycle callbacks** and **instrumented method outputs** separately, then use integration tests to verify exporters/backends.

### 14.1. Invariants to Verify

1. Every valid instrumented turn must have matching `start` and `stop`, even when throwing an exception.
2. Opened scopes must be closed and must not leak current context.
3. Exceptions must be reported via `error(ex)`, whereas failing business verdicts are a separate label.
4. Low-cardinality tags must belong to a bounded value set and contain no user IDs.
5. When tracing is enabled, nested observations must form the designed parent-child hierarchy.
6. For executors/reactive flows, correlation must survive across asynchronous boundaries properly.
7. If outputs are filtered/sampled, tests must recognize this as **observability configuration**, not conclude the request never ran.
8. Do not emit a "success" business event merely because an observation stopped.

### 14.2. Example Test Using a Callback-Recording Handler

In unit tests, you can register a test handler on the registry to record callbacks. The illustrative snippet below uses the Micrometer Observation API:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.atomic.AtomicInteger;

ObservationRegistry registry = ObservationRegistry.create();
AtomicInteger starts = new AtomicInteger();
AtomicInteger stops = new AtomicInteger();

registry.observationConfig().observationHandler(
    new ObservationHandler<Observation.Context>() {
        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }

        @Override
        public void onStart(Observation.Context context) {
            starts.incrementAndGet();
        }

        @Override
        public void onStop(Observation.Context context) {
            stops.incrementAndGet();
        }
    }
);

Observation.createNotStarted("app.ai.test.operation", registry)
    .observe(() -> {
        // Work to observe in the test case.
    });

assert starts.get() == 1;
assert stops.get() == 1;
```

This is a **lifecycle verification example**, not a full tracing integration test; in real tests prefer JUnit assertions over Java `assert` (which can be disabled unless `-ea` is passed), and verify signatures against the pinned Micrometer version. To test error handling, invoke a lambda that throws an exception, verify the handler receives the error, and confirm `stop` is still called.

### 14.3. Test Error Cases Too

```text
Case A: Normal -> start=1, stop=1, error=0
Case B: Exception -> start=1, stop=1, error=1
Case C: Scope nesting -> current context is restored
Case D: Cross-thread -> trace correlation is propagated properly
Case E: Invalid tag -> do not emit raw userId into metrics
Case F: Evaluation returns FAIL -> technical execution is still success
```

Do not rely on a single unit test to claim all metrics/traces export properly. Test `ObservationRegistry` handlers, `MeterRegistry`, tracer, exporter, and backend configuration separately.

## 15. Observing Regressions Across Prompt/Model/Pipeline Versions

Example on the same set of 100 RAG cases:

| Hypothetical metric | Prompt A | Prompt B | Preliminary conclusion |
|---|---:|---:|---|
| p95 end-to-end latency | 1.7 s | 2.6 s | B is slower. |
| p95 ChatModel duration | 1.2 s | 2.0 s | Investigate the model stage. |
| Average input tokens | 2,100 | 4,900 | B's prompt/context is longer. |
| Groundedness pass rate | 94% | 87% | B degraded in source faithfulness. |
| Technical error rate | 1% | 1% | Technical errors are unchanged. |
| Estimated cost/request | 0.6 units | 1.0 units | B is more expensive. |

**Where does Observation help?** It shows how long the model and evaluation stages took and links the spans together. **Where does Evaluation help?** It identifies which claims are unsupported by the context. Final conclusions must compare both, rather than inferring quality solely from latency.

### 15.1. Investigation Workflow

1. Confirm identical dataset, corpus snapshot, model/provider settings, and grading rubric.
2. Inspect metrics by version: p95 latency, token usage, timeouts, evaluator errors.
3. Open traces of slow requests and quality-degraded cases.
4. Check parent/child observations and timings, avoiding double-counting durations.
5. Read redacted logs to inspect top-k, context length, model parameters, and tool errors.
6. Cross-check evaluation cases and authoritative sources to see which claims failed.
7. Make one verifiable change, rerun, and ensure no quality gates are violated.

Do not conclude "increased input tokens are the sole cause" merely because two numbers move together. Control for confounding factors such as model, load, provider response time, retries, and retrieval behavior.

## 16. Common Design Mistakes

1. **Assuming `createNotStarted` already started measuring:** forgetting `start()` or `observe(...)`.
2. **Closing only the scope and forgetting stop:** timers/spans never finish cleanly.
3. **Stopping before work finishes:** artificially short durations, especially with async/streaming.
4. **Failing to report exceptions via `error(ex)`:** telemetry misses failure signals even though code threw an exception.
5. **Treating every business rejection as an exception:** distorts the technical error rate.
6. **Assuming handlers are always present:** creating observations without exporter/tracer/metrics configuration.
7. **Passing `userId`/`traceId` as low-cardinality tags:** causes metric cardinality explosion and privacy risks.
8. **Overusing raw prompts/context in spans:** risks leaking PII, secrets, or internal documents.
9. **Assuming scope automatically propagates across all threads:** produces fragmented spans and lost correlation.
10. **Double-instrumenting built-in observations:** double counts and creates misleading overlapping durations.
11. **Confusing observation success with quality PASS:** the evaluator ran cleanly, yet the answer can still be wrong.
12. **Confusing a tool span OK with transaction SUCCEEDED:** tool status may be `FAILED` or `QUEUED`.
13. **Summing per-step p95 values:** percentiles do not add linearly and steps may run in parallel.
14. **Using a metric as the business source of truth:** a separate verified state/business event is required.
15. **Not versioning pipelines/rubrics:** makes accurate regression comparisons impossible.
16. **Treating a missing trace as no request occurred:** sampling, exporter issues, or broken propagation can drop data.

## 17. Practice Exercise

A team is instrumenting a Spring AI application:

```java
Observation observation = Observation
    .createNotStarted("app.ai.answer", registry)
    .lowCardinalityKeyValue("userId", "user-782");

try (Observation.Scope scope = observation.openScope()) {
    String answer = chatClient.prompt()
        .user(question)
        .call()
        .content();
    return answer;
}
```

They report that the dashboard has no reliable processing times, traces break apart after adding `CompletableFuture`, and some business failures are counted as "model call success".

### Questions

1. Identify at least **three bugs** in the instrumentation above.
2. Rewrite it with the proper lifecycle: `start()`, `openScope()`, `error()` handling, and `stop()`.
3. Propose an appropriate low-cardinality key-value to replace `userId`.
4. Explain why adding `CompletableFuture` can lose the parent trace, and what principle should be used to fix it.
5. If a tool returns `FAILED` without throwing an exception, which signals should be recorded?
6. Name two metrics for quality evaluation and two metrics for performance/cost.

### Suggested Answers

**Main bugs:** the observation was never `start()`ed; `stop()` is never called; `userId` has very high cardinality and is sensitive, so it must not be a low-cardinality tag; scope does not automatically propagate across all executors; business outcomes and technical outcomes are not separated.

Fixed pattern:

```java
Observation observation = Observation
    .createNotStarted("app.ai.answer", registry)
    .lowCardinalityKeyValue("feature", "customer-support")
    .start();

try (Observation.Scope scope = observation.openScope()) {
    return chatClient.prompt().user(question).call().content();
}
catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
}
finally {
    observation.stop();
}
```

When using `CompletableFuture`, use a context propagation mechanism compatible with your executor or Reactor/tracing runtime. Do not expect the parent thread's `ThreadLocal` to reach worker threads automatically.

If a tool returns `FAILED`, record the **tool outcome** and **verified business outcome** in logs/metrics or evaluation records; do not necessarily call `observation.error()` if that is a normal business result under the contract. Check whether the final answer accurately reflects `FAILED`.

**Quality metrics:** groundedness pass rate, false-success claim rate. **Performance/cost metrics:** end-to-end p95 latency, tokens or estimated cost per resolved task. Every metric needs a clear unit, denominator, and scope; all numbers used in this lesson are illustrative only.

## 18. Key Takeaways

**Observation** is an instrumentation unit with an explicit lifecycle: **create → start → open scope → record event/error → close scope → stop**. `ObservationRegistry` together with handlers/conventions determines how that data turns into metrics, spans, or other signals. Scope manages the **current active context**, while start/stop manages the **activity lifecycle**. In Spring AI, combine framework default observations with custom observations for RAG, evaluation, and business logic, always separating **technical success**, **quality verdict**, and **verified task outcome**. When analyzing prompt/model/pipeline versions, use metrics to spot trends, traces to locate stages, logs for details, and authoritative business sources to determine true outcomes.

### References

- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): `ObservationRegistry`, handlers, and lifecycle.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): `start()`, `stop()`, `event()`, `error()`, and `Scope`.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing ChatClient, ChatModel, tool calling, and AI components.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): building application-level AI calls.
- [Spring Boot — Actuator Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): integrating Micrometer Observation in Spring applications.
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/): propagating context across execution boundaries.
