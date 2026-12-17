# Evaluating Blocking, Virtual Threads, and Reactive on the Same Problem

An integration service needs to call a supplier's HTTP API to fetch stock levels by product SKU. At low load, three implementations appear equivalent: using a **blocking client** on platform threads, using the exact same blocking client executing on **virtual threads**, or using a **reactive client** with a non-blocking pipeline. All three receive JSON, verify status codes, and return data. When hundreds or thousands of requests wait on the network concurrently, results diverge across OS thread count, memory, queues, scheduling, backpressure mechanisms, and error-handling complexity.

The performance question is not "is reactive always faster than virtual threads?" or "do virtual threads replace every blocking thread?". The right question is: **Given the same HTTP contract, the same workload, the same connection budget, the same SLA requirements, and the same resource allocation, which model achieves the best fit in throughput, tail latency, stability, and operational cost?**

This lesson belongs to the **Performance** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, dedicated to designing reliable HTTP clients for service integrations: from URIs, headers, HTTP methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing. The focus is **evaluating blocking, virtual threads, and reactive on the same outbound HTTP problem**, without mixing architectures or workloads to create skewed comparisons.

After completing this lesson, you will be able to:

1. Explain **blocking I/O**, platform threads, **virtual threads**, and **reactive non-blocking I/O** in measurable terms.
2. Design a **same problem, same contract, same load** setup across three implementations.
3. Apply **Little's Law**, throughput, concurrency, latency, and queueing for load planning.
4. Write a blocking JDK HttpClient using a **fixed platform thread pool** and a **virtual-thread-per-task executor** on Java 21+.
5. Write a **Spring WebClient/Reactor** pipeline with concurrency limits, response validation, and cancellation.
6. Distinguish thread limits, connection pools, HTTP/2 streams, in-flight requests, upstream quotas, and CPU.
7. Structure benchmarks avoiding **coordinated omission**, bad warm-ups, or unfair transport/response-decoding differences.
8. Measure throughput, p95/p99, CPU, heap, GC, threads, vthreads, queue waits, and pool acquisitions.
9. Spot blocking inside reactive pipelines, virtual-thread pinning, unbounded queues, retry amplification, and race/cancellation bugs.
10. Choose architectures based on **measured results, team expertise, and correctness**, not technology labels.

> **Scope and versions:** Java **21+** for finalized virtual threads; JDK HttpClient, Spring RestClient, and Spring WebClient. Java snippets use Java 21; WebClient examples use Spring Framework 6.x, Reactor Core 3.x, and Jackson databind. Virtual-thread pinning behavior, default connectors, and observability tools vary across JDK/Spring versions: always record exact versions in benchmark reports. Latency/load figures in this lesson are **illustrative assumptions**, not actual benchmark results or performance guarantees.

## 1. Three Execution Models: Same HTTP, Different Ways of Waiting

### 1.1. Blocking on Platform Threads

With synchronous JDK HttpClient:

~~~java
HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

The thread calling **`send`** blocks until the method returns a response per the chosen body handler or throws an exception. If the application uses traditional platform threads and each request holds a worker for most of the network wait, concurrent waiting requests are usually bounded by **thread pool size**, stack memory, scheduler overhead, and queues.

Strengths:

- Sequential code, easy to read, debug, and manage transaction contexts.
- Smooth integration with blocking libraries, JDBC, and existing service logic.
- Effective at moderate load with bounded workers and sound HTTP connection pooling.

Limitations:

- When many requests wait on I/O concurrently, scaling up platform threads incurs stack memory, native resources, and context-switching costs.
- An undersized fixed thread pool introduces **executor queue wait** even before upstream overloads.
- Adding threads does not solve upstream rate limits, DNS, TLS, pool acquisition waits, or database bottlenecks.

### 1.2. Blocking Code Running on Virtual Threads

Virtual threads became a finalized feature in **Java 21 (JEP 444)**. A virtual thread does not occupy a dedicated platform thread throughout its lifetime. When executing **compatible blocking operations**, a virtual thread can **unmount** from its carrier platform thread, freeing the carrier for other work.

~~~java
try (var executor =
        java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(
            () -> http.send(request,
                    HttpResponse.BodyHandlers.ofString()));
    HttpResponse<String> response = future.get();
}
~~~

Thus the same sequential coding style can serve many more network-waiting tasks without spawning an equivalent number of platform threads. Yet **virtual threads do not make network latency disappear**, do not make the HTTP API respond faster, and do not magically turn every blocking library into non-carrier-blocking implementations.

Strengths:

- Simplifies concurrent I/O with familiar sequential code, exceptions, and stack traces.
- Fits most Java applications relying on blocking libraries and heavy outbound calls.
- Eliminates the need for huge worker thread pools solely for network waiting.

Limitations:

- Does not automatically provide **backpressure** or bound total outbound requests.
- Each virtual thread still consumes heap/continuation stacks and other resources.
- Carrier threads can still be tied up by **pinning** or native/blocking code unable to unmount; severity depends on JDK/runtime.
- Blocking databases, locks, `synchronized` blocks, and poorly designed libraries still cause contention and tail latency.

### 1.3. Reactive, Event-Loop, and Non-Blocking I/O

A reactive client like **Spring WebClient** builds on **Mono/Flux** publishers and an asynchronous I/O HTTP connector. A request holds no dedicated thread while awaiting a response. When bytes or signals arrive, event loops and reactive operators process them.

~~~java
Mono<String> response = webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(String.class);
~~~

The snippet above **only defines a publisher**; it performs no HTTP call until subscribed. A subscription may be triggered by a reactive server request, `StepVerifier`, `subscribe()`, or an appropriate terminal operator. Inside a WebFlux server, never call **`block()`** on the event loop to "wait for the result."

Strengths:

- High I/O concurrency with a small set of event-loop threads when the pipeline is genuinely non-blocking.
- Built-in support for composition, cancellation, Reactive Streams backpressure, and response streaming.
- Well suited when HTTP, databases, queues, and downstream handlers are all reactive/non-blocking.

Limitations:

- More complex code/data flow with operators, subscriptions, context propagation, and error signals.
- A single **blocking** operation on the event loop can stall many concurrent requests.
- `Flux` backpressure does not mean an upstream HTTP server always honors application-level demand.
- Codec buffering, connection pools, schedulers, heap, DBs, and quotas remain finite limits.

### 1.4. Essential Comparison Table

| Criterion | Blocking + Platform Threads | Blocking + Virtual Threads | Reactive + Non-Blocking HTTP |
| --- | --- | --- | --- |
| **Coding style** | Sequential, blocking. | Sequential, blocking at code level. | Publishers/operators, async signals. |
| **One call waiting on network** | Usually holds one platform worker. | Can unmount virtual thread; frees carrier. | Holds no dedicated worker if I/O is non-blocking. |
| **High concurrency with long I/O** | Needs large platform pools/queue tuning. | Many virtual threads; still needs admission control. | Many in-flight ops; needs concurrency/backpressure bounds. |
| **CPU-bound work** | Requires CPU cores; not free. | Requires CPU cores; not free. | Requires CPU cores; not free. |
| **Limiting upstream calls** | Bounded executor/semaphore/pool. | Semaphore/bulkhead/rate limiter; never treat virtual threads as quota. | `flatMap` concurrency/bulkhead/rate limiter. |
| **Legacy blocking libraries** | Natural fit. | Usually natural; check pinning/compatibility. | Requires isolating blocking or choosing reactive drivers. |
| **Streaming/backpressure** | Streams/iterators with manual management. | Streams/iterators with manual management. | `Flux`/backpressure stronger in properly built pipelines. |
| **Debugging** | Familiar sequential stacks. | Sequential stacks, many virtual threads. | Async call chains; requires tracing/context propagation. |
| **When upstream slows** | Worker occupancy/queues grow. | In-flight tasks/heap/pool waits grow. | In-flight subscriptions/buffers/queues grow. |
| **Auto-solves retries/timeouts?** | No. | No. | No. |

**Remember:** "Blocking" describes API call behavior; "virtual thread" describes JVM thread scheduling; "reactive" describes asynchronous data/signal processing. They do not sit on the same classification axis, yet can be compared as **three complete architectural configurations** serving the same use case.

## 2. Same Problem: Querying Stock from an HTTP API

### 2.1. Business Contract Shared by All Three Approaches

One logical operation:

~~~http
GET /v1/inventory/SKU-001 HTTP/1.1
Host: inventory.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-001","availableUnits":42}
~~~

Sample error response:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"title":"Inventory service unavailable","status":503}
~~~

This is a **hypothetical benchmark API**; the hostname is not a real endpoint. Each logical operation issues **one GET** and expects a JSON record with a valid `sku` and non-negative `availableUnits`. Never add hidden fan-out, caching, or retries to just one implementation.

### 2.2. Variables That Must Stay Identical

| Workload Component | Fair Comparison Rule |
| --- | --- |
| Endpoint/method | Identical GET, path template, query, and headers. |
| Payload | Identical JSON schema, byte counts, and validation. |
| Authentication | Identical bearer/API key if needed; never exclusive to one option. |
| Server think time | Identical delay distribution and error injection. |
| Logical operations | Identical count/arrival rate; no hidden request multiplication. |
| Timeouts | Identical connect/response/overall SLA budgets. |
| Retries | Disabled across all in baseline, or identical policy. |
| Connection reuse | Singleton clients and equivalent pool/HTTP versions. |
| In-flight limit | Identical concurrency admission cap for comparing configurations. |
| Response decoding | Identical JSON fields and schema checks; document library overhead. |
| Hardware/JVM | Identical CPU quota, RAM limit, heap, JDK build, and GC settings. |
| Client/server placement | Identical topology and network conditions. |
| Measurement | Identical load model, warm-up, duration, percentiles, and sampling. |

In particular, **never** compare a blocking client making two sequential calls against a reactive client running them in parallel; that measures **fan-out concurrency**, not the executor model. For multi-upstream scenarios, design a dedicated test specifying the critical path and giving all three models identical call counts and concurrency mechanisms.

### 2.3. Standard Data Model and Errors for Benchmarking

~~~java
public record InventoryDto(String sku, Long availableUnits) {
    public void validate() {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Missing sku");
        }
        if (availableUnits == null || availableUnits < 0) {
            throw new IllegalArgumentException(
                    "availableUnits must be nonnegative");
        }
    }
}
~~~

Using `Long` instead of `long` prevents Jackson from silently defaulting a missing field to `0` and treating invalid data as valid. In latency measurements, this validation must execute across all three implementations. On HTTP or JSON errors, preserve actual statuses and report failures; **never return a dummy `InventoryDto`**.

### 2.4. Three Workloads Worth Measuring

1. **I/O-bound happy path:** 200 small JSON, upstream delays of 20, 100, and 300 ms respectively.
2. **Mixed error path:** 95% success, 3% HTTP 503, and 2% timeouts, retries disabled in baseline.
3. **CPU-heavy transform:** larger JSON or transform, e.g., simulating 2–5 ms CPU per response; optionally add 4xx/large bodies to expose decode limits.

These percentages and delays are **hypothetical parameters for structuring tests**, not benchmark standards. In practice, also test warm connections vs cold TLS, 1 KB/32 KB/256 KB payloads, HTTP/1.1 vs HTTP/2, and server concurrency handling.

### 2.5. Measure Client and Upstream Separately

~~~mermaid
flowchart LR
    L["Load generator"] --> S["Application under test"]
    S --> A["Outbound HTTP client"]
    A --> Q["Connection/pool/stream budget"]
    Q --> U["Controlled upstream"]
    U --> Q
    Q --> A
    A --> S
    S --> L
~~~

If load generator, application, and upstream run on the same small machine, benchmarks may measure only CPU contention among three competing processes rather than client design. Prefer separate hosts/containers with explicit CPU quotas, capturing metrics on **both client and upstream**. For local setups, explicitly document limitations.

## 3. Pre-Measurement Math: Latency, Concurrency, and Throughput

### 3.1. Little's Law

In a statistically stable system, Little's Law states:

\[
L = \lambda W
\]

Where:

- **L**: average number of logical operations in the system.
- **\(\lambda\)**: average throughput/arrival rate (operations/second) in equilibrium.
- **W**: average time an operation spends in the system (seconds).

For example, if an application targets **500 GET/second** with **0.2 seconds** average response time, it needs roughly:

\[
L = 500 \times 0{,}2 = 100
\]

concurrent logical operations in the system. If upstream p99 spikes and average response time rises to **0.5 seconds** at the same throughput, average active count climbs to around **250**. This does not mandate 250 platform threads for reactive or virtual threads, yet it represents **concurrency demand** that must be bounded.

### 3.2. When Not to Apply Mechanically

Little's Law relates averages in stable systems. When load exceeds capacity, queues grow unboundedly, or steady state is unreached, you cannot plug low-load W to accurately predict high-load p99. Because W includes **queue wait + service time**, queueing sharply inflates response time near saturation.

