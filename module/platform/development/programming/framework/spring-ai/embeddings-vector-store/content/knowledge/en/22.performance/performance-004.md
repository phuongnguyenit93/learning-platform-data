# Limiting Concurrency and Applying Backpressure When Downstream Receivers Slow Down

Semantic search applications typically process multiple sequential stages: receiving documents, chunking, calling `EmbeddingModel` to generate vectors, writing data to `VectorStore`, and serving similarity queries. Each step has its own throughput capacity and latency profile. When a downstream component slows down, upstream tasks continuing to push work can cause queues to grow rapidly, exhaust memory, hold onto connections, and make the entire application unresponsive.

Concurrency limits and backpressure help the system keep work-in-progress within controllable bounds. When a receiver slows down, the sender must slow its dispatch rate, place work into a bounded queue, or reject additional work so callers can retry later. The goal is to protect `EmbeddingModel`, `VectorStore`, and application resources while maintaining predictable latency.

This lesson covers how to design concurrency limits for embedding and vector search pipelines in Spring AI, how to size queues, how to handle downstream slowdowns, and how to measure and tune limits in production environments.

## 1. Understanding What Happens When Send Rate Exceeds Processing Rate

Suppose a worker reads documents and produces 500 chunks per minute. The worker sends chunks to the embedding service and then forwards vectors to `VectorStore`. If `EmbeddingModel` processes 400 chunks per minute, pending work grows by about 100 chunks per minute. If `VectorStore` can only write 250 vectors per minute, the bottleneck shifts to the write step. Adding more upstream workers does not make the system faster; it only causes more intermediate results to pile up in memory.

Common symptoms:

- Pending requests or tasks queued in executors grow continuously.
- Heap memory climbs due to holding chunk text, embeddings, metadata, or unwritten batch results.
- HTTP connections, connection pools, or threads are held open for long durations.
- p95 and p99 latency spike even though successful completion throughput does not increase.
- The embedding provider returns 429 or overload errors; `VectorStore` times out or writes slowly.
- Retries add more requests, creating a load amplification loop.
- Ingest jobs consume shared resources, slowing down online search queries as well.

The root cause is that the admission rate exceeds the completion rate over a sustained period. If queues are unbounded, the system shifts pressure from the receiver onto the sender's memory and threads. Backpressure pushes that pressure back to the source generating the work.

## 2. Distinguishing Concurrency, Throughput, and Rate Limits

These three concepts are related but address different constraints:

| Concept | Meaning | Example |
|---|---|---|
| Concurrency | Number of tasks executing at the same instant | At most 12 embedding requests in flight |
| Throughput | Number of tasks completed per unit of time | 30 batches per second |
| Rate limit | Limit on dispatch rate over time | 600 requests per minute or 100,000 tokens per minute |

Concurrency limits protect resources and parallel processing capacity. Rate limits enforce provider quotas or service caps. Throughput is an outcome of task size, latency, concurrency, and downstream capacity. Setting only one of the three limits is usually insufficient.

For instance, an embedding service may allow 20 concurrent requests while capping requests at 600 per minute. If each request finishes in 100 ms, 20 concurrent requests can exceed the per-minute quota. Conversely, if each request takes 5 seconds, the 600-requests-per-minute quota may not be reached even when concurrency is low. You need to control both in-flight requests and request initiation rate.

For embeddings, you must also track token count. A request with 10 short chunks and a request with 10 long chunks have the same item count but vastly different token consumption. Thus, a throttler may require a dual budget: requests and tokens.

## 3. Using Little's Law to Estimate Initial Concurrency

Little's Law describes the relationship between average work in the system, completion rate, and residence time:

\[
L = \lambda \times W
\]

Be consistent about the measurement boundary of W: if W covers only backend processing time, then L corresponds to tasks actively executing; if W includes queue wait time, then L includes queued tasks as well.

Where:

- \(L\) is the average number of tasks being processed or waiting within the measured boundary.
- \(\lambda\) is the average completion rate, measured in tasks per second.
- \(W\) is the average time a task spends within that boundary.

If a service must process 24 requests per second and average processing time is 0.5 seconds, the average number of in-flight requests is approximately 12. This is a starting point for concurrency testing, not a universal default configuration for every system.

When choosing limits, also consider:

- p95/p99 latency and temporal variance.
- Provider concurrency, RPM, TPM, and batch size limits.
- Maximum connections in HTTP clients and connection pools.
- CPU, heap, thread count, and `VectorStore` write/search capacity.
- Number of application replicas calling the same provider.
- Request latency budgets and maximum acceptable queue wait time.

