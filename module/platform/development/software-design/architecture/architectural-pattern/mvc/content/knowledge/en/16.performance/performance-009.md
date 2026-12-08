# Avoiding UI Thread Blocking and Long-Held Requests

An MVC application can feel sluggish even when every component functions correctly: the browser is busy executing JavaScript, the Controller holds requests while waiting for another service, thread pools exhaust, database queries drag on, or a reporting task monopolizes resources too long. When many requests hit these bottlenecks concurrently, latency spikes and the application may stop serving even simple operations.

Two related but distinct problems must be separated. **Blocking the UI thread** prevents users from interacting or seeing timely updates. **Holding requests too long** ties up server resources and connections while forcing users to wait. Asynchrony can free a thread while awaiting I/O, yet does not magically make heavy computation faster. Sound design picks the right execution model per workload, enforces timeouts and concurrency limits, and measures where latency originates.

This lesson explains how to identify bottlenecks in browsers and servers, organize synchronous/asynchronous processing in MVC, offload long tasks to the background, control timeouts and backpressure, and measure and test performance.

Java examples use Spring MVC and the Servlet stack; imports, DTOs, and supporting services may be omitted to focus on mechanics. Configuration numbers are illustrative only and should be tuned using real load measurements.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish UI thread blocking from long-running server requests.
- Explain the browser event loop and thread-per-request in Spring MVC.
- Recognize when to use synchronous processing, async requests, or background jobs.
- Use Callable, DeferredResult, and StreamingResponseBody appropriately.
- Design timeouts, cancellation, concurrency caps, and bounded queues.
- Avoid holding transactions or connections for long durations.
- Protect the UI against duplicate clicks, stale requests, and out-of-order responses.
- Measure latency, queue time, throughput, and resource utilization to pinpoint bottlenecks.

## 2. Two Types of Blocking to Distinguish

### 2.1. Blocking the UI Thread

In the browser, JavaScript shares the main thread with UI work such as event handling, style calculation, layout, and paint. If synchronous JavaScript hogs the CPU too long, the browser cannot process user input promptly or repaint the screen.

Examples:

- Processing a massive dataset directly inside an event handler.
- Rendering tens of thousands of DOM elements at once.
- Parsing a huge JSON file on the main thread.
- Running a loop without yielding.
- Performing heavy image processing or encryption on the UI thread.

Users observe a frozen page, unresponsive buttons, or stalled progress bars even before any network request is sent.

### 2.2. Holding Requests Too Long on the Server

In the common Servlet MVC model, a request occupies a servlet thread for the duration of synchronous handler execution. While the handler waits for a database, HTTP client, or heavy calculation, that thread remains tied up.

Examples:

- A Controller calls a payment service that takes 8 seconds.
- A report runs a huge query and aggregates data for 30 seconds.
- A request holds a database transaction open while awaiting an external API.
- An endpoint streams a large download while keeping a worker tied up throughout transfer.
- Requests sit in queues because the thread pool is saturated.

As concurrent requests climb, the thread pool can run out of workers. Incoming requests wait, get rejected, or time out. This is resource exhaustion; latency typically grows sharply and nonlinearly as the system nears capacity.

### 2.3. Latency Does Not Equal CPU Time

A 5-second request may consume only 100 milliseconds of CPU and spend most of its time waiting on I/O. Conversely, a 2-second task may saturate CPU continuously for the entire duration.

Identify whether work is:

- Waiting on I/O: database, HTTP, file, lock, or queue.
- Consuming CPU: computation, encryption, compression, data transformation.
- Waiting on resources: thread pool, connection pool, semaphore, or service quota.
- Waiting on users or external events.

Workload type dictates the optimization approach. Moving CPU-bound work onto another executor keeps the main thread or servlet thread responsive, yet total CPU demand remains unchanged.

## 3. Interaction and Request Lifecycle in MVC

