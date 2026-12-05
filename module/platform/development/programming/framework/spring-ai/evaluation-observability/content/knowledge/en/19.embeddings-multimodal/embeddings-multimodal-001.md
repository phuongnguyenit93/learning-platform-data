# Observing EmbeddingModel Latency and Usage

## 1. Why Observe Embeddings, Not Just ChatModel?

When building a RAG application with Spring AI, we often focus on how long the chat model takes to generate an answer. However, before answering, the application must **convert text into vectors** (embeddings) to find relevant documents. Similarly, every time new documents are ingested into the vector store, the pipeline may generate hundreds or thousands of vectors.

Consider a user asking about a refund policy:

1. The application receives the question.
2. `EmbeddingModel` converts the question into a query vector.
3. The vector store searches for relevant document chunks.
4. `ChatModel` generates an answer from the retrieved chunks.
5. Relevance or fact-checking evaluators measure relevance and faithfulness to the sources.

If end-to-end latency jumps from 900 ms to 1,700 ms after switching embedding providers, looking only at `ChatModel` duration is not enough to identify the bottleneck. You need to know **how long embedding takes, how many tokens each call uses, how many inputs are in a batch, how many errors occur, and how estimated costs change**.

This is the focus of the **Embeddings and Multimodal** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module: evaluating Spring AI applications using datasets, relevance, fact checking, and RAG/tool-calling flows; while using metrics, traces, cost, and latency to detect causes of quality degradation across prompt, model, and pipeline versions.

**Learning objective:** After this lesson, you will be able to distinguish `EmbeddingModel` observations from `VectorStore` observations; read latency and token metrics accurately; configure Micrometer/Actuator; add application-layer instrumentation without leaking sensitive content; and design fair experiments to compare embedding models.

## 2. What Does EmbeddingModel Do and Where Are Measurements Placed?

An embedding is a numerical vector representing the semantic meaning of data. In Spring AI, `EmbeddingModel` provides a general API to turn **text** into vectors. Common call paths include:

| API | Input | Output | When to Use |
| --- | --- | --- | --- |
| `embed(String text)` | A single string | `float[]` | One query or a short snippet |
| `embed(Document document)` | A `Document` | `float[]` | Embedding document content |
| `embed(List<String> texts)` | Multiple strings | `List<float[]>` | Batch embedding |
| `embedForResponse(List<String> texts)` | Multiple strings | `EmbeddingResponse` | When both vectors and response metadata are needed |
| `call(EmbeddingRequest request)` | Request and model options | `EmbeddingResponse` | Using the primary model API |

Convenience methods typically delegate through `call(EmbeddingRequest)`. In a multi-layered pipeline, you must separate **business processing time** from **the duration of a single model call**.

```mermaid
flowchart TD
    U["User question"] --> Q["Normalize / rewrite query"]
    Q --> E["EmbeddingModel: generate query vector"]
    E --> V["VectorStore: similarity search"]
    V --> P["Prepare RAG prompt"]
    P --> C["ChatModel: generate answer"]
    C --> A["Evaluation: relevance / fact checking"]
    E --> O["Observation gen_ai.client.operation"]
    V --> D["Observation db.vector.client.operation"]
    C --> M["Observation gen_ai.client.operation: chat"]
    O --> T["Traces, metrics, and latency analysis"]
    D --> T
    M --> T
```

A `VectorStore.similaritySearch(...)` call may trigger both query embedding and database querying, depending on the implementation. Therefore:

- **Embedding latency**: the time taken to execute the embedding call, according to the `EmbeddingModel` observation.
- **Vector search latency**: the time spent interacting with the vector store, which may include other work depending on the measurement layer and how the implementation invokes the model.
- **End-to-end RAG latency**: the time from when the application receives the request until it returns the answer.

Do not sum the durations of **nested** spans and assume that equals total user wait time, because measurements can overlap or run concurrently.

### Multimodal Does Not Mean Every EmbeddingModel Embeds Images

Embedding models and providers may support text, images, audio, or other input modalities. However, **Spring AI's general `EmbeddingModel` interface is text-centric**. You should not infer from the phrase "multimodal embedding" that every implementation accepts `Image` or `Resource` as input via `embed(...)`.