### 3.3. Rough Throughput Ceiling from Concurrency Budget

With at most **C in-flight HTTP operations** each occupying capacity for an average **S seconds**:

\[
\text{max throughput from concurrency} \approx \frac{C}{S}
\]

With C=100 and S=0.2 seconds, ideal capacity is roughly **500 operations/s**. If the real upstream quota is 300 requests/s, sustained throughput cannot exceed 300 simply by adding threads. As S grows due to network latency, C becomes an increasingly strict ceiling.

This is solely a **structural approximation**, not an SLA commitment: pool acquisition, retries, rate limits, p99, CPU, and server capacity reduce achievable numbers.

### 3.4. Concurrency, Parallelism, and Throughput Are Not Synonyms

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple operations progressing/waiting together. | 500 GETs awaiting responses. |
| **Parallelism** | Multiple operations actively executing on CPU simultaneously. | 8 cores running JSON/crypto. |
| **Throughput** | Operations completed per second. | 320 GET/s. |
| **Latency** | Time of one operation from start to completion. | p95=280 ms. |
| **Queue wait** | Time waiting to enter executor/pool/bulkhead. | 150 ms before connecting. |
| **Service time** | Processing time after acquiring a resource. | 100 ms HTTP response. |

A virtual thread parked on I/O still counts as an **in-flight operation**, yet consumes no CPU core while waiting. A subscribed reactive publisher waiting on the network is likewise in-flight. Hence increasing concurrency does not always increase parallelism or throughput.

### 3.5. Tail Latency Governs User Experience

A workload with:

~~~text
p50 = 70 ms
p95 = 300 ms
p99 = 1500 ms
mean = 110 ms
~~~

may look healthy by mean alone, yet 1% of requests stall for 1.5 seconds. With fan-out, the probability that at least one downstream call is slow increases with call count. Measure **p50/p90/p95/p99/p99.9**, timeout rate, queue wait, and error rate with sample sizes large enough for meaningful tail percentiles.

## 4. Locking the HTTP Transport and Response Contract

### 4.1. Share One JDK HttpClient Across Both Blocking Models

Never build **a new `HttpClient` per request**. Doing so makes benchmarks measure connection initialization, TLS/DNS, and resource churn instead of comparing concurrency models. Use one shared, explicitly configured instance.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient sharedJdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

**HTTP/1.1** is chosen for the first benchmark branch to make connection behavior easy to observe. Run a separate branch for **HTTP/2** if provider and connector support it; never run blocking over HTTP/1.1 while reactive uses HTTP/2 and credit reactive for the throughput gap.

JDK HttpClient reuses connections internally. However, **`connectTimeout`** covers only connection setup; response/body timeouts, HTTP connection pooling, DNS, and overall business deadlines require separate observation. JDK HttpClient's public API does not expose every connection-pool tuning knob available in Apache HttpClient or Reactor Netty; document this transport's control limits clearly.

### 4.2. One Blocking Fetcher for Platform and Virtual Threads

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class InventoryBlockingFetcher {
    private static final int MAX_BODY_BYTES = 32 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;

    public InventoryBlockingFetcher(
            HttpClient http, ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    public InventoryDto fetch(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Inventory status " + response.statusCode());
            }
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(Locale.ROOT)
                    .startsWith("application/json")) {
                throw new IllegalStateException(
                        "Unexpected inventory media type");
            }

            byte[] payload = body.readNBytes(MAX_BODY_BYTES + 1);
            if (payload.length > MAX_BODY_BYTES) {
                throw new IOException("Inventory response too large");
            }
            if (payload.length == 0) {
                throw new IOException("Missing inventory JSON");
            }
            InventoryDto result = json.readValue(
                    payload, InventoryDto.class);
            if (result == null) {
                throw new IOException("Inventory JSON null");
            }
            result.validate();
            return result;
        }
    }
}
~~~

**`ObjectMapper`** is thread-safe across concurrent threads once configured and never mutated at runtime. Sharing one instance avoids startup/allocation noise. Never share mutable DTOs or non-thread-safe `SimpleDateFormat` across workers.

**This is a baseline for controlled small bodies**. `readNBytes(MAX_BODY_BYTES + 1)` bounds in-memory bytes and try-with-resources closes the body. **`HttpRequest.timeout` paired with `BodyHandlers.ofInputStream` does not guarantee all time spent reading `InputStream` after `send` returns is cut off at the exact deadline**; production requires a watchdog/read timeout/cancellation wrapping body consumption. Benchmarks must verify the transport does not hang indefinitely on slow upstream bodies.

A 503 error response must never become an empty `InventoryDto`. Measure **error status handling overhead** separately via a fault workload; in the success-only baseline, logical request counts and JSON validations must match.

### 4.3. Fairness Does Not Mean Identical Internal Code Paths

The blocking fetcher reads bytes directly and calls Jackson. WebClient uses HTTP message readers/codecs. The two decoding paths produce different allocations, so a realistic **end-to-end architecture** measurement includes this overhead. If the goal is isolating **concurrency scheduling**, add secondary benchmarks:

- Run the same **JDK HttpClient** for platform threads and virtual threads.
- For reactive, run WebClient with **`JdkClientHttpConnector`** backed by the same JDK HttpClient setup.
- Run a follow-up benchmark with **Reactor Netty** to evaluate Spring's typical reactive configuration.
- Measure JSON decoding and transforms on the same thread/scheduler if deeper decomposition is needed.

Never claim a difference between WebClient+Reactor Netty and JDK blocking is "purely due to reactive" while ignoring HTTP connectors, pools, codecs, compression, and negotiated protocols.

### 4.4. Separate Cold-Start from Steady State

Initial calls may involve DNS resolution, TCP/TLS setup, JIT warm-up, lazy class loading, or Jackson serializer/deserializer initialization. Measure separately:

- **Cold request latency:** startup experience for new clients/connections.
- **Warm steady-state:** warmed client/pool, measuring throughput/latency under steady load.
- **Connection churn:** upstream closing idle connections, DNS rotation, or elevated TLS handshakes.

Never mix cold and warm measurements into one p95 to project long-lived production service behavior.

## 5. Platform-Thread Blocking: Bounded Executor

### 5.1. Why Bound Tasks Submitted to the Pool?

~~~java
ExecutorService pool = Executors.newFixedThreadPool(100);
for (URI uri : urls) {
    pool.submit(() -> fetcher.fetch(uri));
}
~~~

This is **not** a safe throughput pattern if `urls` is huge. `newFixedThreadPool` uses an **unbounded work queue** by default; submitting millions of tasks spikes memory, ages requests in queue, and makes the client look busy with "in-flight work" that hasn't even started HTTP I/O.

For benchmarking, use a **sliding window** keeping at most C submitted-but-unfinished tasks. That gives both platform and virtual-thread variants the exact same **logical in-flight** cap.

### 5.2. A Shared Bounded Batch Runner

~~~java
import java.net.URI;
import java.util.List;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ExecutionException;

@FunctionalInterface
interface InventoryFetch {
    InventoryDto fetch(URI uri) throws Exception;
}

record InventoryBatchSummary(
        int completed, long totalAvailableUnits) {}

public final class InventoryBlockingBatch {
    private InventoryBlockingBatch() {}

    public static InventoryBatchSummary run(
            List<URI> urls, ExecutorService executor,
            InventoryFetch fetch, int maxInFlight)
            throws InterruptedException, ExecutionException {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be > 0");
        }

        CompletionService<InventoryDto> completions =
                new ExecutorCompletionService<>(executor);
        int submitted = 0;
        int completed = 0;
        int inFlight = 0;
        long totalUnits = 0L;

        while (submitted < urls.size() && inFlight < maxInFlight) {
            URI uri = urls.get(submitted++);
            completions.submit(() -> fetch.fetch(uri));
            inFlight++;
        }

        while (completed < urls.size()) {
            InventoryDto inventory = completions.take().get();
            totalUnits = Math.addExact(
                    totalUnits, inventory.availableUnits());
            completed++;
            inFlight--;
            if (submitted < urls.size()) {
                URI uri = urls.get(submitted++);
                completions.submit(() -> fetch.fetch(uri));
                inFlight++;
            }
        }
        return new InventoryBatchSummary(completed, totalUnits);
    }
}
~~~

This is a **happy-path benchmark runner for a finite input List**, not a complete production load-shedder. If any task throws, `get()` throws `ExecutionException` and the runner exits while already-submitted tasks may keep running. Production must collect per-operation outcomes, cancel/close outstanding tasks per policy, and record failures. For massive datasets, avoid allocating a List of millions of URIs—use a bounded producer/iterator stream instead.

Benefits of this design:

- Never exceeds **maxInFlight** outstanding tasks emitted by the runner.
- Thread pool can cap active platform workers as specified.
- Submitting the next task waits until one finishes.
- Identical submission and aggregation logic applies to the virtual-thread variant.

### 5.3. Running with Fixed Platform Threads

~~~java
int concurrency = 100;
InventoryBlockingFetcher fetcher =
        new InventoryBlockingFetcher(
                sharedJdkClient, new ObjectMapper());

try (var pool = java.util.concurrent.Executors
        .newFixedThreadPool(concurrency)) {
    InventoryBatchSummary result = InventoryBlockingBatch.run(
            urls, pool, fetcher::fetch, concurrency);
    System.out.println(result);
}
~~~

**`urls`** is a validated list of URIs shared identically across all variants. Build it **outside the measured region** so URI generation does not pollute timings. Never call `System.out.println` inside benchmark request loops, as console I/O skews latency.

### 5.4. Observing Queues and Workers

With fixed pool 100 and maxInFlight 100, tasks submitted by the runner start promptly when workers are free, though executor queue wait still appears if executors are shared. With maxInFlight=500 and a 100-thread pool, an **executor queue** forms; measure both configurations separately instead of pretending network concurrency reached 500.

If the HTTP pool cap is smaller than worker count, 100 threads can block waiting for connections, keeping CPU low while p99 climbs. Never raise platform thread count without first checking **HTTP connection acquisition wait**.

### 5.5. Practical Strengths of the Platform-Thread Model

If an application runs only 20–100 concurrent outbound operations against a fast upstream with an appropriately sized pool and bounded load, fixed platform threads meet SLAs with minimal complexity. There is no mandatory reason to switch architectures merely because virtual threads or reactive exist.

## 6. Virtual Threads: Keep Blocking APIs, Swap the Execution Mechanism

### 6.1. Swap Only the Executor, Keep All HTTP Behavior Identical

~~~java
int concurrency = 100;

try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    InventoryBatchSummary result = InventoryBlockingBatch.run(
            urls, executor, fetcher::fetch, concurrency);
    System.out.println(result);
}
~~~

This yields a **clean comparison** between platform and virtual threads: identical `InventoryBlockingFetcher`, identical JDK `HttpClient` instance/config, identical JSON decoding, identical input URLs, and identical `maxInFlight`—changing only the executor.

To observe virtual threads' advantage when many requests await network I/O, **sweep concurrency across multiple steps**—e.g., 20, 100, 300, 1000—and observe throughput, p99, CPU, and memory. At low concurrency with fast upstreams, the difference may be negligible compared to network time.

### 6.2. Never Use Virtual-Thread Count as a Rate Limiter

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (URI uri : millionsOfUrls) {
        executor.submit(() -> fetcher.fetch(uri));
    }
}
~~~

Virtual threads are lighter than platform threads on I/O waits, yet **not free**. Unbounded submission still creates massive virtual thread counts, outstanding HTTP requests, heap allocations, sockets, or pool waiters. You still need **bounded submission**, semaphores, bulkheads, upstream rate limiters, and **overall deadlines**.

### 6.3. Proper Role of Semaphores—Never Confuse with Executors

A simple pattern:

~~~java
java.util.concurrent.Semaphore permits =
        new java.util.concurrent.Semaphore(100);

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> {
        permits.acquire();
        try {
            return fetcher.fetch(uri);
        } finally {
            permits.release();
        }
    });
    InventoryDto result = future.get();
}
~~~

The semaphore bounds the HTTP critical section; **this snippet runs only a single future to illustrate the mechanism**, not a throughput benchmark. Submitting a million virtual threads that all block on `permits.acquire()` still retains a million tasks in memory. Therefore **admission control before submission** or a bounded producer is better for large streams. In production, use `tryAcquire(timeout)` with proper error/interrupt policies so tasks never wait forever.

### 6.4. Virtual Threads Are Not a "Huge Thread Pool"

Java designs for **virtual-thread-per-task**, not pooling virtual threads for reuse like platform workers. Each virtual thread represents one logical task and finishes when the task ends. Control concurrency with **resource budgets**, not by recycling a small pool of virtual threads.

### 6.5. Carrier Threads and CPU Limits