Do not plug p99 into Little's Law as the average time and treat the result as an exact limit. Use average figures to estimate steady-state load, then test against realistic latency distributions and set safe limits below the measured maximum capacity.

For example, if the target is 24 requests per second, average processing time is 0.5 seconds, and the initial limit is 12 concurrent requests, completion capacity can drop sharply when latency rises to 1.5 seconds. Queues absorb short bursts, but they cannot compensate for prolonged overload.

## 4. Setting Separate Limits per Stage

A Spring AI pipeline has multiple stages with different resource profiles. Do not share one large pool across all work because one slow stage can exhaust threads needed by other stages.

~~~mermaid
flowchart LR
    A["Document sources"] --> B["Bounded ingest queue"]
    B --> C["Chunking and normalization"]
    C --> D["EmbeddingModel<br/>concurrency limit E"]
    D --> Q["Bounded vector queue"]
    Q --> V["VectorStore<br/>concurrency limit V"]
    V --> R["Finalize and checkpoint"]
    U["Online query"] --> QE["Query embedding<br/>separate bulkhead"]
    QE --> S["VectorStore search<br/>separate pool/limit"]
    S --> O["Retrieved results"]
~~~

Consider at least the following limits:

| Stage | Resource to Protect | Appropriate Limit Mechanism |
|---|---|---|
| Document intake | Request threads, memory, and job storage | Request quotas, durable queues, size limits |
| Chunking | CPU, heap, and text memory | Bounded worker pool, document size limits |
| Calling `EmbeddingModel` | API quotas, tokens, HTTP connections | Semaphore/bulkhead, rate limiter, bounded batches |
| Writing `VectorStore` | DB connections, write and index capacity | Dedicated pool, bounded batches, capped writers |
| Query embedding | Latency budget and API quotas | Separate query bulkhead, short timeouts |
| Similarity search | CPU, connection pool, and query latency | Concurrent query cap, timeouts, `topK` cap |

In particular, reserve dedicated capacity for online queries. If ingest tasks occupy the entire connection pool or all threads, users may be unable to search even while data continues being loaded. You can use separate executors, semaphores, or pools for ingest and query while monitoring total combined load so both pools together do not exceed actual backend capacity.

## 5. Using Bounded Queues and Explicit Rejection Policies

A bounded queue establishes a clear ceiling on pending work. When the queue is full, the system must behave deterministically: reject, pause admission, or spill work to controlled durable storage.

An illustrative executor configuration:

~~~java
@Configuration
public class IngestionExecutorConfiguration {

