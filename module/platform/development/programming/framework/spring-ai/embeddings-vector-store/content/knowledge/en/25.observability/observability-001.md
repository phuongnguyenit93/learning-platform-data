# The Role of Micrometer, Metrics, and Tracing in the Embeddings–Vector Pipeline

A Spring AI application can successfully generate embeddings and search for Documents, yet in production it still needs to answer questions such as: why is an ingestion batch slow, is the embedding provider rate-limiting requests, how long does a VectorStore query take, is PostgreSQL saturating, which request caused an error, and at which stage did latency begin to increase.

Micrometer, metrics, and tracing make these activities observable. Spring Boot uses Micrometer Observation as the integration layer for metrics and traces; Spring AI emits observations for components such as EmbeddingModel and VectorStore; and the application can add observations for domain-specific steps like document reading, chunking, manifest creation, result fusion, and reranking.

This article focuses on the embeddings–vector pipeline: how to distinguish logs, metrics, and traces; how Spring AI instruments embedding and vector store operations; how to create custom Observations; how to export data via Actuator, Prometheus, and OpenTelemetry; how to propagate trace context across threads and HTTP; and how to design dashboards, alerts, and data protection policies.

## 1. What Problem Does Observability Solve?

Observability is the ability to understand the internal state of a system from the signals it emits. In a Spring AI application, three groups of signals are typically used together:

| Signal | Question Answered | Example |
|---|---|---|
| Logs | Which specific event occurred? | Batch 42 failed because the embedding provider returned HTTP 429 |
| Metrics | How is system health changing over time? | Embedding error rate increased, p95 vector query latency increased |
| Traces | Which components did a request traverse and where was time spent? | API receives question → generate query embedding → PGvector query → rerank |

The three signals complement one another:

- Metrics detect trends and anomalies across the entire system.
- Traces trace the execution path of a specific request or job.
- Logs provide detailed event records and error information at a point in time.

With logs alone, it is difficult to spot an increasing latency trend across thousands of requests. With metrics alone, it is difficult to tell which specific request was slow. With traces alone, it is inconvenient to monitor throughput, error rates, or resource utilization over many hours.

## 2. Observing the Entire Embeddings–Vector Pipeline

An ingestion pipeline can pass through multiple stages:

~~~text
                Ingestion Job
                     |
                     v
             Source Reader / Parser
                     |
                     v
                  Chunking
                     |
                     v
              Metadata Enrichment
                     |
                     v
               EmbeddingModel
                     |
                     v
              VectorStore.add()
                     |
                     v
              Vector Database

                 Retrieval Request
                     |
                     v
               Query Embedding
                     |
                     v
           VectorStore.similaritySearch()
                     |
                     v
              Filter / Top-k
                     |
                     v
             Reranking / Context
                     |
                     v
                RAG Response
~~~

Each stage needs appropriate signals:

| Stage | Metrics to Track | Trace Span to Have |
|---|---|---|
| Source reader | Number of sources read, parse errors, read duration | source.read |
| Chunking | Chunk count, chunk size, processing duration | ingestion.chunk |
| Metadata | Documents missing metadata, normalization errors | ingestion.metadata |
| Embedding | Request count, latency, token usage, provider errors | gen_ai.client.operation |
| VectorStore add/upsert | Operation count, latency, write errors, active operations | db.vector.client.operation |
| Vector query | Query count, latency, top-k, query errors | db.vector.client.operation |
| Reranking | Candidate count, latency, model errors | retrieval.rerank |
| Context assembly | Number of chunks included in context, estimated total tokens | retrieval.context |

If you only measure the total API duration, the application knows a request is slow, but not whether the cause lies in the embedding provider, the vector database, or the reranker. Separating stages helps isolate the bottleneck.

## 3. What Is Micrometer Observation?

Micrometer provides a unified abstraction for recording application activity. An Observation is a unit describing an operation; depending on handler configuration, a single Observation can produce both metrics and a trace span.

Spring Boot uses ObservationRegistry to manage Observations. Spring libraries and Spring AI can register instrumentation into this registry. The application can also inject ObservationRegistry to record its own operations.

