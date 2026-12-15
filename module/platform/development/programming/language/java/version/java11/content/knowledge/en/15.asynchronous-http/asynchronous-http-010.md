# Limiting Concurrent In-Flight Requests with Asynchronous HttpClient in Java 11

**Parent topic:** Asynchronous HTTP  
**Lesson:** Limiting concurrent in-flight requests  
**Scope:** `java.net.http.HttpClient.sendAsync`, `CompletableFuture`, coordinator threads, `Semaphore`, bounded queues, and controlling the number of in-flight HTTP requests. All core APIs in this lesson exist in Java 11 and remain applicable in modern Java.

`HttpClient.sendAsync` lets you send HTTP requests without blocking the calling thread waiting for responses. Yet calling `sendAsync` in a loop over tens of thousands of URLs can still spawn tens of thousands of requests, futures, buffers, callbacks, and load against downstream servers. **"Asynchronous" does not mean "zero resource cost"**. You must cap the number of requests **already dispatched but not yet completed per business definition**, while deciding what happens to arrivals when capacity is full: **wait under control, queue with a bound, or reject early**.

Java 11 does not offer a simple `maxInFlightRequests` knob on `HttpClient.Builder`. Configuring a thread count on an `Executor` or creating a `Semaphore` without gating the actual dispatch path **does not automatically limit request concurrency**. Enforcement must sit in the orchestration logic **before calling `sendAsync`**, and each slot/permit must be returned strictly at the chosen completion milestone.

## 1. Learning Outcomes

1. Distinguish **concurrency (in-flight requests)**, **throughput (requests/second)**, **rate limit**, **thread count**, and **TCP connection count**.
2. Establish the invariant: at any moment, accepted-but-unfinished requests never exceed `MAX_IN_FLIGHT`.
3. Use a coordinator thread with a bounded completion queue to keep at most `N` asynchronous HTTP requests awaiting results.
4. Use `Semaphore.tryAcquire()` for a **fail-fast** policy when over limit, or a bounded wait queue when backpressure is desired.
5. Release permits across **success, HTTP errors, timeouts, I/O exceptions, and synchronous send/build failures**, without double-releasing.
6. Understand why `BodyHandlers.ofString`, `ofFile`, and `ofInputStream` have **different "future completed" milestones**; for streaming, hold the slot until the body is consumed/closed per contract.
7. Test using a local server with latches to prove peak concurrency, rather than relying on `Thread.sleep()` to guess execution timing.
8. Choose limits and measure queues, active requests, wait times, timeouts, HTTP 429/503, and downstream errors to tune policy.

## 2. Defining Exactly What "In-Flight" Means

Before writing a limiter, decide **a request's lifecycle**:

```text
[Proposed / received from upstream]
          |
          v
[Wait for slot or rejected]  <-- sendAsync not yet called
          |
          v
[Holding slot / permit]
          |
          v
[HttpClient.sendAsync called]
          |
          v
[HTTP request / response executes]
          |
          v
[Response body finished OR failed]
          |
          v
[Release slot, record outcome, admit next request]
```

In a batch using `BodyHandlers.ofString(StandardCharsets.UTF_8)`, the future completes normally **after the body is received and decoded into a `String`**, so completion serves as the slot-release point. With `BodyHandlers.discarding()`, the subscriber reads and discards the body before completing. With `BodyHandlers.ofFile(path)`, the response completes once writing the body to disk finishes.

**Critical exception:** `BodyHandlers.ofInputStream()` can return `HttpResponse<InputStream>` right after headers arrive, **before the body is fully received**. If you merely attach `.whenComplete((response, error) -> semaphore.release())` to `sendAsync(...ofInputStream())`, permits can be released too early; active body-reading sessions will exceed your intended cap. `ofLines()` and `ofPublisher()` are likewise streaming in nature. For those, retain the slot until the stream/Flow subscriber finishes or closes per policy. Section 7 gives a concrete example.

### Quantities That Must Not Be Confused

| Metric | Definition | Example |
|---|---|---|
| `maxInFlight` | Ceiling on accepted requests not yet marked complete | Max 3 requests |
| `requestsPerSecond` | Requests started or completed per second | 60 req/s |
| `pendingQueueSize` | Requests waiting for a slot, **not yet sent** | Max 100 |
| `executorThreads` | Worker threads executing callbacks/work | 4 threads |
| `tcpConnections` | Physical TCP connections | Need not equal request count |
| `http2Streams` | HTTP/2 streams multiplexed over a connection | Multiple requests possible per connection |
| `connectionTimeout` | Time limit to establish a connection | 5 seconds |
| `requestTimeout` | Time limit per `HttpRequest.Builder.timeout` | 10 seconds |

An `HttpClient` can use HTTP/1.1 or HTTP/2 and reuse connections. A cap on **requests** does not automatically become a cap on **sockets**, and a cap of 3 requests does not guarantee 3 requests/second. If requests are very fast, 3 slots can serve hundreds per second; if downstream is slow, 3 slots may finish only a few requests.

