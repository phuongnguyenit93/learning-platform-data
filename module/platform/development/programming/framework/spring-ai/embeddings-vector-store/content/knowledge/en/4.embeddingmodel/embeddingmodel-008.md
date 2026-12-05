# Synchronicity of Embedding Calls and Execution Threading

In Spring AI, `EmbeddingModel` provides an API for turning text into vectors. Common methods such as `embed(text)`, `embed(texts)`, or `embedForResponse(texts)` are synchronous calls: the calling thread blocks until the model returns a result or throws an error. This characteristic directly shapes how you structure services, controllers, ingestion jobs, and application concurrency limits.

With the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, understanding this blocking point is essential because `VectorStore.add(...)` and `VectorStore.similaritySearch(...)` typically invoke the embedding model internally. Calling those methods inside an HTTP request causes the request thread to wait for both the remote model call and vector store access. To scale concurrency safely, applications must intentionally select appropriate batching, executors, concurrency limits, and backpressure mechanisms.

## 1. EmbeddingModel Calls Are Synchronous

`EmbeddingModel` is Spring AI's abstraction for embedding models. The application passes a text or list of texts to the model and receives corresponding vectors. Under the synchronous API, the execution sequence looks like this:

```mermaid
sequenceDiagram
    participant App as Service
    participant Model as EmbeddingModel
    participant API as Embedding Provider
    App->>Model: embed(text)
    Model->>API: Send HTTP request
    Note over App,API: Calling thread waiting for response
    API-->>Model: Embedding vector
    Model-->>App: float[]
    Note over App: Continue processing
```

Direct invocation example:

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class EmbeddingService {

    private final EmbeddingModel embeddingModel;

    public EmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embedOne(String text) {
        return embeddingModel.embed(text);
    }

    public List<float[]> embedBatch(List<String> texts) {
        return embeddingModel.embed(texts);
    }
}
```

In this example, `embedOne` returns only after the embedding call completes. `embedBatch` accepts multiple texts in a single Java API call; the adapter/provider decides how to batch and invoke the underlying service. Do not assume one `embed(List<String>)` call always maps to a single HTTP request.

Synchronous does not mean the entire application can execute only one task at a time. Multiple requests can still run concurrently across separate threads. However, every thread calling `EmbeddingModel` remains occupied while waiting for results. When concurrent requests surge, threads and connections can become exhausted, increasing latency or overloading the embedding service.

## 2. Blocking Points in the VectorStore Pipeline

When using `VectorStore`, applications typically do not need to call `EmbeddingModel` directly. The vector store adapter uses the configured model to generate vectors for documents during ingestion and for queries during retrieval.

```mermaid
flowchart TD
    subgraph ADD[Add documents]
        A[Service calls VectorStore.add] --> B[EmbeddingModel generates embeddings for documents]
        B --> C[VectorStore writes content, vectors, and metadata]
    end
    subgraph SEARCH[Search]
        D[Service calls similaritySearch] --> E[EmbeddingModel generates embedding for query]
        E --> F[Vector store queries vector database]
        F --> G[Return matching Documents]
    end
```

| Operation | Main Steps | Potential Blocking Points |
|---|---|---|
| `vectorStore.add(documents)` | Generate embeddings for content, then persist documents and vectors | Calling the embedding service; writing to the database |
| `vectorStore.similaritySearch(request)` | Generate embedding for the query, then search nearest vectors | Calling the embedding service; querying the database |
| `embeddingModel.embed(text)` | Send text to the model and receive a vector | Calling the embedding service |

Therefore, when a controller invokes `vectorStore.add(...)`, the request thread usually waits until both the embedding step and the persistence operation finish. Similarly, search waits for the model to generate the query vector and then waits for the database to return results. Overall response time encompasses these steps plus application processing.

Do not call `embeddingModel.embed(text)` first and then pass the same text inside `vectorStore.add(document)` when the vector store adapter generates embeddings automatically. Doing so typically generates embeddings twice, increasing latency and cost. Call `EmbeddingModel` directly only when the application needs the vectors for a separate flow or manages persistence itself.

## 3. Threading Synchronous Calls in a Spring MVC Application

For Spring MVC applications with moderate traffic, calling synchronously from a service is simple and easy to reason about. The servlet request thread waits for the embedding call to complete and then returns the response.

```java
@RestController
@RequestMapping("/api/embeddings")
public class EmbeddingController {