An Observation typically has:

- An operation name, for example rag.ingestion.chunk.
- Low-cardinality key-values for grouping metrics and traces.
- High-cardinality key-values used only in traces.
- Start time, end time, and error status.
- A parent-child relationship with the currently active Observation.

High-level flow:

~~~text
ObservationRegistry
       |
       +--> Observation handlers
                 |
                 +--> MeterRegistry
                 |      |
                 |      +--> Timer / Counter / Gauge
                 |               |
                 |               v
                 |           Prometheus
                 |
                 +--> Tracing handler
                        |
                        +--> Span
                               |
                               v
                         OTLP Collector
                               |
                               v
                         Trace backend
~~~

The key point is that Observation creates a single shared instrumentation layer. The application does not need to manually write both a separate Timer and a span for every operation if ObservationRegistry is properly configured.

## 4. Which Components Does Spring AI Already Instrument?

Spring AI provides observations for core AI components, including EmbeddingModel and VectorStore. Specific coverage depends on the provider and version.

### 4.1. EmbeddingModel

When supported, EmbeddingModel calls emit an observation named under the gen_ai.client.operation group. The observation measures execution time and propagates trace context.

Observable data includes:

- Operation name.
- Provider/model.
- Call duration.
- Input token count and token usage if provided by the provider instrumentation.
- Vector dimension in traces.
- Provider errors or processing errors.

According to the current Spring AI 2.1.0 documentation, observability instrumentation for EmbeddingModel is supported in the Mistral AI, Ollama, and OpenAI provider implementations. Other providers may not yet have the same level of support in this release. Always check the documentation for the exact BOM in use; if a provider is not instrumented yet, the application can add an Observation at the adapter layer.

### 4.2. VectorStore

Current Spring AI documentation describes all VectorStore implementations as instrumented to provide metrics and distributed tracing via Micrometer.

The db.vector.client.operation observation group is recorded when performing:

- add
- upsert
- delete
- query

Main low-cardinality keys:

| Key | Meaning |
|---|---|
| db.operation.name | Operation type: add, upsert, delete, or query |
| db.system | Vector store database system or provider |
| spring.ai.kind | API kind, typically vector_store |

High-cardinality keys that may appear in traces:

- Collection or table name.
- Namespace/database.
- Similarity metric.
- Vector dimension.
- Top-k and similarity threshold.
- Metadata filter.
- Query content or response documents when enabled.

Not all keys are suitable for inclusion in metrics. Query content and documents can be sensitive; Spring AI does not export response content by default.

### 4.3. Common Prometheus Metrics

Micrometer uses dotted metric names. When exported to Prometheus, names are converted to underscores and Timers receive standard suffixes.

| Base metric | Prometheus series | Meaning |
|---|---|---|
| gen_ai.client.operation | gen_ai_client_operation_seconds_count | Number of completed operations |
| gen_ai.client.operation | gen_ai_client_operation_seconds_sum | Total operation duration |
| gen_ai.client.operation | gen_ai_client_operation_seconds_max | Maximum duration per registry |
| gen_ai.client.operation | gen_ai_client_operation_active_count | Number of active operations, if supported |
| db.vector.client.operation | db_vector_client_operation_seconds_count | Number of completed VectorStore operations |
| db.vector.client.operation | db_vector_client_operation_seconds_sum | Total VectorStore operation duration |
| db.vector.client.operation | db_vector_client_operation_seconds_max | Maximum duration per registry |
| db.vector.client.operation | db_vector_client_operation_active_count | Number of active VectorStore operations |
| gen_ai.client.token.usage | gen_ai_client_token_usage_total | Token usage by token type, when supported by the provider |

Do not assume every provider emits all series. Inspect the application's metrics endpoint and the documentation for the Spring AI version you are using.

## 5. Distinguishing Counter, Timer, Gauge, and Distribution Summary

Micrometer provides several meter types. Choosing the right type ensures dashboards accurately reflect system behavior.

### 5.1. Counter

A Counter increases monotonically with the number of events.

Examples:

- Number of successful ingestion batches.
- Number of failed batches.
- Number of Documents processed.
- Number of embedding retries.
- Number of timed-out queries.

Counters are suitable for computing rates over time with PromQL.

### 5.2. Timer

A Timer measures both the duration and the count of operations executed.

Examples:

- Document parsing duration.
- Chunking duration.
- Embedding request duration.
- VectorStore query duration.
- Reranking duration.

Timers typically provide count, total time, and max; histograms can be enabled to compute percentiles in the metrics backend.

### 5.3. Gauge

A Gauge represents an instantaneous value that can go up or down.

Examples:

- Number of batches waiting in a queue.
- Number of active writers.
- Number of in-flight embedding requests.
- Number of active connections.
- Buffer capacity currently in use.

Gauges help identify saturation and backlogs.

### 5.4. Distribution Summary

A Distribution Summary tracks the distribution of a quantity that is not necessarily time.

Examples:

- Number of Documents per batch.
- Number of chunks generated from a file.
- Number of candidates before reranking.
- Payload size.
- Estimated token count in context.

Do not use a single Counter as a substitute for every type of information. If you need percentiles of batch size or payload size, a Distribution Summary or histogram is more appropriate.

## 6. Designing Metrics for Ingestion

An ingestion job should expose metrics showing how fast data moves through the pipeline and where errors occur.

### 6.1. Throughput

Track:

- Number of sources read.
- Number of Documents/chunks created.
- Number of embedding requests.
- Number of vectors written.
- Number of batches completed per minute.

Separate source, chunk, and vector counts because one file can produce many chunks, and not every chunk is written successfully.

### 6.2. Per-Stage Latency

Use separate Timers for:

- Source read.
- Parsing.
- Chunking.
- Embedding.
- VectorStore add/upsert.
- Index maintenance if orchestrated by the application.

If embedding latency is high while VectorStore add latency is low, the bottleneck may be the provider. If embedding is fast but VectorStore writes are slow, inspect the database, connection pool, index, and batch size.

### 6.3. Errors and Retries

Track errors in groups with a bounded set of categories:

- parse_error
- embedding_rate_limited
- embedding_timeout
- vector_store_timeout
- vector_store_rejected
- metadata_validation_error
- source_unavailable

Do not put raw exception messages into metric tags. Exception text can contain URLs, IDs, query strings, or unbounded data, causing cardinality explosion.

### 6.4. Queues and Backpressure

If the pipeline uses a bounded queue, track:

- Queue depth.
- Queue capacity.
- Active worker count.
- Time spent waiting in the queue.
- Number of batch rejections or pauses.

A continuously growing queue indicates that producer speed exceeds consumer speed. Adding more threads does not always solve the problem; identify whether the provider or the database is the bottleneck.

## 7. Designing Metrics for Retrieval

For retrieval, observe both search quality and processing cost.

Useful metrics:

| Category | Metrics |
|---|---|
| Request | Query count, error rate, timeout |
| Embedding | Query embedding latency, provider, token usage |
| Vector search | Query latency, active operation, top-k |
| Filter | Result count after filtering, filter rejection |
| Reranking | Candidate count, rerank latency |
| Context | Chunk count, estimated total tokens, context truncation |
| End-to-end | p50/p95/p99 of retrieval requests |

Do not track only the number of returned results. A query can return all top-k results while every one of them is irrelevant. Retrieval quality must be measured separately using a query set with relevance labels, such as Recall@k, Precision@k, MRR, and nDCG.

Operational metrics tell you whether the system is slow or failing; evaluation metrics tell you whether the system is retrieving the right content.

## 8. Tracing: Following the Path of a Request

A trace is a collection of linked spans describing the steps a request passes through. Each span has start/end timestamps, status, attributes, and a parent-child relationship.

Example of a RAG request:

~~~text
HTTP POST /ask
  |
  +-- rag.retrieval.request
        |
        +-- gen_ai.client.operation
        |      +-- embedding provider HTTP
        |
        +-- db.vector.client.operation
        |      +-- PGvector query
        |
        +-- retrieval.rerank
        |
        +-- retrieval.context
  |
  +-- ChatModel call
  |
  +-- HTTP response