**Local vs system-wide limit?** One `Semaphore(3)` inside one Java instance caps only requests passing through **that exact instance and that exact semaphore**. Deploying 10 instances can reach roughly 30 concurrent requests total. If you require cluster-wide or per-account/host concurrency budgets, you need a corresponding distributed coordination strategy rather than assuming a local limiter enforces a global ceiling.

## 3. Why Seemingly Simple Approaches Fail to Cap Concurrency

### 3.1 Creating All Futures First and Then Calling `allOf`: Wrong Limiting Goal

```java
// Anti-pattern example: DOES NOT limit in-flight requests.
List<CompletableFuture<HttpResponse<String>>> futures =
        urls.stream()
            .map(url -> client.sendAsync(
                    HttpRequest.newBuilder(url).GET().build(),
                    HttpResponse.BodyHandlers.ofString()))
            .collect(Collectors.toList());

CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0])).join();
```

This is an **erroneous illustrative excerpt**, missing imports and `urls`/`client` variables. If `urls` contains 10,000 entries, all 10,000 `sendAsync` calls have already fired **before `allOf` begins waiting**. `allOf` only aggregates outcomes; it **does not allocate slots or cap concurrent requests**.

### 3.2 A Small Thread Pool Is Not Necessarily Enough

`HttpClient.sendAsync` returns a `CompletableFuture` rapidly. A task on a fixed thread pool can invoke `sendAsync` and return immediately, freeing that thread to dispatch the next request. Therefore, "an executor with 4 threads" **does not mean** at most 4 HTTP requests are in-flight at any moment.

Nor is `HttpClient.Builder.executor(...)` an API declaring a request concurrency cap. Configuring the executor influences scheduling and resources, but does not substitute for acquiring and releasing permits over the request lifecycle.

### 3.3 Blocking Inside Callback Threads Is Bad Backpressure

Never call blocking `semaphore.acquire()` unboundedly inside response callbacks or threads the system needs **to finish the very requests holding permits**. Doing so risks worker starvation or deadlock. When using blocking semaphore waits, keep them on a **dedicated coordinator thread** with a timeout; alternatively use `tryAcquire` for immediate decisions, or build an explicitly bounded async waiter queue.

Do not offload blocking onto `CompletableFuture.supplyAsync(() -> semaphore.acquire())` on the common pool and imagine backpressure is solved: that merely moves waiting tasks into a thread pool and can saturate it.

## 4. Three Policies Used in Practice

### 4.1 Policy A — Backpressure at Producer/Coordinator

The producer walks a work list/cursor, dispatching only while outstanding count is below `N`. Once at `N`, it **waits for one completion**, reclaims the slot, and dispatches the next. Unsent requests **do not** enter `HttpClient`'s I/O queues.

Pros: clear, provable cap; no unbounded request queue inside the limiter itself. Cons: the coordinator thread can wait; avoid running directly on HTTP server event loops or UI threads. Especially well suited for **batches, bounded-list crawlers, background jobs, or pausable producers**.

### 4.2 Policy B — Fail Fast with Semaphore

When a request is proposed, call `semaphore.tryAcquire()`:

- `true`: acquired a slot; invoke `sendAsync`.
- `false`: no slots available; return **overloaded/rejected** immediately to the caller, or instruct the caller to retry per contract.
- When the request finishes normally or exceptionally: `semaphore.release()` **exactly once**.

Pros: predictable latency, never holds unbounded waiting requests; fits inbound APIs protecting downstream services. Cons: callers must understand overload errors; uncontrolled caller retries can trigger retry storms. `Semaphore(true)` provides approximate fairness for blocking `acquire` calls, yet `tryAcquire()` does **not** honor fairness even when fairness is enabled.

### 4.3 Policy C — Bounded Pending Queue

If immediate rejection is undesirable, buffer up to `Q` pending requests while keeping at most `N` in-flight. When both all `N` slots and all `Q` queue positions are full, enforce a clear rule: reject, return `429`/`503` per API, schedule a delayed retry, or exert backpressure upstream.

**Do not trade "unbounded in-flight requests" for "unbounded pending requests"**. An unbounded queue retains payloads, lambdas, tracing contexts, deadlines, and references to large objects, causing OOM or ballooning wait latencies. On dequeue, check whether the request has already passed its deadline or been cancelled to avoid wasting a slot.

| Policy | When N slots are full | Who bears backpressure? | Risks to manage |
|---|---|---|---|
| Coordinator | Producer waits for a completion | Coordinator thread/cursor | Producer blocks if mistakenly run on an event loop |
| Fail-fast Semaphore | Rejects new arrivals | Caller | Retry storms; requires clear overload responses |
| Bounded Queue | Waits until a slot frees | Queue up to capacity Q | Queueing delay, deadlines, ordering, queue-full handling |
| Windowed N-sized batches | Waits for entire N group before next | Batch runner | Head-of-line blocking, sub-optimal utilization |

## 5. Complete Java 11 Program: At Most 3 Requests Awaiting Results

This demonstrates the **producer-backpressure** pattern. A local `HttpServer` returns `"ok"`; the first three requests are held at a `CountDownLatch` until all three reach the server to prove **exactly 3 concurrent requests** are achieved. The client coordinates 9 requests, **never sending the fourth while three still await completion**.

