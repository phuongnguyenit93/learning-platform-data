# Decomposing Latency into Source Reading, Embedding Generation, Writing, and Querying

A RAG pipeline can return accurate results and still be slow because processing time is spread across multiple systems: reading files or fetching remote content, parsing and chunking, calling the embedding service, writing vectors to the store, then generating an embedding for the query and searching for matching vectors. Measuring only the total request duration tells you how long the user had to wait, but not which stage accounts for most of the latency.

In this Spring AI module, <code>EmbeddingModel</code> is responsible for converting text into vectors and <code>VectorStore</code> stores, filters, and searches vectors by semantic similarity. Those two components sit inside a broader workflow consisting of source reading, document preparation, data writing, and retrieval. Latency decomposition helps identify the true bottleneck, choose the right optimization, and verify that a change improves user experience without degrading retrieval quality.

This lesson establishes how to measure each stage of ingest and query separately, explains how to interpret metrics when Spring AI or an adapter bundles multiple stages into a single call, and presents an analysis workflow built from traces, metrics, and load tests.

## 1. Two Flows to Measure

Ingest and query should not be treated as the same type of request with identical characteristics. Ingest typically processes many documents, can run in the background in batches, and is affected by source size. Query usually sits on the interactive response path, processes a single question, and has strict latency requirements.

### 1.1. The Ingest Flow

A typical data ingestion flow includes:

1. Receiving the job and waiting for its turn to be processed.
2. Reading the source: fetching files from object storage, reading the filesystem, calling a connector, or downloading web content.
3. Parsing and normalization: decoding formats, extracting text, and cleaning content.
4. Chunking and generating metadata.
5. Generating embeddings for the chunks.
6. Writing documents/vectors into <code>VectorStore</code>.
7. Confirming status and updating the manifest or checkpoint.

The duration of a sequential job can be modeled as follows:

\[
T_{\text{ingest}} =
T_{\text{queue}} +
T_{\text{source}} +
T_{\text{parse}} +
T_{\text{chunk}} +
T_{\text{embedding}} +
T_{\text{write}} +
T_{\text{finalize}}
\]

If chunks are processed in parallel, the actual total duration depends on the critical path of the branches, resource wait times, and contention levels. In that case, you cannot simply sum the CPU time of all workers to infer how long the user has to wait.

### 1.2. The Query Flow

A semantic search query typically consists of these steps:

1. Authenticating the user and determining tenant/access permissions.
2. Preparing the question, metadata filters, and search parameters.
3. Generating an embedding for the question.
4. Finding the nearest vectors in <code>VectorStore</code>.
5. Applying score thresholds, additional permission filtering, sorting, or reranking.
6. Preparing document passages to pass to the answer generation step if the application includes one.

A commonly used decomposition model:

\[
T_{\text{query}} =
T_{\text{auth}} +
T_{\text{query-embedding}} +
T_{\text{vector-search}} +
T_{\text{post-process}}
\]

Time spent calling the LLM to generate the answer should be measured as a separate stage. Merging it into vector query time can lead the operations team to optimize the wrong component.

### 1.3. Observability Diagram

~~~mermaid
flowchart TD
    A[Ingest job] --> Q[Queue wait]
    Q --> S[Read source]
    S --> P[Parse and normalize]
    P --> C[Chunk and metadata]
    C --> E[Create embeddings]
    E --> W[Write VectorStore]
    W --> F[Finalize and checkpoint]

    U[User query] --> AU[Auth and policy]
    AU --> QE[Query embedding]
    QE --> VS[Vector search]
    VS --> PP[Filter and rerank]
    PP --> R[Retrieved documents]
~~~

Each edge needs a clear measurement boundary. For example, if a timer starts before downloading a file and ends after chunking, that metric represents read plus parse time; it cannot be labeled as source read time.

## 2. Defining Consistent Timestamps

Before adding metrics, agree on the exact start and end points for each stage. If each team defines them differently, dashboards will not be comparable across versions.

