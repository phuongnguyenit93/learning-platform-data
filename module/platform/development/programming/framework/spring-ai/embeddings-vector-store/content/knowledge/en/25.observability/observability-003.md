# Linking Traces from Search Requests to Models and Vector Stores

A semantic search request in a Spring AI application typically passes through multiple components: an HTTP controller, a retrieval orchestration service, `EmbeddingModel`, `VectorStore`, an external database or vector service, and potentially contextual compression and an answer-generation model. When a request is slow or fails, inspecting only controller logs is usually insufficient to tell whether time was spent in embedding, vector database querying, filtering, or calling the LLM.

Observability connects these steps into a traceable execution path. Distributed tracing shows which components a request passed through and how long each step took; metrics reveal trends and error rates over time; logs provide event details for investigation. Spring AI uses Micrometer Observation to instrument components such as `EmbeddingModel` and `VectorStore`, while Spring Boot can combine Micrometer Tracing and OpenTelemetry to export traces to a centralized observability platform.

The goal of this lesson is to design an end-to-end trace from a search request to the embedding model and vector store, add observations for business logic, correlate traces with logs and metrics, propagate context across asynchronous tasks, and protect document content from unintended telemetry exposure.

## 1. Why End-to-End Retrieval Tracing Matters

Suppose a user submits the question: "How do I restore a PostgreSQL connection after changing the password?". The application may perform the following steps:

1. Receive the HTTP request and authenticate the user.
2. Build a `SearchRequest`, including the query, `topK`, and metadata filter.
3. Call `VectorStore.similaritySearch(...)`.
4. The vector store calls `EmbeddingModel` to generate the query embedding.
5. The vector store queries PGvector or another vector database.
6. Filter and map the results into `Document` instances.
7. Optionally rerank or contextually compress the results.
8. Send the context to the answer-generation model.
9. Return the response to the client.

If total duration is 2.4 seconds, the aggregate number does not tell you which step caused the slowdown. A good trace might show that embedding took 1.1 seconds, the vector query took 0.7 seconds, and the remaining orchestration took 0.6 seconds. The engineering team can then target the exact layer that needs optimization.

Traces also help investigate cross-component failures, such as:

- The embedding provider timing out before the database is ever queried.
- The vector store returning a dimension mismatch error between the model and schema.
- A metadata filter yielding empty results despite the corpus containing matching data.
- A slow downstream LLM even though retrieval finished quickly.
- Context being lost when the service hands work off to an executor or message queue.

## 2. Distinguishing Traces, Spans, Observations, Metrics, and Logs

These concepts are related but serve different roles:

| Concept | Meaning | Example in Retrieval |
|---|---|---|
| Trace | The entire journey of a request across multiple components | From HTTP search to embedding, vector database, and LLM |
| Span | A unit of work with start and end timestamps inside a trace | `VectorStore.similaritySearch` or calling the embedding provider |
| Observation | Micrometer's abstraction for instrumenting an operation and emitting appropriate telemetry | An `EmbeddingModel` observation or custom retrieval service observation |
| Metric | Measurements aggregated over time | p95 retrieval latency, embedding error count, returned result count |
| Log | Contextual events with diagnostic details | "Vector query failed", with trace ID and error category |

Micrometer Observation is the application-level instrumentation layer. When appropriate handlers are configured, a single observation can produce both timers/metrics and tracing spans. Therefore, you do not need a separate tracing system per library; share the `ObservationRegistry` and tracing bridge in Spring Boot.

## 3. Trace Architecture for Spring AI Embeddings and VectorStore

A retrieval trace can have the following structure:

```mermaid
flowchart TD
    A["HTTP server span"] --> B["SearchController"]
    B --> C["Retrieval service observation"]
    C --> D["VectorStore similaritySearch observation"]
    D --> E["EmbeddingModel observation"]
    E --> F["Embedding provider HTTP call"]
    D --> G["Vector database query"]
    C --> H["Reranking / compression observation"]
    H --> I["ChatModel observation"]
    I --> J["HTTP response"]
```

Child spans must maintain a parent-child relationship with the request span. When viewing a trace in an observability UI, operators can see all steps belonging to the same trace and identify where time is spent.

Not every backend or adapter version produces the exact same span tree. Spring AI provides observations at the abstraction layer, while instrumentation of underlying HTTP/JDBC calls depends on the starter, client, and tracing integration in use. Verify the actual trace using a test request instead of assuming every database operation automatically generates detailed spans.

