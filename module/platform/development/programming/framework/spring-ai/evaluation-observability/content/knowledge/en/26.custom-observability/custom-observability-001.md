# Creating Observations for an Entire Business Task

> **Chapter:** Custom Observability
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows. Also measure metrics, traces, cost, and latency to identify causes of quality degradation across prompt, model, and pipeline versions.
>
> **Technical context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Detailed APIs may vary depending on actual dependencies/BOM; the examples below use the Micrometer Observation API and should be verified against the version managed by your project.

## 1. Why Do We Need Observations at the Business-Task Level?

A RAG Q&A request may pass through many components:

1. Receive the question and determine the workflow.
2. Load conversation history and build the prompt.
3. Generate an embedding for the query.
4. Search for documents in the VectorStore.
5. Filter, rerank, and assemble the context.
6. Call the ChatModel to generate an answer.
7. Invoke one or more tools.
8. Read the tool results and call the model again.
9. Check citations, factuality, or policy.
10. Return the response to the client.

Spring AI and its integrations can create observations for instrumented model, embedding, vector store, or tool calls. Those observations answer questions such as “How long did the ChatModel call take?” or “Did the VectorStore operation fail?”.

However, operators also need to know **how the entire task of answering this question unfolded**:

- Which workflow was executed?
- Where did the task start and end?
- What was the total time the user waited?
- How many retrievals, model calls, tool calls, and retries occurred?
- At which stage did an error happen?
- Did the task complete, get rejected, time out, or fail?
- Are the child stages correlated with the same business request?

This is why we need an Observation wrapping the **business boundary**. The task-level observation acts as the parent; observations at the framework/model/retrieval/tool layer become child operations when context is propagated properly.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a business-task-level Observation from observations of individual model/tool operations.
2. Choose the start and end boundaries for a business task.
3. Create custom Observations using `ObservationRegistry`.
4. Organize parent/child observations for RAG and tool calling.
5. Name observations and control low-cardinality tags.
6. Distinguish metric dimensions from trace-only attributes.
7. Record exceptions, timeouts, and business outcomes.
8. Propagate observation context across executors, async, and reactive flows.
9. Integrate custom observations with Spring AI instrumentation.
10. Test the observation lifecycle and detect lost context.
11. Avoid duplicate spans, high-cardinality metrics, and data leaks.
12. Use traces to investigate a business task across multiple components.

## 2. How Do Observation, Metric, Span, and Trace Differ?

These concepts are related, not synonymous.

| Concept | Role | Example |
|---|---|---|
| Observation | Micrometer's abstraction for recording an operation | app.ai.business.task |
| ObservationRegistry | Registry coordinating lifecycle, handlers, filters, and conventions | Registry configured by Spring Boot |
| Observation.Context | Context holding metadata and state of the operation | Workflow, error, key-values |
| ObservationHandler | Component receiving lifecycle callbacks | Meter handler, tracing handler |
| Meter/metric | Aggregated measurements over time | Count, duration, error rate |
| Span | A timed operation within a distributed trace | Business task or model call |
| Trace | Tree/structure of related spans | A RAG request covering retrieval, model, and tools |

Micrometer Observation is a unified instrumentation layer. Handlers decide where and in what form an observation is exported. When a tracing handler is present, an Observation can produce a span. When a meter handler is present, the observation can contribute to timers/counters.

Not every Observation automatically becomes a span or metric. That depends on the handlers, registry, and application configuration.

### Example Structure

~~~text
Trace: support-answer request
└── app.ai.business.task
    ├── app.ai.history.load
    ├── app.ai.rag.retrieve
    │   ├── embedding operation
    │   └── vector store operation
    ├── chat model operation
    ├── app.ai.tool.workflow
    │   ├── tool execution
    │   └── chat model operation
    └── app.ai.answer.validate
~~~

This is a conceptual structure. The actual child span names are determined by Spring AI, provider integrations, and custom instrumentation.

## 3. Choosing the Right Business-Task Boundary

A business Observation should cover a unit of work that a product owner or operator understands.