Each `sendAsync(...ofString())` completes once the response body arrives. The `whenComplete` callback merely pushes an `Outcome` onto an `ArrayBlockingQueue`. The main thread drains completions via `poll`; it awaits a completion whenever slots are full, and checks HTTP status separately from async failures.

**Important point:** `ArrayBlockingQueue<Outcome>` in this program is a **completion queue**, not a pending-request queue. Capacity `LIMIT` suffices because at most `LIMIT` requests await reclamation; the callback uses non-blocking `offer`. In production, alert/log if queue invariants are ever violated and keep callbacks lightweight.

Save as **`BoundedHttpDemo.java`**:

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
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedHttpDemo {
    static final int TOTAL = 9;
    static final int LIMIT = 3;

    static final class Outcome {
        final int id;
        final HttpResponse<String> response;
        final Throwable error;

        Outcome(int id, HttpResponse<String> response, Throwable error) {
            this.id = id;
            this.response = response;
            this.error = error;
        }

        boolean successful() {
            return error == null && response != null
                    && response.statusCode() == 200
                    && "ok".equals(response.body());
        }
    }

    static Outcome next(BlockingQueue<Outcome> done)
            throws InterruptedException {
        Outcome outcome = done.poll(10, TimeUnit.SECONDS);
        if (outcome == null) {
            throw new IllegalStateException("Completion timed out");
        }
        return outcome;
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger activeServer = new AtomicInteger();
        AtomicInteger peakServer = new AtomicInteger();
        AtomicInteger arrivals = new AtomicInteger();
        CountDownLatch firstWave = new CountDownLatch(LIMIT);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverThreads = Executors.newFixedThreadPool(4);
        server.setExecutor(serverThreads);
        server.createContext("/work", exchange -> {
            int current = activeServer.incrementAndGet();
            peakServer.accumulateAndGet(current, Math::max);
            try {
                if (arrivals.incrementAndGet() <= LIMIT) {
                    firstWave.countDown();
                    try {
                        if (!firstWave.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("First wave timeout");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new java.io.IOException(e);
                    }
                }
                byte[] reply = "ok".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, reply.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(reply);
                }
            } finally {
                activeServer.decrementAndGet();
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(5))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/work");
            BlockingQueue<Outcome> completions =
                    new ArrayBlockingQueue<>(LIMIT);

            int outstanding = 0;
            int peakOutstanding = 0;
            int successful = 0;
            int failed = 0;

            for (int id = 1; id <= TOTAL; id++) {
                if (outstanding == LIMIT) {
                    Outcome finished = next(completions);
                    outstanding--;
                    if (finished.successful()) successful++;
                    else failed++;
                }

                HttpRequest request = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(8)).GET().build();
                outstanding++;
                peakOutstanding = Math.max(peakOutstanding, outstanding);
                final int requestId = id;

                try {
                    client.sendAsync(request,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8))
                            .whenComplete((response, error) -> {
                                if (!completions.offer(
                                        new Outcome(requestId, response, error))) {
                                    throw new IllegalStateException(
                                            "Completion queue unexpectedly full");
                                }
                            });
                } catch (RuntimeException sendFailure) {
                    if (!completions.offer(
                            new Outcome(requestId, null, sendFailure))) {
                        throw new IllegalStateException(
                                "Completion queue unexpectedly full",
                                sendFailure);
                    }
                }
            }

            while (outstanding > 0) {
                Outcome finished = next(completions);
                outstanding--;
                if (finished.successful()) successful++;
                else failed++;
            }

            System.out.println("total=" + TOTAL);
            System.out.println("limit=" + LIMIT);
            System.out.println("peak-outstanding=" + peakOutstanding);
            System.out.println("peak-server-active=" + peakServer.get());
            System.out.println("success=" + successful);
            System.out.println("failed=" + failed);
            if (failed != 0 || successful != TOTAL
                    || peakOutstanding > LIMIT || peakServer.get() > LIMIT) {
                throw new AssertionError("Concurrency limit violated");
            }
        } finally {
            server.stop(0);
            serverThreads.shutdownNow();
        }
    }
}
```

Compile/run (`jdk.httpserver` is only for server simulation; the client uses standard `java.net.http`):

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 BoundedHttpDemo.java
java --add-modules jdk.httpserver BoundedHttpDemo
```

**Verified stdout:**

```text
total=9
limit=3
peak-outstanding=3
peak-server-active=3
success=9
failed=0
```

### Why the Limit Always Holds

1. `outstanding` increments only when the coordinator allocates a slot for one `sendAsync` call. It tracks **requests submitted whose results have not yet been reclaimed by the coordinator**; even after a network request finishes, its slot remains held until reclaimed, making the limit **conservative**.
2. Before each submission, if `outstanding == LIMIT`, the coordinator awaits one `Outcome`, decrements `outstanding`, and only then dispatches the next. The invariant `0 <= outstanding <= LIMIT` holds at every step.
3. The `whenComplete` callback runs for both normal responses and exceptional completions. It forwards `response/error` to the queue; result accounting stays centralized on the coordinator, avoiding multi-threaded mutation of `successful`/`failed`.
4. After submitting the entire list, `while (outstanding > 0)` drains the remaining results; no pending futures are abandoned. `poll(10, TimeUnit.SECONDS)` bounds **how long the coordinator waits for a completion**, distinct from the 8-second timeout on each HTTP request.
5. The server checks true concurrency via `AtomicInteger activeServer` and the latch. Because the first three requests wait until all three arrive, peak active server count is 3. That number comes from the test mechanism and **must not** be generalized as a rule for arbitrary servers or HTTP versions.

