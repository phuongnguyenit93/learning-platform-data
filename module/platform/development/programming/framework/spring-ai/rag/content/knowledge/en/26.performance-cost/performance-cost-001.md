# Latency Breakdown into Embedding, Retrieval, Reranking, and Generation

A RAG request can take several seconds even when each individual component seems fast. A user sends a question, and the application may transform the query, generate an embedding, search vectors, filter and rerank documents, assemble the context, and call the chat model to generate an answer. If the development team only measures the duration of the entire endpoint, they know the request is slow but do not know which stage takes most of the time or where to optimize.

Latency breakdown measures each stage within the same request, separates wait time from processing time, and correlates them with retrieval quality, context length, token count, and cost. The four core stages in this lesson are embedding, retrieval, reranking, and generation. It is also important to distinguish document embedding during ingestion from query embedding on the online processing path: document embedding usually sits outside the response time of an individual question, while query embedding usually lies on the request's critical path.

This lesson belongs to the **Performance and Cost** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and chunking, embedding, vector stores, retrieval, and context augmentation for language models. The content focuses on evaluating answer quality, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Describe the stages that make up the end-to-end latency of a RAG request.
- Distinguish document embedding during ingestion from query embedding in online queries.
- Measure embedding, vector search, reranking, context assembly, and generation durations separately.
- Use Micrometer metrics, tracing, and structured logs to locate bottlenecks.
- Interpret p50, p95, p99, time-to-first-token, and throughput in the proper context.
- Identify the impact of batch size, topK, filters, candidate count, and output tokens.
- Choose optimizations based on measured data while preserving recall, citations, and answer quality.
- Establish a baseline and verify optimization results after configuration changes.

## 1. Path of a RAG Request

A typical RAG pipeline can be broken down as follows:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authentication and validation]
    B --> C[Query transformation if needed]
    C --> D[Query embedding]
    D --> E[Vector search / metadata filter]
    E --> F[Deduplicate and rerank]
    F --> G[Context selection and prompt assembly]
    G --> H[Chat model generation]
    H --> I[Citation validation / response mapping]
    I --> J[HTTP response]
