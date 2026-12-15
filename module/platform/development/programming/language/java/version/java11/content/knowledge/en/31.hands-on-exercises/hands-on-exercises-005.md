# Composing Multiple Asynchronous Requests with Bounded Concurrency (Java 11+)

## 1. Problem Statement and Objectives

Suppose an application needs to fetch data for 8 resources over HTTP. Each request is independent and has a different response time. Starting all of them simultaneously can overload the target service, exceed connection limits, or inflate the number of pending tasks. Sending them sequentially makes the total latency too long.

We want to **allow at most 3 in-flight requests at the same time**, starting the next request as soon as one finishes, and finally assembling the results **in the original input order**. A network error or HTTP 503 on one resource must be handled cleanly without losing results for the other resources.

This is a *bounded concurrency* problem, which differs from *rate limiting* (capping requests per second). Limiting concurrency to 3 requests **does not automatically** guarantee at most 3 requests/second.

**Knowledge used:** `java.net.http.HttpClient` and `sendAsync` (available since Java 11), `CompletableFuture`, `thenCompose`, `handle`, `allOf`, and atomic types from `java.util.concurrent`. These are current standard APIs, requiring no legacy async libraries or obsolete syntax.

## 2. Asynchronous Composition and Concurrency Limiting Are Two Different Concerns

- **`thenCompose`:** used when step B depends on the result of step A; B returns a `CompletableFuture`, and `thenCompose` chains them into a single async pipeline, avoiding `CompletableFuture<CompletableFuture<T>>`.
- **`thenCombine`:** combines the results of two independent `CompletableFuture`s once both complete. By itself, it does not limit how many tasks were launched.
- **`CompletableFuture.allOf`:** creates a join point to know when all futures have finished; it **does not launch or throttle** requests on its own. If you initiate 1,000 `sendAsync` calls first and pass them to `allOf`, all 1,000 calls have already been started.
- **Concurrency limiting:** must be enforced **at the point where requests are initiated**. We manage `K` "lanes" (logical workers/slots). Each lane launches at most one `sendAsync`; when that future completes, the lane picks up the next item.

Do not merely pass `Executors.newFixedThreadPool(3)` for callbacks and assume HTTP has at most 3 requests in flight: limiting callback threads does not mean limiting how many network requests have been dispatched.

## 3. Sliding-Window Algorithm for at Most K Requests

1. Copy the input URI list to preserve a fixed order. Validate `K >= 1`.
2. Start `min(K, N)` lanes. Each lane claims the next index via `AtomicInteger.getAndIncrement()`, so no two lanes pick the same item.
3. A lane builds an `HttpRequest` and calls `HttpClient.sendAsync(...)`. It **does not** call `get()` or `join()` while waiting on the network.
4. `handle` records the outcome at the completed index, even if the request failed, and then `thenCompose` chains to the next task for that same lane.
5. Once all lanes finish, `allOf` completes. Read outcomes by their original indices to assemble an ordered list.

**Invariant:** initially at most `K` requests are running. Each lane sends the next request only after the previous request's future completes. Thus, at any instant, the number of in-flight requests cannot exceed `K`. When one request is slow, the other lanes can keep progressing—unlike grouping into fixed batches of K and waiting for an entire batch (*batch barrier*), which can leave slots idle.

## 4. Runnable Example: 8 HTTP Requests, Maximum 3 In-Flight

The example uses the JDK's local HTTP server solely to simulate an API, with no Internet dependency. `BoundedAsyncHttpDemo` contains both the client and test server. The server returns `200` for normal items, except item 5 which returns `503`. The client outputs results in order 1 through 8 even though completion order may differ.