Virtual threads are scheduled onto carrier platform threads. When a virtual thread runs CPU-bound JSON transforms, it occupies a carrier and CPU time. On 8 cores, spawning 10,000 virtual threads to execute 10,000 heavy hashing/JSON tasks still cannot run 10,000 CPU tasks simultaneously. For CPU-bound workloads, optimizing algorithms, batching, allocations, CPU capacity, and rate/queue control matters far more than changing thread models.

### 6.6. Pinning and Differences Across JDK Versions

In **Java 21**, a virtual thread can become **pinned** to its carrier in cases such as blocking while holding a `synchronized` monitor or inside native code; prolonged pinning defeats unmounting. The JDK provides Java Flight Recorder (JFR) events to observe virtual-thread pinning alongside corresponding tracing diagnostics.

**JDK 24 / JEP 491** updated monitor handling so virtual threads can block inside `synchronized` without pinning as before. This **does not mean every native/blocking call unmounts safely on every JDK**, and lock contention still slows execution. Always record the **JDK build** in benchmarks, use JFR/thread diagnostics, and inspect actual libraries in use. Never rewrite every `synchronized` to `ReentrantLock` blindly based on outdated guidance.

### 6.7. ThreadLocal, Context, and Resource Ownership

Virtual threads support `ThreadLocal`, yet you should avoid storing large objects per task in `ThreadLocal`. With thousands of live virtual threads, copied contexts and per-thread allocations inflate heap usage. Always:

- Clean up `ThreadLocal`/context after operations; never retain references indefinitely.
- Never share mutable request state/HTTP headers across tasks.
- Isolate credentials/tenant contexts per request.
- On task interrupt/cancellation, stop creating new HTTP work and release permits.
- Measure **live virtual threads**, **carrier occupancy**, and **live heap objects**, not platform thread counts alone.

### 6.8. When Do Virtual Threads Shine Most?

When a service already relies on blocking HTTP/JDBC libraries with many independent I/O-waiting requests, yet the codebase does not warrant end-to-end reactive migration, virtual threads offer a straightforward path to higher **concurrency efficiency**. Still verify API/provider rate limits, connection pools, thread-local memory, database capacity, and JDK/runtime compatibility.

## 7. Reactive WebClient: Asynchronous with Bounded Concurrency

### 7.1. Keep JDK Transport as a Fair Control Branch

In the API/concurrency comparison branch, WebClient can be configured with **`JdkClientHttpConnector`** atop the identical JDK `HttpClient` settings. When measuring, create an equivalent client/connector per run so workloads never contend on the same pool.

~~~java
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

ExchangeStrategies codecLimits = ExchangeStrategies.builder()
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(32 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .clientConnector(
                new JdkClientHttpConnector(sharedJdkClient))
        .exchangeStrategies(codecLimits)
        .build();
~~~

Sharing the **same transport/JDK HttpClient configuration** removes one confounding variable. However, WebClient still uses Reactor pipelines and Spring codecs whereas the blocking fetcher parses Jackson directly; this is an **architecture-level comparison**, not a pure scheduler microbenchmark. Keep payload/schema/validation and failure policies identical, and document remaining differences.

### 7.2. Reactive Fetcher Validating Status and Body

~~~java
import java.net.URI;
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryReactiveFetcher {
    private final WebClient client;

    public InventoryReactiveFetcher(WebClient client) {
        this.client = client;
    }

    public Mono<InventoryDto> fetch(URI uri) {
        return client.get()
                .uri(uri)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    if (status != 200) {
                        return response.releaseBody().then(
                                Mono.<InventoryDto>error(
                                    new IllegalStateException(
                                        "Inventory status " + status)));
                    }
                    MediaType contentType = response.headers()
                            .contentType().orElse(null);
                    if (contentType == null
                            || !MediaType.APPLICATION_JSON
                                    .isCompatibleWith(contentType)) {
                        return response.releaseBody().then(
                                Mono.<InventoryDto>error(
                                    new IllegalStateException(
                                        "Unexpected inventory media type")));
                    }
                    return response.bodyToMono(InventoryDto.class)
                            .switchIfEmpty(Mono.error(
                                    new IllegalStateException(
                                        "Missing inventory JSON")))
                            .doOnNext(InventoryDto::validate);
                })
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

With WebClient, publishers execute only upon subscription. **`exchangeToMono`** lets you check statuses before decoders run. Unused-body paths call **`releaseBody`**, while `bodyToMono` consumes the body. The snippet applies a reactive-pipeline timeout, yet you must verify actual request/connection/body cancellation across the connector; never assume an application timeout cancels arbitrary external blocking sinks.

The JDK blocking code caps responses at 32 KiB. WebClient codecs use **`maxInMemorySize=32KiB`** to bound buffering for applicable readers; add limits on headers, decompression, JSON nesting, and input size for untrusted providers. If JSON is invalid, the reactive fetcher emits an error, and successful baseline counts must exclude failures.

### 7.3. Reactive Batch with Bounded `flatMap` Concurrency

~~~java
import java.net.URI;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class InventoryReactiveBatch {
    private final InventoryReactiveFetcher fetcher;

    public InventoryReactiveBatch(InventoryReactiveFetcher fetcher) {
        this.fetcher = fetcher;
    }

    public Mono<InventoryBatchSummary> run(
            List<URI> urls, int maxInFlight) {
        if (maxInFlight < 1) {
            return Mono.error(
                    new IllegalArgumentException("maxInFlight must be > 0"));
        }
        return Flux.fromIterable(urls)
                .flatMap(fetcher::fetch, maxInFlight)
                .reduce(
                    new InventoryBatchSummary(0, 0L),
                    (summary, item) -> new InventoryBatchSummary(
                        summary.completed() + 1,
                        Math.addExact(
                            summary.totalAvailableUnits(),
                            item.availableUnits())));
    }
}
~~~

Setting **`maxInFlight=100`** allows at most roughly 100 asynchronous inventory fetch `Mono`s subscribed simultaneously via `flatMap` (with each inner publisher emitting one DTO). Never write unbounded `flatMap` over huge sources. For infinite streams, upstream sources also need backpressure and queue caps; bounding `flatMap` alone is insufficient if an earlier operator buffers unboundedly.

Running inside a **standalone test/benchmark harness**:

~~~java
InventoryReactiveBatch reactive = new InventoryReactiveBatch(
        new InventoryReactiveFetcher(webClient));

InventoryBatchSummary result = reactive.run(urls, 100)
        .block(Duration.ofSeconds(90));
System.out.println(result);
~~~

**Never call `block()` per HTTP operation.** Blocking once at the edge of a **standalone harness** simply awaits the whole batch; it does not turn requests inside `flatMap` into synchronous GETs. Inside a WebFlux request handler, return the **`Mono/Flux`** directly instead of blocking on the event loop.

### 7.4. Reactor Netty Is Another Benchmark Axis

A common Spring reactive configuration:

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.http.client.HttpClient;

ConnectionProvider provider = ConnectionProvider.builder(
        "inventory-benchmark")
        .maxConnections(100)
        .pendingAcquireMaxCount(200)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient nettyHttp = HttpClient.create(provider)
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(3));

WebClient nettyClient = WebClient.builder()
        .clientConnector(
                new ReactorClientHttpConnector(nettyHttp))
        .exchangeStrategies(codecLimits)
        .build();

// After the benchmark finishes and no active subscriptions remain:
provider.dispose();
~~~

This is the **WebClient + Reactor Netty** branch, not the same transport as JDK blocking. Record which connector each run uses. When using a custom `ConnectionProvider`, manage lifecycle cleanup. **`maxConnections`** and **`pendingAcquireMaxCount`** govern pool admission/queueing; **`flatMap` concurrency** caps logical subscribed calls. Tune both bounds together. Under HTTP/2, stream count cannot be inferred directly from TCP socket count.

### 7.5. Blocking Snuck Into a Reactive Event Loop Invalidates Conclusions

~~~java
// Do not do this on the event loop if the method runs blocking DB calls:
return webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(InventoryDto.class)
        .map(dto -> blockingJdbcRepository.saveAndReturn(dto));
~~~

If JDBC takes 200 ms and `map` runs on the event loop, the handful of event-loop threads stall, spiking tail latency across many unrelated requests. Use a reactive DB driver, or isolate blocking work on a bounded scheduler/worker pool:

~~~java
return inventoryReactiveFetcher.fetch(uri)
        .flatMap(dto -> Mono.fromCallable(
                        () -> blockingJdbcRepository.saveAndReturn(dto))
                .subscribeOn(reactor.core.scheduler.Schedulers
                        .boundedElastic()));
~~~

In production, **`boundedElastic` is not an unlimited resource**: it enforces thread/queue caps; inspect those caps and downstream behavior. Java runtime and Reactor versions also affect `boundedElastic` execution; document scheduler configuration in benchmarks, and never benchmark a blocking-DB reactive pipeline against JSON-only blocking variants.

### 7.6. When Does Reactive Clearly Shine?

Reactive fits best when an application composes multiple I/O streams, maintains an end-to-end non-blocking pipeline, processes streaming responses, and expresses **cancellation/backpressure** explicitly in dataflow. Real benefits require keeping the entire chain free of event-loop blocking and enforcing **bounded resources**. Never swap RestClient for WebClient expecting automatic CPU drops or latency gains.

## 8. HTTP Client, Connection Pooling, and HTTP/2: Shared Constraints

### 8.1. Changing Thread Models Does Not Change Upstream Capacity

~~~mermaid
flowchart LR
    A["Logical operations"] --> B["Admission / bulkhead"]
    B --> C["Platform / virtual / reactive execution"]
    C --> D["HTTP pool / stream acquisition"]
    D --> E["DNS + connect + TLS"]
    E --> F["Provider HTTP API"]
    F --> E
    E --> D
    D --> C
~~~

If upstream accepts only 100 concurrent requests, creating 10,000 virtual threads or subscriptions will not make the server handle 10,000 concurrent requests. Excess load queues at client, proxy, kernel, or provider, or triggers 429/503/resets. Moving a backlog from an executor queue into an HTTP pool queue may make "waiting threads" charts look prettier without improving **end-to-end latency**.

### 8.2. Limiters Do Not Replace Each Other

| Limiter | What It Protects | How to Observe |
| --- | --- | --- |
| **Platform worker pool** | OS threads executing blocking tasks. | Active workers, executor queue wait. |
| **Virtual-thread admission budget** | Logical tasks admitted. | Active virtual threads, queued submissions. |
| **Reactive `flatMap` concurrency** | Concurrently subscribed inner publishers. | Active subscriptions, downstream demand. |
| **HTTP connection pool** | TCP connections/client resources. | Active/idle connections, acquire wait. |
| **HTTP/2 stream limit** | Streams across HTTP/2 connections. | Stream concurrency, refused/reset streams. |
| **Upstream rate limit** | Requests/sec, minute, or token quotas. | 429, Retry-After, remaining quota. |
| **Bulkhead** | Concurrency per dependency/operation. | Accepted/rejected/queue duration. |
| **CPU/GC/memory budget** | Local compute and allocation capacity. | CPU saturation, GC pauses, heap usage. |

Across multiple service instances, a cap of **100 per instance** yields **100 × replicas** total upstream requests. For shared per-API-key/account quotas, use a distributed rate limiter/coordinator rather than local semaphores alone.

### 8.3. HTTP/1.1 and HTTP/2 Must Be Tested Separately

HTTP/1.1 typically does not multiplex concurrent requests on one connection like HTTP/2. HTTP/2 opens multiple streams over one TCP connection, so a low `maxConnections` does not mean low in-flight calls. **Server-advertised `SETTINGS_MAX_CONCURRENT_STREAMS`**, connection/window flow control, and client pooling govern throughput.

To compare fairly:

- Record the **negotiated protocol** for every run.
- Use the same HTTP version across all three variants in the main comparison branch.
- Measure both TCP connections **and** active HTTP/2 streams.
- Separate HTTP/2 multiplexing gains from reactive/virtual-thread scheduling gains.
- Test HTTP/2 stream resets, GOAWAY, and reconnects under overload.

Never assume setting HTTP/2 preference means requests actually used HTTP/2; verify negotiated protocol, TLS ALPN, and proxy support.

### 8.4. DNS, TLS, and Keep-Alive

If every request opens a fresh TCP/TLS connection, handshake latency masks any differences between thread models. Compare warm keep-alive consistently first; run connection-churn scenarios separately:

~~~text
warm keep-alive            -> steady-state concurrency
new TLS connection/request -> handshake + network overhead
DNS rotation               -> resolver/cache + connection lifecycle
idle timeout close         -> retry/new connection behavior
HTTP 429/503               -> backpressure/retry behavior
~~~

Never disable TLS hostname verification, accept all certificates, or turn off security validation to inflate benchmark scores. Plain loopback HTTP suffices for functional tests, whereas production-relevant performance needs representative network/TLS topologies.

### 8.5. Connection Acquisition Wait Is a Mandatory Metric