Examples:
- answer_support_question: handle a support question.
- resolve_order_status: look up order status.
- summarize_policy_document: summarize a policy document.
- evaluate_rag_case: run an offline evaluation case.
- execute_refund_workflow: execute a refund workflow with tool side effects.

### Start Point

Start when the application accepts responsibility for the task, typically at the application service/use-case boundary after the request context has been determined.

### End Point

End when:
- the response has been generated;
- the workflow completes;
- the workflow is rejected by policy;
- an unrecoverable error is returned;
- a timeout/deadline terminates the task.

If a task has a background continuation after the HTTP response has been returned, decide whether that is a separate task with a correlation/link back to the original request, or still a single long trace. Do not keep an HTTP span open for minutes just because a post-processing job is still running.

### Keeping the Unit of Observation Stable

One business task ID should represent one business execution. Retries of the same task can be separate attempts/child operations, without creating a new business task if the semantics have not changed.

## 4. Designing a Taxonomy for Custom Observations

Observation names must be stable, structured, and free of dynamic data.

Examples:

| Observation name | Boundary |
|---|---|
| app.ai.business.task | Entire AI business task |
| app.ai.prompt.prepare | Prompt/history preparation |
| app.ai.rag.retrieve | Retrieval pipeline |
| app.ai.rag.context.assemble | Context assembly |
| app.ai.answer.validate | Answer validation |
| app.ai.tool.workflow | A business-level tool orchestration step |
| app.ai.evaluation.case | An offline evaluation case |

Do not name them like:
- answer_for_customer_123;
- retrieve_policy_2026_11_27;
- model_call_gpt_request_123.

Dynamic names increase cardinality, make metric aggregation difficult, and can leak sensitive data into telemetry.

### Distinguishing Name and Contextual Name

- Observation name is the stable technical name used for instrumentation.
- Contextual name is a more human-readable label for traces/spans if supported by the handler.

You can keep `app.ai.business.task` as the name and set the contextual name to `answer-support-question`. Do not put real user questions or user IDs into the contextual name.

## 5. Low-Cardinality and High-Cardinality Key-Values

This is a critical design decision for custom Observations.

### Low-Cardinality

Use for dimensions with a finite, stable set of values:

- workflow: support_answer, order_lookup, policy_summary;
- operation: answer, retrieve, validate;
- outcome: success, error, rejected, timeout;
- model_role: generator, judge, embedding;
- scenario: rag, tool, no_context;
- environment: dev, staging, prod.

These values are suitable as metric tags once cardinality is controlled.

### High-Cardinality

Use for identifying data that aids trace investigation, when policy allows:

- evaluation.run_id;
- case.reference;
- correlation.reference;
- prompt.revision;
- corpus.revision.

High-cardinality values can be helpful on traces but should not be exported as unbounded metric labels.

### Do Not Put Sensitive Data into Telemetry

Do not attach:
- raw user prompts;
- emails, phone numbers, account IDs;
- access tokens, API keys, session cookies;
- tool arguments containing personal data;
- full retrieved document content;
- raw model responses.

If you need to link to a business record, use a policy-approved opaque reference and keep the original data in a system with dedicated access control and retention.

## 6. Creating Observations with ObservationRegistry

Spring Boot can provide an `ObservationRegistry` configured alongside Actuator/Micrometer. Inject this registry into your application service.

