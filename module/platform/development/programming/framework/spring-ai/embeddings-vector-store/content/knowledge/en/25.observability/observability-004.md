# Tracking Token Counts, Batch Counts, Document Counts, Errors, and Estimated Cost

In the **Spring AI Embeddings & Vector Store** module, retrieval quality depends on how the application processes documents, splits chunks, generates embeddings, and writes data into the vector store. In production, simply knowing that an indexing command succeeded is not enough. The operations team needs to know how many tokens were processed, how many embedding batches were sent, how many vectors were generated from documents, how long processing took, how many errors occurred, and how embedding costs are growing.

This lesson demonstrates how to observe those activities using Micrometer, Spring Boot Actuator, and a metrics collection system such as Prometheus. The examples use Spring AI's `VectorStore` and `EmbeddingModel`, while placing metric recording in the application service layer so you can swap vector stores without changing your monitoring approach. When the embedding provider returns actual usage, record that token count; otherwise, use an appropriate tokenizer to estimate it and clearly tag the source of the figure.

## 1. What Should Be Tracked?

An embedding pipeline typically involves multiple steps: receiving documents, splitting them into chunks, sending chunks to the embedding model, storing vectors and metadata, and serving search queries. Metrics must reflect volume, performance, errors, and cost.

| Category | Metric | Meaning |
|---|---|---|
| Tokens | Input tokens | Volume of text sent to the embedding model |
| Batches | Embedding batch count | Number of calls processing a group of texts |
| Batches | Batch size | Number of chunks per batch, helping detect oversized or undersized batches |
| Documents | Received documents and indexed chunks | Distinguishes source documents from units actually embedded |
| Performance | Batch processing duration | Tracks latency across embedding and vector writes |
| Errors | Failed batches, error rate | Detects incidents from the embedding provider or vector store |
| Cost | Estimated embedding cost | Converts tokens using the model and provider pricing table |

It is important to distinguish three quantities often lumped together as "document count":

- **Source document** is the input record, such as a user guide file.
- **Chunk** is a text segment after splitting. One document can yield multiple chunks.
- **Embedding request item** is a text segment sent in an embedding request. In a simple pipeline, each chunk corresponds to one item; in a complex pipeline, filtering, merging, or re-embedding steps may occur.

If you only count source documents, the system might miss that a chunking change multiplied the number of vectors severalfold. Therefore, record both received source documents and submitted chunks.

## 2. Setting Measurement Boundaries

To interpret metrics accurately, clearly define where a "batch" is counted. At the indexing layer, a batch may be the list of `Document` objects the application passes to `VectorStore.add(...)`. At the provider layer, a batch is an actual HTTP request sent to the embedding API. These two numbers can differ because the vector store or embedding client may split, coalesce, or retry requests internally.

Two complementary measurement points exist:

1. **Application layer** measures the number of documents/chunks submitted to an indexing operation, operation duration, success outcome, and business-level attempt counts.
2. **Embedding client layer** measures actual requests to the provider, provider-reported token usage, retries, rate limits, and HTTP/API errors.

Measuring at the application layer ties naturally to documents and business workflows. Measuring at the client layer is more accurate for provider usage and cost. If you only time `VectorStore.add`, the recorded duration may include embedding, metadata processing, and vector persistence; do not interpret that entire duration as model execution time alone.

For search queries, questions also require embedding. Distinguish between `index` and `search` operations: one processes content for indexing, while the other creates query vectors. If you only measure during ingestion, cost reports will omit tokens incurred by search traffic.

## 3. Choosing Controlled Metrics and Tags

Micrometer offers meter types suited for each measurement:

- `Counter` tracks cumulative totals of batches, tokens, documents, errors, and estimated cost.
- `Timer` measures processing duration and provides recording counts alongside latency distributions.
- `DistributionSummary` tracks distributions of batch sizes or token counts per batch.
- `Gauge` suits instantaneous values such as queued tasks, provided the application genuinely maintains a queue and manages the lifecycle of the observed object.