When CPU is low yet p99 is high, measure **pool pending-acquire wait**, HTTP request service time, upstream response time, and executor/bulkhead queues. The pool may be undersized. Yet raising `maxConnections` helps nothing if upstream is saturated; monitor errors/429 rates simultaneously.

### 8.6. Response Bodies and Pool Reuse

JDK `BodyHandlers.ofInputStream`, RestClient response streams, and WebClient `DataBuffer`s must all be consumed/released/closed per API contract. Throwing exceptions after headers without releasing the body exhausts pools regardless of virtual threads or reactive pipelines. In benchmarks, assert that **after a wave of 404/503/malformed JSON responses, subsequent requests still succeed** within deadline; never test only the happy path.

### 8.7. Queues Are Where Unfinished Work Accumulates

A system can accumulate multiple consecutive queues:

~~~text
Ingress waiting requests
  -> worker/executor queue
  -> bulkhead queue
  -> HTTP connection acquire queue
  -> proxy/upstream queue
  -> DB queue
~~~

If all queues grow without an **overall deadline**, users wait multiples of the SLA without knowing where time went. Every request needs a budget and cancellation policy. Never stack unbounded queues and claim the system "handles load well" merely because errors didn't fire.

## 9. Designing Fair and Reproducible Benchmarks

One throughput bar chart cannot declare a technology winner. Benchmarks require a **testable hypothesis, primary metrics, controlled confounders, and stop conditions**. Running once on a developer laptop with default pools yields a local observation, not a generalizable truth.

### 9.1. Start from Concrete Hypotheses

Example three hypotheses:

1. For **100% I/O-bound requests** at high concurrency, virtual-thread blocking needs fewer platform workers than fixed-thread blocking to hold identical throughput.
2. Reactive WebClient can achieve strong memory/thread characteristics when the full pipeline is genuinely non-blocking, yet carries extra operator/codec overhead at very low load.
3. Once upstream is saturated or rate-limited, raising concurrency past the knee **never improves successful throughput**, only inflating queue wait, error rates, and p99.

Design benchmarks to **falsify or support** each hypothesis rather than proving a favored model wins.

### 9.2. Independent, Controlled, and Dependent Variables

| Role | Variables |
| --- | --- |
| **Primary independent variable** | Platform-thread blocking, virtual-thread blocking, reactive pipeline. |
| **Secondary independent variables** | Concurrency cap, server response delay, payload size, error rate, HTTP version. |
| **Controlled variables** | CPU quota, JDK/Spring versions, TLS, client lifecycle, endpoint, JSON schema, auth, retries, network topology. |
| **Measured outcomes** | Successful RPS, failure rate, p50/p95/p99, CPU, allocations, heap, GC, thread count, queue/pool waits. |
| **Confounding variables** | DNS cache, JIT warm-up, OS scheduling, noisy neighbors, connection churn, client/server saturation. |

Change **one factor at a time** for clean micro-experiments; for multi-factor benchmarks, document the matrix and interactions explicitly. For instance, HTTP/2 alters pool bottlenecks relative to HTTP/1.1, so always label by protocol.

### 9.3. Recommended Workload Matrix

| Scenario | Upstream Latency | Response Size | Injected Failures | Purpose |
| --- | --- | --- | --- | --- |
| **A — short I/O** | 20 ms | 1 KiB | 0% | Measure overhead on short network calls. |
| **B — medium I/O** | 100 ms | 1 KiB | 0% | Test holding 100–1,000 in-flight. |
| **C — long I/O** | 300 ms | 1 KiB | 0% | Expose platform worker occupancy. |
| **D — decode heavy** | 50 ms | 64 KiB | 0% | Measure CPU/JSON allocations. |
| **E — availability errors** | 100 ms | 1 KiB | 3% 503, 2% timeouts | Verify failed ops and cleanup. |
| **F — quota pressure** | 100 ms | 1 KiB | 429 above quota | Evaluate rate limiters, not error RPS. |
| **G — cold/churn** | Variable | 1 KiB | Periodic connection closes | Measure TLS/connection overhead. |
| **H — CPU work** | 20 ms | 1 KiB | 0%; extra CPU transform | Locate CPU-bound crossover. |

All values here are **suggested experiment settings**, not measured results. For server delays, use distributions with variance: fixed delays expose baseline mechanics, while skewed distributions (e.g., 90% fast, 9% medium, 1% slow) expose tails and queueing.

### 9.4. Sweep Concurrency Instead of Picking One Point

For example, test:

~~~text
maxInFlight = 10, 25, 50, 100, 200, 500, 1000
~~~

At each step:

1. Warm up enough for JIT, HTTP pools, and JSON decoders to stabilize.
2. Run steady state long enough for statistically meaningful p99 samples.
3. Record successful RPS, failed RPS, p95/p99, and queue/pool waits.
4. Record CPU, heap, and GC concurrently with throughput.
5. Repeat multiple rounds to expose variance.
6. Stop raising load once SLOs/error budgets break or resources saturate.

Never report only **max RPS**; a config reaching high RPS at p99=8 seconds with 20% 429s is worse than a slightly lower-throughput, stable configuration.

### 9.5. Two Distinct Benchmark Layers

**Client-in-isolation benchmark:** A harness invokes `InventoryBlockingFetcher` or `InventoryReactiveFetcher` directly against a controlled upstream. This isolates scheduler/HTTP client/codec overhead without full service costs.

**End-to-end service benchmark:** A load generator hits the application, which calls upstream. This includes the ingress server model (Servlet/WebFlux), response serialization, auth filters, application context, telemetry, and downstream paths. Comparing Servlet workers vs WebFlux server evaluates **the whole server stack**, not just the outbound HTTP client.

Run both before major migrations and never collapse them into one number.

### 9.6. Warm-Up, Measurement, and Repetition

Reference workflow:

~~~text
Prepare isolated environment
  -> Verify server health and deterministic JSON
  -> Start JVM, load classes, warm client/connection pool
  -> Warmup at moderate load
  -> Measure steady state with fixed duration
  -> Record CPU/memory/GC/latency/RPS/errors
  -> Cool down/reset upstream state
  -> Repeat 3–5+ independent runs
  -> Report median + variation/confidence interval
~~~

No single warm-up duration fits all setups. JIT/GC/network/caches stabilize at different rates; watch warm-up convergence charts rather than the clock alone. If a 30-second run collects only a few thousand samples, p99.9 lacks statistical confidence.

### 9.7. Randomize Run Order

Always running platform first, virtual second, and reactive last lets host thermals, OS caches, upstream autoscaling, or JVM GC drift bias results by position. Rotate order:

~~~text
Run 1: virtual -> reactive -> platform
Run 2: platform -> virtual -> reactive
Run 3: reactive -> platform -> virtual
~~~

Initialize and tear down clients, connections, and workload states identically. If reusing a JVM to avoid cold-start noise, document run order and reset state between variants; if starting a fresh JVM per run, record process startup overhead separately.

### 9.8. Never Use JMH as the Sole End-to-End HTTP Tool

**JMH** excels at Java micro-operations like JSON serialization, CPU transforms, or in-JVM allocations when designed properly. Measuring network I/O, HTTP pools, concurrency, and upstream rate limits inside a single JMH method easily misfires due to sampling/warm-up/infra bottlenecks. Use a **load generator** (k6/Gatling/JMeter or a verified harness) for end-to-end service load, and JMH for isolated CPU components.

## 10. Closed-Loop, Open-Loop, and Coordinated Omission

### 10.1. Closed-Loop Load

In closed-loop:

~~~text
N clients:
  send request -> wait response -> send next request
~~~

When upstream slows down, clients naturally emit **fewer requests**. Throughput drops and latencies look "calmer" than in a system where real arrivals continue unabated. Closed-loop reveals maximum completion throughput with N fixed clients, yet fails to simulate arrival pressure independent of response time.

### 10.2. Open-Loop Load

In open-loop:

~~~text
Target arrivals:
  100 req/s -> 200 req/s -> 400 req/s ...
  independent of when previous requests finish
~~~

This fits real-world arrivals that do not slow down just because a service lags. It requires a **bounded generator queue** and reporting **offered load vs achieved load**; if the generator bottlenecks and falls behind schedule, mark the result as generator-limited.

### 10.3. What Is Coordinated Omission?

Suppose a server normally responds in 50 ms but stalls for 5 seconds. A closed-loop client sends a request and waits; during those 5 seconds it **stops sending** requests that would have arrived under a steady arrival rate. Percentiles computed only over actually sent requests understate the wait missed arrivals would suffer.

That is **coordinated omission**: measuring on a schedule coupled to the system under test underestimates tail latency under real load. Use open-loop generators or recorders tracking **intended/scheduled start times** and apply appropriate correction. Never publish closed-loop percentiles assuming they represent open-loop production arrivals.

### 10.4. Separate Queue Wait Before Request Transmission

A load generator might observe:

~~~text
scheduled arrival at t=0
waited 120 ms in client admission queue
HTTP send began at t=120 ms
HTTP response completed at t=250 ms
~~~

Starting the timer at **HTTP send** reports **130 ms**, even though the user waited **250 ms** since arrival. Measure:

\[
W_{\text{end-to-end}} =
W_{\text{admission queue}} +
W_{\text{pool acquire}} +
W_{\text{network/provider}} +
W_{\text{decode/processing}}
\]

Components may overlap depending on instrumentation; never sum overlapping sub-timers expecting exact equality. Above all, **start timing at logical arrival** when evaluating caller SLAs.

### 10.5. Load Generators Have CPU and Network Limits Too

If the load generator hits 100% CPU, misses target arrivals, or shares a thread pool with the client under test, results reflect generator saturation. Run the generator on a separate host/CPU quota and monitor generator CPU, socket errors, dropped scheduled requests, and achieved arrival rate.

### 10.6. Sweep Both Offered RPS and Concurrency

Two complementary sweeps:

- **Concurrency sweep:** cap in-flight at C, observe max completion throughput and latency vs C.
- **Offered-rate sweep:** send 50, 100, 200, 400, 800 arrivals/s independently to observe saturation/queues/failures and SLOs.

Never plot both datasets on the same "RPS" axis without noting the load model. Reports must specify closed-loop vs open-loop, arrival schedule, request timeouts, queue policy, and sample counts.

## 11. Collecting Metrics and Telemetry at the Right Layers

### 11.1. Minimal Metric Groups

| Group | Metrics | Question Answered |
| --- | --- | --- |
| **Business throughput** | Logical operations attempted/succeeded/failed per second. | Is real business work completing? |
| **Latency** | End-to-end p50/p95/p99, max, timeout rate. | How long do callers wait? |
| **Execution** | Active platform workers, active virtual threads, event-loop utilization. | What holds execution capacity? |
| **Admission** | Rejected requests, queued count/age, bulkhead wait. | Is backlog piling up? |
| **Network/pool** | Active/idle connections, pending acquires, active HTTP/2 streams. | Is the pool or server the bottleneck? |
| **CPU** | Process CPU utilization, cores/quota, profiling flamegraphs. | Is CPU saturated? |
| **Memory/GC** | Heap used/committed, allocation rate, GC pauses, object churn. | Are too many objects/tasks allocated? |
| **Correctness** | Invalid JSON, wrong statuses, mismatched DTOs, oversized bodies. | Are errors hidden or data lost? |
| **Resilience** | 429/503s, retries, circuit rejections, cancellations, timeouts. | Is load self-amplifying? |

Exact metric names vary across Micrometer, JFR, Spring/Netty, and app instrumentation. Never assume **JDK HttpClient** exposes the exact same pool metrics as Reactor Netty.

### 11.2. Java Flight Recorder and JDK Tools

**Java Flight Recorder (JFR)** captures CPU, GC, allocations, lock contention, thread states, and virtual-thread events per JDK support. Record during a representative load window and inspect:

- Runnable, waiting, and parked platform threads.
- Virtual thread lifecycle/parking/pinning events when emitted and enabled.
- Heap allocation hot spots, Jackson decoding, and HTTP client internals.
- GC pauses and allocation rates.
- `synchronized`/lock contention and blocking calls stalling carriers or event loops.

**`jcmd`**, JVM thread dumps, Java Mission Control, and profilers enable deeper analysis. During benchmarks, avoid ultra-heavy logging or full JFR stack tracing if it alters load; measure observability overhead and run baselines with matching instrumentation.

### 11.3. Reactive Event-Loop Diagnostics

When reactive p99 degrades unexpectedly:

1. Check whether **`block()`, `Thread.sleep()`, `synchronized` contention, JDBC, or synchronous file I/O** runs on the event loop.
2. Measure event-loop task execution duration and pending tasks.
3. Monitor `boundedElastic` queue/active workers when bridging blocking code.
4. Check if large JSON decoding or CPU transforms hog the event loop.
5. Inspect Netty pool acquire waits/active connections and `DataBuffer` memory.
6. Measure dropped/cancelled subscriptions, `retryWhen` attempts, and backpressure demand.