    private final EmbeddingService embeddingService;

    public EmbeddingController(EmbeddingService embeddingService) {
        this.embeddingService = embeddingService;
    }

    @PostMapping
    public EmbeddingResponse create(@RequestBody EmbeddingRequest request) {
        float[] vector = embeddingService.embedOne(request.text());
        return new EmbeddingResponse(vector.length);
    }

    public record EmbeddingRequest(String text) {}
    public record EmbeddingResponse(int dimensions) {}
}
```

The controller returns dimensions to illustrate the result, avoiding sending the full vector to the client unless required by business logic. In production applications, validate input content, enforce text length limits, and handle provider exceptions.

**Cases suitable for direct synchronous calls:**

- The request processes only a small amount of text and the user needs an immediate result.
- Concurrent requests fit within thread pool, connection pool, and provider quota limits.
- Clear timeouts are configured and the application handles unresponsive models gracefully.

Do not keep an HTTP request open to embed thousands of documents. For large ingestion workloads, create a job, process it on background workers, and let clients poll status rather than holding HTTP connections open throughout.

## 4. Batching Embeddings to Reduce Overhead

When processing multiple independent texts, prefer grouping them into batches instead of calling `embed` individually per item. Batching reduces network round-trips and leverages the provider's multi-input processing capability.

```java
List<String> texts = List.of(
    "30-day refund policy.",
    "Products are covered by the manufacturer's warranty terms.",
    "Customers can track order status in the app."
);

List<float[]> vectors = embeddingModel.embed(texts);
```

Results contain vectors corresponding to the input texts in the order supported by the API. When managing batches manually, preserve the association between each text, document ID, and vector so records are persisted accurately.

With `VectorStore`, you can pass multiple `Document` instances to `add`:

```java
List<Document> documents = List.of(
    new Document("30-day refund policy.",
        Map.of("sourceId", "refund-01", "category", "policy")),
    new Document("Products are covered by the manufacturer's warranty terms.",
        Map.of("sourceId", "warranty-01", "category", "support"))
);

vectorStore.add(documents);
```

The vector store adapter may apply its own batching strategy when sending content to the model. Maximum batch size, token limits, inputs per request, and batch partitioning depend on the model/provider and adapter version. Verify actual limits and configure accordingly; oversized batches can be rejected, time out, or consume excessive memory.

A long-document ingestion workflow typically follows these steps:

1. Read and normalize the data source.
2. Split documents into appropriately sized chunks.
3. Group chunks into batches within model limits.
4. Call `VectorStore.add(batch)` or generate embeddings and persist via a custom flow.
5. Record outcomes, errors, and status for each source.

Batching and chunking solve two different problems. Chunking decides which unit of content gets embedded; batching decides how many units are sent in a single processing round. One document can yield many chunks, which are then grouped into multiple batches.

## 5. Bounded Concurrency with TaskExecutor

When handling many independent embedding tasks, synchronous calls can be offloaded to a dedicated executor. Calls remain synchronous inside worker threads, freeing request threads or orchestrator threads to handle other work.

Never spawn a new thread per text or use an unbounded `parallelStream()`. Use a bounded thread pool with a bounded queue to control pending work.

Example executor configuration:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class EmbeddingExecutionConfig {

    @Bean("embeddingExecutor")
    public ThreadPoolTaskExecutor embeddingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("embedding-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }
}
```

The numbers `4`, `8`, and `100` are illustrative starting values. Tune them based on provider latency, request limits, database connection pool size, CPU, memory, and real traffic. `AbortPolicy` rejects tasks when both workers and the queue are full; the service or API layer must handle rejections rather than letting requests vanish unrecorded.