A web application spans at least two execution loops: the browser event loop and the server request-processing pipeline.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Main as Browser Main Thread
    participant Server as Spring MVC
    participant Worker as Servlet Worker
    participant DB as Database / API

    User->>Main: Click button
    Main->>Browser: Send async fetch
    Browser->>Server: HTTP request
    Server->>Worker: Dispatch request to worker
    Worker->>DB: Wait for query or service
    Note over Main: Main thread keeps handling input and rendering
    DB-->>Worker: Result
    Worker-->>Browser: HTTP response
    Browser-->>Main: Promise resumes
    Main-->>User: Update UI
~~~

Using fetch frees the browser from blocking the main thread synchronously on network I/O. However, callbacks and post-response processing still run on the main thread unless offloaded to a Web Worker or equivalent mechanism.

Reading and parsing an oversized JSON response can also burn substantial main-thread CPU. Paginate or bound payloads first; offload parsing/computation to a worker only when profiling confirms significant cost.

On the server, a request may still tie up a servlet worker while awaiting I/O. Thus, an asynchronous UI alone does not solve server thread-pool saturation.

## 4. Choosing Handling Strategy by Workload Type

Do not convert every endpoint to asynchronous execution. Synchronous processing fits short operations with predictable response times where results are needed immediately.

| Workload Type | Typical Appropriate Approach | Rationale |
|---|---|---|
| Small read or update | Synchronous request | Simple; immediate result needed |
| I/O with significant wait | Async request or non-blocking client | Reduces request-thread hold time depending on stack |
| Brief CPU calculation | Synchronous if within latency budget | Avoids executor handoff overhead |
| Heavy CPU calculation | Bounded worker pool or background job | Isolates resources and avoids blocking UI thread |
| Long-running report or export | Background job + status endpoint | Avoids keeping requests open for minutes |
| Large files or incremental data | Bounded streaming | Avoids buffering entire content in memory |
| Continuous live updates | SSE or WebSockets where fitting | Avoids aggressive polling |

Factor in duration, concurrency, retry needs, cancellation, job durability, and how clients consume results.

## 5. Avoiding Main-Thread Blocking in the Browser

### 5.1. Chunk Work and Yield

If work can be split into small batches, process one chunk at a time and yield between chunks so the browser can handle input and paint.

Illustrative example:

~~~javascript
async function processItems(items, batchSize = 200) {
  for (let start = 0; start < items.length; start += batchSize) {
    const batch = items.slice(start, start + batchSize);

    processBatch(batch);
    updateProgress(Math.min(start + batchSize, items.length), items.length);

    // Yield so the browser can process other tasks.
    await new Promise(resolve => setTimeout(resolve, 0));
  }
}
~~~

setTimeout with 0 delay does not guarantee running in the very next frame; it queues the continuation as a macrotask. Tune batch size to actual per-item cost. For per-frame visual updates, requestAnimationFrame may be more appropriate.

### 5.2. Use Web Workers for Heavy CPU Computation

Web Workers execute JavaScript on a dedicated worker thread without direct DOM access. Send raw data to the worker, await results, and update the DOM on the main thread.

~~~javascript
// main.js
const worker = new Worker("/workers/report-worker.js", { type: "module" });

worker.addEventListener("message", event => {
  renderReport(event.data);
});

worker.postMessage({
  type: "BUILD_REPORT",
  rows: reportRows
});
~~~

~~~javascript
// report-worker.js
self.addEventListener("message", event => {
  const { type, rows } = event.data;

  if (type === "BUILD_REPORT") {
    const result = calculateReport(rows);
    self.postMessage(result);
  }
});
~~~

Web Workers suit standalone calculations, large parsing, or heavy data transforms. Copying huge payloads between main thread and worker also carries overhead; consider transferable objects with ArrayBuffers when applicable. Workers lack DOM access and require a clean message protocol.

### 5.3. Reduce Rendering Work