Save all of the following code to **`BoundedAsyncHttpDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReferenceArray;

public class BoundedAsyncHttpDemo {
    static final class Outcome {
        final int status;
        final String body;

        Outcome(int status, String body) {
            this.status = status;
            this.body = body;
        }
    }

    static final class Batch {
        final List<Outcome> outcomes;
        final int peakInFlight;

        Batch(List<Outcome> outcomes, int peakInFlight) {
            this.outcomes = outcomes;
            this.peakInFlight = peakInFlight;
        }
    }

    static CompletableFuture<Batch> fetchBounded(
            HttpClient client, List<URI> urls, int limit) {
        if (limit < 1) {
            throw new IllegalArgumentException("limit must be >= 1");
        }
        List<URI> inputs = List.copyOf(urls);
        for (URI uri : inputs) {
            String scheme = uri.getScheme();
            if (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme)) {
                throw new IllegalArgumentException("Only HTTP(S) is supported: " + uri);
            }
        }
        AtomicInteger next = new AtomicInteger();
        AtomicInteger inFlight = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        AtomicReferenceArray<Outcome> results = new AtomicReferenceArray<>(inputs.size());

        CompletableFuture<?>[] lanes = new CompletableFuture[Math.min(limit, inputs.size())];
        for (int i = 0; i < lanes.length; i++) {
            lanes[i] = runLane(client, inputs, next, inFlight, peak, results);
        }
        return CompletableFuture.allOf(lanes).thenApply(ignored -> {
            List<Outcome> ordered = new ArrayList<>();
            for (int i = 0; i < inputs.size(); i++) {
                ordered.add(results.get(i));
            }
            return new Batch(ordered, peak.get());
        });
    }

    private static CompletableFuture<Void> runLane(
            HttpClient client, List<URI> urls, AtomicInteger next,
            AtomicInteger inFlight, AtomicInteger peak,
            AtomicReferenceArray<Outcome> results) {
        int index = next.getAndIncrement();
        if (index >= urls.size()) {
            return CompletableFuture.completedFuture(null);
        }
        HttpRequest request = HttpRequest.newBuilder(urls.get(index))
                .timeout(Duration.ofSeconds(3)).GET().build();

        int now = inFlight.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
        return client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .handle((response, error) -> {
                    inFlight.decrementAndGet();
                    if (error == null) {
                        results.set(index, new Outcome(response.statusCode(), response.body()));
                    } else {
                        Throwable cause = error;
                        while (cause instanceof CompletionException && cause.getCause() != null) {
                            cause = cause.getCause();
                        }
                        results.set(index, new Outcome(-1, cause.getClass().getSimpleName()));
                    }
                    return (Void) null;
                })
                .thenCompose(ignored -> runLane(client, urls, next, inFlight, peak, results));
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverWorkers = Executors.newFixedThreadPool(8);
        server.setExecutor(serverWorkers);
        server.createContext("/item/", exchange -> {
            try {
                int id = Integer.parseInt(
                        exchange.getRequestURI().getPath().substring("/item/".length()));
                try {
                    Thread.sleep(80);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
                int status = id == 5 ? 503 : 200;
                String body = id == 5 ? "busy" : "ok-" + id;
                byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(status, bytes.length);
                try (OutputStream output = exchange.getResponseBody()) {
                    output.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();
        try {
            int port = server.getAddress().getPort();
            List<URI> urls = new ArrayList<>();
            for (int id = 1; id <= 8; id++) {
                urls.add(URI.create("http://127.0.0.1:" + port + "/item/" + id));
            }
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2)).build();
            Batch batch = fetchBounded(client, urls, 3).join();
            for (int i = 0; i < batch.outcomes.size(); i++) {
                Outcome outcome = batch.outcomes.get(i);
                System.out.println((i + 1) + ": HTTP " + outcome.status + ", " + outcome.body);
            }
            System.out.println("Peak <= 3: " + (batch.peakInFlight <= 3));
        } finally {
            server.stop(0);
            serverWorkers.shutdownNow();
        }
    }
}
```

Compile with JDK 11 or later (code has been tested targeting Java 11):

```bash
javac --release 11 BoundedAsyncHttpDemo.java
java BoundedAsyncHttpDemo
```

Sample output (8 ordered lines; the server binds a random port which is not printed):

```text
1: HTTP 200, ok-1
2: HTTP 200, ok-2
3: HTTP 200, ok-3
4: HTTP 200, ok-4
5: HTTP 503, busy
6: HTTP 200, ok-6
7: HTTP 200, ok-7
8: HTTP 200, ok-8
Peak <= 3: true
```

`Thread.sleep(80)` only lives in the **simulated server** to introduce latency. The client uses `sendAsync` and neither sleeps nor blocks threads while waiting on a request. `join()` appears only once at the `main` boundary, where the test program needs to print the final result.

## 5. Why Is This Composition Correct?