If a pipeline takes image → OCR → text → text embedding, you need to measure **OCR**, **text embedding**, and **vector store** separately. If you use a true multimodal embedding model with a provider-specific API, you must check the input types, usage units, and observability mechanisms supported by that adapter; do not blindly apply text embedding token metrics to images/video.

## 3. Default Observations in Spring AI

Spring AI integrates with **Micrometer Observation** to record metrics and tracing for supported components, including `EmbeddingModel`.

According to the Spring AI 2.1.0 documentation, two key signal groups for embeddings are:

| Observation / metric | What It Measures | How to Use It |
| --- | --- | --- |
| `gen_ai.client.operation` | Time to complete the model call and associated tracing context | Call count, total duration, average, percentiles, errors |
| `gen_ai.client.token.usage` | Number of tokens **reported by the provider** for the model call | Track token usage by provider/model |

At the time the 2.1.0 documentation was published, `EmbeddingModel` observability was explicitly documented as supported for **OpenAI, Ollama, and Mistral AI**. For other implementations or providers, verify the documentation and inspect actual emitted metrics; **do not assume every `EmbeddingModel` emits complete telemetry**.

### Attributes to Understand

Spring AI distinguishes between **low-cardinality** and **high-cardinality** attributes:

| Attribute | Type in Docs | Meaning |
| --- | --- | --- |
| `gen_ai.operation.name` | Low | Operation type; for embeddings, typically `embedding` |
| `gen_ai.system` | Low | Provider or system identified by instrumentation |
| `gen_ai.request.model` | Low | Requested model name |
| `gen_ai.response.model` | Low | Model name that returned the response, if reported |
| `gen_ai.request.embedding.dimensions` | High | Requested/returned vector dimensions |
| `gen_ai.usage.input_tokens` | High | Input tokens from usage data |
| `gen_ai.usage.total_tokens` | High | Total tokens for the exchange, when available |

**Low-cardinality** attributes are typically used as metric tags and span tags. **High-cardinality** attributes are recorded on traces rather than added as metric labels with unbounded values. Reason: attaching `userId`, query content, or `documentId` as metric tags can cause time-series cardinality explosion.

Some attributes may be absent when the provider does not return values. Always inspect **actual observed telemetry**, rather than assuming a missing field means the model used 0 tokens.

## 4. From Observations to Prometheus Metrics

In Prometheus, dot-separated Micrometer names are typically converted to underscores with suffixes appended. The metrics documentation for the Spring AI 2.1 branch lists the representative series:

| Prometheus Metric | Meaning |
| --- | --- |
| `gen_ai_client_operation_seconds_count` | Number of completed model calls |
| `gen_ai_client_operation_seconds_sum` | Total seconds across completed calls |
| `gen_ai_client_operation_seconds_max` | Maximum duration in the recent time window |
| `gen_ai_client_operation_active_seconds_count` | Number of currently active operations |
| `gen_ai_client_operation_active_seconds_sum` | Total elapsed time of currently open operations |
| `gen_ai_client_token_usage_total` | Counter of tokens reported by the provider |

**Select the right operation by tag**:

```promql
gen_ai_client_operation_seconds_count{gen_ai_operation_name="embedding"}
```

If you only look at the unfiltered `gen_ai_client_operation_seconds_count`, you may mix embedding durations with chat models, image models, or other model types.

Also distinguish: the `gen_ai.client.token.usage` metric exported to Prometheus becomes `gen_ai_client_token_usage_total`. This is a cumulative **counter** of tokens reported by the provider, not a "remaining tokens" gauge.

### Counters and Averages Over a Time Window

Embedding call rate over 5 minutes:

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="embedding"
  }[5m])
)
```

Average latency per embedding call:

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_sum{
    gen_ai_operation_name="embedding"
  }[5m])
)
/
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="embedding"
  }[5m])
)
```

The unit of the second result is **seconds per call**. When the denominator is 0 (no calls in the window), display "no data" rather than interpreting it as 0 ms.

Example: in 5 minutes there are 200 embedding calls with a total call duration of 50 seconds. Average latency = `50 / 200 = 0.25 seconds/call`. This is only the average per model call, not the latency of the entire RAG request.

## 5. p95 Latency Requires Histograms

Averages hide the slowest requests. If 95% of embedding calls finish quickly while the remaining 5% stall waiting on the provider, user experience and SLAs can still degrade.