A list of tens of thousands of items should not insert all DOM nodes at once. Common techniques:

- Pagination to load only a single slice of data.
- Virtual scrolling to render only visible rows.
- Debouncing search inputs to avoid firing requests on every keystroke.
- Throttling scroll or resize handlers.
- Avoiding redundant calculations on every render pass.
- Updating only changed DOM regions.

Search debouncing example:

~~~javascript
function debounce(callback, delay) {
  let timer;

  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => callback(...args), delay);
  };
}

const search = debounce(async keyword => {
  const response = await fetch(
    "/api/products?keyword=" + encodeURIComponent(keyword)
  );

  if (!response.ok) {
    showSearchError();
    return;
  }

  renderProducts(await response.json());
}, 300);
~~~

Debouncing reduces request chatter while typing. It does not replace server-side rate limiting and must not be relied on for API protection.

### 5.4. Cancel Stale Requests and Prevent Out-of-Order Results

A user might type keyword A, then immediately type B. Request B can finish before A. If A arrives afterward and renders, the UI displays stale results.

Use AbortController:

~~~javascript
let activeController;
let searchSequence = 0;

async function searchProducts(keyword) {
  activeController?.abort();
  activeController = new AbortController();
  const sequence = ++searchSequence;

  try {
    const response = await fetch(
      "/api/products?keyword=" + encodeURIComponent(keyword),
      { signal: activeController.signal }
    );

    if (!response.ok) {
      throw new Error("Search failed");
    }

    const products = await response.json();
    if (sequence !== searchSequence) {
      return;
    }

    renderProducts(products);
  } catch (error) {
    if (error.name !== "AbortError") {
      showSearchError();
    }
  }
}
~~~

Aborting a request in the browser does not guarantee the server or database stops executing. Servers need their own timeouts and cancellation to reclaim downstream resources.

### 5.5. UI States While Waiting

Responsive interfaces clearly represent state transitions:

- Idle: awaiting user input.
- Loading: request in progress.
- Success: results ready.
- Empty: no matching data.
- Error: operation failed with retry option.
- Cancelled: user cancelled or stale request superseded.

Disable submit buttons while requests are in flight to prevent double-clicks, while ensuring the server still handles duplicate requests safely. For transactional mutations, consider idempotency keys.

Avoid locking the entire UI during a background request. Users should still be able to inspect other content or perform independent actions.

## 6. Synchronous Requests in Spring MVC

Traditional Spring MVC builds on the Servlet API. In common setups, each synchronous request occupies one worker thread while the handler executes.

~~~java
@GetMapping("/reports/{id}")
public ResponseEntity<ReportDto> getReport(@PathVariable UUID id) {
    ReportDto report = reportService.generate(id);
    return ResponseEntity.ok(report);
}
~~~

This is clean and appropriate when generate finishes quickly. If the method takes several seconds, the servlet worker blocks. Under high concurrency, the thread pool can exhaust.

Do not convert to async simply because a method looks slow. First measure CPU time, I/O wait, concurrent requests, and thread-pool limits. If immediate responses fit within latency budgets, synchronous code is simpler to reason about and operate.

## 7. Async Requests in Spring MVC

Spring MVC supports Servlet async processing. Handlers can return Callable, DeferredResult, or WebAsyncTask. DispatcherServlet initiates async mode and releases the initial servlet request thread; the response finishes once the result arrives.

This frees servlet threads during waits, though actual work still runs on an executor or callback. If the downstream pool blocks or lacks bounds, the bottleneck simply shifts elsewhere.

### 7.1. Callable

Callable lets Spring execute processing on an async TaskExecutor:

~~~java
@GetMapping("/reports/{id}/preview")
public Callable<ResponseEntity<ReportPreview>> preview(
        @PathVariable UUID id) {

    return () -> {
        ReportPreview result = reportService.buildPreview(id);
        return ResponseEntity.ok(result);
    };
}
~~~

