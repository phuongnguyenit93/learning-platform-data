# Monitoring ChatClient, Advisors, EmbeddingModel, ChatModel, and VectorStore

## Why Observe Each Component of the RAG Pipeline?

A Retrieval-Augmented Generation (RAG) request traverses multiple components: the application calls `ChatClient`, advisors orchestrate retrieval and augment context, `EmbeddingModel` converts the query into a vector, `VectorStore` searches for `Document`s, and `ChatModel` generates the response. A slow or incorrect response can originate from any step. Measuring only total HTTP duration tells the operations team that a request is slow, but not whether the bottleneck is in retrieval, embedding, reranking, or model generation.

Pipeline observability combines three types of signals:

- **Metrics:** aggregated measurements over time such as request count, latency, error rate, token count, and number of retrieved `Document`s.
- **Distributed traces:** the trail of a request across multiple services and components, showing the order, duration, and parent-child relationships between steps.
- **Structured logs:** detailed events that help explain a specific situation, correlated with a trace ID when investigation is needed.

Spring AI integrates with Micrometer Observation to provide instrumentation for AI operations. Spring Boot Actuator, Micrometer, and tracing/exporter systems help collect, export, and visualize those signals. The application still needs to add observations for custom business steps such as query routing, custom advisors, query rewriting, merging, reranking, and citation generation if default instrumentation does not already separate them into independent spans.

In the **SPRING_AI_RAG** module, the goal is to trace the entire path from `ChatClient` to advisors, `EmbeddingModel`, `ChatModel`, and `VectorStore` in order to answer: which steps a request went through, how long each step took, where errors occurred, how many resources were consumed, and what sensitive data is at risk of appearing in telemetry.

## Distinguishing Metrics, Traces, and Logs

The three signals answer different operational questions.

| Signal | Question Answered | Examples |
|---|---|---|
| Metrics | How is the system performing across many requests? | p95 `ChatModel` latency, retrieval error rate, token usage |
| Traces | Where did a specific request go and how long did it take? | HTTP → RAG pipeline → `VectorStore` → `ChatModel` |
| Logs | Which specific event or error occurred, and with what diagnostic data? | Provider timeout, cache miss, invalid citation reference |

Metrics are well suited for dashboards, alerts, and trend detection. Traces help pinpoint the request causing a latency spike or a rare error. Logs provide context for investigation, but should not become a storage dump for full prompts and documents.

A trace can contain multiple spans. The parent span represents the overall RAG operation; child spans can represent retrieval, embedding, vector search, reranking, and the model call. The trace ID correlates logs and spans belonging to the same request. Do not use a trace ID as a metric label because each request generates a new value, causing unbounded cardinality growth.

## Micrometer Observation in Spring AI