To compute percentiles in Prometheus, you need **histogram buckets**. The Spring AI 2.1.x documentation shows how to enable histograms for the timer:

```properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
```

Then, an example of embedding p95 by model:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_request_model) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="embedding"
    }[5m])
  )
)
```

If the `_bucket` series is missing, check the histogram configuration, registry, and whether the model call actually emitted observations. You cannot compute a reliable p95 from `_sum` and `_count` alone.

Key points to keep in mind:

- p95 is the duration that approximately **95% of observed calls** did not exceed within the selected window and label set.
- Histograms approximate values by bucket; estimation accuracy depends on bucket configuration and traffic volume.
- Compare p95 under **the same model, volume, batch size, and input length**; changing these factors simultaneously makes root-cause attribution difficult.
- Latency distribution during **batch indexing** can differ significantly from **single-query embedding**. If needed, record a separate business metric with a tag like `workload=ingestion/query`, rather than adding unverified tags to default metrics.

## 6. Tracking Token Usage Properly

Text embeddings produce vectors rather than long generated responses. Therefore, cost and usage typically center on **input tokens**. However, Spring AI's generic meter may categorize usage with `gen_ai_token_type` = `input`, `output`, or `total` depending on what the provider reports.

A Prometheus query for total input tokens per minute:

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="embedding",
    gen_ai_token_type="input"
  }[5m])
) * 60
```

In some cases, a provider reports only **total** without **input**. Then the series filtered on `input` may be empty; check which token types are actually present and review the provider's contract.

**Avoid double counting:** if a provider emits both `input` and `total`, summing all token types will count the same tokens multiple times. To get total tokens, prefer `total` **or** sum `input + output` according to the provider's semantics and completeness; do not sum all three labels.

### Missing Usage Does Not Mean Free

The metrics documentation explicitly notes: **if a provider does not return usage for a call, the token counter will not increment**. Therefore:

- `no data` is not the same as `0 tokens`;
- observing `0` does not prove the provider bill is zero;
- tokens estimated offline do not automatically match the tokens billed by the provider;
- image/audio usage depends on the model's pricing mechanism, not simple conversion to text tokens.

For cost control, prioritize **official provider usage/billing** for reconciliation, document your calculation method, and clearly flag calls that lack usage figures.

## 7. Reading Usage Directly from EmbeddingResponse

In Spring AI 2.1.x, `EmbeddingModel.embedForResponse(List<String>)` returns an `EmbeddingResponse`, allowing you to retrieve both vectors and metadata instead of just `float[]`. `EmbeddingResponseMetadata` provides `getModel()` and `getUsage()`.

The following Java example demonstrates collecting **returned telemetry** from an embedding call. `embeddingModel` is auto-configured by Spring Boot and the corresponding provider.

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.ai.embedding.EmbeddingResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;

public final class EmbeddingUsageReader {

    private final EmbeddingModel embeddingModel;