A sample set of metric names for an application:

| Metric | Type | Unit or Interpretation |
|---|---|---|
| `spring.ai.embedding.batch.count` | Counter | Number of batch processing attempts |
| `spring.ai.embedding.batch.documents` | DistributionSummary | Number of chunks per batch |
| `spring.ai.embedding.documents.submitted` | Counter | Total chunks submitted to indexing |
| `spring.ai.embedding.documents.indexed` | Counter | Total chunks accepted after successful operations |
| `spring.ai.embedding.tokens.input` | Counter | Total input tokens |
| `spring.ai.embedding.batch.duration` | Timer | Duration to process one batch |
| `spring.ai.embedding.batch.errors` | Counter | Number of failed batches |
| `spring.ai.embedding.cost.estimated` | Counter | Cumulative estimated cost |

Tags should have a bounded set of values, such as `provider`, `model`, and `operation`. Use model names from controlled configuration rather than arbitrary request input.

Do not place document IDs, tenant IDs, user IDs, query strings, document content, request IDs, or exception messages into metric tags. Those values create high cardinality, inflate metric storage costs, and risk leaking data. When investigating a specific request, use access-controlled logs or traces linked by trace ID.

## 4. Recording Metrics with Micrometer

The example below defines a small class dedicated to recording metrics for each indexing batch. The token value is passed along with a flag identifying its source: provider-reported usage or a tokenizer estimate. Pricing is passed as USD per million input tokens; in a real application, the unit price should come from configuration by model and effective date.

```java
import java.time.Duration;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class EmbeddingMetrics {

    private final MeterRegistry registry;

    public EmbeddingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordBatch(
            String provider,
            String model,
            String operation,
            int documentCount,
            long inputTokens,
            boolean tokenCountEstimated,
            Duration duration,
            boolean success,
            double inputUsdPerMillionTokens) {

        if (documentCount < 0 || inputTokens < 0) {
            throw new IllegalArgumentException("Counts must not be negative");
        }
        if (inputUsdPerMillionTokens < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }

        Counter.builder("spring.ai.embedding.batch.count")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .register(registry)
            .increment();

        if ("index".equals(operation)) {
            Counter.builder("spring.ai.embedding.documents.submitted")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .increment(documentCount);

            DistributionSummary.builder("spring.ai.embedding.batch.documents")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .record(documentCount);
        }

        Counter.builder("spring.ai.embedding.tokens.input")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .tag("source", tokenCountEstimated ? "tokenizer_estimate" : "provider_usage")
            .register(registry)
            .increment(inputTokens);

        Timer.builder("spring.ai.embedding.batch.duration")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .register(registry)
            .record(duration);

        if (success && "index".equals(operation)) {
            Counter.builder("spring.ai.embedding.documents.indexed")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .increment(documentCount);
        } else if (!success) {
            Counter.builder("spring.ai.embedding.batch.errors")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .increment();
        }

        double estimatedUsd =
            inputTokens * inputUsdPerMillionTokens / 1_000_000d;

        Counter.builder("spring.ai.embedding.cost.estimated")
            .baseUnit("USD")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .tag("source", tokenCountEstimated ? "tokenizer_estimate" : "provider_usage")
            .register(registry)
            .increment(estimatedUsd);
    }
}
```

This class counts each invocation as one batch attempt. For the `index` operation, `documents.submitted` is incremented before the outcome is known; `documents.indexed` is incremented only when the operation finishes successfully. The `search` operation still records batch, token, and duration metrics without incrementing the indexed-documents metric. If a vector store can write part of a batch before throwing an error, do not assume every chunk in the batch failed. When exact per-document accounting is required, rely on storage-layer acknowledgments or a separate reconciliation job.

The `provider`, `model`, and `operation` values in this example must come from configuration or internal enums. Allow only valid values such as `index` and `search`; never pass user-supplied strings directly into tags. In a production codebase, you can introduce a shared helper to normalize and constrain these tags.