BlockHound can help catch blocking calls on reactive threads in suitable test environments, yet compatibility varies by JVM/agent/library versions; never treat it as absolute proof no blocking exists anywhere.

### 11.4. Virtual-Thread Diagnostics

If the virtual-thread variant fails to scale:

1. Verify **JDK build** and runtime virtual-thread support.
2. Measure carrier utilization/pinning via JFR or relevant diagnostics.
3. Check for blocking inside native calls, `synchronized` (older JDKs), locks, and `ThreadLocal` overhead.
4. Inspect HTTP pool acquisition queues and upstream quotas.
5. Count active logical tasks, live heap objects, and completed tasks/s.
6. Distinguish tasks parked on I/O from tasks consuming CPU.

Never conclude "virtual threads aren't working" just because platform thread count stays constant—keeping platform thread occupancy low during I/O waits is a primary goal of virtual threads.

### 11.5. Platform-Thread Diagnostics

When a fixed platform pool saturates:

- Active thread count and executor queue length/age.
- Thread states: blocking HTTP reads, pending pool acquires, lock waits.
- Stack memory, CPU context switching, long GC pauses.
- `RejectedExecution`/timeouts and admission policies.
- Requests waiting on upstream relative to available worker threads.

If queue wait dominates p99 while upstream response time stays fast, review worker counts/admission/load shedding; if upstream is rate-limiting, adding threads solves nothing.

### 11.6. High-Cardinality Metrics Can Skew Benchmarks

Never place SKUs, raw URL queries, user IDs, request IDs, or random correlation IDs in metric labels. Thousands of unique series burn CPU/memory and distort benchmarks themselves. Use low-cardinality dimensions: **operation name**, route template, HTTP status family, dependency name, execution model, and failure category.

## 12. Interpreting Results: Capacity Principles Matter More Than Tech Labels

### 12.1. Ideal Capacity Table, Not a Real Benchmark

Assume every GET returns 200, occupies a request slot for W seconds on average, with no rate-limit/CPU/transport bottlenecks. Holding at most C concurrent requests yields an ideal completion rate:

| C — In-Flight Limit | W — Mean | C / W — Illustrative Calculation |
| ---: | ---: | ---: |
| 50 | 0.1 s | 500 GET/s |
| 100 | 0.1 s | 1,000 GET/s |
| 100 | 0.5 s | 200 GET/s |
| 300 | 0.3 s | 1,000 GET/s |
| 500 | 0.5 s | 1,000 GET/s |
| 1,000 | 0.1 s | 10,000 GET/s |

**These are ideal queueing calculations, not measured benchmarks.** When C and W match, all three architectures obey the same capacity constraint. Differences lie in **the cost of sustaining C operations**, CPU/memory/queue/timeout orchestration, and real connector constraints.

If upstream quota caps at **600 GET/s**, adding concurrency to chase 1,000 GET/s in the table will not generate 400 extra successful GETs/s—it triggers 429s or severe latency growth.

### 12.2. Signs of Platform-Thread Saturation

~~~text
Active platform workers == pool size
Executor queue wait rises with offered load
Application CPU is not saturated
HTTP upstream responds fast once requests actually go out
~~~

This signals pool threads likely cap in-flight GETs. You can raise pool size within bounds, or test virtual threads/reactive. Yet if queues grow at HTTP pool acquisition or upstream quota, swapping executors merely shifts the bottleneck elsewhere.

### 12.3. Signs of Healthy Virtual-Thread Scaling

~~~text
Logical in-flight requests scale within permitted bounds
Platform carrier threads stay low or stable
CPU shows no severe scheduler contention
Heap/GC and HTTP pool waits stay acceptable
Successful throughput climbs before upstream saturation
~~~

Virtual threads do not use 0 bytes; benchmarks must measure **heap, live tasks, pinned carrier events, and memory per successful operation**. One million live virtual threads can consume substantial heap even with few carrier platform threads.

### 12.4. Signs of a Healthy Reactive Pipeline

~~~text
Event loops never block on JDBC/sleep/long CPU transforms
Active subscriptions <= concurrency budget
Pool pending acquires and DataBuffer memory are bounded
Downstream demand is respected in streaming scenarios
Cancellation prevents unintended new requests
Successful throughput and tail latency meet SLAs
~~~

If p99 degrades with high event-loop CPU and BlockHound/JFR reveals blocking JDBC, the issue is violating non-blocking assumptions rather than "reactive being slow." If Reactor Netty's pool is smaller than blocking JDK's effective capacity, align pools before comparing.

### 12.5. Signs of Upstream Saturation

~~~text
Offered RPS rises while successful RPS barely moves
429/503/timeouts climb
Server-side queue wait / active threads / DB locks rise
Client queue/pool wait rises
End-to-end p99 degrades steadily
~~~

In this regime, every client model needs **admission control, rate limiting, load shedding, and timeouts**—not infinite threads or sockets.

### 12.6. When Arrivals Exceed Capacity for Extended Periods

Suppose target load is 800 requests/s while sustainable capacity is 500 requests/s. Without rejections, queue bounds, or reduced arrivals, the backlog grows roughly **300 requests/second** in a simple model—nearly **3,000 extra unfinished requests** after 10 seconds. Queues are not free: they burn memory and inflate latency, causing operations to time out after long waits.

**Backpressure** means controlling or signaling demand; when arrivals come from uncoordinated external clients, enforce **rejections/429/503** per API semantics or load shedding instead of expecting a `Flux` to make callers send fewer requests.

### 12.7. Latency vs Resource Cost Trade-Offs

Models achieving equal throughput may differ in:

- CPU cycles per successful request.
- Allocated bytes per request.
- Live heap at equal in-flight concurrency.
- OS threads and context switches.
- p99 when offered load nears capacity.
- Error recovery tails and cancellation latency.
- Deployment complexity and debugging/operational burden.

**Never claim "3x faster"** from comparing RPS across configs with differing `maxInFlight`, HTTP/2, retries, or harnesses. Report numbers alongside exact conditions and uncertainty.

### 12.8. When Is p50 Good Yet p99 Bad?

Typical causes:

- HTTP pool has 20 connections while 200 requests are in-flight, building pending-acquire queues.
- 503 retries with synchronized backoff firing bursts together.
- Large GC pauses or allocation spikes on big JSON bodies.
- Brief blocking on the Reactor event loop.
- Prolonged virtual-thread carrier pinning on older JDKs.
- Upstream tail latency amplified across fan-out calls.
- TLS renegotiation/connection churn or intermittent DNS failures.

Inspect **latency breakdowns + workload traces + JFR/server-side metrics** before tuning thread counts.

## 13. CPU-Heavy Work, Streaming, and Memory Sizing

### 13.1. Virtual/Reactive Do Not Make JSON Decoding Free

Jackson parsing, TLS crypto, compression, and business transforms all burn CPU. If each response is 256 KiB of dense JSON, switching execution models does not reduce `byte[]` parsing instructions. Separate:

1. **HTTP wait time**.
2. **Body buffering**.
3. **JSON decoding CPU**.
4. **Business transform CPU**.
5. **Downstream persistence**.

If CPU-bound, optimize JSON schemas/streaming/allocations, add sensible caching, or scale CPU before expecting concurrency models to solve it.

### 13.2. Estimating Memory When Buffering Bodies

If C requests concurrently hold an average decoded body of B bytes, minimum body buffer memory approximates:

\[
M_{\text{buffers}} \approx C \times B
\]

For example, **1,000 in-flight × 256 KiB ≈ 250 MiB** for just one copy per request—before Java objects, strings, intermediate decoder buffers, virtual thread stacks, Reactor operators, or GC overhead. With **multiple copies** (compressed bytes, decoded bytes, `byte[]`, `String`, DTO), peak memory climbs higher.

**This is a rough sizing calculation**, not measured heap size. Measure live object graphs, allocation rates, and peak RSS on the real runtime.

### 13.3. Never Use `collectList` on Unbounded Datasets

~~~java
// Can retain the entire dataset in memory:
return fetchPagesAsFlux()
        .collectList();
~~~

Reactive backpressure cannot rescue a pipeline intentionally buffering every item into a list. Similarly, blocking code accumulating pages into an `ArrayList` risks OOM. For large datasets, use **bounded batches, streaming aggregations, incremental writes**, and total record/byte caps.

### 13.4. Streaming Can Be a Distinct Architectural Advantage

If an API emits NDJSON or large record streams, a `Flux` pipeline can flow as:

~~~text
network chunks -> frame decoder -> records -> bounded transform
              -> bounded sink -> backpressure/cancellation
~~~

Blocking `InputStream` can also stream safely with proper resource management and bounded readers. Reactive's edge is its **built-in model for demand/cancellation/composition**, not exclusive ownership of streaming. When HTTP servers ignore application-layer flow control, you still need TCP/HTTP2 flow control, buffer caps, and timeout policies.

### 13.5. CPU-Bound Stages Must Have Appropriate Schedulers/Parallelism

In Reactor, running heavy computation inside `map` on the event loop stalls the event loop. Offload CPU work to **`Schedulers.parallel()`** with bounded concurrency or a dedicated CPU worker pipeline; never dump blocking I/O onto the parallel scheduler. With virtual threads, CPU-bound tasks compete for carriers/CPU cores; never treat virtual-thread count as CPU worker capacity.

An explicit **CPU budget** prevents p99 degradation from oversubscription. When pipelines mix network-heavy and CPU-heavy phases, bound capacity per phase and measure queue waits.

### 13.6. Byte Caps, Decompression, and GC

Across all three models:

- Cap HTTP response sizes and decoded object sizes.
- Control compression ratios and decompressed bytes.
- Never log raw response bodies on hot paths.
- Reuse mappers/codecs and minimize extra byte array copies.
- Watch GC pauses and allocation spikes as concurrency climbs.
- Clean up response bodies on downstream errors/cancellations.

If a speedup comes from **dropping validation, body limits, or TLS security**, it is an invalid comparison and unsafe to deploy.

## 14. Failures, Retries, and Cancellation Across the Three Models

### 14.1. Same HTTP 503, Not Necessarily the Same Exception Class

In synchronous JDK HttpClient, HTTP 503 returns normally as an `HttpResponse`; application code decides to throw an application exception. In WebClient, `retrieve()` applies default 4xx/5xx error mapping, while `exchangeToMono` gives direct control. **Never benchmark exception-throwing counts by subclass**; normalize all variants to one taxonomy:

~~~text
UPSTREAM_HTTP_ERROR(503)
UPSTREAM_RATE_LIMITED(429)
UPSTREAM_TIMEOUT
UPSTREAM_DECODE_ERROR
UPSTREAM_TRANSPORT_ERROR
UPSTREAM_CANCELLED
~~~

For every logical operation, count **successes, failures, and retried attempts** consistently—never let one variant swallow errors into empty success.

### 14.2. Retry Amplification Can Invert Results

If one variant defaults to 2 retries while the other two disable retries, 1,000 logical operations generate very different network request counts. At 10% 503s, retrying consumes more network capacity, raising attempt RPS without necessarily boosting **successful business RPS**.

In baseline benchmarks, **disable automatic application retries in all three**. In resilience scenarios, apply the **exact same retry policy** per method, status code, idempotency, and budget, measuring:

- Logical attempts vs actual HTTP attempts.
- Retry count per operation.
- Backoff/`Retry-After` waits and timeouts.
- Successful operations/s after retries.
- Upstream 429/503 rates and spillover onto other requests.

### 14.3. Multi-Layer Timeouts

| Timeout | When It Fires | What to Measure |
| --- | --- | --- |
| **Admission/bulkhead wait** | Waiting to enter execution. | Queue time, rejections. |
| **Pool acquire** | Waiting for HTTP connection/stream slot. | Pending acquire wait. |
| **Connect/TLS** | No channel established yet. | Connect failures/time. |
| **Response headers** | Server slow to send status. | Time-to-first-byte. |
| **Body read** | Stream stalls or body is huge. | Full-body time/cancellation. |
| **Overall logical operation** | Total steps exceed SLA. | End-to-end deadline. |

Never equate **JDK `HttpRequest.timeout=3s`** with **Reactive `Mono.timeout=3s`** assuming identical phase coverage; verify semantics per body handler/connector and test slow headers/bodies independently. Enforce an **application-managed overall deadline** covering pre-send queueing too.

### 14.4. Caller Cancellation

In blocking platform/virtual:

- Interruption/`Future.cancel` signals task cancellation.
- HTTP libraries and body handlers define their own cancellation semantics; cancelling never guarantees the server stopped executing the operation.
- With semaphores, release permits in `finally`.
- With virtual threads, never use `Thread.stop` or force-kill carriers.

In reactive:

- Publisher cancellation aborts in-flight HTTP operations and frees connector resources.
- No further requests are emitted on cancelled chains if sources/retry logic behave properly.
- Blocking workers offloaded to schedulers may require separate interrupt/cancellation handling.