Minimal example:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class BusinessTaskObserver {

    private final ObservationRegistry observationRegistry;

    public BusinessTaskObserver(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public <T> T observe(
            String workflow,
            String operation,
            java.util.function.Supplier<T> work) {

        Observation observation = Observation
                .createNotStarted("app.ai.business.task", observationRegistry)
                .contextualName("ai-business-task")
                .lowCardinalityKeyValue("workflow", workflow)
                .lowCardinalityKeyValue("operation", operation);

        return observation.observe(work);
    }
}
~~~

`Observation.createNotStarted(...)` creates an observation attached to the registry. Key-values are declared before starting. `observe(...)` manages the start/scope/stop lifecycle around the supplier and lets exceptions pass through the lifecycle so handlers record errors.

### Important Rules

- Use the Spring-managed registry in the application.
- Do not create `ObservationRegistry.create()` per request.
- Do not call `start()` and forget `stop()`.
- Do not open a scope and forget to close it.
- Do not use a low-cardinality tag to hold a request ID.
- Do not create dynamic observation names per user/case.

For void tasks, you can use the overload accepting a `Runnable` if supported by your Micrometer version, or return a simple value from a supplier.

## 7. Wrapping an Entire Business Use Case with One Observation

The following example illustrates an application service that handles support questions using RAG.

### File SupportAnswerService.java

~~~java
package com.example.ai.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

@Service
public class SupportAnswerService {

    private final ObservationRegistry registry;
    private final PolicyRetriever policyRetriever;
    private final ChatClient chatClient;

    public SupportAnswerService(
            ObservationRegistry registry,
            PolicyRetriever policyRetriever,
            ChatClient.Builder chatClientBuilder) {
        this.registry = registry;
        this.policyRetriever = policyRetriever;
        this.chatClient = chatClientBuilder.build();
    }

    public String answer(String question) {
        Observation businessTask = Observation
                .createNotStarted("app.ai.business.task", registry)
                .contextualName("answer-support-question")
                .lowCardinalityKeyValue("workflow", "support_answer")
                .lowCardinalityKeyValue("operation", "answer")
                .lowCardinalityKeyValue("scenario", "rag");

        return businessTask.observe(() -> {
            List<Document> documents = Observation
                    .createNotStarted("app.ai.rag.retrieve", registry)
                    .contextualName("retrieve-policy-context")
                    .lowCardinalityKeyValue("retriever", "policy")
                    .observe(() -> policyRetriever.retrieve(question));

            String context = documents.stream()
                    .map(Document::getText)
                    .reduce("", (left, right) -> left + "\n" + right);

            return Observation
                    .createNotStarted("app.ai.answer.generate", registry)
                    .contextualName("generate-support-answer")
                    .lowCardinalityKeyValue("model_role", "generator")
                    .observe(() -> chatClient.prompt()
                            .system("""
                                Answer based on the provided context.
                                If the context is insufficient, clearly state the limitation.
                                """)
                            .user(user -> user.text("""
                                Question:
                                {question}

                                Context:
                                {context}
                                """)
                                .param("question", question)
                                .param("context", context))
                            .call()
                            .content());
        });
    }
}
~~~

`PolicyRetriever` is a project-specific abstraction, not a built-in class. The snippet omits detailed prompt/context handling to keep the observation boundaries clear.

When the business observation is active in scope, child observations created within the same execution can inherit the parent context via the tracing handler. If an asynchronous boundary does not propagate context, the child span can become a new root or a separate trace; verify this in the context propagation section.

Spring AI may already instrument `ChatClient`/`ChatModel`/`VectorStore`. Do not wrap the exact same operation in a duplicate custom span just to measure duration again. Create a business parent and keep the built-in instrumentation at the component layer.

## 8. Creating Child Observations for Each Stage

A business task often has multiple stages. Create child observations only for stages that have operational meaning or need separate analysis.

Example:

~~~java
List<Document> documents = Observation
        .createNotStarted("app.ai.rag.retrieve", registry)
        .lowCardinalityKeyValue("retriever", "policy")
        .observe(() -> retriever.retrieve(question));

String answer = Observation
        .createNotStarted("app.ai.answer.generate", registry)
        .lowCardinalityKeyValue("model_role", "generator")
        .observe(() -> generateAnswer(question, documents));

ValidationResult validation = Observation
        .createNotStarted("app.ai.answer.validate", registry)
        .lowCardinalityKeyValue("validator", "fact_check")
        .observe(() -> validator.validate(answer, documents));
~~~

There is no need to create spans for every string concatenation or getter. Too many spans bloat traces, increase export cost, and make it harder for operators to spot important stages.

### Choosing Child Spans Based on Operational Questions

Create an observation when you need to answer:
- Can this stage be slow or fail independently?
- Does it have its own retries?
- Does it use a separate dependency/provider?
- Do we need duration/count metrics by workflow?
- Is there a security boundary or side effect requiring an audit trail?

## 9. Observations for a RAG Workflow

A RAG task may include the following custom stages:

| Stage | Useful attributes |
|---|---|
| Query preparation | query_mode, language |
| Embedding | model role, provider, result |
| Vector retrieval | store type, search mode, top-k bucket |
| Filtering | filter policy, candidate count bucket |
| Reranking | reranker role, candidate count bucket |
| Context assembly | chunk count bucket, token budget bucket |
| Answer generation | model role, prompt revision |
| Grounding validation | validator role, outcome |

### Example Trace

~~~text
app.ai.business.task
  ├── app.ai.prompt.prepare
  ├── app.ai.rag.retrieve
  │     ├── Spring AI embedding observation
  │     └── Spring AI vector-store observation
  ├── app.ai.rag.context.assemble
  ├── Spring AI chat-model observation
  └── app.ai.answer.validate
~~~

Do not put raw queries, document text, or embedding vectors into span attributes. If you need to investigate a specific case, use an opaque reference to a protected evaluation artifact.

## 10. Observations for Tool Calling and Multi-Step Workflows

Tool calling can produce side effects. You need visibility into:
- which business request initiated the tool workflow;
- which tool was selected;
- whether tool execution succeeded or failed;
- whether retries occurred;
- whether the tool output was used to generate the answer;
- what terminal state the workflow reached.

Do not record raw tool arguments if they contain sensitive data. Use the tool name/schema revision and a bounded outcome classification.

### Example

~~~java
public OrderStatus lookupOrder(String orderReference) {
    Observation observation = Observation
            .createNotStarted("app.ai.tool.workflow", registry)
            .contextualName("lookup-order")
            .lowCardinalityKeyValue("workflow", "order_lookup")
            .lowCardinalityKeyValue("tool", "order_status");

    return observation.observe(() -> orderTool.lookup(orderReference));
}
~~~

If `orderReference` is a sensitive identifier, do not place it in low- or high-cardinality attributes. A business audit system can store references under a separate policy.

### Tool Loop

A tool loop may call the model multiple times. The business observation should wrap the entire loop; each model call and tool execution becomes a corresponding child operation. Total business duration will include waiting across all calls, orchestration, and retries.

## 11. Recording Business Outcomes and Exceptions

The Observation lifecycle records an error when an operation throws an exception through `observe(...)`. This is useful for exception metrics/traces, but not every unsuccessful business result is an exception.

Examples:
- the user lacks permission;
- the context has no relevant documents;
- the model intentionally abstains;
- validation rejects the answer;
- a tool returns a not-found status.

These may all be valid business outcomes. Distinguish them clearly:
- success: workflow completed normally;
- rejected: rejected by policy;
- abstained: insufficient evidence;
- not_found: no data available;
- error: execution exception;
- timeout: deadline exceeded.

Use a dedicated counter or a custom context/handler to record business outcomes. Do not turn every `rejected` or `abstained` result into an exception just to get an error metric.

### Error Classification

Use low-cardinality error categories:
- provider_timeout;
- rate_limited;
- retrieval_unavailable;
- tool_validation;
- tool_execution;
- judge_failure;
- unexpected.

Do not use exception messages as metric tags. Messages can contain URLs, queries, IDs, or user-supplied data.

## 12. Business-Task Timing and Stage Durations

The parent observation duration measures the total task time across the boundary. Child observations measure individual stage durations.

Example:

| Observation | Duration |
|---|---:|
| Business task | 1,850 ms |
| Prompt preparation | 20 ms |
| RAG retrieval | 180 ms |
| ChatModel call 1 | 950 ms |
| Tool execution | 250 ms |
| ChatModel call 2 | 430 ms |
| Answer validation | 120 ms |

The sum of child durations does not necessarily equal the parent duration:
- there is uninstrumented orchestration and serialization;
- spans may overlap when running in parallel;
- queue/scheduler delays may lie outside child operations;
- the parent includes overhead and wait time.

Do not add parent duration and child durations together when computing total latency. The parent already includes the child durations within its execution boundary.

## 13. Context Propagation Across Executors and Thread Pools

An observation scope is typically tied to the current execution context. When code switches to another thread, `ThreadLocal` context is not automatically propagated across every executor.

Common consequences:
- the business parent finishes on the request thread;
- the child model/tool operation runs on a worker thread without a parent;
- the trace splits into a new root;
- correlation between logs and spans is lost.

Spring Framework provides `ContextPropagatingTaskDecorator` in versions supporting Micrometer context propagation. You can use it when configuring executors.

### Configuration Example

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AiExecutorConfiguration {

    @Bean
    ThreadPoolTaskExecutor aiTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("ai-worker-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

Verify that the `context-propagation` dependency is on the classpath and that the executor is actually used by the workflow. Declaring a decorator bean without attaching it to the executor will not enable propagation.

`ContextPropagatingTaskDecorator` has overhead; it is appropriate for tasks that need observation/logging context propagated. Do not spawn millions of tiny tasks through the decorator without measuring overhead.

## 14. Context Propagation in CompletableFuture

If using `CompletableFuture`, submit tasks through an executor configured with context propagation.

~~~java
CompletableFuture<Answer> future =
        CompletableFuture.supplyAsync(
                () -> answerService.answer(question),
                aiTaskExecutor);
~~~

Avoid:
- calling `CompletableFuture.supplyAsync(...)` without an executor and assuming context will propagate automatically;
- manually creating threads inside a service;
- keeping an Observation scope open across an unmanaged asynchronous boundary;
- closing the parent observation immediately after submitting a task while the business task is still running.

If a business operation is truly asynchronous, the parent lifecycle must span the actual work duration. Use appropriate async orchestration, or create a separate observation for the background task and link it to the request via correlation/trace links if supported by your tracing backend.

## 15. Reactive Flows: Do Not Stop an Observation Before Subscription Completes

A common mistake is calling `observation.observe(() -> mono/flux)`. The supplier only returns the publisher very quickly; the observation lifecycle can finish before the publisher is subscribed to and processed.

For reactive stacks:
- use the Observation/Reactor integration supported by Spring Boot/Spring;
- ensure context is propagated through Reactor Context;
- use instrumentation supporting reactive lifecycles rather than wrapping a publisher in synchronous `observe`;
- place the observation boundary around subscription/terminal signals;
- verify that cancellation, error, and completion all close the lifecycle properly.

Do not call `subscribe()` inside a service just to start an observation. Manual subscription usually breaks control flow, error handling, and request context.

### Three Terminal Signals to Distinguish

| Signal | Meaning |
|---|---|
| onComplete | Publisher completed normally |
| onError | Publisher terminated with an error |
| cancel | Subscriber cancelled before completion |

A client-cancelled request is still a meaningful operational event. If you need a separate cancellation metric, record a low-cardinality outcome using your reactive instrumentation's mechanism.

## 16. ObservationConvention for Standardizing Metadata

When you have many use cases, letting each service define its own names and tags leads to an inconsistent taxonomy. `ObservationConvention` allows standardizing:
- observation name;
- contextual name;
- low-cardinality key-values;
- high-cardinality key-values;
- conditions under which the convention applies to a context.

A convention is appropriate when:
- multiple modules share a business observation type;
- naming/tags must follow a common schema;
- you need to enforce an allowed set of tags;
- you want to separate metadata policy from business logic.

For a few simple observations, creating them directly with `Observation.createNotStarted(...)` is usually easier to read. Do not build a complex convention framework when you only have one use case.

### Convention Guidelines

- Fixed, namespaced names.
- Low-cardinality values from enums or closed mappings.
- Do not automatically dump every request field into attributes.
- Add high-cardinality values only when there is a clear trace use case.
- Version the convention if metric/tag semantics change.

## 17. ObservationHandler, ObservationFilter, and ObservationPredicate

`ObservationRegistry` allows configuring lifecycle handlers and extension points.

| Extension | Role |
|---|---|
| ObservationHandler | Receives start/error/stop/scope events and exports data |
| ObservationFilter | Transforms or enriches context before further processing |
| ObservationPredicate | Decides whether an observation is created/recorded |
| ObservationConvention | Standardizes names and key-values |

In Spring Boot applications, prefer the auto-configured handlers and exporters. Only add custom handlers when there is a clear need, such as:
- counting domain-specific business outcomes;
- integrating with internal telemetry systems;
- normalizing metadata;
- testing lifecycle behavior.

Do not build a handler that makes synchronous HTTP requests in `onStop`; that can increase latency for the very request being observed. Telemetry export should use proper exporters and batching.

## 18. Integrating Custom Business Observations with Spring AI

Spring AI provides instrumentation for several framework components. When the appropriate observability configuration is enabled, operations such as `ChatClient`, `ChatModel`, `EmbeddingModel`, `VectorStore`, and tool execution can emit observations.

Custom business observations add the semantic layer that component instrumentation does not know about:
- workflow=support_answer;
- scenario=rag_tool;
- operation=resolve_request;
- business-level terminal outcome.

### Do Not Create Two Spans for the Same Operation

For example, if Spring AI already creates an observation for a `ChatModel` call, do not create an extra custom observation describing that exact same `ChatModel` call just to capture duration. Instead:
- wrap the workflow in a business parent;
- add custom child observations for orchestration stages that the framework does not instrument;
- keep Spring AI's built-in observations at the model/tool/vector store layers.

### Configuration Checklist

- Actuator/Observation infrastructure is on the classpath.
- `ObservationRegistry` is managed by Spring Boot.
- Spring AI observations are enabled according to the corresponding version and properties.
- A tracing bridge/exporter is configured if distributed traces are required.
- Context propagation is enabled for executors/reactive flows.
- Real traces are inspected to confirm parent-child relationships.

Specific observation/property names can vary across Spring AI versions. Check the reference docs matching your project's BOM instead of copying property names from another version.

## 19. Metrics from Business Observations

A business observation can provide timers/counts and low-cardinality tags to the metrics handler.

Examples of useful dimensions:

| Metric concept | Tags |
|---|---|
| Business task duration | workflow, operation, environment |
| Business task count | workflow, outcome |
| Error count | workflow, error_type |
| Retrieval duration | retriever, scenario |
| Tool duration | tool, workflow, outcome |
| Validation duration | validator, workflow |

Actual metric names depend on the registry/handler and naming convention. Inspect `MeterRegistry` or the metrics endpoint instead of assuming metric names will be identical to observation names.

### Cardinality Budget

If you have:
- 5 workflows;
- 4 operations;
- 3 environments;
- 5 outcomes;

then the maximum number of combinations across these dimensions is \(5 \times 4 \times 3 \times 5 = 300\), before counting other tags. If you add a request ID with millions of values, cardinality grows out of control.

Establish an allowlist for keys/values and review before adding new tags.

## 20. Using Traces to Investigate a Business Task

When an incident arrives saying “the policy answer took 8 seconds”, business-level traces help pinpoint the right stage.

### Investigation Workflow

1. Find the business task span by service/workflow/time window.
2. Check the total duration and terminal status.
3. Inspect child spans along the timeline.
4. Locate the stage with high duration or an exception.
5. Open the corresponding model/tool/retrieval span.
6. Cross-check provider metadata, prompt revision, and corpus/index revision.
7. Check retries, timeouts, and context propagation.
8. Link the trace with an evaluation case/report reference if permitted.

### Example

~~~text
app.ai.business.task             8.2 s
  ├── app.ai.prompt.prepare      0.1 s
  ├── app.ai.rag.retrieve        0.3 s
  ├── chat.model                 2.1 s
  ├── app.ai.tool.workflow       4.9 s
  │     ├── tool.execution       3.8 s
  │     └── chat.model           1.0 s
  └── app.ai.answer.validate     0.5 s
~~~

In this example, the tool workflow is the first place to investigate. Do not assume the model is slow simply because the overall AI request took 8.2 seconds.

## 21. Configuring Observability in Spring Boot

A baseline setup typically includes Actuator and a Micrometer registry/tracing bridge suited to your backend.

### Illustrative Dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Choose the registry/exporter matching your actual infrastructure. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <!-- If using OpenTelemetry tracing via Micrometer Tracing: -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
</dependencies>
~~~

Use Spring Boot's dependency management/BOM to select compatible versions. Do not manually pin individual Micrometer versions if the Boot BOM already manages them.

### Example Configuration

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  observations:
    key-values:
      application: support-assistant
  tracing:
    sampling:
      probability: 0.10
~~~

This is an illustrative configuration; endpoint exposure, exporters, and exact properties must follow your Boot version and deployment policy. A 10% sampling probability does not mean every business task is exported as a trace. Metrics and traces have different sampling semantics.

Do not expose actuator endpoints publicly without network/auth controls. Enable only the necessary endpoints and restrict access.

## 22. Testing Custom Observations

You can create a dedicated registry in unit tests and register a handler that records lifecycle events.

### File BusinessObservationTest.java

~~~java
package com.example.ai.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class BusinessObservationTest {

    @Test
    void recordsBusinessObservationLifecycle() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicInteger started = new AtomicInteger();
        AtomicInteger stopped = new AtomicInteger();
        AtomicReference<String> currentName = new AtomicReference<>();

        registry.observationConfig().observationHandler(
            new ObservationHandler<Observation.Context>() {
                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }

                @Override
                public void onStart(Observation.Context context) {
                    started.incrementAndGet();
                    currentName.set(context.getName());
                }

                @Override
                public void onStop(Observation.Context context) {
                    stopped.incrementAndGet();
                }
            });

        String result = Observation
            .createNotStarted("app.ai.business.task", registry)
            .lowCardinalityKeyValue("workflow", "support_answer")
            .observe(() -> "done");

        assertEquals("done", result);
        assertEquals(1, started.get());
        assertEquals(1, stopped.get());
        assertEquals("app.ai.business.task", currentName.get());
    }

    @Test
    void errorDoesNotSkipObservationStop() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicInteger errors = new AtomicInteger();
        AtomicInteger stopped = new AtomicInteger();

        registry.observationConfig().observationHandler(
            new ObservationHandler<Observation.Context>() {
                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }

                @Override
                public void onError(Observation.Context context) {
                    errors.incrementAndGet();
                }

                @Override
                public void onStop(Observation.Context context) {
                    stopped.incrementAndGet();
                }
            });

        assertThrows(IllegalStateException.class, () ->
            Observation.createNotStarted("app.ai.business.task", registry)
                .observe(() -> {
                    throw new IllegalStateException("simulated failure");
                }));

        assertEquals(1, errors.get());
        assertEquals(1, stopped.get());
    }
}
~~~