```

The steps may vary depending on the architecture. For example, a `VectorStore` adapter might call `EmbeddingModel` inside `similaritySearch`, making query embedding and vector search appear as a single combined operation if measured only at the service layer. Another pipeline might execute multiple queries in parallel, or skip reranking when there are few candidates.

To analyze accurately, you need to identify:

- The start and end points of each span.
- Which component calls which component.
- Which steps run sequentially, in parallel, or nested.
- Which durations lie on the critical path and which are background work.
- How many calls are made to the model, embedding, vector store, and reranker within one request.

Do not mechanically sum all span durations. If the generation span is nested inside a ChatClient span or an advisor span, summing them can count the same time interval twice. You must distinguish inclusive duration from exclusive duration of a step.

## 2. End-to-End Latency Formula

For a sequentially executed pipeline, latency can be approximated as:

\[
T_{E2E} = T_{queue} + T_{auth} + T_{transform} + T_{embed}
          + T_{retrieve} + T_{rerank} + T_{context}
          + T_{generate} + T_{post} + T_{network}
\]

Where:

- `T_queue`: time the request waits for resources or connections.
- `T_transform`: rewriting or clarifying the query if the pipeline includes this step.
- `T_embed`: generating the query vector on the online path.
- `T_retrieve`: searching for candidates, applying filters, and retrieving results from the vector store/search backend.
- `T_rerank`: reranking candidates using another model or algorithm.
- `T_context`: selecting documents, counting tokens, and assembling the prompt.
- `T_generate`: time the chat model takes to generate the answer.
- `T_post`: validating citations, parsing output, and mapping the response.
- `T_network`: transferring data between the client, application, and provider.

If steps A and B run in parallel, the duration of that branch is close to `max(T_A, T_B)` plus coordination overhead, not always `T_A + T_B`. For example, two independent retrieval queries can run concurrently; the request still has to wait for the slower branch before merging results.

### 2.1. Critical Path Matters More Than Total CPU Time

A single request can perform multiple tasks concurrently. Total CPU time across tasks can exceed wall-clock latency because the tasks overlap. To know how long the user waits, measure wall-clock time on the critical path. To optimize resource cost, also track CPU, call counts, and the total processing time of each task.

Example of two retrieval branches running in parallel:

| Branch | Duration |
|---|---:|
| Search with original query | 180 ms |
| Search with expanded query | 260 ms |
| Merge and deduplicate | 35 ms |

If both searches truly run concurrently, the retrieval portion takes about 260 ms plus merge overhead, not 440 ms. If they share a busy executor or are constrained by concurrency limits, queue wait time can erase the benefit of parallelism.

## 3. Distinguishing Ingestion Embedding from Query Embedding

Embedding appears at two different points in time:

| Type | Timing | Responsibility | On the Q&A request path? |
|---|---|---|---|
| Document embedding | Ingestion or re-indexing | Convert each document chunk into a vector for storage in the vector store | Usually no |
| Query embedding | Every vector query | Convert the question into a vector to find the nearest chunks | Yes, if vector retrieval requires embedding |

Document embedding is usually a background or batch workload. It affects data ingestion duration, index freshness, embedding cost, and how fast source changes are reflected. Do not add the full document embedding duration into the latency of individual questions. However, if the application ingests a document inside a request and immediately answers questions on it, that part may sit on the critical path and must be measured separately.

Query embedding usually processes a single question or a set of transformed queries. Its duration depends on the model, provider, input size, network, queuing, and batching strategy. With a remote embedding provider, network wait time can exceed the actual vector computation time.

## 4. Measuring Query Embedding Duration

If the application calls `EmbeddingModel` directly, you can wrap the call with a timer. The example below uses Micrometer `MeterRegistry` and a dedicated stage timer:

```java
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class RagStageMetrics {

    private final MeterRegistry registry;

    public RagStageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String stage, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        }
        catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        }
        finally {
            sample.stop(Timer.builder("rag.stage.duration")
                .description("Duration of a RAG processing stage")
                .tag("stage", stage)
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

You can use this helper around an embedding adapter:

```java
float[] queryVector = stageMetrics.record(
    "query_embedding",
    () -> queryEmbeddingService.embed(transformedQuery.text())
);
```

`queryEmbeddingService` is an application abstraction wrapping the embedding model. This snippet illustrates instrumenting a synchronous call; if the API returns a `Flux`, `Mono`, or `CompletableFuture`, keep the timer active until the publisher or future completes rather than stopping it as soon as the asynchronous object is created.

### 4.1. When VectorStore Calls EmbeddingModel Internally

Many Spring AI integrations accept a text query and call the embedding model internally inside `VectorStore.similaritySearch(SearchRequest)`. If you only wrap `similaritySearch`, the timer will include both query embedding and backend search. When you need to separate the two:

- Instrument `EmbeddingModel` at the bean or adapter used by the vector store.
- Instrument the backend query operation at the vector store or repository layer if the integration allows it.
- Use Spring AI and Micrometer tracing/observations to inspect nested spans.
- Avoid calling embedding a second time just to measure it, as doing so increases both latency and cost.

If the backend adapter does not provide a separate instrumentation hook for vector search, record a `retrieval_total` metric and explicitly state that it includes query embedding. Do not report that number as pure vector search duration.

### 4.2. Factors That Make Embedding Slow

- Long queries or queries with large pasted content.
- Providers located far from the application or experiencing high network latency.
- Rate limits causing requests to wait or retry.
- Batch sizes poorly matched to the workload.
- Saturated connection pools or executors.
- Embedding models larger than necessary.
- Repeatedly calling embedding for the same query without appropriate caching.

Measure p50/p95 by query length and by model/provider. Do not rely solely on averages, because a handful of retried or queued requests can push p95 up sharply.

## 5. Measuring Document Embedding in Ingestion

Document embedding needs separate metrics because its workload differs from online queries. You should measure:

- Number of chunks per batch.
- Number of input tokens or characters sent.
- Time to prepare the batch and call the embedding provider.
- Throughput, such as chunks/second or tokens/second.
- Retries, rate limits, and errors per batch.
- Time to write vectors to the store after embeddings are returned.
- Lag from when the source changes until the new version becomes retrievable.

Do not merge ingestion `embedding_duration` and online `query_embedding_duration` into a single chart. The two workloads differ in frequency, batch size, and goals. Ingestion can prioritize throughput and cost; query embedding prioritizes per-request latency.

Large batches can reduce network overhead, but they increase batch accumulation wait time, memory usage, and the blast radius when a batch fails. Choose the batch size by testing against provider limits and actual chunk sizes.

## 6. Measuring Retrieval and Vector Search

Retrieval can involve several operations: generating the query vector, applying tenant/ACL filters, finding nearest neighbors, filtering by threshold, reading metadata, and converting results into `Document` instances.

Factors that affect latency:

- Number of vectors and vector dimensions.
- Index type and index configuration.
- Distance metric such as cosine, dot product, or Euclidean.
- `topK` and score threshold.
- Metadata filters and filter selectivity.
- Size of the returned payload, metadata, and content.
- Connection pools, network, and concurrent load.
- Warm/cold cache and index state.

Record low-cardinality attributes:

| Metric/attribute | Meaning |
|---|---|
| `rag.retrieval.duration` | Total retrieval duration |
| `rag.retrieval.result_count` | Number of candidates returned |
| `rag.retrieval.top_k` | Requested topK value |
| `rag.retrieval.filter_used` | Whether a filter was applied |
| `rag.retrieval.empty_result` | Whether the query returned empty results |
| `rag.retrieval.backend` | Backend type, e.g. pgvector or Qdrant |

Do not attach query text, user ID, tenant ID, or document ID as metric tags. Those values can have very high cardinality and contain sensitive information. If you need to correlate a specific request, use the trace ID in tracing instead of metric labels.

## 7. Measuring Retrieval via Spring AI

With `DocumentRetriever`, you can measure the duration of the retrieve operation:

```java
List<Document> candidates = stageMetrics.record(
    "retrieval_total",
    () -> documentRetriever.retrieve(query)
);
```

This is a metric for the entire retriever operation. If `VectorStoreDocumentRetriever` calls embedding internally, `retrieval_total` will contain both query embedding and vector search. Use this metric as a combined total until deeper instrumentation is in place.

If you need finer measurement, you can instrument the underlying components using Micrometer Observation or custom wrappers. Spring AI provides observability support for certain model and vector store components; the level of detail depends on the module, integration, and version. Inspect the actual spans emitted rather than assuming every backend produces separate spans for embedding and search.

### 7.1. Checking Backend Timing

If retrieval is slow, also measure at the vector database itself:

- Server-side query execution time.
- Time spent waiting for connections or workers.
- Filter execution and nearest-neighbor search time.
- Index scan versus sequential scan if the backend exposes it.
- Payload size and serialization time.
- CPU, memory, disk load, and cache hits.

If the client span is long while the server query is fast, the slowdown may lie in the network, pool, serialization, or embedding. If the server query itself is slow, review the index, dimensions, filters, and backend load.

## 8. Measuring Reranking

A reranker typically receives the query along with a list of candidates and scores or reorders them. Duration can grow with candidate count, content length, and model type.

Common implementations include:

- Cross-encoder from an external provider.
- Locally hosted reranker model.
- LLM-based reranking or relevance grading.
- Local algorithms such as MMR or rule-based scoring.

Measure separately:

- `candidate_count` before reranking.
- `rerank_input_tokens` or total text length sent.
- `rerank_duration`.
- Number of results remaining after thresholding.
- Number of candidates that failed or received no score.
- `rerank_provider` and model version as bounded tags.

Example of instrumenting a reranker adapter:

```java
List<ScoredDocument> ranked = stageMetrics.record(
    "rerank",
    () -> reranker.rerank(query.text(), candidates)
);
```

If the reranker calls a remote model, duration may include network, queuing, and model inference. If running locally, CPU/GPU contention and batch size can dominate. Do not directly compare vector similarity scores with reranker scores if the two systems use different scales.

### 8.1. Candidate Count Is a Key Performance Lever

Reranking the top 100 usually costs more than reranking the top 10. However, cutting candidates too aggressively can drop required evidence before the reranker has a chance to promote it to the top.

Evaluate across several candidate levels, such as 10, 20, and 40, on the same labeled question set. For each level, measure:

- p50/p95 rerank latency.
- Recall@candidate before reranking.
- MRR/nDCG after reranking.
- Citation coverage and answer faithfulness.
- Reranker tokens and cost.

Choose the lowest candidate count that still meets quality targets. Do not choose based on latency alone.

## 9. Measuring Context Assembly

After reranking, the application may deduplicate, select documents, truncate passages, build citations, and render the prompt. This step is sometimes overlooked during measurement, yet it can consume significant time when processing large metadata or lengthy documents.

Measure:

- Number of input documents and number of retained documents.
- Context token count after rendering.
- Deduplication and context selection duration.
- Citation group construction duration.
- Final prompt size in bytes.
- Number of truncations or dropped documents due to token budgets.

Example:

```java
List<Document> selected = stageMetrics.record(
    "context_selection",
    () -> contextSelector.select(ranked, maxContextTokens)
);

String promptContext = stageMetrics.record(
    "context_render",
    () -> contextRenderer.render(selected)
);
```

If context assembly takes a noticeable share, review metadata parsing, candidate count, and redundant rendering. Do not cache context if the cache could cross tenant boundaries or serve expired documents.

## 10. Measuring Generation

Generation is often one of the largest time consumers, especially when outputs are long or the model is remote. Distinguish:

- **Time to first token (TTFT):** time from when the generation request starts until the first content chunk arrives.
- **Inter-token/chunk latency:** time interval between streamed chunks.
- **Generation duration:** time from calling the model until the full response completes.
- **Output tokens:** number of tokens generated by the model.
- **Tokens per second:** token generation rate, calculated consistently with the provider.

For synchronous calls, measuring only total generation time does not show how long the user waits before seeing any content. For streaming, TTFT and chunk emission rate reflect user experience better.

Example of measuring a call:

```java
String answer = stageMetrics.record(
    "generation",
    () -> chatClient.prompt()
        .system(systemPrompt)
        .user(renderedQuestionAndContext)
        .call()
        .content()
);
```

This timer measures the duration of the `ChatClient` call in the snippet. If an advisor executes retrieval inside that same call, the metric will include advisor steps; to measure pure generation, instrument the underlying chat model span or separate retrieval from the call.

### 10.1. Measuring TTFT and Stream Completion Time

With Reactor `Flux`, the timer must stay alive until the stream completes or is cancelled. The example below illustrates two timers; the timers are only started upon subscription:

```java
Flux<String> streamAnswer() {
    return Flux.defer(() -> {
        Timer.Sample total = Timer.start(meterRegistry);
        Timer.Sample firstChunk = Timer.start(meterRegistry);
        AtomicBoolean seenFirstChunk = new AtomicBoolean(false);

        return chatClient.prompt()
            .user(promptText)
            .stream()
            .content()
            .doOnNext(chunk -> {
                if (seenFirstChunk.compareAndSet(false, true)) {
                    firstChunk.stop(ttftTimer);
                }
            })
            .doFinally(signal -> {
                total.stop(streamDurationTimer);
                if (!seenFirstChunk.get()) {
                    noFirstChunkCounter.increment();
                }
            });
    });
}
```

This is a structural example; `meterRegistry`, `ttftTimer`, `streamDurationTimer`, `noFirstChunkCounter`, and `promptText` are service dependencies. If the stream is cancelled or errors before the first chunk, do not record TTFT as a success; record the outcome separately. With `Flux<ChatResponse>`, you can extract metadata/usage from the final response if the provider supplies it.

Do not call `.block()` in a reactive controller just to measure total duration. Return the publisher so the framework manages subscription, cancellation, and backpressure.

## 11. Breakdown with Tracing and Spans

Metrics show latency distributions across many requests; tracing shows which components a specific request traversed. A RAG trace might look like:

```text
HTTP POST /ask                         2,450 ms
  query.transform                        95 ms
  query.embedding                       120 ms
  vector.search                         180 ms
  document.rerank                       260 ms
  context.assemble                       35 ms
  chat.generation                     1,650 ms
  citation.validate                      22 ms
  response.serialize                     18 ms
```

These numbers are illustrative only. In real traces, one span may be nested inside another; for example, embedding and vector search can be child spans of retrieval. Do not add parent and child durations together to calculate total request time.

Each span should include:

- A stable stage name.
- Start/end timestamps.
- Outcome: success, error, timeout, or cancelled.
- Model/provider/backend as bounded identifiers.
- Input/output sizes or candidate counts.
- Request/trace correlation ID.

Do not attach raw queries, document text, emails, tenant IDs, or user IDs to metric tags. In tracing, add attributes intentionally and follow data policies; traces may be exported to external systems.

### 11.1. Micrometer Observation and Spring AI

Spring AI integrates with the Micrometer ecosystem to observe operations such as chat models, embedding models, vector stores, and tool executions depending on the module and version. Spring Boot Actuator together with Micrometer Tracing can export metrics and traces to observability backends.

Practical workflow:

1. Enable the appropriate Actuator/Micrometer dependencies.
2. Inspect which observations are produced by the model and vector store integrations.
3. Add custom observations for query transformation, context assembly, and uninstrumented business logic.
4. Inspect parent-child span relationships to avoid double-counting.
5. Restrict sensitive data inside observations and traces.

Observation names, toggle properties, and granularity can vary across Spring AI releases. Inspect actual traces from your application's exact BOM instead of assuming all integrations emit identical spans.

## 12. Separating Processing Time from Wait Time

High latency is not always caused by a slow model or database. A request can wait at:

- HTTP server threads or reactive schedulers.
- Connection pools to databases or providers.
- Executor queues for rerankers or blocking tasks.
- Rate limits and retry backoffs.
- Concurrency-limiting semaphores.
- DNS, TLS handshakes, or network connections.
- Batch windows waiting to fill an item count.

Measure queue wait and execution duration separately if the system uses executors or pools. For example, a vector query may take 80 ms on the database while the request waited 400 ms to acquire a connection; looking only at server query time misses the root cause.

For blocking workloads in WebFlux, do not run them directly on the event loop. Offload them to an appropriate scheduler or use reactive clients. However, switching schedulers does not reduce backend execution time; it only avoids blocking the event loop and improves capacity to serve other requests.

## 13. Reading p50, p95, and p99

Average latency easily masks unusually slow requests. Track percentiles:

| Metric | Meaning | What it shows |
|---|---|---|
| p50 | 50% of requests complete within this time | Typical user experience |
| p95 | 95% of requests complete within this time | Slower-tier experience and common SLO target |
| p99 | 99% of requests complete within this time | Tail latency and rare but very slow cases |
| max | Slowest request in the window | Incident investigation, not a stable standalone metric |

Measure percentiles per stage as well as end-to-end. A system with low p50 generation latency but high p95 vector search latency can still deliver an inconsistent experience.

Segment by request type, model, backend, query length, or candidate count using a controlled number of groups. Avoid creating labels from arbitrary content because that inflates cardinality and metrics cost.

## 14. Establishing a Baseline Before Optimizing

Do not change `topK`, models, or indexes before having a baseline. A minimal baseline requires:

- The same question set representative of real workloads.
- The same corpus snapshot and embedding model.
- The same `topK`, filter, reranker, and context budget configuration.
- Enough runs to observe the latency distribution.
- Warm-up separated from main measurements if the backend uses cache/index warm-up.
- Recording p50/p95/p99, throughput, error rate, tokens, and cost.
- Recording Recall@k, MRR/nDCG, citation coverage, and answer faithfulness.

Illustrative baseline example:

| Stage | p50 | p95 | Notes |
|---|---:|---:|---|
| Query embedding | 90 ms | 180 ms | Remote provider |
| Vector retrieval | 130 ms | 310 ms | topK=20 |
| Reranking | 240 ms | 520 ms | 20 candidates |
| Context assembly | 25 ms | 70 ms | 6 final documents |
| Generation | 1,200 ms | 2,800 ms | Streaming, 350 output tokens |
| End-to-end | 1,850 ms | 3,900 ms | Includes queue and post-processing |

These values only illustrate how to read the table; they are not benchmarks or performance targets for Spring AI.

## 15. Optimizing Embedding Latency

After measuring, consider:

- Choosing a smaller embedding model if retrieval quality still meets targets.
- Using batching for ingestion; avoid batching online queries into large batches if it increases wait time.
- Caching query embeddings for repeated queries when data policies permit.
- Avoiding calling embedding twice within the same request.
- Trimming redundant content from queries while keeping key entities and constraints.
- Using a provider/region closer to the application if data requirements allow.
- Optimizing connection reuse and timeouts.

The cache key should include the model/version, query normalization, and every factor affecting the embedding. Do not share one cache across tenant data if query contents can be sensitive or policy requires isolation. Embedding caches do not replace permission filters during retrieval.

Measure both cache hit rate and retrieval quality. A stale cache or overly aggressive normalization key can reuse another query's vector and degrade recall.

## 16. Optimizing Vector Retrieval Latency

Common directions to test:

- Choosing an index suited to the scale and recall requirements.
- Tuning index parameters according to the backend documentation.
- Keeping `topK` high enough for good recall without fetching excessive candidates.
- Optimizing metadata filters and indexing filterable fields.
- Reducing returned payload size if full metadata/content is not needed.
- Sizing connection pools, timeouts, and concurrency appropriately.
- Using hybrid retrieval only when the quality gain justifies the cost.
- Caching retrieval results with keys containing filters, versions, and appropriate permissions.

Never optimize by removing ACL filters or version conditions. A fast query that returns unauthorized data is a security bug, not a performance improvement.

## 17. Optimizing Reranking Latency

Reranking can become a bottleneck if it calls a remote model or processes too many candidates. You can:

- Reduce candidate count after verifying retrieval recall.
- Use a smaller reranker or run it closer to the application.
- Batch candidates if the provider supports it and batching does not add excessive wait time.
- Truncate excerpts along meaningful content boundaries while keeping source IDs and offsets.
- Skip reranking for query classes where the baseline shows no improvement.
- Cache scores by query/document/model version within safe boundaries.
- Run independent rerank tasks in parallel when the backend can handle the load.

Evaluate MRR/nDCG and citation coverage after every change. Cutting rerank latency by keeping only 3 candidates might drop evidence sitting at rank 8; speed improves while answer quality degrades.

## 18. Optimizing Generation Latency

Generation typically depends on model, prompt size, input tokens, output tokens, provider load, and network. Optimization paths:

- Choosing a faster model if quality meets requirements.
- Removing duplicate prompt tokens and irrelevant context.
- Keeping outputs concise according to question type.
- Using streaming to lower perceived time-to-first-token.
- Avoiding extra model calls in query rewriting or evaluators when unnecessary.
- Choosing a provider/region aligned with latency and data requirements.
- Using prompt caching if supported by the provider and the cached prefix is stable.

Streaming generally improves how soon the user sees the first content, not necessarily the total time for the model to finish. Measure TTFT, inter-token latency, and total generation duration separately.

Do not shrink context solely to lower generation time if critical evidence gets dropped. Measure faithfulness, correctness, and citation coverage alongside latency.

## 19. Optimizing Pre- and Post-Model Steps

Query transformation, history loading, deduplication, citation building, and response validation also consume time. If these steps take a large share:

- Skip query rewriting for standalone questions.
- Load only the conversation history needed within the token budget.
- Use stable IDs to deduplicate within a turn rather than comparing full text.
- Build citation metadata from the existing evidence registry, avoiding repeated source lookups.
- Validate deterministic conditions first; use an LLM judge only when semantic evaluation is required.
- Run independent steps in parallel if doing so preserves ordering and security boundaries.

Do not run citation validation after already sending the response if the product requires valid citations before publishing. If streaming is needed, design explicit completion events and states.

## 20. Latency, Throughput, and Concurrency

Reducing single-request latency does not guarantee the system can serve more requests. Under higher concurrency, providers may rate-limit, database connection pools can exhaust, and executor queues can grow long.

Track concurrently:

- Request throughput (requests/second).
- In-flight requests.
- Queue wait and active workers.
- Connection pool usage.
- Provider rate limits/retries.
- Error, timeout, and cancellation rates.
- p50/p95/p99 per stage.

If a stage has high latency and high concurrency, inspect downstream limits. Do not expand thread pools unboundedly; doing so can pile more requests onto an already overloaded backend.

## 21. Latency and Cost Must Be Evaluated Together

Latency and cost are related but not identical. One model call can be fast yet expensive; a batch embedding job can increase throughput while raising wait time. Record cost by stage:

| Stage | Cost components |
|---|---|
| Document embedding | Corpus input tokens/records, number of re-embeddings |
| Query embedding | Number of queries, tokens, and cache hit/miss |
| Retrieval | Vector database resources, compute, storage, and network |
| Reranking | Candidate count, input tokens, and model call count |
| Generation | Input tokens, output tokens, model pricing, and retries |
| Evaluation | Number of LLM judge runs and evidence volume sent to evaluators |

A simple estimation formula:

\[
C_{request} = C_{query\_embedding} + C_{retrieval}
             + C_{rerank} + C_{generation} + C_{evaluation}
\]

Vector database cost may be billed by time/resources or allocated per request depending on the billing model. Do not add an assumed unit price if the provider does not publish per-request pricing; use actual usage and pricing from your deployment environment.

## 22. Building a Stage-by-Stage Dashboard

An operational dashboard should include these groups:

**Latency:** end-to-end p50/p95/p99; embedding p95; retrieval p95; rerank p95; generation TTFT and total duration.

**Volume:** request rate, query count, candidate count, document count, output token count, and concurrent requests.

**Quality:** Recall@k, MRR/nDCG, citation coverage, faithfulness, abstention rate, and error rate.

**Cost:** embedding tokens, rerank tokens, generation input/output tokens, provider calls, and cost per successful answer.

**Reliability:** timeouts, retries, rate limits, empty retrieval, cancellations, and errors by backend/provider.

The dashboard should support filtering by model version, vector backend, application release, and request type. Bound label counts so metrics do not grow unboundedly in cardinality.

## 23. Bottleneck Investigation Workflow

When end-to-end p95 rises, investigate in order:

1. Compare the end-to-end trace against the baseline to find the span that grew the most.
2. Determine whether the increase is in execution time or queue/network time.
3. Check whether call counts, candidate counts, input/output tokens, or retries changed.
4. Correlate backend metrics with client spans.
5. Check retrieval and answer quality to see what work can be safely reduced.
6. Test a single change on the same workload set.
7. Compare latency, throughput, cost, and quality before and after.
8. Keep the change only if it meets the goal without degrading quality or reliability beyond thresholds.

Interpretation examples:

| Observation | Investigation direction |
|---|---|
| Query embedding p95 rises, vector search stable | Provider, network, rate limits, connections, and batching |
| Retrieval p95 rises, query embedding stable | Index, filters, database load, connection pool |
| Rerank p95 grows with candidate count | Candidate budget, provider, batching, and model size |
| TTFT rises while retrieval is stable | Chat model queue, prompt size, provider/network |
| Total generation grows with output tokens | Output length, model throughput, and token limits |
| End-to-end rises while individual stages are stable | Ingress queue, scheduler, serialization, or network |

## 24. Example Request Analysis

Suppose a request trace records these durations:

| Stage | Duration |
|---|---:|
| Queue and validation | 70 ms |
| Query embedding | 140 ms |
| Vector retrieval | 210 ms |
| Reranking 30 candidates | 480 ms |
| Context assembly | 45 ms |
| Generation | 1,650 ms |
| Citation validation and serialization | 55 ms |
| **End-to-end** | **2,650 ms** |

In this example, generation takes most of the time, and reranking is the second largest stage. You could try reducing candidates from 30 to 15, but you must verify Recall@candidate and MRR after reranking. If quality does not drop, that change could save nearly half of the rerank time. If generation is the bottleneck, measure TTFT, prompt tokens, and output tokens before switching models.

Do not place nested span measurements into this table as if they were independent. The table is only valid when stages are measured over non-overlapping intervals or computed as exclusive durations.

## 25. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| There is only one kind of embedding latency | Document embedding usually belongs to ingestion; query embedding belongs to the online path |
| `similaritySearch` duration is pure vector search | The adapter may embed the query internally, so the timer includes embedding |
| Sum of span durations equals end-to-end latency | Nested or parallel spans make the sum differ from wall-clock time |
| Average latency is enough for evaluation | p95/p99 reveal tail latency and slow requests |
| Streaming makes generation faster | Streaming mainly improves perceived TTFT; total duration may stay unchanged |
| Lowering `topK` is always an optimization | It can lower recall and drop necessary evidence |
| More candidates for the reranker is always better | More candidates raise latency/cost; balance against quality |
| Larger thread pools always raise throughput | They can overload downstream systems and lengthen queues |
| Query caching can bypass ACLs | Permissions must still be enforced at retrieval and when opening citations |
| Optimizing latency means optimizing cost | Models, tokens, databases, and compute have different billing structures |
| Testing on one request proves performance | You need representative workloads, latency distributions, and quality checks |

## 26. Implementation Checklist

- [ ] Mapped the critical path from request to response.
- [ ] Separated document embedding from query embedding.
- [ ] Measured query transformation, embedding, retrieval, rerank, context, and generation separately.
- [ ] Verified whether the retrieval timer includes internal embedding.
- [ ] Used Micrometer metrics/tracing or equivalent instrumentation.
- [ ] Distinguished inclusive from exclusive span durations.
- [ ] Measured queue wait, execution time, network, and retries where needed.
- [ ] Tracked p50, p95, p99, and end-to-end latency.
- [ ] For streaming, measured TTFT, chunk latency, and total duration.
- [ ] Recorded candidate count, topK, context tokens, and output tokens.
- [ ] Kept high-cardinality query, user, tenant, or document IDs out of metric tags.
- [ ] Established a baseline on a representative workload and corpus.
- [ ] Re-evaluated recall, citations, and answer quality after every performance change.
- [ ] Tracked cost across embedding, retrieval, reranking, generation, and evaluation.
- [ ] Checked concurrency, queues, connection pools, and downstream rate limits.
- [ ] Separated ingestion time from Q&A request latency.

To optimize RAG in the right place, first break down latency along the critical path. Measure query embedding, vector retrieval, reranking, context assembly, and generation separately, while keeping ingestion document embedding separate from online requests. Use metrics to track distributions across many requests and tracing to pinpoint causes in an individual request. Every change—such as reducing topK, candidate count, prompt tokens, or switching models—must be evaluated alongside recall, citations, faithfulness, throughput, and cost to ensure the system becomes faster while still answering from evidence.