## 5. Attaching Metrics to Indexing Operations

At the service layer, you can split chunks into batches according to application limits and call `VectorStore.add`. A `TokenEstimator` represents a model-compatible tokenizer; when the provider returns actual usage, the embedding client adapter should supply that figure instead of an estimate.

```java
import java.time.Duration;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

interface TokenEstimator {
    long countInputTokens(List<Document> documents);
}

final class InstrumentedIndexer {

    private final VectorStore vectorStore;
    private final TokenEstimator tokenEstimator;
    private final EmbeddingMetrics metrics;

    InstrumentedIndexer(
            VectorStore vectorStore,
            TokenEstimator tokenEstimator,
            EmbeddingMetrics metrics) {
        this.vectorStore = vectorStore;
        this.tokenEstimator = tokenEstimator;
        this.metrics = metrics;
    }

    void indexBatch(List<Document> chunks) {
        long estimatedTokens = tokenEstimator.countInputTokens(chunks);
        long startedAt = System.nanoTime();
        boolean success = false;

        try {
            vectorStore.add(chunks);
            success = true;
        } finally {
            Duration elapsed =
                Duration.ofNanos(System.nanoTime() - startedAt);

            metrics.recordBatch(
                "provider-configured",
                "embedding-model-configured",
                "index",
                chunks.size(),
                estimatedTokens,
                true,
                elapsed,
                success,
                0.10
            );
        }
    }
}
```

The unit price `0.10` in the example is purely illustrative, not a specific provider's rate. Replace it with configuration for the active model. The cost metric preserves the `source` tag to distinguish tokenizer-derived estimates from provider-reported usage. At the indexer layer, estimated tokens are recorded even for failed attempts; this represents the expected cost of the attempt, not confirmation that the provider billed for it. For actual billing reconciliation, use usage and billing status from the provider. If the application retries at the HTTP layer, a single `vectorStore.add` call can trigger multiple provider requests. In that case, indexer-layer metrics count one business batch, while the client adapter must count each actual request to reconcile tokens and cost.

The snippet also assumes `chunks` have already been split and filtered before invocation. Thus, `chunks.size()` reflects the number of text units sent to the vector store, not the number of source documents. If you also need source document statistics, record a separate metric at document intake such as `spring.ai.embedding.source.documents.received`.

For search, you can use the same metrics class with `operation = "search"`, recording query token counts and `similaritySearch` duration. Returned result counts should be tracked in a dedicated metric if dashboards monitor retrieval quality or breadth.

## 6. Exact Token Counts vs. Token Estimates

Tokens are not equivalent to word counts, character counts, or chunk counts. A text string can be split into different numbers of tokens depending on the tokenizer and model. Therefore, the most reliable source is the usage returned by the provider after each request, when supported by the API and integration version.

When actual usage is unavailable, a model-compatible tokenizer can estimate token counts before sending requests. This figure is useful for comparing trends across runs, but must be marked as an estimate. Never mix both sources without retaining the source tag, as dashboards would mislead viewers about measurement precision.

You should also distinguish these cases:

- **Projected tokens**: computed before sending the request via a tokenizer.
- **Provider-reported tokens**: usage returned for a processed request.
- **Tokens on failed or retried requests**: must be captured per attempt if the provider reports billable usage; do not infer them from business batch counts.
- **Query tokens**: incurred when users search, which must be included in total operational cost.

In pipelines with chunk overlap, the same text span can appear across multiple chunks. Total embedded tokens can therefore exceed the token count of the source document. This behavior is predictable from chunking settings and should be tracked to evaluate the cost impact of `chunkSize` and `chunkOverlap`.

## 7. Estimating Embedding Costs

If a provider bills by input token count, the estimation formula for a single model is:

\[
\text{Cost} =
\frac{\text{Input tokens}}{1\,000\,000}
\times
\text{Price per million tokens}
\]

For example, an indexing run with 2,400,000 tokens and a configured rate of 0.10 USD per million tokens:

\[
\frac{2\,400\,000}{1\,000\,000} \times 0.10
= 0.24\ \text{USD}
\]

When multiple models or providers are in use, calculate per model and sum only amounts in the same currency. Never add USD directly to VND. When pricing changes, store the pricing version or effective timestamp so you can explain why the cost of the same token volume differs between two periods.

The formula above applies only when pricing is based on input tokens. Some services charge by request count, vector dimensions, model tier, minimum usage commitments, or custom policies. Incorporate those components into your cost model when applicable. Vector storage, database queries, networking, and logging are also separate expenses; do not merge them into the embedding cost metric without corresponding measurements.

For models priced per million tokens, `spring.ai.embedding.cost.estimated` is a cumulative Counter. Dashboards can display total cost by model over a time window by computing the counter increase over that interval. For invoicing or reconciliation, compare estimates against provider usage reports and retain raw source records.

## 8. Tracking Errors and Processing Duration

A batch failure can stem from many causes: timeouts, rate limits, authentication failures, model unavailability, oversized inputs, serialization failures, or vector store write errors. Total error counts show trends, while logs and traces help pinpoint root causes.

Structured logs should capture:

- operation: `index` or `search`;
- provider and model;
- batch size;
- execution duration;
- normalized error category;
- retry count;
- trace ID to link steps within the same processing flow.

Do not use exception messages as metric tags because each message can vary. Use a bounded set of error categories such as `timeout`, `rate_limit`, `authentication`, `invalid_input`, `provider_error`, and `vector_store_error`. Full exception details can be recorded in access-controlled logs after stripping auth tokens, personal data, and document content.

For Timers, monitor p50, p95, and p99 instead of relying solely on average duration. Averages can hide a small number of severely slow requests. Measure embedding client duration separately from overall indexing duration to determine whether latency originates from the provider or from vector persistence.

## 9. Exporting Metrics with Spring Boot Actuator

In a Spring Boot application, you can pair Actuator with a Micrometer registry matching your monitoring system. Prometheus configuration example:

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

Depending on your Spring Boot version and dependency management setup, let Spring Boot dependency management select compatible versions for Actuator and Micrometer.

You can enable the required endpoints in configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

The `/actuator/prometheus` endpoint serves metrics in Prometheus format once the registry is configured. The `metrics` endpoint is helpful for inspecting individual meters during development. In production, expose monitoring endpoints only within a private network or behind proper authentication; never expose operational telemetry to unauthorized users.

Micrometer metric names are typically converted according to registry conventions when exported to Prometheus. For example, dot-separated names appear with underscores and Counters receive a `_total` suffix. Inspect the actual names exposed at the endpoint before authoring dashboards or alert rules.

## 10. Dashboards and Alerting

An operational dashboard should answer: is token volume spiking abnormally, which model costs the most, is batch size stable, is processing latency rising, is the error rate crossing thresholds, and is estimated cost approaching budget limits.

Recommended charts:

1. Input tokens over time, grouped by provider, model, and operation.
2. Batch counts and indexed chunk counts over time.
3. Batch size distribution to detect undersized or oversized batches.
4. p50, p95, and p99 of embedding duration and indexing duration.
5. Batch error rate over total batches, broken down by error category.
6. Estimated cost by model and total daily or monthly cost.
7. Ratio of source documents to chunks to detect the impact of chunking configuration changes.

The following PromQL expression illustrates viewing token rate by model; verify the actual metric name against your application's Prometheus endpoint:

```promql
sum by (model) (
  rate(spring_ai_embedding_tokens_input_total[5m])
)
```

Error rates can be computed as the rate of the error counter divided by the rate of the batch counter. Handle intervals with zero requests to avoid undefined division. When configuring alerts, pair error rate thresholds with a minimum request volume so a single failure during very low traffic does not trigger false alarms.

Useful alerts include: sustained error rate spikes, p95 exceeding service targets, abnormal token surges, estimated cost breaching daily budgets, or continuously growing backlogs of documents awaiting indexing. Exact thresholds should reflect baseline traffic, SLAs, and application budgets.