This example test verifies the basic lifecycle of the Observation API. When integrating with a real tracing exporter, write integration tests to verify trace IDs, parent spans, and context propagation. Do not rely on simple unit-test registry checks to conclude that your exporter/backend actually receives traces.

## 23. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Instrumenting only ChatModel | Cannot see overall workflow | Add a business parent |
| Creating dynamic Observation names | Metric cardinality explodes | Use a fixed naming taxonomy |
| Putting request ID in a low-cardinality tag | Metrics blow up in cardinality | Use trace attributes only when permitted |
| Putting raw prompts into spans | Data leak | Use protected references |
| Not propagating context to executors | Traces get split | Context propagation decorator |
| Wrapping Mono with synchronous observe | Observation ends before subscription | Use reactive instrumentation |
| Creating custom spans duplicating Spring AI spans | Double-counts duration | Add only missing business/stage spans |
| Forgetting to stop an observation | Span/timer never completes | Use observe or try/finally |
| Sending telemetry synchronously in a handler | Increases latency | Use exporters/batching |
| Recording every business rejection as an error | Skewed error rate | Separate business outcome from exceptions |
| Sampling too low during incident investigation | Missing traces | Tail sampling or temporary policy per infrastructure |
| Omitting version metadata | Hard to compare runs | Store prompt/model/corpus/policy revisions |