~~~

Traces help answer:

- How long did the request spend in each stage?
- Did the embedding provider account for most of the latency?
- Was the VectorStore query slower than usual?
- Did the reranker process too many candidates?
- Was any step retried multiple times?
- Was trace context lost when switching threads or calling another service?

### 8.1. Parent-Child Relationship

If an API request creates a top-level Observation and inside it calls EmbeddingModel and VectorStore, the inner observations become child spans in the same trace when context is propagated properly.

Avoid creating an unhelpful umbrella span for every tiny method. Choose boundaries around operations that operators need to diagnose.

### 8.2. Trace ID and Span ID

- Trace ID identifies the entire request across multiple services.
- Span ID identifies a specific operation within the trace.
- Parent Span ID indicates which operation invoked the current operation.

Spring Boot with Micrometer Tracing can place traceId and spanId into MDC so logs automatically include correlation IDs. This allows you to jump from logs to the corresponding trace in the tracing UI.

## 9. Creating a Custom Observation for Chunking

Spring AI already instruments some embedding and VectorStore operations. The application should add observations for custom business steps not covered by the framework, such as parsing, chunking, metadata enrichment, and orchestration.

Example of a component measuring chunking duration:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.stereotype.Component;

@Component
public class ObservedChunker {

    private final ObservationRegistry observationRegistry;
    private final DocumentChunker delegate;

    public ObservedChunker(
            ObservationRegistry observationRegistry,
            DocumentChunker delegate) {
        this.observationRegistry = observationRegistry;
        this.delegate = delegate;
    }

    public List<Document> split(
            String sourceType,
            Document source) {

        return Observation.createNotStarted(
                "rag.ingestion.chunk",
                observationRegistry)
            .lowCardinalityKeyValue(
                "source.type",
                normalizeSourceType(sourceType))
            .observe(() -> delegate.split(source));
    }

    private String normalizeSourceType(String sourceType) {
        return switch (sourceType.toLowerCase()) {
            case "pdf" -> "pdf";
            case "markdown", "md" -> "markdown";
            case "html" -> "html";
            default -> "other";
        };
    }
}
~~~

This example assumes the application has a DocumentChunker interface with a split method. The source.type values are constrained to a small set to avoid creating too many time series.

Do not add file paths, document IDs, chunk IDs, or source content to low-cardinality tags. If you need a job identifier for investigation, consider controlled trace attributes that do not contain sensitive data.

## 10. Creating an Observation for the Entire Ingestion Batch

You can create a business-level Observation wrapping an ingestion batch. Inside it, EmbeddingModel and VectorStore operations can emit their own observations if supported by the provider.

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ObservedIngestionService {

    private final ObservationRegistry observationRegistry;
    private final VectorStore vectorStore;

    public ObservedIngestionService(
            ObservationRegistry observationRegistry,
            VectorStore vectorStore) {
        this.observationRegistry = observationRegistry;
        this.vectorStore = vectorStore;
    }

    public void writeBatch(List<Document> documents) {
        Observation.createNotStarted(
                "rag.ingestion.batch",
                observationRegistry)
            .lowCardinalityKeyValue(
                "ingestion.mode",
                "batch")
            .observe(() -> vectorStore.add(documents));
    }
}
~~~

The rag.ingestion.batch Observation measures the total duration of the write operation at the application layer. VectorStore can continue emitting the db.vector.client.operation observation for the add operation.

Avoid creating a separate custom Timer that completely duplicates a metric already provided by the framework without a distinct purpose. Business-level Observations should answer a different question, such as total batch duration including preparation or orchestration steps.

## 11. Creating an Observation for a Retrieval Request

A retrieval service can create an enclosing span wrapping vector search and post-processing steps.

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ObservedRetrievalService {

    private final ObservationRegistry observationRegistry;
    private final VectorStore vectorStore;

    public ObservedRetrievalService(
            ObservationRegistry observationRegistry,
            VectorStore vectorStore) {
        this.observationRegistry = observationRegistry;
        this.vectorStore = vectorStore;
    }

    public List<Document> search(SearchRequest request) {
        return Observation.createNotStarted(
                "rag.retrieval.request",
                observationRegistry)
            .lowCardinalityKeyValue(
                "retrieval.mode",
                "vector")
            .observe(() -> vectorStore.similaritySearch(request));
    }
}
~~~