Micrometer Observation provides a unified API for recording an operation. An `Observation` can be wired to handlers that produce metrics, tracing, or both. Spring AI uses this mechanism to instrument abstractions such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`, depending on the integration and version.

Common observation points:

| Component | Operation to Monitor | Useful Information |
|---|---|---|
| ChatClient | A prompt invocation or operation | Total duration, errors, advisor chain, and related model calls |
| Advisor | Retrieval, memory, query transform, or context augmentation | Advisor type, processing time, `Document` count |
| EmbeddingModel | Generating embeddings for a query or ingested content | Input count, duration, errors, and usage if provided by the provider |
| ChatModel | Generating a response | Provider/model, duration, errors, token usage, and finish reason |
| VectorStore | Adding, searching, or deleting `Document`s | Operation type, duration, result count, and backend errors |

Specific observation names, tags, and instrumentation levels may vary by Spring AI version or provider adapter. When upgrading, check the actual observations emitted in the version being used and avoid assuming every advisor automatically creates its own span.

`ChatClient` typically represents the application-layer operation; `ChatModel` represents the underlying model call. Both observations can appear together in the same trace. Do not add the duration of a parent span and a child span as if they were two independent intervals, because they overlap.

## Enabling Actuator and Micrometer

For a Spring Boot application, add Actuator and an appropriate registry to export metrics. Maven example using Spring Boot dependency management for version resolution:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

The tracing bridge and exporter dependencies depend on the chosen observability backend. If only metrics are needed, the Prometheus registry may be sufficient; if distributed tracing is required, configure a bridge and exporter compatible with your Spring Boot version. Do not declare arbitrary versions when the project already uses the Spring Boot BOM.

Actuator and sampling configuration can start as follows:

~~~properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.tracing.sampling.probability=0.1
management.metrics.distribution.percentiles-histogram.http.server.requests=true
~~~

Expose only the endpoints that are needed. In production, protect metrics endpoints with network policies, authentication, or a dedicated management port. A sampling probability of `0.1` is only an example; choose the rate based on traffic volume, investigation requirements, and cost. Tail sampling at the collector can be used if you need to prioritize keeping error traces or slow traces.

Spring Boot auto-configuration typically provides an `ObservationRegistry` and wires handlers when compatible dependencies are on the classpath. With manual configuration, ensure that components receive the same `ObservationRegistry` used by the application. If an integration constructs its own client outside auto-configuration, verify that it is connected to the registry.

## Monitoring ChatClient at the Application Layer

`ChatClient` is the common entry point for the answer-generation flow. Observing at this layer tells you how long a Q&A operation took and what status it ended with. Observations at the `ChatModel` layer show the portion of time spent specifically on the provider.

Example of wrapping an application operation with `Observation`:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.chat.client.ChatClient;

public class ObservedAnswerService {

    private final ChatClient chatClient;
    private final ObservationRegistry observationRegistry;

    public ObservedAnswerService(
            ChatClient chatClient,
            ObservationRegistry observationRegistry) {
        this.chatClient = chatClient;
        this.observationRegistry = observationRegistry;
    }

    public String answer(String question) {
        return Observation.createNotStarted(
                        "rag.answer",
                        observationRegistry)
                .lowCardinalityKeyValue("rag.operation", "answer")
                .observe(() -> chatClient.prompt()
                        .user(question)
                        .call()
                        .content());
    }
}
~~~

The observation name `rag.answer` is application-defined. It creates a span/metric at the use-case layer; `ChatClient` and `ChatModel` may create child observations if the corresponding instrumentation is enabled. Do not add the verbatim question as a tag.

If `ChatClient` is called multiple times within a single request, you can add an operation tag with a bounded set of values such as `answer`, `rewrite`, or `summarize`. Do not use a prompt template containing user data as a tag. If you want to distinguish model profiles, use a configured ID from an allowlist rather than an arbitrary value from the client.

## Monitoring Advisors and Intermediate RAG Steps

Advisors can perform many tasks: fetching conversation history, rewriting queries, invoking retrievers, merging `Document`s, reranking, and augmenting context. A single overarching `ChatClient` observation is not enough to tell which advisor caused a slowdown.

You can instrument boundaries controlled by the application. For example, wrapping a retrieval service:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class ObservedPolicyRetriever {

    private final VectorStore vectorStore;
    private final ObservationRegistry registry;

    public ObservedPolicyRetriever(
            VectorStore vectorStore,
            ObservationRegistry registry) {
        this.vectorStore = vectorStore;
        this.registry = registry;
    }

    public List<Document> search(String query, int topK) {
        return Observation.createNotStarted("rag.retrieval", registry)
                .lowCardinalityKeyValue("rag.source", "policy")
                .lowCardinalityKeyValue("rag.search.mode", "vector")
                .observe(() -> vectorStore.similaritySearch(
                        SearchRequest.builder()
                                .query(query)
                                .topK(topK)
                                .build()));
    }
}
~~~

This example uses a `VectorStore` directly to illustrate the retrieval boundary. In an application using `RetrievalAugmentationAdvisor` or `QuestionAnswerAdvisor`, place observations on the corresponding custom `DocumentRetriever`, `QueryTransformer`, `QueryExpander`, or `DocumentPostProcessor`. If a component is a Spring AI implementation, you do not need to rewrite it just to measure it; you can use a decorator or adapter wrapping the interface.

A common pattern for a post-processor:

~~~java
public List<Document> process(Query query, List<Document> documents) {
    return Observation.createNotStarted("rag.rerank", registry)
            .lowCardinalityKeyValue("rag.stage", "post-retrieval")
            .observe(() -> delegate.process(query, documents));
}
~~~

This snippet illustrates the decorator method body; `delegate` and `registry` are injected according to the application structure. Separating retrieval and rerank helps dashboards spot cases where vector search is fast but the reranker is slow, or vice versa.

For custom advisors, create an observation around the exact work of the advisor and preserve the parent-child trace within the same request context. Do not create a new span for every trivial operation with no diagnostic value; too many spans make traces hard to read and increase storage costs.

## Monitoring EmbeddingModel

`EmbeddingModel` is used during ingestion to convert content into vectors and during querying to convert questions into vectors if the application uses vector search. Distinguish between the two workloads:

- **Ingestion embedding:** typically processes large batches of documents and can run asynchronously; errors affect index freshness.
- **Query embedding:** sits on the user request path and directly impacts retrieval latency.

An observation can wrap the embedding call:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.embedding.EmbeddingModel;

public class ObservedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final ObservationRegistry registry;

    public ObservedEmbeddingService(
            EmbeddingModel embeddingModel,
            ObservationRegistry registry) {
        this.embeddingModel = embeddingModel;
        this.registry = registry;
    }

    public List<float[]> embed(List<String> texts) {
        return Observation.createNotStarted("rag.embedding", registry)
                .lowCardinalityKeyValue("rag.embedding.operation", "embed")
                .observe(() -> embeddingModel.embed(texts));
    }
}
~~~

The name `rag.embedding` is a custom observation. If `VectorStore` calls `EmbeddingModel` internally inside `similaritySearch` or `add`, the adapter's instrumentation may already cover embedding; do not wrap a synthetic embedding call that does not exist in application code. Verify the actual trace to avoid double-counting or misunderstanding the execution path.

Useful metrics include input count, batch size, latency, errors, retries, quota, and token/character usage if provided by the provider. For ingestion, also track the number of `Document`s awaiting embedding, completed batches, and index update time. For the query path, track p95 embedding latency separately to detect when the embedding provider is slowing down retrieval.

Do not record the text being embedded in metric tags or default logs. Document text may contain secrets, personal data, or tenant-owned content.

## Monitoring ChatModel

`ChatModel` is often the most expensive and highest-latency step in RAG. Observations need to help distinguish between provider wait time, rate-limit errors, timeouts, configuration errors, and response parsing errors.

Fields with diagnostic value:

- Configured provider and model profile.
- Operation type, such as `answer` or `rewrite`.
- Call duration, success/failure status, and error type.
- Input/output token usage if provided by the response/provider.
- Finish reason and structured output status.
- Retry count, timeout, and fallback model if applicable.

Usage can be obtained from `ChatResponse` metadata when the provider returns usage data. Not every provider supplies complete token usage or finish reason; when missing, record an `unavailable` status instead of guessing exact numbers. Token counts approximated with a tokenizer should be clearly marked as an estimate.

Do not measure only total `ChatModel` duration. With streaming, track time to first token, total stream completion time, and errors occurring mid-stream. A request can start streaming quickly yet take a long time to finish.

## Monitoring VectorStore

`VectorStore` can perform `add`, `similaritySearch`, and `delete` operations. These operations have different impacts:

- **Add:** ingestion and index updates; monitor batch size, embedding/indexing duration, errors, and successful `Document` count.
- **Similarity search:** query path; monitor latency, `topK`, result count, filter mode, and no-result rate.
- **Delete:** data lifecycle; monitor deleted `Document` count, errors, and time until changes are reflected in the index.

Example of wrapping similarity search:

~~~java
public List<Document> search(String query, int topK) {
    return Observation.createNotStarted("rag.vectorstore.search", registry)
            .lowCardinalityKeyValue("vectorstore.operation", "search")
            .lowCardinalityKeyValue("vectorstore.backend", "primary")
            .observe(() -> vectorStore.similaritySearch(
                    SearchRequest.builder()
                            .query(query)
                            .topK(topK)
                            .build()));
}
~~~

The observation name and tags in the example are application-defined. The Spring AI integration may already emit observations for `VectorStore`; a custom wrapper should only be used when business-level separation is needed or the adapter does not yet provide enough signals. Avoid counting the same operation twice on dashboards.

In addition to latency, monitor empty results, returned `Document` count, filter errors, timeouts, and backend health. Do not put raw queries, `Document` IDs, or filters containing private information into metric labels. You can record the count and type of filters instead of filter values.

## Designing a Trace for a RAG Request

A readable trace can have the following structure:

~~~text
HTTP POST /api/rag/answers
└── rag.answer
    ├── rag.query_transform
    ├── rag.retrieval
    │   ├── spring.ai.embedding
    │   └── spring.ai.vectorstore
    ├── rag.document_merge
    ├── rag.rerank
    ├── rag.context_format
    └── spring.ai.chat.client
        └── spring.ai.chat
~~~

Exact Spring AI span names depend on the version and integration; `rag.*` spans are custom application examples. Some vector store adapters perform embedding internally, while some applications invoke embedding separately. The trace must reflect the actual execution path—do not add fake spans just to match a diagram.

With parallel retrieval, multiple child spans can execute concurrently. The total duration of the parent span does not equal the sum of the child spans' durations. When analyzing latency, inspect the timeline and critical path to identify which branch determines completion time.

Traces should keep operationally useful attributes such as operation, provider tier, source type, search mode, and success/failure outcome. Only add model IDs or source IDs when their value set is bounded and contains no sensitive information.

## Recommended Metrics for a RAG Dashboard

An operational dashboard should be organized both by component and across the overall pipeline.

| Group | Metric | Purpose |
|---|---|---|
| ChatClient | Request count, duration, error rate | Health of the Q&A operation |
| Advisor | Duration by advisor type, `Document` count per stage | Locate slow intermediate steps |
| EmbeddingModel | Batch size, duration, errors, usage | Monitor query and ingestion embeddings |
| ChatModel | Duration, token usage, rate-limit/timeout | Monitor generation latency and cost |
| VectorStore | Search/add/delete duration, result count, errors | Health of index and retrieval |
| RAG quality | No-result rate, citation validity, evidence status | Quality of supporting evidence |
| Resource | Cache hit, queue depth, concurrency | Infrastructure pressure |

Percentiles p50, p95, and p99 are more informative than averages alone. Averages can mask a subset of very slow requests. For histograms, choose buckets aligned with SLAs and the actual latency profile of each component.

Some business metrics should be created at the application layer, such as post-rerank `Document` count, estimated context token count, invalid citation references, or `SUFFICIENT`/`PARTIAL`/`INSUFFICIENT` evidence status. Not all quality indicators are available in Spring AI's default instrumentation.

## Cardinality and Tag Selection

Metric labels must have a bounded set of values. If every question or every user produces a new tag value, the metrics backend can generate millions of time series.

**Generally suitable tags:**

- `operation`: `answer`, `rewrite`, `embed`, `search`.
- `component`: `chat-client`, `chat-model`, `vector-store`.
- `provider` or model profile from a configured allowlist.
- `source type`: `policy`, `api-reference`, `operations`.
- `search mode`: `vector`, `keyword`, `hybrid`.
- `outcome`: `success`, `error`, `timeout`.
- `cache result`: `hit`, `miss`.

**Do not use as metric tags:**

- Raw question, prompt, or completion.
- Tenant ID, user ID, email, or conversation ID.
- `Document` ID, chunk ID, or individual source URI.
- Trace ID, request ID, or exception message.
- Metadata filters containing business values.

Traces can hold some higher-cardinality attributes than metrics, yet they must still comply with data governance and sampling policies. Do not assume traces are a safe place to store raw prompts or `Document` text.

## Protecting Prompts, Context, and Sensitive Data

Observability can inadvertently create an extra copy of RAG data in the telemetry system. Prompts may contain internal documents, personal information, secrets, or user-provided content. When input/output capture is enabled for debugging, data may be exported to external collectors or SaaS platforms.

Principles:

- Keep capturing of prompts, completions, embedding inputs, or vector queries disabled unless there is an approved need.
- Check the `include-input`/`include-output` configuration of your Spring AI version before enabling it.
- Prefer logging safe metadata, counts, lengths, and statuses rather than content.
- Redact secrets, tokens, emails, identification numbers, and personal data before writing logs.
- Restrict access to dashboards, trace backends, and log stores.
- Configure retention and deletion policies for telemetry.
- Encrypt transport to collectors and restrict service account permissions.
- Do not send traces containing sensitive data to unapproved providers.

Some Spring AI versions provide configuration properties to control whether prompts/completions, embedding inputs, or `VectorStore` queries/responses are included in observations. Property names and defaults may vary by module and version; verify the documentation of the deployed dependency. Do not enable capture merely to make dashboards more detailed.

When investigating a specific request, use an issued request ID or trace ID to look up access-controlled logs. Do not use raw queries as metric labels or store the full context in every trace.

## Structured Logs and Trace Correlation

Logs should describe events using stable fields:

~~~json
{
  "event": "rag_retrieval_completed",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operation": "search",
  "sourceType": "policy",
  "searchMode": "hybrid",
  "candidateCount": 18,
  "selectedCount": 5,
  "durationMs": 84,
  "outcome": "success"
}
~~~

This is an illustrative example; the trace ID must come from the active tracing context. Do not generate a random ID and call it `traceId` if it does not link to the trace backend.

Do not record raw queries, `Document` contents, or tenant IDs in the log above. If request correlation is needed, use a controlled internal ID and store the mapping in a protected system. Exception messages from providers can also contain endpoints, request fragments, or sensitive data; filter them before logging.

## Pipeline-Behavior-Based Alerts

Alerts should reflect user impact and operational health, rather than a single isolated metric spike.

Example signals to alert on:

- `ChatModel` error rate or timeouts exceeding a threshold over a time window.
- p95/p99 answer latency exceeding SLA.
- `VectorStore` search failures or no-result rate rising abnormally.
- Embedding backlog growing continuously or ingestion batches failing.
- Token usage or cost per request rising above baseline.
- Invalid citation rate or insufficient evidence rate changing abnormally.
- Cache hit rate dropping sharply after a deployment or policy change.

Combine time-window conditions with minimum sample counts to avoid noisy alerts from a few isolated requests. An increased no-result rate may reflect corpus or traffic changes rather than a backend outage; correlate traces and deployment events before concluding.

Alerts for data leakage or authorization failures require high priority, though metrics are only a detection signal. When there are signs of out-of-scope `Document`s, preserve access-controlled traces/logs for investigation and follow the system's incident response procedure.

## Testing Instrumentation

Instrumentation must also be tested. A service can return correct results while emitting no observations because it uses a different registry or the wrapper is never invoked.

Testing can be structured across layers:

1. Unit tests for custom observation wrappers: verify the operation is invoked, the return value is unchanged, and exceptions are recorded.
2. Integration tests with a test `ObservationRegistry`/`MeterRegistry`: verify observations are emitted and duration/counters appear.
3. Verify the Actuator metrics endpoint in the test environment.
4. Verify traces are exported to the collector in the staging environment.
5. Verify tags do not contain queries, tenant IDs, document IDs, or prompt contents.
6. Verify errors still close the span and do not swallow the original exception.
7. Verify parallel retrieval creates child spans within the same trace.

Do not hardcode assertions against internal metric names of every provider if versions may change. For custom metrics owned by the application, you can define stable names and tags and test them directly. For built-in observations, rely on the dependency's contract/version and verify the signals emitted at runtime.

## Example: Adding Business Metrics

Micrometer `MeterRegistry` can create counters for retrieval results or failed citation validations. Example:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class RagRetrievalMetrics {

    private final Counter retrievalEmpty;
    private final Counter citationRejected;

    public RagRetrievalMetrics(MeterRegistry registry) {
        this.retrievalEmpty = Counter.builder("rag.retrieval.empty")
                .description("Successful retrievals with no documents")
                .register(registry);

        this.citationRejected = Counter.builder("rag.citation.rejected")
                .description("Responses rejected by citation validation")
                .register(registry);
    }

    public void recordEmptyRetrieval() {
        retrievalEmpty.increment();
    }

    public void recordRejectedCitation() {
        citationRejected.increment();
    }
}
~~~

This example uses metrics without dynamic tags. If grouping is needed, only add tags with a small, controlled set of values, such as source type or operation. Counters do not replace traces; they show event frequency across the system, while traces support investigating individual occurrences.

For latency, use a `Timer` or `Observation` rather than summing durations from logs. `Timer` supports histograms/percentiles when configured appropriately. Avoid creating a separate metric name per model ID or tenant; use one shared metric with bounded-cardinality tags.

## Analyzing a Latency Incident

Suppose the p95 latency of the RAG endpoint increases from 1.8 seconds to 4.5 seconds. Investigation workflow:

1. Confirm the increase over time on the dashboard and check whether it affects all requests or only a specific source/model profile.
2. Select slow traces within that time window.
3. Inspect the parent `rag.answer` span and child spans to identify the critical path.
4. If `vectorstore.search` increased, inspect the backend, filters, index, and query mode.
5. If `rerank` increased, inspect candidate count, concurrency, and provider latency.
6. If `ChatModel` increased, check provider status, input/output tokens, rate limits, and retries.
7. Cross-check deployments, prompt versions, corpus updates, and configuration changes.
8. After remediation, verify p95 returns to target levels and error rates have not increased.

Do not conclude that `ChatModel` is slow solely because the `ChatModel` span has the longest duration if the trace reveals multiple retries or prior queue waiting. Analyze the timeline, span events, and invocation counts to find the true root cause.

## Common Pitfalls

**Measuring only total HTTP duration.** You cannot tell which step caused the slowdown. Create observations at retrieval, embedding, rerank, and generation boundaries.

**Assuming every advisor has its own span automatically.** Instrumentation depends on the component and version. Wrap advisors or custom stages you need to monitor with `Observation`.

**Double-counting the same operation.** A wrapper and built-in observation recording the same metric can skew numbers. Inspect real traces and distinguish application-layer metrics from model-layer metrics.

**Putting raw prompts or queries into metric tags.** Cardinality explodes and data may be exposed. Use bounded, non-sensitive tags.

**Adding parent and child span durations together.** Nested intervals get counted twice. Analyze timelines and critical paths instead.

**Enabling content capture for debugging by default.** Prompts and `Document`s can contain sensitive data. Keep capture disabled and only turn it on under an approved process with redaction.

**Monitoring only ChatModel.** Failures can occur in embeddings, `VectorStore`, advisors, or caches. Monitor components across the entire pipeline.

**Not verifying instrumentation after upgrades.** Observation names or tags can change between versions. Run telemetry smoke tests after updating dependencies.

**Using traces as unlimited storage logs.** Traces incur cost and may carry sensitive data. Sampling, retention, and access controls must be configured.

## Key Takeaways

Spring AI uses Micrometer Observation to support observing `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`; custom advisors or business stages should be instrumented at appropriate boundaries if they do not already have their own spans. Metrics show trends and error rates, traces reveal a request's path and critical path, and structured logs assist investigation. Monitor latency, errors, token usage, `Document` counts, and retrieval outcomes; restrict tags to small value sets; keep prompts, completions, and source data out of default telemetry; and verify instrumentation after every version change. When signals are properly correlated, operations teams can pinpoint slow or failing components and optimize the RAG pipeline based on real data.

## References

- [Spring AI Reference – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI Reference – Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