- **Enforces the limit:** initially there are `min(K, N)` lanes; each lane has at most one pending HTTP future. `inFlight` increments right before `sendAsync` and decrements inside `handle` when the future completes; `peak` tracks the high-water mark of unresolved calls.
- **No dropped or duplicated items:** `AtomicInteger` assigns each index once. Once indices are exhausted, the lane returns `completedFuture(null)`.
- **Ordered results:** each `Outcome` is stored at `results[index]`; only after `allOf` completes are indices 0 through N−1 read. Thus completion timing does not dictate return order.
- **Per-request errors:** `handle` turns exceptional completion of an HTTP future into `Outcome(-1, error_name)` and keeps claiming new work. Meanwhile HTTP 503 is still a **valid protocol-level HTTP response** with `statusCode() == 503`, and does not automatically become an exception. The application must define which status codes count as success.
- **Empty list:** creates 0 lanes; `allOf` on an empty array completes immediately and returns an empty list. `limit < 1` is rejected early.

**Complexity:** at most `K` in-flight HTTP requests; memory for inputs/results is `O(N)`. The example uses a chained future pipeline per lane, well suited for finite batches. For streams of millions of items or futures that continuously complete synchronously, use a loop/bounded-queue scheduler and dispatch callbacks on a managed executor to avoid overly long dependency chains or deep recursion.

## 6. Applying to Real Services

1. **Reuse one `HttpClient`** across multiple requests; do not create a new client per URI. Replace the mock server with real endpoints, supply auth headers when required, and send requests only to trusted URIs.
2. **Separate timeouts:** `connectTimeout` bounds establishing the connection; `HttpRequest.timeout` bounds request wait time. Depending on business needs, add an overall batch deadline. Calling `join()` on the batch waits for all lanes to finish.
3. **Choose an error policy:** for instance, retaining HTTP 503 in results avoids losing successful items. When fail-fast behavior is needed, you can complete the aggregate future on the first error and explicitly track/cancel child futures; simply calling `cancel` on the aggregate future **does not guarantee** all active HTTP requests abort automatically.
4. **Tune limits to the real system:** test with `K=1`, `K=3`, `K=5`; measure p95 latency, error/timeout rates, HTTP 429s, and target service load. If the API enforces a per-second quota, combine with a dedicated rate limiter. Multiple application instances need a shared quota if the target service enforces a system-wide limit.
5. **Controlled retries:** only retry appropriate failures (such as transient timeouts, 429, or 503 when permitted by the API policy), using exponential backoff with jitter, honoring `Retry-After`, and capping attempts. Each retry must **re-acquire a slot**; avoid launching retry requests that exceed `K`. For POST/writes, verify idempotency before retrying.
6. **When results are needed as soon as they arrive:** the current example intentionally collects a list after `allOf`. If you need to stream results to consumers immediately, push each `Outcome` to the consumer inside the callback while still preserving the in-flight bound and synchronizing the consumer if necessary.

## 7. Common Mistakes and Verification

| Mistake | Consequence | Correct approach |
|---|---|---|
| Calling `sendAsync` for the whole list and then `allOf` | No concurrency limit | Allocate K lanes; start next task when a lane finishes |
| Splitting list into batches of K and waiting for each batch | One slow request leaves other slots idle | Use a sliding window like `runLane` |
| Calling `Semaphore.acquire()` or `join()` inside an async callback | Can hold/block callback threads | Use `thenCompose` and a non-blocking scheduler |
| Assuming HTTP 429/500 always enters the exception branch | Misses business errors signaled by status code | Inspect `response.statusCode()` |
| Returning another future from `thenApply` | Produces `CompletableFuture<CompletableFuture<T>>` | Use `thenCompose` for dependent async steps |
| Recording results in callback completion order | Results are scrambled relative to input | Store by index and assemble only when done |
| Increasing thread pool size thinking it caps HTTP concurrency | Dispatched requests can still exceed expectations | Enforce the quota at request launch time |

**Self-test:** change the limit to 1, 2, 5, 8 and verify `peakInFlight <= limit`; increase the number of URLs while keeping `limit=3`; modify the server to return 503 for multiple items and confirm the output still has all N items in the right slots. Simulate a real network failure (stop the server partway through) and observe `status=-1` for failed requests.

**Boundary to remember:** this hands-on solution bounds concurrent HTTP futures within **a single method call in a single process**. A system with multiple request handlers or multiple instances must share an appropriate limiter if a global ceiling is required. To handle very high load, add a bounded queue/demand-driven publisher (backpressure), metric observability, and explicit task cancellation management.