When expanding to hybrid retrieval, you can create a high-level rag.retrieval.request observation and then add stages for lexical search, vector search, fusion, and reranking. Keep operation names and tags bounded, such as vector, lexical, or hybrid.

## 12. Configuring Spring Boot Actuator and Prometheus

Spring Boot Actuator provides endpoints and auto-configuration for observability. To export metrics to Prometheus, an application typically needs Actuator together with a Prometheus registry compatible with the dependency version in use.

Gradle example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Endpoint configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus

  endpoint:
    health:
      probes:
        enabled: true

  metrics:
    tags:
      application: spring-ai-embeddings
~~~

After running the application, you can inspect:

- /actuator/health
- /actuator/metrics
- /actuator/prometheus

Do not expose management endpoints to the public Internet. Restrict access using network policies, authentication, and environment-specific exposure settings.

### 12.1. Inspecting VectorStore Metrics

After running several add and query operations, look for series with these prefixes:

~~~text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
db_vector_client_operation_active_count
~~~

Exact series names and labels depend on the registry, conventions, and version. Inspect the Prometheus endpoint directly instead of assuming every metric is always present.

### 12.2. Enabling Histograms for Percentile Calculation

Timer count/sum can compute average latency, but it is insufficient for accurate p95/p99 calculation. If histogram buckets are needed, configure the appropriate distribution settings:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        db.vector.client.operation: true
        gen_ai.client.operation: true
~~~

Prometheus can then compute histogram quantiles if the registry exports bucket series. Verify actual metric and bucket names before building dashboards.

## 13. Configuring Tracing with OpenTelemetry and OTLP

Spring Boot supports Micrometer Tracing with popular tracers, including OpenTelemetry via OTLP and Brave with Zipkin.

With Spring Boot 4.2, the OpenTelemetry starter used in Spring Boot documentation is:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
}
~~~

Starter names and configuration may differ across major versions. Use the project's dependency management/BOM and the documentation for your exact Spring Boot version.

Example configuration to send traces to an OpenTelemetry Collector:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1

  opentelemetry:
    otlp:
      endpoint: http://otel-collector:4318
      compression: gzip

    resource-attributes:
      service.name: spring-ai-embeddings
      deployment.environment: production
~~~

The Collector can receive OTLP and forward traces to Jaeger, Tempo, or another observability platform.

A sampling probability of 0.1 samples approximately 10% of traces according to the corresponding sampler configuration. This is an illustrative value. Development environments may use a higher rate; production needs to balance diagnostic visibility with cost and exported data volume.

## 14. Propagating Trace Context Across HTTP, Threads, and Reactive Pipelines

Traces are only useful if spans remain part of the same trace. When the application calls another service or hands work off to another thread, context must be propagated properly.

### 14.1. HTTP Clients

With Spring Boot, use auto-configured RestClient.Builder or WebClient.Builder instances so trace context is propagated automatically over the network.

If you instantiate standalone clients manually without using configured builders, trace propagation may not work.

### 14.2. @Async and Executors

ThreadLocal values are not automatically restored on every new thread. With an auto-configured AsyncTaskExecutor, context propagation can be enabled via the appropriate Spring Boot configuration.

If you configure an executor manually, you can register a ContextPropagatingTaskDecorator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
public class ObservabilityTaskConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
~~~

The decorator propagates observation context across task execution. Verify that the actual executor uses the decorator.

### 14.3. Reactor

In reactive pipelines, ThreadLocal is not automatically restored across every operator. Spring Boot provides context propagation configuration for Reactor; automatic mode can be enabled with:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

Do not see a single trace ID on an HTTP request and assume all spans in an asynchronous pipeline are properly connected. Verify the trace in the backend using a real request.

## 15. Correlating Logs with Traces