    @Bean("embeddingExecutor")
    public ThreadPoolTaskExecutor embeddingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(40);
        executor.setThreadNamePrefix("embedding-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }

    @Bean("vectorWriteExecutor")
    public ThreadPoolTaskExecutor vectorWriteExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("vector-write-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
~~~

The numbers in this example are starter settings for illustration. Measure embedding call duration, `VectorStore` write duration, batch size, and replica count before choosing production values.

With `ThreadPoolExecutor`, once active threads reach `corePoolSize`, new tasks are typically placed into the queue first. Only when the queue is full does the executor grow threads up to `maxPoolSize`. Consequently, a `queueCapacity` of 40 can hold 40 queued tasks before spawning extra threads. If low queue wait latency is required, choose a small queue and an appropriate `maxPoolSize`; do not just raise `maxPoolSize` while overlooking this queueing order.

`AbortPolicy` rejects submissions when the executor is saturated. At the API layer, this can be translated into a 429 or 503 response with appropriate retry guidance. For durably persisted ingest jobs, the worker can stop pulling additional jobs and let the broker hold pending work. Never catch a rejection exception and silently drop the task.

`CallerRunsPolicy` is sometimes used to apply backpressure because the submitting thread executes the task itself when the pool is full. However, if the submitting thread is a web server request thread, this can exhaust request-handling threads. Use it only when it is clear which threads may run tasks and task execution time is bounded.

In-memory queues do not replace durable queues. If ingestion must survive restarts, persist jobs to a broker or database first, then have workers pull work according to their processing capacity. Bounded executors can then throttle work inside each worker.

## 6. Using Semaphores or Bulkheads to Limit Backend Calls

An executor bounds tasks within a single pool. A semaphore bounds concurrent calls occupying a specific resource, even when tasks arrive from multiple different threads. This is a straightforward way to build a bulkhead around `EmbeddingModel` or `VectorStore`.

~~~java
@Component
public class BoundedEmbeddingGateway {

    private final EmbeddingModel embeddingModel;
    private final Semaphore permits = new Semaphore(12);

    public BoundedEmbeddingGateway(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public List<float[]> embed(List<String> chunks) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new CapacityExceededException(
                    "Embedding capacity is temporarily full"
                );
            }
            return embeddingModel.embed(chunks);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new EmbeddingInterruptedException(ex);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
~~~

This example illustrates wrapping `EmbeddingModel` calls with a semaphore. The exceptions in the snippet are application-defined exceptions. The 200 ms wait timeout and 12 permits must be configured according to actual latency budgets and quotas.

For `VectorStore`, the same principle can be applied around `add` or `similaritySearch` operations. Use separate semaphores for embedding and vector writing so a slowdown in one backend stage does not consume all permits for the other stage.

The semaphore above enforces a limit within a single JVM instance. If you run 5 replicas with 12 permits each, total concurrent calls can reach 60. When a provider enforces account-wide or cluster-wide quotas, divide the budget across replicas or use a distributed rate limiter. When replica counts autoscale, recalculate budgets so combined concurrency does not exceed limits.

Bulkheads can also partition limits by tenant or priority tier. For example, one tenant submitting a massive batch should not consume all permits and starve other tenants. You can combine per-tenant quotas, global system limits, and weighted queues. Avoid creating a dedicated semaphore per tenant without bounding the number of tenants, because the management structure itself can grow uncontrollably.

## 7. Combining Concurrency with Rate Limiters and Token Budgets

Concurrency limits prevent too many requests from running at once; rate limiters control the rate at which new requests are issued. With embedding providers, track both requests per minute (RPM) and tokens per minute (TPM), as well as per-input and per-batch size caps.

A processing flow can follow this sequence:

1. Estimate tokens or read exact token counts from a tokenization step if available.
2. Verify the batch does not exceed the model's input limits.
3. Acquire request and token budget from the rate limiter.
4. Acquire a permit from the bulkhead.
5. Call `EmbeddingModel` within the configured timeout.
6. Release the permit immediately after the call completes.
7. Record metrics for tokens, duration, and outcome.

If exact token counts are unavailable prior to the call, use a conservative estimate and reconcile against token usage returned by the provider. When a batch is split into sub-batches, preserve the mapping between chunks and sources so results are recorded in the right places.

Do not hold a permit while waiting in a queue or waiting on a rate limiter. A permit represents an active call consuming backend capacity; holding it before dispatching the request reduces effective concurrency. Acquire the permit right before making the call and always release it in `finally`.

Upon receiving a 429 or `Retry-After` response, delay requests for the requested interval and reduce dispatch rate. Immediate retries only worsen overload. Per-replica local rate limiters can also overshoot global quotas when multiple replicas run concurrently; partition quotas or coordinate centrally when quotas are shared.

## 8. Designing Backpressure for Multi-Stage Ingest Pipelines

A pipeline can be split into independent stages: source reading, chunking, embedding, and vector writing. Each stage has its own workers and bounded queue. Inter-stage queues absorb short bursts, but when a downstream stage slows down and its queue reaches a threshold, the upstream stage must stop admitting additional work.

~~~mermaid
flowchart TD
    A["Job store / broker"] --> B["Consumer with bounded prefetch"]
    B --> C["Chunk workers"]
    C --> Q1["Embedding queue<br/>bounded capacity"]
    Q1 --> E["Embedding workers<br/>bulkhead + rate limit"]
    E --> Q2["Vector write queue<br/>bounded capacity"]
    Q2 --> V["VectorStore writers<br/>bulkhead"]
    V --> P["Checkpoint and ack job"]
    Q2 -->|Reaches high watermark| H["Pause admitting more embeddings"]
    H --> E
    V -->|Transient error| R["Retry with backoff"]
    R --> Q2
~~~

Key principles:

- Consumers pull only as many messages as match worker and downstream queue capacity. Avoid prefetching thousands of messages and holding them in heap.
- When the vector write queue reaches the high watermark, throttle or pause the embedding stage consumer.
- When the queue drops back to the low watermark, resume admission. Using two distinct watermarks prevents rapid pause/resume oscillation around a single threshold.
- Each stage acknowledges a job only after a durable checkpoint has been persisted according to pipeline semantics.
- If internal queues are full, workers stop pulling jobs from the broker; the broker serves as the durable waiting buffer.
- If a `VectorStore` write batch partially fails, record which chunks completed so retries do not create duplicates or lose results.

For systems using Kafka, RabbitMQ, or another broker, consumer pause, prefetch, and ack mechanics depend on the broker API. The general rule remains: never pull more work than the system can process or safely store. For single-JVM pipelines, use a fixed-capacity `BlockingQueue` where producers block or reject when full.

Avoid keeping large embedding objects in inter-stage queues for long periods. You can persist intermediate results to durable storage and pass only job IDs or manifests through the queue. This trades lower heap usage for higher I/O; balance it according to vector size, chunk counts, and storage capabilities.

## 9. Throttling by Workload Type: Ingest vs. Query

Ingest is usually background work that can wait longer and run in batches. Search queries usually sit on the user's critical path and have tighter latency budgets. Both workloads should have separate limits and priorities.

| Attribute | Ingest | Online Query |
|---|---|---|
| Objective | Complete large volumes steadily | Return results quickly |
| Waiting | Can wait in durable queues | Waits only within request budget |
| Batching | Can be larger, but must be bounded | Usually small |
| Under overload | Stop admitting jobs or defer | Fail fast, shed load, or fall back |
| Retries | Can retry durably | Strictly bounded by deadline |
| Resource priority | Background, quota-capped | Protected by dedicated pools/bulkheads |

For example, when `VectorStore` slows down, the system can throttle ingest writers down to 2 while preserving a dedicated pool of connections and concurrency for similarity search. If queries are also overloaded, the API should reject early per policy or return a designed degraded state. Never leave requests waiting indefinitely in queues.

If `EmbeddingModel` is shared between document embedding and query embedding, isolate logical quotas or bulkheads so ingest cannot starve query capacity. When a provider enforces a single shared quota, allocate priority quota to queries and cap ingest to the remaining budget.

## 10. Setting Timeouts, Deadlines, and Bounded Retries

A timeout defines the maximum time a single operation may hold resources. A deadline is the absolute cutoff by which the entire unit of work must finish. Setting per-call timeouts without an overall deadline allows retry chains to drag past what the user or job can tolerate.

A query request may have an 800 ms budget. Spending 200 ms waiting for a permit, 300 ms calling embedding, and 250 ms running similarity search already totals 750 ms before counting serialization and network overhead. The system must budget each step and stop once remaining deadline time is insufficient.

Retries are only appropriate for transient errors such as network timeouts, 429s, or certain 5xx responses. Use exponential backoff with jitter, and cap both attempt count and total retry duration. For `Retry-After`, honor the wait time requested by the server; if waiting exceeds the query deadline, return an appropriate error or move a background job to a deferred state.

Do not retry invalid data errors, dimension mismatches, misconfigurations, or oversized request errors without fixing the underlying cause. Do not stack nested retry loops across HTTP clients, SDKs, services, and job workers without calculating the worst-case total calls generated.

For ingest, use stable IDs tied to source, version, and chunk. If a timeout occurs after `VectorStore` persisted the write but before the application received the response, the state is uncertain. On retry, upsert by ID or check state to prevent duplicate records. Never raise concurrency to compensate for mounting retries.

## 11. Handling Full Queues or Slow Receivers

Behavior under saturation must be designed upfront:

| Situation | Action |
|---|---|
| Ingest queue has space | Accept job and record ID |
| Queue near high watermark | Slow down consumer rate; emit early warning |
| Queue full | Stop admitting more or return 429/503 |
| Embedding provider returns 429 | Honor `Retry-After`, reduce dispatch rate, bounded retry |
| `VectorStore` writes slowly | Reduce writers; pause upstream stage before queue hits cap |
| Connection pool exhausted | Do not spawn more waiting threads; cap concurrency and inspect pool |
| Single tenant sends traffic spike | Enforce tenant quota and preserve capacity for other tenants |
| Prolonged backend outage | Open circuit breaker; retain jobs durably or defer state |

For document ingestion APIs, two patterns are common:

**Synchronous handling:** The API accepts a request only if immediate processing capacity or bounded queue space is available. Otherwise, return 429 or 503 so the client retries as instructed. Do not return 200 before the job is durably persisted.

**Asynchronous intake:** The API writes the job to a broker or database first and returns a job ID once persisted. Workers process according to current capacity. If the job store itself hits capacity or quota limits, the API must reject new submissions and return retry guidance.

Do not use an unbounded queue to avoid rejecting requests. An unbounded queue merely delays system failure and usually makes recovery far harder.

## 12. Example Coordinating Executor, Batching, and VectorStore

The following snippet illustrates submitting a batch of documents to `VectorStore` using a bounded executor. In a real application, add durable checkpoints, rejection handling, and per-chunk result tracking:

~~~java
public class IngestionService {

    private final VectorStore vectorStore;
    private final Executor vectorWriteExecutor;

    public IngestionService(
            VectorStore vectorStore,
            @Qualifier("vectorWriteExecutor") Executor vectorWriteExecutor) {
        this.vectorStore = vectorStore;
        this.vectorWriteExecutor = vectorWriteExecutor;
    }

    public CompletableFuture<Void> indexBatch(List<Document> chunks) {
        return CompletableFuture.runAsync(() -> {
            // VectorStore is configured with the appropriate EmbeddingModel.
            // add() performs embedding and stores the Documents within a bounded task.
            vectorStore.add(chunks);
        }, vectorWriteExecutor);
    }
}
~~~

The example above lets a `VectorStore` configured with an `EmbeddingModel` generate embeddings automatically inside `add`; the entire operation runs inside a task on the bounded vector write executor. If the application needs to separate the embedding stage from the vector write stage, call `EmbeddingModel` via `BoundedEmbeddingGateway`, checkpoint the results, and use a backend write adapter capable of accepting pre-computed vectors. Do not call `VectorStore.add` in a way that triggers `EmbeddingModel` a second time for the same batch.

Note that creating a `CompletableFuture` does not automatically create backpressure. If `indexBatch` is called continuously and futures are merely collected in a large list, the application can still accumulate unbounded pending tasks. The caller must bound active futures, use a semaphore, or submit through a bounded queue. When the executor rejects a task, the job must remain in a durable queue or transition to a retry state; rejections must never be ignored.

If embedding and `VectorStore` writing are separate stages, persist intermediate results or checkpoints between them so you do not re-invoke `EmbeddingModel` when only the vector write fails. For simpler systems, let `VectorStore` manage embeddings via its `EmbeddingModel` configuration and enforce limits at the appropriate adapter boundary. Pick one consistent path to avoid duplicate embedding generation.

## 13. Choosing Batch Size and Memory Limits

Larger batches reduce network overhead and improve backend efficiency, but they increase single-operation processing time, heap footprint, and failure blast radius. Smaller batches are easier to retry and distribute, though they increase request counts.

When selecting batch size, consider:

- The embedding model's input count and token limits.
- Average text size and chunk size distribution.
- Vector size based on dimensions and data type.
- `VectorStore` request body limits, timeouts, and batch limits.
- Write duration and partial retryability.
- Heap required for chunks, embeddings, metadata, and intermediate structures.

Limit both concurrent batch count and total data size simultaneously. For example, 8 batches × 100 chunks can hold 800 embeddings in memory at once. If each vector has 1,536 float32 dimensions, the floating-point arrays alone occupy roughly 6 KB per vector, before counting object headers, metadata, and strings. Including chunk text and collection overhead makes actual memory consumption substantially higher.

If the backend supports batch inserts, measure throughput and latency across multiple batch sizes. Pick the point where throughput improves while p95 latency, heap usage, and retry duration stay within budget. Never assume the largest batch size is optimal.

## 14. Monitoring Signals to Detect Overload

Monitoring CPU and memory alone is insufficient. Track metrics for every queue and every backend:

| Metric Group | Metrics to Track | Warning Signs |
|---|---|---|
| Executor | active threads, pool size, queue depth, rejected tasks | Growing queue and rising rejections |
| Bulkhead | in-use permits, acquire timeout count | Permits frequently exhausted |
| Rate limiter | request/token budget, throttled count | Continuously riding against quota |
| `EmbeddingModel` | latency p50/p95/p99, 429, 5xx, timeouts, token rate | Latency and throttling rising together |
| `VectorStore` | write latency, search latency, batch errors, connection wait | Slow writes or pool exhaustion |
| Pipeline | job age, pending chunks, per-stage duration | Job age increasing despite active workers |
| JVM | heap, GC pauses, thread count | Heap and GC climbing alongside queue depth |
| API | accepted, rejected, 429/503, request latency | Rising rejection rate or SLO latency breach |

Tracking the age of the oldest item in a queue is often more informative than queue depth alone. A queue of 100 jobs draining rapidly may be healthy; a queue of 10 jobs where the oldest has waited 20 minutes indicates the pipeline is stalled.

Set alerts on both trends and thresholds:

- Queue depth exceeds the high watermark for a sustained duration.
- Age of the oldest job exceeds allowable wait time.
- Rejections or acquire timeouts spike suddenly.
- Embedding 429/5xx rate exceeds target error thresholds.
- `VectorStore` write p95 exceeds budget.
- Heap or GC activity climbs alongside queue depth.
- Completed jobs fall below admitted jobs across consecutive windows.

Do not attach high-cardinality `sourceId`, `tenantId`, or document IDs as metric labels. Use controlled logs or traces to investigate specific jobs; metrics should use bounded-cardinality labels such as stage, backend, result, and tenant tier.

## 15. Process for Tuning Limits in Practice

Tune using a measurement-driven loop:

1. Measure baseline throughput and latency of `EmbeddingModel`, `VectorStore`, and each stage individually.
2. Run mixed workloads with batch sizes and document sizes representative of real data.
3. Increase concurrency in small steps while holding other parameters constant to observe changes.
4. Stop increasing when throughput stops improving, p95/p99 rises sharply, quotas are hit, or backends begin timing out.
5. Set operating limits below the saturation point, leaving headroom for traffic spikes.
6. Intentionally induce slowdowns on `VectorStore` to verify bounded queues propagate backpressure back to the embedding stage.
7. Briefly disable or slow down a backend to verify retries, circuit breakers, durable queues, and recovery behavior.
8. Repeat measurements whenever replica counts, models, vector dimensions, indexes, or connection pool settings change.

Test scenarios including many small requests, a few very large requests, per-tenant traffic spikes, reduced provider quotas, and scaled-up application replicas. Testing on a single instance does not accurately reflect cluster-wide concurrency.

## 16. Common Design Pitfalls

- **Using unbounded queues:** heap grows steadily and the system simply fails later.
- **Only increasing thread pools:** concurrent tasks increase while backend capacity stays flat, causing more errors and timeouts.
- **Sharing one executor for ingest and query:** ingest can consume all threads and slow down user requests.
- **Limiting concurrency only per replica:** total load exceeds quotas as replicas scale out.
- **Holding permits while waiting on rate limits or queues:** lowers effective throughput without protecting the backend any better.
- **Retrying immediately on 429:** adds more load right when the provider asks senders to slow down.
- **Acking jobs before persisting checkpoints:** if a worker stops, work can be lost even though the broker deleted the message.
- **Spawning unbounded futures:** the executor has a bounded queue, yet the caller retains huge numbers of futures and input payloads.
- **Not isolating embedding and vector write limits:** one slow backend stalls every stage.
- **Ignoring queue age:** congestion is detected late even when queue counts appear modest.

## 17. Implementation Checklist

- [ ] Measured baseline latency and throughput separately for `EmbeddingModel`, `VectorStore` writes, and similarity search.
- [ ] Identified concurrency, RPM, TPM, and batch limits for each backend.
- [ ] Executors have bounded core size, max size, and queue capacity.
- [ ] Explicit rejection policy exists and never silently drops jobs.
- [ ] Separate bulkheads exist for embedding, vector writes, and online queries.
- [ ] Total concurrency calculated across all replicas.
- [ ] Rate limiters track both requests and tokens when the provider enforces both quotas.
- [ ] Consumer prefetch and in-flight work do not exceed downstream processing capacity.
- [ ] Queues have high/low watermarks and pause/resume or admission-rejection controls.
- [ ] Retries use backoff, jitter, attempt caps, and honor `Retry-After`.
- [ ] Per-step timeouts fit within overall request or job deadlines.
- [ ] Ingest jobs have stable IDs, checkpoints, and safe idempotent retries.
- [ ] Metrics exist for queue depth, queue age, active workers, rejections, latency, and throttling.
- [ ] Tested behavior when `VectorStore` slows down, `EmbeddingModel` returns 429, and queues hit capacity.
- [ ] Resources for online queries remain protected during ingest load spikes.

Concurrency limits and backpressure are fundamental to capacity design in embedding and vector search systems. When each stage has appropriate bounds, queues have finite capacity, and saturation states are handled explicitly, a Spring AI application can continue operating reliably when an embedding provider or `VectorStore` slows down while keeping background load from degrading user queries.