| Stage | Start Measuring | Stop Measuring | What to Distinguish |
|---|---|---|---|
| Queue wait | Job is accepted | Worker starts processing | Scheduling wait time, not source read time |
| Source read | Start fetching bytes or content | Full source data received | Network, storage, and retry time |
| Parse | Start decoding/extracting | Normalized text produced | Parser CPU, format errors, memory |
| Chunk | Start splitting text | Chunk list completed | Chunk count, size, and overlap rules |
| Embedding | Send request to model | All vectors received | Internal queue, network, provider, and batch |
| Vector write | Start sending data to save | Adapter confirms completion | Pool wait, DB, index, and batch |
| Query embedding | Start encoding question | Query vector received | Cache hit/miss and provider latency |
| Vector search | Start querying backend | Result list received | Filter, index, topK, and data transfer |
| Post-process | Start processing results | Final document set ready | Additional ACL, threshold, rerank |

A request may have multiple attempts. Record the duration of each attempt separately along with the total stage duration, and count the number of retries. Recording only the total duration makes a slow call caused by retries hard to distinguish from a genuinely slow single call.

Use a monotonic clock to measure elapsed time within a process. Do not take two wall-clock timestamps from different machines and subtract them without accounting for clock skew. With distributed tracing, rely on spans and parent/child relationships to read per-component durations.

Distinguish three quantities:

- **Latency:** time to complete an operation or request.
- **Throughput:** number of documents, chunks, batches, or queries completed per unit of time.
- **Queue depth / wait:** amount of pending work and wait time before being processed.

A worker can have low per-batch latency but poor overall throughput because it only runs one batch at a time. Conversely, increasing concurrency can raise throughput while increasing p95 latency due to provider throttling or connection pool saturation.

## 3. Choosing Metrics to Answer Operational Questions

You do not need to create hundreds of metrics right away. Start with a set sufficient to answer: which stage is slow, which source type is slow, how much volume is processed, and whether errors are rising.

### 3.1. Timers for Each Stage

Example metric names:

| Metric | Meaning |
|---|---|
| <code>rag.stage.duration</code> | Execution time of a stage |
| <code>rag.stage.items</code> | Number of items passing through the stage |
| <code>rag.embedding.tokens</code> | Number of tokens sent to the model if provided by the provider |
| <code>rag.embedding.batch.size</code> | Number of texts in a batch |
| <code>rag.vectorstore.documents</code> | Number of documents written or returned |
| <code>rag.pipeline.failures</code> | Number of failures by stage and error group |
| <code>rag.pipeline.retries</code> | Number of retries |
| <code>rag.queue.wait</code> | Wait time before worker processing |

Timers should provide count, total time, and latency distribution. Track p50, p95, p99 alongside sample count. Averages can be useful for calculating total resource consumption, but they easily hide a group of very slow requests.

For example, an embedding p50 of 180 ms and p95 of 1.4 s indicates that most requests complete quickly, but the tail has an issue. Inspect batch size, token count, provider responses, retries, and concurrency to find the root cause.

### 3.2. Work Size Alongside Duration

Measuring time alone is not enough. Generating embeddings for 8 chunks and generating embeddings for 128 chunks cannot be compared directly. Attach item count, character or token count, page count, and byte size to appropriate logs or metrics.

Useful measurements include:

- Duration per batch and number of texts in the batch.
- Duration per chunk, explicitly noting whether it is amortized time or actual time.
- Tokens per request and total tokens per minute.
- Bytes downloaded, pages parsed, and chunks produced.
- Documents successfully written and documents returned in a query.

Do not create metric labels from <code>document_id</code>, <code>source_id</code>, full URLs, query text, tenant IDs, or values with unbounded cardinality. High cardinality increases memory usage and metrics system cost. Use controlled logs or traces to look up specific IDs; metrics should only use bounded categorical labels such as <code>stage</code>, <code>source_type</code>, <code>provider</code>, <code>outcome</code>, or <code>operation</code>.

### 3.3. Histograms and Percentiles

Percentiles show the latency of the majority of requests as well as the tail. p95 = 900 ms means 95% of observed samples do not exceed 900 ms within the statistical window; it does not mean every request completes below that threshold.

Choose a time window with enough samples. A p99 calculated from a handful of requests is unreliable. When comparing two versions, keep load, dataset, cache state, batch size, and observation window constant.

Do not sum stage p95 values to produce an end-to-end p95. Percentiles are properties of distributions; individual stage percentiles may come from different requests. Measure an additional end-to-end timer for each job/query and use traces of the same request to determine which stage contributed to that request's latency.

## 4. Measuring with Micrometer in Spring Boot