When Micrometer Tracing is configured, Spring Boot can populate traceId and spanId in MDC. Logs with correlation IDs let you jump from an error log entry to its corresponding trace.

Log example:

~~~text
INFO  [spring-ai-embeddings, traceId=8a1..., spanId=12b...] batch ingestion completed
ERROR [spring-ai-embeddings, traceId=8a1..., spanId=98c...] vector store query timed out
~~~

You do not need to log full Document contents or queries for debugging. Usually you only need:

- Trace ID and span ID.
- A controlled job ID or batch ID.
- Operation name.
- Provider and model alias.
- Document/chunk count.
- Processing duration.
- Error category.
- Retry count.

When investigating, locate the trace ID from the log and open the trace to inspect child spans. If the trace does not exist, check sampling, the exporter, context propagation, and when the log was emitted.

## 16. Cardinality: Avoiding Time Series Explosion

Cardinality is the number of distinct tag combinations for a metric. Each combination can create a separate time series, consuming memory and resources in the metrics backend.

### 16.1. Low-Cardinality Tags

Values that typically have a small, bounded set:

- operation: add, upsert, delete, query.
- provider: openai, ollama, mistral.
- source.type: pdf, markdown, html, other.
- outcome: success, error.
- retrieval.mode: vector, lexical, hybrid.
- environment: dev, staging, production.

These values are suitable for grouping metrics as long as their count remains controlled.

### 16.2. High-Cardinality Values

Avoid putting the following values into metric tags:

- userId.
- tenantId if the number of tenants is large.
- requestId.
- traceId.
- documentId.
- chunkId.
- source URL or file path.
- query text.
- raw exception message.

If these values are needed to investigate a request, consider trace attributes or structured logs according to data policies. High-cardinality values in traces still increase storage cost and can contain sensitive information; moving them out of metrics does not automatically make them completely safe.

### 16.3. Distinguishing Low/High Cardinality in Observation

Micrometer Observation has two types of key-values:

- lowCardinalityKeyValue: can be included in both metrics and traces.
- highCardinalityKeyValue: included only in traces.

Choosing the wrong type can cause time series explosion. Before adding a new tag, estimate the number of distinct values and check whether it truly helps diagnosis.

## 17. Protecting Query Content, Documents, and Metadata

In RAG systems, query content and Documents can contain customer data, internal information, contracts, or personal data.

Spring AI does not export prompt/completion or vector query response content by default in its documented observability settings. Certain properties allow enabling logging or including response content in observations; enable them only with a clear purpose and an appropriate retention policy.

Examples:

- spring.ai.vectorstore.observations.log-query-response defaults to false.
- spring.ai.chat.observations.log-prompt defaults to false.
- spring.ai.chat.observations.log-completion defaults to false.

Specific properties vary by component and version. Before enabling them, determine who has permission to view traces/logs, where the data is stored, how long it is retained, and whether it leaves the organization.

Do not place raw queries, full document text, embedding payloads, or secrets into metric labels. If you need to debug content, use synthetic data or a controlled test environment.

## 18. Sampling and Tracing Cost

If every request is traced under high load, span volume can grow rapidly. Sampling limits the number of traces sent to the backend.

Common approaches:

- Development: high sampling for easier debugging.
- Staging: high sampling during testing, reduced under load tests.
- Production: sampling rate tuned to QPS and budget.
- Error-focused sampling: retain error traces or slow traces if infrastructure supports tail sampling.
- Diagnostic window: temporarily increase sampling while investigating an incident, then return to normal.

Spring Boot currently defaults to a 10% sampling probability in its tracing documentation. Actual behavior can be modified by custom samplers or parent-based sampling. If using collector tail sampling, ensure all spans of a trace are routed to the same collector pipeline so sampling decisions are consistent.

Metrics are typically collected continuously at lower cost than detailed traces. Do not reduce metrics just to save trace storage; tune trace sampling and retention separately per signal type.

## 19. Dashboards for the Embeddings–Vector Pipeline

An operational dashboard can be organized into rows:

### 19.1. Overview

- API request rate.
- Retrieval request rate.
- Ingestion jobs active.
- Error rate.
- End-to-end p95/p99.
- Number of queued batches.