Returning Callable frees the container thread back to the servlet pool. Callable runs on the async MVC executor. If buildPreview performs blocking HTTP calls, the async worker still blocks while waiting; enforce timeouts and pool limits.

Callable fits when results return within acceptable HTTP request timeframes and work fits an executor. Do not use it to hold requests open for minutes generating huge reports.

### 7.2. DeferredResult

DeferredResult fits when completion arrives from an external callback or event on another component.

~~~java
@GetMapping("/jobs/{id}/result")
public DeferredResult<ResponseEntity<JobResult>> result(
        @PathVariable UUID id) {

    DeferredResult<ResponseEntity<JobResult>> deferred =
        new DeferredResult<>(10_000L);

    jobResultService.findWhenReady(id)
        .whenComplete((result, error) -> {
            if (error != null) {
                deferred.setErrorResult(error);
            } else {
                deferred.setResult(ResponseEntity.ok(result));
            }
        });

    deferred.onTimeout(() ->
        deferred.setResult(
            ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).build()
        )
    );

    return deferred;
}
~~~

This illustrative snippet assumes findWhenReady returns a CompletionStage or similar abstraction. Handle timeouts, errors, and client disconnects per application contract. Never complete DeferredResult multiple times or retain request references indefinitely.

### 7.3. WebAsyncTask

WebAsyncTask attaches custom timeout and error callbacks to a Callable:

~~~java
@GetMapping("/reports/{id}/async-preview")
public WebAsyncTask<ReportPreview> asyncPreview(@PathVariable UUID id) {
    Callable<ReportPreview> task =
        () -> reportService.buildPreview(id);

    WebAsyncTask<ReportPreview> asyncTask =
        new WebAsyncTask<>(8_000L, task);

    asyncTask.onTimeout(() -> {
        throw new ReportTimeoutException();
    });

    return asyncTask;
}
~~~

This is a conceptual example; exceptions inside Callable flow through Spring MVC exception handling and should map to appropriate handlers. Timeouts do not automatically stop underlying work—tasks must support cancellation or check deadlines to abort early.

### 7.4. Configuring a Bounded Async Executor

Never let async MVC run on an unbounded queue or unmanaged executor. Configuration example:

~~~java
@Configuration
public class MvcAsyncConfiguration implements WebMvcConfigurer {
    private final AsyncTaskExecutor mvcExecutor;

    public MvcAsyncConfiguration(AsyncTaskExecutor mvcExecutor) {
        this.mvcExecutor = mvcExecutor;
    }

    @Override
    public void configureAsyncSupport(AsyncSupportConfigurer configurer) {
        configurer.setDefaultTimeout(8_000L);
        configurer.setTaskExecutor(mvcExecutor);
    }
}
~~~

Define the executor at the composition root:

~~~java
@Bean
ThreadPoolTaskExecutor mvcExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("mvc-async-");
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(10);
    return executor;
}
~~~

Numbers are examples only, not universal defaults. Size pools according to CPU, I/O latency, downstream limits, connection pools, and measured traffic. Bounded queues allow the system to reject or slow incoming load instead of piling up requests endlessly.

Define rejection handling and map saturation to an appropriate response—typically a retryable overload error. Never fall back to CallerRunsPolicy on request-serving pools casually, as running heavy tasks on the calling servlet thread can stall the servlet pool.

## 8. Async Does Not Mean Non-Blocking

This distinction is vital in Spring MVC:

- **Async request:** frees the initial servlet thread while the response is not yet ready.
- **Blocking I/O:** a thread issues a call and waits until I/O completes.
- **Non-blocking I/O:** a thread registers a callback or continuation and handles other work during I/O waits.
- **Reactive processing:** models data streams and async operations reactively, typically with demand-based backpressure.

A Spring MVC Callable running blocking JDBC still blocks the async worker waiting on the database.