In the demo, the response body is two bytes and uses `ofString` for simplicity. For large responses, use `ofFile` or bounded streaming and adjust the slot-release milestone accordingly. Also never assume `sendAsync` and `CompletableFuture` always succeed; the sample explicitly tracks both `response` and `error`.

**Note on success definition:** HTTP statuses other than 200 count as business failures in the demo, even though the HTTP future **still completes normally**. Distinguish HTTP-status failures from `IOException` or future timeouts.

## 6. Second Program: Fail Fast with Semaphore

When the caller cannot or should not wait, use `tryAcquire`. This example allows **2 concurrent requests** out of 5 candidates. The server holds the first two requests at a latch until `main` finishes counting accepted/rejected requests, so the output does not depend on machine speed.

Save as **`FailFastLimiterDemo.java`**:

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
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public class FailFastLimiterDemo {
    public static void main(String[] args) throws Exception {
        final int limit = 2;
        final int candidates = 5;
        Semaphore permits = new Semaphore(limit);
        CountDownLatch arrived = new CountDownLatch(limit);
        CountDownLatch releaseServer = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService workers = Executors.newFixedThreadPool(limit);
        server.setExecutor(workers);
        server.createContext("/small", exchange -> {
            try {
                arrived.countDown();
                try {
                    if (!releaseServer.await(5, TimeUnit.SECONDS)) {
                        throw new java.io.IOException("Server timeout");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new java.io.IOException(e);
                }
                byte[] reply = "OK".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, reply.length);
                try (OutputStream output = exchange.getResponseBody()) {
                    output.write(reply);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            URI url = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/small");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5)).build();
            List<CompletableFuture<HttpResponse<String>>> inFlight =
                    new ArrayList<>();
            int accepted = 0;
            int rejected = 0;

            for (int i = 0; i < candidates; i++) {
                if (!permits.tryAcquire()) {
                    rejected++;
                    continue;
                }
                HttpRequest req = HttpRequest.newBuilder(url)
                        .timeout(Duration.ofSeconds(8)).GET().build();
                try {
                    CompletableFuture<HttpResponse<String>> task =
                            client.sendAsync(req,
                                    HttpResponse.BodyHandlers.ofString(
                                            StandardCharsets.UTF_8));
                    inFlight.add(task.whenComplete((resp, error) ->
                            permits.release()));
                    accepted++;
                } catch (RuntimeException e) {
                    permits.release();
                    throw e;
                }
            }

            if (!arrived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Requests did not arrive");
            }
            System.out.println("accepted=" + accepted);
            System.out.println("rejected=" + rejected);
            System.out.println("permits-during-flight="
                    + permits.availablePermits());
            releaseServer.countDown();

            CompletableFuture.allOf(inFlight.toArray(
                    new CompletableFuture<?>[0])).join();
            boolean allOk = inFlight.stream().allMatch(f ->
                    f.join().statusCode() == 200 &&
                    "OK".equals(f.join().body()));
            System.out.println("all-success=" + allOk);
            System.out.println("permits-after=" + permits.availablePermits());

            if (accepted != limit || rejected != candidates - limit
                    || !allOk || permits.availablePermits() != limit) {
                throw new AssertionError("Unexpected permit accounting");
            }
        } finally {
            releaseServer.countDown();
            server.stop(0);
            workers.shutdownNow();
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 FailFastLimiterDemo.java
java --add-modules jdk.httpserver FailFastLimiterDemo
```

```text
accepted=2
rejected=3
permits-during-flight=0
all-success=true
permits-after=2
```

### Explaining `tryAcquire` and `release` Placement

- Each request must acquire a permit **before** `sendAsync`. If acquisition fails, the request is **not** dispatched and `rejected` increments.
- Once a permit is acquired, `whenComplete` returns the permit when the corresponding future completes, whether normally or exceptionally. If `sendAsync` throws **synchronously** before returning a future, the `catch` block also releases the permit.
- The callback releases the permit before the dependent future created by `whenComplete` completes, so `allOf` over these stages guarantees permits are released in the demo.
- `allOf` here **waits only on requests that were admitted**, without enforcing the limit itself. **Calling `tryAcquire` before the HTTP call** is what ensures the permit limit is never exceeded.
- `permits-after=2` confirms permits were neither leaked nor double-released on the success path. In real projects, export `availablePermits` metrics and test error/timeout branches to catch permit leaks.

**Policy on rejection:** In the demo, rejected requests are merely counted without retrying. In real REST APIs, callers can receive an overload response with `Retry-After` when compatible with the contract; workers can reschedule with backoff and a bounded retry count. Never let every rejection immediately spawn a burst of new requests.

**If waiting instead of rejecting is needed:** you can call `semaphore.acquire()` or `tryAcquire(timeout, TimeUnit)` from an **appropriate coordinator thread**, though these calls **block the thread**. Never call them on HTTP callbacks or event loops needed to complete requests holding permits. If choosing an asynchronous queue, enforce bounded capacity Q and explicit deadlines.

## 7. Why Permit Release Timing Depends on `BodyHandler`

In Java 11, the completion meaning of `HttpClient.sendAsync(request, handler)` depends on the handler's underlying `BodySubscriber`:

| Handler | When `HttpResponse<T>` future completes normally | When can permit be released if limit covers full body? |
|---|---|---|
| `BodyHandlers.ofString()` | Body accumulated and decoded | Upon future completion |
| `BodyHandlers.ofByteArray()` | Body collected into byte array | Upon future completion |
| `BodyHandlers.discarding()` | Body consumed/discarded | Upon future completion |
| `BodyHandlers.ofFile(path)` | Body written to file | Upon future completion and contract cleanup/validation |
| `BodyHandlers.ofInputStream()` | Headers arrived; body **may be incomplete** | **After reading/closing** the stream and processing result |
| `BodyHandlers.ofLines()` | Supplies a `Stream<String>` that may still be receiving data | After consuming/closing the stream |
| `BodyHandlers.ofPublisher()` | Supplies a publisher; body may remain unconsumed | Once subscriber completes/handles error or cancels properly |

### Third Example — Do Not Release Slot Merely Upon Receiving Headers

This demo makes the server send two bytes `A` and `B`, holding `B` back. The client calls `sendAsync(...ofInputStream())`, receiving `HttpResponse<InputStream>` **before the last byte is sent**. The permit must remain held until the client finishes reading the whole body and closes the stream.

Save as **`StreamingPermitDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public class StreamingPermitDemo {
    public static void main(String[] args) throws Exception {
        Semaphore slots = new Semaphore(1);
        CountDownLatch allowTail = new CountDownLatch(1);
        CountDownLatch tailSent = new CountDownLatch(1);
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/stream", exchange -> {
            exchange.sendResponseHeaders(200, 2);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write('A');
                out.flush();
                try {
                    if (!allowTail.await(5, TimeUnit.SECONDS)) {
                        throw new java.io.IOException("Server timeout");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new java.io.IOException(e);
                }
                out.write('B');
                out.flush();
                tailSent.countDown();
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/stream");
            HttpRequest request = HttpRequest.newBuilder(uri).GET().build();

            slots.acquire();
            try {
                HttpResponse<InputStream> response =
                        client.sendAsync(request,
                                HttpResponse.BodyHandlers.ofInputStream())
                                .get(5, TimeUnit.SECONDS);

                System.out.println("response-status=" + response.statusCode());
                System.out.println("tail-sent-when-response-returned="
                        + (tailSent.getCount() == 0));
                System.out.println("permits-before-consuming="
                        + slots.availablePermits());

                try (InputStream body = response.body()) {
                    int first = body.read();
                    allowTail.countDown();
                    String rest = new String(body.readAllBytes(),
                            StandardCharsets.UTF_8);
                    System.out.println("complete-body=" + ((char) first) + rest);
                }
            } finally {
                allowTail.countDown();
                slots.release();
            }
            System.out.println("permits-after-body=" + slots.availablePermits());
        } finally {
            allowTail.countDown();
            server.stop(0);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 StreamingPermitDemo.java
java --add-modules jdk.httpserver StreamingPermitDemo
```

```text
response-status=200
tail-sent-when-response-returned=false
permits-before-consuming=0
complete-body=AB
permits-after-body=1
```

**Interpretation:** `response-status=200` does not prove the full body arrived; `tail-sent-when-response-returned=false` confirms the server had not yet emitted the last byte when the response arrived. `permits-before-consuming=0` shows the slot stays held. Only after reading `AB`, closing the stream, and exiting `finally` is the permit released; releasing before this milestone would fail to enforce the concurrency cap on active streaming bodies.

This is a **single-request** demo, so calling `slots.acquire()` on `main` is fine. For multi-request async services, use non-blocking orchestration. If stream reading needs blocking threads, use a **dedicated bounded executor**, releasing the permit only in `finally` after full read/close. Do not dump large batches of blocking stream reads onto `ForkJoinPool.commonPool` unboundedly, as callback/thread exhaustion can bottleneck the whole process.

If the client cancels a response stream early, it must **close the stream** and classify the result as cancelled/incomplete; releasing the permit after close ensures slots do not leak forever. Remember that cancelling a future does not guarantee sent network bytes are recalled or that the server stops instantly.

## 8. Distinguishing Concurrency Limit, Rate Limit, and Connection Limit

Suppose `MAX_IN_FLIGHT = 10`.

- When each request takes about **1 second**, steady-state completion rate is roughly **10 requests/second** given continuous work and no other bottleneck.
- When each request takes only **0.01 seconds**, those same 10 slots can serve hundreds of requests/second.
- When the server slows to **5 seconds**, 10 slots may complete only around **2 requests/second**.

This is an intuitive illustration, **not a throughput guarantee**. In steady workloads, Little's Law approximates `concurrency ≈ throughput × average latency`. Use observed latency to pick a starting point, then benchmark and tune against CPU, memory, connection pools, timeouts, downstream limits, and actual errors.

If a partner API enforces **100 requests/second**, setting `Semaphore(10)` alone does not guarantee compliance. You need a dedicated **rate limiter** (such as a token bucket). Conversely, a 100 req/s rate limiter does not cap in-flight requests when requests take many seconds. Systems often need **both**.

If the requirement is "at most 5 connections to host X", that is a **connection pool/network policy**, distinct from "at most 5 concurrent HTTP requests". In HTTP/2, one TCP connection can carry many HTTP streams. Never treat thread counts, connections, requests, and body subscribers as the same variable.

### Limiting per Host, Endpoint, Tenant, or Entire Application?

| Scope | Purpose | Considerations |
|---|---|---|
| Global in JVM | Protects total local resources | All hosts share one budget |
| Per host | Avoids overloading one downstream | Needs accurate host mapping and eviction for idle limiters |
| Per endpoint | Slow/heavy endpoints get dedicated budgets | One host can have routes with vastly different costs |
| Per tenant/customer | Multi-tenant fairness | Prevents heavy tenants from starving others |
| Cluster-wide | Caps total across multiple service instances | Requires distributed coordination, not a local Semaphore |

**Never create a new Semaphore per request** — every request would get its own N permits, completely nullifying the concurrency cap. The Semaphore must be **shared** across the exact scope where the limit applies.

## 9. Queues, Backpressure, and Fairness

When incoming requests arrive faster than requests complete, the application must choose where work accumulates. A resource-protecting design needs at least:

- `maxInFlight`: dispatched requests or actively processing bodies.
- `maxPending`: unsent requests waiting for a slot.
- `maxQueueWait` or deadline: maximum wait before treating a queued request as expired.
- Queue-full policy: reject, slow down producer, or schedule retry later.
- Ordering policy: FIFO, priority, deadline, or per-tenant fairness as required by business rules.

`ArrayBlockingQueue` provides a bounded waiting queue; `offer` returns `false` when full, `put` blocks the caller, and `poll(timeout)` waits with a bound. Match the API to the thread type: event loops must never block on `put`.

For completion queues, push only finished results; capacity can equal max outstanding if every request emits **exactly one completion**. For pending queues, each entry holds unsent payloads/data; never assume a bounded pending-queue count bounds body memory, because queued tasks retaining large buffers still consume heap.

**Fairness:** `new Semaphore(limit, true)` selects blocking `acquire` callers approximately FIFO per the API specification, but `tryAcquire()` does not honor fairness in the same way. If SLAs require tenant priority or starvation prevention, build a policy-driven scheduler rather than expecting semaphore fairness to solve everything.

### When Requests Have Uneven Durations

A simple pattern splits a list into **batches of size N** and calls `allOf` per batch. That enforces concurrency as long as no other sender bypasses the limiter, yet suffers **head-of-line blocking**: the whole batch waits on its slowest request before the next batch begins. With a completion queue as in Example 1, as soon as **any one request completes**, its slot is immediately reused for the next request, yielding better utilization when latencies vary.

If some requests run very long, a few slow ones can occupy slots and reduce throughput. Set realistic deadlines/timeouts, watch tail latency, and avoid over-provisioning limits in ways that overload downstream further.

## 10. Exceptions, Timeouts, Retries, and Cancellation

### 10.1 Permits Must Be Released Exactly Once

An important invariant:

```text
permit acquired
    ├─ sendAsync throws synchronously
    │      └─ release exactly once
    └─ sendAsync returns CompletableFuture
           ├─ HTTP response completes normally
           │      └─ release exactly once
           └─ Future completes exceptionally
                  └─ release exactly once
```

For handlers reading the full body, `whenComplete` is appropriate because it runs on **both success and error branches**. `thenApply` handles only success, easily leaking permits on future failure. Remember `sendAsync` can also throw synchronously on invalid requests. Once a permit is acquired, if callback registration fails, release inside `catch`.

**Warning:** Do not both `release` inside `whenComplete` and also unconditionally `release` in an enclosing `finally` after creating the future when `sendAsync` succeeded; that increments permits beyond the limit and breaks the invariant.

### 10.2 Error HTTP Statuses Do Not Automatically Make Futures Exceptional

HTTP `400`, `404`, `429`, `503`, or `500` still normally return an `HttpResponse<T>`; they represent business/protocol states. When limiting concurrency, you **must still release the permit** after reading/handling the error body to the defined milestone. Track 2xx, 4xx, and 5xx counts separately from timeouts, `IOException`, DNS/TLS failures, and cancellations.

### 10.3 Timeouts at Multiple Layers

- `HttpClient.Builder.connectTimeout(Duration)`: connection-establishment timeout.
- `HttpRequest.Builder.timeout(Duration)`: request timeout per HTTP client contract.
- `completionQueue.poll(timeout)`: bounds how long the **coordinator thread** awaits a completion; does not automatically cancel running requests.
- `maxQueueWait`: how long a task may wait before `sendAsync` is called; distinct from request timeout, which starts at dispatch.
- `Flow`/streaming: receiving the **entire body** can take longer than receiving the response object. Enforce deadlines and cleanup per contract.

If coordinator `poll` times out, **do not** decrement `outstanding` as though the request completed without an outcome, because the HTTP request may still be running. Example 1 throws a diagnostic error and cleans up instead of silently minting extra slots. In production, pair timeouts with cancel/close, outstanding tracking, and late-completion handling.

### 10.4 Retries Must Also Go Through the Limiter

If a request fails and must be retried, the retry is **a new request**; it must acquire a slot from the same limiter. Never trigger `retry` inside callbacks bypassing slot admission, because simultaneous failures can cause request bursts. Use bounded retry counts, exponential backoff with jitter when appropriate, explicit retryable error rules, and API idempotency rules for GET/PUT/POST.

When servers return HTTP `429 Too Many Requests`, rate limits likely exist alongside concurrency limits; respect `Retry-After` and provider policy. On `503 Service Unavailable`, consider circuit breakers, bounded retries, and downstream health. Never "fix" overload by raising limits unboundedly.

### 10.5 Cancellation and Shutdown

`CompletableFuture.cancel(...)` marks completion at the future level per API, without guaranteeing OS/network tasks or servers halt immediately. In Java 11, do not assume cancellation freed every byte or body stream. For streaming, explicitly close response bodies. On service shutdown, stop accepting new requests, await/cancel work within a deadline, drain completions, close resources, and guard against late callbacks.

`HttpClient` in Java 11 does not provide an `AutoCloseable` contract as newer APIs do; do not write `try (HttpClient client = ...)` expecting compilation with `--release 11`. Reusing one `HttpClient` across requests is usually preferable to creating a new client every time.

## 11. Monitoring Performance and Choosing Limits

Optimal limits depend on latency goals, downstream capacity, and resources. Essential metrics:

| Metric | Meaning | What to watch |
|---|---|---|
| `in_flight` | Dispatched/unfinished requests | Does it ever exceed cap? |
| `pending_queue_size` | Tasks waiting for a slot | Is it growing monotonically? |
| `queue_wait_ms` | Wait time from proposal to dispatch | Is most of the deadline spent waiting in queue? |
| `request_latency_ms` | Duration from dispatch to completion milestone | p50/p95/p99 latency, timeouts |
| `active_permits` or `availablePermits()` | Slots in use / remaining | Any permit leaks? |
| `rejected_total` | Requests rejected because slots/queue full | Do callers back off properly? |
| `http_status_total` | Responses grouped by 2xx, 4xx, 429, 5xx | Is downstream overloaded? |
| `transport_error_total` | DNS, TLS, IOException, timeouts | Separate from HTTP errors |
| `bytes_received` | Body volume received | How long does streaming hold slots? |

Too small a limit hurts throughput and grows queues; too large a limit raises error rates/latency and makes downstream **even slower**. Load-test with realistic data profiles, tracking per-instance/host/endpoint limits and container resources. When raising limits, monitor shifts in p95/p99, 429/503 errors, and CPU/memory rather than looking solely at request counts.

**Measurement accuracy:** "peak outstanding" in Example 1 counts slots granted whose results have not yet been processed by the coordinator, so it can exceed the number of HTTP exchanges actively using the network at one instant. It is a **conservative upper bound** guaranteeing no more than N network requests are active via the coordinator; do not mislabel this metric as TCP connection count.

## 12. Concurrency Test and QA Matrix

| Scenario | Setup | Verification |
|---|---|---|
| Respects limit | 9 requests, N=3 | Peak unreclaimed requests <= 3 |
| True concurrency | Server holds first three requests with latch | Server peak reaches 3, never exceeds 3 |
| Fail fast | 5 requests, 2 permits, first two held | 2 dispatched, 3 rejected |
| Permit release | Two requests complete | `availablePermits() == 2` |
| HTTP 500 request | Server returns 500 with complete body | Slot released, error status recorded |
| Exceptional future | Server drops/resets, client times out | Slot still released, error not swallowed |
| Synchronous `sendAsync` error | Request rejected before creating future | Catch block releases slot |
| Streaming body | Server sends header/A only, holds B | `ofInputStream` future may complete, slot stays held |
| Streaming body reads to EOF | Server sends remaining B | Only after reading/closing stream is slot released |
| Queue full | N slots busy, Q pending slots full | New requests follow reject/backpressure policy |
| Coordinator timeout | No completion within deadline | Do not invent virtual slots; clean up |
| Burst of retries | Many requests hit 503 simultaneously | Retries go through limiter with backoff |
| Shutdown | Active requests and queued tasks | Rejects new tasks, zero leaked permits |
| Multiple callers | Sharing the same limiter | Combined in-flight still <= N |
| Multiple service instances | Each instance has N permits | Recognize this is **not** a global limit |

To avoid flaky tests, use `CountDownLatch` or server signals instead of `Thread.sleep(100)` as verification conditions. Network fault tests need overall timeouts and separation of expected errors from setup bugs. You can use MockWebServer or any project-compatible test server, though the three demos above rely solely on JDK 11 APIs.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Calling 10,000 `sendAsync` then `allOf` | 10,000 requests fired before waiting | Limit **before `sendAsync`** |
| Using a small fixed thread pool as a limiter | Threads finish submitting fast; requests stay in-flight | Enforce permits/queues over HTTP lifecycle |
| Creating a new `Semaphore(N)` per request | No shared budget | Share limiter across the right scope |
| Calling blocking `acquire()` inside callbacks | Risks pool exhaustion or deadlock | Dedicated coordinator, `tryAcquire`, or async queue |
| `thenApply(...release...)` on success only | Future errors leak permits | `whenComplete` plus synchronous error catch |
| Unconditionally releasing in both callback and `finally` | Permits inflate past N | Assign release ownership to exactly one path |
| Treating HTTP 429 as a `sendAsync` exception | Fails to record proper status | Inspect `statusCode()` and body |
| Releasing slot right when `ofInputStream` future finishes | Body may still be transferring | Hold until EOF/close/validation |
| Using unbounded pending queues | RAM and latency grow without bound | Bound Q and deadlines; reject explicitly |
| Treating `CompletableFuture.allOf` as a limiter | No slot allocation mechanism | Acquire permit before each call |
| Calling `cancel` and assuming server stopped immediately | Network resources may still be active | Track cleanup and late completions |
| Retrying outside the limiter | Retry storms break N cap | Every attempt acquires its own slot |
| Equating N slots with N req/s | Request latencies vary | Separate rate limiting |
| Equating N slots with N connections | HTTP/2 and pooling behave differently | Track/limit the right resource |
| Using `getNumberOfDependents()` as active request count | Not an in-flight HTTP counter | Maintain application-managed counters/limiters |
| Ignoring queue wait and tail latency | Limits may merely move slowness into queues | Measure `queue_wait` + `request_latency` |

## 14. Exercises with Answers

**Exercise 1 — Eager scheduling.** There are 500 URLs. You call `sendAsync` for all of them and then `allOf(...).join()`. Does only 1 request run concurrently because the main thread blocks?  
**Answer:** No. All 500 `sendAsync` calls were dispatched before `allOf` began waiting. Main-thread blocking is not an in-flight limiter.

**Exercise 2 — Semaphore.** A limiter has 4 permits. Four requests hold all permits, and a fifth calls `tryAcquire()`. What happens?  
**Answer:** It returns `false` immediately; the fifth request is **not dispatched**. The caller applies its overload policy.

**Exercise 3 — Exception.** The second request times out: should it release its permit or hold it forever?  
**Answer:** It must release its permit once the future completes exceptionally and resources are handled per lifecycle. `whenComplete` must handle errors, paired with timeouts/cleanup to prevent holding slots forever.

**Exercise 4 — Streaming.** `sendAsync(...ofInputStream())` completed, yet the server has not sent the final bytes. Should the permit be released right away?  
**Answer:** No, if the limit covers until body completion. Hold the slot until after reading/closing the stream, as demonstrated in section 7.

**Exercise 5 — Thread count.** You configure `Executors.newFixedThreadPool(2)` to run tasks that each call `sendAsync` and return. Is it guaranteed only 2 HTTP requests run at once?  
**Answer:** No. Two threads can submit huge numbers of requests quickly and return to pick up more tasks.

**Exercise 6 — Rate vs concurrency.** A system caps in-flight requests at 5, while upstream permits only 20 requests/second. Is a semaphore alone enough?  
**Answer:** No. Concurrency throughput depends on latency; add a rate limiter for request-rate ceilings.

**Exercise 7 — Multiple instances.** A service runs 4 instances, each with `Semaphore(3)`. Does that guarantee the whole system sends <= 3 requests downstream?  
**Answer:** No. Combined concurrency can reach roughly 12 requests; distributed budget coordination is needed if downstream requires a global limit.

**Exercise 8 — Queue and deadline.** Inside a long queue, a request waited 30 seconds despite an upstream deadline of 5 seconds. Should it still be dispatched when a slot opens?  
**Answer:** No. Check deadlines/cancellation upon dequeueing, drop expired tasks, and update rejected/expired metrics.

**Exercise 9 — Fairness.** Why does `new Semaphore(3, true)` not mean every `tryAcquire()` call is served FIFO?  
**Answer:** The Javadoc notes that `tryAcquire` does not honor fairness settings; true FIFO or priority policies require an explicit scheduler/queue.

## 15. Official Documentation

- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync`, `send`, `BodyHandler`, receiving `CompletableFuture`, executor/connections.
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): builder and request timeouts.
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): completion milestones for accumulating vs streaming handlers.
- [Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `whenComplete`, `allOf`, `anyOf`, `cancel`, exceptional completion.
- [Java SE 11 — Semaphore](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Semaphore.html): `tryAcquire`, `acquire`, `release`, fairness, and memory consistency.
- [Java SE 11 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): `offer`, `poll`, and fixed-capacity queues.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): local server for testing.
- [Java SE 11 — Flow](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.html): publisher/subscriber demand and completion in streaming cases.

**Final rule:** cap concurrency **before dispatching requests** and hold slots until the right completion milestone for the `BodyHandler`. Choose an explicit backpressure policy, bound pending tasks as well, guarantee permit cleanup/release on all failure paths, and measure real behavior. `sendAsync` grants concurrency potential; the application itself must decide **how much concurrency is permitted**.