### 19.2. Embedding Provider

- Request count by provider/model.
- Latency p50/p95/p99.
- Token usage.
- Active request count.
- Rate limit and timeout counts.
- Retry rate.

### 19.3. VectorStore

- Add/upsert/delete/query counts.
- Query latency.
- Write latency.
- Active operation count.
- Error rate by operation and provider.
- Connection pool active/idle/pending if backed by JDBC.

### 19.4. Ingestion

- Source read throughput.
- Chunk count.
- Batch size distribution.
- Queue depth.
- Writer concurrency.
- Batch failures and retries.
- Time from source read to vector persisted.

### 19.5. Retrieval Quality

- Recall@k and Precision@k from evaluation jobs.
- Queries with zero results.
- Duplicate rate.
- Filter violation count.
- Reranker latency.
- Context token estimate.

Do not place every metric on a single dashboard. Split dashboards by operator role and the questions they need to answer.

## 20. Alerts and SLOs

Alerts should reflect impact on users or ingestion progress.

Examples of alertable conditions:

- Retrieval p95 continuously exceeds the SLO.
- VectorStore query error rate increases.
- Embedding provider rate limits spike sharply.
- Ingestion queue grows continuously without draining.
- Batch failure rate exceeds threshold.
- Active vector operations stay high while completed operations do not increase.
- JDBC pool pending threads remain elevated over time.
- Database connection timeouts occur.
- Trace exporter fails or the collector stops receiving data.
- Metrics endpoint drops data while the application is still serving requests.

SLOs should be derived from product requirements. For example, retrieval p95 under 800 ms is an illustrative target, not a default threshold for every system.

Use time windows and burn-rate alerts to avoid paging on brief spikes. For batch ingestion, SLOs can be defined around job completion time or batch completion rate.

## 21. Sample PromQL Queries

The queries below illustrate how to analyze metrics once Prometheus scrapes the endpoint and the corresponding metric series exist.

### 21.1. Vector Operations per Second

~~~promql
sum by (db_operation_name, db_system) (
  rate(db_vector_client_operation_seconds_count[5m])
)
~~~

### 21.2. Average VectorStore Latency

~~~promql
sum by (db_operation_name, db_system) (
  rate(db_vector_client_operation_seconds_sum[5m])
)
/
sum by (db_operation_name, db_system) (
  rate(db_vector_client_operation_seconds_count[5m])
)
~~~

### 21.3. p95 Latency When Histograms Are Enabled

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_operation_name, db_system) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
~~~

If the registry does not export bucket series, the histogram_quantile query will return no data. Verify the histogram configuration and actual series names.

### 21.4. Embedding Operation Rate

~~~promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count[5m])
)
~~~

Actual label names depend on conventions and the registry. Inspect the Prometheus endpoint to adjust selectors.

## 22. Workflow for Investigating a Slow Request

When users report slow queries:

1. Find the request in logs using the trace ID or correlation ID.
2. Open the trace and see which span takes most of the time.
3. If the embedding span is slow, check provider latency, rate limits, token count, and retries.
4. If the vector query is slow, check DB metrics, connection pool, index, filter selectivity, and query plan.
5. If reranking is slow, check candidate count, model latency, and concurrency.
6. If total duration is high while individual spans are short, check queue wait, context propagation, and wait times between stages.
7. Compare against metrics from the same timeframe to determine whether this is an isolated issue or a system-wide trend.
8. Document the root cause and adjust alerts/dashboards if necessary signals were missing.

For slow ingestion, inspect in order: source read, parse, chunk, embedding, VectorStore write, queue depth, and database resources. Do not increase concurrency before identifying which stage is saturated.

## 23. Common Observability Pitfalls

### 23.1. Actuator Present Without a Metrics Backend

Actuator provides endpoints and integration; an appropriate registry/exporter is still required to send metrics to Prometheus or another backend.

### 23.2. Missing EmbeddingModel Traces

The provider implementation may not be instrumented yet in the Spring AI version in use. Check coverage; if needed, add a custom Observation around the provider adapter.