**Tests must verify real outcomes**: cancel during slow server responses, assert tasks/publishers do not finish as success, verify zero leaked permits/pool slots, and confirm no retries fire post-cancel.

### 14.5. Side-Effecting POSTs Differ from GET Benchmarks

Read-only GET benchmarks do not prove payment POSTs are safe. A POST may execute upstream while its response drops; the client sees a timeout without knowing whether the side effect happened. Before retrying:

- Use an **idempotency key** supported by the provider and bound to the logical operation.
- Reconcile state via status queries.
- Never convert **UNKNOWN** blindly into FAILED and fire a fresh POST.
- Apply identical retry/backoff policies across all three implementations when measuring production cases.

### 14.6. Circuit Breakers, Bulkheads, and Rate Limiters Are Shared Architecture

Blocking, virtual threads, and reactive all need:

~~~text
Logical operation deadline
  -> admission / bulkhead
  -> rate limiter
  -> bounded retry / circuit breaker policy
  -> HTTP client
  -> response validation
  -> business result
~~~

Decorator ordering alters retry/limiting semantics, yet no implementation should **bypass rate limiters or breakers** for syntactic convenience. A local bulkhead rejection is not a remote HTTP 503; classify distinctly so upstream error rates aren't inflated.

## 15. Testing All Three Implementations with the Same Server and Data

Before measuring performance, **verify correctness**: do all three variants return identical business results on valid responses? On error statuses, empty bodies, and malformed JSON, do they emit the same **application-boundary error classification**? An implementation returning wrong data "faster" is worthless.

### 15.1. Using MockWebServer to Verify Result Parity

JUnit 5 + MockWebServer 4.x, Jackson, and WebClient example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

class InventoryExecutionParityTest {
    @Test
    void sameHttpWorkloadProducesSameResults() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            final int n = 8;
            final int concurrency = 4;
            final String payload =
                    "{\"sku\":\"SKU-001\",\"availableUnits\":42}";

            for (int i = 0; i < n * 3; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody(payload));
            }

            URI uri = server.url("/v1/inventory/SKU-001").uri();
            List<URI> urls = Collections.nCopies(n, uri);
            HttpClient transport = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            InventoryBlockingFetcher blocking =
                    new InventoryBlockingFetcher(
                            transport, new ObjectMapper());

            InventoryBatchSummary platform;
            try (var executor =
                    Executors.newFixedThreadPool(concurrency)) {
                platform = InventoryBlockingBatch.run(
                        urls, executor, blocking::fetch, concurrency);
            }

            InventoryBatchSummary virtual;
            try (var executor =
                    Executors.newVirtualThreadPerTaskExecutor()) {
                virtual = InventoryBlockingBatch.run(
                        urls, executor, blocking::fetch, concurrency);
            }

            ExchangeStrategies limits = ExchangeStrategies.builder()
                    .codecs(c -> c.defaultCodecs()
                            .maxInMemorySize(32 * 1024))
                    .build();
            WebClient client = WebClient.builder()
                    .clientConnector(
                            new JdkClientHttpConnector(transport))
                    .exchangeStrategies(limits)
                    .build();
            InventoryReactiveBatch reactive =
                    new InventoryReactiveBatch(
                            new InventoryReactiveFetcher(client));
            InventoryBatchSummary reactiveResult =
                    reactive.run(urls, concurrency)
                            .block(Duration.ofSeconds(15));

            assertEquals(new InventoryBatchSummary(n, 42L * n),
                    platform);
            assertEquals(platform, virtual);
            assertEquals(platform, reactiveResult);
            assertEquals(n * 3, server.getRequestCount());

            RecordedRequest first = server.takeRequest(
                    2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertEquals("GET", first.getMethod());
            assertEquals("/v1/inventory/SKU-001", first.getPath());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test verifies **results and HTTP request counts**, not which model is faster. Each run executes **8 GETs**, 24 responses are enqueued total, and phases execute sequentially to avoid queue contention. Identical payloads ensure completion ordering does not affect the sum.

**Limitations:** This is a loopback HTTP happy-path test. It proves neither production TLS, HTTP/2 pool bounds, p99, nor response-body deadlines; those require dedicated tests/benchmarks. In real projects, place classes/records into appropriate source files/packages with complete imports. Snippets in this lesson are not a compiled/executed build.

### 15.2. Why Identical Results Do Not Mean Identical Performance

The JDK blocking fetcher reads `byte[]` directly and calls Jackson; WebClient uses Spring codecs. Parity tests verify **business semantics** without erasing allocation/call-stack differences. To measure overhead separately, add JSON microbenchmarks and async transport controls, while **never altering response/validation semantics** across variants.

### 15.3. Testing 503 Failures Across Variants

An HTTP response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"code":"WAREHOUSE_BUSY"}
~~~

Must cause all three methods to **avoid returning a successful `InventoryDto`**. In the illustrative code:

- Blocking fetcher throws `IllegalStateException` carrying the actual status; via `CompletionService`, `Future.get()` throws `ExecutionException` wrapping that cause.
- Virtual-thread variant uses the **exact same fetcher**, behaving identically via `Future`.
- WebClient `exchangeToMono` returns `Mono.error` for non-200 statuses; Reactor error signals may be wrapped at terminal boundaries.

**Never assert identical framework exception subclasses across all three.** Application adapters should map these to a uniform **`UPSTREAM_UNAVAILABLE(503)`** and test taxonomy at the application layer. Preserve status 503 and diagnostic decode details if error bodies are malformed.

### 15.4. Testing Empty 200 Bodies or Invalid JSON

~~~text
200 Content-Type application/json, body zero bytes
  -> UPSTREAM_RESPONSE_INVALID, not success.

200 Content-Type application/json, body '{"sku":'
  -> JSON decode error with actual status 200.

200 Content-Type text/html, body '<html>Login</html>'
  -> Unexpected media type; no InventoryDto.
~~~

JDK `readNBytes` + Jackson and WebClient codecs emit different library exceptions. Only when **mapped to the same taxonomy** are parity results valid. Never let one variant default to empty objects—that "speedup" simply skips required error handling.

### 15.5. HTTP Test Server for Fault Injection

MockWebServer or WireMock can simulate:

- Delayed response headers/bodies.
- Connection resets/disconnects before headers or mid-body.
- 429 `Retry-After`, 503 empty/malformed JSON.
- Redirects to URIs outside the allowlist.
- Responses exceeding `maxInMemorySize`/byte limits.
- HTTP/2 stream resets in supported environments.

Never assume a `setBodyDelay` fixture proves hard deadlines for JDK `BodyHandlers.ofInputStream` if the test only times `send` returning headers; measure through **body consumption**. For socket resets, exception classes vary by transport, so assert taxonomy and cleanup rather than exact error strings.

### 15.6. Leak-Free Behavior Under Consecutive Errors

A test pattern:

~~~text
First 50 calls:   HTTP 503, body present or empty
Next 50 calls:    HTTP 200, malformed JSON
Final 10 calls:   HTTP 200, valid JSON

Assertions:
  failures correctly classified
  final calls complete within deadline
  in-flight counters return to zero
  permits released even on exception/cancel
  no unbounded HTTP pool pending-acquire growth
~~~

If the connection pool starves on the final batch, that indicates a shared body/resource lifecycle bug rather than proving blocking, virtual threads, or reactive "don't scale."

### 15.7. Testing Concurrency Limits

A fake server can use a latch to **hold responses** until released by the test. Track active requests on the server; with `maxInFlight=C`, application-initiated in-flight requests must never exceed C. Set finite test timeouts and clean up in `finally` to prevent deadlocks. With virtual threads, never test by counting carrier threads instead of logical HTTP requests.

### 15.8. Testing Cancellation Before and After Headers

Write two distinct tests:

1. **Cancel before HTTP response headers:** no success value emitted, task/publisher cancelled, and no auto-retry triggered.
2. **Cancel while reading body:** stream/connection resources released per connector semantics; never decode partial bodies into `InventoryDto`.

Never assume cancellation means the provider did not receive the request. Test idempotency/reconciliation separately for side-effecting operations.

## 16. Benchmarking a Real Service: Ingress and Outbound Are Separate Choices

### 16.1. A Servlet Service Can Use Virtual Threads

In Servlet/Spring MVC applications, incoming requests enter the server, execute blocking logic, and call JDK HttpClient/RestClient. Enabling virtual threads for **incoming request execution** can reduce platform workers held during I/O waits where server/framework/JDK support it. Yet outbound HTTP pool limits, databases, and upstream quotas remain unchanged.

Dropping a virtual-thread-per-task executor into a batch harness does **not** automatically switch the entire servlet container to virtual threads. Verify server/Spring Boot config and measure at ingress, not just outbound code.

### 16.2. WebFlux Server and WebClient

WebFlux processes requests/responses reactively. When handlers return `Mono/Flux` across a fully non-blocking pipeline, event loops handle many connections. However, calling blocking `HttpClient.send()` or JDBC inside `map` without isolation stalls the event loop and destroys reactive benefits.

Compare **two distinct layers**:

~~~text
Ingress server execution: Servlet platform / Servlet virtual / WebFlux
Outbound HTTP client:     JDK sync / RestClient / WebClient async
Downstream persistence:   JDBC / reactive driver / queue
~~~

A report claiming "WebFlux is faster than Spring MVC" reflects the entire ingress+outbound+DB stack, not outbound WebClient alone. Define the measurement target clearly first.

### 16.3. Fan-Out to Two Upstreams Is a Different Scenario

Suppose a request requires both Inventory and Pricing:

~~~mermaid
flowchart TD
    A["GET /checkout-quote"] --> B["Application"]
    B --> C["Inventory GET"]
    B --> D["Pricing GET"]
    C --> E["Combine quote"]
    D --> E
    E --> F["Response to caller"]
~~~

When both GETs are independent, implementations can **run in parallel**:

- Platform blocking: two tasks in a bounded executor or async I/O.
- Virtual threads: two virtual-thread tasks with bounded admission.
- Reactive: `Mono.zip` over two `Mono`s with matching concurrency/error policies.

**Never** compare parallel virtual/reactive against platform blocking calling Inventory then Pricing sequentially and blame the latency gap on the thread model. Match fan-out width and critical path.

### 16.4. `Mono.zip` Does Not Automatically Handle Quotas or Partial Failures

~~~java
Mono<InventoryDto> inventory = inventoryFetcher.fetch(inventoryUri);
Mono<PriceDto> price = priceFetcher.fetch(priceUri);

return Mono.zip(inventory, price)
        .map(tuple -> quoteFrom(
                tuple.getT1(), tuple.getT2()));
~~~

**`PriceDto`, `priceFetcher`, and `quoteFrom`** are hypothetical application components. Subscribing `Mono.zip` to two sources can run HTTP requests concurrently, yet still requires per-upstream limits. When one source errors or emits empty, handle zip semantics per business contract; never treat partial data as a valid quote when pricing is missing.

### 16.5. Fan-Out, Deadlines, and Tail Latency

If two parallel calls each average 100 ms, logical operation latency tracks the **maximum of both calls** plus processing/queue overhead rather than their sum. However, tail latency worsens compared to a single call because **either** dependency lagging slows the whole quote. Measure p99 for both the **logical request** and each dependency rather than inferring from individual p50s.

### 16.6. Synchronous Endpoints Pulling Entire Datasets Are an Anti-Pattern

If a UI SLA is 500 ms yet an endpoint makes 200 sequential GET pages, network RTTs defeat deadlines regardless of virtual threads or reactive. Consider server-side aggregation, caches/materialized views, background sync, or export jobs instead of throwing threads at sequential dependency chains. No concurrency model erases serial dependency chains.

## 17. Reproducible End-to-End Benchmark Workflow

### 17.1. Standardize One App Endpoint Across All Three Deployments

Create three deployments/configs of the same app exposing one route:

~~~text
GET /bench/inventory/SKU-001

Deployment A: blocking platform-thread execution
Deployment B: blocking virtual-thread execution
Deployment C: WebClient reactive execution
~~~

All return the **same application response**, headers, status mapping, and JSON schema. Never use three URLs with differing business logic. Ensure:

- Code versions share identical DTOs/validation and outbound API contracts.
- Deployments have identical CPU/memory limits and replica counts.
- Caching isn't enabled on one branch and disabled on others.
- Retries, timeouts, authentication, pools, and rate limits are documented.
- If ingress server models differ, label conclusions as **end-to-end stack**, not outbound client alone.

### 17.2. Example k6 `constant-arrival-rate` Script

For service-level measurements with k6, a simple arrival-rate script:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    inventory: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 200,
      maxVUs: 1000,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
  },
};

export default function () {
  const base = __ENV.BASE_URL;
  if (!base) {
    throw new Error('BASE_URL is required');
  }
  const response = http.get(
    base + '/bench/inventory/SKU-001',
    { timeout: '5s' }
  );
  check(response, {
    'inventory HTTP 200': (r) => r.status === 200,
  });
}
~~~