    public EmbeddingUsageReader(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void inspectBatch(List<String> inputs) {
        if (inputs == null || inputs.isEmpty()) {
            throw new IllegalArgumentException("At least one text segment is required");
        }

        EmbeddingResponse response =
                embeddingModel.embedForResponse(inputs);

        int resultCount = response.getResults().size();

        int vectorDimensions = response.getResults().isEmpty()
                ? 0
                : response.getResults().get(0).getOutput().length;

        EmbeddingResponseMetadata metadata = response.getMetadata();
        String model = metadata == null ? null : metadata.getModel();
        Usage usage = metadata == null ? null : metadata.getUsage();

        System.out.println("inputItems = " + inputs.size());
        System.out.println("embeddingResults = " + resultCount);
        System.out.println("dimensions = " + vectorDimensions);
        System.out.println("responseModel = " + model);

        if (usage != null) {
            System.out.println(
                    "reportedTotalTokens = " + usage.getTotalTokens());
        }
        else {
            System.out.println("reportedTotalTokens = UNKNOWN");
        }
    }
}
```

**Interpreting the output properly:**

- `inputItems` is the number of strings **passed into the batch by the application**; it is not tokens.
- `embeddingResults` is the number of vectors returned; verify it matches the input count and handle missing-vector errors.
- `dimensions` is the vector length; it is neither the token count nor a guarantee of "100% vector quality".
- `reportedTotalTokens` comes from metadata if supported by the provider; not all models provide it.
- Do not log full `inputs` content or raw vectors to operational logs, as this can expose sensitive data and bloat log volume.

If `Usage.getTotalTokens()` returns a meaningless value for a specific provider, consult the provider contract and reconcile against billing; do not arbitrarily turn `0` into `UNKNOWN` when the API genuinely reports `0`.

### Why Not Call `dimensions()` on Every Request?

In some implementations, querying dimensions may involve invoking the embedding model on a sample string. Therefore, do not assume `dimensions()` is completely free or incurs zero latency. If the model has a fixed vector size, record and verify it once during startup or configuration tests. In the example above, reading the length of an **already-returned** vector incurs no extra model call.

## 8. Configuring Actuator, Registry, and Tracing

In a Spring Boot application, observing Spring AI metrics requires the proper Micrometer infrastructure. Common dependencies include:

- `spring-boot-starter-actuator` to expose management/metrics endpoints;
- `micrometer-registry-prometheus` when scraping with Prometheus;
- a tracing bridge such as `micrometer-tracing-bridge-otel` and an appropriate exporter when sending traces to an observability backend.

Specific dependencies and auto-configuration vary across Spring Boot/Spring AI versions; always verify against your project's exact BOM and starters. Simply having `EmbeddingModel` in code **does not guarantee** that Prometheus or a tracing backend is wired up.

An example configuration for a **local development environment**:

```properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.tracing.sampling.probability=1.0
```

After making real embedding calls, you can inspect (once the application and endpoints are configured):

```text
GET /actuator/metrics
GET /actuator/metrics/gen_ai.client.operation
GET /actuator/prometheus
```

Not all endpoints should be public by default. Expose only what is needed behind appropriate authentication and network controls. **Do not use 100% sampling by default in production** if traffic volume, storage costs, or security policies prohibit it.

### Relationship Between Metrics and Traces

- **Metrics** reveal trends: request count, averages, p95, tokens per minute, and error rates.
- **Traces** explain a specific request: whether embedding ran before or after retrieval, which model was used, which span was slow, and whether the vector store errored.
- **Logs with correlation IDs** add diagnostic context, though sensitive data should be avoided.

Inspecting a RAG trace lets you separate **query embedding** from **vector DB querying** and **chat generation**, provided the components are instrumented and trace context is propagated across boundaries.

## 9. Adding Business Metrics When Default Metrics Aren't Enough

Default `EmbeddingModel` observations answer how long the model call took and how much usage the provider reported. They do not necessarily tell you:

- whether this is **query** embedding or **document indexing** embedding;
- how many texts are in the batch, or total character/byte size;
- how many documents were split into chunks;
- whether individual documents failed validation or required retries;
- how many vectors were successfully stored in the vector store;
- application-layer cache hit/miss rates.

You can create custom business metrics with **bounded, stable tags**, such as `stage=query/indexing`. Never attach raw `documentId`, `queryText`, `userId`, or `traceId` as Prometheus tags.

### Application-Layer Timer Example

```java
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class ObservedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final MeterRegistry registry;

    public ObservedEmbeddingService(
            EmbeddingModel embeddingModel,
            MeterRegistry registry) {
        this.embeddingModel = embeddingModel;
        this.registry = registry;
    }

