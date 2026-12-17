# Sequential Calls, Parallel Calls, and Fan-out Limits

When an HTTP client must call multiple services or multiple resources of the same service, the question is not only **which APIs to call**, but also **in what order to call them, how many calls to allow concurrently, and where to stop as load increases**. Sequential calls are easy to reason about but can be too slow; running everything in parallel reduces latency under favorable conditions, yet can saturate the connection pool, thread pool, upstream service, and the application itself. **Fan-out limiting** is the practice of setting a concurrency budget per operation chain, per dependency, and across the entire system.

This lesson belongs to the **Concurrency and Load** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients from URIs, headers, methods, responses, and authentication to timeouts, retries, connection management, observability, and testing abnormal network conditions. We will examine JDK `HttpClient`, `CompletableFuture`, Spring `RestClient` and `WebClient`, Reactor, pools/bulkheads, batching, overall deadlines, and testing techniques to verify that limits genuinely protect the system.

> **Core principle:** Parallelize only **independent** tasks; limit **the number of in-flight requests** according to a measured budget; do not confuse thread count, connection count, and logical operation count; every retry also consumes concurrency.

Examples target Java 17+, Spring Framework 6.1+/WebFlux, and Reactor where applicable. All `*.example` addresses are hypothetical. Concurrency/timeout numbers in this lesson are illustrative and **must be re-measured against real workloads**.

## 1. The problem: aggregating an order preview page

An Orders API needs to return:

- Inventory availability of 12 SKUs from the Inventory API.
- Pricing of each SKU from the Pricing API.
- Shipping information from the Shipping API, which depends on weight/address after the item list is known.
- Customer information from the Customer API, independent of inventory and pricing.

Example request:

~~~http
GET /api/orders/order-682/preview HTTP/1.1
Host: orders.example
Authorization: Bearer <access-token>
Accept: application/json
~~~

If each SKU triggers `GET /api/stocks/{sku}` and `GET /api/prices/{sku}`, a single preview can trigger **24 upstream HTTP requests** from just those two data sources. If 200 users arrive concurrently:

\[
200\ \text{preview requests} \times 24\ \text{upstream calls} = 4.800\ \text{HTTP calls}
\]

This is the **nominal attempt count**, excluding retries, calls to Customer and Shipping, cache hits, or request staggering over time. Putting 4,800 upstream calls onto the network at the same time is a very different decision from dividing them into bounded waves.

### 1.1. Two dimensions of parallelization

| Dimension | Example | Risk |
| --- | --- | --- |
| **Within a single request** (*per-request fan-out*) | One preview opens 24 HTTP calls | A single user generates high load |
| **Across multiple requests** (*cross-request concurrency*) | 200 previews start simultaneously | Total load multiplies even when each preview has a cap |

A `flatMap(..., 8)` limit **within one preview** does not guarantee that all 200 previews combined only make 8 calls to Inventory; the theoretical upper bound could be **200 × 8 = 1,600** inner calls if all run simultaneously. An additional **dependency-wide** limit is required.

## 2. Sequential calls: starting the next call only after the previous finishes

Suppose five independent calls A–E have the following ideal durations:

| Call | Duration |
| --- | ---: |
| A | 100 ms |
| B | 300 ms |
| C | 900 ms |
| D | 150 ms |
| E | 200 ms |

When called sequentially, assuming negligible overhead:

\[
T_{\text{sequential}} = 100 + 300 + 900 + 150 + 200 = 1.650\ \text{ms}
\]

~~~text
Time (ms)       0     100        400                           1300   1450   1650
                |-- A --|--- B ---|------------- C -------------|-- D --|-- E --|
~~~

### 2.1. When is sequential execution the right choice?

- B requires the result of A—for example, calling payment only after confirming a reservation.
- The target service requires strict operation ordering or enforces optimistic concurrency/sequence numbers.
- You want predictable control for an operation with few calls and low latency.
- The system is protecting a very fragile upstream that does not permit higher concurrency.
- The calls have side effects that must not execute concurrently on the same resource.

**Sequential does not mean unconditionally safe.** A sequential request can still be slow or exceed its deadline, each call still needs a timeout, and hundreds of callers can still overload the server without a global limit.

### 2.2. When does sequential execution hurt?

If A–E are truly independent, 1,650 ms may consume most of a 2-second overall SLA. Increasing timeouts does not fix **cumulative latency caused by the design**. Before parallelizing, however, verify that the calls **do not depend on each other**, have no side effects on the same resource, and do not exceed upstream quotas.

## 3. Unbounded parallelism: fast at small scale, dangerous when scaling

If A–E run concurrently starting at time 0:

\[
T_{\text{parallel}} \approx \max(100,300,900,150,200) = 900\ \text{ms}
\]

~~~text
0 ms:   A |--100--|
        B |------300------|
        C |-------------------------900-------------------------|
        D |---150---|
        E |----200----|
900 ms: All completed
~~~

This idealization ignores pool wait time, DNS/TCP/TLS, scheduler overhead, network latency, server queues, decoding, and resource contention. If the upstream limits concurrency to 10 requests, trying to open 1,000 calls will not finish everything in 900 ms; it creates queueing, timeouts, and can make real-world latency **worse** than sequential execution.

### 3.1. One fast call does not make the whole fan-out fast

A preview using 24 upstream calls is only complete once all **mandatory** calls finish. The latency of a "wait-for-all" aggregation tracks the **maximum** of its calls, making tail latency especially critical.

Suppose (purely for illustration) each call succeeds independently with 99.5% probability. When all 24 calls are required:

\[
P(\text{all succeed}) = 0{,}995^{24} \approx 88{,}7\%
\]

Independence rarely **holds completely during real incidents** because calls share the same network, pool, zone, or upstream service. When a dependency fails broadly, correlated failures make the full preview's success rate even harder to predict. Never collapse every error into a fake result such as "price = 0".

### 3.2. Do not use `parallelStream()` as an HTTP client policy

~~~java
// ANTI-PATTERN for arbitrary HTTP fan-out:
List<StockDto> stocks = skus.parallelStream()
        .map(this::getStockBlocking)
        .toList();
~~~

`parallelStream()` typically uses the common `ForkJoinPool`, which is not a dedicated HTTP pool; threads get blocked on I/O, per-upstream quotas are difficult to enforce, and deadlines, retries, and cancellation are hard to control. Do not rely on the common pool or `CompletableFuture.supplyAsync(...)` without an explicit executor as a default "concurrency limiter" for thousands of HTTP calls.

## 4. Bounded parallelism: an active window

Suppose we limit concurrency to a maximum of **2 in-flight calls** for the five calls A–E from Section 2. As soon as one call completes, the next starts immediately:

~~~text
time 0     : A(100) and B(300) start
time 100   : A finishes -> C(900) starts, expected to finish at 1000
time 300   : B finishes -> D(150) starts, finishes at 450
time 450   : D finishes -> E(200) starts, finishes at 650
time 650   : Second slot becomes idle
time 1000  : C finishes -> everything completes
~~~

The ideal result is around **1,000 ms**, only slightly slower than running all five in parallel (900 ms), while never having more than two concurrent calls.

Comparison:

| Strategy | Max in-flight in example | Ideal duration | Characteristics |
| --- | ---: | ---: | --- |
| Sequential | 1 | 1,650 ms | Easy to reason about, minimal pressure |
| Open all 5 immediately | 5 | 900 ms | Fast when upstream has sufficient capacity |
| Window limit of 2 | 2 | 1,000 ms | Balances latency and load |
| **Wave/batch of 2 with barrier** | 2 | 1,400 ms | Waits for full wave; suffers head-of-line blocking |

With a wave/barrier of 2: wave 1 (A, B) takes 300 ms; wave 2 (C, D) takes 900 ms; wave 3 (E) takes 200 ms ⇒ **1,400 ms**. Exact values depend on work partitioning and actual latencies.

**Optimization point:** A *sliding window / work-conserving scheduler* lets a freed slot pick up the next task immediately; a *wave/barrier* waits for the entire batch and can leave slots idle. For small workloads, simple waves may be sufficient; for thousands of calls, prefer a window-based scheduler.

## 5. Modeling dependencies as a DAG

Do not parallelize merely because two lines of code sit next to each other. Map out the "A is required before calling B" relationships:

~~~mermaid
flowchart LR
    U["Receive preview request"] --> A["Load Customer"]
    U --> B["Load Inventory (n SKUs)"]
    U --> C["Load Pricing (n SKUs)"]
    B --> D["Compute available quantities"]
    C --> E["Compute prices"]
    D --> F["Compute Shipping quote"]
    A --> G["Assemble preview"]
    E --> G
    F --> G
~~~

Here:

- Customer, Inventory, and Pricing can start in parallel because they are independent.
- Shipping quote depends on resolved inventory/quantities and address.
- Preview assembly waits for **mandatory** branches; optional branches may have fallbacks per the contract.

Ideal latency under zero contention equals the **length of the critical path** in the DAG, not simply the total number of calls or threads. Adding concurrency to a branch off the critical path may not improve latency at all.