If your stack uses blocking JDBC/JPA, cap concurrency in line with the connection pool and database capacity. Never inflate thread pools far past downstream capacity.

Spring WebFlux targets reactive, non-blocking execution when the entire library stack is non-blocking. Never run blocking JDBC/JPA directly on WebFlux event-loop threads. If blocking libraries are unavoidable, isolate them onto a bounded scheduler and limit concurrency—or adopt non-blocking clients where possible.

## 9. Offloading Long Tasks to Background Jobs

Some work does not fit request-response cycles because it takes too long or does not need immediate output:

- Generating large reports.
- Exporting millions of rows.
- Processing videos or images.
- Sending bulk emails.
- Syncing data from external systems.
- Importing huge files.
- Batch computations.

Rather than holding requests open, Controllers create a job, persist state, and return HTTP 202 Accepted with a job ID.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant API as MVC Controller
    participant App as Application Service
    participant Queue as Job Queue
    participant Worker as Background Worker
    participant Store as Job Store

    User->>Browser: Request report generation
    Browser->>API: POST /reports
    API->>App: SubmitReportCommand
    App->>Store: Create job with QUEUED status
    App->>Queue: Enqueue job ID
    API-->>Browser: 202 Accepted + job ID
    Worker->>Queue: Receive job
    Worker->>Store: Set RUNNING
    Worker->>Worker: Generate report
    Worker->>Store: Set SUCCEEDED or FAILED
    Browser->>API: GET /jobs/{id}
    API->>Store: Read status
    API-->>Browser: Status and progress
~~~

A 202 response can return:

~~~json
{
  "jobId": "job-7f3a",
  "status": "QUEUED",
  "statusUrl": "/api/jobs/job-7f3a"
}
~~~

Clients can poll the status URL with backoff or receive updates via SSE/WebSockets when appropriate. Once completed, a separate endpoint serves the output or a time-limited download URL.

### 9.1. Persisting Job State Durably

If jobs exist only in process memory, restarts drop active work. For important tasks, persist metadata and status in a database or durable queue.

Common states:

- QUEUED: waiting.
- RUNNING: processing.
- SUCCEEDED: completed.
- FAILED: failed.
- CANCEL_REQUESTED: cancellation requested.
- CANCELLED: cancelled.
- EXPIRED: output expired.

Record created, started, and finished timestamps, progress, safe error codes, and job owner. Status endpoints must enforce authorization so users cannot inspect others' jobs.

When job metadata sits in a database and the queue is separate, committing a job and publishing a message can fail in between. Use a transactional outbox or a sweeper polling QUEUED jobs so accepted work always reaches workers.

### 9.2. Retries and Idempotency

Workers can receive duplicate jobs due to timeouts, restarts, or broker redeliveries. Design processing to handle repeats safely:

- Use unique job IDs or idempotency keys.
- Persist state transitions consistently.
- Prevent duplicate emails or transactions on retry.
- Distinguish transient errors from permanent failures.
- Bound retry counts and apply backoff delays.
- Support dead-letter handling or operator intervention on persistent failures.

Never infinitely retry tasks failing due to invalid configuration or malformed inputs.

## 10. Timeouts, Deadlines, and Cancellation

A request crosses multiple layers: browser, gateway, Controller, application service, database, and external services. If each layer uses arbitrary unrelated timeouts, requests can hold resources far longer than users or servers tolerate.

### 10.1. Distinguishing Timeouts

| Timeout | What It Bounds |
|---|---|
| Client timeout | Time the client waits for a response |
| Gateway/proxy timeout | Time the gateway waits for upstream |
| MVC async timeout | Time Spring MVC waits for an async result |
| HTTP client timeout | Connect and response wait times for external calls |
| Database query timeout | Allowed query execution duration |
| Job deadline | Cutoff time beyond which a background job stops |

Align timeouts across layers. If the gateway times out after 10 seconds while a downstream call waits 60 seconds, server work keeps running after the client has given up.