Spring Boot typically uses Micrometer to export metrics to an observability system. You can wrap a business boundary with a Timer to record both success and failure cases. The following example uses a small helper to avoid repeating timer start/stop logic.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class StageMetrics {

    private final MeterRegistry registry;

    public StageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String stage, Supplier<T> operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return operation.get();
        } finally {
            sample.stop(Timer.builder("rag.stage.duration")
                    .tag("stage", stage)
                    .register(registry));
        }
    }

    public void record(String stage, Runnable operation) {
        record(stage, () -> {
            operation.run();
            return null;
        });
    }
}
~~~

The timer is stopped in <code>finally</code>, so both successful runs and runs that throw exceptions are included in the duration distribution. The system needs a separate metric to count errors; a timer by itself does not indicate whether an operation succeeded or failed.

You can place measurement boundaries around application code you control:

~~~java
List<RawSource> rawSources = metrics.record(
        "source.read",
        () -> sourceReader.read(sourceId)
);

List<Document> documents = metrics.record(
        "document.parse_chunk",
        () -> documentProcessor.parseAndChunk(rawSources)
);

metrics.record(
        "vectorstore.add",
        () -> vectorStore.add(documents)
);
~~~

This is a structural example; <code>RawSource</code>, <code>sourceReader</code>, and <code>documentProcessor</code> are application abstractions. When applying this to real code, align timer boundaries with the start and end points agreed upon earlier. If <code>parseAndChunk</code> also includes file reading, separate the two operations at the implementation layer to measure them individually.

### 4.1. Distinguishing Add Time from Embedding and Vector Write Time

A common source of confusion is the <code>VectorStore.add(documents)</code> call. For many adapters, this operation calls <code>EmbeddingModel</code> internally to generate vectors before writing to the backend. Therefore, a timer around <code>add</code> may include embedding, serialization, network, and vector writing.

If you only have a <code>vectorstore.add</code> timer, name and interpret it as the total latency of the add operation. Do not conclude that it represents pure database write time.

To decompose further:

1. Measure the <code>EmbeddingModel</code> call on the exact bean/decorator used by the adapter.
2. Measure command dispatch and backend response using adapter, JDBC, HTTP client, or database instrumentation.
3. Use traces to see how the embedding span and database span sit inside the add operation.
4. Check whether the adapter performs batched embedding, batched writing, or asynchronous flushing/indexing.

Some architectures call <code>EmbeddingModel.embed(...)</code> explicitly and then send vectors to a lower-level storage API. In that architecture, embedding and writing can be measured directly and separately. However, do not call embed first and then call <code>VectorStore.add(documents)</code> if the adapter generates embeddings again; that increases cost and skews measurements.

### 4.2. Measuring Query Embedding and Vector Search Separately

Similarly, <code>VectorStore.similaritySearch(searchRequest)</code> may generate the query embedding internally before querying the backend. In that case, an outer timer measures the entire search flow, not just the database query time.

To decompose a query:

- Measure the <code>EmbeddingModel</code> used by the adapter to create the query vector.
- Use vector database or adapter instrumentation to measure search execution time.
- If the adapter supports querying with a pre-computed vector API, measure those two boundaries separately around that API.
- Keep an overall timer around the similarity search operation to know the latency actually experienced by the caller.

Do not subtract embedding p95 from total duration to estimate database p95. Percentiles cannot be subtracted that way. Use child spans from the same trace or separate histograms and backend measurements.

### 4.3. Counting Items and Batch Sizes

You can record the number of items passing through a stage using a Counter or DistributionSummary. For example:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class BatchMetrics {

    private final DistributionSummary embeddingBatchSize;

    public BatchMetrics(MeterRegistry registry) {
        this.embeddingBatchSize = DistributionSummary
                .builder("rag.embedding.batch.size")
                .register(registry);
    }

    public void recordEmbeddingBatch(int itemCount) {
        embeddingBatchSize.record(itemCount);
    }
}
~~~

Create meters once at initialization or let Micrometer manage meters via the registry; avoid creating different meter configurations per request. If you need the count of successful items, increment a Counter after the stage completes. If you need to track failed items, record failed item counts or batch status separately.

## 5. Using Traces to Inspect a Request's Path

Metrics answer "what is happening at scale?". Traces answer "which steps did this request go through and where did it wait?". An ingest trace might contain spans such as:

- <code>source.read</code>: downloading content from storage or a connector.
- <code>document.parse</code>: decoding and extracting.
- <code>document.chunk</code>: splitting passages and creating metadata.
- <code>embedding.create</code>: calling the provider to generate vectors.
- <code>vectorstore.write</code>: sending data to the vector store.
- <code>pipeline.finalize</code>: updating status and checkpoint.

For queries, create spans for authentication, query embedding, vector search, and post-processing. Use parent/child spans to preserve the relationship between the request and infrastructure calls.

If a stage calls multiple services, child spans help distinguish in-application processing time from external wait time. For example, <code>embedding.create</code> may have an underlying HTTP client span. In that case, clearly distinguish which span measures total duration and which measures network time to avoid double counting.

Do not put document content, prompts, API keys, access tokens, or URLs with query strings containing secrets into span attributes. You can record <code>source_type</code>, <code>provider</code>, <code>model_family</code>, batch size, token count, and non-sensitive correlation IDs. For source identifiers or document IDs, use controlled logs or pseudonymized IDs if lookup is needed.

When enabling Spring AI, Spring Boot, Micrometer, or adapter instrumentation, verify whether the actual version and component emit observations. Do not assume every vector store exports the exact same set of spans. If a needed measurement boundary is missing, add instrumentation at the service or adapter managed by the application.

## 6. Analyzing Each Stage Individually

### 6.1. Reading Sources

Source read time may include DNS lookup, TCP/TLS handshake, connector authentication, storage wait, byte transfer, and retries. Measure total read time alongside data size, call count, and bytes received.

Common signals:

- p95 increases with file size: bandwidth, file download, or storage throughput may be the bottleneck.
- High duration but low byte count: may be waiting on DNS, TLS, rate limits, connector overhead, or metadata requests.
- Only one source type is slow: inspect that connector, storage region, API limits, and network placement separately.
- High queue wait while source read is low: speeding up source reads will not solve the problem; check worker concurrency and scheduling.

Appropriate optimizations may include streaming reads, connection reuse, bounded parallel downloads, or placing workers close to storage. Do not download with unbounded concurrency: that can exhaust sockets, bandwidth, and source quotas.

### 6.2. Parsing and Chunking

Parsers can be CPU- and memory-intensive, especially for multi-page PDFs, large DOCX files, complex HTML, or malformed files. Measure parse time separately from chunking, while recording page count, character count, and chunk count.

If parsing dominates the duration, inspect which formats are slow, whether an OCR step is running, whether the parser runs synchronously on the request thread, and whether streaming processing is possible. If chunking creates too many small segments, the number of embedding calls and vectors to write increases. If chunks are too large, token cost and per-request embedding latency can rise, while retrieval quality may drop.

Do not optimize chunk size based solely on latency. Also measure recall/precision or retrieval evaluation metrics on a representative dataset to avoid unknowingly trading quality for speed.

### 6.3. Generating Embeddings

Measure duration per embedding request, text count, total tokens, batch size, provider, model, and retry count. Separate payload preparation time, connection pool wait time, send/receive time, and provider processing time where corresponding data is available.

Common causes:

- Batches that are too small cause network overhead to dominate.
- Batches that are too large increase processing time, payload size, or exceed provider limits.
- Increasing concurrency triggers provider throttling or increases queue wait time.
- A few long documents produce high token counts and pull up latency.
- Retries inflate total time and can multiply load on the provider.
- Embedding caches are ineffective due to unstable cache keys or continuously changing content.

Test multiple batch sizes and concurrency levels on the same dataset. Measure throughput, p95, errors, tokens, and cost in parallel. Choose a configuration that meets throughput targets while keeping latency and error rates within limits.

If using caching, keys must accurately reflect content, model, embedding configuration, and normalization version. Do not reuse results from one model for another or reuse vectors after changing preprocessing without a compatibility policy.

### 6.4. Writing to VectorStore

Write time can include document conversion, metadata/vector serialization, connection pool wait, network, transactions, index maintenance, and backend acknowledgment. Record document count in the batch, vector dimension, metadata size, retry count, and documents actually persisted.

With PGvector, examine both application-side and PostgreSQL-side timings: connection pool wait, transactions, locks, WAL, indexes, and write queries. When indexing or vacuuming is active, latency can differ from a small test environment. Use PostgreSQL observability tools and execution plans for relevant queries when needed; application timers alone cannot explain time spent inside the database.