### 5.1. Amdahl's Law and the non-parallelizable portion

If 30% of the time is non-parallelizable work and 70% can be distributed across `N` independent execution streams, Amdahl's speedup estimate is:

\[
S(N) \le \frac{1}{0{,}30 + \frac{0{,}70}{N}}
\]

With `N = 8`, the theoretical ceiling is about **2.58x**, not 8x. This formula helps visualize the sequential/critical-path portion; HTTP workloads involve queues, network behavior, errors, and upstream capacity, so **do not** treat it as a performance guarantee.

## 6. Distinguishing "concurrency", "parallelism", "fan-out", and "throughput"

| Term | Meaning | Example |
| --- | --- | --- |
| Concurrency | Multiple tasks in progress/waiting during overlapping intervals | 50 in-flight HTTP calls even with few I/O threads |
| Parallelism | Tasks genuinely advancing simultaneously on resources | 8 network connections actively transferring data |
| Fan-out | One logical operation spawning multiple downstream calls | One preview opening 24 calls |
| In-flight HTTP request | Created/sent, not yet at a final outcome | May be waiting on pool, server, or body |
| Throughput | Number of logical operations or HTTP attempts per unit time | 100 previews/s |
| Latency | Duration of one operation/attempt | p95 preview 1.2 seconds |
| Rate limiting | Limiting **initiation frequency** or requests/second | 500 calls/second |
| Bulkhead | Limiting **concurrently executing tasks** and optionally queueing | Max 40 in-flight calls |
| Connection pool | Managing reusable sockets/streams | 20 TCP connections to Inventory |

**Concurrency limits and rate limits are independent.** A limit of 20 in-flight calls can yield high throughput if each call takes 20 ms, or low throughput if each call takes 2 seconds. A rate limit of 500 calls/s can still drive high in-flight counts if responses are slow.

## 7. Little's Law: choosing an initial budget from real load

In a relatively stable state:

\[
L = \lambda W
\]

Where `L` is the average number of calls/operations in the system, `λ` is the average throughput, and `W` is their average duration.

For example, if Inventory receives 200 calls/second:

| Average duration of one attempt | Average in-flight calls |
| --- | ---: |
| 50 ms | 10 |
| 100 ms | 20 |
| 300 ms | 60 |
| 1 second | 200 |
| 2 seconds | 400 |

If upstream slows from 100 ms to 1 second while the client continues sending **200 calls/second**, in-flight calls tend to grow from 20 to **200**—before even counting retries. Increasing max pool size to 200 may keep piling load onto the upstream instead of fixing the root cause.

### 7.1. Do not choose a cap using only `λW`

Little's Law is an **average relationship**; it does not directly give p99 concurrency, server quotas, CPU core count, or connection reuse rates. Choosing a cap requires:

1. Measuring p50/p95/p99 latency and error rate under normal traffic.
2. Knowing how much actual in-flight/rate the upstream can tolerate.
3. Defining budgets per tenant/instance and across client replicas.
4. Controlling pending queues and admission wait times.
5. Running step-load tests and noting where p99/errors spike sharply.
6. Leaving headroom for critical dependencies and legitimate bursts.

Do not assume "CPU cores × 2" is the concurrency cap for HTTP I/O. CPU-heavy tasks and non-blocking network I/O have different characteristics.

## 8. Synchronous JDK HttpClient: write the sequential version right first

`java.net.http.HttpClient.send(...)` is a **blocking** API: the calling thread waits for the response according to the chosen `BodyHandler`. The following snippet illustrates reading each SKU sequentially with a JSON body whose size is bounded by the **API contract**:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

record StockDto(String sku, int available) {}

final class SequentialStockReader {
    private final HttpClient http;
    private final ObjectMapper mapper;

    SequentialStockReader(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    List<StockDto> load(List<String> skus)
            throws IOException, InterruptedException {

        List<StockDto> stocks = new ArrayList<>();
        for (String sku : skus) {
            String encoded = URLEncoder.encode(
                    sku, StandardCharsets.UTF_8);
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(
                            "https://inventory.example/api/stocks?sku="
                                    + encoded))
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<String> response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Inventory status=" + response.statusCode());
            }

            stocks.add(mapper.readValue(
                    response.body(), StockDto.class));
        }
        return stocks;
    }
}
~~~

`URLEncoder` is used here for the `sku` **query parameter**—do not mechanically apply it to encode path segments; in Spring, prefer a URI builder. `ObjectMapper` comes from Jackson and requires the corresponding dependency. This code assumes small JSON; `BodyHandlers.ofString()` buffers the entire body, so against untrusted upstreams you must cap body size using a handler/decoder with a quota.

**Behavior:** If the fourth SKU fails, only the first three SKUs were called. Total latency approximates the sum of the call latencies. The caller thread is held by `send`; this is reasonable for a few ordered calls, but unsuitable when you want 100 independent calls to complete quickly within an SLA.

## 9. Asynchronous JDK HttpClient: CompletableFuture does not limit concurrency on its own

`HttpClient.sendAsync(...)` returns a `CompletableFuture<HttpResponse<T>>`; multiple futures can be combined with `thenCombine`/`allOf`. The key difference is **initiating multiple independent calls** without blocking the caller thread while waiting on the network.

### 9.1. Two independent endpoints with thenCombine

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

record Preview(StockDto stock, PriceDto price) {}
record PriceDto(String sku, long cents) {}

CompletableFuture<StockDto> stockFuture =
        httpClient.sendAsync(
                stockRequest, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> decodeStock(response));

CompletableFuture<PriceDto> priceFuture =
        httpClient.sendAsync(
                priceRequest, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> decodePrice(response));

CompletableFuture<Preview> previewFuture =
        stockFuture.thenCombine(priceFuture, Preview::new);
~~~

`httpClient` is a shared JDK `HttpClient` instance; `stockRequest`/`priceRequest` are prepared `HttpRequest` objects with appropriate base URL, headers, timeout, and auth. `decodeStock`/`decodePrice` are application helpers that must validate status/JSON before returning a DTO. Do not block inside `thenApply`: parsing very large JSON or making a JDBC call can tie up the HTTP client's executor/callback thread; for CPU-heavy work, use `thenApplyAsync(..., boundedCpuExecutor)` or a dedicated pipeline.

Both `sendAsync` calls are initiated before combining, so they normally start two independent HTTP exchanges; `thenCombine` creates `Preview` only after **both** futures succeed. If one future fails, the combined future fails; that **does not mean the other future was immediately cancelled**.

### 9.2. Anti-pattern: launching 50,000 futures at once

~~~java
// WRONG for large lists or unquotaed inputs.
List<CompletableFuture<HttpResponse<String>>> pending =
        skus.stream()
                .map(sku -> httpClient.sendAsync(
                        stockRequest(sku),
                        HttpResponse.BodyHandlers.ofString()))
                .toList();

CompletableFuture.allOf(
        pending.toArray(CompletableFuture[]::new)).join();
~~~

`CompletableFuture.allOf` **is not a concurrency limiter**. Before `allOf` is even called, all 50,000 `sendAsync` calls have already been sent or queued in the HTTP client/transport, driving up sockets, HTTP/2 streams, connection queues, buffers, and pending callbacks together. Do not switch to `parallelStream()` or "assign an 8-thread executor to `allOf`" expecting the number of HTTP exchanges to be bounded automatically.

### 9.3. JDK sendAsync in small waves

When you need a simple implementation, you can create **waves** of at most `cap` calls, waiting for each wave before starting the next. The following self-contained example uses helpers in the same class:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class BoundedWaveReader {
    private final HttpClient http;
    private final ObjectMapper mapper;

    BoundedWaveReader(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    private CompletableFuture<StockDto> fetch(String sku) {
        String encoded = URLEncoder.encode(
                sku, StandardCharsets.UTF_8);
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example/api/stocks?sku="
                                + encoded))
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                "Inventory status=" + response.statusCode());
                    }
                    try {
                        return mapper.readValue(
                                response.body(), StockDto.class);
                    } catch (IOException parseError) {
                        throw new CompletionException(parseError);
                    }
                });
    }

    List<StockDto> load(
            List<String> skus, int cap, Duration totalDeadline)
            throws InterruptedException, ExecutionException,
                   TimeoutException {

        if (cap < 1 || totalDeadline.isZero()
                || totalDeadline.isNegative()) {
            throw new IllegalArgumentException("Invalid budget");
        }
        long deadlineNanos =
                System.nanoTime() + totalDeadline.toNanos();
        List<StockDto> result = new ArrayList<>(skus.size());

        for (int offset = 0; offset < skus.size(); offset += cap) {
            long remaining = deadlineNanos - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Total deadline exceeded");
            }

            int end = Math.min(skus.size(), offset + cap);
            List<CompletableFuture<StockDto>> wave =
                    new ArrayList<>(end - offset);
            for (int i = offset; i < end; i++) {
                wave.add(fetch(skus.get(i)));
            }

            try {
                CompletableFuture.allOf(
                        wave.toArray(CompletableFuture[]::new))
                        .get(remaining, TimeUnit.NANOSECONDS);
                for (CompletableFuture<StockDto> future : wave) {
                    result.add(future.join()); // Already completed successfully.
                }
            } catch (InterruptedException interrupted) {
                wave.forEach(future -> future.cancel(true));
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (ExecutionException | TimeoutException failure) {
                wave.forEach(future -> future.cancel(true));
                throw failure;
            }
        }
        return result;
    }
}
~~~