Background task service:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class AsyncIndexingService {

    private final VectorStore vectorStore;

    public AsyncIndexingService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Async("embeddingExecutor")
    public CompletableFuture<Void> addDocuments(List<Document> documents) {
        vectorStore.add(documents);
        return CompletableFuture.completedFuture(null);
    }
}
```

`@Async` must be enabled with `@EnableAsync`, and the method must be invoked through the Spring proxy—typically from another bean. Calling an `@Async` method from another method on the same object (self-invocation) bypasses the proxy and causes the call to execute synchronously. If job status reporting is needed, persist the initial status before dispatching the task and update success/failure inside the worker.

`CompletableFuture` here allows callers to track asynchronous completion. `VectorStore.add` itself remains synchronous and holds a worker thread for the full duration of embedding and database writes. When the executor is saturated, return an appropriate response—such as rejecting the job or asking the caller to retry later—rather than expanding the queue indefinitely.

## 6. Using in WebFlux Applications Without Blocking the Event Loop

WebFlux uses an event loop to handle many connections with a small number of threads. Calling a synchronous `EmbeddingModel` or a JDBC-backed PGvector adapter directly on the event loop blocks that thread while waiting on network or database I/O. One slow request can degrade many other requests sharing the same event loop.

If the active provider adapter or vector store is blocking, offload the entire blocking section to a dedicated scheduler/executor. Example with Reactor:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;

@Service
public class ReactiveSearchService {

    private final VectorStore vectorStore;
    private final Scheduler embeddingScheduler;

    public ReactiveSearchService(
            VectorStore vectorStore,
            Scheduler embeddingScheduler) {
        this.vectorStore = vectorStore;
        this.embeddingScheduler = embeddingScheduler;
    }

    public Mono<List<Document>> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .build();

        return Mono.fromCallable(() -> vectorStore.similaritySearch(request))
            .subscribeOn(embeddingScheduler);
    }
}
```

Creating a bounded scheduler:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
public class ReactorEmbeddingConfig {