### 10.2. End-to-End Deadlines

Instead of picking isolated timeouts arbitrarily, budget end-to-end latency. For example, an endpoint targeting 3 seconds allocates slices across gateway, application, database, and external services while leaving room to serialize responses.

Propagate or derive remaining deadlines cleanly across layers. A downstream step should not start new work if remaining time is below its minimum required duration.

### 10.3. Cancellation Must Be Cooperative

When a user closes a tab or aborts a fetch, the server does not automatically halt work. Build explicit cancellation hooks:

- Check cancellation tokens or interrupt flags between steps.
- Use client APIs supporting cancellation.
- Configure database query timeouts.
- Stop generating output once the recipient disconnects if policy allows.
- Let jobs enter CANCEL_REQUESTED and check status at checkpoints.

Thread interruption only works if your code and called libraries cooperate with interrupts. Arbitrary Java execution cannot be killed safely mid-flight.

While some futures expose cancel methods, cancellation only stops underlying work if supported. Likewise, timing out a CompletableFuture does not automatically stop the background I/O or CPU work still executing.

### 10.4. Timeouts Do Not Replace Idempotency

A client timeout leaves it ambiguous whether the server completed the operation. For payments or order creation, clients retrying after a timeout can accidentally double-submit.

Use idempotency keys or operation IDs so the server recognizes retries of the same intent and returns the recorded outcome instead of re-executing.

## 11. Backpressure and Concurrency Limits

Backpressure regulates pace between producers and consumers to avoid accumulating work beyond capacity. In Reactive Streams, subscribers explicitly demand items; in Servlet MVC apps, bounded queues, concurrency caps, and rejecting excess load achieve similar admission control/load shedding goals rather than implementing demand-based protocols.

Layers needing limits in MVC apps:

- Active servlet workers.
- Async executors and queues.
- Database connection pools.
- HTTP client connection pools.
- Concurrent background jobs.
- Active message consumers.
- Heavy CPU tasks.

### 11.1. Use Bounded Queues

Unbounded queues let the system accept far more work than it can process. Memory climbs, wait times balloon, and requests expire before starting.

Bounded queues enable clean load shedding when saturated. Clients receive 429 Too Many Requests or 503 Service Unavailable depending on cause and contract, accompanied by Retry-After when retries make sense.

### 11.2. Bulkheads and Concurrency Caps

Never let one task category starve shared workers. Isolate executors or semaphores for:

- Heavy reporting.
- Payment service calls.
- Email sending.
- Imports/exports.
- Low-latency interactive operations.

Bulkheads contain failures or traffic spikes in one group so others retain capacity. Still, creating too many tiny pools adds complexity and strands idle threads. Size pools based on real load and dependencies.

### 11.3. Never Grow Thread Pools Unboundedly

Raising max threads increases throughput up to a point, after which extra threads add context switching, stack memory overhead, and connection contention. If the database serves only 30 concurrent queries, spawning 300 workers waiting on connections will not speed up the database.

Set concurrency according to the tightest bottleneck in the dependency chain, measuring queue waits alongside execution time.

## 12. Streaming Large Payloads

For large outputs, buffering the entire payload in memory before responding pressures the heap and hurts time to first byte.

Streaming writes chunks incrementally as they are produced:

~~~java
@GetMapping("/exports/{id}")
public ResponseEntity<StreamingResponseBody> download(
        @PathVariable UUID id) {

    StreamingResponseBody body = output -> {
        exportService.writeCsv(id, output);
    };

    return ResponseEntity.ok()
        .header(
            HttpHeaders.CONTENT_DISPOSITION,
            "attachment; filename=orders.csv"
        )
        .contentType(MediaType.parseMediaType("text/csv; charset=UTF-8"))
        .body(body);
}
~~~

StreamingResponseBody writes responses incrementally via Spring MVC async processing. However, writing to the output stream can block on slow clients, still occupying the streaming worker during transfer.