Increasing batch size can reduce per-document overhead, but it creates larger transactions, holds connections longer, and increases blast radius when a batch fails. Experiment with incrementally larger sizes, measuring both latency and recoverability. If the backend acknowledges writes before index updates finish, measure time-to-queryability separately and clearly document the metric semantics.

### 6.5. Vector Querying

Separate query embedding, backend search time, and post-processing if the adapter allows. Track <code>topK</code>, metadata filters, returned result count, pool wait time, cache hits, and dataset size.

With PGvector, query duration depends on vector count, dimensions, index type, search parameters, filters, and data distribution. A tenant filter can alter the number of candidate rows or index usability. Compare queries with the same filter conditions and the same topK; removing filters in a benchmark can produce results that do not reflect production paths.

If vector search is fast but total query time is slow, examine query embedding, auth, pool wait, post-filtering, or reranking. If search p95 grows as data scales, inspect query plans, indexes, and backend configuration using data close to production scale.

## 7. Reading Metrics Through an Example

Suppose an ingest job has the following illustrative timings:

| Stage | Duration |
|---|---:|
| Queue wait | 15 ms |
| Read source | 120 ms |
| Parse and chunk | 40 ms |
| Create embeddings | 600 ms |
| Write VectorStore | 180 ms |
| Finalize | 25 ms |
| **Total** | **980 ms** |

In this example, embedding accounts for most of the sequential processing time. The team can test batch sizes, reduce provider call overhead, or set reasonable concurrency limits. However, re-measure p95 and throughput after the change; if the provider begins throttling, total latency can worsen even with larger batches.

A query might have illustrative numbers:

| Stage | Duration |
|---|---:|
| Auth and filter construction | 20 ms |
| Query embedding | 210 ms |
| Vector search | 35 ms |
| Post-process | 15 ms |
| **Total** | **280 ms** |

Here vector search is only a small fraction. Optimizing the PGvector index may not significantly improve total latency if query embedding is the dominant component. These numbers only illustrate how to read measurements; they are not benchmarks or performance guarantees for Spring AI.

## 8. Quick Diagnosis Matrix

| Symptom | Where to Check | Actions to Try |
|---|---|---|
| Slow ingest, high source read | Storage, connector, DNS, network, retries | Measure bytes and requests; reuse connections; bound parallel downloads |
| High parse, low embedding | Parser, OCR, formats, CPU/memory | Separate parsers by format; background processing; optimize extraction step |
| High embedding, small batch | Network overhead, provider, batch size | Test larger batches within limits; measure tokens and throughput |
| High embedding p95, stable p50 | Long documents, throttling, retries, concurrency | Group by token count; reduce contention; inspect retries and quotas |
| High vector write | Connection pool, transaction, index, backend | Measure pool wait and DB time; test batching; inspect locks and indexes |
| High total query, low search | Query embedding, auth, post-process | Measure child spans; check caching and filter construction |
| Search grows with data size | Index, dimension, filter, topK, query plan | Inspect query plans and index settings with realistic data |
| Low throughput despite low latency | Worker concurrency, queue, batch scheduling | Increase workers with bounds; check downstream capacity |
| p95 increases as concurrency increases | Provider throttling, pool exhaustion, contention | Reduce concurrency; add backpressure; run stepped load tests |
| Dashboard shows fast, user waits long | Queue, frontend/network, omitted LLM step or serialization | Measure end-to-end at request boundary and trace full flow |

Do not draw conclusions from a single chart. Correlate latency with work count, data size, error rate, retries, queue depth, and system load over the same time window.

## 9. Designing Repeatable Performance Tests

A meaningful test must fix or record the factors that affect results:

- A dataset representative of real document types and sizes.
- Versions of the application, Spring AI, adapter, provider, and model.
- Chunk size, overlap, metadata, and filters.
- Batch size, worker concurrency, and connection pool settings.
- Warm/cold cache, index state, and VectorStore size.
- TopK, filters, and query distribution.
- Network region, machine specs, CPU/memory limits, and provider quotas.

Run tests in phases: warm-up, steady load, stepped load increase, sustained target load, and post-load verification. Test ingest and query separately first to characterize each flow; then run mixed workloads to uncover CPU, connection pool, provider quota, and I/O contention.