    @Bean(destroyMethod = "dispose")
    public Scheduler embeddingScheduler() {
        return Schedulers.newBoundedElastic(
            8, 100, "embedding-blocking"
        );
    }
}
```

The example offloads both the embedding call and the PGvector query to the scheduler because `similaritySearch` performs both blocking steps. A WebFlux controller can return `Mono<List<Document>>` without calling `.block()` on the event loop.

Wrapping a blocking call in `Mono` does not turn the provider into a non-blocking API. It merely shifts the waiting point onto a worker thread so the event loop stays unblocked. If using a reactive driver and a provider with a genuinely asynchronous API, an end-to-end reactive pipeline can be designed; confirm the exact capabilities of the adapter in use.

## 7. Choosing Execution Strategy by Workload

| Workload Type | Recommended Arrangement | Rationale |
|---|---|---|
| Embedding one short query in an MVC request | Synchronous call in service | Simple flow, observable latency, immediate response |
| Embedding a small list of texts | Batch `embed(List<String>)` | Reduces per-input call overhead |
| Ingesting many documents into a vector store | `VectorStore.add(batch)` with appropriate batch size | Adapter can leverage batching and grouped writes |
| Large ingestion or scheduled runs | Background worker with bounded executor or job queue | Avoids long-lived HTTP requests and enables progress tracking |
| WebFlux calling synchronous/JDBC adapters | Offload entire blocking section to a dedicated scheduler | Protects the event loop from blocking I/O |
| High concurrent embedding traffic | Bounded executor, rate limiting, and backpressure | Controls load on the provider and database |

No single configuration fits every system. Start with moderate batch sizes and low concurrency, measure p50/p95 latency, error rates, and provider limits, and scale up gradually.

## 8. Concurrency Limits, Backpressure, and Rate Limits

A bounded thread pool is the first line of defense. When running and queued tasks exceed processing capacity, the application needs explicit behavior: reject, defer, or enqueue into a durable queue. Unbounded queues simply trade overload for memory growth and long wait times.

- **Worker limits:** set max threads based on provider quotas and database connection capacity. More workers do not always increase throughput; they can trigger rate limits or resource contention.
- **Queue limits:** size capacity to absorb short bursts. When full, reject or apply backpressure so callers know the system is overloaded.
- **Rate limits:** if the provider enforces requests or tokens per minute, apply a matching rate limiter or throttling mechanism. Concurrency limits and rate limits are distinct mechanisms.
- **Moderate batch sizes:** larger batches reduce overhead but increase processing time, memory usage, and blast radius when a batch fails.
- **Timeouts:** configure HTTP client connect and read timeouts per provider adapter. Never let workers wait indefinitely when an external service stops responding.
- **Controlled retries:** retry only transient errors such as timeouts, rate limits, or appropriate service failures, using exponential backoff and jitter. Never retry authentication failures, invalid inputs, or configuration errors indefinitely.

If a background task has business value and must not be lost across application restarts, do not rely solely on `@Async` and an in-memory queue. Persist jobs in a database or use a message broker with status tracking, retry counts, retry schedules, and dead-letter handling. In-process executors suit short, recoverable tasks; durable queues suit critical or long-running ingestion.

## 9. Error Management and Data Consistency

Synchronous calls propagate exceptions directly to the caller when the provider fails to generate embeddings. In asynchronous tasks, exceptions may be captured inside `CompletableFuture` and surface only when the caller checks or joins the future. Ensure explicit error handling exists for both models.

For ingestion pipelines, record `sourceId`, batch ID, chunk count, status, and diagnostic error details. When a batch fails, determine whether the whole batch can be retried or needs splitting to isolate failing inputs. Avoid logging API keys, sensitive content, or full user data.

Do not open a long database transaction before calling a remote embedding provider. Network wait times can stretch and hold database connections or locks unnecessarily. When orchestrating steps manually, generate embeddings first and then open a short transaction to persist vectors and metadata. When using `VectorStore.add`, internal transactions and how embedding combines with persistence depend on the implementation; verify adapter behavior and never assume a distributed transaction spans both provider and database.

To prevent duplicate writes on retry, maintain stable identifiers for documents and chunks alongside an upsert strategy or stale-version deletion appropriate for your vector store. When running in parallel, completion order may differ from submission order; correlate results by ID rather than thread completion order.

## 10. Performance Monitoring and Tuning

Measure stage durations separately to pinpoint whether bottlenecks lie in the provider, executor, or database. Useful metrics include:

| Metric | Meaning |
|---|---|
| Embedding latency | Time from sending request to receiving vectors |
| Queue wait time | Time a task waits for a worker thread |
| Active workers | Number of workers executing embedding or vector store calls |
| Queue depth | Number of tasks waiting in the executor |
| Batch size and token count | Data volume processed per round |
| Provider error / 429 rate | Frequency of failures and rate limiting |
| Vector store latency | Time to write to or query PGvector |
| Cost per document / query | Embedding cost per business unit |

A safe tuning approach is running tests with small batches and few workers, recording p50/p95 latency, throughput, error rate, and queue depth, then adjusting one parameter at a time. If adding workers reduces queue wait but spikes 429 errors, lower concurrency or add a rate limiter. If embedding is fast while PGvector writes are slow, inspect indices, batch writes, and connection pools instead of adding model-calling workers.

Avoid logging full vectors in production. Vectors are large, unreadable, and far less useful than operational metadata; log source IDs, batch IDs, dimensions, model, duration, input counts, and processing status instead.

## 11. Common Mistakes in Execution Threading

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Slow HTTP request responses | Request thread blocks on embedding and database | Measure each stage separately; batch or move long ingestion to background jobs |
| Degraded WebFlux throughput | `EmbeddingModel`/JDBC calls running on the event loop | Offload blocking sections to a bounded scheduler or use truly non-blocking adapters |
| Frequent 429 errors | Concurrency or request rate exceeds provider quota | Reduce workers, throttle rate, size batches reasonably, and retry with backoff |
| Steadily growing memory | Oversized queues or loading too many documents at once | Bound queues, batch sizes, and concurrent jobs |
| Embeddings generated twice | Calling `embed` manually and then calling `VectorStore.add` for the same content | Let vector store generate embeddings or use custom vectors in a custom persistence flow |
| Batch results attached to wrong documents | Matching results by completion order of parallel tasks | Keep stable IDs and map each vector to its corresponding input |
| Jobs lost on application restart | Relying solely on an in-memory executor for critical work | Persist jobs durably or use a message broker with recovery |

## 12. Key Takeaways

- The standard `EmbeddingModel` API is synchronous; the calling thread waits for provider results.
- `VectorStore.add` and `similaritySearch` typically invoke the embedding model internally, introducing synchronous blocking points.
- Batching reduces overhead; chunking determines the content unit embedded, while batching determines how many inputs are sent together.
- Bounded executors and rate limiters keep concurrency, queues, and provider quotas under control.
- In WebFlux, offload synchronous calls and JDBC operations off the event loop.
- Critical background tasks require durable state and queues; `@Async` alone does not guarantee jobs survive restarts.

With proper execution threading, applications can leverage `EmbeddingModel`'s straightforward API while keeping latency, concurrent load, cost, and reliability of the Spring AI embeddings pipeline under control.