## 11. Testing Metric Recording

You can use `SimpleMeterRegistry` in unit tests to verify that business operations emit the expected metrics without running Prometheus. The example below verifies recording a successful batch:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class EmbeddingMetricsTest {

    @Test
    void recordsBatchDocumentsTokensAndEstimatedCost() {
        var registry = new SimpleMeterRegistry();
        var metrics = new EmbeddingMetrics(registry);

        metrics.recordBatch(
            "provider-a",
            "embedding-model-a",
            "index",
            20,
            100_000,
            true,
            Duration.ofMillis(800),
            true,
            0.10
        );

        assertThat(registry.get("spring.ai.embedding.batch.count")
            .tag("provider", "provider-a")
            .tag("model", "embedding-model-a")
            .counter()
            .count()).isEqualTo(1.0);

        assertThat(registry.get("spring.ai.embedding.documents.indexed")
            .tag("operation", "index")
            .counter()
            .count()).isEqualTo(20.0);

        assertThat(registry.get("spring.ai.embedding.tokens.input")
            .tag("source", "tokenizer_estimate")
            .counter()
            .count()).isEqualTo(100_000.0);

        assertThat(registry.get("spring.ai.embedding.cost.estimated")
            .tag("model", "embedding-model-a")
            .counter()
            .count()).isEqualTo(0.01);
    }
}
```

Beyond the happy path, verify that failed batches increment `batch.errors` without incrementing `documents.indexed`; that estimated tokens and provider-reported tokens carry distinct source tags; that metrics separate `index` from `search`; and that a zero unit price produces zero cost. In integration tests, confirm that the Prometheus endpoint exposes the expected meters and that metric names match your dashboard queries.

Another critical check is cardinality testing: run multiple requests with distinct document IDs, tenant IDs, and queries, and assert that the number of registered meters does not grow with those values. This catches accidental leaks of unbounded data into tags early.

## 12. Interpreting Metrics and Taking Optimization Actions

When token counts rise while source document counts remain constant, inspect chunk size, overlap, duplicate content, and re-indexing triggers. If batch counts rise while chunk counts remain flat, batch sizes may have shrunk or the application is over-splitting requests. If p95 rises alongside error rates, check rate limits, retries, and provider health before increasing concurrency.

If cost climbs rapidly, break it down by model and operation to see whether ingestion or search is driving the spend. Common optimizations include deduplicating content, indexing only modified document sections, tuning chunk size and overlap with evaluation data, choosing a model aligned with quality requirements, and capping retry counts. Evaluate every change alongside retrieval quality; reducing tokens at the cost of losing critical context is a poor optimization.

When switching embedding models, re-index vectors in the new embedding space and monitor the migration phase separately. Do not sum metrics across models as if their quality or cost were identical. Preserving model labels and pricing versions helps explain shifts after every upgrade.

## 13. Recommended Workflow

1. Add Actuator and a Micrometer registry to your Spring AI application.
2. Define measurement boundaries at the indexer layer and embedding client layer.
3. Create metrics for tokens, batch counts, batch sizes, chunk counts, duration, errors, and estimated cost.
4. Tag token counts as either provider-reported usage or tokenizer estimates.
5. Attach metrics to `VectorStore.add` and `similaritySearch`, distinguishing `index` from `search`.
6. Write unit tests using `SimpleMeterRegistry` covering both success and failure cases.
7. Export metrics via Prometheus, build dashboards, and configure alerts based on SLAs and budgets.
8. Compare estimated costs against actual provider usage reports and refine the pricing model as needed.

After completing this lesson, you can explain the difference between source documents, chunks, and embedding request items; choose the right meter type for each measurement; distinguish actual tokens from estimated tokens; compute costs by model; and use dashboards to spot anomalies in performance, errors, or budget. This forms the foundation for operating an observable, controllable, and data-driven embedding and vector search pipeline.