This is an **illustrative reference script**, not executed results. Tune rate, VUs, and thresholds to real SLAs and resources. **`http_req_duration`** is the generator's HTTP metric; pre-send queue waits inside the application count toward endpoint response time. If arrivals hit **`dropped_iterations`** due to insufficient k6 VUs, actual offered load fell below plan. Record actual RPS, dropped iterations, and generator CPU.

Never run k6 inside the application host under test. Thresholds here are illustrative; when 429/503s are intentional in stress tests, separate failure scenarios from happy-path SLA checks.

### 17.3. Step Load Rather Than Measuring One Number

Example:

~~~text
Step A: 50 offered requests/second
Step B: 100 offered requests/second
Step C: 200 offered requests/second
Step D: 400 offered requests/second
Step E: 800 offered requests/second
~~~

This is a **proposed test schedule**. At each step, run warm-up/steady-state, measure p95/p99/failure ratios, and confirm upstream is not unintendedly saturated. If offered load targets 800 while the generator achieves only 500, report **actual arrivals**—never put 800 in the results table.

### 17.4. Generating Distributed Server Response Times

A controlled upstream can emit:

~~~text
90% requests: server delay 50 ms
 9% requests: server delay 200 ms
 1% requests: server delay 1500 ms
~~~

This hypothetical distribution exposes executor/pool queue tails. Use a fixed random seed or deterministic sequence so all variants face **equal difficulty**, preventing one run from drawing luckier latencies. In open-loop, ensure the controlled upstream has ample capacity or is intentionally bounded and documented.

### 17.5. Result Report Template

| Mandatory Field | Platform | Virtual | Reactive |
| --- | --- | --- | --- |
| JDK build / framework | Fill after run | Fill after run | Fill after run |
| Transport / HTTP version | JDK HTTP / confirm | JDK HTTP / confirm | JDK connector or Netty / confirm |
| CPU / heap / replicas | Fill after run | Fill after run | Fill after run |
| Offered RPS / achieved RPS | Fill after run | Fill after run | Fill after run |
| Successful RPS | Fill after run | Fill after run | Fill after run |
| Error/timeout ratio | Fill after run | Fill after run | Fill after run |
| End-to-end p50/p95/p99 | Fill after run | Fill after run | Fill after run |
| Admission + pool wait p95 | Fill after run | Fill after run | Fill after run |
| CPU used and CPU quota | Fill after run | Fill after run | Fill after run |
| Heap / RSS / allocated bytes per op | Fill after run | Fill after run | Fill after run |
| GC pauses | Fill after run | Fill after run | Fill after run |
| Active platform/virtual/event-loop threads | Fill after run | Fill after run | Fill after run |
| Connection pool / HTTP2 active streams | Fill after run | Fill after run | Fill after run |
| Retries / cancellations / 429s | Fill after run | Fill after run | Fill after run |

**"Fill after run" cells are a template, not empirical data.** Never populate them with fabricated numbers. A comparison table missing offered load, CPU quotas, or HTTP connectors misleads readers even with accurate RPS figures.

### 17.6. Quantifying Uncertainty and Checking Consistency

- Record sample counts, durations, and independent run counts.
- Report **median across runs** plus spread or confidence intervals where statistically grounded.
- Never cherry-pick the best p99 run as the main result.
- Inspect time series: is the system in steady state or are queues/heap climbing continuously?
- If variance between runs is large, check for shared infrastructure/noisy neighbors.
- Archive JDK, Spring, Reactor, JVM flags, OS, kernel, CPU limits, and server build versions.

A service maintaining great throughput for 30 seconds while queues/heap climb steadily over 10 minutes is **unstable**, not passing a stress test.

### 17.7. Benchmarks Must Have Stop Conditions

Example:

~~~text
Stop increasing load if any:
  5xx/timeout ratio > configured error budget
  p99 > SLA threshold for sustained interval
  CPU or memory exceeds guardrail
  HTTP queue increases without recovery
  upstream protection/rate quota triggers excessive 429
  open-loop generator drops too many scheduled arrivals
~~~

Concrete thresholds must come from real SLOs and infrastructure; no universal threshold fits every project. The goal is finding **sustainable capacity**, not maximizing RPS while corrupting or dropping data.

### 17.8. Reading Flamegraphs and Metrics by Layer

If a flamegraph shows Jackson parsing taking 55% CPU, swapping thread models barely helps peak throughput. If platform workers sit parked in HTTP reads with low CPU, virtual threads or reactive can boost concurrency efficiency. If all three suffer 500 ms pool pending-acquire waits, fix connection/admission constraints first. If server-side DB queues dominate, investigate upstream before tuning the client.

## 18. Architectural Decisions in Real Contexts

### 18.1. Selection Guidance Table

| Context | Priority Evaluation Path | Reason |
| --- | --- | --- |
| Existing Java app with blocking RestClient/JDBC, moderate concurrency | **Keep platform threads** if SLOs are met | Low complexity; often sufficient. |
| Blocking service with many I/O-waiting outbound calls, keeping sequential code | **Virtual threads on suitable JDK** | Cuts platform-thread occupancy with minimal migration. |
| Reactive WebFlux app with reactive DB and streaming | **WebClient + reactive pipeline** | End-to-end non-blocking, backpressure/cancellation. |
| Large/streaming API responses | **Benchmark streaming and memory bounds across all three** | Never choose on thread model alone. |
| CPU-bound transforms/serialization bottleneck | **Fix CPU/algorithms/allocations first** | No thread model creates extra CPU cores. |
| Low provider quota/capacity | **Rate limiters/bulkheads and caching first** | Threads/subscriptions do not raise provider quotas. |
| Frequent 429/503s from retry storms | **Fix retry/admission policies first** | Higher concurrency worsens incidents. |
| Many blocking libraries lacking reactive drivers | **Virtual threads or isolated blocking workers** | Avoid blocking event loops with legacy I/O. |
| Team experienced in Reactor needing complex composition | **Reactive excels at dataflow composition** | Leverage Mono/Flux rather than forcing blocking semantics. |
| Older JDK/runtime lacking stable virtual threads | **Platform/reactive per compatibility** | Do not pick virtual threads on unsupported runtimes. |

There is no "reactive is always best" or "virtual threads are always best" row. Benchmark under **identical SLAs, identical downstream semantics, and identical failure policies**.

### 18.2. Pragmatic Decision Tree

~~~mermaid
flowchart TD
    A["Need higher HTTP client throughput or lower p99?"] --> B{"True bottleneck?"}
    B -->|"CPU / JSON / DB"| C["Optimize CPU, schema, DB, allocations"]
    B -->|"Upstream quota / network"| D["Rate limits, caching, batching, upstream capacity"]
    B -->|"Threads/queues waiting on I/O"| E{"End-to-end reactive app?"}
    E -->|Yes| F["Benchmark non-blocking WebClient with bounded concurrency"]
    E -->|No| G{"Java 21+ and compatible libraries?"}
    G -->|Yes| H["Benchmark virtual-thread-per-task with admission limit"]
    G -->|No| I["Tune fixed platform pool and resource budgets"]
    C --> J["Re-benchmark: RPS, p99, CPU, errors"]
    D --> J
    F --> J
    H --> J
    I --> J
~~~

This is an **experimentation flow**, not a slogan-based decision. After every change, re-benchmark functional correctness, load behavior, and production fault scenarios.

### 18.3. Never Migrate Just to Reduce Thread Count

Dropping 1,000 platform threads down to 30 carrier/event-loop threads looks tidy, yet if successful RPS stays flat, p99 doesn't drop, and heap/operational costs rise, business value may not justify migration. Evaluate **latency, capacity, resource cost, reliability, and engineering complexity** together.

### 18.4. Prerequisites for Safe Migration

1. Baseline metrics and reproducible benchmarks.
2. Contract/parity tests covering success, HTTP errors, empty bodies, and invalid JSON.
3. Caps on in-flight requests, connection pools, quotas, retries, and bodies.
4. Cancellation/timeout/cleanup tests.
5. Monitoring for pools, event loops, or virtual threads/pinning.
6. Canary rollout/rollback plans and production SLO guardrails.
7. Runbooks for upstream 429/503s or latency spikes.

Never rewrite an entire service to reactive for one I/O-heavy endpoint when remaining dependencies are blocking without weighing isolation cost. Conversely, never adopt virtual threads to evade **unbounded queue** design without admission control.

## 19. Anti-Patterns When Comparing Blocking, Virtual Threads, and Reactive

| Anti-Pattern | Wrong Conclusion / Risk | Fix |
| --- | --- | --- |
| **Measuring peak RPS only.** | Hides p99, 429/503s, and memory leaks. | Report successful RPS, p99, error ratio, and resources. |
| **Comparing 100 platform workers vs 10,000 virtual requests.** | Changes concurrency simultaneously. | Match `maxInFlight` first, then sweep C separately. |
| **Platform calls two APIs sequentially; reactive calls in parallel.** | Measures fan-out, not thread model. | Match call counts and concurrency semantics. |
| **Blocking uses JDK HTTP/1.1; reactive uses Netty HTTP/2.** | HTTP stack/protocol acts as a huge confounder. | Benchmark JDK connector control and separate Netty axis. |
| **Blocking creates a new HttpClient per request.** | Connection churn/TLS dominates results. | Reuse shared configured client. |
| **One variant enables retries, another disables them.** | Request amplification skews RPS. | Identical retry policy and count HTTP attempts. |
| **One variant skips JSON validation.** | Faster only by skipping required work. | Identical DTO/schema/semantic checks. |
| **One variant caches results.** | Bypasses downstream work, faking speed. | Uniform cache policy or dedicated scenario. |
| **Running one benchmark on localhost.** | Results depend on OS/scheduling/noisy neighbors. | Repeats, isolated env, report limitations. |
| **Running k6 on a CPU-exhausted shared box.** | Measures load-generator bottleneck. | Separate generator host/quota, monitor dropped iterations. |
| **Treating closed-loop latency as open-loop SLO.** | Coordinated omission masks stalls. | Offered-rate tests and scheduled-arrival timing. |
| **Starting timer at HTTP send, skipping queue wait.** | Undercounts end-to-end latency. | Measure from logical arrival with phase breakdown. |
| **Adding threads without measuring HTTP pool.** | Pool acquire queue remains the bottleneck. | Pool metrics and upstream saturation. |
| **`maxConnections=50` means max 50 HTTP/2 requests.** | Ignores multiplexed streams. | Measure active streams and server limits. |
| **Spawning millions of unbounded virtual threads.** | Heap/in-flight/quota overload. | Bounded admission prior to submission. |
| **Semaphore permits replacing admission queue limits.** | Unlimited tasks still instantiate and wait on permits. | Bounded producer/submission + finite permit wait. |
| **Treating virtual threads as free.** | Heap/GC/`ThreadLocal` overhead climbs. | Measure live tasks, carrier occupancy, and memory. |
| **Assuming virtual threads speed up CPU code.** | CPU cores remain finite. | Profile CPU, optimize transforms/allocations. |
| **Ignoring virtual-thread pinning / JDK build.** | Pinned carriers throttle scaling. | JFR + runtime-version-aware diagnosis. |
| **Rewriting every `synchronized` from generic advice.** | Adds complexity without fixing the bottleneck. | Check JDK 21 vs 24 and profile first. |
| **Calling `block()` inside WebClient event loops.** | Event-loop starvation and rising p99. | Return `Mono/Flux` or isolate blocking. |
| **Calling blocking JDBC inside reactive `map`.** | Event-loop threads block. | Reactive driver or bounded offloading. |
| **`flatMap` without concurrency bounds.** | HTTP calls flood quotas/pools. | `flatMap(..., C)` and bulkhead/rate limiter. |
| **`collectList` on unbounded datasets.** | OOM despite reactive HTTP path. | Streaming/bounded aggregation. |
| **`BodyHandlers.ofString` on arbitrary large payloads.** | Heap pressure/GC spikes. | Bounded body streams/codec limits. |
| **Skipping body close/release on 503.** | Pool connection leaks, rising tails. | try-with-resources / `releaseBody`. |
| **Concluding low CPU means plenty of capacity.** | Threads/pools/queues/upstream may be blocked. | Latency breakdown, queues, concurrency, quotas. |
| **Treating lower platform thread count as success.** | Throughput/latency/cost may not improve. | SLO + resource cost per successful op. |
| **Using one timeout for all phases.** | Body/pool/admission can still hang. | End-to-end deadline + per-stage timeouts. |
| **Adding virtual threads when upstream returns 429.** | Worsens provider overload. | Rate limiter, retry budget, quota coordinator. |
| **Stopping batch on first error yet counting all N as success.** | Corrupts throughput/latency samples. | Track attempted/completed/failed/cancelled. |
| **Ignoring dropped offered arrivals.** | Target RPS exceeds actual workload. | Record dropped iterations/rejections. |
| **Running two variants concurrently on one HTTP pool.** | Resource contention corrupts metrics. | Isolation, sequential independent runs. |
| **Comparing across unrecorded JDK versions.** | Scheduler/GC/pinning/HTTP differ. | Pin versions and test version matrix separately. |
| **Lumping ingress server and outbound client into one claim.** | Cannot localize bottleneck. | Separate client-isolation from end-to-end stack. |
| **Using GET benchmarks to justify safe POST retries.** | Duplicate side effects. | Dedicated idempotency/reconciliation tests. |
| **Using virtual time to simulate TCP sockets.** | Unrealistic timing behavior. | Virtual time for schedulers; real socket faults separately. |