    public List<float[]> embedForIndexing(List<String> chunks) {
        if (chunks == null || chunks.isEmpty()) {
            return List.of();
        }

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return embeddingModel.embed(chunks);
        }
        catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.embedding.batch.duration")
                    .description("Batch embedding at the application boundary")
                    .tag("stage", "indexing")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

This is a **custom application-defined metric**. It measures the call duration at the service boundary, which may closely overlap with the model call duration. Do not add `app.embedding.batch.duration` to `gen_ai.client.operation` to calculate end-to-end latency, as you would be double-counting overlapping layers.

If you want to measure **input count** or **batch-size distribution**, create a dedicated distribution summary or a metric bucketed by batch-size groups with controlled cardinality. Avoid using raw batch sizes as tag values for every integer if many distinct values occur.

## 10. Separating Two Workloads: Indexing and Query Embedding

A RAG pipeline typically has **two distinct embedding flows**:

**Indexing / ingestion**

1. Receive new documents.
2. Split into multiple chunks.
3. Generate embeddings for chunks, usually in batches.
4. Store vectors and metadata in the vector store.

**Query**

1. Receive user question.
2. Normalize or rewrite query.
3. Generate one or a few query embeddings.
4. Search for top-K relevant documents.
5. Pass context to `ChatModel`.

```mermaid
flowchart LR
    D["New documents"] --> S["Chunking"]
    S --> EI["Batch embedding"]
    EI --> VI["VectorStore add/upsert"]
    Q["User question"] --> EQ["Query embedding"]
    EQ --> VQ["VectorStore similarity search"]
    VQ --> C["ChatModel RAG"]
    EI --> MI["Model latency + tokens + items/batch"]
    EQ --> MQ["Model latency + tokens + items/query"]
```

Why separate them?

| Characteristic | Indexing | Query |
| --- | --- | --- |
| Input volume | Many chunks | Usually short text |
| Batch size | Can be large | Usually small |
| Cost pattern | Concentrated during document ingestion/updates | Incurred per user request |
| SLA | Throughput and total job duration | Per-request p95 latency |
| Notable errors | Partial batch failures, quotas, retries, duplicates | Timeouts directly impact UX |
| Quality impact | Vector quality in the index | Immediate retrieval relevance |

If you only use aggregated model call metrics without recording workload type, a large indexing job can spike token and latency charts even though user query latency has not changed.

## 11. Estimating Cost in a Controlled Manner

Do not hardcode the assumption that "one embedding call has a fixed price." Cost can depend on **provider, model, input token count, batching API, pricing tier/version, self-hosted infrastructure, and data-type billing rules**.

An illustrative formula for a provider charging per million input tokens:

```text
estimatedCost =
    reportedInputTokens / 1,000,000
    × pricePerMillionInputTokens
```

**Purely hypothetical example**: an indexing run uses 500,000 input tokens and the hypothetical model price is 0.10 USD per 1 million input tokens. Estimated cost = `500,000 / 1,000,000 × 0.10 = 0.05 USD`. This is **not a real provider quote**.

When a provider bills by total tokens or prices images differently from text, convert using the specific pricing schedule; do not mechanically apply a text-token formula.

A cost record should contain:

| Field | Meaning |
| --- | --- |
| `provider` / `model` | Who charges and which model |
| `usageType` | `input_tokens`, `total_tokens`, or another provider unit |
| `usageValue` | Quantity actually reported by the provider |
| `priceVersion` | Applicable pricing table version |
| `estimatedCost` | Value estimated by the formula |
| `billingReconciled` | Whether reconciled against the invoice |
| `status` | `KNOWN`, `ESTIMATED`, `UNAVAILABLE` |

A request without usage data must have `status=UNAVAILABLE` or an equivalent status; **do not default cost to 0** just to make dashboards look clean.

## 12. Diagnosing Latency and Usage Spikes

Asking "is embedding slower?" is not enough; you must distinguish **input length**, **call count**, **batch size**, **provider delay**, and **vector store duration**.

| Symptom | Hypothesis | Data to Check |
| --- | --- | --- |
| Tokens rise, call count unchanged | Longer text/chunks or more inputs per batch | Input length, items per batch, chunking version |
| Call count rises, tokens/call roughly flat | Retries, query expansion, or smaller batches | Request trace, retry count, pipeline version |
| Model call p95 rises, tokens flat | Provider/network slowdown, quota throttling, or higher load | Model/provider, errors, infra health, timestamp |
| End-to-end retrieval slow, embedding normal | Slow vector store query/index | `db.vector.client.operation`, top-K, DB health |
| Embedding model changed, vector length differs | Different dimension/model configuration | Model version, dimensions, collection schema |
| Token metrics empty | Provider does not report usage or instrumentation missing | Response metadata, provider docs, registry |
| Cost rises, tokens roughly flat | Different model/pricing tier or billing unit | Price version, provider, billing |
| Query latency normal, ingest job slow | Large chunk batches or DB write bottleneck | Index batch timings, add/upsert operations |

**Put results in the same trace:** if `gen_ai.client.operation` for embedding stays steady at 80 ms while `db.vector.client.operation` jumps from 30 ms to 400 ms, investigate the vector store first. Conversely, if embedding duration spikes while DB duration remains flat, check the provider, batching, and model.

Note: a `VectorStore` span may enclose dependent operations; always inspect **parent–child relationships** before summing durations or pinpointing the bottleneck.

## 13. Multimodal Embeddings: Measure Each Step Separately

Although the chapter title mentions embeddings and multimodality, do not assume a text-embedding metric captures the full processing time of images or mixed-media documents.

Example product-image pipeline:

```mermaid
flowchart LR
    I["Product image"] --> P["Resize / decode"]
    P --> O["OCR or image captioning"]
    O --> E["Text EmbeddingModel"]
    E --> V["VectorStore"]
    P --> T["App metric: preprocess latency"]
    O --> U["App / model metric: OCR latency"]
    E --> G["gen_ai.client.operation: embedding"]
    V --> D["db.vector.client.operation"]
```

In this case, `gen_ai.client.operation{embedding}` only reflects text embedding **after OCR**, excluding the rest of the image processing time. If the system uses a multimodal vector model with a dedicated API, add provider- or app-layer observations and track:

- input type (text, image, video, etc.), item count, and payload size;
- dimensions, frame count, resolution, or other model limits;
- the provider's usage/billing unit;
- preprocessing time, model call time, and vector storage time;
- whether vectors share the same **representation space** across models;
- how cross-modal retrieval quality is measured using a dedicated test set.

Do not compare cosine similarity between vectors from two different embedding models as if they automatically belong to the same embedding space. When changing models or vector dimensions, you typically need to plan for **data re-embedding**, a new collection/schema, and retrieval regression testing.

## 14. A Fair Experiment to Compare Embedding Models

Suppose you want to compare model A and model B for a policy RAG system. Experiment design:

1. **Fix the dataset:** keep the same set of documents, questions, and relevance labels.
2. **Fix chunking:** keep the same chunking strategy and metadata, unless the goal is specifically to compare chunking algorithms.
3. **Use a compatible index per model:** do not search model B's query vectors against an index embedded by model A.
4. **Keep retrieval policy constant:** fix top-K, filters, and reranking when isolating the impact of embeddings.
5. **Record latency and usage:** p50/p95, call count, reported tokens, batch size, and cost.
6. **Measure retrieval quality:** Recall@K, MRR, nDCG if ground-truth labels exist; fact checking or relevance at the RAG answer step.
7. **Separate performance by workload:** indexing throughput and query p95.
8. **Record versions:** provider, model, dimensions, deployment, price version, chunker, and vector store.

If model B is 30% faster but Recall@5 drops significantly, do not choose it on latency alone. The ultimate goal is balancing **retrieval quality, latency, and cost**, not optimizing a single chart.

### Hypothetical Results Table Example

| Metric | Model A | Model B |
| --- | ---: | ---: |
| Query embedding p95 | 120 ms | 75 ms |
| Reported input tokens / 1,000 queries | 52,000 | 53,000 |
| Recall@5 on gold dataset | 0.91 | 0.83 |
| Embedding dimensions | 1,536 | 768 |
| Estimated embedding cost / 1,000 queries | 0.020 USD | 0.012 USD |
| API errors / 1,000 calls | 2 | 3 |

**All values above are hypothetical.** They illustrate how model B might reduce latency and price while delivering worse retrieval quality. Larger vector dimensions cannot be assumed to always yield better quality.

## 15. Testing Observability Configuration and Live Verification

When verifying in an environment with a real model/provider, you can follow this procedure:

1. **Prepare:** enable Actuator, Prometheus registry, and the appropriate tracing exporter. Verify endpoints are restricted to trusted networks.
2. **Generate known load:** call embedding on 10–20 short sample strings, then a multi-string batch; avoid using sensitive data.
3. **Inspect metrics:** confirm `gen_ai_client_operation_seconds_count` appears with tag `gen_ai_operation_name="embedding"` and increments after the calls.
4. **Inspect usage:** check `gen_ai_client_token_usage_total` by token type; if absent, check response metadata/provider support rather than assuming zero token cost.
5. **Inspect traces:** verify the embedding span correlates with the ingest or RAG request trace.
6. **Test errors:** deliberately use an error test stub or staging environment to observe error rates without affecting production endpoints.
7. **Compare with app metrics:** cross-check items/batch and service duration to spot cases where multiple model calls happen for a single request.
8. **Report:** record model version, provider, dimensions, input pattern, concurrency, sample size, p50/p95, and usage data availability status.

Some tests can run without calling a provider, such as verifying custom application metric names or `Timer` recording logic. However, to conclude that **embedding instrumentation and provider usage reporting work**, you must execute a real call or use an equivalently configured integration environment. This lesson does not claim to have executed those live tests.

## 16. Common Pitfalls That Lead to Misleading Dashboards

**Confusing embedding latency with vector search latency.** Both operations may occur in the same request or be nested. Always inspect specific spans and tags.

**Forgetting to filter `gen_ai_operation_name="embedding"`.** Without it, chat calls can pollute "embedding model" metrics.

**Computing p95 from sums/averages.** Percentiles from Prometheus histograms require enabling the appropriate buckets.

**Summing `input`, `output`, and `total`.** This can double-count tokens. Choose one aggregation method consistent with provider data.

**Treating empty token usage as 0.** A provider not reporting usage does not mean there is no bill or cost.

**Using embedding dimensions as a quality proxy.** Higher-dimensional vectors do not guarantee more accurate retrieval on your dataset.

**Attaching query text or userId as metric tags.** This increases cardinality and leaks data; use trace IDs for correlation in properly secured systems rather than time-series labels.

**Summing nested span durations.** That can double-count time, especially when the vector store invokes embeddings internally or the pipeline runs operations concurrently.

**Assuming every EmbeddingModel supports multimodal inputs.** Always verify the specific API and provider. Text embedding after OCR is not the same as direct image embedding.

**Failing to record versions.** When models, chunking, or embedding dimensions change, latency and token metrics without version context become very hard to compare fairly.

## 17. Practice Exercises

1. **Reading metrics:** Prometheus records 400 embedding calls with a total duration of 120 seconds over an interval. Calculate the average latency per call and explain why this is not p95.
2. **PromQL query:** write an expression calculating embedding calls per second by `gen_ai_request_model`, without mixing in chat operations.
3. **Token counting:** a provider emits `input=1,200` and `total=1,200` tokens for a batch. Why is total usage not 2,400 tokens?
4. **Batching:** what measurements help distinguish 10 batches of 50 chunks each from 500 individual embedding calls? List the model-call telemetry and app metrics to collect.
5. **RAG tracing:** query embedding p95 remains 90 ms, while vector query jumps from 50 ms to 400 ms. Which component would you investigate first and why?
6. **Missing usage:** `gen_ai_client_token_usage_total` is missing even though `gen_ai_client_operation_seconds_count` increments. List at least three possible causes and how to verify them.
7. **Cost:** with 800,000 input tokens and a hypothetical price of 0.12 USD per 1 million input tokens, compute the estimated cost. Which variables could cause it to differ from the actual invoice?
8. **Multimodal:** an image → OCR → text embedding → vector store pipeline sees rising latency. Propose spans/metrics to pinpoint the slowest stage.
9. **Regression:** after swapping embedding models, p95 drops by 40% while Recall@5 also drops by 8 percentage points. List the metrics and criteria to review before releasing.
10. **Metrics governance:** why should `documentId` not be added as a timer label? Propose a way to correlate a specific error back to its source document without increasing metric cardinality.

## References

- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `EmbeddingModel` observations, `gen_ai.client.operation`, `gen_ai.client.token.usage`, and low/high-cardinality attributes.
- [Spring AI 2.1.x – Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus series names, timers, token counters, histograms, and PromQL examples; note that snapshot branch pages may change.
- [Spring AI 2.1.0 – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embedForResponse`, `EmbeddingRequest`, and `EmbeddingResponse`.
- [Spring AI 2.1.x – EmbeddingResponseMetadata Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingResponseMetadata.html): `getModel()` and `getUsage()`.
- [Spring AI – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): vector store operations in indexing/retrieval flows.
- [Spring Boot – Production-ready Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator, and distribution/histogram configuration.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing configuration and correlation.

> **Version and Scope Note:** Examples follow Spring AI 2.1.x APIs and metric names per Spring AI 2.1.x documentation; verify against the exact dependency/provider deployed in your project. Observation and usage emission depend on the implementation/model; performance numbers, costs, and comparison tables in this lesson are **academic hypotheticals**. This lesson presents how to measure and verify observability, and does not report an executed benchmark run.