Watch out for:

- Avoid holding database transactions open for the entire client download whenever possible.
- Read data in batches or cursors rather than loading everything onto the heap.
- Close resources cleanly.
- Enforce export size limits and download timeouts.
- Handle client disconnects gracefully.
- Monitor workers and connections held during streaming.
- Enforce file download authorization on every request.

Once response headers are sent, the server cannot easily change the HTTP status code if an error hits mid-stream. Contracts should define mid-stream failure behavior—such as aborting the connection, using status-aware formats, or building complete artifacts ahead of time before serving downloads.

## 13. Do Not Hold Transactions and Resources Too Long

Database transactions should tightly wrap atomic reads/writes. Avoid holding transactions open while:

- Waiting for user confirmation.
- Calling slow external APIs.
- Sending emails.
- Generating large files.
- Streaming payloads to clients.
- Waiting long periods for messages or callbacks.

A cleaner flow reads data in a short transaction, performs external work, and opens a fresh short transaction to save results. If events must publish only post-commit, use transaction synchronization or a transactional outbox.

Monitor database connection hold times too. Even an async request can pin a connection or transaction if opened too early before awaiting I/O.

## 14. Caching and Reducing Duplicate Work

One way to cut latency is avoiding redundant work when data has not changed or outputs can be reused.

Consider:

- Caching slowly changing reference data.
- Caching query results with proper keys and TTLs.
- Using ETags or conditional requests to skip re-sending unchanged payloads.
- Using CDNs for static assets and public content.
- Using request coalescing to merge concurrent fetches for the same key.
- Using batch queries rather than calling repositories in loops.

Caches require invalidation policies, tenant boundaries, and authorization checks. Never share caches across private data unless keys include identity or scope. Never cache authorization decisions past policy tolerances.

## 15. Measuring to Locate Bottlenecks

Optimize from data, not intuition. Key metrics:

| Metric | Meaning |
|---|---|
| Latency p50 | Typical response time |
| Latency p95/p99 | Slowest tail experience |
| Throughput | Completed requests or jobs per unit time |
| Queue wait | Time spent queued before starting execution |
| Execution time | Active handler or task duration |
| CPU utilization | CPU consumption |
| Heap / GC | Memory pressure and garbage collection pauses |
| Active threads | Number of busy workers |
| Pool saturation | Utilization of servlet, executor, DB, or HTTP pools |
| Error / timeout rate | Failure and timeout percentages |

### 15.1. Separating Queue Wait from Execution Time

A request with 4 seconds total latency might break down as:

- Queue wait: 1.5 seconds.
- Database: 1.8 seconds.
- Application processing: 0.4 seconds.
- Rendering and response transfer: 0.3 seconds.

Measuring only total duration hides whether you need more workers, faster queries, or leaner Controllers. Instrument spans or timestamps at key boundaries to isolate root causes.

### 15.2. Using Distributed Tracing and Correlation IDs

When requests span multiple services, tracing links spans from gateway to Controller, database, and downstream APIs. Correlation IDs tie request logs to spawned background jobs or messages.

Never log sensitive data in traces or logs. Record operation names and necessary diagnostic metadata only.

### 15.3. Measuring in the Browser

Use the browser Performance panel to inspect long tasks, layout, paint, and script execution. Use the Network panel to separate server wait, transfer time, and client processing.

A fast server endpoint still delivers poor UX if the client renders massive DOM trees or parses giant JSON on the main thread.

## 16. Testing Performance and Load Resilience

Testing a single request never exposes thread-pool saturation. Simulate concurrent traffic and slow dependencies.

Verify:

- Latency p95/p99 under increasing request rates.
- Queue wait when executors approach saturation.
- Behavior when the database slows down or connection pools exhaust.
- Whether timeouts and cancellations actually reclaim resources.
- Whether bounded queues enforce rejection cleanly on overload.
- Whether heavy jobs starve lightweight interactive endpoints.
- Whether client retries produce duplicate mutations.
- Whether streaming leaks heap as file size grows.
- Whether browser main threads suffer long tasks on large payloads.