**Property guaranteed by wave batching:** a single invocation of `load` starts at most `cap` HTTP calls at a time rather than spawning all calls and waiting on a semaphore. `get(...)` blocks on the **synchronous caller thread**; do not call `load` on a Reactor Netty event loop. JDK `CompletableFuture.cancel(true)` is a **best-effort** cancellation request—it may take time for the HTTP client to clean up the socket/stream and **does not guarantee the server stops processing**.

**Limitation of waves:** a slow call near the end of a wave prevents freed slots in that wave from starting work from the next wave. This approach is simple and suits small batches; a completion-driven **sliding window** reduces those idle gaps. Multiple invocations of `load` can still run concurrently, so an **Inventory-wide** cap is still needed.

### 9.4. Do not block callbacks with join or get

`allOf(...).join()` in a synchronous CLI/batch worker can be acceptable when job concurrency is already bounded, but calling `join/get/block` inside a reactive event loop or HTTP I/O completion callback can cause starvation. Instead of `future.thenApply(v -> anotherFuture.join())`, use `thenCompose` to chain dependencies asynchronously:

~~~java
CompletableFuture<ShippingQuote> shipping =
        stockFuture.thenCompose(stock ->
                shippingAsync(stock.available()));
~~~

`shippingAsync` must return `CompletableFuture<ShippingQuote>` without blocking the caller; `ShippingQuote` is an application DTO. If using the JDK client and you need to coordinate many HTTP calls without wave barriers, build a bounded asynchronous dispatcher with a bounded queue or choose Reactor `flatMap(..., concurrency)` to keep the window managed by subscription demand.

## 10. Blocking RestClient: dependency-wide limit with a Semaphore

`Spring RestClient`/`RestTemplate` are typically blocking APIs. To prevent hundreds of servlet threads from calling Inventory simultaneously, place a **bulkhead** inside the gateway, independent of the connection pool:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.web.client.RestClient;

public final class InventoryBlockingGateway {
    private final RestClient client;
    private final Semaphore permits = new Semaphore(20);

    public InventoryBlockingGateway(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku) throws InterruptedException {
        if (!permits.tryAcquire(50, TimeUnit.MILLISECONDS)) {
            throw new InventoryBusyException(
                    "Inventory concurrency budget exhausted");
        }
        try {
            StockDto result = client.get()
                    .uri("/api/stocks/{sku}", sku)
                    .retrieve()
                    .body(StockDto.class);
            if (result == null) {
                throw new IllegalStateException("Missing stock body");
            }
            return result;
        } finally {
            permits.release();
        }
    }
}
~~~

`InventoryBusyException` is an application-defined runtime exception. 20 permits and 50 ms are illustrative only; `tryAcquire` uses a bounded wait to **fail fast** rather than hanging thousands of threads. `finally` ensures the permit is released on HTTP 4xx/5xx, parse errors, timeouts, or early returns. Never call `permits.release()` if a permit was not acquired.

Points to consider:

- Creating a single shared `InventoryBlockingGateway` per process enforces the cap **for that process**. Ten replicas with 20 permits can still produce **200 concurrent calls**, before counting retries or other clients.
- If retries wrap `getStock`, the permit is acquired and released **per attempt**; concurrent retries can admit fresh work into queues. Depending on policy, you may also want a quota across the logical operation.
- `tryAcquire(timeout)` is a blocking wait; do not call it on a WebFlux event loop. For reactive pipelines, use non-blocking admission.
- A semaphore does not cap request rate at 100 req/s when the upstream responds very quickly; add rate limiting if the upstream has a QPS quota.
- A 20-socket connection pool and a 20-permit semaphore **do not mean** every request maps 1:1 to a socket across all HTTP protocols; quota sits at the business boundary, while the transport still needs its own timeouts and pending queue limits.

### 10.1. Fixed thread pool does not mean bounded queue

~~~java
// Caution: limits running threads only, not queued tasks.
ExecutorService executor = Executors.newFixedThreadPool(20);
for (String sku : hugeSkuList) {
    executor.submit(() -> getStockBlocking(sku));
}
~~~

`Executors.newFixedThreadPool(20)` uses an **effectively unbounded task queue** if producers keep submitting, which can grow memory when the SKU list is large. You must bound accepted tasks (bounded queue + rejection/admission policy) or use a sliding window/lazy source. `ThreadPoolExecutor` with `ArrayBlockingQueue` provides a bounded queue, and rejected-task handling must be part of the design rather than silently dropping results.

Do not solve this by growing threads indefinitely; each blocking thread consumes stack/memory and can push extra load onto the upstream.

## 11. Spring WebClient: expressing fan-out with Reactor

`WebClient` typically uses non-blocking I/O with Reactor Netty, allowing many requests to wait on the network without dedicating a thread per request. However, **non-blocking does not mean quota-free**: every call still consumes sockets/streams, buffers, memory, scheduler callbacks, and upstream capacity.

### 11.1. Two independent branches: Mono.zip

~~~java
import java.math.BigDecimal;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record StockDto(String sku, int available) {}
record PriceDto(String sku, BigDecimal amount) {}
record ProductPreview(String sku, int available, BigDecimal price) {}

final class ProductPreviewService {
    private final WebClient inventoryClient;
    private final WebClient pricingClient;

    ProductPreviewService(WebClient inventoryClient, WebClient pricingClient) {
        this.inventoryClient = inventoryClient;
        this.pricingClient = pricingClient;
    }

    Mono<ProductPreview> preview(String sku) {
        Mono<StockDto> stock = inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class);

        Mono<PriceDto> price = pricingClient.get()
                .uri("/api/prices/{sku}", sku)
                .retrieve()
                .bodyToMono(PriceDto.class);

        return Mono.zip(stock, price)
                .map(pair -> new ProductPreview(
                        sku,
                        pair.getT1().available(),
                        pair.getT2().amount()));
    }
}
~~~

Two HTTP publishers are zipped by result; when `Mono.zip` is subscribed to, the sources generally start **independently**. `Mono.zip` does not block a thread with `block()`. In a Spring WebFlux controller, return `Mono<ProductPreview>` to the framework rather than calling `subscribe()` and discarding the handle.

If one source is `Mono.empty()`, `zip` can complete empty without producing a preview; if one source errors, the combined result usually errors and the other subscriptions may be cancelled. If missing price/stock is a data error, declare it explicitly:

~~~java
Mono<StockDto> requiredStock =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Stock response missing")));
~~~

### 11.2. Multiple SKUs: flatMap with maxConcurrency

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<StockDto> bounded = Flux.fromIterable(skus)
        .flatMap(sku -> inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class), 8);

Mono<List<StockDto>> allStocks = bounded.collectList();
~~~

Here `flatMap(mapper, 8)` **limits the number of inner Publishers subscribed concurrently in this pipeline** to at most 8; where each inner is a WebClient `Mono` for an HTTP call, this is a **per-subscription fan-out limit**. Only the inner publishers currently scheduled have HTTP requests created, instead of launching everything like `allOf` and trying to limit afterward.

**Notes:**

- `flatMap` emits results **as data arrives**, without preserving the order of `skus`.
- If the input is long or response bodies are large, `collectList()` buffers all results in memory; bound item counts or stream/paginate instead.
- `8` is not an application-wide limit: each HTTP caller creates a new subscription with its own 8 concurrent calls.
- The `prefetch` parameter of `flatMap` controls demand/buffering for each inner publisher and **does not equate to a global HTTP connection limit**.
- If `mapper` triggers side effects before returning the Publisher (e.g., calling `subscribe()` manually or executing JDBC eagerly), `flatMap` cannot control work started outside the contract.

### 11.3. When ordering must be preserved

| Reactor operator | Concurrent inner Publishers | Result order | When to use |
| --- | --- | --- | --- |
| `concatMap(mapper)` | Usually 1 inner active | Preserves source order | Calls depend on order, or upstream requires sequential execution |
| `flatMap(mapper, cap)` | Up to `cap` inner subscriptions | Order not guaranteed | Prioritize throughput when items are independent |
| `flatMapSequential(mapper, cap)` | Up to `cap` inner subscriptions | Preserves source order in output | Want concurrency while keeping output in input order |

~~~java
// Up to 8 concurrent calls, results ordered to match skus.
Mono<List<StockDto>> ordered =
        Flux.fromIterable(skus)
                .flatMapSequential(sku ->
                        inventoryClient.get()
                                .uri("/api/stocks/{sku}", sku)
                                .retrieve()
                                .bodyToMono(StockDto.class), 8)
                .collectList();
~~~