## 24. Hands-On Exercise: Instrumenting a RAG Workflow with Tools

Build a `resolve-support-request` workflow consisting of:
1. Receive the question.
2. Retrieve policy documents.
3. Generate an answer.
4. If needed, call the `order_status` tool.
5. Generate the final answer.
6. Validate factuality/citations.
7. Return the response.

### Requirements

- One parent observation `app.ai.business.task`.
- Child observations for retrieval, context assembly, validation, and the business tool workflow.
- Keep Spring AI auto-observations intact for ChatModel/EmbeddingModel/VectorStore/tool operations.
- Low-cardinality tags including `workflow`, `scenario`, `operation`, and `outcome` following an allowlist.
- Do not include raw prompts, document text, order references, or user IDs in metrics/traces.
- Distinct outcomes for `error`, `abstained`, `not_found`, and `timeout`.
- Async executor propagates context properly.
- Unit tests verify lifecycle; integration tests verify parent-child traces.

### Expected Output

~~~text
app.ai.business.task
  ├── app.ai.rag.retrieve
  ├── app.ai.rag.context.assemble
  ├── Spring AI chat model
  ├── app.ai.tool.workflow
  │     ├── Spring AI tool observation
  │     └── Spring AI chat model
  └── app.ai.answer.validate
~~~