Record p50/p95/p99, throughput, error rate, retries, queue wait, and resource utilization. Run long enough to collect sufficient samples, but do not use long durations to mask errors. If external providers or data are unstable, document test limitations and repeat runs to confirm trends.

When comparing before and after, change one group of variables at a time. Changing batch size, chunk size, concurrency, and index settings simultaneously makes it hard to identify which factor caused an improvement or regression.

## 10. Pitfalls When Reading and Aggregating Metrics

Several measurement mistakes commonly lead to wrong conclusions:

1. **Setting timers too wide:** a source read timer actually includes parsing or retries.
2. **Double-counting nested durations:** a vectorstore add timer includes embedding; adding the embedding timer on top counts the same interval twice.
3. **Summing percentiles:** stage p95s do not add up to end-to-end p95.
4. **Not measuring queue wait:** worker latency is low while jobs sit waiting for a long time before starting.
5. **Not bucketing by size:** batches of 10 and batches of 500 are mixed into a single distribution.
6. **Looking only at averages:** a group of slow requests is masked by many fast ones.
7. **Mixing warm-up and steady state:** caches, connection pools, and JIT make initial results differ from steady load.
8. **Adding high-cardinality labels:** metrics grow uncontrollably and dashboards become sluggish.
9. **Measuring method return instead of work completion:** with <code>CompletableFuture</code> or reactive pipelines, future creation time is not completion time.
10. **Ignoring retries and failures:** measuring only successful requests can make the system look faster than it really is.

For asynchronous processing, the timer must stop when the stage actually finishes. With <code>CompletableFuture</code>, you can attach stopping the timer inside <code>whenComplete</code>. With reactive pipelines, use Reactor-compatible instrumentation and ensure duration is measured from subscription to terminal signal. Do not wrap publisher creation in a timer and treat it as execution time.

## 11. Workflow for Finding Bottlenecks in Production

When latency increases, follow a verifiable sequence:

1. Identify the affected flow: ingest, query, or both; determine start time and scope of users/source types.
2. Compare end-to-end p50/p95/p99 against baseline and verify sample counts.
3. Open traces of slow requests to find the longest span on the critical path.
4. Correlate stage metrics with batch size, tokens, bytes, topK, retries, and queue depth.
5. Check resources and dependencies: CPU, memory, network, pools, provider quotas, database locks/indexes.
6. Formulate a measurable hypothesis and change one factor in a test environment or limited rollout.
7. Re-measure with the same dataset and load; inspect latency, throughput, errors, and retrieval quality.
8. Keep the change if targets are met; otherwise revert and document the result to avoid repeating invalid hypotheses.

Set alert thresholds according to the SLO of each flow and stage. For example, interactive queries may need p95 alerts over a short window, whereas background ingest needs monitoring on queue age and job completion time. Choose thresholds based on baselines and product requirements; do not apply one latency number across all sources and operation types.

## 12. Implementation Checklist

- [ ] Separate end-to-end timers exist for ingest jobs and queries.
- [ ] Measurement boundaries exist for source read, parse/chunk, embedding, vector write, and query.
- [ ] Queue wait, retries, and per-attempt durations are measured.
- [ ] Appropriate byte counts, page counts, chunk counts, batch sizes, and token counts are recorded.
- [ ] Total <code>VectorStore.add</code> latency is distinguished from embedding and backend write time.
- [ ] Verified whether the adapter generates query embeddings inside <code>similaritySearch</code>.
- [ ] Percentile and throughput metrics are used rather than averages alone.
- [ ] Metric labels have bounded cardinality and contain no sensitive data.
- [ ] Traces include per-stage spans and do not record prompts, documents, or credentials.
- [ ] Performance tests use repeatable datasets, configurations, loads, and cache states.
- [ ] After optimization, latency, throughput, error rates, and retrieval quality are re-evaluated.

Latency decomposition helps development teams see the real cost of every step from data source to retrieved results. When boundaries are measured accurately and timers are combined with traces and work sizes, you can determine whether time is spent in reading sources, processing documents, generating embeddings, writing vectors, or querying. In Spring AI, pay particular attention to adapters that bundle embedding and vector operations into a single call so causes are not misattributed. Consistent and repeatable measurements are the foundation for optimizing performance while preserving semantic search quality.