Tools like JMeter, Gatling, or k6 generate HTTP load; profilers and traces pinpoint bottlenecks. Configure test datasets and environment boundaries carefully to avoid impacting shared systems.

## 17. Common Design Mistakes

### Making Every Endpoint Async

Async adds complexity around executors, timeouts, error handling, and cancellation. Use it only when solving a real bottleneck or communication need.

### Treating Async as Non-Blocking

A Callable executing blocking JDBC on another worker still ties up that worker while waiting. Distinguish async request dispatch from non-blocking I/O.

### Using Unbounded Queues

Unbounded queues grow wait times and exhaust memory. Enforce bounded queue capacities, concurrency limits, and load shedding.

### Using @Async for Critical Durable Tasks

In-memory executors lose queued work on restarts. Durable work belongs in a job store or message broker with retries and idempotency.

### Holding Transactions Across External Calls

This pins database connections and locks across network waits. Keep transactions tight around atomic database operations.

### Setting Timeouts Without Cancelling Work

Clients give up while the server keeps computing or calling downstream services. Propagate deadlines and support cooperative cancellation.

### Growing Thread Pools to Fix Everything

More workers cannot cure slow databases, overloaded external APIs, or saturated CPUs. Measure pool saturation and downstream limits before tuning.

### Rendering Too Much DOM

Fast responses still freeze browsers when inserting thousands of nodes. Use pagination, virtualization, and chunked work.

### Ignoring Duplicate Requests

Double-clicks and client retries can trigger duplicate mutations. Guard critical operations with idempotency keys.

## 18. Design Workflow to Avoid Blocking and Long-Held Requests

When building an MVC feature, follow this sequence:

1. **Define latency targets.** How fast must the feature respond, and at which percentiles?
2. **Classify the work.** CPU-bound, I/O-bound, awaiting user input, or long background processing?
3. **Locate held boundaries.** Browser main thread, servlet thread, executor, DB connection, or transaction?
4. **Pick the execution model.** Synchronous, async request, non-blocking client, Web Worker, streaming, or background job.
5. **Enforce bounds.** Timeouts, deadlines, queue capacities, concurrency limits, and batch sizes.
6. **Design cancellation and retries.** Cooperative cancellation, idempotency, and retry caps.
7. **Protect UI state.** Loading, error, empty states, duplicate submission guards, and stale-response cancellation.
8. **Keep transactions short.** Never await users or networks inside database transactions.
9. **Measure.** Monitor p95/p99, queue waits, execution times, and pool saturation.
10. **Load and fault test.** Simulate slow downstreams, overload, timeouts, retries, and client disconnects.

Before wrapping up, ask:

- Is the main thread running heavy computations or excessive rendering?
- Do requests pin servlet workers while awaiting I/O?
- Are async executors bounded in both queue size and concurrency?
- Should long tasks move to background jobs?
- Are timeouts propagated to databases and external services?
- When clients cancel, can the server halt unneeded work?
- Are transactions or connections held open during streaming or network waits?
- Are write paths protected against retries and duplicate submissions?
- Do metrics pinpoint queue wait vs. execution time as the primary bottleneck?

## 19. Conclusion

Avoiding UI thread blocking and long-held requests requires understanding where work executes and what it waits on. Browsers must keep the main thread responsive for input and rendering; servers must bound hold times on servlet workers, executors, connections, and transactions.

Spring MVC provides async requests to release initial servlet threads while awaiting results, though blocking work still occupies another worker. For long-running tasks, durable background jobs fit better; for large payloads, streaming cuts buffering while still requiring worker and connection management. Combining timeouts, cancellation, backpressure, idempotency, and p95/p99 measurements keeps MVC applications responsive under rising load.