`flatMapSequential` may **buffer** results from later calls if an earlier item is slow, in order to preserve output order. Do not assume it uses less memory than `flatMap`. If you need source indices for sorting or SKU-level error reporting, map to `record IndexedResult(int index, StockDto value)` and sort once item counts are bounded.

### 11.4. Chaining dependent branches with flatMap without blocking

~~~java
Mono<ShippingQuote> shipping =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .flatMap(stock ->
                        shippingService.quote(
                                sku, stock.available()));
~~~

`shippingService.quote(...)` must return `Mono<ShippingQuote>` or an equivalent Publisher; do not silently invoke blocking JDBC/RestTemplate inside `flatMap`. If an unavoidable blocking dependency exists, wrap it with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` **and bound that dependency's capacity**, never letting the event loop block.

## 12. Dependency-wide limit: bulkhead across independent subscriptions

`flatMap(..., 8)` only caps work within **a single pipeline**. To prevent many concurrent previews from adding up to thousands of calls, add a **shared bulkhead** in the Inventory gateway per instance:

~~~mermaid
flowchart TD
    A["Preview Request A: flatMap concurrency 8"] --> C["Inventory gateway: shared permits 40"]
    B["Preview Request B: flatMap concurrency 8"] --> C
    D["Preview Request N: flatMap concurrency 8"] --> C
    C --> E["Reactor Netty / HTTP client"]
    E --> F["Pool / HTTP streams"]
    F --> G["Inventory API"]
~~~

Per-request limits keep one preview from monopolizing too many slots, while shared permits cap total `in-flight` calls across **all requests passing through the gateway instance**.

### 12.1. Reactor Mono.using: acquire permit on subscribe, release on every terminal path

~~~java
import java.util.concurrent.Semaphore;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryBulkhead {
    private final WebClient client;
    private final Semaphore slots = new Semaphore(40);

    public ReactiveInventoryBulkhead(WebClient client) {
        this.client = client;
    }

    public Mono<StockDto> getStockAttempt(String sku) {
        return Mono.using(
                () -> {
                    // Do not block the Reactor event loop waiting for a permit.
                    if (!slots.tryAcquire()) {
                        throw new InventoryBusyException(
                                "Inventory capacity exhausted");
                    }
                    return slots;
                },
                permit -> client.get()
                        .uri("/api/stocks/{sku}", sku)
                        .retrieve()
                        .bodyToMono(StockDto.class),
                Semaphore::release,
                true);
    }
}
~~~

`InventoryBusyException` is a custom runtime exception. `Mono.using(resourceSupplier, sourceSupplier, cleanup, eager)` ties resource cleanup to the subscription lifecycle: completion, error, or cancellation. `true` requests eager cleanup on terminal signals, which is helpful when outer operators may retry/resubscribe. **Use non-blocking `tryAcquire()`** on the event loop; when permits are exhausted, fail fast with a controlled error instead of holding an I/O thread in `Semaphore.acquire()`.

Notes:

- `slots` must belong to a **shared bean/gateway**, not be instantiated per request handler; creating a new `Semaphore(40)` per request enforces no instance-wide limit.
- This is a **per-process** cap, not a distributed quota across all replicas.
- If `getStockAttempt` is retried, configure the error filter so `InventoryBusyException` is not retried endlessly.
- Cancellation only attempts to abort upstream I/O; it **does not** prove the server stopped processing. Resource cleanup / permit release is not equivalent to rolling back a POST.
- In multi-tenant workloads, add per-tenant or priority quotas so one tenant cannot consume a single large shared cap.

### 12.2. What if the caller wants to wait for quota?

`tryAcquire()` is **fail-fast**. If the product allows a short queue, design **asynchronous admission** with a bounded queue and explicit permit wait timeout, or use a bulkhead/reactive resilience library supporting those semantics. Never put `Semaphore.acquire()` directly inside `Mono.defer(...)` when execution can run on an event loop, because it will **block the event loop**.

When the queue is full or the caller exceeds its deadline, return an error matching the server contract (e.g., HTTP 429 or 503 when policy dictates) rather than swallowing errors into fake success data. In client SDKs, surface `DEPENDENCY_BUSY` so workflows can back off or reconcile instead of immediately launching a retry storm.

### 12.3. Per-tenant quotas and distributed replicas

Suppose 8 replicas each allow 40 in-flight Inventory calls. Under relatively even distribution, total concurrency can reach **320 in-flight calls**. To ensure the upstream receives at most 150 calls cluster-wide, you need:

- Instance-level caps divided with appropriate headroom and controlled autoscaling policies.
- Or a reliable distributed quota/admission controller (accounting for its consistency/latency overhead).
- Or upstream/API gateway quotas combining rate limiting and per-tenant fairness.

Do not build a naive distributed semaphore using simple expiring Redis keys: under network partitions or lease expirations, permits can leak or be held by two owners concurrently. Concurrency limits are operational safeguards, and skew can still overload an upstream.

## 13. Connection pools are not logical fan-out limits

HTTP connection pooling enables socket reuse and bounds active connection counts and wait times for acquiring connections. It **does not** decide:

- How many calls a single user may open to Inventory.
- How many previews may run concurrently.
- Which tenant gets priority when the upstream is overloaded.
- Whether a POST may be retried after a timeout.
- How many attempts fit within a logical operation's deadline.
- Whether 5,000 calls are allowed to sit in memory waiting for the pool.

### 13.1. Reactor Netty pool with a bounded queue

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider connectionProvider =
        ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .maxIdleTime(Duration.ofSeconds(20))
                .build();

HttpClient transport = HttpClient.create(connectionProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .build();

// Manage ConnectionProvider with the application lifecycle;
// do not dispose after every request.
~~~

Meaning:

- `maxConnections(40)` caps **connections in the pool** according to transport/protocol semantics; do not treat it as 40 application-wide logical operations.
- `pendingAcquireMaxCount(80)` caps requests **waiting to acquire a connection**; do not leave the queue unbounded.
- `pendingAcquireTimeout(300 ms)` fails calls that wait too long on the pool, distinct from connect/response timeouts.
- `responseTimeout(2 s)` applies at the transport level per Reactor Netty semantics, not as an overall deadline across retries/backoff/deserialization.

**HTTP/2 multiplexing:** a single TCP connection can carry multiple streams depending on client/server/proxy configuration. Thus connection count does not always equal in-flight HTTP request count; control logical concurrency at the gateway and stream quotas at the transport/server.

**Configure limits per dependency:** a pool of 40 for Inventory may not suit Payment or Shipping. If two dependencies have different TLS, proxy, quota, or SLA requirements, configure separate transports/clients so one dependency cannot exhaust another's resources.

### 13.2. Four complementary limiting layers

| Layer | What does it protect? | Example |
| --- | --- | --- |
| Per-request fan-out | Prevents one preview from opening too many calls | `flatMap(..., 8)` |
| Global/per-tenant bulkhead | Total logical calls to a dependency | 40 permits/instance, tenant quota |
| Transport pool/pending | Socket/stream/connection acquisition | Max connections 40, pending 80/300 ms |
| Rate limit/deadline | QPS and user wait budget | 250 QPS and 4 s end-to-end |

Missing one layer turns other layers into bottlenecks: having only a pool quota while creating 100,000 futures queues excessive data in memory; having only a bulkhead without read timeouts can hold permits indefinitely if the server stops responding.

## 14. Fan-out and timeouts: the budget must govern the entire DAG

Suppose a preview has a 2.5-second SLA. Even if every individual call has a 2-second timeout, you **cannot** conclude the preview finishes within 2 seconds when dependencies are chained or retried.

~~~text
T=0 ms       Load Customer/Inventory/Pricing
T=1,500 ms   Inventory completes
T=1,500 ms   Start Shipping (depends on Inventory)
T=3,000 ms   Shipping completes
T=3,100 ms   Assemble DTO and serialize

The 2,500 ms SLA was exceeded even though each individual call took 1,500 ms.
~~~

### 14.1. Per-attempt timeout vs. operation deadline

| Level | Example | Time span protected |
| --- | --- | --- |
| Connect timeout | 800 ms | TCP connect per HTTP engine |
| Pool acquire timeout | 300 ms | Waiting for a connection |
| HTTP response/read timeout | 1.5 s | Waiting for response I/O per engine |
| Per-attempt publisher timeout | 2 s | Single HTTP Publisher |
| Retry backoff | 150–800 ms | Waiting between attempts |
| Logical operation deadline | 2.5 s | All required attempts/branches and aggregation |

Place a deadline **outside** the entire logical operation chain:

~~~java
Mono<ProductPreview> result =
        previewService.preview(sku)
                .timeout(Duration.ofMillis(2500));
~~~

If retries are inside `preview`, this `timeout` bounds the **total publisher duration** from subscription to terminal signal, though it does not guarantee immediate remote server rollback/cancellation. To budget individual dependencies, compute **remaining time** before starting a new call; never start a branch with a budget larger than the remaining overall deadline.

### 14.2. Fan-out with retries: attempt amplification

Suppose 200 concurrent previews each open 12 calls to Inventory; if each call allows up to 3 attempts, the upper bound on sent requests is:

\[
200 \times 12 \times 3 = 7.200\ \text{HTTP attempts}
\]

This does not mean 7,200 simultaneous attempts, but when many calls fail together, retries can converge into a **retry storm**. If the application, SDK, load balancer, and service mesh all retry, attempt multipliers can **compound**.

Retry policy rules:

- Retry only transient errors **permitted by the contract**, with max attempts, backoff/jitter, and a shared deadline.
- Retrying read GETs differs from POST reservations/payments; POSTs require idempotency keys and reconciliation.
- Every retry must go through the dependency quota—never bypass the bulkhead/connection pool.
- Do not immediately retry `InventoryBusyException` when the local bulkhead is full; back off or return a structured error.
- Maintain a budget for **retry rate** or total attempts when an upstream is overloaded.

### 14.3. Cancelling branches that are no longer needed

When a mandatory branch fails and the preview can no longer succeed, cancel pending branches where supported to reduce load, keeping in mind:

- Reactor `Mono.zip` can cancel sibling sources when one source errors or completes empty.
- `CompletableFuture.allOf` does not automatically guarantee cancelling in-flight HTTP exchanges when one future fails.
- JDK `sendAsync` cancellation is best effort; the request may already have reached the server.
- Side-effecting POSTs must use reconciliation/idempotency; **do not treat cancellation as rollback**.
- Streaming responses must close/cancel the body to release pool slots rather than merely dropping references to the future.

Do not attach `onErrorResume(error -> Mono.empty())` to every branch and treat the preview as successful. A SKU having no price is different from the Pricing API returning 503; the domain contract must specify which branches are optional.

## 15. Result correctness when fan-out suffers partial failures

A preview with 24 upstream calls has several valid ways to return results. The choice depends on the **API contract**, not on whether you use `CompletableFuture` or Reactor.

| Policy | When to use | When one of the 24 calls fails |
| --- | --- | --- |
| **All-or-nothing** | Price/stock must all be present to place an order | Fail the entire preview, cancel unneeded branches |
| **Declared partial result** | Recommendation/analytics pages with optional sections | Return succeeded parts and list missing parts with reasons |
| **Fail-fast** | Failure of one branch invalidates all results | Stop early to shed remaining load |
| **Wait-all / collect errors** | Need complete batch status reporting | Wait for admitted calls, aggregate errors, still under a deadline |
| **Permitted fallback** | Reliable cache with bounded staleness | Use verified data and mark stale explicitly |

### 15.1. Do not turn upstream errors into a success DTO

~~~java
// ANTI-PATTERN: returning zero stock on Inventory timeout/503.
Mono<StockDto> unsafe = inventoryClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .onErrorReturn(new StockDto(sku, 0));
~~~

`0` can now be interpreted as "genuinely out of stock" even though the cause was a network failure. This corrupts business decisions, especially during checkout/payment. Use an explicitly typed state model:

~~~java
sealed interface StockOutcome
        permits StockAvailable, StockUnavailable {}

record StockAvailable(StockDto value) implements StockOutcome {}
record StockUnavailable(String sku, String errorClass)
        implements StockOutcome {}

Mono<StockOutcome> outcome =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .<StockOutcome>map(StockAvailable::new)
                .onErrorResume(error -> Mono.just(
                        new StockUnavailable(
                                sku, classifySafely(error))));
~~~

`classifySafely(error)` is an application helper that maps exceptions to a **bounded error code** (e.g., `TIMEOUT`/`UNAVAILABLE`/`INVALID_RESPONSE`) without leaking raw tokens, URL queries, or sensitive response bodies. This pattern fits previews allowed to return **partial results**; do not use it for operations requiring all accurate data before committing.

### 15.2. Wait-all does not happen automatically with zip/allOf

- `Mono.zip` by default can terminate/cancel sibling branches as soon as one source errors; it does not automatically produce a full error report across all branches.
- `CompletableFuture.allOf` fails if a component fails; it does not cancel still-running HTTP exchanges and its exact completion timing must be considered.
- `Flux.flatMapDelayError` and delay-error operators can wait for inner Publishers to finish before emitting the aggregate error, though they add buffering/cost and still require concurrency limits.
- To report results **per SKU**, map each call to an `Outcome` tagged with SKU/index and collect them; separate "SKU not found" from "Inventory unreachable".

For `POST` operations with side effects, partial retry does not mean re-sending the entire batch. If some items committed, you need an idempotency key / batch operation ID and a per-item reconciliation API; **"retry all failed batch"** can easily re-execute already succeeded items.

## 16. Reducing fan-out at the API design level: batching and data locality

Limiting concurrency is a protective measure, but **not the only one**. Often the best solution is to **reduce the number of HTTP calls**.

### 16.1. N+1 HTTP calls

Calling per SKU for a list of 100 SKUs:

~~~http
GET /api/stocks/SKU-1 HTTP/1.1
GET /api/stocks/SKU-2 HTTP/1.1
...
GET /api/stocks/SKU-100 HTTP/1.1
~~~

generates 100 attempts, 100 routing/auth/header steps, and repeated connection acquisitions and response parses. If Inventory supports a batch endpoint:

~~~http
POST /api/stocks/search HTTP/1.1
Content-Type: application/json
Accept: application/json

{"skus":["SKU-1","SKU-2","SKU-3"]}
~~~

the server can return results for three SKUs in **one** round trip. Here POST is used for **querying** per contract and is not inherently side-effecting, though clients/proxies must still verify endpoint retry semantics. Reducing request count typically improves latency, overhead, and reliability more than opening 100 concurrent calls.

### 16.2. Batches also need bounds

A single request containing 100,000 SKUs can cause high server memory usage, slow parsing, and long-held connections. Split into batches with max items/max bytes:

~~~java
// Conceptual example: batch API allows up to 50 SKUs/request.
int batchSize = 50;
for (int start = 0; start < skus.size(); start += batchSize) {
    int end = Math.min(skus.size(), start + batchSize);
    List<String> batch = skus.subList(start, end);
    submitBatch(batch);
}
~~~

`submitBatch(batch)` is an application method; if it dispatches every batch immediately without limits, you still have **unbounded batch fan-out**. Run a bounded number of concurrent batches (e.g., at most 4) and enforce total items/bytes quotas. For partial outcomes like "some SKUs missing", the API must define a **per-item error contract** rather than returning 200 and silently omitting items.

### 16.3. Caching, prefetching, and data locality

| Technique | Benefit | Risks to control |
| --- | --- | --- |
| Short-TTL caching | Fewer upstream calls for read-heavy data | Stale data, invalidation, tenant isolation |
| Conditional GET/ETag | Reduces body/transfer when unchanged | Still incurs a network round trip without a local cache |
| Batch endpoint | Reduces HTTP exchanges | Large bodies/responses, per-item partial errors |
| Event/outbox data sync | Computes previews from a nearby read model | Eventual consistency and reconciliation |
| Predictive prefetch | Hides latency for upcoming demand | Wasted load, unbounded cache warming |
| Replace remote call with local compute | Eliminates round trips | Must preserve business contract and data versions |

Do not cache stock counts or prices per SKU across tenants/users if the same SKU has tenant-specific pricing or visibility. For reservations/payments, **GET caching** never replaces write-path concurrency control and idempotency.

## 17. Queueing, overload, and early rejection

When traffic arrives faster than sustained processing capacity, an **unbounded queue** solves nothing—it only delays failure and makes callers wait longer.

~~~mermaid
flowchart TD
    A["Many incoming requests"] --> B{"Admission / per-tenant quota"}
    B -->|"Capacity available"| C["Bounded queue / bulkhead"]
    B -->|"Budget exhausted"| D["Fail fast / 429 or 503 per contract"]
    C --> E{"Permit acquired before deadline?"}
    E -->|Yes| F["HTTP transport with bounded pool"]
    E -->|No| D
    F --> G["Upstream"]
    G --> H["Completion/error/cancel -> release"]
~~~

### 17.1. Queues and concurrency have distinct bounds

- `maxInFlight`: how many calls are actually allowed to execute.
- `maxQueued`: how many callers/tasks may wait.
- `queueWaitTimeout`: maximum time to wait for a slot.
- `maxRequestItems`: how many SKUs a single caller may request.
- `overallDeadline`: maximum time for the logical operation from pre-admission through response.

If `maxInFlight = 20`, `maxQueued = 80`, and downstream takes 3 seconds, even a queue of 80 tasks means many requests will breach the SLA before their turn arrives. When upstream capacity drops, a system with strict SLOs typically **sheds load** rather than holding every request in RAM.

### 17.2. Should you enforce per-tenant fairness?

Suppose tenant A submits 500 previews and tenant B submits only 5 while sharing a bulkhead of 40. If the queue is a global FIFO, B can sit behind most of A's work, hurting B's SLO:

- Combine per-tenant quotas with a shared cap.
- Use weighted fair queueing across authenticated tenants/priorities.
- Do not let callers self-declare high priority via unverified headers.
- Monitor starvation, p95 queue wait, and quota-based rejections.

Fairness rules must live at the gateway/admission layer. HTTP connection pools usually **do not** understand tenants or business priority.

### 17.3. Circuit breakers do not replace bulkheads

A circuit breaker tracks dependency **error/latency** health and can open to fail fast during outages. A bulkhead bounds **concurrent work**, even when the upstream is completely healthy.

| Mechanism | Question it answers |
| --- | --- |
| Bulkhead | "Is there room for one more concurrent HTTP attempt?" |
| Rate limiter | "Does call rate exceed the per-second quota?" |
| Circuit breaker | "Should we keep trying while the dependency is failing heavily?" |
| Timeout/deadline | "How much time remains for this operation?" |
| Retry | "Is it safe and worthwhile to try again?" |

A reliable architecture usually **combines** these mechanisms rather than substituting one for another.

## 18. Observability: measuring both the logical operation and each HTTP attempt

If you only track total duration of `preview()`, you cannot tell whether slowness comes from excessive fan-out, pool waiting, the upstream server, or JSON deserialization. Separate the signals:

| Metric / signal | Unit / labels | Purpose |
| --- | --- | --- |
| `preview.duration` p50/p95/p99 | operation type, outcome | Assess user-facing SLA |
| `preview.fanout.count` | inner HTTP calls/operation | Detect N+1 or oversized batches |
| `inventory.inflight` | gauge per dependency | Observe active bulkhead usage |
| `inventory.admission.rejected` | counter by reason/tenant tier | Track fail-fast rejections |
| `inventory.admission.wait` | timer | Measure queue wait time |
| `inventory.http.attempts` | count by route template/status group | Separate retries from logical ops |
| `inventory.http.latency` | per attempt | Spot slow upstream/transport |
| Pool active/idle/pending | connection provider / HC5 | Diagnose pool saturation |
| HTTP connect/read/pool timeout | error type | Identify which phase timed out |
| Client worker/executor queue | queued/running tasks | Detect thread pool saturation |
| Retry count/backoff time | operation type/dependency | Spot retry amplification |
| Cancelled/aborted calls | count by cause | Verify fail-fast/deadline cleanup |
| Upstream HTTP 429/503 | status group | Signal capacity or rate limit breach |
| Body size/codec failures | bytes/exception category | Detect OOM/buffering/JSON errors |

### 18.1. Do not put raw SKUs and URLs into metric labels

Example of safe metric labels:

~~~json
{
  "dependency": "inventory",
  "method": "GET",
  "route": "/api/stocks/{sku}",
  "outcome": "TIMEOUT",
  "retry": "attempt-2"
}
~~~

`SKU-42`, bearer tokens, emails, customer IDs, and full URL queries should never be high-cardinality or sensitive labels. Traces can link logical operations and HTTP attempts via managed span IDs, while each HTTP attempt should keep its own status and duration.

### 18.2. Questions dashboards must answer

1. How many concurrent previews are running? What is the average/p99 fan-out per preview?
2. When p99 rises, is the increase in admission wait, pool wait, network, upstream, or decoding?
3. How many attempts are actually sent per logical operation? Which retries are amplifying load?
4. Are per-request/global/tenant quotas rejecting properly instead of queueing indefinitely?
5. Did upstream 429/503 errors rise before or after client concurrency increased?
6. After one branch fails, do active HTTP calls drop/cancel as expected?
7. How much does each dependency's latency variance affect the critical path?

Do not look at "higher throughput" alone and conclude a change succeeded; also inspect p95/p99, error rate, upstream health, and memory.

## 19. Security and context propagation across concurrent branches

A preview of 24 HTTP calls can dispatch many requests carrying `Authorization`, correlation/tracing headers, and tenant scope. Parallelism must never mix data or permissions between callers.

### 19.1. Do not store the "current token" in a singleton HTTP client

~~~java
// ANTI-PATTERN: mutable field shared across callers.
class BadGateway {
    private String currentAccessToken;

    void prepare(String token) {
        currentAccessToken = token;
    }

    // Concurrent calls may pick up another user's token.
}
~~~

Instead, pass the token/reference per request or use a token provider scoped to the authenticated authorization context. If a `WebClient` filter attaches tokens automatically, the filter must read the token **from the current subscription/reactive context**, not from a mutable "last user" field.

~~~java
Mono<StockDto> stock = inventoryClient.get()
        .uri("/api/stocks/{sku}", sku)
        .headers(headers ->
                headers.setBearerAuth(accessToken))
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

This example uses `accessToken` from a verified request context; never log it if a branch fails. For service-to-service auth, the token may belong to a service account refreshed by a provider, with explicit scope and trust boundaries.

### 19.2. ThreadLocal and Reactor Context

`CompletableFuture` callbacks may execute on different executors; `WebClient` reactive pipelines hop between event loops and worker schedulers. Consequently, servlet/request-thread `ThreadLocal` values do **not automatically** propagate across every stage.

In Reactor, propagate metadata per subscription:

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<StockDto> securedStock = Mono.deferContextual(context -> {
    String traceId = context.get("traceId");
    return inventoryClient.get()
            .uri("/api/stocks/{sku}", sku)
            .header("X-Correlation-ID", traceId)
            .retrieve()
            .bodyToMono(StockDto.class);
}).contextWrite(Context.of("traceId", "trace-order-682"));
~~~

The literal `trace-order-682` is illustrative; production should use proper tracing/instrumentation and verify context-to-identity binding. Do not reuse a correlation ID as an idempotency key across all 24 side-effecting calls.

### 19.3. Fan-out and SSRF

Never accept an arbitrary list of URLs from a user and run `flatMap(url -> webClient.get().uri(url))`, as a user could force the application to open hundreds of connections to internal hosts, metadata endpoints, or unauthorized systems (SSRF).

- Pin `baseUrl` and allowlist scheme/host/port per dependency.
- Encode paths/queries via URI builders; never concatenate untrusted input into URLs.
- Forbid or restrict cross-host redirects, especially when carrying bearer tokens.
- Cap SKU counts, SKU lengths, batch sizes, and calls per caller.
- Isolate TLS/proxy/mTLS policies per upstream; verify server certificates and hostnames.
- Bound retries and fan-out for unauthenticated callers to avoid turning the app into an unintended load amplifier.

## 20. Testing: prove the concurrency cap, not just execution time

A unit test calling a mock that immediately returns 200 **does not prove** limits work when an upstream is slow. Tests must cover **real overlap timing, concurrent request counts, network errors, cancellation, and pool pressure**.

### 20.1. Reactor unit test: measure max concurrent inner Publishers

JUnit 5 example with `reactor-test`:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FanOutLimitTest {
    @Test
    void flatMapNeverOpensMoreThanFourInnerPublishers() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Flux<Integer> result = Flux.range(1, 30)
                .flatMap(value -> Mono.defer(() -> {
                    int inFlight = active.incrementAndGet();
                    peak.accumulateAndGet(inFlight, Math::max);

                    // Simulate non-blocking I/O latency.
                    return Mono.delay(Duration.ofMillis(30))
                            .map(ignored -> value)
                            .doOnSuccess(done -> active.decrementAndGet());
                }), 4);

        StepVerifier.create(result)
                .expectNextCount(30)
                .verifyComplete();

        assertTrue(peak.get() <= 4);
        assertEquals(0, active.get());
    }
}
~~~

This test uses `Mono.delay` to simulate I/O; `active` increments when an **inner Mono is subscribed** and decrements upon the success signal. `doOnSuccess` decrements before the Mono emits downstream, avoiding off-by-one counts from `doFinally` running after downstream subscribes to the next item. This test proves the **Reactor operator limit within a single subscription**, not the HTTP engine/connection pool or application-wide quota.

Try replacing `flatMap(..., 4)` with a manual `subscribe()` inside a mapper: a test counting outer publishers alone misses tasks detached from the lifecycle. That is why you must **never subscribe manually inside a mapper**.

### 20.2. WebClient and MockWebServer integration test

Example using OkHttp **MockWebServer 4.x**, JUnit 5, Spring WebFlux, and `reactor-test`. The mock server delays while handling requests while WebClient fans out with max concurrency 3:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;

class InventoryFanOutHttpTest {
    record StockDto(String sku, int available) {}

    @Test
    void webClientFanOutIsBounded() throws Exception {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        MockWebServer server = new MockWebServer();

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request)
                    throws InterruptedException {

                int count = active.incrementAndGet();
                peak.accumulateAndGet(count, Math::max);
                try {
                    // Blocks only the MOCK SERVER thread, not WebFlux.
                    Thread.sleep(80);
                    return new MockResponse()
                            .setResponseCode(200)
                            .setHeader(
                                    "Content-Type", "application/json")
                            .setBody(
                                    "{\"sku\":\"SKU-42\",\"available\":7}");
                } finally {
                    active.decrementAndGet();
                }
            }
        });
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Flux<StockDto> result = Flux.range(1, 18)
                    .flatMap(i -> client.get()
                            .uri("/api/stocks/{sku}", "SKU-" + i)
                            .retrieve()
                            .bodyToMono(StockDto.class), 3);

            StepVerifier.create(result)
                    .expectNextCount(18)
                    .verifyComplete();

            assertTrue(peak.get() <= 3);
            assertEquals(18, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test verifies **a single reactive pipeline** over real HTTP. Each response returns a fixed SKU to keep the concurrency measurement simple rather than verifying SKU mapping; production tests should also assert request path/response correlation and status/error handling. `MockWebServer` uses different versions/packages in OkHttp 5.x; match your dependency version instead of copying 4.x packages into 5.x.

With HTTP/2, both the mock backend and transport need appropriate protocol configuration; socket count does not equal stream count. Mock server `Thread.sleep(80)` does not represent real production service profiles; it simply creates overlap so **concurrent requests can be measured**.

### 20.3. Testing dependency-wide quota across multiple pipelines

Testing `flatMap(..., 3)` alone is insufficient. Launch 20 concurrent previews of 10 SKUs each; if each preview has concurrency 3, up to 60 concurrent HTTP attempts could theoretically run. Route all 20 previews through **a single shared ReactiveInventoryBulkhead** with 10 permits, then assert:

1. Active requests observed at the mock HTTP server never exceed ~10 (if each permit wraps one call).
2. Excess calls fail with a classified `InventoryBusyException` instead of queueing indefinitely.
3. Once responses complete, time out, or cancel, permits are released and subsequent previews succeed.
4. Tenant quotas are enforced without tokens or contexts leaking across calls.
5. No immediate automatic retry loops `InventoryBusyException` thousands of times.

If excess calls are meant to **wait** rather than fail fast, also test `maxQueued`/`queueWaitTimeout` and total deadlines. Tests must measure **total gateway-wide in-flight calls**, not just HTTP pool `connectionCount()`.

### 20.4. Failure and load test matrix

| Scenario | How to simulate | Acceptance criteria |
| --- | --- | --- |
| 5 independent calls, varying latency | Delays A–E as in Section 2 | Compare sequential/parallel/window; bounded cap honored |
| One SKU returns HTTP 404 | Mock server returns 404 | Per contract: item missing, not swallowed as 503 |
| Pricing returns HTTP 503 | Only Pricing fails | Preview fails/degrades per contract, never returns price 0 |
| Inventory returns 429 | Rate-limit response | Backoff, quota honored, no infinite retries |
| Connect timeout | Network test drops SYN | Deadline and cleanup work properly |
| Read timeout mid-body | Delay body/chunks | Close/cancel without leaking pool permits |
| HTTP 200 malformed JSON | Corrupted response body | Decoder error, distinguished from transport errors |
| 100,000 SKUs | Large input or generator | Max items, bounded queues/batches/backpressure |
| 20 concurrent previews | Multiple publishers | Shared bulkhead genuinely enforced instance-wide |
| Global cap full | Hold upstream with delay | Fail-fast/bounded queue, event loop never blocked |
| Pool cap smaller than bulkhead | Pool 2, permits 10 | Pending acquisition bounded/timed out |
| Retries under load | 503 then 200 | Total attempts capped and within deadline |
| Fail-fast when one branch errors | One source fails immediately | Cancel/cleanup unneeded branches |
| POST commits then resets | Fault-injection server | Idempotency, no duplicate side effects |
| HTTP/2 multiplexing | Multiple streams on one connection | Logical call limits enforced, not just socket count |
| Shutdown with in-flight calls | Stop gateway/HTTP engine | No leaks/improper cancels, cleanup per policy |
| Heavy tenant saturates quota | Two tenants with skewed load | Small tenant not starved outside contract |

### 20.5. Virtual time vs. real transport

`StepVerifier.withVirtualTime(...)` can test `delay`/`timeout` operators when all involved schedulers are created within the virtual-time scope. However, **virtual time does not execute real networking, DNS, TCP/TLS, or pool acquisition**. Reactor Netty timeouts and socket behaviors require integration tests against a mock HTTP server or network fault injection.

Do not assert millisecond-exact deadlines in CI because scheduling, GC, and OS jitter vary. Use tolerances, verify error categories and total attempt counts, and test state machines deterministically whenever possible.

## 21. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Opening an un-capped HTTP call per SKU | Thousands of pending calls, upstream overload | Batch endpoints, per-request concurrency |
| Using `CompletableFuture.allOf` to "limit" | `allOf` only waits; it does not throttle started requests | Bounded window/scheduler or Reactor `flatMap(..., cap)` |
| `parallelStream()` for blocking HTTP I/O | Common pool blocked, hard to quota | Bounded executor/gateway and explicit rate policy |
| `Executors.newFixedThreadPool(20)` for 1M tasks | 20 workers, but queue can grow unbounded | Bounded queue and admission/rejection |
| Only `flatMap(..., 8)` with no global cap | N users × 8 still overloads | Shared bulkhead per dependency/tenant |
| Tuning only HTTP pool `maxConnections` | Logical calls still queue unboundedly | Pool + bulkhead + bounded pending acquisition |
| Treating 1 HTTP/2 socket = 1 request | False under multiplexing | Measure streams/in-flight, not only sockets |
| Calling `block()` on WebFlux event loop | Reactor errors or starved I/O threads | Return `Mono`/`Flux` and compose asynchronously |
| Calling JDBC inside WebClient `map` | Blocks event loop without calling `block()` | Reactive driver or quota-bounded `boundedElastic` |
| Calling `Semaphore.acquire()` in reactive callbacks | Blocks event loop when permits are exhausted | Non-blocking `tryAcquire` or async admission |
| Forgetting semaphore release when parser throws | Slot leaks, throughput degrades over time | `finally` or reactive resource cleanup |
| Retries bypassing the bulkhead | Retry storm multiplies load and pool waiting | Route every attempt through quota, max attempts/deadline |
| Retrying POST after timeout without a key | Duplicate reservations/payments | Idempotency key + server contract/reconciliation |
| Per-attempt `timeout` without an overall deadline | 3 attempts can multiply the SLA | Wrap entire chain in an overall deadline |
| Turning 503/timeouts into `stock=0` | Fake data treated as business truth | Typed outcomes, explicit fail/partial handling |
| Assuming `flatMapSequential` never buffers | Later results held behind a slow first item | Measure memory, match ordering to real requirements |
| Testing only with instant 200 mocks | Misses overlap, queueing, cancellation | Delayed HTTP server + load/fault tests |
| Raising caps because p95 dropped at low load | p99/429/503 spike under high load | Test across load levels and monitor upstream |
| No cap on caller SKU/batch counts | One user triggers massive work | Per-user request size/bytes/item quotas |
| Using full SKU/URL in metric labels | High cardinality and potential data leaks | Dependency/route template/status group |
| Sharing a mutable token across futures | Credential races/leaks across users | Per-call token or proper reactive/security context |
| Fan-out to caller-supplied URLs | SSRF, internal scanning, load amplification | Fixed base URL, allowlist, and URI builder |
| Closing HTTP client/pool after every request | Loses reuse, spikes TCP/TLS handshakes | Application-lifecycle shared client/pool |
| Letting unneeded calls run after branch failure | Wastes quota, holds sockets/buffers | Cancel/cleanup per contract; account for side effects |

### Quick code review checklist

Before shipping a new fan-out, answer:

1. Which calls are **truly independent**? Are the DAG and critical path clear?
2. How many HTTP calls does one logical operation spawn on cache miss? Is a batch endpoint available?
3. Are there caps **per request**, **per dependency**, and per tenant? Are caps scaled for replica counts?
4. Are queues bounded with admission wait timeouts instead of unbounded tasks/futures?
5. Does the HTTP connection pool have lease/pending timeouts, and are bodies closed/cancelled on error paths?
6. Do all attempts, including retries, pass through the same quota and deadline?
7. Do POST retries rely on a server-enforced idempotency contract?
8. When one branch fails, is the return policy fail-fast, partial, or wait-all?
9. Are remaining sources cancelled and resources cleaned up?
10. Do tests exercise slow/reset upstreams and measure peak in-flight and logical p99?
11. Do auth/tracing headers follow the right caller even across thread hops?
12. Do metrics separate logical operations from HTTP attempts without exposing sensitive labels?

## 22. Practice lab: Order Preview with three fan-out levels

**Prompt:** Build an `OrderPreviewService` accepting **1 to 60 SKUs**. Each SKU needs Inventory and Pricing results; Shipping depends on confirmed items; Customer is independent. All data reads use **GET** APIs. Afterward, try adding `POST /reservations` as a **separate write step**, outside the preview batch unless explicitly contracted.

### 22.1. Input requirements

- Valid SKU format, max 60 items/preview, no arbitrary URLs accepted.
- Inventory/Pricing have URI templates, bearer tokens, connect/response timeouts, and configured HTTP engines.
- At least 3 upstream dependencies, each simulated with latency and 429/503 errors.
- 2.5-second overall preview SLA; never fabricate fake values when mandatory data is missing.
- Optional partial-result policy for **optional display sections**, preserving explicit stale/error flags.

### 22.2. Stage A — Sequential

Write version 1 calling:

~~~text
for sku in skus:
    stock = getStock(sku)
    price = getPrice(sku)
    addProduct(sku, stock, price)
shipping = getShipping(items)
customer = getCustomer()
return preview
~~~

This is **pseudocode**. Measure durations with 3, 12, and 60 SKUs; record p50/p95 and actual call counts. Verify cumulative latency and confirm that an error on SKU 8 prevents later SKUs from being called.

### 22.3. Stage B — Unbounded parallel (isolated test environment only)

Only in a quota-controlled test lab, dispatch all requests concurrently using `sendAsync` or uncapped `flatMap`. Record:

- Time to first completion.
- Peak in-flight HTTP calls.
- Pool active/pending, HTTP 429/503, heap, and queue wait.
- Full-preview success rate.

**Never run this stage against production upstreams.** If the test upstream saturates, stop the test and lower concurrency; the goal is to observe the saturation curve, not break the service.

### 22.4. Stage C — Bounded sliding window and global bulkhead

Illustrative configuration:

~~~yaml
integration:
  preview:
    max-skus: 60
    total-deadline-ms: 2500
  inventory:
    per-preview-fan-out: 6
    max-inflight-per-instance: 24
    max-queued: 48
    queue-wait-ms: 100
  pricing:
    per-preview-fan-out: 6
    max-inflight-per-instance: 16
    max-queued: 32
    queue-wait-ms: 100
~~~

This YAML is **illustrative application configuration**, not standard Spring Boot/Spring Cloud properties; you must create `@ConfigurationProperties` or bindings and implement the policies. Numbers are starting points for measurement, not universal recommendations that Inventory should always cap at 24 or Pricing at 16.

Implement:

1. Each preview uses `flatMap(..., 6)` for Inventory and Pricing.
2. Shared gateways enforce instance-wide Inventory/Pricing quotas without blocking Reactor I/O threads.
3. Bounded admission queue or fail-fast; quota exhaustion follows a defined error contract.
4. HTTP attempts enforce connect/read/pool timeouts, and the whole preview enforces a 2.5-second deadline.
5. Customer runs concurrently with the two branches; Shipping starts only once dependent data is ready.
6. When a mandatory branch fails, cancel/clean up unneeded branches; never retry endlessly.
7. For optional data, construct `PartialPreview` with warning/error code lists instead of fake defaults.

### 22.5. Comparative experiments

Measure the same request patterns and upstream latency profiles across each version:

| Scenario | Sequential | Uncapped parallel (lab) | Bounded fan-out | What to explain |
| --- | --- | --- | --- | --- |
| 3 SKUs, 50 ms upstream | *(measure)* | *(measure)* | *(measure)* | Is scheduling overhead significant? |
| 12 SKUs, 150 ms upstream | *(measure)* | *(measure)* | *(measure)* | How does the critical path change? |
| 60 SKUs, 300 ms upstream | *(measure)* | *(measure)* | *(measure)* | Pool pending and p99 |
| 60 SKUs, Inventory 2 s slow | *(measure)* | *(measure)* | *(measure)* | Do caps and deadlines protect resources? |
| 200 concurrent previews | *(measure)* | *(measure)* | *(measure)* | Per-preview cap vs. global cap |
| Inventory 503 on 20% of calls | *(measure)* | *(measure)* | *(measure)* | Retry count and load amplification |
| Pricing 429 across all calls | *(measure)* | *(measure)* | *(measure)* | Rate limit/backoff/partial policy |
| One branch reset | *(measure)* | *(measure)* | *(measure)* | Cancel, cleanup, and pool slot release |
| 60 SKUs with batch API available | *(measure)* | *(measure)* | *(measure)* | Should fan-out be reduced before raising caps? |

In each cell, record at least **p50/p95/p99, throughput, error rate, peak in-flight, pool pending, and attempts/preview**. Do not record only "single-run wall time", which is skewed by JIT/GC/network noise and unrepresentative of sustained load.

### 22.6. Acceptance criteria

A compliant implementation meets the following:

- Includes a DAG diagram showing dependencies and the critical path.
- No logical preview exceeds max SKU count or allowed URI space.
- Peak in-flight per preview and per dependency stays within configured quotas under multiple callers.
- Admission queues and HTTP pools are bounded; timeouts/rejections never hold resources indefinitely.
- End-to-end deadlines are enforced; timeouts and cancellations are properly scoped.
- HTTP retries stay within budget and never replay non-idempotent POSTs.
- 404, 429, 503, malformed JSON, and resets produce contract-compliant outcomes without fake data.
- Failed branches release permits, sockets, and response bodies when no longer used.
- Under identical settings, you can explain p95/p99 and how caps affect upstream error rates.
- Security controls, bearer token/tenant context, logging, and metrics leak no sensitive data.

## 23. Self-check questions

1. What conditions must hold for two HTTP calls to run in parallel without altering business results?
2. Given A–E durations 100/300/900/150/200 ms, what are the ideal sequential and parallel total durations?
3. With cap = 2 and a **sliding window**, what is the ideal duration for A–E? How does it differ from a wave/barrier of 2?
4. Why can increasing concurrency from 2 to 100 **increase** p99 when the upstream lacks capacity?
5. If one preview opens 24 calls and 200 previews run concurrently, what is the nominal attempt count before retries?
6. Does `CompletableFuture.allOf` automatically bound how many requests have been started?
7. How does `thenCombine` differ from `thenCompose` regarding independent vs. dependent calls?
8. Why is `parallelStream()` usually unsuitable for many blocking HTTP calls?
9. Does `Executors.newFixedThreadPool(20)` bound the number of tasks waiting in the queue?
10. Does JDK `sendAsync` cancellation guarantee the server stops processing and rolls back a POST?
11. How does `Mono.zip` handle empty/error sources; does it automatically collect all branch errors?
12. What does Reactor `flatMap(mapper, 8)` limit, and what does it **not** limit?
13. How does `flatMapSequential` differ from `flatMap` in output order and memory buffering?
14. Is `concatMap` suitable when items must be processed strictly in order?
15. Why can 100 previews each using `flatMap(..., 8)` still cause 800 concurrent HTTP calls?
16. How does a process-wide shared bulkhead differ from connection pool limits and rate limits?
17. Why must you never call `Semaphore.acquire()` on a reactive event loop?
18. Which error/cancellation paths does `Mono.using(...)` protect for a permit?
19. With 8 replicas and 40 permits per replica, what is the nominal cluster-wide max in-flight?
20. How does HTTP/2 multiplexing affect interpreting connection counts?
21. What does Little's Law `L = λW` estimate, and why does it not directly determine p99 or hard caps?
22. Does a per-attempt timeout guarantee the deadline of the entire DAG?
23. With 12 calls/preview, 200 previews, and 3 attempts/call, what is the upper bound on HTTP attempts?
24. How should 429/503 be distinguished from "SKU out of stock" in partial results?
25. Why does an `Idempotency-Key` alone not protect a POST if the upstream does not implement the contract?
26. What does a batch endpoint improve over N+1 HTTP calls, and what body/batch quotas does it need?
27. When a branch fails fast, why must unneeded calls be cancelled without claiming server rollback?
28. Which metrics tell you whether raising a cap improved latency or merely shifted load onto the upstream?
29. Why is `ConnectionProvider.maxConnections(40)` insufficient as a global HTTP/2 fan-out budget?
30. Can you prove concurrency limits using only a mock returning instant 200s? What else must be measured?
31. Why can a `ThreadLocal` holding a token fail when futures switch executors?
32. What security risk arises from fanning out to caller-supplied URLs?

## 24. Official references

- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `send()`, `sendAsync()`, client reuse, and best-effort cancellation.
- [JDK 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `thenCombine`, `thenCompose`, `allOf`, and completion/cancellation.
- [JDK 21 — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): permit acquisition, release, and fairness.
- [JDK 21 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker count, bounded queue, rejection policy.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): HTTP requests with reactive publishers.
- [Spring Framework — WebClient synchronous use](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-synchronous.html): combining multiple HTTP calls before blocking at an appropriate synchronous boundary.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `flatMap`, `flatMapSequential`, `concatMap`, and concurrency limits.
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `zip`, `using`, and terminal/cancel cleanup.
- [Project Reactor — Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html): event loops / `boundedElastic` for unavoidable blocking sources.
- [Reactor Netty — HTTP Client reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pools, pending acquisition, timeouts, and metrics.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods and idempotency for retries.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): semaphore/thread-pool bulkheads per dependency; verify matching Reactor integration version.

**Takeaway:** Sequential calls fit dependencies and ordering requirements, while parallel calls reduce latency across independent branches. However, **unbounded fan-out is not a free optimization**: it can turn one user request into hundreds of pending HTTP calls, amplify errors, and exhaust pools and upstreams. Reliable design requires an **explicit DAG, per-request concurrency, shared bulkheads, bounded queues, overall deadlines, budgeted retries, HTTP connection management, and end-to-end observability**. Measure real load to tune caps, reduce remote calls with batching/caching where possible, and always safeguard business correctness on write operations.