### 23.3. Broken Traces in Async Execution

Context can be lost when switching threads or reactive operators. Check ContextPropagatingTaskDecorator and context propagation configuration.

### 23.4. Metrics Not Appearing

Check whether the operation has executed, whether the registry is configured, whether the endpoint is exposed, and whether metric names follow Prometheus conversion conventions.

### 23.5. No Data for p95

Timer count/sum does not automatically provide histogram buckets. Enable histograms or percentiles appropriately and confirm the backend scrapes bucket series.

### 23.6. Duplicate Observations

If a method is already instrumented by Spring MVC, a repository, or a provider and the application also adds @Observed/@Timed, two observations may appear for the same operation. Choose one clear instrumentation boundary.

### 23.7. Rapidly Growing Cardinality

Tagging with request ID, document ID, tenant ID, or raw queries generates excessive time series. Move diagnostic attributes to appropriate traces/logs and keep metric tags bounded.

### 23.8. Overloaded Trace Backend

Excessive sampling, spans with too many attributes, or poorly tuned export batches can increase costs and drop traces. Monitor exporter queues, collector health, and dropped spans.

## 24. Production Readiness Checklist

- [ ] Actuator and appropriate metrics registry/exporter are configured.
- [ ] Metrics endpoints are exposed only within protected boundaries.
- [ ] Spring AI observations for the active EmbeddingModel provider are verified.
- [ ] VectorStore observations for add/upsert/delete/query are verified.
- [ ] Custom observations exist for parsing, chunking, and orchestration.
- [ ] Operations already instrumented by the framework are not double-instrumented.
- [ ] Metrics cover throughput, latency, errors, retries, and queue depth.
- [ ] Separate dashboards exist for embedding provider, VectorStore, ingestion, and retrieval.
- [ ] Traces span from HTTP request through embedding and vector query.
- [ ] Trace context propagates across HTTP, async executors, and reactive pipelines.
- [ ] Logs include traceId/spanId or a correlation ID.
- [ ] Low-cardinality tags have bounded value sets.
- [ ] userId, documentId, requestId, or raw queries are never used as metric labels.
- [ ] Prompt, query, and response contents are not exported unintentionally.
- [ ] Sampling and retention are configured appropriately for load.
- [ ] Alerts exist for latency, error rate, queue backlog, pool saturation, and exporter failures.
- [ ] Metrics endpoint and trace backend are verified using a real request.
- [ ] Provider errors, database timeouts, and async context loss have been tested.
- [ ] An incident investigation runbook exists based on traces, metrics, and logs.

## 25. Key Takeaways

- Observability consists of logs, metrics, and traces; each signal answers a different set of questions.
- Spring Boot uses Micrometer Observation and ObservationRegistry to produce both metrics and traces.
- Spring AI instruments VectorStore operations such as add, upsert, delete, and query.
- EmbeddingModel observations depend on the provider and version; current Spring AI 2.1.0 documentation lists Mistral AI, Ollama, and OpenAI.
- Use Counter for event counts, Timer for durations, Gauge for instantaneous state, and Distribution Summary for size distributions.
- Low-cardinality tags can go into metrics; high-cardinality values should only be used carefully in traces/logs.
- Never put raw queries, document content, user IDs, or chunk IDs into metric labels.
- Custom Observations are suited for parsing, chunking, ingestion orchestration, hybrid fusion, and reranking.
- Trace context must be propagated across HTTP clients, async executors, and reactive pipelines.
- Prometheus histograms must be configured if you want to compute p95/p99 using histogram_quantile.
- Sampling, retention, and span attributes should be tuned for load and data governance policies.
- Combine dashboards, alerts, and traces to pinpoint bottlenecks from the embedding provider to the vector database.

## References

- [Spring AI Reference – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot Reference – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot Reference – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Framework – Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Micrometer Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing Documentation](https://docs.micrometer.io/tracing/reference/)
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/)
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/)

Metric names, observation keys, provider coverage, and exporter configurations vary by Spring AI/Spring Boot version. Check your project's exact BOM and verify the actual series before building production dashboards.