## 4. How Spring AI Instruments EmbeddingModel and VectorStore

Spring AI integrates Micrometer Observation for several core abstractions, including `EmbeddingModel` and `VectorStore`. When an implementation is configured with an appropriate `ObservationRegistry`, operations such as generating embeddings, adding/deleting documents, and similarity search can emit observations.

Points to observe:

- **EmbeddingModel:** embedding generation time, model/provider, operation type, and provider errors.
- **VectorStore:** add/delete/search operations, vector store type, and permitted query details.
- **ChatModel/ChatClient:** if retrieval continues into RAG, answer generation can be observed within the same trace.
- **HTTP client/database instrumentation:** provides lower-level detail when the client library and driver support Micrometer/OpenTelemetry instrumentation.

Observation names, keys, and attributes may vary across Spring AI versions. Do not hard-code dashboards around span names from a single release without verifying the telemetry emitted by the release you are running.

The key requirement is using the same Micrometer ecosystem across the application. If a component uses a different registry or `ObservationRegistry.NOOP`, traces can break even while requests continue working normally.

## 5. Adding Dependencies for Tracing and Metrics

In a Spring Boot application, you typically need Actuator, a tracing bridge, and the corresponding exporter. Example using OpenTelemetry with OTLP:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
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
```

Dependency versions are managed by Spring Boot dependency management. Do not specify independent versions manually if the BOM already manages them. Depending on your deployment stack, you may use the Brave bridge or a different exporter; the example above uses OpenTelemetry for illustration.

To export metrics to Prometheus, add the corresponding registry:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

These dependencies provide telemetry export paths; they do not replace configuring `EmbeddingModel`, `VectorStore`, or the storage backend.

## 6. Configuring Sampling and the Trace Export Endpoint

A minimal configuration in `application.yml` might look like this:

```yaml
spring:
  application:
    name: spring-ai-embeddings-vector-store

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
```

The OTLP endpoint must point to an OpenTelemetry Collector or an OTLP-compatible backend matching the configured protocol. The example uses HTTP/protobuf on port 4318. If using gRPC, the endpoint and exporter configuration will differ.

`probability: 0.10` illustrates 10% sampling for new traces. In local development, you can raise it to 1.0 to observe every request. In production, choose a sampling rate based on traffic, cost, and diagnostic requirements. Maintain a policy to retain error or slow traces if your platform supports tail-based sampling; simple head-based sampling may drop an error request right at the start.

Do not expose Actuator or Prometheus endpoints to the public Internet without proper protection. Expose only required endpoints within the operations network and apply authentication and network policies per environment.

## 7. Ensuring Components Share the Same ObservationRegistry

In Spring Boot, Micrometer typically auto-configures `ObservationRegistry` and tracing integration when the appropriate dependencies are present. Spring AI auto-configuration can use the application-provided registry.

For custom components, inject the same registry:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class RetrievalCoordinator {

    private final ObservationRegistry observationRegistry;

    RetrievalCoordinator(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }
}
```

Do not instantiate a new `ObservationRegistry` per service if the goal is to connect observations under the same trace context. Likewise, do not replace the auto-configured registry with `ObservationRegistry.NOOP` in a custom bean without a clear reason.

If you manually instantiate `EmbeddingModel` or `VectorStore` via a constructor or builder, check your version's API to pass the registry if the implementation requires it. When using starters, prefer auto-configuration so components are wired with the shared registry.

## 8. Creating an Observation for Retrieval Orchestration

Spring AI's automatic observations describe operations inside the model or vector store. Applications should still create a business-level observation wrapping the retrieval workflow, such as `knowledge.search`, to capture overall intent and outcome.