### 19.1. Red Flags of an Unfounded Benchmark Conclusion

Beware reports claiming "model X is 5x faster" without stating:

- JDK/Spring/HTTP connector and HTTP version.
- Offered vs successful requests per second.
- Concurrency/admission/pool limits.
- Latency percentiles and error/timeout rates.
- CPU/heap/GC/thread metrics.
- Load generator model (open-loop/closed-loop).
- Warm-up, duration, repetitions, and variance.
- Response size, JSON validation, TLS, auth, and retry policies.

Without these, you can only state **one specific configuration in one specific run produced those numbers**, never generalize.

### 19.2. Analyzing When Throughput Rises Yet p99 Worsens

1. Did raising `maxInFlight` lengthen the pool-acquire queue?
2. Did upstream hit its quota or DB/thread capacity?
3. Did CPU/GC hit saturation thresholds?
4. Do virtual threads suffer carrier pinning/lock contention?
5. Does the reactive event loop suffer blocking work or codec CPU spikes?
6. Is retry traffic rising and stealing capacity from healthy requests?
7. Are response bodies leaking on errors/timeouts/cancellations?
8. Does the benchmark include pre-send wait time?

**Simply pushing C higher** rarely fixes anything once the system nears saturation.

### 19.3. Analyzing When Reactive Runs Slower Than Blocking

Do not jump to concluding reactive is always slower. Check:

- Is the workload tiny at low concurrency, measuring mostly operator/codec overhead?
- Did blocking use warm JDK HttpClient while reactive used a different connector/protocol?
- Is there `block()` on the event loop or blocking calls inside `map`?
- Are reactive `maxInMemorySize`/body limits lower, causing failures?
- Does Reactor Netty's `ConnectionProvider` have a smaller queue/`pendingAcquire`?
- Do subscriber context/metrics/logging add extra work?
- Were authentication/TLS/JSON validation identical?

Conversely, if blocking is slower, inspect executor sizes/queues before blaming platform threads alone.

### 19.4. Analyzing When Virtual-Thread Memory Climbs

Virtual threads avoid per-thread OS stacks, yet task objects, continuations, captured closures, request/response DTOs, `ThreadLocal` values, and HTTP bodies still occupy the heap. Check:

- Are unlimited tasks submitted ahead of a semaphore?
- Are references to `Future`/completed results retained in a `List`?
- Does `ThreadLocal`/context hold large objects per request?
- Are body buffers/JSON objects/HTTP responses freed promptly?
- Are retry queues/timeout tasks/cancellations piling up?

The fix is usually **bounded admission, processing, and memory lifecycles**, not throttling virtual threads with a fake virtual-thread pool.

## 20. Implementation Checklist, Exercises, and Self-Check Questions

### 20.1. Experiment Organization Checklist

1. **Pick a concrete GET operation** with identical URI/path/headers and response schema.
2. **Keep method/idempotency identical**; never mix GET and POST in baselines.
3. **Keep success payload/body sizes identical** across variants.
4. **Verify status/`Content-Type`/body/DTO validation** in all three.
5. **Allow no exclusive caching or retries** in one implementation only.
6. **Use a singleton JDK HttpClient** for platform vs virtual-thread comparisons.
7. **Bound outstanding tasks** with a sliding window or admission semaphore + bounded producer.
8. **Use virtual-thread-per-task on Java 21+**; never simulate virtual threads via platform pools.
9. **Bound reactive `flatMap` concurrency**; never convert the entire input into unlimited HTTP calls.
10. **Include a WebClient + `JdkClientHttpConnector` control** to minimize transport confounders.
11. **Run a separate Reactor Netty branch** recording pool config, codec limits, and protocol.
12. **Verify negotiated HTTP/1.1 or HTTP/2** in every measurement.
13. **Fix CPU quotas, heap, JVM flags, GC, and replica counts**.
14. **Warm up JIT/pools before steady-state measurement**.
15. **Separate cold-start and long-lived client measurements**.
16. **Run both concurrency sweeps and offered-arrival-rate sweeps**.
17. **Avoid coordinated omission**; record scheduled vs actual arrivals.
18. **Measure end-to-end latency from logical arrival**, not solely HTTP send.
19. **Report successful RPS, error ratio, p95/p99, timeouts, and cancellations**.
20. **Measure executor/bulkhead/pool queue waits**, not thread count alone.
21. **Measure CPU, RSS/heap, allocation rate, and GC**.
22. **Monitor platform workers, virtual threads/carrier pinning, and reactive event loops**.
23. **Monitor upstream quotas, 429s, 503s, and retry attempts**.
24. **Keep body size/JSON decode limits and TLS/auth security** equal.
25. **Test cancellation, slow headers/bodies, malformed JSON, and connection resets**.
26. **Ensure response stream/connection/`DataBuffer` cleanup** on all failure paths.
27. **Test POST/idempotency separately**; never extrapolate from GET benchmarks.
28. **Run multiple independent runs** and report uncertainty and environment.
29. **Document results as observations, not guarantees** for other workloads.
30. **Pick the model by SLA, resource cost, and operations**, not tech labels.

### 20.2. Pre-Production Checklist

1. Know **maximum accepted in-flight logical operations** per instance.
2. Know upstream **per-tenant/API-key quotas** and replica multipliers.
3. Have **bounded queues**, rejection/load-shedding policies, and overload responses.
4. Have **pool acquire, connect, response/body, and overall deadlines**.
5. Have **rate limiters, retry budgets, circuit breakers/bulkheads** per operation.
6. Have **idempotency/reconciliation** for side-effecting requests.
7. Have **cancellation and cleanup** verified against network faults.
8. Have SLO dashboards for **successful RPS, p99, error ratio, queue wait, and memory**.
9. Have alerts for **429/503s, pool saturation, pinned carriers/event-loop blocking** per runtime.
10. Have canary rollout, rollback, and runbooks for performance regressions.

### 20.3. Exercise A — Two Blocking Executors, One Fetcher

Run `InventoryBlockingBatch` with the same 100-URI list and `maxInFlight` 10, 50, 100. For each:

- Platform executor `newFixedThreadPool(C)`.
- Virtual executor `newVirtualThreadPerTaskExecutor()`.
- Identical `InventoryBlockingFetcher`/JDK `HttpClient` and JSON schema.
- Compare summary results, attempted calls, and failure rates.

Do not declare conclusions from a single un-warmed run; repeat benchmarks after warm-up and record CPU/heap.

### 20.4. Exercise B — Reactive and HTTP Connectors

Using the same 100-URI list and concurrency cap, run:

1. WebClient + `JdkClientHttpConnector`.
2. WebClient + Reactor Netty connector.

Verify response parity. Measure pool acquires, negotiated HTTP versions, allocations, and p99. Try inserting a blocking JDBC call inside a reactive `map` to observe event-loop latency impact (**sandbox test only**, never in production).

### 20.5. Exercise C — Open-Loop Overload

Controlled upstream has finite service capacity; the generator ramps offered rate past the saturation point. Record:

~~~text
offered arrivals/s
completed success/s
429/503/timeouts/s
admission and pool queue wait
p95/p99 end-to-end
CPU/heap/GC
~~~

Then add a bounded bulkhead/queue and compare early rejection rates against tail latency. The goal is identifying **sustainable throughput**, not peak attempted RPS.

### 20.6. Exercise D — Retry Storm

Controlled upstream returns 503 on 20% of requests. Compare:

- No retries.
- Up to two retries with backoff/jitter and overall deadline.
- Retries paired with a quota/rate limiter ahead of each attempt.

Measure **logical successful RPS**, **HTTP attempts/s**, p99, and upstream error rate. Observe how retries can degrade the system when upstream is overloaded.

### 20.7. Exercise E — Pinning and Event-Loop Blocking

On Java 21, build a virtual-thread workload containing controlled `synchronized` blocking in a test sandbox; measure carrier pinning with JFR. Repeat on a JDK with JEP 491 and compare across versions. On WebClient, place a blocking transform inside an event-loop test to observe p99 climbing; then isolate the blocking work onto a bounded scheduler/worker pool. Never use an intentionally misconfigured test to declare a technology generally inferior.

### 20.8. Self-Check Questions

1. Do blocking, virtual threads, and reactive sit on the same classification axis?
2. Why can virtual threads reduce platform worker occupancy without reducing upstream network latency?
3. How does Little's Law help estimate in-flight operation counts?
4. At 500 requests/s with W=0.2 seconds, roughly how many concurrent operations are needed?
5. Why do C=100 and W=0.5 seconds cap throughput near 200 req/s even when using reactive?
6. How does concurrency differ from CPU parallelism?
7. When does p99 matter more than the mean?
8. Why does `newFixedThreadPool` pose an unbounded-queue risk by default?
9. Why does virtual-thread-per-task still require bounded submission?
10. Does a Semaphore with one million virtual threads waiting on it truly bound memory?
11. How do carrier threads differ from virtual threads?
12. How do Java 21 and JDK 24 differ regarding `synchronized` pinning?
13. Why should you not create a new `HttpClient` per GET?
14. How does HTTP/2 multiplexing alter the meaning of `maxConnections`?
15. How does `JdkClientHttpConnector` improve reactive-vs-blocking comparisons?
16. Beyond execution model, which variables differ when using WebClient+Netty vs JDK blocking?
17. Does Reactor `flatMap` concurrency limit external upstream arrival rates automatically?
18. Why can calling `block()` or blocking JDBC on the Netty event loop wreck p99?
19. Why does reactive backpressure not force external HTTP callers to send fewer requests?
20. How do closed-loop and open-loop generate offered load differently?
21. How can coordinated omission distort latency percentiles?
22. Why must queue wait be measured from logical arrival rather than solely at HTTP send?
23. Is JMH better suited for JSON parsers or full end-to-end HTTP load?
24. Should an HTTP 503 carrying valid error JSON be counted as a successful business request?
25. Why can retries raise HTTP attempt RPS while lowering successful RPS?
26. Why must response body limits and TLS validation stay enabled across all variants?
27. How do you test for pool/resource leaks after errors and cancellations?
28. For CPU-bound JSON transforms, does adding virtual threads add CPU cores?
29. If offered RPS exceeds achieved RPS, which generator metrics must you inspect?
30. In a migration report, why record JDK version, HTTP version, and error budgets?

**Conclusion:** For the same provider GET, blocking platform-thread, blocking virtual-thread, and reactive WebClient all remain subject to **network latency, HTTP pool/stream capacity, upstream quotas, and CPU/heap budgets**. Platform threads are simple and work well at moderate concurrency; virtual threads preserve sequential blocking code while cutting platform-worker hold time during I/O; reactive suits non-blocking/streaming pipelines and explicit backpressure composition. None automatically solves **unbounded queues, retry storms, CPU bottlenecks, body buffering, or provider failures**. The proper selection method tests **identical contracts and data**, controls HTTP connector confounders, measures appropriate open-loop/closed-loop load, p99, successful throughput, CPU/heap/pools/queues, and enforces **admission control** to achieve sustainable capacity. Benchmark results hold value only alongside their context and production-like verification.

### References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — finalized virtual threads in Java 21 and the thread-per-task model.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor/pinning changes in JDK 24.
- [Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — Java virtual thread usage and troubleshooting.
- [Java 21 — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html) — `newFixedThreadPool` and `newVirtualThreadPerTaskExecutor`.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP transport, versions, redirects, and connection reuse.
- [Java 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request construction and timeout behavior.
- [Java 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — synchronous/asynchronous body handling.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client, `exchangeToMono`, codecs, and connectors.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection provider, TLS, timeouts, and HTTP/2.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — Reactor operators, backpressure, cancellation, and schedulers.
- [Reactive Streams Specification](https://www.reactive-streams.org/) — nonblocking demand and asynchronous stream semantics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, statuses, Retry-After, and resource semantics.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — multiplexing, stream limits, and flow control.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — Java microbenchmark harness for CPU/JVM-level experiments.
- [Grafana k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/) — open-loop arrival-rate load generation.
- [HdrHistogram](https://github.com/HdrHistogram/HdrHistogram) — histogram recording/latency percentiles and coordinated omission concepts.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/java-flight-recorder-api.html) — JFR profiling, events, and recording APIs.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — mock HTTP server for parity/fault injection tests.