### Completion Criteria

- A single trace shows the entire business task.
- Slow or failing stages can be identified directly.
- Metrics aggregate by workflow without containing request IDs.
- Tool side effects have appropriate trace/audit references.
- No duplicate spans exist for the same operation.
- Tests confirm that exceptions still complete the lifecycle.

## 25. Production Readiness Checklist for Custom Observations

- [ ] Business task boundary has a clear start and end.
- [ ] Observation names are fixed and namespaced.
- [ ] Parent observation properly wraps the entire workflow.
- [ ] Child observations are added only for meaningful stages.
- [ ] Spring AI built-in observations are not duplicated.
- [ ] `ObservationRegistry` is injected from the Spring container.
- [ ] Start/stop/error lifecycle is managed safely.
- [ ] Low-cardinality tags have an allowlist and budget.
- [ ] High-cardinality attributes serve only approved trace use cases.
- [ ] No raw prompts, PII, secrets, document text, or sensitive tool arguments are recorded.
- [ ] Business outcomes are separated from exceptions.
- [ ] Executors/`CompletableFuture` propagate context properly.
- [ ] Reactive lifecycles are tied to subscriptions and terminal signals.
- [ ] `ObservationConvention`/handlers are added only when clearly needed.
- [ ] Exporters do not block request threads.
- [ ] Sampling policy is understood and controlled.
- [ ] Metrics and traces are protected by access/retention policies.
- [ ] Unit tests verify start/error/stop.
- [ ] Integration tests verify parent-child traces and context propagation.
- [ ] Dashboards/trace queries exist to answer concrete operational questions.

## References

1. [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, registry, conventions, and handlers.
2. [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): propagating context across `ThreadLocal` and reactive contexts.
3. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation, tracing, metrics, and context propagation.
4. [Spring Framework — Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): observability and propagation in Spring.
5. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): built-in observations for ChatClient, models, tools, and vector stores.
6. [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): spans, context, parent-child relationships, and trace lifecycle.
7. [OpenTelemetry — Semantic Conventions for GenAI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): attributes for GenAI operations.
8. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Key Takeaway:** Component observations tell you what each model, retriever, or tool did. A Business Observation connects those operations into a task that operators can understand. Place the parent at the application boundary, propagate context across every execution boundary, keep tags low-cardinality, and protect data before exporting telemetry.