Example:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;
    private final ObservationRegistry observationRegistry;

    KnowledgeSearchService(
            VectorStore vectorStore,
            ObservationRegistry observationRegistry) {
        this.vectorStore = vectorStore;
        this.observationRegistry = observationRegistry;
    }

    List<Document> search(SearchRequest request) {
        return Observation.createNotStarted(
                        "knowledge.search", observationRegistry)
                .lowCardinalityKeyValue("retrieval.backend", "pgvector")
                .lowCardinalityKeyValue("retrieval.mode", "vector")
                .observe(() -> vectorStore.similaritySearch(request));
    }
}
```

The observation name and tags in this example are application-defined. Tags with a bounded set of values such as `pgvector` and `vector` are appropriate for low-cardinality dimensions. Do not place query text, unique document IDs, or arbitrary tenant IDs into low-cardinality metric tags.

Do not create a custom span with the same name and exact scope as an observation already provided by Spring AI if it merely duplicates the trace. Use business-level observations for orchestration and let framework observations describe internal operations.

## 9. Creating Observations for Individual Business Stages

For complex pipelines, you can observe steps before and after vector search separately:

```java
List<Document> retrieve(SearchRequest request) {
    List<Document> candidates = Observation.createNotStarted(
                    "knowledge.vector-search", observationRegistry)
            .lowCardinalityKeyValue("retrieval.backend", "pgvector")
            .observe(() -> vectorStore.similaritySearch(request));

    return Observation.createNotStarted(
                    "knowledge.post-process", observationRegistry)
            .lowCardinalityKeyValue("retrieval.stage", "deduplicate")
            .observe(() -> deduplicate(candidates));
}
```

This example separates vector search from post-processing. If you have a reranker or contextual compression step, you can add dedicated observations to measure per-step latency and errors. If the reranker calls an external model, the client/model tracing instrumentation should create a child span when context is propagated properly.

Avoid splitting very small operations into excessive spans. The objective is a readable trace that pinpoints bottlenecks, not recording every line of code.

## 10. Correlating Traces with Logs

When a request fails, operators typically start from logs. If logs contain `traceId` and `spanId`, they can open the exact trace in the tracing UI to inspect related steps.

With Spring Boot and Micrometer Tracing, trace context can be placed into MDC so the logging pattern outputs trace/span IDs. A Logback configuration can use MDC fields supplied by the tracing integration:

```xml
<pattern>
    %d{yyyy-MM-dd HH:mm:ss.SSS} %-5level
    [%thread] traceId=%X{traceId} spanId=%X{spanId}
    %logger{36} - %msg%n
</pattern>
```

Exact MDC key names and formatting may vary depending on the bridge or logging setup. Verify actual logs when using OpenTelemetry or Brave. Never generate a new trace ID per log line; IDs must come from the current request's tracing context.

Logs should include useful operational details such as:

- `traceId`, `spanId`.
- Operation name: `vector_search`, `embedding`, `rerank`.
- Normalized backend and model alias.
- Number of documents returned.
- Processing duration and error category.
- Index generation or schema version when needed for investigation.

Avoid writing raw queries, chunk content, API keys, access tokens, or metadata containing personal data to default logs.

## 11. Designing Metrics for Retrieval

Traces are useful for investigating a single request. Metrics track trends across many requests and power alerting.

Metrics to consider:

| Metric | Meaning | Used to Detect |
|---|---|---|
| `knowledge.search.duration` | Overall retrieval duration | Rising p50/p95/p99 |
| `knowledge.search.requests` | Request count by outcome | Traffic volume and error rate |
| `knowledge.search.results` | Number of documents returned | Abnormal empty results or shrinking counts |
| `embedding.operation.duration` | Embedding duration | Slow provider or timeouts |
| `vectorstore.operation.duration` | Vector store operation duration | Slow database/index |
| `retrieval.errors` | Error counts by type | Spikes in provider, dimension, or database errors |
| `retrieval.empty_results` | Count of zero-result queries | Issues with filters, thresholds, or ingestion |

Exact Spring AI/Micrometer metric names may vary by version and convention. Inspect the registry at `/actuator/metrics` in a protected environment or check scraped metrics rather than assuming names from examples.

### Metric Cardinality

Metric tags should have a bounded number of values. Tags like `backend=pgvector`, `operation=similarity_search`, and `outcome=success|error` are straightforward to control. Avoid tagging with query text, `traceId`, `documentId`, `userId`, or high-cardinality `tenantId`. Request-specific values belong in controlled spans/logs, not metric labels.

## 12. Measuring Per-Stage Latency with Timers

If you need custom metrics for business logic, you can use `MeterRegistry` and `Timer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

class RetrievalMetrics {

    private final MeterRegistry meterRegistry;

    RetrievalMetrics(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    <T> T recordSearch(String backend, Supplier<T> operation) {
        return Timer.builder("knowledge.search.duration")
                .description("Duration of knowledge retrieval")
                .tag("backend", backend)
                .register(meterRegistry)
                .record(operation);
    }
}
```

`Supplier` must be imported from `java.util.function.Supplier`. The `backend` tag must come from a configured bounded set of values, not directly from an arbitrary request string. If an observation already generates a timer automatically, avoid recording a second timer with the same scope that causes dashboards to double-count the same operation.

## 13. Tracking Errors from EmbeddingModel and VectorStore

Traces and metrics should distinguish errors by layer instead of lumping everything under `search_failed`.

| Layer | Common Errors | Information to Record |
|---|---|---|
| Embedding provider | Timeout, rate limit, invalid credentials, input too long | Provider/model alias, error category, retry count |
| VectorStore adapter | Serialization error, unsupported filter, document mapping error | Operation, backend, error category |
| Vector database | Connection refused, query timeout, dimension mismatch, index unavailable | Database role, schema/index version, sanitized SQL state |
| Retrieval policy | Filter excludes all results, threshold too high | Filter category, threshold profile, result count |
| Post-processing | Reranker/compressor timeout or error | Stage, model alias, candidate count |

Do not record secrets or sensitive content inside exception messages if a library might include them. When detailed debugging is needed, use appropriate log levels in an access-restricted environment with short retention.

## 14. Propagating Trace Context Across Async and Background Jobs

Trace context is usually propagated automatically across synchronous calls within the same execution context. When an application offloads work to a thread pool, `CompletableFuture`, scheduler, or message queue, context can be lost if the executor does not support propagation.

The consequence is a split trace: the initial request ends, while embedding or search runs in a new trace or with no trace at all.

Principles:

- Use executors configured to propagate context via Micrometer Context Propagation where supported by the framework.
- For message queues, propagate trace context via headers using the W3C Trace Context standard or messaging client instrumentation.
- Do not stitch traces manually by embedding `traceId` in a business payload and fabricating spans if your tracing library already supports propagation.
- For long-running tasks executing after the HTTP response finishes, start a new trace and link it via span links or a business correlation ID instead of keeping the parent span open too long.
- Verify context propagation with integration tests running through the exact executor/messaging stack used in production.

Spring Boot provides Micrometer Context Propagation integrations for several executors. Exact configuration depends on the version and how executors are constructed; do not assume every `ExecutorService` automatically propagates MDC and observation context.

## 15. Sampling and Trace Storage Cost

Recording 100% of traces makes investigation easier but can drive up telemetry ingest, storage, and query costs. For high-traffic systems, design sampling per environment and operational goal.

A common policy:

- Local/dev: 100% sampling for development and debugging.
- Staging: higher sampling than production to verify trace paths.
- Production: proportional sampling; prioritize keeping error/slow traces if using tail-based sampling in the collector.
- Incident: temporarily increase sampling following an operational runbook, with a clear expiration time.

Head-based sampling decides as soon as the trace begins, so child spans inherit that decision. Tail-based sampling requires the collector to buffer traces long enough to decide after seeing the outcome; it retains error or slow traces more effectively, but requires sufficient collector resources and configuration.

Never raise sampling indefinitely just to observe one issue. Set an end time and monitor telemetry costs.

## 16. Protecting Queries, Documents, and Metadata in Telemetry

In RAG systems, queries and chunks may contain personal data, internal secrets, customer identifiers, or operational details. Telemetry should follow the principle of minimal collection.

Avoid recording the following by default in span attributes or logs:

- Full query text.
- Document/chunk content.
- LLM prompts and responses.
- API keys, access tokens, connection strings.
- Email addresses, phone numbers, user IDs, or tenant IDs without an approved justification.
- Authorization metadata or sensitive business details.

Instead, record summary attributes:

- `query.length_bucket` or classified query category.
- `retrieval.backend` and credential-free model alias.
- `retrieval.top_k` and threshold profile.
- Candidate/result counts.
- Pseudonymized hashes or IDs when correlation is needed, with proper key management policies.
- Error category and latency.

If you enable input/output capture for an integration, understand the exact property, data scope, retention, and access controls. Disable payload capture in production unless there is an explicit purpose, approval, and safeguards. Hashing does not replace anonymization if input values can be reversed.

## 17. Verifying End-to-End Traces

After configuring dependencies and exporters, send a test search request and verify:

1. The HTTP server span appears in the tracing backend.
2. The retrieval business observation/span appears under the request span.
3. `VectorStore` and `EmbeddingModel` observations appear when supported by the implementation.
4. HTTP calls to the embedding provider share the same trace context if the client is instrumented.
5. Database spans appear if JDBC/driver instrumentation is configured.
6. The trace ID in logs matches the trace shown in the backend.
7. Metrics increment request counts and record latency/errors accurately.
8. Query text and document content are not leaked into telemetry outside policy.

If the trace contains only the HTTP span, check `ObservationRegistry`, auto-configuration, and the registry wired into the model/store. If the embedding span exists but the database span does not, check JDBC instrumentation and the driver; a `VectorStore` observation may wrap only the adapter operation without creating a separate SQL span.

## 18. Example Service-Layer Observation Test

You can test business logic by injecting a test registry and mocking `VectorStore`. The goal is to verify that the operation executes and errors propagate properly; testing exact span/handler names depends on your project's Micrometer/Spring AI versions.

Simple example verifying result and delegation:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import io.micrometer.observation.ObservationRegistry;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeSearchServiceTest {

    @Test
    void shouldDelegateSearchToVectorStore() {
        VectorStore vectorStore = mock(VectorStore.class);
        ObservationRegistry registry = ObservationRegistry.create();
        SearchRequest request = SearchRequest.builder()
                .query("how to configure PGvector")
                .topK(3)
                .build();
        List<Document> expected = List.of(new Document("PGvector guide"));

        when(vectorStore.similaritySearch(request)).thenReturn(expected);

        KnowledgeSearchService service =
                new KnowledgeSearchService(vectorStore, registry);

        assertThat(service.search(request)).isEqualTo(expected);
        verify(vectorStore).similaritySearch(request);
    }
}
```

This snippet is illustrative; match constructors to your project's service. `ObservationRegistry.create()` constructs a registry for testing but does not export spans to a backend on its own. To verify actual telemetry emission, add an integration test with an observation handler/tracing exporter or inspect traces received in a test environment.

## 19. Common Mistakes When Instrumenting Retrieval

- **Creating a separate registry per service:** observations fail to join the shared trace context.
- **Using `ObservationRegistry.NOOP`:** code executes without emitting telemetry.
- **Measuring only total request time:** impossible to tell whether embedding or the vector database is slow.
- **Creating duplicate spans:** custom instrumentation wraps the exact operation already instrumented by the framework without adding new context.
- **Tagging metrics with queries or document IDs:** cardinality spikes and data may leak.
- **Not propagating context across executors:** traces break at asynchronous boundaries.
- **Assuming JDBC always produces spans:** inspect actual driver and datasource instrumentation.
- **Setting sampling too low in staging:** hard to verify the full trace path.
- **Logging payloads by default:** queries/chunks/prompts can contain sensitive data.
- **Failing to distinguish provider vs. database errors:** all failures collapse into a single hard-to-diagnose metric.
- **Skipping trace verification after upgrades:** observation names or conventions may change between releases.

## 20. Recommended Implementation Workflow

1. Identify the stages to observe from HTTP request through embedding, vector store, and LLM.
2. Add Actuator, a Micrometer Tracing bridge, and the appropriate exporter.
3. Configure a shared `ObservationRegistry` for Spring AI and custom services.
4. Verify automatic `EmbeddingModel` and `VectorStore` observations for your exact version.
5. Add custom observations for orchestration, reranking, or compression as needed.
6. Configure trace sampling, the OTLP endpoint, and trace storage.
7. Correlate trace IDs with logs and design low-cardinality metrics.
8. Ensure context propagation across async executors and messaging.
9. Establish a policy prohibiting raw query/document/prompt capture unless approved.
10. Send a test request and verify end-to-end traces, logs, and metrics.
11. Build dashboards and alerts for latency, embedding errors, vector store errors, and empty result rates.
12. Re-verify instrumentation and conventions after every Spring AI/Spring Boot upgrade.

When observations are linked by a shared trace context, the engineering team can follow a search request all the way to the exact `EmbeddingModel` and `VectorStore` operations, inspect latency and errors at each layer, and cross-reference logs and metrics. Use Spring AI's built-in instrumentation, add business observations at meaningful boundaries, propagate context across async tasks, and collect only the telemetry needed for operations. This approach enables evidence-based retrieval troubleshooting while controlling costs and protecting data content.

## References

- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/)
- [OpenTelemetry – Trace Context](https://opentelemetry.io/docs/concepts/signals/traces/)
